# Dùng baseline hoặc cơ chế đối chiếu phù hợp với công cụ

Khi đưa phân tích tĩnh vào một dự án Java đã tồn tại nhiều năm, lần quét đầu tiên thường tạo ra một danh sách cảnh báo rất lớn. Trong đó có lỗi thật, cảnh báo cần điều tra, vấn đề đã biết, finding trùng lặp và cảnh báo không còn phù hợp với code hiện tại. Nếu yêu cầu nhóm sửa hết trước khi bật CI, việc áp dụng công cụ có thể bị trì hoãn vô thời hạn. Nếu bỏ qua toàn bộ kết quả cũ, nhóm lại mất cơ hội phát hiện lỗi mới trong code đang thay đổi.

Một cách tiếp cận thực tế là **thiết lập baseline** hoặc dùng **cơ chế đối chiếu kết quả** phù hợp với analyzer. Baseline ghi nhận trạng thái đã biết tại một mốc xác định; lần quét sau được so sánh với mốc ấy để nhận ra finding mới, finding đã biến mất và finding thay đổi. Nhờ vậy, nhóm có thể kiểm soát chất lượng code mới trong khi xử lý dần nợ kỹ thuật cũ.

Bài học **“Dùng baseline hoặc cơ chế đối chiếu phù hợp với công cụ”** thuộc chương **Áp dụng dự án cũ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Module tập trung vào nguyên lý phân tích tĩnh mã nguồn và bytecode Java, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời hướng dẫn đọc cảnh báo, nhận diện false positive và tích hợp analyzer vào IDE, build, CI.

Mục tiêu không phải làm cho danh sách cảnh báo biến mất. Mục tiêu là tạo ra một quy trình có thể trả lời rõ: **đâu là vấn đề đã tồn tại ở mốc ban đầu, đâu là vấn đề mới xuất hiện, đâu là vấn đề đã được sửa và đâu là phần chưa đủ dữ liệu để so sánh**.

Sau bài học, bạn có thể:

- Phân biệt baseline, suppression, diff report và quality gate cho code mới.
- Chọn cơ chế baseline native, đối chiếu report hoặc cấu hình suppression theo khả năng thực tế của tool.
- Xây dựng baseline gắn với commit, phiên bản analyzer, ruleset và phạm vi quét.
- Ghép finding qua các lần chạy bằng fingerprint ổn định thay vì chỉ dựa vào số dòng.
- Xử lý finding mới, đã biết, đã sửa, tái xuất hiện, đổi severity và chưa xác định.
- Tích hợp đối chiếu vào Gradle/Maven và CI mà vẫn giữ full scan cùng bằng chứng.
- Tránh làm baseline phình to, bị ghi đè từ pull request hoặc biến thành danh sách miễn trừ vô thời hạn.
- Triển khai dần trên dự án cũ và theo dõi việc giảm nợ kỹ thuật.

## 1. Vì sao dự án cũ cần baseline?

Một codebase lâu năm có thể chứa nhiều module, nhiều thế hệ API, thư viện nội bộ, mã được sinh tự động và những khu vực ít được bảo trì. Khi bật một bộ rule mới, analyzer có thể tìm ra hàng trăm hoặc hàng nghìn finding. Nếu mọi finding đều lập tức làm build thất bại, nhóm khó phân biệt thay đổi mới với nợ kỹ thuật đã tích lũy.

Ví dụ, lần quét đầu tiên có thể phát hiện:

- Một số dereference có nguy cơ null.
- Các đường dữ liệu từ request đến SQL sink.
- Resource chưa được đóng trên một nhánh exception.
- Vi phạm quy ước đặt tên hoặc độ phức tạp.
- Cảnh báo trong generated source hoặc mã vendor.
- Finding đã được sửa nhưng report cũ còn sót lại.
- Cảnh báo chưa đủ ngữ cảnh để xác định đúng hay sai.

Baseline giúp nhóm **chụp lại trạng thái đã quan sát tại một mốc**. Trong các lần chạy tiếp theo, hệ thống có thể tập trung vào finding mới hoặc finding thay đổi. Nhóm vẫn nhìn thấy nợ kỹ thuật cũ trong báo cáo tổng hợp và có thể lập kế hoạch xử lý dần.

### Baseline không phải bằng chứng code cũ an toàn

Nếu một finding được đưa vào baseline, điều đó chỉ có nghĩa finding đã tồn tại tại mốc ghi nhận và được quản lý theo policy. Nó không có nghĩa:

- Finding đã được xác minh là false positive.
- Finding không còn nguy hiểm.
- Finding được miễn sửa vĩnh viễn.
- Toàn bộ code cũ đã được analyzer kiểm tra đầy đủ.
- Những module bị bỏ qua đã sạch.

Một baseline tốt là **mốc so sánh và sổ theo dõi nợ**, không phải giấy chứng nhận an toàn.

## 2. Phân biệt bốn cơ chế thường bị gọi chung là baseline

Trong thực tế, các nhóm thường dùng từ “baseline” cho nhiều cơ chế khác nhau. Cần phân biệt để tránh cấu hình sai:

| Cơ chế | Nó làm gì? | Finding cũ có còn trong dữ liệu không? | Tác dụng chính |
| --- | --- | --- | --- |
| **Baseline snapshot** | Lưu danh sách finding tại một commit/mốc | Có, trong snapshot hoặc inventory | So sánh kết quả giữa các lần chạy |
| **New-code/diff gate** | Chỉ đánh giá finding mới hoặc phần code thay đổi | Có thể vẫn hiển thị ở báo cáo full scan | Không để nợ cũ chặn mọi thay đổi mới |
| **Suppression/exclusion** | Yêu cầu analyzer bỏ qua finding, rule hoặc vùng code cụ thể | Thường bị loại khỏi output theo cấu hình | Xử lý trường hợp đã xác minh hoặc phạm vi không áp dụng |
| **Report comparison** | Ghép report hiện tại với report trước bằng identity/fingerprint | Có trong cả hai report nếu còn tồn tại | Tìm new, unchanged, resolved, changed |

Các cơ chế này có thể phối hợp, nhưng không thay thế nhau hoàn toàn.

### Ví dụ về sự khác biệt

Giả sử Checkstyle báo một vi phạm quy tắc đặt tên trong class cũ:

- **Baseline snapshot:** lưu finding để lần sau nhận ra đây là finding đã tồn tại.
- **New-code gate:** không chặn pull request nếu vi phạm nằm ngoài phần code mới theo định nghĩa của gate.
- **Suppression:** cấu hình bỏ qua đúng finding hoặc vùng được cho phép; việc này cần lý do và phạm vi rõ.
- **Report comparison:** ghép finding của lần chạy mới với finding cũ để xác định nó còn tồn tại hay đã biến mất.

Nếu dùng suppression thay cho baseline, finding có thể biến mất khỏi report và nhóm mất khả năng theo dõi nó. Nếu chỉ dùng new-code gate, nhóm vẫn cần full scan hoặc dashboard để quản lý nợ cũ.

## 3. Xác định mục tiêu trước khi chọn cơ chế

Không nên bắt đầu bằng việc tìm một file có tên baseline.xml. Hãy xác định nhóm muốn giải quyết vấn đề nào:

| Mục tiêu | Cơ chế phù hợp thường gặp | Câu hỏi cần trả lời |
| --- | --- | --- |
| Không cho code mới thêm finding | New-code/diff gate hoặc report comparator | “Mới” được xác định theo commit, branch hay thời gian? |
| Theo dõi nợ kỹ thuật hiện có | Baseline snapshot và inventory | Finding cũ có owner, severity và trạng thái không? |
| Bỏ qua một finding đã xác minh là không áp dụng | Suppression có phạm vi hẹp | Có bằng chứng, lý do và thời hạn review không? |
| So sánh sau khi nâng analyzer | Hai lần chạy có metadata tương thích hoặc migration baseline | Finding mới do code hay do rule/model thay đổi? |
| Phát hiện finding đã sửa rồi tái xuất hiện | Fingerprint và lịch sử finding | Identity có ổn định qua rename/refactor không? |
| Xác minh module đã quét đầy đủ | Scan manifest và completeness gate | Có module/task nào skipped hoặc timeout không? |

Một dự án có thể cần nhiều cơ chế: new-code gate để bảo vệ thay đổi mới, snapshot để quản lý nợ cũ và suppression cho các ngoại lệ thực sự cần thiết.

## 4. Quy trình tạo baseline ban đầu

Baseline chỉ hữu ích khi lần quét ban đầu có thể tái hiện và phạm vi rõ ràng.

### Bước 1 — Chốt mốc code

Chọn commit đại diện cho trạng thái dự án mà nhóm muốn bắt đầu quản lý. Ghi commit SHA đầy đủ, branch, thời điểm và trạng thái working tree. Không tạo baseline từ một workspace chứa thay đổi chưa commit mà không ghi nhận.

Nếu dự án có nhiều nhánh release, cần quyết định baseline chung hay baseline riêng theo nhánh. Không tự ghép finding từ các nhánh có lịch sử khác nhau.

### Bước 2 — Cố định môi trường phân tích

Ghi lại:

- JDK và Java language level.
- Gradle Wrapper hoặc Maven version.
- Phiên bản analyzer và plugin.
- Ruleset, custom rule và hash của cấu hình.
- Dependency/classpath được dùng.
- Module, source set, generated source và exclusions.
- Entry points, source/sink model và framework summaries.
- Timeout, memory budget và chế độ interprocedural nếu có.

Nếu lần chạy không resolve được dependency hoặc thiếu bytecode, không được xem đó là baseline đầy đủ.

### Bước 3 — Chạy full scan

Chạy các task cần thiết trên toàn bộ scope đã chọn. Lưu raw report, log, exit code, scan manifest và artifact. Phân biệt:

- Analyzer hoàn tất và có finding.
- Analyzer hoàn tất nhưng không có finding.
- Task bị skip.
- Module không compile được.
- Analyzer timeout hoặc crash.
- Report được tạo nhưng upload thất bại.

Chỉ baseline hóa những kết quả có trạng thái và scope đủ rõ. Phần chưa quét phải được ghi riêng là incomplete.

### Bước 4 — Review và phân loại

Không nên mặc định mọi finding ở lần chạy đầu tiên đều là nợ kỹ thuật hợp lệ. Phân loại ít nhất:

- **Confirmed issue:** có bằng chứng đây là lỗi hoặc vi phạm thật.
- **Needs review:** chưa đủ dữ liệu.
- **Accepted exception:** có lý do nghiệp vụ/kỹ thuật được phê duyệt.
- **False positive:** claim của rule đã được chứng minh không đúng trong phạm vi.
- **Out of scope:** mã hoặc rule không thuộc phạm vi policy, có lý do cụ thể.

Có thể lưu tất cả finding trong snapshot, nhưng disposition cần riêng. Nếu chưa review, hãy giữ nhãn unknown thay vì tự động chấp nhận.

### Bước 5 — Phê duyệt và khóa mốc

Sau khi kiểm tra phạm vi và các finding, lưu baseline cùng metadata vào version control hoặc nơi lưu trữ có kiểm soát. Ghi ai phê duyệt, commit nào được dùng và quy tắc cập nhật. Từ thời điểm này, pull request không được tự ý thay baseline để làm biến mất finding mới.

## 5. Baseline cần chứa những thông tin nào?

Một file baseline không nên chỉ là danh sách dòng cảnh báo. Nó cần đủ thông tin để xác định lần quét và so sánh về sau.

| Trường | Mục đích |
| --- | --- |
| baseline_id | Định danh snapshot |
| created_at | Thời điểm tạo |
| source_commit | Commit được phân tích |
| analyzer / analyzer_version | Công cụ và phiên bản |
| plugin_version | Phiên bản tích hợp build nếu có |
| ruleset_id / ruleset_hash | Bộ rule và cấu hình |
| jdk | Môi trường Java |
| scope | Module, source set, entrypoint và exclusions |
| scan_status | Completed, partial, failed hoặc trạng thái tương đương |
| report_format | XML, JSON, SARIF hoặc định dạng tool |
| finding_identity | Fingerprint/khóa ghép finding |
| disposition | Issue, accepted exception, false positive, needs review |
| owner / review_due | Người chịu trách nhiệm và thời hạn nếu có |

Ví dụ manifest minh họa:

```yaml
baseline:
  id: "java-static-analysis-main-2026-04"
  source_commit: "0123456789abcdef0123456789abcdef01234567"
  created_at: "2026-04-15T10:30:00Z"
  analyzer:
    name: "ExampleAnalyzer"
    version: "5.2.1"
    plugin_version: "2.4.0"
  ruleset:
    id: "company-java-security"
    hash: "sha256:REPLACE_WITH_REAL_HASH"
  environment:
    jdk: "21"
    build_tool: "Gradle Wrapper"
  scope:
    modules:
      - "api"
      - "service"
      - "worker"
    source_sets:
      - "main"
    generated_sources: "excluded"
  scan:
    status: "COMPLETED"
    expected_modules: 3
    completed_modules: 3
    report_format: "SARIF"
  findings:
    - fingerprint: "REPLACE_WITH_TOOL_FINGERPRINT"
      rule_id: "JAVA-NULL-001"
      module: "service"
      path: "src/main/java/example/UserService.java"
      symbol: "UserService.load"
      severity: "MEDIUM"
      disposition: "NEEDS_REVIEW"
      owner: "service-team"
```

Các giá trị trong manifest là ví dụ. Không dùng commit, fingerprint hoặc hash giả làm dữ liệu thật. Schema baseline thực tế phụ thuộc tool hoặc comparator mà dự án chọn; ví dụ trên chỉ minh họa các thông tin nên quản lý.

## 6. Ghép finding qua nhiều lần chạy

Cốt lõi của đối chiếu là xác định một finding ở lần chạy mới có phải cùng một finding đã tồn tại trong baseline hay không. Đây là bài toán **identity matching**.

### Không nên chỉ dùng số dòng

Giả sử finding nằm ở dòng 120. Sau khi thêm import hoặc comment, nó chuyển xuống dòng 128. Nếu khóa định danh chỉ là file cộng line, comparator có thể xem đây là finding mới dù code không thay đổi về ý nghĩa.

Ngược lại, hai finding khác nhau có thể cùng nằm ở một dòng nhưng thuộc hai rule khác nhau. Vì thế, khóa ghép cần nhiều yếu tố.

### Những thành phần có thể tạo fingerprint

- Rule ID hoặc rule category ổn định.
- Module và đường dẫn tương đối trong repository.
- Tên class, method hoặc symbol.
- Vị trí code đã chuẩn hóa.
- Loại sink/source hoặc property bị vi phạm.
- Fingerprint do analyzer cung cấp.
- Một phần code flow hoặc trace đã chuẩn hóa nếu định dạng hỗ trợ.

Ví dụ khóa ghép khái niệm:

```text
finding identity =
  analyzer family
  + rule id
  + module
  + normalized source path
  + enclosing symbol
  + stable finding fingerprint
```

Đây không phải công thức bắt buộc. Hãy ưu tiên fingerprint chính thức của analyzer nếu nó được thiết kế để ổn định qua các lần chạy. Nếu tool chỉ cung cấp vị trí, comparator có thể cần heuristic và phải biểu diễn mức tin cậy của việc ghép.

### Ghép chính xác và ghép gần đúng

| Kiểu ghép | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Exact match** | Cùng fingerprint, rule và module | Có thể đánh dấu unchanged |
| **Relocated match** | Cùng rule/symbol, vị trí thay đổi do dòng code dịch chuyển | Có thể xem là finding đã biết nếu đủ bằng chứng |
| **Renamed/moved match** | File hoặc class được đổi tên nhưng code flow tương đương | Cần heuristic hoặc review |
| **Ambiguous match** | Nhiều finding mới có thể ghép với một finding cũ | Giữ unknown, không tự kết luận |
| **No match** | Không tìm thấy finding tương ứng | Có thể là new, nhưng cần kiểm tra scope và version |

Không nên tự động đánh dấu resolved chỉ vì không tìm thấy fingerprint cũ. Finding có thể biến mất vì analyzer không chạy module, rule bị tắt hoặc code không được đưa vào scope.

## 7. Phân loại kết quả sau khi đối chiếu

Một comparator hữu ích nên tạo các trạng thái rõ ràng:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **NEW** | Finding không khớp baseline trong scope tương thích | Review và áp dụng policy cho finding mới |
| **UNCHANGED** | Finding đã biết vẫn tồn tại | Theo dõi nợ cũ và owner |
| **RESOLVED** | Finding cũ không còn sau lần quét tương đương và đầy đủ | Ghi nhận debt burn-down |
| **REINTRODUCED** | Finding đã được đánh dấu resolved nhưng xuất hiện lại | Xem như regression |
| **CHANGED** | Finding đã biết nhưng severity, trace hoặc vị trí thay đổi đáng kể | Review tác động |
| **ESCALATED** | Severity hoặc mức rủi ro tăng theo policy | Áp dụng gate phù hợp |
| **UNKNOWN** | Không đủ cơ sở ghép hoặc so sánh | Không tự động pass |
| **NOT_SCANNED** | Module/rule/path không được phân tích trong lần chạy hiện tại | Đánh dấu incomplete |

### Ví dụ

Baseline có một finding SQL injection ở OrderRepository.findByName. Lần chạy mới có các kết quả:

- Finding SQL cũ vẫn xuất hiện với fingerprint tương ứng: **UNCHANGED**.
- Một method mới nối input vào query: **NEW**.
- Finding resource leak cũ biến mất sau khi method được chuyển sang try-with-resources và scan đầy đủ: **RESOLVED**.
- Finding nullness đã resolved xuất hiện lại sau một refactor: **REINTRODUCED**.
- Một finding cũ chuyển từ Medium lên High do đường gọi mới tới endpoint public: **ESCALATED**.
- Module worker timeout: finding cũ ở module đó là **UNKNOWN/NOT_SCANNED**, không phải **RESOLVED**.

## 8. Điều kiện để công nhận một finding đã resolved

Đây là điểm rất dễ sai. Một finding chỉ nên được đánh dấu resolved khi có đủ bằng chứng rằng **lần quét mới đã kiểm tra đúng phạm vi và finding không còn**.

Cần xác minh:

1. Module và source set tương ứng đã được quét.
2. Rule vẫn bật và có cùng ý nghĩa hoặc có mapping tương đương.
3. Analyzer hoàn tất, không timeout hoặc crash.
4. Classpath/bytecode hợp lệ và thuộc commit hiện tại.
5. File không bị exclude hoặc đổi tên khiến comparator mất dấu.
6. Report parse thành công.
7. Baseline và report hiện tại có metadata tương thích.

Nếu bất kỳ điều kiện nào chưa đạt, trạng thái phù hợp có thể là **UNKNOWN**, **NOT_SCANNED** hoặc **INCOMPATIBLE_BASELINE**.

### Ví dụ: không có report vì compile thất bại

Một finding SpotBugs cũ ở module service không xuất hiện trong lần chạy mới. Nhưng compileJava thất bại, task SpotBugs bị skip. Kết quả không phải RESOLVED; đó là NOT_SCANNED. Khi compile thành công và SpotBugs hoàn tất trên bytecode mới, comparator mới có thể đánh giá lại finding.

## 9. Chọn baseline native của tool khi có thể

Một số công cụ cung cấp cơ chế theo dõi finding cũ/mới, baseline file, new-code period hoặc quality gate theo thay đổi. Ưu tiên tính năng native khi nó đáp ứng được:

- Finding identity đủ ổn định.
- Có cách xác định new code rõ ràng.
- Phạm vi module và branch được hỗ trợ.
- Có report hoặc API để audit.
- Có hành vi xác định khi task partial/fail.
- Có thể lưu metadata/version.
- Có thể tái tạo kết quả trong CI.

Trước khi bật, hãy kiểm tra tài liệu của **đúng phiên bản plugin/server**. Tên gọi và hành vi của baseline có thể khác nhau giữa các sản phẩm và phiên bản.

### New Code period không nhất thiết là snapshot report

Một số nền tảng định nghĩa “new code” dựa trên thời điểm, nhánh tham chiếu hoặc mốc phân tích. Đây là cách gate theo code mới, nhưng không nhất thiết tạo một inventory finding đầy đủ có thể tải xuống và đối chiếu độc lập.

Nếu cần quản lý nợ kỹ thuật, hãy xác minh có thể truy vấn finding cũ, trạng thái resolved, owner và lịch sử hay không. Nếu không, cần thêm report archive hoặc inventory riêng.

## 10. Khi tool không có baseline native: đối chiếu report

Nếu analyzer xuất XML, JSON hoặc SARIF nhưng không có tính năng baseline, nhóm có thể lưu report theo commit rồi chạy comparator.

Luồng tổng quát:

```mermaid
flowchart TD
    A["Checkout commit và cấu hình cố định"] --> B["Build và chạy full analysis"]
    B --> C["Validate scope và report"]
    C --> D["Lấy baseline đã được phê duyệt"]
    D --> E["Match finding bằng fingerprint"]
    E --> F["Phân loại NEW / UNCHANGED / RESOLVED / UNKNOWN"]
    F --> G["Áp dụng policy cho finding mới và thay đổi"]
    G --> H["Lưu report, diff và manifest"]
    H --> I["Cập nhật baseline trên nhánh chính sau review"]
```

Comparator cần làm rõ:
- Report đầu vào có cùng tool/rule/scope không?
- Finding có fingerprint chính thức không?
- Nếu không, heuristic ghép dựa trên trường nào?
- Ngưỡng confidence cho relocated match là gì?
- Một finding cũ ghép được với nhiều finding mới thì xử lý sao?
- Module bị thiếu có được đánh dấu NOT_SCANNED không?
- Ai được quyền chấp nhận baseline mới?

### SARIF fingerprint

SARIF có thể mang fingerprint do tool cung cấp để giúp nhận diện kết quả giữa các lần chạy. Tuy nhiên, không phải mọi analyzer đều tạo fingerprint, và fingerprint giữa các tool không nhất thiết tương thích. Hãy dùng fingerprint theo đúng semantics mà tool công bố; không giả định mọi trường partialFingerprints đều có thể thay thế trực tiếp cho nhau.

Nếu report không có fingerprint ổn định, comparator có thể xây khóa riêng từ rule, path, symbol và location, nhưng phải xem đây là heuristic. Lưu confidence và các trường dùng để ghép để reviewer kiểm tra.

## 11. Suppression là ngoại lệ có chủ đích, không phải baseline thay thế

Suppression yêu cầu analyzer bỏ qua một rule hoặc finding cụ thể. Nó có thể phù hợp khi:
- Finding đã được chứng minh là false positive.
- Rule không áp dụng với một API hoặc module theo contract đã xác minh.
- Generated/vendor code nằm ngoài phạm vi quản lý.
- Một ngoại lệ tạm thời đã được phê duyệt và có kế hoạch xử lý.

Một suppression tốt cần có:
- Rule ID hoặc finding identity cụ thể.
- File, symbol hoặc scope hẹp nhất có thể.
- Lý do kỹ thuật có thể kiểm chứng.
- Người phê duyệt/owner.
- Ngày tạo và thời hạn review.
- Ticket hoặc bằng chứng liên quan.
- Phạm vi phiên bản nếu ngoại lệ chỉ áp dụng trong một thời gian.

### Ví dụ suppression có giải thích

```java
@SuppressWarnings("ExampleAnalyzer:KnownContract")
static InputStream openForCaller(Path path) throws IOException {
    // Ownership is transferred to the caller by this API contract.
    return Files.newInputStream(path);
}
```

Tên annotation và rule trong ví dụ là minh họa; cú pháp suppression phải theo analyzer thật. Comment giải thích ownership contract giúp reviewer hiểu vì sao finding được xử lý. Nếu caller không đóng resource, suppression ở callee có thể che một leak thật ở cấp hệ thống.

### Tránh suppression rộng

Các kiểu cấu hình nguy hiểm:
- Tắt toàn bộ rule category vì có nhiều cảnh báo.
- Exclude cả package lớn mà không biết nội dung.
- Suppress theo tên file quá chung.
- Đưa một finding UNKNOWN vào suppression như thể đã xác minh.
- Không có owner hoặc review date.
- Dùng suppression để làm giảm số finding dashboard.

Suppression loại finding khỏi output hoặc thay đổi cách tool xử lý nó. Vì vậy, hãy lưu suppression inventory và review định kỳ.

## 12. Phân biệt baseline với danh sách false positive

Một baseline có thể chứa nhiều loại finding, kể cả những finding chưa được review. Danh sách false positive chỉ nên chứa các trường hợp đã có bằng chứng cho thấy claim của rule không đúng.

| Finding | Baseline | False-positive suppression |
| --- | --- | --- |
| Bug thật tồn tại từ trước | Có thể có | Không |
| Finding chưa review | Có thể có, disposition NEEDS_REVIEW | Không |
| False positive đã xác minh | Có thể được ghi trong lịch sử | Có thể có, theo policy |
| Finding đã resolved | Giữ trong lịch sử để theo dõi | Không cần suppression đang hoạt động |
| Ngoại lệ nghiệp vụ được phê duyệt | Có thể có | Có thể có nếu tool cần bỏ qua |
| Module chưa scan | Không được ghi thành finding sạch | Không |

Nếu đưa mọi finding cũ vào suppression, nhóm sẽ không biết bao nhiêu nợ kỹ thuật còn tồn tại và không thể đo debt burn-down.

## 13. Tích hợp vào Gradle

Với Gradle, cách triển khai tùy plugin. Có thể có task native để so sánh, hoặc cần một bước riêng đọc report. Dù cách nào, nên giữ hai luồng:

- **Full analysis:** chạy các analyzer trên toàn bộ scope hợp lệ để có inventory.
- **New/changed gate:** đánh giá finding mới hoặc finding thay đổi theo baseline được phê duyệt.

Ví dụ cấu trúc task khái niệm:

```text
./gradlew clean
./gradlew --continue check
./gradlew collectStaticAnalysisReports
./gradlew compareWithApprovedBaseline
./gradlew verifyNewFindings
```

Tên task collectStaticAnalysisReports, compareWithApprovedBaseline và verifyNewFindings chỉ là tên minh họa, không phải task mặc định của Gradle. Dự án phải cấu hình task thực tế theo plugin và comparator đang dùng.

### Vị trí lưu baseline

Có thể lưu file baseline trong repository:

```text
quality/
  baseline/
    static-analysis-main.json
  reports/
    raw/
    diff/
  config/
    analyzer-rules.xml
```

Hoặc lưu snapshot trong artifact store có versioning. Chọn cách phù hợp với chính sách review, retention và kích thước report. Nếu baseline nằm trong repository, mọi thay đổi phải đi qua pull request và có người review.

### Không để task comparator che lỗi analyzer

Nếu analyzer crash nhưng comparator nhận được report rỗng, comparator có thể kết luận mọi finding cũ đã resolved. Cần có dependency/manifest để comparator chỉ chạy khi:
- Analyzer task đã hoàn tất.
- Report hợp lệ.
- Scope tương thích.
- Không có module bắt buộc bị skip.
- Baseline đã được xác minh.

Nếu không đạt, comparator trả trạng thái INCOMPLETE hoặc INCOMPATIBLE, không trả pass.

## 14. Tích hợp vào Maven

Với Maven, có thể đặt các bước ở profile hoặc plugin riêng:

```bash
mvn -B clean verify
mvn -B -Pstatic-analysis-report report
mvn -B -Pstatic-analysis-compare compare
```

Các goal report và compare là placeholder minh họa. Không có một goal Maven chuẩn chung cho mọi analyzer. Kiểm tra plugin nào tạo report, phase nào chạy và liệu goal report có được gọi sau khi lifecycle thất bại hay không.

Với multi-module reactor:
- Lưu report theo từng module.
- Ghi rõ module nào đã chạy và module nào bị skip.
- Không gộp output cùng tên từ nhiều module.
- Chỉ so sánh module có scope tương thích.
- Không đánh dấu finding resolved ở module không được build/scan.
- Dùng --fail-at-end khi muốn Maven tiếp tục các project độc lập phù hợp; vẫn giữ final failure nếu có task thất bại.

### Không dùng --fail-never để cập nhật baseline

Nếu build thất bại nhưng lệnh được cấu hình để không làm reactor trả failure, bước cập nhật baseline có thể vô tình nhận một kết quả không đầy đủ. Tách việc thu thập report khỏi quyền phê duyệt baseline. Một lần scan lỗi không được trở thành mốc chuẩn mới.

## 15. CI cho pull request: so với baseline đã được tin cậy

Một pipeline PR thường nên so kết quả của commit đề xuất với baseline đã được phê duyệt trên nhánh đích hoặc với mốc tham chiếu được tổ chức quy định.

Luồng khái niệm:

1. Checkout commit PR và lấy đúng baseline của nhánh đích.
2. Khôi phục tool version, ruleset và cấu hình đã pin.
3. Build và chạy analyzer trên scope yêu cầu.
4. Xác minh report và scan completeness.
5. So finding hiện tại với baseline.
6. Hiển thị finding mới, finding thay đổi và các finding cũ còn tồn tại.
7. Áp dụng quality gate cho finding mới hoặc finding tăng mức rủi ro.
8. Upload raw report, diff và metadata.
9. Chỉ cập nhật baseline sau khi thay đổi được review và merge vào nhánh chuẩn.

### PR không được tự nâng baseline để hợp thức hóa finding mới

Nếu PR tự sinh baseline từ chính code đang kiểm tra rồi comparator so report với baseline đó, mọi finding có thể bị xem là cũ. Đây là lỗi cấu hình nghiêm trọng.

Baseline tham chiếu phải đến từ một mốc **được tin cậy trước PR**, chẳng hạn commit của nhánh đích. Thay đổi baseline trong PR cần review riêng, và comparator phải chứng minh baseline được tạo từ mốc nào.

### Nhánh release và nhánh phát triển

Nếu nhánh release có cấu hình hoặc dependency khác nhánh chính, baseline chung có thể không phù hợp. Có thể dùng baseline riêng theo nhánh hoặc theo profile, nhưng cần tránh tạo quá nhiều bản sao không thể bảo trì.

Ghi rõ:
- Baseline ID và branch.
- Commit ancestor hoặc reference commit.
- Analyzer/ruleset identity.
- Cách xử lý merge và cherry-pick.
- Thời điểm baseline được đồng bộ.

## 16. Xử lý rename, move và refactor

Khi file đổi tên hoặc method được tách/gộp, fingerprint có thể thay đổi dù vấn đề logic vẫn tồn tại. Comparator có thể tạo:
- Finding cũ biến mất.
- Finding mới xuất hiện ở file khác.
- Hai finding có vẻ liên quan.
- Một finding bị nhân đôi sau refactor.

Không nên tự động kết luận bug đã sửa chỉ vì vị trí cũ không còn.

### Quy trình xử lý finding sau refactor

1. Kiểm tra diff code và lịch sử rename.
2. Xem rule ID, symbol, source/sink và code flow.
3. Kiểm tra finding mới có cùng claim với finding cũ không.
4. Nếu ghép chắc chắn, đánh dấu relocated/unchanged.
5. Nếu không đủ bằng chứng, giữ cả hai ở trạng thái pending hoặc yêu cầu review.
6. Chỉ đánh dấu resolved khi scan đầy đủ và claim cũ thực sự không còn.

### Fingerprint quá chặt và quá lỏng

- Quá chặt: thay đổi dòng hoặc tên file khiến finding cũ bị coi là NEW.
- Quá lỏng: nhiều finding khác nhau bị ghép nhầm, khiến finding mới không được gate.
- Chỉ dùng rule ID: mọi finding cùng rule có thể bị nhập làm một.
- Chỉ dùng file path: hai rule khác nhau trong cùng file có thể bị nhập.

Cần cân bằng identity và lưu thông tin đủ để điều tra các trường hợp ambiguous.

## 17. Khi nâng phiên bản analyzer hoặc ruleset

Nâng tool có thể làm số finding tăng/giảm dù code không đổi. Nguyên nhân có thể là:
- Rule mới được bật mặc định.
- Rule cũ thay đổi semantics.
- Engine cải thiện call graph hoặc data-flow.
- Framework summary được bổ sung.
- Severity mapping thay đổi.
- Fingerprint format thay đổi.
- Parser/compiler model thay đổi.
- Bug trong analyzer được sửa.

Không nên so sánh trực tiếp hai report có cấu hình khác nhau rồi gán mọi chênh lệch cho code.

### Quy trình nâng cấp an toàn

1. Lưu baseline và report của phiên bản cũ.
2. Chạy phiên bản mới trên cùng commit và scope.
3. Phân loại chênh lệch do rule, model, fingerprint và code.
4. Review finding mới có impact cao.
5. Cập nhật mapping rule nếu ID/semantics thay đổi.
6. Tạo baseline mới có version và lý do rõ.
7. Giữ lịch sử baseline cũ để audit và rollback.
8. Chạy regression benchmark để xác minh tool không mất khả năng phát hiện quan trọng.

### Không tự động chấp nhận toàn bộ finding mới sau upgrade

Nếu nâng tool rồi cập nhật baseline từ report mới mà không review, một nhóm finding bảo mật mới có thể bị đưa vào debt cũ ngay lập tức. Có thể tạo **migration baseline** ở chế độ đánh giá, nhưng phải có người xem diff và chấp nhận từng nhóm thay đổi theo policy.

## 18. Quản lý nợ kỹ thuật theo thời gian

Baseline chỉ có giá trị dài hạn nếu finding cũ được theo dõi và giảm dần.

Một inventory có thể bổ sung:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| first_seen | Lần đầu finding xuất hiện |
| last_seen | Lần gần nhất còn tồn tại |
| owner | Team/người xử lý |
| severity | Mức độ theo policy hiện tại |
| disposition | Issue, accepted, needs review, false positive |
| ticket | Liên kết công việc |
| target_date | Hạn xử lý |
| exception_expires_at | Hạn ngoại lệ nếu có |
| status | Open, in progress, resolved, reopened |

### Chia debt theo mức rủi ro

Không phải mọi finding cũ đều có mức ưu tiên như nhau. Có thể đặt policy:

| Nhóm | Cách quản lý gợi ý |
| --- | --- |
| Critical security | Điều tra ngay; không mặc định grandfather chỉ vì đã nằm trong baseline |
| High security | Owner và kế hoạch xử lý có thời hạn |
| Medium | Lập backlog, ưu tiên theo exposure và khả năng khai thác |
| Low/style | Xử lý theo module hoặc trong thay đổi liên quan |
| Confirmed false positive | Suppression hẹp, có bằng chứng và review |
| Unknown | Giữ trạng thái cần review; không biến thành accepted |

Baseline không được trở thành lý do để bỏ qua một lỗ hổng nghiêm trọng đã biết. Policy có thể cho phép quản lý nợ cũ theo quy trình, nhưng ngoại lệ phải được người có thẩm quyền chấp nhận và có biện pháp giảm thiểu.

### Đo debt burn-down

Theo dõi:
- Tổng finding theo severity và rule.
- Finding mới theo tuần/release.
- Finding đã resolved.
- Finding tái xuất hiện.
- Finding pending review.
- Ngoại lệ sắp hết hạn.
- Tuổi trung vị và tuổi cao nhất của debt.
- Tỷ lệ module có scan hoàn chỉnh.

Không chỉ đếm tổng số warning: khi analyzer đổi rule hoặc fingerprint, số lượng có thể biến động mà không phản ánh code tốt lên/xấu đi.

## 19. Cập nhật baseline có kiểm soát

Baseline là một artifact có ảnh hưởng tới quality gate. Quyền cập nhật cần rõ.

Một thay đổi baseline nên kèm:
- Lý do cập nhật.
- Source commit và report dùng để tạo.
- Tool/ruleset version.
- Diff baseline cũ và mới.
- Finding được thêm, bỏ, đổi severity hoặc disposition.
- Module/scope đã hoàn tất.
- Người review và phê duyệt.
- Ticket/owner cho debt mới nếu cần.

### Quy tắc cập nhật

- Chỉ tạo baseline từ scan hoàn tất theo scope đã công bố.
- Không cập nhật từ PR chưa được merge hoặc chưa được tin cậy.
- Không ghi đè baseline bằng report rỗng khi analyzer lỗi.
- Không xóa finding chỉ vì suppression mới được thêm mà không lưu lịch sử.
- Không thay đổi ruleset và baseline trong cùng một thay đổi khó review nếu không có giải thích.
- Giữ baseline trước đó để có thể truy vết.

Nếu dùng baseline file trong Git, yêu cầu review code ownership hoặc approval cho thư mục baseline. Nếu dùng server-side baseline, cần audit log và quyền cập nhật tương đương.

## 20. Khi baseline và report không tương thích

Comparator cần phát hiện trường hợp không thể so sánh an toàn.

| Vấn đề | Dấu hiệu | Hành động |
| --- | --- | --- |
| Analyzer khác phiên bản | Version metadata khác | Migration/rebaseline có review |
| Ruleset khác | Hash hoặc rule inventory khác | Tách chênh lệch rule khỏi chênh lệch code |
| Module thiếu | Scan manifest thiếu module | INCOMPLETE, không đánh dấu resolved |
| Source set khác | Main/test scope thay đổi | So phần giao nhau hoặc tạo baseline mới |
| JDK/classpath khác | Bytecode/type resolution khác | Chạy lại trong môi trường chuẩn |
| Report hỏng | XML/JSON/SARIF parse lỗi | Giữ raw, đánh dấu invalid |
| Fingerprint đổi format | Nhiều finding thành NEW | Dùng migration mapping, review mẫu |
| Branch không cùng lineage | Baseline không phải ancestor/reference phù hợp | Chọn lại mốc tham chiếu |
| Exclusion thay đổi | Một vùng biến mất khỏi report | Kiểm tra policy và scope trước khi kết luận |

Kết quả INCOMPATIBLE hoặc INCOMPLETE nên là trạng thái riêng. Không ép comparator trả PASS chỉ vì nó không tìm thấy finding mới.

## 21. Xử lý generated code và vendor code

Dự án cũ thường có mã sinh tự động hoặc thư viện được copy vào repository. Có thể cần loại chúng khỏi một số rule hoặc tách báo cáo.

Trước khi exclude:
- Xác định source root và cách build nhận diện generated source.
- Kiểm tra mã sinh có chứa code tùy chỉnh hay không.
- Xác định ai chịu trách nhiệm với vendor fork.
- Ghi phạm vi loại trừ và lý do.
- Đảm bảo exclusion không bao phủ nhầm code ứng dụng.
- Theo dõi thay đổi generator/template vì lỗi có thể nằm ở template thay vì output.

Exclusion làm thay đổi scope. Nếu một package được loại khỏi lần chạy mới, finding cũ ở đó không được đánh dấu resolved. Hãy ghi NOT_SCANNED hoặc OUT_OF_SCOPE theo policy và lưu lịch sử.

## 22. Quality gate cho code mới và finding cũ

Một gate thực tế có thể phân tách:

| Điều kiện | Hành động |
| --- | --- |
| Finding Critical mới đã xác minh | Chặn merge hoặc kích hoạt quy trình khẩn cấp |
| Finding High mới | Chặn hoặc yêu cầu security review theo policy |
| Finding Medium mới | Review, tạo ticket hoặc gate theo module |
| Finding Low mới | Ghi nhận và xử lý theo ngưỡng |
| Finding cũ không đổi | Không chặn mọi PR, nhưng tiếp tục theo dõi debt |
| Finding cũ tăng severity | Đánh giá lại như rủi ro mới |
| Finding cũ đã resolved rồi xuất hiện lại | Xử lý như regression |
| Scan incomplete | Không tuyên bố pass; yêu cầu chạy lại hoặc trạng thái review |
| Baseline không tương thích | Không tự động so sánh; yêu cầu migration/review |

### Gate theo finding mới không phải gate duy nhất

Nếu chỉ chặn finding mới, một lỗ hổng nghiêm trọng đã tồn tại trước baseline có thể tiếp tục tồn tại. Cần thêm policy cho:
- Critical/high debt đã biết.
- Finding có exploitability hoặc exposure thay đổi.
- Ngoại lệ quá hạn.
- Module chưa scan.
- Lỗi build/analyzer làm scan không hợp lệ.

New-code gate là cách giảm rủi ro phát sinh thêm debt, không phải thay thế quy trình xử lý lỗ hổng hiện hữu.

## 23. Các anti-pattern khi dùng baseline

| Anti-pattern | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Baseline mọi finding mà không review | False positive và lỗi thật cùng bị chấp nhận | Giữ disposition và ưu tiên review |
| Coi baseline là suppression | Mất khả năng theo dõi debt | Giữ snapshot riêng, suppression có lý do |
| Chỉ so số dòng | Finding dịch chuyển bị coi là mới | Dùng fingerprint/symbol/rule và heuristic có kiểm soát |
| Coi finding biến mất là resolved dù module skipped | Báo cáo sạch giả | Kiểm tra scan completeness và scope |
| PR tự tạo baseline mới | Finding mới được hợp thức hóa | Dùng baseline từ mốc tin cậy |
| Nâng tool và rebaseline ngay | Finding mới bị hấp thụ không review | Chạy migration diff và phê duyệt |
| Không pin ruleset | So sánh không tái lập | Ghi version và config hash |
| Suppress cả package vì noise | Che cả finding mới | Suppress hẹp theo rule/finding |
| Không có owner/deadline | Debt tồn tại vô hạn | Gắn owner và review date |
| Không giữ full scan | Không biết debt cũ còn tồn tại không | Duy trì full inventory định kỳ |
| Baseline từ scan partial | Module thiếu bị coi như sạch | Chỉ cập nhật từ scan đầy đủ |
| Không giữ lịch sử | Không biết finding đã tái xuất hiện | Lưu snapshots và lifecycle events |
| Cho finding Critical cũ miễn trừ | Rủi ro nghiêm trọng bị bỏ qua | Có gate/exception policy riêng |

## 24. Ví dụ: triển khai baseline cho dự án Java nhiều module

Giả sử dự án có ba module: api, service và worker.

Lần scan ban đầu:

```text
Commit: a1b2c3d4
Analyzer: ExampleAnalyzer 5.2.1
Ruleset: company-java-security@7
Scope: api/main, service/main, worker/main
Scan status: COMPLETED

api:
  12 findings (2 needs review, 10 accepted debt)
service:
  31 findings (8 needs review, 23 accepted debt)
worker:
  0 findings

Baseline ID: static-analysis-main-a1b2c3d4
```

Số liệu trên chỉ là minh họa. Sau đó pull request thay đổi service:

```text
Current commit: d5e6f7a8

Comparison:
  NEW: 2
  UNCHANGED: 29
  RESOLVED: 2
  REINTRODUCED: 0
  UNKNOWN: 0

New findings:
  - JAVA-SQL-004 in OrderRepository.search
  - JAVA-NULL-002 in CustomerMapper.map

Gate:
  FAIL (one new High security finding)
Baseline update:
  NOT_ALLOWED_FROM_PULL_REQUEST
```

Nhóm xử lý:
1. Điều tra finding SQL và sửa query.
2. Xác minh finding nullness với contract mapper.
3. Chạy lại toàn bộ scope.
4. Nếu finding SQL biến mất và scan hoàn tất, comparator đánh dấu resolved.
5. Merge PR; nhánh chuẩn cập nhật baseline theo quy trình.
6. Dashboard tiếp tục hiển thị debt còn lại và owner.

Ví dụ này cho thấy baseline giúp nhóm bảo vệ thay đổi mới trong khi vẫn giữ lịch sử nợ cũ.

## 25. Quy trình rollout trên dự án cũ

Có thể triển khai theo các giai đoạn:

### Giai đoạn A — Khảo sát

- Chọn module đại diện.
- Xác minh build và bytecode.
- Chạy analyzer ở chế độ không chặn.
- Lưu report và đánh giá mức noise.
- Xác định framework model và vùng không scan được.

### Giai đoạn B — Tạo baseline

- Chọn commit chuẩn.
- Pin tool, ruleset và JDK.
- Chạy full scan.
- Phân loại finding theo mức độ và độ tin cậy.
- Lưu snapshot cùng manifest.
- Review và phê duyệt baseline.

### Giai đoạn C — Bảo vệ code mới

- Tích hợp comparator vào PR.
- Lấy baseline từ nhánh đích.
- Gate finding mới theo severity/risk.
- Hiển thị finding cũ trong inventory.
- Không cho PR tự sửa baseline để bỏ qua finding.

### Giai đoạn D — Giảm debt

- Gán owner và deadline.
- Sửa finding theo module hoặc khu vực thay đổi.
- Theo dõi resolved/reintroduced.
- Review suppression hết hạn.
- Đặt mục tiêu debt burn-down thực tế.

### Giai đoạn E — Mở rộng và tái đánh giá

- Thêm module và source set.
- Bổ sung benchmark từ incident.
- Đánh giá lại sau upgrade analyzer.
- Kiểm tra scan completeness định kỳ.
- Điều chỉnh gate khi nhóm đã có dữ liệu vận hành.

Không cần bật mọi rule ở mức chặn ngay ngày đầu. Nhưng các rủi ro nghiêm trọng đã biết vẫn cần quy trình xử lý rõ ràng.

## 26. Xử lý tình huống thường gặp

### Baseline có 500 finding, lần chạy mới có 0

Đừng vội kết luận đã sửa hết. Kiểm tra:
- Analyzer có chạy không?
- Rule có còn bật không?
- Report có hợp lệ không?
- Source roots/module có còn trong scope không?
- Build có tạo bytecode mới không?
- Có thay đổi exclusions hoặc profile không?

Nếu không có bằng chứng scan đầy đủ, kết quả là incomplete hoặc incompatible.

### Sau khi đổi tên file, toàn bộ finding thành NEW

Kiểm tra fingerprint có chứa path tuyệt đối hoặc line number không. Xem tool có hỗ trợ stable fingerprint hoặc rename mapping. Nếu phải dùng comparator riêng, xây heuristic dựa trên rule, symbol, code flow và diff; review các trường hợp ghép gần đúng.

### Nâng analyzer làm finding tăng gấp đôi

So sánh hai version trên cùng commit, ruleset và scope nếu có thể. Phân loại:
- Rule mới.
- Rule semantics thay đổi.
- Model được mở rộng.
- Fingerprint thay đổi.
- Finding thực sự do code mới.
Chỉ cập nhật baseline sau khi review chênh lệch.

### Một finding cũ đã sửa nhưng vẫn xuất hiện

Kiểm tra report có thuộc commit mới không, class files có stale không, có module khác chứa code tương tự không và comparator có ghép sai fingerprint không. Chạy lại từ workspace sạch khi cần.

### Finding cũ biến mất vì module timeout

Đánh dấu NOT_SCANNED hoặc UNKNOWN, giữ finding cũ trong inventory. Không đánh dấu resolved.

### Baseline file bị conflict khi merge

Không giải quyết bằng cách chọn một phía và bỏ phần còn lại. Hợp nhất theo finding identity, giữ metadata branch/commit và chạy comparator trên merge commit. Sau đó review các finding new/resolved do hai nhánh thay đổi.

## 27. Bài tập thực hành

### Bài 1 — Baseline và suppression

Dự án có 800 finding từ lần quét đầu. Vì sao không nên tạo suppression cho cả 800 finding? Baseline và suppression phục vụ hai mục tiêu nào?

### Bài 2 — Finding mới

Một PR thêm method nối request parameter vào SQL. Finding mới không có trong baseline. Gate nên xử lý thế nào?

### Bài 3 — Module không được quét

Một finding cũ ở worker biến mất khỏi report vì task bị skip. Có thể đánh dấu resolved không? Vì sao?

### Bài 4 — Dòng code thay đổi

Finding chuyển từ dòng 100 sang dòng 108 sau khi thêm import. Vì sao comparator dựa trên file và line có thể phân loại sai?

### Bài 5 — Fingerprint

Nêu ít nhất bốn thành phần có thể dùng để ghép finding ổn định giữa hai lần chạy. Vì sao không nên chỉ dùng rule ID?

### Bài 6 — False positive chưa xác minh

Một finding cũ chưa được review. Có nên đưa nó vào suppression để giảm noise không? Trạng thái nào phù hợp hơn?

### Bài 7 — PR tự cập nhật baseline

Một pipeline tạo baseline mới từ commit PR rồi so report cùng commit với baseline ấy. Hậu quả là gì? Cần chọn baseline từ đâu?

### Bài 8 — Nâng phiên bản analyzer

Sau khi nâng analyzer, số finding tăng từ 100 lên 180 trên cùng commit. Có thể kết luận code xấu đi không? Hãy nêu quy trình kiểm tra.

### Bài 9 — Rename/refactor

Một class được tách thành hai class, finding cũ biến mất và hai finding mới xuất hiện. Comparator nên làm gì khi chưa đủ bằng chứng identity?

### Bài 10 — Scan partial

Analyzer timeout ở module cuối. Có được cập nhật baseline bằng report vừa tạo không? Vì sao?

### Bài 11 — Debt cũ có mức Critical

Một finding Critical đã tồn tại trước khi thiết lập baseline. New-code gate không phát hiện nó. Policy bổ sung nào cần có?

### Bài 12 — Suppression hết hạn

Một ngoại lệ được chấp nhận sáu tháng trước nhưng không còn owner. Cần xử lý thế nào?

### Bài 13 — Hai branch khác nhau

Release branch và main có dependency/ruleset khác nhau. Có nên dùng chung một baseline không? Điều kiện nào quyết định?

### Bài 14 — Đo debt burn-down

Tổng finding giảm từ 500 xuống 300 sau khi nâng analyzer và thay ruleset. Có thể báo nhóm đã sửa 200 lỗi không? Cần thêm dữ liệu gì?

### Gợi ý đáp án

1. Không. Baseline lưu trạng thái để đối chiếu và quản lý nợ; suppression yêu cầu tool bỏ qua finding cụ thể. Suppress toàn bộ sẽ che cả bug thật và làm mất khả năng theo dõi.
2. Đánh dấu NEW, kiểm tra rule/trace và áp dụng gate theo severity/risk. Với finding bảo mật High đã xác minh, chặn merge hoặc yêu cầu security review theo policy.
3. Không. Task skip nghĩa module không được phân tích; trạng thái phải là NOT_SCANNED/UNKNOWN, giữ finding cũ.
4. Vì line number thay đổi dù claim và code logic có thể không đổi. Comparator có thể tạo finding NEW giả hoặc bỏ ghép finding cũ.
5. Rule ID, module, path tương đối, enclosing symbol, location đã chuẩn hóa, source/sink hoặc fingerprint của tool. Chỉ dùng rule ID sẽ nhập nhiều occurrence cùng rule thành một.
6. Không. Giữ NEEDS_REVIEW/UNKNOWN trong baseline, gán owner và hạn review. Chỉ suppression khi đã chứng minh claim không áp dụng và có lý do.
7. Finding mới bị tự hợp thức hóa thành finding cũ, khiến gate vô hiệu. Dùng baseline đã phê duyệt từ nhánh đích hoặc reference commit tin cậy trước PR.
8. Không. Chạy cả hai version trên cùng commit/scope; so rule, model, severity, fingerprint và exclusions; review finding mới; migration/rebaseline có phê duyệt.
9. Đánh dấu ambiguous/unknown, giữ finding cũ trong lịch sử và yêu cầu review code flow/diff. Không tự động resolved hoặc ghép nếu confidence thấp.
10. Không. Baseline từ scan partial có thể làm mất finding của module chưa quét. Giữ trạng thái incomplete và chạy lại đầy đủ.
11. Có policy xử lý debt Critical/High đã biết, owner, deadline và exception có phê duyệt. Baseline không được miễn trừ rủi ro nghiêm trọng.
12. Tìm owner mới, đánh giá lại bằng chứng/điều kiện, gia hạn có phê duyệt hoặc gỡ suppression và xử lý finding. Ghi audit trail.
13. Chỉ dùng chung nếu commit lineage, tool/ruleset, dependency, scope và semantics tương thích. Nếu khác đáng kể, tạo baseline theo branch/profile và có quy trình đồng bộ.
14. Không. Cần chạy hai cấu hình trên cùng commit, so finding identity, rule changes, scan scope và resolved evidence. Chỉ finding được xác minh không còn mới được tính vào debt đã xử lý.

## 28. Checklist trước khi bật baseline gate trong CI

- [ ] Baseline gắn với commit và branch/reference rõ ràng.
- [ ] Analyzer, plugin, JDK, ruleset và dependency được ghi lại.
- [ ] Scope gồm module, source set, generated code và exclusions.
- [ ] Full scan đã hoàn tất trên phạm vi được công bố.
- [ ] Report được lưu và xác minh hợp lệ.
- [ ] Finding có fingerprint/identity đủ để đối chiếu.
- [ ] Finding chưa review giữ trạng thái unknown/needs review.
- [ ] False positive có bằng chứng và suppression hẹp.
- [ ] PR so với baseline đã được phê duyệt, không tự tạo baseline từ chính PR.
- [ ] Module skipped/timeout được đánh dấu incomplete, không resolved.
- [ ] Rule/version upgrade có migration review.
- [ ] Finding Critical/High cũ có policy xử lý riêng.
- [ ] Baseline update có diff, owner và approval.
- [ ] Lịch sử finding và baseline được giữ để audit.
- [ ] Debt burn-down, reintroduced và suppression expiry được theo dõi.
- [ ] CI vẫn lưu raw report, diff, log và scan manifest.

**Ghi nhớ:** Baseline giúp dự án Java cũ bắt đầu kiểm soát phân tích tĩnh mà không để toàn bộ nợ kỹ thuật làm tê liệt thay đổi mới. Hãy coi baseline là **snapshot có phiên bản và phạm vi**, dùng fingerprint để đối chiếu, phân biệt **NEW**, **UNCHANGED**, **RESOLVED**, **REINTRODUCED**, **UNKNOWN** và **NOT_SCANNED**. Chỉ đánh dấu finding đã sửa khi lần quét mới hoàn tất trên đúng module, rule và bytecode; không để pull request tự nâng baseline; không dùng suppression thay cho quản lý nợ; và tiếp tục gate riêng cho rủi ro nghiêm trọng đã biết. Một baseline đáng tin phải giúp nhóm nhìn thấy cả **nợ cũ, lỗi mới và phần chưa được kiểm tra**, đồng thời tạo đường đi có thể đo lường để giảm nợ kỹ thuật theo thời gian.
