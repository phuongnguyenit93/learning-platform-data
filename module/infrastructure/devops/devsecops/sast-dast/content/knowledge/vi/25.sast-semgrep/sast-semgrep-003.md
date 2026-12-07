# Cấu hình đường dẫn đưa vào, loại trừ và mã sinh

Một pipeline SAST có thể báo **0 cảnh báo** trong khi file chứa lỗ hổng **chưa từng được Semgrep phân tích**. Lý do có thể đơn giản: command chỉ quét thư mục `src/main` nhưng source thực nằm ở `services/orders/src`; file bị `.gitignore` loại khỏi danh sách mục tiêu; `.semgrepignore` chứa một glob quá rộng; hoặc code được sinh nằm trong `generated`, bị coi là “không đáng quét” dù ứng dụng thực sự biên dịch và chạy nó.

Ngược lại, đưa **mọi file của monorepo** vào Semgrep không luôn tối ưu: hàng nghìn tệp generated/protobuf/vendored có thể tạo findings trùng, tăng parse errors và chiếm thời gian CI. Vấn đề cần giải quyết không chỉ là quét rộng hay hẹp, mà là **chọn đúng nguồn cần kiểm soát, biết rõ phần nào bị bỏ qua và có bằng chứng kiểm chứng quyết định**.

Bài **“Cấu hình đường dẫn đưa vào, loại trừ và mã sinh”** nằm trong chương **SAST với Semgrep**, thuộc module **DEVSECOPS_SAST_DAST**. Mục tiêu là thiết kế và vận hành phạm vi quét SAST chính xác, đọc kết quả và xử lý false positive, đồng thời kết nối Semgrep với **CodeQL, OWASP ZAP** và quality gates CI/CD khi cần xác minh thêm codeflow hoặc hành vi runtime.

**Sau bài này, bạn có thể:**

1. Phân biệt **scan roots/targets**, file discovery, `--include`, `--exclude`, `.semgrepignore`, `.gitignore` và `paths` của từng rule.
2. Tạo bảng kiểm kê những thư mục **bắt buộc**, **tùy chọn**, **ngoài phạm vi** và **chưa xác minh** trong ứng dụng đa module.
3. Thiết kế quy tắc đối với mã **tự viết, mã sinh, mã vendored, file build, test fixture và cấu hình triển khai**.
4. Tránh false negatives do glob rộng hoặc bỏ qua mã sinh có xử lý request/serialization/validation thật.
5. Chạy lệnh Semgrep với target và rulepack có chủ đích; đọc thông tin file được quét và lý do bị skip.
6. Kiểm thử chính **chính sách include/exclude** bằng positive/negative fixtures không chứa dữ liệu thật.
7. Tách phạm vi **PR nhanh** khỏi **full scan định kỳ**, có bước kiểm chứng coverage để không tạo “0 finding” giả.
8. Viết manifest CI/CD có commit, ruleset, command, root, exclusions, skip count, chủ sở hữu và điều kiện fail closed.
9. Đánh giá lúc nào cần CodeQL cross-file/dataflow, DAST ZAP trên staging hoặc code review bổ sung vì Semgrep không thấy phần bị loại trừ.

> **Nguyên tắc:** Các lệnh minh họa chỉ dùng trên repository/môi trường được cấp quyền. Không quét dữ liệu hoặc nguồn ngoài phạm vi tổ chức. Không dùng credential thật làm test fixture; file Semgrep JSON/SARIF có thể chứa source snippets, vì vậy phải hạn chế quyền hoặc tạo báo cáo dẫn xuất đã làm sạch trước khi chia sẻ.

## 1. “Quét thành công” không đồng nghĩa “đúng file đã được quét”

Hãy phân biệt ba tuyên bố:

- **Tool execution success:** tiến trình Semgrep kết thúc theo quy ước status code của cách gọi đó.
- **Target coverage success:** tập file mà Semgrep thực sự nhận/phân tích khớp **inventory bắt buộc** và những ngoại lệ đã được phê duyệt.
- **Security policy success:** sau khi scan health, coverage và finding triage đạt yêu cầu, không còn vi phạm quality gate trong phạm vi đã quét.

Một output có `results: []` (không có finding) không tự chứng minh **target coverage success**. Nếu thư mục `services/orders/src/main/java` bị loại từ đầu, Semgrep không thể phát hiện những lỗi trong đó.

### Một ví dụ dễ sai

```bash
# Repo giả định đặt tại /workspace/shop-monorepo.
# Nếu mã nguồn nằm ở services/, lệnh này có thể bỏ lỡ hoàn toàn.
semgrep scan --config rules/security.yml frontend/src
```

Lệnh vẫn có thể tạo kết quả hợp lệ cho phần `frontend/src`. Nhưng nếu chính sách yêu cầu quét cả Java backend, việc báo “full SAST PASS” là sai.

**Bài học:** Mỗi lệnh quét phải gắn với **danh mục target dự kiến** và **điều kiện kiểm tra target được thấy thực tế**, không chỉ một đường dẫn tương đối trông hợp lý.

## 2. Các lớp chọn đường dẫn của Semgrep

Hình dung hai pha: **chọn file mục tiêu** rồi **chọn rule áp dụng cho file đó**.

```mermaid
flowchart TD
    A["Repository snapshot + working directory"] --> B["Roots/targets được truyền trên CLI"]
    B --> C["Khám phá files + Git/ignore/config filters"]
    C --> D["CLI includes/excludes và chính sách target"]
    D --> E{"File còn trong target set?"}
    E -->|Không| F["Skipped: cần lý do và coverage check"]
    E -->|Có| G["Parser nhận diện ngôn ngữ + giới hạn công cụ"]
    G --> H["Rulepack security được chọn"]
    H --> I{"Rule paths/language có áp dụng?"}
    I -->|Không| J["File được scan bởi rule khác nếu có"]
    I -->|Có| K["Pattern / taint / analysis"]
    K --> L["Findings + diagnostics + scan manifest"]
```

**Lưu ý:** Đây là mô hình khái niệm. Thứ tự xử lý cụ thể, ưu tiên giữa ignore/CLI include/exclude, sự tương tác với VCS và hình thức ghi skipped reasons có thể thay đổi giữa các **phiên bản/edition/mode** của Semgrep. Không diễn giải mũi tên trong sơ đồ như đặc tả thứ tự ưu tiên tuyệt đối. Khi có filter chồng chéo, phải **thử trên phiên bản đã pin** và kiểm tra danh sách target thực.

| Lớp | Phạm vi tác động | Nơi thường cấu hình |
|---|---|---|
| **Scan roots** | Định vị vùng file Semgrep bắt đầu xét | Argument cuối command, ví dụ `.` hoặc `services/orders` |
| **Git/VCS discovery** | Có thể ảnh hưởng file tracked/untracked/ignored theo mode | Trạng thái Git và option của engine |
| **Repository-level ignore** | Mẫu bỏ qua phổ biến cho repo hoặc Semgrep | `.gitignore`, `.semgrepignore` nếu được version/mode hỗ trợ |
| **CLI path filters** | Giới hạn/loại target của lần chạy cụ thể | `--include`, `--exclude` |
| **Rule-level path filters** | Chỉ áp một rule trên file phù hợp | `paths.include`, `paths.exclude` trong rule YAML |
| **Language/parse limits** | Một file được chọn vẫn có thể không được phân tích đúng | Parser, file type, size/time limits, unsupported syntax |
| **CI reporting filters** | Có thể chỉ hiển thị hoặc gate alerts mới | PR baseline, backend/service policy, report consumer |

**Không gộp các lớp**: file được chọn làm target vẫn có thể **không có rule phù hợp**; rule phù hợp với file nhưng parser fail thì vẫn có khoảng trống; full scan có thể **phân tích cả repo** nhưng chỉ báo findings mới ở PR.

## 3. Bắt đầu bằng inventory được phê duyệt

Giả sử một mono-repo Java/Spring và React có cấu trúc:

```text
shop-monorepo/
├── services/
│   ├── orders/
│   │   ├── src/main/java/com/example/orders/
│   │   │   ├── api/OrderController.java
│   │   │   ├── service/OrderService.java
│   │   │   ├── repo/OrderRepository.java
│   │   │   └── security/OwnerPolicy.java
│   │   ├── src/test/java/.../
│   │   ├── build/generated/sources/annotationProcessor/.../
│   │   ├── build/classes/.../
│   │   └── build.gradle.kts
│   ├── billing/
│   │   └── src/main/java/.../
│   └── notifications/
│       ├── src/main/kotlin/.../
│       └── src/main/resources/application.yml
├── web/
│   ├── src/components/OrderView.tsx
│   ├── src/api/orders.ts
│   ├── src/generated/openapi-client.ts
│   ├── dist/
│   └── node_modules/
├── shared/
│   └── security/src/main/java/.../
├── api-spec/
│   └── openapi/orders.yaml
├── infra/
│   ├── k8s/orders-deployment.yaml
│   └── terraform/main.tf
├── vendor/
│   └── external-library-snapshot/
├── fixtures/
│   └── synthetic-data.json
├── .gitignore
├── .semgrepignore
└── rules/
    └── security/
```

**Đây là cây thư mục giả định để học, không phải cấu trúc dự án người dùng đã được đọc.**

### Phân loại các nhóm

| Nhóm | Ví dụ | Chính sách đầu tiên |
|---|---|---|
| Source first-party chạy production | `services/**/src/main/**`, `web/src/**` | **Bắt buộc** nếu ngôn ngữ và rule tương ứng |
| Shared security libraries | `shared/security/**` | **Bắt buộc**, dù PR chỉ đổi ở service khác |
| Test code | `src/test/**`, `web/tests/**` | Tùy rule và rủi ro; có thể chứa detector fixtures/secrets |
| Config chạy thật | `application.yml`, K8s YAML, Terraform | Quét bằng rules phù hợp; không bỏ vì “không phải Java” |
| Code được sinh và biên dịch | `build/generated/**`, generated clients | **Đánh giá theo nguồn sinh và runtime impact**, không tự loại |
| Build outputs/binary | `build/classes/**`, `dist/**`, binaries | Thường loại khỏi **source SAST**; cần kiểm soát riêng nếu là artifact triển khai |
| Third-party vendored | `vendor/**`, `node_modules/**` | Thường xử lý bằng chính sách vendor/SCA/đánh giá nguồn |
| Test fixtures | `fixtures/**` | Chọn lọc: tránh noise nhưng giữ secret/policy tests phù hợp |
| Repository scan rules | `rules/security/**` | Quản lý/review rules; chỉ quét theo luật phù hợp khi cần |
| Unknown | Thư mục mới hoặc generated code không rõ | **Review trước khi loại** |

**Inventory là đầu vào của coverage gate.** Nếu CI quét 90% số file nhưng 10% còn lại là `shared/security` và controller thanh toán, tỷ lệ 90% không thể gọi là đạt.

## 4. Chọn scan root và working directory đúng

Semgrep nhận đường dẫn được truyền làm mục tiêu; đường dẫn tương đối thường được hiểu từ **working directory** của lệnh. Trong CI, thay đổi `working-directory` có thể làm command trông giống nhau nhưng phạm vi khác nhau.

### Ví dụ quét từ repository root

```bash
# Chạy ở thư mục gốc shop-monorepo của ví dụ.
semgrep scan --config rules/security .
```

Ý định: bắt đầu xét toàn bộ repo và áp dụng các lớp lọc phù hợp. **Không có nghĩa tất cả files dưới `.` đều được phân tích**: còn ignore, extensions, file size, parser, rule languages và flags.

### Ví dụ quét từ thư mục con

```bash
# Chỉ ví dụ; chạy từ thư mục services/orders.
semgrep scan --config ../../rules/security .
```

Lệnh này không tự bao phủ `services/billing`, `shared/security` hoặc `web`. Nếu pipeline yêu cầu full-source, việc đổi `working-directory` là **thay đổi phạm vi bảo mật**, phải review.

### Đường dẫn chấm và explicit roots

Có thể truyền explicit roots nếu phù hợp phiên bản công cụ và shell sử dụng:

```bash
# Chạy từ repository root; mỗi root đã được xác minh tồn tại.
semgrep scan --config rules/security \
  services/orders/src/main \
  services/billing/src/main \
  shared/security/src/main \
  web/src
```

**Nhược điểm của explicit roots:** Một service mới như `notifications` có thể bị bỏ quên. Ngược lại quét `.` rộng nhưng không kiểm soát ignores có thể gây noise và thiếu target quan trọng vì glob sai.

Nên chọn **inventory khai báo tập target bắt buộc** và **coverage check so sánh** thay vì chỉ tin danh sách command bất biến.

### Cẩn trọng với cú pháp shell

- PowerShell, Bash và Windows CMD có cơ chế quote/glob expansion khác nhau.
- Lệnh ví dụ dùng dấu gạch chéo ngược `\` để tiếp dòng trong shell POSIX; **không copy nguyên** vào PowerShell vì cú pháp tiếp dòng khác.
- Trong YAML CI, dùng chuỗi phù hợp shell của runner.
- Các glob đặt trong dấu nháy đơn ở Bash để Semgrep nhận pattern nguyên vẹn; kiểm tra cách quote trên runner thực.

## 5. `--include`: khoanh tập mục tiêu có chủ đích

Tùy phiên bản Semgrep CLI, `--include` nhận glob/path pattern để giới hạn những file có thể trở thành target. Dùng khi một job chỉ được giao một phần repo hoặc muốn tránh quét rất nhiều thư mục không liên quan.

Ví dụ cho job frontend:

```bash
# Trong repository root, chỉ chọn vùng web/src theo glob ví dụ.
semgrep scan \
  --config rules/security \
  --include 'web/src/**' \
  .
```

Ví dụ cho các vùng ứng dụng cần quan tâm:

```bash
semgrep scan \
  --config rules/security \
  --include 'services/**/src/main/**' \
  --include 'shared/**/src/main/**' \
  --include 'web/src/**' \
  .
```

**Phải xác minh semantics của pattern trên Semgrep version đang pin**, đặc biệt khi kết hợp include, ignore hoặc scan root: một dấu `**` không đúng có thể làm tập target rỗng.

### Những sai lầm phổ biến

- Include `**/*.java` nhưng bỏ `.kt`, `.tsx`, `.yaml` và `.tf` dù scope cần.
- Include mỗi `src/main/java` nhưng quên `src/main/kotlin`.
- Include `web/src/components/**` rồi bỏ client API code tại `web/src/api/**`.
- Include `services/orders/**` mà quên một library chung có auth guard.
- Dùng glob `generated/**` và tưởng đã bao phủ mọi generated subtree.
- Dùng pattern tương đối theo một working directory khác với CI.
- Có `--include` nhưng sau đó `--exclude`/ignore đã loại chính các file quan trọng.

### Khi nào nên hạn chế bằng include?

- Job PR nhanh được thiết kế **rõ ràng** cho một module với coverage policy riêng.
- Phân đoạn monorepo theo team/service, có manifest tổng cho các shards.
- Thử nghiệm rule mới trên một bộ source/fixtures đã chọn.
- Quét lại một finding theo source path để triage, **không** dùng như bằng chứng full coverage.

**Không dùng include quá hẹp để “giảm thời gian” rồi giữ tên job `full-security-scan`.** Nếu phạm vi bị thu hẹp, tên, manifest, quality gate và dashboard phải phản ánh sự thay đổi.

## 6. `--exclude`: giảm noise mà không mở vùng mù

`--exclude` thường dùng để loại các file hoặc thư mục không nên đưa vào một lần Semgrep scan, ví dụ build output hay dependency cache.

```bash
# Chạy từ repository root của ví dụ.
semgrep scan \
  --config rules/security \
  --exclude 'web/node_modules/**' \
  --exclude '**/build/classes/**' \
  --exclude 'web/dist/**' \
  .
```

Các trường hợp đáng cân nhắc:

| Thư mục | Vì sao có thể exclude | Điều kiện |
|---|---|---|
| `node_modules/**` | Dependency tree lớn; không phải source first-party | Có SCA/lockfile inventory riêng |
| `build/classes/**`, `target/classes/**` | Bytecode/binary, không phù hợp Semgrep source parsing | Source tương ứng vẫn được quét |
| `dist/**` | Bundled/minified outputs thường gây noise | Không bỏ source-first-party chưa được scan ở nơi khác |
| `coverage/**` | Test coverage artifacts | Không phải nơi lưu source chạy thật |
| `.gradle/**`, `.cache/**` | Tool caches | Chỉ cache, không phải source-of-truth |
| `vendor/**` | Third-party snapshot | Có nguồn/ownership/SCA rõ ràng |
| `fixtures/big-dumps/**` | Dữ liệu giả không phải code | Không chứa source/policy quan trọng |

### Cảnh báo: exclude rộng nguy hiểm

```bash
# Ví dụ ĐÁNG NGỜ: có thể bỏ mọi thư mục tên generated,
# kể cả source thực sự được biên dịch và chứa glue logic.
semgrep scan --config rules/security --exclude '**/generated/**' .
```

Một directory tên `generated` không đảm bảo file vô hại. Nó có thể chứa:

- OpenAPI server stubs được sửa trực tiếp bởi team.
- Code security filters hoặc serialization adapters được sinh từ template nội bộ.
- Generated SQL query builders có nối input sai.
- Source đưa request vào sink có liên quan đến taint path.
- File được deploy trực tiếp dù source generator ở repo khác.

**Mỗi exclude là một quyết định security coverage**, không chỉ một tối ưu hiệu năng. Cần trả lời: file đó có chạy trong artifact không, nơi sinh ra source-of-truth ở đâu, và kiểm soát nào còn lại?

### Glob được review bằng thực nghiệm

Khi glob đáng nghi, hãy tạo vài đường dẫn mẫu trong **repo demo/fixture có phép**, chạy scan và kiểm tra file nào được chọn. Đừng suy diễn chỉ từ cách `gitignore` khớp path; khả năng và ưu tiên glob của Semgrep CLI/rule/ignore có thể khác theo phiên bản.

## 7. `.gitignore` và `.semgrepignore`: tránh hiểu lầm

**`.gitignore`** thuộc Git: nó chủ yếu chỉ cách Git xử lý các file chưa tracked/ignore candidates. Một file đã tracked vẫn có thể nằm trong repository dù khớp pattern ignore. **`.semgrepignore`** là cơ chế ignore dành cho phạm vi mục tiêu Semgrep ở những phiên bản/mode hỗ trợ.

### Những điểm cần xác minh trên runner

- Semgrep CLI/version đang chạy có đọc `.gitignore` không, và theo quy tắc nào?
- Có hỗ trợ `.semgrepignore` ở root/subdirectory, và đường dẫn được diễn giải từ đâu?
- Trường hợp nested ignore, negation, explicit include/exclude tương tác thế nào?
- File tracked đã bị thêm vào Git trước đó có còn được scan nếu `.gitignore` khớp không?
- File untracked, newly generated sau build hoặc trong submodule có được xét không?
- Trong `semgrep scan` và `semgrep ci`, file discovery có khác không?
- Có những default skips/size/language limits nào ngoài hai file ignore?
- Có flags thay đổi VCS ignore behavior không; có bị CI wrapper thêm ngầm?

**Không khẳng định một thứ tự ưu tiên cố định cho mọi phiên bản.** Cách an toàn là **pin phiên bản CLI và test bằng danh sách target thực**.

### Ví dụ `.gitignore` của repo

```gitignore
# Ví dụ chính sách Git thông thường:
node_modules/
**/build/
**/target/
web/dist/
.env.local
```

Nếu `**/build/` đang ignore, Semgrep có thể không thấy source được sinh sau build trong `build/generated` (tùy mode/flags). Việc security team thêm `--include '**/build/generated/**'` cũng **không được mặc định** là sẽ ghi đè mọi ignore. Cần kiểm tra output/skip reason trong tool version được dùng.

### Ví dụ `.semgrepignore` sau khi review

```gitignore
# Ví dụ: chỉ exclude artifacts/cache đã phân loại.
web/node_modules/
web/dist/
**/build/classes/
**/target/classes/
**/.cache/
coverage/
```

Không thêm `**/generated/**` vào `.semgrepignore` trước khi inventory. Một bản policy chặt chẽ phải nói **generated code nào được loại và vì sao**, không dùng một blanket pattern vì tên folder.

### Khi nào không nên thay `.gitignore`?

`.gitignore` phục vụ developer/build workflow. Đôi khi cần tạo generated source để compile nhưng không muốn commit. Đừng sửa toàn bộ quy tắc Git chỉ để phục vụ Semgrep. Có thể giải quyết bằng:

- Tạo **bản sao source phù hợp** trong workspace dành cho scanner theo policy.
- Quét **template/generator source** là nguồn thật.
- Cấu hình Semgrep target chính xác ở job riêng cho generated security-sensitive code.
- Dùng complementary CodeQL analysis/extraction khi luồng dataflow qua mã sinh cần thiết.
- Báo **coverage gap** nếu không thể phân tích vùng bắt buộc, không giả PASS.

**Không tạo các bản sao generated chứa credential thật ra workspace hoặc public artifacts** chỉ để scanner có thể nhìn thấy.

## 8. `paths.include` và `paths.exclude` ở cấp rule

Có trường hợp ta muốn **quét file cho một số rule nhưng không áp một rule nhất định ở đó**. Đây là lý do dùng `paths` trong cấu hình rule, thay vì loại file khỏi tất cả phép kiểm tra.

Ví dụ một rule kiểm tra dangerous DOM sinks chỉ áp cho frontend được chỉ định:

```yaml
rules:
  - id: frontend-raw-html-sink-review
    languages: [javascript, typescript]
    severity: WARNING
    message: Review data origin and sanitization for HTML-parsing sink.
    patterns:
      - pattern-either:
          - pattern: $ELEMENT.innerHTML = $DATA
          - pattern: $ELEMENT.insertAdjacentHTML(..., $DATA)
    paths:
      include:
        - web/src/**
      exclude:
        - web/src/generated/**
```

**Giải thích:** `paths.include/exclude` là bộ lọc **phạm vi áp dụng của rule**, không là một cách bảo đảm file bị loại khỏi mọi rule khác. Ký pháp pattern, semantics của đường dẫn và cách `paths` tương tác với CLI filters cần được thử bằng `semgrep test`/scan trên phiên bản pin của nhóm. Ví dụ rule đơn giản này **chỉ tìm điểm cần review**, không tự chứng minh có DOM XSS.

### Trường hợp dùng rule-level exclusions

- Rule chỉ có ý nghĩa với `web/src/**`, không áp cho backend.
- Rule riêng cho Spring controllers nhưng không phù hợp với generated DTOs.
- Rule kiểm tra việc gọi `System.out.println` ở code production, không cần đánh vào test fixture logging.
- Rule dành cho SQL query builders, không áp vào sample docs.
- Rule kiểm tra security annotation trên production API, không áp vào test stubs.

### Nguy cơ khi dùng `paths.exclude` để che finding

Nếu có một SQLi thực trong `web/src/generated/**`, việc rule HTML không áp vào đó là bình thường, nhưng việc **mọi security rule đều bị loại** sẽ là lỗ hổng coverage. Khi một rule tạo noise, hãy xem liệu nên:

1. Sửa pattern/taint model.
2. Tách phạm vi rule bằng `paths` có giải thích.
3. Áp suppression cho finding cụ thể có bằng chứng.
4. Chỉ loại toàn file nếu đã chứng minh không cần source SAST ở đó.

**Không dùng rule path exclusions như công cụ tự động “giảm số alerts” mà không đánh giá false negatives.**

## 9. Phân loại mã sinh thay vì exclude theo tên

Mã sinh (**generated code**) là code được tạo bởi công cụ/template/IDL/schema, có thể được commit hoặc tạo lúc build. Nó không đồng nhất với **binary artifacts**, **vendor libraries** hay **test fixtures**.

### Bốn câu hỏi đầu tiên

1. **Nguồn sinh:** `.proto`, OpenAPI, GraphQL schema, ORM metamodel, annotation processor, template generator hay thư viện bên thứ ba?
2. **Artifact thực:** mã sinh có được biên dịch/chạy trong production không? Có thể trở thành network/controller/serialization sink không?
3. **Khả năng sửa:** team sửa file sinh trực tiếp hay phải sửa **schema/template/generator** rồi regenerate?
4. **Kiểm soát thay thế:** source template/IDL và runtime integration tests đã được quét/kiểm tra đủ chưa?

### Phân nhóm thực hành

| Nhóm | Ví dụ | Phạm vi đề xuất |
|---|---|---|
| **G1 — Thuần dữ liệu/khai báo** | TypeScript API types thuần, DTO field definitions | Có thể ưu tiên quét nguồn spec và rules phù hợp; không loại thiếu kiểm chứng |
| **G2 — Glue code chạy thật** | HTTP client wrapper, router stub, serializers | Cần kiểm tra liệu có nguồn/sink/credential handling |
| **G3 — Mã sinh có security policy** | Custom auth filter, validation adapter, query builder | **Ưu tiên giữ coverage** hoặc có phép kiểm thay thế đáng tin |
| **G4 — Build output** | JS minified bundle, `.class`, compiled assets | Thường không phải nguồn cho Semgrep source SAST; quét nguồn trước |
| **G5 — Bên thứ ba được vendored** | External SDK source snapshot | Đánh giá vendor/SCA và phần chỉnh sửa nội bộ |
| **G6 — Mã sinh bị sửa tay** | File `generated` nhưng engineer patch trực tiếp | Xem như **first-party source** cho rủi ro có thể giới thiệu |

**Không dùng một nhãn G1–G6 làm kết luận cố định**; cùng một thư mục có thể chứa nhiều loại file. Nên inventory tới mức pattern, loại file, module và trách nhiệm owner.

### Ví dụ rủi ro cụ thể

Một OpenAPI client có method tự thêm auth header:

```java
// LAB ONLY: không sao chép token thật vào log.
class GeneratedOrdersClient {
    void call(String token) {
        // Nếu code sinh ghi trực tiếp token -> cần kiểm chứng.
        logger.debug("Authorization header: {}", token);
    }
}
```

Mặc dù file “generated”, nếu nó thực sự được deploy và ghi credential vào log, **rủi ro là có thật**. Hướng sửa có thể là sửa generator/template và tái sinh code, kết hợp test canary; việc exclude folder khỏi Semgrep không làm rủi ro biến mất.

## 10. Mã sinh và “nguồn sự thật” (source of truth)

Nếu lỗi nằm trong 100 file được sinh từ cùng một template, sửa từng file output thường không bền vững. Nhưng chỉ quét template mà không đánh giá output có thể bỏ sót biến đổi do generator hoặc compiler.

```mermaid
flowchart LR
    A["OpenAPI / Proto / IDL / Templates"] --> B["Generator + phiên bản"]
    B --> C["Generated source"]
    C --> D["Compiler / bundler"]
    D --> E["Deployed artifact"]
    A --> F["Spec/schema checks"]
    C --> G["Selective Semgrep SAST"]
    C --> H["CodeQL/compile-aware analysis khi cần"]
    E --> I["Runtime API/DAST tests"]
    F --> J["Security coverage evidence"]
    G --> J
    H --> J
    I --> J
```

### Chiến lược ba lớp

- **Quét source-of-truth:** Template/generator code, OpenAPI spec, schema và build configuration bằng những rule phù hợp.
- **Quét generated source có ý nghĩa bảo mật:** Chọn các lớp được chạy thực và có source/sink/policy; cân nhắc dedupe findings theo generator/template.
- **Kiểm tra behavior:** API/browser tests/ZAP ở staging xác minh generated controller/client/serializer có thực hiện đúng điều kiện an toàn không.

Nếu quyết định **không quét generated source**, cần ghi **lý do + kiểm soát bù + người duyệt + ngày review**. Không cho phép một câu chung “mã sinh nên luôn bỏ qua”.

### Khi mã sinh chỉ xuất hiện sau build

Ví dụ `build/generated/sources/**` không tồn tại ở checkout ban đầu. Lệnh Semgrep chạy **trước bước generate** sẽ không thấy file. Nếu một job đặc biệt có nhiệm vụ quét generated security-sensitive source, phải:

1. Tạo nó bằng generator được pin/versioned.
2. Kiểm tra số file và provenance của output.
3. Xác nhận Semgrep/ignore filters cho phép đưa vào target.
4. Chạy rule phù hợp và báo target coverage riêng.
5. Không coi generated scan là bằng chứng mọi path có thật ở runtime.
6. Dọn workspace và không phát tán secrets/debug files.

**Timing trong CI là một phần của target selection.** Cùng một command nhưng chạy trước/sau codegen có thể cho tập file khác.

## 11. Spring Boot: generated Java, resources và file cấu hình

### Mã sinh Java thường gặp

- Annotation processor outputs như mapper implementations, JPA metamodel, DTO mappers.
- OpenAPI server/client generated controllers và model classes.
- Code sinh bởi protobuf/gRPC, schema, serialization frameworks.
- Build tool glue và classpath-generated sources.

Cần phân biệt **class implements logic business** với lớp chỉ chuyển DTO theo pattern chuẩn. Một mapper được sinh có thể copy những trường nhạy cảm như `tenantId` hoặc `isAdmin`; nếu API bind thẳng entity, nguy cơ mass assignment vẫn có thể xuất hiện dù code là generated.

### Không bỏ qua security config ở `resources`

```text
services/orders/src/main/
  java/com/example/orders/security/SecurityConfig.java
  resources/application.yml
  resources/application-prod.yml
  resources/templates/order.html
  resources/db/migration/V002__orders.sql
```

Nếu job dùng include `'**/src/main/java/**'`, nó có thể bỏ sót:

- Spring configuration `application.yml` có giá trị security-relevant.
- Thymeleaf templates `.html` với unescaped output.
- SQL migration có quyền hoặc schema thay đổi.
- Những file YAML/properties khác ảnh hưởng headers, sessions và logging.

**Các loại file này cần rule ngôn ngữ tương ứng**, không phải mặc định Semgrep sẽ tìm mọi lỗi trong YAML/HTML/SQL. Một rule Java không tự chạy trên template HTML. Chọn rulepack theo file format, framework và mục tiêu.

### Phân biệt generated SQL với SQL migration

Một thư mục `db/migration` có thể chứa **first-party source-of-truth** cho database deployment. Không exclude toàn bộ `resources` vì nó chứa vài file build artifacts. Nếu migration nguy hiểm, có thể cần rule riêng, database review hoặc kiểm thử schema, không nhất thiết dùng Java SQLi rule.

## 12. TypeScript/React: generated types không đồng nghĩa generated runtime

Frontend có nhiều nơi “generated”:

- OpenAPI generated TypeScript types.
- API clients có logic request, auth headers và base URL.
- GraphQL generated hooks/resolvers/types.
- JavaScript bundles dưới `dist` hoặc `build`.
- Storybook/static documentation outputs.
- CSS modules/generated CSS identifiers.

### Cần giữ gì?

**Types-only outputs** có thể ít rủi ro runtime hơn, nhưng nếu type declarations được dùng để generate runtime validators/serializers, phải xem generator/source.

**Generated API clients** là runtime code, có thể quản lý auth token, redirect, URL composition hoặc error display. Nếu client bị sửa tay, nguy cơ càng gần first-party code.

**Bundles/minified assets** thường gây báo trùng và có source files tương ứng; ưu tiên scan source và runtime/browser tests. Tuy nhiên nếu sản phẩm triển khai bundle **khác hẳn** source đã scan (ví dụ build từ package bên ngoài), cần kiểm tra artifact provenance; không dùng việc có `web/src` để tự khẳng định `dist` an toàn.

### Ví dụ false positive do duplicate generated client

Cùng một pattern `innerHTML` được chèn vào 50 generated files. Cần:

1. Xác minh có nhận **untrusted input** không.
2. Truy generator/template hoặc shared helper thực.
3. Ghi canonical finding và impacted outputs nếu cùng root cause.
4. Sửa template, regenerate, test lại.
5. Nếu rule match trusted constant, tạo suppression hẹp với bằng chứng.
6. Không tắt toàn bộ JavaScript/TypeScript rules do noise từ generated code.

## 13. Vendor code, dependencies và generated code không phải một thứ

Các nhóm này thường bị gộp bởi một pattern `vendor/**`, gây sai lầm.

| Nhóm | Ai chịu trách nhiệm code? | Chiến lược chủ đạo | Điều cần lưu ý |
|---|---|---|---|
| First-party source | Nhóm phát triển | SAST full/PR, code review | Phải có owner và regression |
| Generated first-party | Nhóm sở hữu generator/schema | SAST có chọn lọc + generator/source checks | Sửa template thay output |
| Third-party package | Vendor/upstream | SCA/dependency advisories, pin/update | SAST source có thể gây noise nhưng không thay SCA |
| Vendored fork có chỉnh sửa | Nhóm cũng chịu trách nhiệm phần fork | SAST cho phần sửa + SCA/patch tracking | Không tự loại như pure vendor |
| Build artifacts | Build pipeline | Source scan + artifact provenance/runtime checks | Không phải target source SAST điển hình |
| Synthetic fixtures | QA/security | Rule tests theo mục đích | Không tạo FP trong product findings |

**Một dependency có lỗ hổng phiên bản không được giải quyết bằng việc Semgrep không thấy alert trong `node_modules`.** Đó là mục tiêu của SCA/dependency management. Nhưng **custom patch** trong vendored code có thể tạo lỗ hổng mà tổ chức chịu trách nhiệm; cần coverage tương ứng.

## 14. File tracked, untracked, ignored và submodule: kiểm tra snapshot thực

Đường dẫn tồn tại trên ổ đĩa chưa chắc được Semgrep chọn; ngược lại, một file đang được Git theo dõi có thể vẫn bị Semgrep exclude theo policy riêng.

### Bốn loại trạng thái cần xét

| Trạng thái file | Ví dụ | Câu hỏi |
|---|---|---|
| **Tracked** | Controller đã commit | Có bị Semgrep ignore/CLI exclude không? |
| **Untracked** | File mới tạo trong working tree | Mode scan có xét, hay chỉ xét file tracked? |
| **Ignored by Git** | `build/generated/…`, `.env.local` | Có bị VCS filter bỏ qua không; cần kiểm soát khác không? |
| **Submodule hoặc workspace liên kết** | Shared auth library riêng | CI đã checkout/fetch đúng commit, target có tồn tại không? |

Một pipeline PR có thể chỉ dùng **snapshot của repository tại checkout**; file codegen xuất hiện sau đó, module nằm trong sparse checkout hoặc Git submodule chưa fetch sẽ không được xem xét cho dù pattern include trông đúng.

### Các lệnh điều tra trạng thái Git (chạy trong repo được phép)

```bash
# Liệt kê file tracked trong một thư mục giả định.
git ls-files -- services/orders/src/main

# Kiểm tra vì sao Git bỏ qua một path untracked cụ thể.
git check-ignore -v -- services/orders/build/generated/sources/example.java

# Quan sát working tree có file chưa commit hoặc thay đổi.
git status --short
```

**Giới hạn:** `git ls-files` liệt kê file theo Git, không phải một danh sách file Semgrep chắc chắn đã scan. `git check-ignore` chỉ giải thích luật Git; bỏ qua do `.semgrepignore`, CLI exclusions, parser/size limits hay rule path filters cần quan sát **Semgrep diagnostics** riêng. Tùy phiên bản, tracked file có thể không được `check-ignore` mô tả giống untracked file; không dùng một lệnh này làm oracle cho mọi target.

### Rủi ro security của file ignored có chứa secret

Một `.env.local` có credential thật không nên được đưa vào source SAST chỉ để chứng minh target coverage; nó **không nên được commit/đưa vào artifact**. Cần cơ chế phát hiện và ứng phó secret exposure phù hợp, rà soát git history và quản lý secret từ nền tảng được duyệt. Việc một file không được scanner chọn **không** có nghĩa dữ liệu trong đó được phép chia sẻ.

## 15. Monorepo và multi-module: chọn phạm vi theo sở hữu

Ví dụ monorepo có 6 services và 2 shared libraries. Có hai cách phổ biến:

- **Một full scan từ repo root**, với rulepack theo ngôn ngữ và loại đường dẫn, dùng thông tin target để báo coverage.
- **Nhiều shard theo service/language**, có manifest tổng xác nhận tất cả shard bắt buộc hoàn thành.

### Phân đoạn theo service

```mermaid
flowchart TD
    A["Inventory services + shared modules"] --> B["Orders scan"]
    A --> C["Billing scan"]
    A --> D["Notifications scan"]
    A --> E["Shared security scan"]
    B --> F["Aggregator"]
    C --> F
    D --> F
    E --> F
    F --> G{"All required targets analyzed?"}
    G -->|Không| H["SCAN_INCOMPLETE"]
    G -->|Có| I["Normalize findings + policy gate"]
```

Một shard chỉ scan `services/orders/**` có thể không đủ để phát hiện source-to-sink xuyên `shared/security/**`. Đánh giá engine/mode có hỗ trợ interfile analysis ở phạm vi đó hay không; việc truyền file vào hai jobs độc lập **không tự tạo được cross-job dataflow**.

### Tránh mất module khi thêm service

Đừng chỉ hardcode danh sách `orders`, `billing` trong workflow mãi mãi. Khi xuất hiện `services/notifications`, cần cơ chế:

1. Cập nhật inventory và owner.
2. Kiểm tra language/framework/build.
3. Thêm vào target scope/rulepack.
4. Thêm expected module vào coverage gate.
5. Nếu chưa có detector hỗ trợ, báo `COVERAGE_GAP` có trách nhiệm và deadline.
6. Xem lại DAST/runtime surface tương ứng.

### Phân đoạn theo ngôn ngữ

Một job Java security rules không phải bằng chứng đã kiểm tra React TypeScript, và ngược lại. Có thể chạy rule riêng:

```bash
# Hai command minh họa từ repository root, scopes được phê duyệt.
semgrep scan --config rules/java-security.yml services/orders/src/main
semgrep scan --config rules/ts-security.yml web/src
```

Chỉ gọi kết quả “toàn repo” nếu **mọi scope bắt buộc** có job tương ứng và aggregator kiểm soát missing jobs. Phải đo được Java/Kotlin/JS/TS/YAML/HTML và các loại ngôn ngữ thực trong inventory.

## 16. Tạo chính sách đường dẫn rõ ràng thay vì chồng glob tùy tiện

Một cấu hình tốt phải trả lời cả **vì sao scan** và **vì sao không scan**.

### Bảng phân loại mẫu

| Glob/đường dẫn | Quyết định | Lý do | Owner |
|---|---|---|---|
| `services/**/src/main/java/**` | REQUIRED | First-party Java production source | Backend |
| `services/**/src/main/kotlin/**` | REQUIRED | First-party Kotlin production source | Backend |
| `shared/security/**` | REQUIRED | Shared auth/authorization helpers | Platform/AppSec |
| `web/src/**/*.{ts,tsx}` | REQUIRED | Client-side logic và DOM | Frontend |
| `services/**/src/main/resources/templates/**` | REQUIRED_WITH_RULES | SSR output contexts | Web/AppSec |
| `services/**/src/main/resources/application*.yml` | REQUIRED_WITH_RULES | Config security-relevant | Platform |
| `api-spec/**` | REQUIRED_WITH_RULES | API contracts, input surface | API owner |
| `infra/k8s/**` | SEPARATE_POLICY | Deployment/IaC, rules riêng | DevOps |
| `web/node_modules/**` | EXCLUDED_FROM_SOURCE_SAST | Third-party packages | SCA owner |
| `web/dist/**` | EXCLUDED_FROM_SOURCE_SAST | Build artifact được tạo từ source đã scan | Frontend |
| `services/**/build/classes/**` | EXCLUDED_FROM_SOURCE_SAST | Binary artifacts | Build owner |
| `services/**/build/generated/**` | REVIEW_BY_GENERATOR | Generated source có thể chứa runtime logic | Service owner |
| `vendor/modified-forks/**` | REQUIRED_OR_SEPARATE_JOB | Fork do tổ chức bảo trì | Library owner |
| `fixtures/**` | SELECTIVE | Test data/rule fixtures | QA/AppSec |

**Đây là inventory mẫu, không phải file config Semgrep.** Những pattern như `**/*.{ts,tsx}`, brace expansion hay nested glob có thể không được parser glob của từng lớp hỗ trợ như shell người học tưởng; phải kiểm tra bằng một PoC trên tool version. Tránh copy inventory thành CLI flags một cách máy móc.

### Bốn nguyên tắc thiết kế

1. **Đường dẫn quan trọng đi trước:** Liệt kê REQUIRED targets từ threat model.
2. **Loại trừ có lý do:** Exclude chỉ khi chứng minh value nhỏ hoặc có kiểm soát thay thế.
3. **Phân loại theo bản chất, không chỉ tên folder:** `generated` và `vendor` có thể chứa first-party modifications.
4. **Có kiểm chứng tự động:** Mỗi lần đổi path rule/ignore, test target discovery và theo dõi coverage drift.

Một policy không đầy đủ có thể ít rủi ro hơn một policy tưởng là đầy đủ nhưng không đo được target thực tế: trường hợp đầu dễ nhìn thấy gap, trường hợp sau tạo sự tự tin sai.

## 17. Khi một file “đã chọn” nhưng vẫn không được phân tích

Target selection chỉ là **cửa đầu tiên**. Có những nguyên nhân khác khiến file không đóng góp finding:

- File extension/language không tương thích với những rule hiện có.
- Parser không hiểu cú pháp language version/framework.
- File quá lớn, file binary hoặc có giới hạn tài nguyên.
- Timeout/parse errors hoặc engine gặp lỗi.
- Rule-level `paths.include` không khớp dù scan root bao gồm file.
- Rule quá cụ thể và không bắt được pattern thật.
- File chỉ có metadata, trong khi lỗ hổng nằm ở generated runtime code khác.
- Custom wrapper/sanitizer/taint propagation chưa được model.
- Scope PR chỉ báo **new findings**, nên người dùng không thấy alerts cũ dù chúng tồn tại.
- File chưa được generate/copy vào container lúc scanner chạy.
- Một script wrapper quét nhầm thư mục rỗng.

### Phân biệt bốn trạng thái

| Trạng thái | Ý nghĩa | Cần làm |
|---|---|---|
| `SELECTED_AND_ANALYZED` | File đã đi qua parser và rule phù hợp | Có thể đánh giá findings |
| `SELECTED_BUT_NO_RELEVANT_RULE` | Target có mặt, không rule nào liên quan | Đánh giá rule coverage |
| `SKIPPED_BY_POLICY` | File bị ignore/include/exclude | Xem xét chủ đích và risk |
| `FAILED_OR_UNPARSED` | File không được xử lý đúng | Báo coverage gap, sửa parser/budget |
| `MISSING_FROM_SNAPSHOT` | File không có trong workspace | Sửa checkout/codegen/build timing |

Đây là **trạng thái chuẩn hóa do team tự định nghĩa** để quản trị; không phải các enum nguyên văn Semgrep CLI. Khi tạo báo cáo, ghi mapping từ diagnostics thật của phiên bản tool.

### “Không có finding” chưa đủ

Kể cả trạng thái `SELECTED_AND_ANALYZED`, một rule có thể không model được source-sink xuyên wrapper. Cần **positive fixtures cho nhóm lỗi ưu tiên** và triage với CodeQL/DAST để hiểu giới hạn nhận diện.

## 18. Quan sát target thực tế và lý do bị skip

Một lệnh `semgrep scan` có thể cung cấp thông tin số file scanned, skipped và diagnostics tùy mode, CLI version và output format. Cách vận hành đáng tin là **thu thập bằng chứng từ phiên bản đã pin**, thay vì chỉ tin văn bản success.

### Lệnh minh họa khi điều tra

```bash
# Trong repository root của lab.
semgrep scan --config rules/security --verbose .

# Xuất JSON vào vùng restricted để pipeline parse theo schema phiên bản.
semgrep scan --config rules/security \
  --json \
  --output restricted-semgrep-results.json \
  .
```

**Lưu ý:** `--verbose` có thể đưa đường dẫn và context vào CI logs; hạn chế quyền nếu repo chứa thông tin nhạy cảm. `restricted-semgrep-results.json` có thể chứa snippets/literal secret; không tự upload lên artifact chung.

### Kiểm tra những gì?

| Dữ liệu | Câu hỏi |
|---|---|
| Tool version/mode | Có phải đúng CLI và rule engine dự kiến không? |
| Scan roots | Có đúng repository directory và target arguments? |
| Scanned paths | Những source files cần thiết có mặt không? |
| Skipped paths/reasons | Vì `.semgrepignore`, `.gitignore`, CLI flags, size/parse hay lý do khác? |
| Rules loaded | Rulepack có được load hoàn chỉnh hay bị invalid config? |
| Language/parser warnings | Java/Kotlin/TSX/YAML có lỗi hoặc bị bỏ không? |
| Errors/exit status | Đã fail nhưng wrapper nuốt lỗi? |
| Findings | Có vị trí, rule ID, severity và provenance? |
| Output manifest | Commit/ruleset/coverage có được lưu cho lần sau? |

Semgrep JSON có thể có các trường mô tả paths/errors tùy phiên bản; **không hardcode parser production dựa trên một field chưa xác minh**. Thử các fixture có file deliberately skipped, xem định dạng thật và viết schema validation cho version đó.

### Kịch bản điều tra đường dẫn lạ

Giả sử `services/orders/src/main/java/OrderController.java` có mặt nhưng scanner không báo dù chứa canary detector:

1. Kiểm tra file thực có trong workspace đúng lúc scan.
2. Kiểm tra working directory, scan roots và CLI arguments.
3. Kiểm tra `.gitignore`/`.semgrepignore` và exclude/include patterns.
4. Kiểm tra rulepack có tải và languages có `java`.
5. Kiểm tra parse diagnostics và target size/time limits.
6. Quét riêng file trong **lab** với một rule probe đáng tin.
7. Nếu probe match khi scan riêng nhưng không khi scan repo, xem target discovery/ignore.
8. Nếu probe không match ngay cả khi scan riêng, xem rule syntax/parser/language.
9. Sau khi sửa, chạy full test và kiểm tra các file khác bị tác động bởi glob.
10. Ghi root cause vào coverage policy, không chỉ sửa command tạm.

## 19. Tự kiểm thử cấu hình đường dẫn bằng rule probe vô hại

Không nhất thiết phải chèn một lỗ hổng nguy hiểm vào repo để test include/exclude. Có thể tạo **một fixture Java nhỏ** ở **lab** với mẫu dễ nhận, và rule chỉ dùng để đo file discovery.

### Rule probe dành riêng cho bài tập

```yaml
# rules/target-probe.yml - CHỈ DÙNG TRONG LAB/TEST
rules:
  - id: java-target-reached-probe
    languages: [java]
    severity: INFO
    message: Test-only marker: this Java source reached the rule.
    pattern: System.out.println("TEST_ONLY_SEMGREP_TARGET_PROBE")
```

### File fixture bắt buộc phải được scan

```java
// services/orders/src/main/java/lab/RequiredProbe.java
// File fixture synthetic, không sử dụng trong production.
class RequiredProbe {
    static void probe() {
        System.out.println("TEST_ONLY_SEMGREP_TARGET_PROBE");
    }
}
```

### File fixture được dùng để thử exclusion

```java
// services/orders/build/generated/lab/GeneratedProbe.java
// Chỉ tồn tại ở workspace PoC cô lập.
class GeneratedProbe {
    static void probe() {
        System.out.println("TEST_ONLY_SEMGREP_TARGET_PROBE");
    }
}
```

### Chạy thử trong sandbox/repo demo

```bash
# Trong repo demo đúng cấu trúc bên trên.
semgrep scan --config rules/target-probe.yml --json \
  --output probe-full.json .

# Thử exclude có chủ đích, không sửa nguồn production.
semgrep scan --config rules/target-probe.yml \
  --exclude 'services/orders/build/generated/**' \
  --json \
  --output probe-excluded.json .
```

**Expected:** Khi file probe tồn tại và không bị ignore, rule Java nên tìm thấy marker ở `RequiredProbe.java`. Kết quả ở `GeneratedProbe.java` phụ thuộc chính sách file discovery hiện tại; nếu đã bị `.gitignore` bỏ qua, full run có thể không tìm thấy từ đầu. Không khẳng định nó sẽ xuất hiện nếu không kiểm tra VCS/ignore behavior.

### Đọc kết quả đúng

- **Required probe không xuất hiện:** đây là một signal để điều tra rule/file discovery/parser; không thể kết luận source production đã được bao phủ.
- **Generated probe không xuất hiện ở cả hai lần:** có thể do ignore từ trước, thiếu file hoặc rule mismatch; chưa chứng minh flag exclude hoạt động.
- **Generated probe có ở full run nhưng vắng ở excluded run:** có bằng chứng flag ảnh hưởng đúng fixture này.
- **Các file khác bị bỏ bất ngờ:** exclude pattern quá rộng hoặc rule scopes không rõ; phải sửa chính sách.
- **Marker xuất hiện trong output nhưng không phải file mục tiêu:** kiểm tra cùng string ở file khác, dùng `path` của finding và ID probe riêng nếu cần.

**Fixture probe chỉ chứng minh đường file có thể được rule áp dụng trong cấu hình đang thử**, không chứng minh bộ rule sản xuất bắt mọi lỗ hổng. Sau PoC, xóa/không đóng gói fixture vào runtime, hoặc giữ trong khu vực test được quản lý và loại khỏi production build theo chính sách.

## 20. Kiểm thử bằng ca lỗi thật và đối chứng an toàn

Sau khi kiểm chứng target selection, phải thử xem rulepack **thực sự phát hiện được nhóm lỗi ưu tiên**. Hai case Java sau chỉ dành cho static lab và không được triển khai ra môi trường truy cập công khai.

### Case nguy cơ SQL injection ở source Java

```java
// LAB ONLY: ví dụ sai có chủ đích để scanner phân tích.
class UnsafeOrdersSearch {
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;

    UnsafeOrdersSearch(org.springframework.jdbc.core.JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Object find(String userInput) {
        String sql =
            "SELECT id FROM orders WHERE code = '" + userInput + "'";
        return jdbc.queryForList(sql);
    }
}
```

### Case an toàn đối chứng bằng parameter binding

```java
class SafeOrdersSearch {
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;

    SafeOrdersSearch(org.springframework.jdbc.core.JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Object find(String userInput) {
        return jdbc.queryForList(
            "SELECT id FROM orders WHERE code = ?",
            userInput
        );
    }
}
```

### Bộ câu hỏi khi chạy Semgrep ruleset thật

1. Hai file có nằm trong target set và parser Java có chạy không?
2. Rule SQLi có chạy trên chúng không?
3. `UnsafeOrdersSearch` có cảnh báo không? Nếu không, do path hay rule logic?
4. `SafeOrdersSearch` có tạo cảnh báo sai không?
5. Nếu input đi qua nhiều function khác nhau, detector có dataflow support không?
6. Nếu SQL concat nằm trong generated source, có còn được scan không?
7. Nếu ta chỉ exclude generated source nhưng quét generator template, codeflow runtime có còn nhìn thấy?
8. Có cần CodeQL query/model bổ sung cho cross-file flow?
9. Nếu DAST trên staging không thấy SQLi, có chắc endpoint được gọi với auth/fixture đúng không?
10. Bản sửa có được xác minh với cùng rulepack, artifact và coverage không?

**Không dùng một finding Semgrep là bằng chứng khai thác.** Pattern detection là tín hiệu; muốn xác nhận SQLi phải có source-to-sink và điều kiện runtime/tham số hóa thật. DAST chỉ chạy trong scope được phép với dữ liệu giả, không gửi payload gây tác động lên hệ thống không sở hữu.

## 21. Ví dụ CI: tách lệnh quét và bộ kiểm tra coverage

Dưới đây là skeleton GitHub Actions để minh họa cách cấu hình roots và các điều kiện kiểm soát. **Nó chưa phải pipeline security-ready**: đường dẫn/ruleset giả định và bộ kiểm tra coverage phải do project thực hiện.

### Workflow ví dụ

```yaml
name: semgrep-source-scope-review

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Setup Python for Semgrep CLI
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install approved Semgrep CLI
        run: |
          # Minh họa: trong CI thật phải pin version.
          python -m pip install semgrep

      - name: Verify expected directories exist
        run: |
          test -d services/orders/src/main
          test -d shared/security/src/main
          test -d web/src

      - name: Scan approved source roots
        run: |
          mkdir -p restricted-output
          semgrep scan --config rules/security \
            --json \
            --output restricted-output/semgrep.json \
            services/orders/src/main \
            shared/security/src/main \
            web/src

      - name: Verify report is present
        run: |
          test -s restricted-output/semgrep.json

      - name: Gate coverage before publication
        run: |
          # Trong hệ thống thật: parse report/diagnostics theo
          # schema phiên bản, so sánh scanned files với inventory.
          # FAIL nếu missing required file/module hoặc parser errors.
          echo "Replace with approved coverage-check program"
```

### Những gì workflow chứng minh và chưa chứng minh

**Đã thể hiện:** roots phải rõ ràng, không tự ghi raw Semgrep output vào public artifact, có bước phân biệt scan và coverage.

**Chưa bảo đảm:** rulepack và CLI version đã pin, branch protection, parser/skip validation, báo cáo đã sanitize, source inventory đủ, CodeQL/DAST coverage hay severity gate. Vì bước cuối chỉ `echo`, **chạy nguyên skeleton và thấy PASS không được coi security gate đạt**.

### Triển khai thật cần thêm

- Pin action versions theo immutable commits và CLI image/package version theo chính sách supply chain.
- Validate nguồn rulepack và phạm vi `rules/security`.
- Tạo inventory từ nguồn có owner review; không để PR author tự sửa expected targets để vượt gate.
- Parse output Semgrep schema đã kiểm chứng, kiểm tra `errors`/diagnostics và actual scanned targets.
- Đảm bảo target roots/ignore rules không bỏ `application.yml`, templates hoặc thư viện chung ngoài ý muốn.
- Phân biệt findings mới, legacy, false positive, accepted risk.
- Không upload JSON có source snippets/secrets, chỉ publish sanitized summary.
- Tối ưu rulepack và độ sâu phù hợp PR; scheduled full scan bổ sung các target/paths khác.
- Nếu job scanner fail, downstream job vẫn có thể thu diagnostics **restricted**, nhưng gate không PASS.

## 22. PR scan, changed files và full scheduled scan

Một PR scan không nhất thiết phải scan đúng một tập file được sửa. Có ít nhất ba mô hình:

1. **Changed-file scan:** chỉ scan những file trong diff (nhanh, nhưng có thể bỏ shared library hoặc source-to-sink xuyên file).
2. **Full analysis + PR-only findings:** quét vùng rộng nhưng chỉ gate alerts mới so baseline.
3. **Incremental engine scan:** engine tối ưu bằng cache/trạng thái phân tích, có thể vẫn cần nhiều file ngoài diff.

### Tác động của include/exclude ở mỗi mode

| Mode | Nên chú ý | Rủi ro |
|---|---|---|
| Changed files | Diff base/head, rename, deletions, shared dependencies | Bỏ sink ở file không đổi |
| Full analysis/PR reporting | Target inventory và baseline | Tool chạy full nhưng reporting bị hiểu là “quét diff” |
| Incremental engine | Cache invalidation, phiên bản, scope còn nguyên? | Kết quả stale hoặc cache path sai |
| Scheduled full | Toàn target bắt buộc, generates, rules, CI budget | Cron chạy nhưng thiếu module |
| Release verification | Cùng commit/deploy artifact và profiles phù hợp | Không đối chiếu được code/report |

### Khi PR thay các file sau, có thể cần mở rộng phạm vi

- Shared authentication/authorization helper.
- Dependency/build/version config.
- Generator template hoặc OpenAPI schema.
- Framework security configuration.
- File ignore/ruleset/CI script.
- API gateway, proxy, session hoặc route mapping.
- DTO validation hoặc serialization helper.
- Thay đổi compiler/codegen làm output khác.

**Một PR chỉ sửa `.semgrepignore` cũng có thể tạo rủi ro lớn**: đó là thay đổi **security control**, không phải “chỉ một file config”. Nên yêu cầu AppSec/code-owner review cho ignore changes và chạy test coverage.

## 23. Kiểm soát thay đổi `.semgrepignore` và scope như code bảo mật

Một số loại PR cần được đánh dấu security-sensitive:

| Thay đổi | Rủi ro | Chính sách review gợi ý |
|---|---|---|
| Thêm `--exclude services/orders/**` | Mất cả service | Block nếu thiếu approval và alternate coverage |
| Đổi `--include` chỉ còn frontend | Backend không còn scan | Coverage diff + owner review |
| Thêm `**/generated/**` vào ignore | Mất generated security logic | Review inventory G1–G6 |
| Rule-level `paths.exclude` cho controller | Rule không còn áp vào HTTP source | Kiểm thử rule fixtures và owner |
| Chuyển `working-directory` | Root và relative globs khác | Re-run target inventory check |
| Nâng Semgrep CLI | Ignore/target/schema behavior có thể đổi | Pin, compare versions |
| Đổi codegen output location | Generated targets biến mất | Cập nhật inventory và health |
| Gỡ `src/main/resources/**` | Mất template/config findings | Có policy thay thế? |
| Bỏ shared module khỏi PR scan | Mất intermodule coverage | Bổ sung full/impact test |

### Kiểm soát trong review

1. Diff của ignore/CLI/rule paths phải được hiện rõ.
2. Người review thấy **before/after target counts và danh sách required files bị mất**.
3. Mỗi exclusion mới có reason, owner, effective scope và kỳ review.
4. Có test với fixture chứng minh glob đúng.
5. Có evidence scan trên commit head và baseline khi so được.
6. Không có “silent waiver” chỉ bằng cách thay ignore.
7. Gate không dựa vào số findings giảm để xác nhận change được phép.

### Phạm vi “unknown” không được auto-pass

Một service mới xuất hiện ở root mà không khớp include nên được đưa vào `NEW_TARGET_REVIEW_REQUIRED`, không tự coi “ngoài phạm vi” nếu nó nằm trong inventory sản phẩm. Khi công ty áp dụng module/service owner policy, quyền phê duyệt ngoại lệ cần tách khỏi người tạo code để tránh tự loại phần cần kiểm.

## 24. Manifest quét: lưu phạm vi và lý do loại trừ

Một bản ghi **scan manifest** dùng làm căn cứ kỹ thuật của kết quả:

```yaml
# Ví dụ schema nội bộ, KHÔNG phải file cấu hình trực tiếp của Semgrep.
scan_id: SAST-SEMGREP-SCOPE-003
service: orders-platform
trigger: scheduled-full
mode: semgrep-scan
commit_ref: approved-test-commit
tool:
  name: Semgrep
  version: approved-pinned-version
rulepack:
  ref: approved-rules-digest
working_directory: repository-root
requested_roots:
  - services/orders/src/main
  - services/billing/src/main
  - shared/security/src/main
  - web/src
targets:
  required_inventory_ref: appsec-source-inventory-v2
  expected_required_modules: 4
  analyzed_required_modules: PENDING
  scan_status: PENDING
ignore_policy:
  semgrepignore_ref: approved-commit
  gitignore_ref: approved-commit
  cli_exclusions:
    - web/node_modules/**
    - web/dist/**
generated_code:
  - path: services/orders/build/generated/**
    classification: REVIEW_BY_GENERATOR
    coverage_decision: PENDING
report:
  raw_storage: restricted
  published_summary: BLOCKED_UNTIL_VALIDATED
  parser_validation: PENDING
  coverage_validation: PENDING
owner: appsec-team
```

**Đây là dữ liệu giả.** Trường `PENDING` không được chuyển thành `PASS` khi chưa thực sự so diagnostics với inventory. Một manifest tự điền dựa trên command **không thay thế chứng cứ scanner đã chạy**.

### Tại sao dùng manifest?

- Tái hiện vì sao file có/không có trong run.
- Phân biệt finding mới do code đổi với rule/target đổi.
- Phát hiện **coverage drift** khi module mới xuất hiện.
- Không đóng finding cũ vì nó “biến mất” khỏi report sau exclude.
- Truy trách nhiệm ai chấp thuận bỏ một generated directory.
- Liên kết Semgrep với CodeQL và DAST khi phát hiện vùng mù.
- Đưa dữ liệu đủ vào quality gate mà không cần công bố raw code/token.

## 25. Chỉ số coverage hữu ích và hạn chế của chúng

### Chỉ số theo module/file

Có thể đo:

\[
C_{\text{modules}} =
\frac{\text{required modules analyzed successfully}}
{\text{required modules in approved inventory}}
\]

\[
C_{\text{files}} =
\frac{\text{required source files analyzed}}
{\text{required source files in approved snapshot}}
\]

**Quan trọng:** `analyzed` phải có định nghĩa vận hành. Một file đã đi qua discovery nhưng không có parser/rule phù hợp không thể được coi **coverage của nhóm lỗ hổng đó**.

### Chỉ số theo rule và kiểm soát

- Số security rules tải và chạy thành công trên language đúng.
- Số target parse errors, timeout hoặc file-size skips.
- Số required modules và paths bị ignore.
- Tỷ lệ generated security-critical code có coverage quyết định rõ.
- Số rule fixtures positive/negative còn pass.
- Số Semgrep/CodeQL findings mới được xác minh, FP và FN do manual review.
- Số target scope changes có approval.
- Số scheduled full scans thành công và độ tươi.
- Số DAST routes/roles đã được xác minh khi bổ sung runtime coverage.

### Không tối ưu theo file count mù quáng

Một file `SecurityConfig.java` có giá trị bảo mật lớn hơn 200 file generated DTO rỗng. Vì vậy, tổng file count 99% có thể vẫn thất bại nếu 1% thiếu là route xác thực hoặc SQL builder.

**Dùng cả danh mục bắt buộc và số liệu định lượng**. Nếu bắt buộc phải quét `shared/security/**`, việc thư mục ấy không xuất hiện là **FAIL**, dù phần trăm chung cao.

## 26. Gỡ lỗi theo tình huống: tại sao không tìm thấy finding?

| Tình huống | Nguyên nhân khả dĩ | Phép kiểm xác nhận |
|---|---|---|
| `results=[]` dù biết có SQL concat fixture | File bị ignore hoặc rule không match | Target probe + rule fixture |
| Chỉ Java controller có finding, Kotlin service không có | Kotlin ngoài include/ruleset | Inventory + parser/rule language |
| CodeQL thấy flow, Semgrep không thấy | Interfile/model hoặc rules khác | So query/rules và scope |
| Generated source không scan | Không tạo trước scan hoặc Git ignore | Xem build timing, target diagnostics |
| PR sạch nhưng full scan báo lỗi tại helper cũ | PR chỉ changed files hoặc new reachability | So scan root, dataflow và commit |
| Scan 0 findings sau chuyển working directory | Root tương đối thay đổi | Xem `pwd`/working-directory và args |
| Rule XSS không chạy trên Thymeleaf | Language/rule paths không hợp | Review template rules và `paths` |
| Mất cảnh báo sau exclude toàn `resources` | Bị bỏ template/config/SQL migrations | Diff target list |
| Quét cực chậm do `node_modules` | Third-party tree/duplicates | Ignore có chọn lọc, SCA riêng |
| Đổi `.semgrepignore` khiến 300 alerts biến mất | Coverage regression, không phải fix | Compare before/after paths |
| Đầy cảnh báo SQL ở generated clients | Duplicate pattern hoặc generator root cause | Triage + normalize canonical findings |
| Semgrep pass nhưng CodeQL không extract Gradle | Scan integrity khác nhau | Không gộp các tool thành “full pass” |
| ZAP 0 alerts dù Semgrep báo HTML sink | DAST chưa tới auth/route/DOM | Guided staging journey + context assertions |
| Semgrep report chứa key trong source snippet | Publication safety fail | Sanitize/restrict, rotate nếu secret thực |
| Untracked source chưa có trong CI | Checkout/commit/codegen mismatch | Xác định snapshot và expected path |

**Phương pháp triage:** luôn phân biệt **target discovery → parsing/rule selection → detection → runtime verification → reporting**. Nếu nhảy ngay tới “false negative của Semgrep” khi file chưa được đưa vào target, nhóm có thể sửa rule không đúng chỗ.

## 27. Bài thực hành: thiết kế ignore/include cho monorepo giả

**Bối cảnh:** Ứng dụng `orders-platform` có Java Spring backend, Kotlin notification worker, TypeScript SPA và mã OpenAPI client được sinh. Nhóm đang dùng một command chung:

```bash
semgrep scan \
  --config rules/security \
  --exclude '**/build/**' \
  --exclude '**/generated/**' \
  --exclude '**/src/test/**' \
  .
```

Command này **có thể** loại nhiều file không cần thiết nhưng cũng có thể bỏ generated security glue và test fixtures cần thiết; nó không có bằng chứng runtime/module coverage.

### Nhiệm vụ 1 — Lập inventory

Điền bảng cho các đường:

| Path | Loại dữ liệu | Có chạy production? | Quyết định đề xuất |
|---|---|---|---|
| `services/orders/src/main/java/**` | First-party Java | Có | REQUIRED |
| `services/notify/src/main/kotlin/**` | First-party Kotlin | Có | REQUIRED khi tool/rules hỗ trợ |
| `shared/security/src/main/**` | Shared policy | Có | REQUIRED |
| `web/src/**` | Frontend TypeScript | Có | REQUIRED |
| `web/src/generated/client.ts` | Generated API client | Có | REVIEW_BY_GENERATOR |
| `services/orders/build/generated/sources/**` | Codegen/annotation processor | Tùy file | REVIEW_BY_GENERATOR |
| `services/orders/src/main/resources/templates/**` | SSR templates | Có | REQUIRED_WITH_RULES |
| `services/orders/src/main/resources/application.yml` | Runtime config | Có | REQUIRED_WITH_RULES |
| `web/node_modules/**` | Dependencies | Có qua bundling nhưng không là first-party source | EXCLUDE_FROM_SOURCE_SAST + SCA |
| `web/dist/**` | Build output | Triển khai | Exclude nếu source/provenance được kiểm soát |
| `fixtures/test-only/**` | Synthetic test data | Không | SELECTIVE |
| `vendor/custom-fork/**` | Third-party code đã chỉnh | Có | REQUIRED/SEPARATE_JOB |

Không điền “mã sinh = vô hại” trước khi xét source-of-truth và runtime behavior.

### Nhiệm vụ 2 — Viết chính sách giảm loại trừ rộng

Tạo đề xuất:

- Giữ exclude cho build binaries và caches đã xác minh.
- Không dùng blanket `**/generated/**` nếu chưa phân loại.
- Dành một job/coverage decision riêng cho `build/generated/sources/**` và `web/src/generated/**`.
- Dùng `paths` của rule để giảm noise theo ngữ cảnh thay vì loại target khỏi toàn bộ rules.
- Giữ source security configurations/templates, kể cả chúng không phải Java.

### Nhiệm vụ 3 — Kiểm chứng trên file fixture

Tạo **2 Java probe files test-only** ở một repo demo, một tại first-party source, một trong generated source. Chạy `rules/target-probe.yml` của mục 19 với và không với exclude. Xem những file nào thực sự được Semgrep báo match/skip; xác định nguyên nhân nếu khác dự đoán.

### Nhiệm vụ 4 — Kiểm thử rule phát hiện thật

Chạy rulepack đã duyệt với `UnsafeOrdersSearch` và `SafeOrdersSearch` (mục 20); ghi observed results và lý do. Nếu Semgrep không tìm thấy lỗi, kiểm tra **target/rule** trước khi quy kết detector false negative.

### Nhiệm vụ 5 — Thiết kế CI gate

Yêu cầu:

- Module Java, Kotlin (nếu có rule/model hỗ trợ), shared security và TS production phải có coverage đúng profile.
- Unknown generated code phải có owner review.
- Parse errors hoặc file required bị skip → `SCAN_INCOMPLETE`.
- Rulepack không được load → `SCAN_FAILED`.
- Finding mới confirmed high/critical → xử lý gate theo policy.
- Không upload raw Semgrep JSON có source/secret.
- Định kỳ full scan bao phủ phần PR scan đã giảm scope.

### Nhiệm vụ 6 — Báo cáo quyết định

```yaml
exercise_id: SAST-SEMGREP-PATHS-003
service: orders-platform
status: DESIGN_ONLY
scan:
  tool: Semgrep
  version: pinned-in-real-ci
  working_directory: repository-root
  scope: approved-source-inventory
targets:
  required: [orders-java, notify-kotlin, shared-security, web-ts]
  generated_review: [openapi-client, java-annotation-output]
  excluded_with_reason: [node_modules, build-binaries, dist]
tests:
  target-probe: NOT_RUN
  sql-positive: NOT_RUN
  sql-negative: NOT_RUN
coverage:
  required_modules: NOT_VERIFIED
  parse_and_rule_health: NOT_VERIFIED
publication: sanitized-summary-only
owner: appsec-and-service-teams
```

**`DESIGN_ONLY` nghĩa là mới có kế hoạch**, không phải Semgrep đã thực chạy thành công.

## 28. Câu hỏi tự kiểm tra

1. **Lệnh `semgrep scan .` có tự bảo đảm mọi file trong repo được quét?** Không. Còn ignore, language/rule, parser/size limits và trạng thái workspace.
2. **`--include` có chức năng gì?** Giới hạn target theo pattern cho lần chạy; phải thử semantics cùng các filter khác.
3. **`--exclude` làm gì?** Loại target theo pattern; dùng quá rộng có thể tạo vùng mù.
4. **`.gitignore` và `.semgrepignore` giống hệt nhau?** Không. Chúng phục vụ các cơ chế khác nhau; tương tác tùy version/mode.
5. **File đã tracked có chắc Semgrep scan dù trùng `.gitignore`?** Không được giả định; kiểm chứng actual target.
6. **Rule `paths.exclude` có luôn loại file khỏi tất cả rules?** Không; nó chỉ ràng buộc phạm vi rule ấy.
7. **Semgrep báo 0 alerts thì chắc không có SQLi?** Không nếu file, rule hoặc parser không chạy đúng.
8. **Nên loại toàn `generated/**`?** Không trước khi phân loại runtime behavior và generator/source-of-truth.
9. **Một OpenAPI client sinh code nhưng ghi token vào log có cần quan tâm?** Có; generated runtime code vẫn có thể gây lộ dữ liệu.
10. **Có thể chỉ quét generator templates?** Tùy risk; cần đánh giá generated output và kiểm chứng behavior.
11. **Node modules đã exclude khỏi source SAST có nghĩa dependencies an toàn?** Không; dùng SCA và quản lý dependencies.
12. **File template HTML có được quét bởi Java rule?** Không mặc định; phải có rule/ngôn ngữ phù hợp.
13. **Working directory CI có ảnh hưởng target?** Có. Relative roots/globs có thể đổi nghĩa.
14. **Một file trong target set đã chứng minh rule SQLi chạy ở đó?** Không; còn language/rule path/model.
15. **Tại sao dùng probe fixture?** Để xác minh file có thể đi tới parser/rule trong cấu hình hiện tại.
16. **Probe không match có nghĩa thư mục bị exclude?** Chưa chắc; có thể rule/parser/file không sẵn.
17. **Một file được bỏ vì parse error có phải TN không?** Không; đó là coverage gap.
18. **PR thay `.semgrepignore` có nên cần security review?** Có; nó có thể làm biến mất findings thật.
19. **Hai shard đều báo PASS có chắc full repo được scan?** Không nếu inventory còn shard/module thứ ba không chạy.
20. **Có nên đánh dấu fixed khi alert mất sau khi đổi ignore?** Không; kiểm tra coverage và root cause.
21. **Semgrep và CodeQL có thay DAST ZAP không?** Không; SAST phân tích mã, DAST quan sát runtime.
22. **DAST 0 alerts khi route chỉ trả 401 có đáng tin?** Không; auth coverage incomplete.
23. **Đâu là metric coverage tốt?** Kết hợp required paths/modules, parser/rule health và risk-sensitive targets, không chỉ file count.
24. **Semgrep JSON có thể publish nguyên lên ticket chung?** Không mặc định; source snippets/secret có thể bị lộ.
25. **Vì sao cần full scan định kỳ ngoài PR?** Để bù changed-file blind spots, rule updates và drift trong target scope.

## 29. Checklist trước khi chốt phạm vi Semgrep

- [ ] Có inventory service/modules, ngôn ngữ, frameworks và file formats quan trọng.
- [ ] Biết working directory/scan roots thực tế trong CI runner.
- [ ] Phân biệt target discovery, rule-level paths, parsing và detection.
- [ ] `--include` dùng có chủ đích, không vô ý bỏ backend/shared security.
- [ ] `--exclude` được review theo từng nhóm, không dùng blanket pattern để giảm alert.
- [ ] Đã kiểm tra `.gitignore`, `.semgrepignore` và các flags ảnh hưởng target trên phiên bản pin.
- [ ] File tracked/untracked/ignored, submodules và generated outputs được xem xét theo snapshot.
- [ ] Source production Java/Kotlin/TS, templates và config có rule/coverage phù hợp.
- [ ] Generated code được phân loại theo nguồn sinh, runtime role và ownership.
- [ ] Đã tách generated DTO/types khỏi generated HTTP/security/query runtime logic.
- [ ] Nếu generated code loại khỏi SAST, có lý do, owner, kiểm soát bù và review date.
- [ ] Vendor/SCA, build artifacts và test fixtures không bị gộp tùy tiện với generated source.
- [ ] Rule `paths.include/exclude` có fixture test và không tạo vùng mù cho các rule khác.
- [ ] Đã thử positive/negative probe và một ca security rule thật bằng dữ liệu synthetic.
- [ ] Đã đọc scanned/skipped/errors từ output/diagnostics phiên bản công cụ.
- [ ] Không coi exit code 0 hay `results=[]` là toàn bộ source an toàn.
- [ ] Scan integrity và coverage gate phân biệt `SCAN_FAILED`, `SCAN_INCOMPLETE` và `PASS_WITHIN_SCOPE`.
- [ ] CI có manifest commit/tool/rulepack/roots/ignore/coverage/owner.
- [ ] Changes to ignore/roots/rule paths cần code-owner/AppSec review.
- [ ] PR nhanh có định nghĩa analysis/reporting scope; full scan định kỳ bù phần thiếu.
- [ ] Không đánh dấu finding fixed chỉ vì thay đổi target/filter.
- [ ] Raw Semgrep report được bảo vệ; chỉ chia sẻ summary đã giảm dữ liệu.
- [ ] Có đường escalations khi source/rule/parser unsupported và cần CodeQL/DAST hoặc manual review.
- [ ] Có quy trình revalidate khi repo/module, codegen hoặc Semgrep version thay đổi.

**Kết luận:** Cấu hình đường dẫn cho Semgrep là một **quyết định về phạm vi kiểm soát bảo mật**, không chỉ là tối ưu thời gian chạy. `--include`, `--exclude`, `.semgrepignore`, `.gitignore`, scan roots và `paths` ở cấp rule phải được hiểu và **kiểm chứng trên snapshot, phiên bản, working directory và rulepack thực tế**. Mã sinh cần được phân loại theo vai trò runtime và nguồn sinh; không được mặc nhiên coi thư mục `generated` là vô hại. Kết quả đáng tin phải có **inventory bắt buộc, dữ liệu scanned/skipped/parse errors, PoC có fixture và coverage gate fail closed**. Khi kết hợp Semgrep với CodeQL để xem các đường dataflow phức tạp và ZAP để xác minh hành vi trên staging, nhóm DevSecOps có thể vừa giảm cảnh báo trùng, vừa không bỏ quên các vùng mã nguồn quan trọng trong CI/CD.
