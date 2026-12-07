# Kiểm chứng scanner đã phân tích đúng tập tệp thay vì chỉ chạy thành công

Một pipeline có thể hiện trạng thái **SUCCESS**, công cụ SAST trả mã thoát `0` và báo **0 findings**, nhưng kết quả vẫn vô nghĩa nếu bộ quét chỉ nhận một thư mục rỗng, bỏ qua module quan trọng hoặc không phân tích được ngôn ngữ của ứng dụng. Vì vậy, khi thiết lập SAST, câu hỏi phải là **“scanner đã phân tích những tệp và đường dữ liệu nào?”** trước khi hỏi **“scanner đã phát hiện bao nhiêu lỗ hổng?”**.

Bài thuộc chương **Thiết lập SAST** của module **DEVSECOPS_SAST_DAST**. Người học sẽ biết xác định tập tệp kỳ vọng, thu thập bằng chứng tập tệp thực sự được quét, phân biệt lỗi cấu hình với cảnh báo bảo mật, xử lý false positive/false negative do thiếu phạm vi và gắn phép kiểm chứng vào CI/CD bằng các công cụ như **Semgrep** và **CodeQL**. Kết quả SAST còn được đối chiếu với DAST (chẳng hạn OWASP ZAP) trên ứng dụng đang chạy, nhưng hai kỹ thuật có phạm vi quan sát khác nhau.

## 1. “Job chạy thành công” khác “đã kiểm thử mã nguồn”

Đầu tiên, phân biệt bốn loại kết luận:

| Mức xác nhận | Bằng chứng thường thấy | Có thể khẳng định | Chưa thể khẳng định |
|---|---|---|---|
| **1. Job đã chạy** | Runner khởi động và kết thúc bước gọi công cụ | Pipeline thực thi lệnh | Công cụ đã nhận đúng source |
| **2. Scanner đã hoàn thành** | Exit code, log phân tích, báo cáo JSON/SARIF | Một tác vụ phân tích hoàn tất theo cấu hình đã nhận | Mọi tệp dự kiến đều được phân tích |
| **3. Phạm vi được đối chiếu** | Manifest tệp kỳ vọng so với danh sách tệp thực quét; log skip/error | Các tệp cần kiểm tra có trong tập xử lý đã quan sát theo khả năng báo cáo của công cụ | Mọi luồng rủi ro đều được quy tắc phát hiện |
| **4. Phân tích có hiệu quả** | Quy tắc đúng ngôn ngữ/framework; canary, test rule, kết quả triage | Kiểm tra phù hợp và có khả năng phát hiện một số kiểu lỗi mục tiêu | Ứng dụng không có lỗ hổng |

**Kết quả 0 findings chỉ là phát biểu về những gì công cụ nhìn thấy với những quy tắc nó thực sự chạy.** Nó không chứng minh mã an toàn nếu không biết *đã quét gì*, *đã bỏ qua gì*, *rule nào áp dụng*, và *có lỗi trích xuất hoặc lỗi phân tích không*.

Ví dụ: trong một monorepo có `services/payment` và `services/catalog`, CI dùng lệnh:

```bash
cd services/catalog
semgrep scan --config auto .
```

Nếu mục tiêu phát hành là `services/payment`, lệnh có thể chạy thành công nhưng **không hề quét mã payment**. Không nên “chữa” bằng cách tăng severity hoặc đổi bộ rule; phải sửa phạm vi quét.

### 1.1. Bốn tập tệp cần phân biệt

Giả sử `R` là commit cần kiểm chứng:

- **Expected (E):** tập tệp theo phạm vi được phê duyệt, tồn tại trong checkout/build tương ứng và đáng ra phải được phân tích.
- **Discovered (D):** tập tệp công cụ nhìn thấy sau khi đi qua thư mục gốc, ignore/include/exclude, cơ chế Git và quy tắc hỗ trợ file.
- **Analyzed (A):** tập tệp có bằng chứng đã được công cụ phân tích; một số công cụ báo chi tiết theo file, số khác cần trích xuất thêm từ log/diagnostics.
- **Finding files (F):** tập tệp có cảnh báo được xuất ra.

Quan hệ đúng thường là **`F ⊆ A ⊆ D`**, nếu các đường dẫn đã được chuẩn hóa giống nhau. **`F` không đại diện cho `A`**: file không có cảnh báo vẫn có thể đã được quét đúng. Mặt khác, ngay cả khi `E ⊆ A`, chất lượng phân tích còn phụ thuộc rule, framework model và code extraction.

Tập tệp cần điều tra:

```text
Missing     = Expected - Analyzed
Unexpected  = Analyzed - Expected
Coverage %  = |Expected ∩ Analyzed| / |Expected| × 100%

Ví dụ:
Expected = 180 tệp được chọn đúng ngôn ngữ và phạm vi
Analyzed = 157 tệp mong đợi + 12 tệp ngoài phạm vi
Missing  = 23
Coverage = 157 / 180 ≈ 87,2%
```

**Không tính coverage chỉ dựa trên tổng số file.** Ví dụ 180/180 về số lượng vẫn có thể sai nếu 20 file quan trọng bị thiếu và được thay bằng 20 file ngoài phạm vi. Cần **so sánh theo đường dẫn, loại file và module**. Với CodeQL, danh sách path có trong database cũng chưa chứng minh mọi luồng liên hàm đã được mô hình hóa chính xác.

## 2. Vì sao scanner bỏ sót tệp dù lệnh không báo lỗi?

| Nguồn sai lệch | Biểu hiện | Cách kiểm chứng |
|---|---|---|
| **Sai working directory** | `.` trỏ tới thư mục khác với repository hoặc service cần quét | Ghi nhận absolute working directory và tham số target khi chạy |
| **Sai checkout/commit** | Runner phân tích nhánh mặc định hoặc commit cũ | Đối chiếu commit SHA trong checkout, artifact và báo cáo |
| **Sai source root** | Chỉ quét thư mục gốc không chứa source, hoặc chỉ một microservice | So sánh đường dẫn yêu cầu với root đã cấu hình |
| **Include/exclude quá rộng** | `test`, `generated`, `vendor` hoặc cả `src` bị bỏ qua | Xem toàn bộ exclude, file ignore, log lý do skip |
| **Git ignore / cơ chế discovery** | File bị bỏ qua vì quy tắc SCM, hoặc generated/untracked chưa tồn tại | So sánh danh sách tracked, ignored và file thực trên disk |
| **Rule không hỗ trợ ngôn ngữ** | Scanner thấy tệp nhưng không có rule áp dụng | Ghi rule set, language, số rule thực thi theo ngôn ngữ |
| **Giới hạn file** | File quá lớn, lỗi parse, unsupported extension hoặc timeout | Xem thống kê skipped/errors và lý do cụ thể |
| **Build/codegen chưa chạy** | Generated interface/mapper chỉ tồn tại sau build | So sánh thời điểm scan với bước sinh mã; xem build output |
| **CodeQL extraction thiếu dữ kiện** | Không có file hoặc không giải được thông tin kiểu/do build lỗi | Kiểm tra log tạo database, số file được trích xuất, build mode |
| **Phạm vi “chỉ tệp thay đổi”** | Bỏ qua luồng từ tệp thay đổi sang code cũ | Phân biệt incremental/PR scope với full baseline |
| **Submodule/LFS hoặc sparse checkout** | Mã thực không được checkout trong runner | Kiểm tra bước checkout và sự tồn tại của các asset được yêu cầu |
| **Symlink/path normalization** | Công cụ có thể không đi vào symlink hoặc đưa đường dẫn khác | Chuẩn hóa đường dẫn và xác định quy tắc traversal của công cụ |
| **Điều kiện CI** | Job bị skip, `continue-on-error`, exit code bị xử lý sai | Kiểm tra log, trạng thái step, điều kiện trigger và báo cáo lỗi |

Các hành vi ignore, quét symlink, ngôn ngữ hỗ trợ, build mode và trường báo cáo **có thể thay đổi theo phiên bản công cụ**. Đừng suy luận mặc định từ một công cụ sang công cụ khác; ghi và kiểm tra phiên bản thực đang dùng.

### 2.1. Kiểu lỗi nguy hiểm: báo cáo có nhưng source thiếu

Có trường hợp CI vẫn xuất ra một file SARIF hoặc JSON hợp lệ dù scan không chứa code nghiệp vụ. Việc artifact tồn tại chỉ chứng minh **artifact được tạo**, không chứng minh **phạm vi được phân tích**.

Tương tự, một báo cáo có 15 findings không bảo đảm đủ coverage nếu toàn bộ 15 findings đều từ thư mục `examples` còn `services/payment/src` bị bỏ qua.

## 3. Xác định “hợp đồng phạm vi” trước khi gọi scanner

Trước khi scan, ghi rõ **tập mã cần quét và những ngoại lệ được chấp nhận**. Đây là bước thiết kế phạm vi chứ không phải kết quả do tool tự quyết định.

Ví dụ hệ thống có ba thành phần:

```text
repo/
├── services/
│   ├── orders/
│   │   ├── src/main/java/...
│   │   ├── src/test/java/...
│   │   └── target/generated-sources/...
│   ├── payments/
│   │   └── src/...
│   └── catalog/
│       └── src/...
├── web/
│   └── src/...
├── rules/
└── reports/
```

Nếu đợt phát hành gồm Orders API và web, hợp đồng phạm vi có thể gồm:

| Trường | Giá trị ví dụ | Giải thích |
|---|---|---|
| **Commit** | `abc1234` | Đúng mã được xây và phát hành |
| **Target** | `services/orders/src`, `web/src` | Hai thành phần trong phạm vi |
| **Language** | Java, TypeScript | Dùng rule và extractor phù hợp |
| **Required paths** | Controller, service, repository, API handlers, auth config | Không được phép bỏ qua |
| **Allowed exclusions** | Binary, artifact build tạm, vendor đã được đánh giá riêng | Giải thích nguyên nhân và người duyệt |
| **Generated code policy** | Source/annotation trong scope; kiểm tra codegen khi cần | Tránh mất entrypoint/implementation do generator tạo |
| **Scanner config** | Phiên bản Semgrep/CodeQL, rule pack, ignore list | Kết quả có thể tái hiện |
| **Proof of scan** | File manifest, scanned/skipped paths, errors, canary/test rule | Phân biệt “đã chạy” với “đã quét đúng” |

Một manifest theo mẫu **tài liệu nội bộ minh họa**, không phải cú pháp tự hiểu của Semgrep hay CodeQL:

```yaml
scopeContract:
  commit: abc1234
  root: repo
  requiredLanguages: [java, typescript]
  requiredRoots:
    - services/orders/src/main/java
    - web/src
  requiredFiles:
    - services/orders/src/main/java/com/example/OrdersController.java
    - web/src/api/orders.ts
  allowedExclusions:
    - path: reports
      reason: CI outputs; not application source
    - path: services/orders/target/classes
      reason: compiled artifacts analyzed separately if needed
  verification:
    requirePositiveFileCount: true
    failOnUnexpectedMissingRequiredFiles: true
    inspectSkipReasons: true
    requireCanaryRuleResult: true
```

Cần chuyển manifest sang bước CI kiểm tra thực tế. **Không lấy phần `allowedExclusions` làm lý do bỏ qua source quan trọng**; ví dụ một generated controller có thể cung cấp ánh xạ route cần cho phân tích code, nên quyết định loại trừ phải có kiểm chứng.

### 3.1. Xây danh sách kỳ vọng độc lập với scanner

Với repository Git, `git ls-files` là cách lấy danh sách **tệp đã được theo dõi** trong checkout. Ví dụ trên runner Linux/macOS, đứng tại root repository:

```bash
git rev-parse HEAD
git ls-files -- services/orders/src/main/java web/src
```

Lệnh không liệt kê file chưa được Git theo dõi, artifact sinh sau build hoặc nội dung submodule chưa checkout. Nếu các file đó thuộc phạm vi, cần tạo thêm danh sách **file thực có trên disk sau generation/checkout**, đồng thời xác minh trạng thái của Git LFS/submodule/sparse checkout. Những khác biệt này phải có lý do cụ thể.

Khi lọc theo loại file, tính tập E từ **các file được scanner hỗ trợ và theo chính sách phạm vi**. Không đòi scanner Java phân tích PNG hay file nhị phân rồi tính đó thành “file bị bỏ sót”.

## 4. Kiểm chứng phạm vi quét của Semgrep

Semgrep có thể phân tích file nguồn theo quy tắc cấu hình. Khi chạy, cần phân biệt:

1. **Target:** thư mục/tệp chuyển cho CLI.
2. **Discovery:** Semgrep đi qua target, áp dụng cơ chế Git/ignore/include/exclude và giới hạn file.
3. **Rule applicability:** rule nào chạy trên ngôn ngữ/tệp phù hợp.
4. **Analysis/results:** những file đã được xử lý, lỗi parse hoặc lỗi scan, các findings.

### 4.1. Bắt đầu từ lệnh chỉ rõ target

Ví dụ với rule registry cấu hình tự động của công cụ:

```bash
# Chạy từ root repository, trong runner đã cài Semgrep.
mkdir -p reports

semgrep scan \
  --config auto \
  --json \
  --output reports/semgrep.json \
  --verbose \
  services/orders/src/main/java web/src
```

`--config auto` có thể cần mạng/quyền truy cập nguồn rule phù hợp với phiên bản và môi trường sử dụng. Trong hệ thống CI yêu cầu khả năng tái hiện mạnh, có thể pin bộ rule hoặc dùng rule cục bộ đã review. **Lệnh này không tự xác minh** tất cả file kỳ vọng đã được scan.

Thu thập tối thiểu:

- Phiên bản Semgrep, rule configuration và target cụ thể.
- Commit, working directory, loại checkout và cấu trúc module.
- Thống kê file scan/skip, **danh sách file scan nếu phiên bản/schema có cung cấp**, các lý do bỏ qua và lỗi.
- Báo cáo JSON hoặc SARIF; số lượng alert theo rule/language.
- Danh sách source quan trọng có mặt trong output/phạm vi và kết quả canary.

Với một số phiên bản Semgrep, JSON có `paths.scanned` và `paths.skipped`; **kiểm tra schema đúng phiên bản trước khi viết parser CI**, vì field và cách ghi đường dẫn có thể khác theo engine/chế độ quét. Không giả định mọi bản báo cáo luôn trả đủ danh sách file. Nếu thiếu, dùng log chi tiết và cơ chế kiểm tra target khác theo tài liệu phiên bản; **không tự coi danh sách trống là 0 file đã quét hay mặc định là PASS**.

### 4.2. Ví dụ kiểm tra danh sách file bằng JSON

Giả sử phiên bản CLI đang dùng **có** trường `paths.scanned` là danh sách đường dẫn file. Trên runner có `jq`:

```bash
jq -r '.paths.scanned[]?' reports/semgrep.json \
  | sort -u > reports/semgrep-scanned-paths.txt

# Fail nếu không lấy được một đường dẫn nào.
test -s reports/semgrep-scanned-paths.txt
```

Bước này chỉ chứng minh có một số đường dẫn được báo là scanned. Muốn phát hiện thiếu, tạo danh sách E rồi đối chiếu đường dẫn sau khi chuẩn hóa. Nếu JSON hiện tại không có `paths.scanned`, **job xác minh phải báo rằng schema không được hỗ trợ** và yêu cầu điều chỉnh bộ trích xuất, thay vì âm thầm đánh dấu PASS.

Minh họa so sánh sau khi đã chuẩn hóa về đường dẫn tương đối root:

```bash
# Hai file danh sách đều đã được sort -u và chỉ chứa source được yêu cầu.
comm -23 reports/expected-files.txt \
  reports/semgrep-scanned-paths.txt \
  > reports/missing-files.txt

test ! -s reports/missing-files.txt
```

`comm -23` lấy tệp có trong E nhưng không có trong A. Cần chuẩn hóa dấu phân cách, chữ hoa/thường trên filesystem phù hợp, tiền tố `./` và symlink trước khi so sánh. Có thể phân nhóm kết quả theo service, ngôn ngữ và tệp quan trọng để báo cáo dễ truy vết.

### 4.3. Kiểm tra ignore/exclude với bằng chứng cụ thể

Khi phát hiện `services/orders/src/main/java/.../PaymentService.java` vắng trong A:

1. Kiểm tra file tồn tại tại commit và runner hay không.
2. Xem target CLI có chứa thư mục cha của nó không.
3. Kiểm tra `.gitignore`, `.semgrepignore` hoặc ignore configuration tương ứng; quyền ưu tiên và cơ chế ignore phụ thuộc phiên bản/tool.
4. Xem file có bị bỏ qua bởi `--include`, `--exclude`, giới hạn kích thước, ngôn ngữ hoặc lỗi parser không.
5. Chạy lại có log chi tiết và giới hạn target vào module/file cần kiểm tra.
6. Sửa nguyên nhân rồi đối chiếu lại E và A trước khi sử dụng kết quả để xét release.

Không nên xóa toàn bộ ignore list để “đạt coverage”, vì có thể quét hàng nghìn artifact build, dữ liệu nhạy cảm hoặc mã bên thứ ba nằm ngoài phạm vi. Hãy loại trừ **có căn cứ và có kiểm soát**, rồi kiểm chứng không bỏ sót đường quan trọng.

## 5. Kiểm chứng database và phạm vi của CodeQL

CodeQL không đơn thuần “grep” qua source: tùy ngôn ngữ và cách cấu hình, CodeQL thường **tạo database mã** thông qua extractor, thông tin kiểu, dependency và build hoặc cơ chế phân tích thích hợp. Vì vậy, cần chứng minh cả **quá trình tạo database** lẫn **quá trình chạy truy vấn**.

### 5.1. Ba lớp kiểm tra

| Lớp | Bằng chứng | Sai lầm cần tránh |
|---|---|---|
| **Source root/checkout** | Đường dẫn root, commit, language và source thật ở runner | Tạo database từ thư mục không chứa service đang phát hành |
| **Code extraction** | Log tạo database, file được trích xuất, dependency/type errors, build mode | Build lỗi hoặc bỏ qua codegen nhưng query vẫn chạy trên phần mã thiếu |
| **Query analysis** | Query suite, phiên bản query pack, báo cáo SARIF, thông tin lỗi | Thấy SARIF hợp lệ rồi mặc định đủ mọi file hoặc mọi lỗ hổng |

Ví dụ hình thức CLI cho một service Java, chạy từ root dự án khi đã chuẩn bị môi trường build và CodeQL CLI phù hợp:

```bash
# Ví dụ lệnh minh họa, đường dẫn/build cần điều chỉnh cho repository thật.
codeql database create reports/codeql-orders-db \
  --language=java \
  --source-root=services/orders \
  --command="./services/orders/mvnw -f services/orders/pom.xml -DskipTests package"

codeql database analyze reports/codeql-orders-db \
  codeql/java-queries \
  --format=sarif-latest \
  --output=reports/codeql-orders.sarif
```

Trong thực tế, cách tạo database của Java và các ngôn ngữ khác còn phụ thuộc **phiên bản CLI, build mode và cách source được extractor xử lý**. Một số chế độ không cần cung cấp build command tường minh; một số dự án cần chuẩn bị dependency, environment variable, annotation processor hoặc lệnh build riêng. Ví dụ trên minh họa rằng cần xác minh **source root và quá trình trích xuất**, không phải chỉ chạy `database analyze`.

**Đừng xem file SARIF là danh sách mọi tệp đã được phân tích.** SARIF thường nổi bật các vị trí gắn với findings; các file không có alert có thể không xuất hiện. Để xác minh phạm vi CodeQL, cần dữ liệu từ database/extractor, log tạo database và diagnostics phù hợp với bản CodeQL sử dụng; kiểm tra tệp/module quan trọng đã được trích xuất, đồng thời xác minh các lỗi xử lý mã chưa bị bỏ qua.

### 5.2. Ảnh hưởng của mã sinh và build

Ví dụ Spring/Java dùng Lombok, MapStruct, OpenAPI Generator và annotation processor:

- Quét source quá sớm có thể chưa thấy **generated interface/implementation**.
- Build thiếu dependency hoặc annotation processor có thể làm CodeQL có ít thông tin kiểu hơn mong đợi.
- Mã sinh có thể nằm ở `target/generated-sources` và không được Git theo dõi.
- Mã gọi qua framework/reflection/proxy có thể thiếu cạnh trong call graph dù file đã được trích xuất.

Do đó phải tách **file coverage** khỏi **semantic coverage**:

```text
File coverage:
  "OrdersController.java" có nằm trong tập mã được phân tích không?

Semantic coverage:
  SAST có hiểu @RequestBody là dữ liệu HTTP?
  Có theo dõi luồng từ Controller → Service → Repository không?
  Có nhận biết API query tham số hóa là an toàn đúng ngữ cảnh không?
```

Việc kiểm tra đúng tệp là điều kiện cần, **chưa phải điều kiện đủ** để khẳng định bộ phân tích hiểu toàn bộ luồng dữ liệu. Cần thêm test rule/query và ca canary phù hợp với framework.

### 5.3. Nhiều ngôn ngữ, nhiều database

Một monorepo có Java, TypeScript, Python có thể cần cấu hình scanner hoặc database phù hợp cho **từng ngôn ngữ**. Đừng lấy việc scan Java thành công để coi phần JavaScript hoặc Python đã được quét. Trong báo cáo, theo dõi tối thiểu:

| Service | Ngôn ngữ | Scope kỳ vọng | Công cụ/cấu hình | Đã trích xuất/scan | Vấn đề |
|---|---|---|---|---|---|
| Orders API | Java | `services/orders/src/main/java` | CodeQL Java + Semgrep | Cần bằng chứng | Kiểm tra annotation processors |
| Payment worker | Python | `workers/payment` | Semgrep Python hoặc CodeQL tương ứng | Cần bằng chứng | Kiểm tra event handler |
| Web frontend | TypeScript | `web/src` | Semgrep TS / CodeQL JS/TS | Cần bằng chứng | Kiểm tra framework route |
| Deployment config | YAML/IaC | `deploy/` | Rule chuyên biệt phù hợp | Cần bằng chứng | Không tự coi là JS/Java source |

Trong bảng, cụm “Cần bằng chứng” là trạng thái *chưa thực thi*, không phải nhận định thực tế về hệ thống.

## 6. Dùng canary để kiểm tra scanner thật sự nhìn thấy file

**Canary** là một đoạn mã thử nghiệm đã được thiết kế để *chắc chắn khớp một quy tắc cụ thể*, dùng để kiểm tra đường quét và việc áp dụng rule. Nó nên được đặt trong **fixture test riêng**, có nguồn gốc rõ và không đưa hành vi nguy hiểm vào ứng dụng phát hành.

### 6.1. Canary đơn giản cho Semgrep

Ví dụ file fixture `tests/sast-canary/scope-canary.js` trong nhánh kiểm thử hoặc môi trường CI dành riêng:

```javascript
// Marker an toàn chỉ để thử rule, không phải mã ứng dụng sản xuất.
console.log("SAST_SCOPE_CANARY");
```

Rule cục bộ `rules/sast-scope-canary.yml`:

```yaml
rules:
  - id: sast-scope-canary
    languages: [javascript]
    severity: INFO
    message: "Canary đã được phân tích"
    pattern: console.log("SAST_SCOPE_CANARY")
```

Gọi scanner trên đúng fixture:

```bash
semgrep scan \
  --config rules/sast-scope-canary.yml \
  --json \
  --output reports/canary.json \
  tests/sast-canary/scope-canary.js
```

Sau đó kiểm tra **rule ID** `sast-scope-canary` xuất hiện trong findings của `canary.json`. Một script kiểm tra có thể so sánh cấu trúc JSON đã xác minh; ví dụ nhiều phiên bản báo rule ID ở `results[].check_id`:

```bash
jq -e '
  any(.results[]?; .check_id == "sast-scope-canary")
' reports/canary.json
```

**Lưu ý:** đây là ví dụ kiểm tra **rule và fixture**, không tự chứng minh lệnh scan production đã bao phủ mã production. Để canary chứng minh đúng đường discovery, đặt fixture có chủ đích trong target/ignore policy của scan cần kiểm tra và chạy rule tương ứng trong một job kiểm chứng độc lập; song song đó vẫn phải so sánh manifest E với A của các file thực.

Canary cần được loại khỏi artifact phát hành hoặc chỉ tồn tại trong thư mục fixture được phê duyệt. Không biến canary thành một lỗ hổng có thể khai thác, không đưa payload nguy hiểm vào ứng dụng sản xuất và không coi số lượng canary được tìm thấy là thước đo bảo mật.

### 6.2. Canary cho luồng dữ liệu phức tạp

Ví dụ ứng dụng Spring có route `@RequestParam` → service → repository. Có thể tạo **test fixture riêng** với một đường dữ liệu cố ý ghép đầu vào vào query và một đường **đúng** dùng bind parameter. Mục tiêu:

1. SAST phải gắn cờ mẫu có rủi ro khi rule/query dự kiến hỗ trợ.
2. SAST không gắn cờ mẫu đã tham số hóa nếu engine có mô hình phù hợp.
3. Khi đổi rule, framework hoặc cách build, test fixture phải chạy lại.
4. DAST/API test trên ứng dụng staging dùng dữ liệu giả kiểm tra hành vi khi chạy.

Canary cú pháp không chứng minh phân tích dataflow; canary dataflow không chứng minh toàn bộ policy bảo mật. Dùng đúng loại phép kiểm cho câu hỏi đang đánh giá.

## 7. Thiết kế quality gate cho “đúng tập tệp”

Một quality gate đáng tin cần **kiểm tra cả phạm vi lẫn kết quả bảo mật**.

```mermaid
flowchart TD
    A["Checkout đúng commit"] --> B["Lập manifest E\nfile & module bắt buộc"]
    B --> C["Chuẩn bị build/codegen\nkhi cần"]
    C --> D["Chạy SAST Semgrep/CodeQL\nlưu log và artifact"]
    D --> E{"Có lỗi scanner,\nparser, extractor?"}
    E -->|"Có"| F["INCONCLUSIVE / FAIL setup\nĐiều tra"]
    E -->|"Không"| G["Thu thập A và skip reasons"]
    G --> H{"E được bao phủ,\ncritical paths hiện diện?"}
    H -->|"Không"| F
    H -->|"Có"| I["Canary và rule tests"]
    I --> J{"Canary hoạt động?"}
    J -->|"Không"| F
    J -->|"Có"| K["Triage findings và\nchính sách release"]
```

### 7.1. Tối thiểu nên có các phép kiểm độc lập

| Kiểm tra | Ví dụ điều kiện PASS | Nếu không đạt |
|---|---|---|
| **Đúng commit/root** | SHA và thư mục scan đúng với build cần xét | Chạy lại trên checkout chính xác |
| **Có source thực tế** | Có ít nhất một file được hỗ trợ trong mỗi module bắt buộc | Chặn vì scope rỗng hoặc thiếu source |
| **Tệp quan trọng hiện diện** | Controllers, authorization, payment service, repository quan trọng không bị bỏ sót | Điều tra target, ignore, build và scanner |
| **Tập E đối chiếu A** | Không thiếu file bắt buộc; ngoại lệ có lý do | Chặn, hoặc ghi ngoại lệ đã phê duyệt theo policy |
| **Rule/language áp dụng** | Có bộ rule phù hợp trên từng ngôn ngữ | Sửa rule pack hoặc chọn scanner phù hợp |
| **Build/extractor thành công** | Không có lỗi trích xuất nghiêm trọng chưa xử lý | Không dùng báo cáo thiếu làm căn cứ PASS |
| **Canary thành công** | Rule kiểm chứng tìm được fixture đã biết | Phân tích cơ chế discovery/engine/rule |
| **Triage findings** | Các phát hiện mới được xử lý theo severity, evidence, owner | Chặn hoặc quản lý ngoại lệ theo chính sách |

**Quy tắc thực hành:** phân biệt ba kết quả: `SCAN_EXECUTED`, `SCOPE_VERIFIED`, và `SECURITY_REVIEWED`. Có thể ghi từng trạng thái vào artifact CI để người duyệt biết job xanh chứng minh được điều gì.

### 7.2. Không dùng “scanner exit code 0” làm toàn bộ gate

Một số CLI cho phép cấu hình chế độ fail theo finding; một số chỉ fail khi lỗi công cụ. Ví dụ, Semgrep có các cơ chế điều chỉnh exit code theo loại phát hiện/cấu hình, còn CodeQL thường chạy truy vấn để xuất báo cáo cần được triage riêng.

Dù dùng chế độ nào, **exit code chỉ là một phần dữ liệu**. CI phải đọc được cả số file, phân bố rule/ngôn ngữ, các lỗi/skip và danh sách ngoại lệ trước khi kết luận đã phân tích đủ.

### 7.3. Báo cáo dạng cấu trúc

Ví dụ một bản ghi **minh họa**:

```yaml
scanId: sast-orders-pr-427
source:
  commit: abc1234
  repositoryRoot: repo
  buildId: orders-2026-12-07.1
scanner:
  name: Semgrep
  version: "<pinned-version>"
  target: services/orders/src/main/java
  ruleset: "<pinned-ruleset>"
coverage:
  expectedFiles: 180
  scannedExpectedFiles: 157
  missingFiles: 23
  unexpectedFiles: 12
  requiredPathsCovered: false
  reportPathEvidence: "reports/scanned-paths.txt"
  missingPathEvidence: "reports/missing-files.txt"
quality:
  canaryPassed: true
  scannerErrors: 0
  scopeVerified: false
  findingCount: 0
decision: BLOCKED_SCOPE_GAP
```

**Kết luận đúng cho dữ liệu ví dụ:** dù `findingCount: 0` và canary PASS, vẫn phải **chặn kết luận bảo mật** vì thiếu 23 file kỳ vọng và có required paths chưa được bao phủ.

## 8. Đối chiếu với DAST mà không nhầm phạm vi

**SAST** kiểm tra mã/cấu hình được nạp vào scanner; **DAST** gửi request tới ứng dụng đang chạy. DAST như OWASP ZAP giúp xác minh hành vi, nhưng không thay thế việc chứng minh scanner tĩnh đã nhìn thấy đúng file.

| Phát hiện | Diễn giải đúng | Bước kiểm tra tiếp |
|---|---|---|
| Semgrep 0 findings, ZAP báo lỗi SQL injection | Có thể rule SAST thiếu model, thiếu source/sink hoặc scan thiếu file | Kiểm tra phạm vi SAST, dataflow và implementation thật |
| Semgrep có alert SQL injection, ZAP baseline 0 alert | Không mâu thuẫn: baseline thường tập trung kiểm tra thụ động, chưa chắc vào endpoint | Triage alert SAST; dùng kiểm thử động có ủy quyền phù hợp |
| CodeQL database thiếu generated controller, ZAP gọi được endpoint | Scanner tĩnh có thể thiếu entrypoint đã sinh hoặc chỉ thiếu ánh xạ | Rà soát build/codegen, extractor và source model |
| DAST login thất bại, SAST 0 findings | Hai kết quả không chứng minh ứng dụng an toàn | Khắc phục auth context và xác nhận phạm vi độc lập |
| SAST bao phủ toàn bộ file Java, nhưng web frontend TS chưa scan | Coverage chỉ đúng với phần Java | Bổ sung scanner/ngôn ngữ và manifest cho frontend |

**Phân biệt false negative và coverage gap:** nếu một file thuộc phạm vi chưa từng được scan, trước hết ghi **coverage gap**. Nếu file đã được scan với rule thích hợp nhưng công cụ bỏ sót một rủi ro được chứng minh, đó là **false negative** cần cải thiện mô hình/rule.

## 9. Ba tình huống điều tra từ CI/CD

### 9.1. Tình huống A — Không có alert vì thư mục sai

**Đầu vào:** release payment-service; lệnh CI chạy từ `services/catalog` với target `.` và báo 0 findings.

**Phân tích:** `services/payment/src` không nằm trong target. Đây là **lỗi phạm vi**, chưa có dữ liệu để đánh giá độ an toàn payment.

**Cách xử lý:** chuyển working directory hoặc truyền target tường minh, ghi commit và root, tạo manifest kỳ vọng payment, so sánh scanned paths rồi chạy lại. Không đóng ticket “không có lỗ hổng” từ scan cũ.

### 9.2. Tình huống B — Có cảnh báo nhưng bỏ qua controller quan trọng

**Đầu vào:** Semgrep trả 12 findings trong thư mục `web/src`; `services/orders/src` vắng khỏi report do `--exclude` vô tình bao phủ cả `services`.

**Phân tích:** scanner hoạt động và có finding, nhưng coverage **không đủ** để áp dụng gate cho orders.

**Cách xử lý:** xem target/exclude/ignore list, loại bỏ ngoại lệ sai, kiểm tra tập E/A theo module và chạy lại. Có thể giữ 12 findings cũ để triage, nhưng không coi chúng đại diện cho toàn hệ thống.

### 9.3. Tình huống C — CodeQL query chạy nhưng build trích xuất thiếu

**Đầu vào:** CodeQL tạo database, chạy query xong và xuất SARIF; tuy nhiên annotation processor của Java bị lỗi nên implementation MapStruct chưa có trong build đang phân tích.

**Phân tích:** cần kiểm tra log extractor/build và xem database có đủ các file/quan hệ phụ thuộc cần thiết. Không được khẳng định mọi path từ controller đến repository đã được bao phủ chỉ dựa trên SARIF.

**Cách xử lý:** sửa build/codegen, tạo lại database sạch theo đúng công cụ và source root, xem diagnostics, chạy truy vấn lại. Bổ sung fixture/canary xuyên qua mapper để kiểm tra coverage ngữ nghĩa.

## 10. Bài tập thực hành

### Bài 1 — Đọc báo cáo scope

Cho hai lần scan:

| Chỉ số | Scan A | Scan B |
|---|---:|---:|
| Exit code | 0 | 0 |
| Expected files | 120 | 120 |
| Scanned files thuộc E | 116 | 120 |
| Findings | 7 | 0 |
| Lỗi parser nghiêm trọng | 0 | 0 |
| Thiếu controller quản lý quyền | Có | Không |

**Câu hỏi:** Scan nào đủ cơ sở để kết luận đã quét đúng tập tệp?

**Gợi ý:** Scan B có bằng chứng bao phủ tập E; Scan A thiếu controller quan trọng dù có 7 findings. Tuy nhiên Scan B vẫn cần kiểm tra ngôn ngữ, rule và mô hình phân tích trước khi kết luận về bảo mật. **0 findings không tương đương không có lỗ hổng**.

### Bài 2 — Tạo manifest đối chiếu

Với cấu trúc:

```text
repo/
  app/src/main/java/
  app/target/generated-sources/
  web/src/
  vendor/
  reports/
```

Hãy lập manifest cho ứng dụng Java và frontend TypeScript. Nêu rõ source bắt buộc, cách xử lý generated sources, loại trừ `reports`/`vendor` khi phù hợp, scanner/ngôn ngữ cần chạy, cách thu E và cách thu A. Đánh dấu file nào chưa tồn tại trước build và yêu cầu kiểm tra sau codegen.

### Bài 3 — Truy tìm skip bất ngờ

CI báo:

```text
Expected Java source: 98 files
Observed Java scanned paths: 63 files
Skipped:
  25 matched ignore rule
  10 parsing/size/other reasons
Scanner exit code: 0
```

**Câu hỏi:** có thể release dựa trên SAST gate này không?

**Gợi ý:** Chưa. Cần xác định 35 file bị bỏ là file nào, phân biệt ngoại lệ hợp lệ với đường quan trọng bị bỏ, xử lý lỗi parse/size, đối chiếu lại. Exit code không thay thế phân tích skip reasons.

### Bài 4 — Thiết kế canary

Hãy viết một fixture JavaScript chứa marker `SAST_SCOPE_CANARY` và rule Semgrep chỉ khớp marker đó. Chạy rule trên fixture, xác nhận rule ID xuất hiện trong JSON; sau đó cố ý thay target sang thư mục không chứa fixture. Ghi kết quả và giải thích vì sao canary PASS vẫn phải được kết hợp với đối chiếu manifest của source ứng dụng.

### Bài 5 — Đánh giá SAST + DAST

CodeQL không phát hiện vấn đề ở một API Java, còn ZAP có cảnh báo thiếu kiểm tra quyền trên một endpoint đã xác minh bằng hai tài khoản test. Hãy đưa ra kế hoạch:

1. Xác minh endpoint thuộc build/commit nào và mapping source.
2. Kiểm tra file controller/service/repository có trong CodeQL database.
3. Kiểm tra framework security model và rule/query được dùng.
4. Phân loại coverage gap hay false negative; sửa nguyên nhân.
5. Chạy lại SAST và API test có xác thực trên môi trường được phép.

## 11. Checklist trước khi đánh dấu “SAST scope verified”

- [ ] Xác nhận đúng commit SHA, working directory, source root, build và các module trong release.
- [ ] Có manifest tập tệp **E** lập độc lập với scanner, gồm các file/ngôn ngữ hỗ trợ thuộc phạm vi.
- [ ] Có danh sách file **A** hoặc bằng chứng extraction tương đương theo công cụ thực tế.
- [ ] Đối chiếu **E − A** theo đường dẫn, không chỉ theo số lượng; giải thích mọi file quan trọng bị thiếu.
- [ ] Kiểm tra tệp ngoài phạm vi (`A − E`) và lý do, tránh quét nhầm artifact.
- [ ] Đã xem cơ chế include/exclude, `.gitignore`, `.semgrepignore` và các ignore settings liên quan.
- [ ] Đã kiểm tra file bị bỏ do kích thước, parse error, timeout, unsupported language hoặc build/extractor.
- [ ] Với generated code, biết thời điểm sinh file và tác động đến coverage source/dataflow.
- [ ] Với CodeQL, xác nhận database/extraction/build có đủ mã cần thiết và không có lỗi che khuất nghiêm trọng.
- [ ] Với Semgrep, xác nhận target, rule applicability, log skip và báo cáo theo schema công cụ.
- [ ] Có canary hoặc rule test phù hợp và bằng chứng nó hoạt động; không dùng canary thay thế file inventory.
- [ ] Mỗi module/ngôn ngữ được đánh giá riêng, kể cả trong monorepo và PR scan.
- [ ] Kết luận báo cáo phân biệt `SCAN_EXECUTED`, `SCOPE_VERIFIED` và `SECURITY_REVIEWED`.
- [ ] Kết quả “0 findings” chỉ được diễn giải sau khi hiểu scope, quy tắc, lỗi công cụ và giới hạn phân tích.
- [ ] CI/CD chặn hoặc đánh `INCONCLUSIVE` khi thiếu bằng chứng phạm vi; ngoại lệ phải có lý do và owner.
- [ ] Các phát hiện SAST được đối chiếu với kiểm thử động/DAST khi cần xác minh hành vi thực tế.

**Kết luận:** **SAST chạy thành công là thông tin về một tiến trình; SAST phân tích đúng tập tệp là thông tin về phạm vi bằng chứng.** Muốn kết quả scan đáng tin, phải biết kỳ vọng quét gì, công cụ thực sự nhận và phân tích gì, bỏ qua gì và vì sao. Semgrep cần kiểm tra target/discovery/rule applicability; CodeQL cần kiểm tra thêm source root, build và database extraction. Khi đã có bằng chứng bao phủ, nhóm mới có nền tảng để triage findings, kiểm tra false negative bằng test có chủ đích, phối hợp DAST và ra quyết định an toàn trong CI/CD.

## Tài liệu tham khảo

- [Semgrep Documentation](https://semgrep.dev/docs/) — cách chạy scan, rule, cấu hình đường quét và báo cáo kết quả.
- [Semgrep Ignore Files and Folders](https://semgrep.dev/docs/ignoring-files-folders-code) — cơ chế bỏ qua file cần đối chiếu với phiên bản CLI thực tế.
- [CodeQL CLI Documentation](https://docs.github.com/en/code-security/codeql-cli) — tạo database, trích xuất mã và phân tích truy vấn.
- [CodeQL: Creating CodeQL Databases](https://docs.github.com/en/code-security/codeql-cli/using-the-codeql-cli/creating-codeql-databases) — yêu cầu source root và các chế độ build.
- [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — diễn giải và xác minh điểm yếu qua mã nguồn.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử hành vi đã triển khai để bổ sung bằng chứng SAST.

