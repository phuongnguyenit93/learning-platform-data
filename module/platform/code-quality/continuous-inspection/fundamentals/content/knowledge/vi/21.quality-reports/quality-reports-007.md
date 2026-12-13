# Xuất báo cáo máy đọc được và định dạng tích hợp như SARIF

Continuous inspection tạo ra nhiều kết quả: finding từ static analysis, vị trí vi phạm, severity, trạng thái theo baseline, coverage, test result và metric chất lượng. Nếu chỉ xuất HTML hoặc ảnh chụp dashboard, con người có thể đọc nhưng CI, code review platform, hệ thống quản lý finding và dashboard khác khó trao đổi dữ liệu một cách tự động. Báo cáo máy đọc được (machine-readable report) giải quyết vấn đề này bằng một cấu trúc dữ liệu ổn định để các công cụ có thể nhập, lọc, đối chiếu và tổng hợp.

SARIF (Static Analysis Results Interchange Format) là một định dạng JSON chuẩn hóa để trao đổi kết quả phân tích tĩnh. Nó mô tả công cụ và rule đã chạy, các kết quả được phát hiện, vị trí trong artifact nguồn, thông điệp, mức độ, fingerprint, luồng dữ liệu và một số thông tin hỗ trợ khắc phục. SARIF giúp đưa finding từ scanner vào code review hoặc code scanning platform mà không cần viết một bộ chuyển đổi riêng cho từng công cụ.

SARIF không phải định dạng chung cho mọi loại dữ liệu CI. Coverage, test execution, dependency inventory và artifact provenance có thể cần định dạng riêng như JaCoCo XML, JUnit XML, CycloneDX hoặc SPDX. Thiết kế báo cáo tốt cần chọn đúng định dạng cho từng loại bằng chứng, liên kết chúng bằng commit và inspection run ID, rồi giữ lại dữ liệu gốc để truy nguyên.

## 1. Vì sao cần báo cáo máy đọc được?

Một scanner có thể tìm thấy lỗi, nhưng giá trị của finding tăng lên khi hệ thống khác có thể sử dụng nó mà không phải phân tích lại log văn bản. Báo cáo máy đọc được hỗ trợ:

- Hiển thị finding trực tiếp trên dòng code trong pull request.
- Đưa kết quả vào code scanning dashboard hoặc hệ thống quản lý issue.
- So sánh finding giữa hai lần phân tích và nhận diện finding mới, còn tồn tại hoặc đã biến mất.
- Tổng hợp kết quả từ nhiều scanner theo rule, severity, module hoặc nhóm sở hữu.
- Tự động kiểm tra Quality Gate và lưu bằng chứng gắn với commit.
- Tìm kiếm, lọc, xuất dữ liệu hoặc tạo báo cáo quản trị mà không phải đọc HTML bằng tay.
- Lưu kết quả lịch sử để phục vụ audit và điều tra regression.

Một báo cáo HTML vẫn hữu ích cho người đọc vì có thể trình bày biểu đồ, filter và ngữ cảnh trực quan. Báo cáo máy đọc được bổ sung khả năng tích hợp. Trong nhiều hệ thống, nên xuất cả hai từ cùng một lần phân tích.

## 2. Chọn định dạng theo loại dữ liệu

Không nên ép mọi kết quả vào một định dạng. Mỗi định dạng được thiết kế cho một loại dữ liệu và có các trường chuẩn khác nhau.

| Loại dữ liệu | Định dạng thường gặp | Nội dung chính | Mục đích |
|---|---|---|---|
| Static analysis findings | SARIF 2.1.0 | Rule, result, severity, location, message, fingerprint, code flow | Tích hợp finding vào code review/code scanning |
| Test execution | JUnit XML hoặc định dạng tương đương | Test suite, test case, pass/fail, duration, failure/error | Hiển thị test report và theo dõi test thất bại |
| Java coverage | JaCoCo XML | Package, class, source file, line/branch/instruction counters | Nhập coverage vào công cụ phân tích hoặc dashboard |
| JavaScript/TypeScript coverage | LCOV hoặc Cobertura XML tùy công cụ | File, line/function/branch coverage | Tổng hợp coverage từ test runner |
| Style/lint findings | SARIF hoặc XML/JSON riêng của tool | Rule, file, dòng, thông điệp | Tích hợp hoặc xử lý bằng adapter |
| Dependency inventory | CycloneDX hoặc SPDX | Component, version, dependency relationship, license | SBOM và quản lý thành phần phần mềm |
| Báo cáo tổng hợp cho người đọc | HTML/PDF | Bảng, biểu đồ, giải thích, kết luận | Review và chia sẻ kết quả |
| Dữ liệu nội bộ tùy biến | JSON/CSV theo schema được quản lý | Metric hoặc metadata riêng | Trao đổi giữa hệ thống nội bộ |

SARIF phù hợp nhất với kết quả phân tích tĩnh. Không nên giả định SARIF thay thế được JaCoCo XML hoặc JUnit XML. Nếu nền tảng hỗ trợ thêm metric tùy biến trong SARIF `properties`, cần ghi rõ schema và vẫn giữ định dạng chuyên biệt khi consumer cần dữ liệu coverage/test chuẩn.

## 3. SARIF là gì?

SARIF là viết tắt của *Static Analysis Results Interchange Format*. Phiên bản phổ biến được dùng để tích hợp kết quả phân tích mã là SARIF 2.1.0. Tài liệu chuẩn định nghĩa một cấu trúc JSON để mô tả lần chạy công cụ phân tích và các kết quả mà công cụ tạo ra.

Một SARIF log thường có các thành phần cấp cao:

- `version`: phiên bản SARIF của tài liệu, thường là `2.1.0`.
- `$schema`: URI của JSON schema dùng để kiểm tra cấu trúc.
- `runs`: một hoặc nhiều lần chạy công cụ.
- `tool.driver`: thông tin scanner, phiên bản và danh mục rule.
- `results`: các finding được phát hiện trong lần chạy.
- `artifacts`: thông tin về các file được tham chiếu khi cần.
- `invocations`: thông tin về lần thực thi, trạng thái thành công và thông báo công cụ.

Một file có thể chứa nhiều run, ví dụ kết quả từ nhiều lần chạy hoặc nhiều công cụ được gom vào một SARIF log. Trong thực tế, việc xuất một run cho mỗi scanner thường giúp provenance và ownership rõ hơn; nếu gom nhiều tool, mỗi run vẫn cần giữ metadata riêng.

## 4. Cấu trúc cốt lõi: tool, rule và result

Ba khái niệm quan trọng nhất là:

**Tool** mô tả công cụ đã chạy, ví dụ scanner, analyzer hoặc linter. Metadata thường có tên, phiên bản, URI thông tin và danh sách rule mà tool có thể phát hiện.

**Rule** mô tả một tiêu chuẩn hoặc điều kiện phân tích. Rule có định danh `id`, mô tả ngắn, mô tả đầy đủ, liên kết trợ giúp và cấu hình mặc định như mức độ.

**Result** là một lần rule được kích hoạt tại một vị trí cụ thể. Result có `ruleId`, message, location, level và các thuộc tính bổ sung như fingerprint hoặc code flow.

Một rule có thể tạo nhiều result. Ngược lại, một result thường tham chiếu đến rule đã khai báo trong `tool.driver.rules` bằng `ruleId` và có thể có `ruleIndex` để trỏ đến phần tử tương ứng trong danh sách rule.

### Những trường thường được dùng

| Trường SARIF | Vai trò |
|---|---|
| `tool.driver.name` | Tên công cụ tạo kết quả |
| `tool.driver.version` | Phiên bản tool/analyzer |
| `tool.driver.rules[].id` | Rule ID ổn định |
| `shortDescription` / `fullDescription` | Mô tả ngắn và đầy đủ của rule |
| `helpUri` / `help` | Liên kết hoặc nội dung hướng dẫn |
| `defaultConfiguration.level` | Mức mặc định của rule |
| `results[].ruleId` | Rule đã tạo finding |
| `results[].level` | Mức của result trong lần phát hiện |
| `results[].message.text` | Thông điệp cho người đọc |
| `results[].locations` | Vị trí finding trong source/artifact |
| `partialFingerprints` | Dữ liệu giúp nhận diện finding giữa các lần chạy |
| `baselineState` | Trạng thái so với baseline khi được cung cấp |

Không phải trường nào cũng bắt buộc trong mọi tình huống. Cần tuân theo SARIF schema và yêu cầu của consumer. Không tự tạo thuộc tính ngoài chuẩn rồi giả định mọi nền tảng sẽ hiểu cùng một nghĩa.

## 5. Ví dụ SARIF 2.1.0 tối giản

Ví dụ sau minh họa một finding về xử lý exception trong Java. Đây là ví dụ rút gọn để hiểu cấu trúc; đường dẫn schema, thông tin tool và fingerprint trong hệ thống thật phải do pipeline tạo ra.

```json
{
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleJavaAnalyzer",
          "version": "1.4.0",
          "rules": [
            {
              "id": "JAVA-ERR-004",
              "shortDescription": {
                "text": "Không bỏ qua exception"
              },
              "fullDescription": {
                "text": "Exception bị bỏ qua có thể làm caller tiếp tục với trạng thái không hợp lệ."
              },
              "helpUri": "https://quality-docs.example/rules/JAVA-ERR-004",
              "defaultConfiguration": {
                "level": "warning"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA-ERR-004",
          "ruleIndex": 0,
          "level": "warning",
          "message": {
            "text": "Exception từ repository bị bỏ qua. Hãy xử lý lỗi hoặc truyền lỗi lên caller phù hợp."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/example/PaymentReader.java"
                },
                "region": {
                  "startLine": 84,
                  "endLine": 87
                }
              }
            }
          ],
          "partialFingerprints": {
            "primaryLocationLineHash": "example-stable-hash"
          }
        }
      ]
    }
  ]
}
```

Trong ví dụ:

- `version` xác định phiên bản SARIF, không phải phiên bản scanner.
- `tool.driver.version` là phiên bản của analyzer.
- `rules` chứa mô tả rule và liên kết hướng dẫn.
- `results` chứa finding thực tế.
- `artifactLocation.uri` chỉ ra file nguồn tương đối với root được consumer hiểu.
- `region.startLine` và `endLine` chỉ vị trí dòng; số dòng SARIF bắt đầu từ 1.
- `partialFingerprints` hỗ trợ nhận diện result qua các lần chạy, nhưng cách tạo hash cần ổn định và phù hợp với tool.

Đường dẫn `quality-docs.example` và fingerprint trong ví dụ chỉ mang tính minh họa. Không dùng giá trị giả này trong báo cáo thực tế.

## 6. Mapping severity và trạng thái finding

Các scanner có thể dùng hệ severity khác nhau như Blocker/Critical/Major/Minor/Info hoặc Critical/High/Medium/Low. SARIF `level` có các giá trị phổ biến `error`, `warning`, `note` và `none`. Việc ánh xạ phải được định nghĩa rõ, không có phép chuyển đổi tự động duy nhất phù hợp mọi tổ chức.

Ví dụ mapping khái niệm:

| Severity nội bộ | SARIF level có thể dùng | Ghi chú |
|---|---|---|
| Blocker/Critical | `error` | Dùng khi chính sách xem đây là lỗi nghiêm trọng cần chú ý ngay |
| Major/High | `warning` hoặc `error` | Chọn theo mức chặn của policy và cách consumer hiển thị |
| Minor/Medium | `warning` hoặc `note` | Không nên làm mất mức severity gốc nếu consumer cần phân biệt |
| Info/Low | `note` | Thông tin hoặc khuyến nghị ít nghiêm trọng |
| Không có mức độ | `none` hoặc bỏ qua theo mapping | Cần tránh diễn giải thiếu dữ liệu thành mức an toàn |

Nên giữ severity gốc trong thuộc tính có schema rõ ràng hoặc metadata của hệ thống nguồn, bên cạnh `level`. Không nhồi mức độ bảo mật vào `level` nếu consumer cần một thang điểm riêng; SARIF có thể mang các thuộc tính mở rộng như `security-severity` trong `properties` theo quy ước được hỗ trợ.

### Baseline state không phải trạng thái vòng đời issue

SARIF có thể mô tả `baselineState` như `new`, `unchanged`, `updated` hoặc `absent` để biểu thị kết quả so với baseline. Đây không đồng nghĩa với trạng thái quản lý issue như Open, Confirmed, Fixed, Accepted Risk hoặc False Positive. Một result `absent` trong lần phân tích hiện tại có thể cho biết finding trước đó không còn xuất hiện; hệ thống quản lý issue vẫn cần quyết định cách đóng hoặc lưu lịch sử theo chính sách.

Không nên đánh dấu finding là fixed chỉ vì nó không xuất hiện trong một report thiếu dữ liệu hoặc một lần chạy thất bại. Cần xác nhận scanner chạy thành công trên đúng phạm vi và commit.

## 7. Vị trí source và URI cần chuẩn hóa

Một finding chỉ hữu ích khi consumer mở được đúng file và dòng. Đây là một trong các nguyên nhân phổ biến khiến SARIF upload thành công nhưng annotation không xuất hiện đúng chỗ.

### Dùng đường dẫn tương đối khi có thể

Đường dẫn trong `artifactLocation.uri` thường nên tương đối với source root hoặc URI base mà consumer biết. Ví dụ:

```text
src/main/java/com/example/PaymentReader.java
```

Đường dẫn tuyệt đối như `C:\agent\_work\12\s\src\...` hoặc `/home/runner/work/repo/repo/src/...` phụ thuộc workspace của một runner cụ thể và có thể không được consumer ánh xạ. Đường dẫn tuyệt đối còn có thể làm lộ tên user, cấu trúc máy hoặc thông tin nội bộ.

### Chuẩn hóa path

- Dùng separator `/` trong URI SARIF thay vì phụ thuộc separator của hệ điều hành.
- Giữ đúng chữ hoa/chữ thường của file path; CI Linux phân biệt casing.
- Xác định rõ root mà URI tương đối được tính từ.
- Nếu cần, dùng `uriBaseId` và `originalUriBaseIds` để biểu diễn URI base theo SARIF.
- Encode ký tự đặc biệt theo quy tắc URI; không tự nối chuỗi path không an toàn.
- Đảm bảo file tồn tại trong revision mà consumer dùng để hiển thị annotation.

### Dòng và vùng mã

`region.startLine` là số dòng bắt đầu từ 1. Có thể bổ sung `endLine`, `startColumn` và `endColumn` khi tool có thông tin chính xác. Nếu scanner chỉ biết vị trí file mà không biết dòng, không tự bịa line number. Consumer có thể hiển thị finding ở mức file hoặc trong danh sách thay vì annotation inline.

Nếu line number vượt quá số dòng trong source của commit được upload, kiểm tra report có được tạo từ cùng commit không và có bước format/generate code sau scan làm thay đổi file không.

## 8. Fingerprint và deduplication giữa các lần chạy

Một finding có thể dịch chuyển dòng khi lập trình viên thêm comment hoặc refactor. Nếu identity chỉ dựa vào `file path + line number`, cùng một vấn đề có thể bị xem là finding mới sau mỗi thay đổi nhỏ.

SARIF hỗ trợ `partialFingerprints` để công cụ cung cấp một hoặc nhiều giá trị nhận diện kết quả. Cách tạo fingerprint là trách nhiệm của tool; nên ưu tiên đặc điểm ổn định của rule và đoạn mã/ngữ cảnh thay vì chỉ dùng vị trí tuyệt đối.

Các nguyên tắc:

- Dùng rule ID ổn định qua các lần chạy.
- Chuẩn hóa đường dẫn tương đối theo repository root.
- Kết hợp thông tin về symbol, token context hoặc vùng mã nếu scanner có thể tạo ổn định.
- Không đưa absolute workspace path vào fingerprint.
- Xử lý rename/move để tránh đóng finding cũ rồi tạo finding mới giả tạo khi có thể.
- Giữ fingerprint theo cùng thuật toán và version; nếu thay đổi thuật toán, ghi nhận migration.
- Dùng deduplication có kiểm soát khi hợp nhất nhiều scanner, không gộp hai finding khác nguyên nhân chỉ vì cùng dòng.

SARIF cho phép consumer sử dụng fingerprint để hỗ trợ so sánh baseline, nhưng kết quả dedup cuối cùng phụ thuộc tool và nền tảng tích hợp. Không giả định mọi consumer dùng cùng một thuật toán.

## 9. Bổ sung code flow, related locations và fixes

Với finding phức tạp, chỉ một vị trí có thể không đủ để giải thích vấn đề.

- `relatedLocations` có thể trỏ đến các vị trí liên quan, ví dụ nơi dữ liệu được tạo hoặc nơi hàm được gọi.
- `codeFlows` có thể biểu diễn đường đi qua các bước/location giúp giải thích luồng dữ liệu hoặc điều khiển.
- `fixes` có thể mô tả thay đổi đề xuất nếu tool có thể xác định patch một cách an toàn.
- `suppressions` có thể ghi nhận suppression theo cơ chế SARIF, nhưng không thay thế quy trình phê duyệt ngoại lệ của tổ chức.

Ví dụ, một finding injection có thể chỉ ra sink nguy hiểm tại một câu lệnh, đồng thời liên kết đến source dữ liệu đầu vào và các bước trung gian. Code flow giúp người review hiểu vì sao scanner cho rằng dữ liệu không đáng tin đã đi đến vị trí nhạy cảm.

Không nên xuất code flow quá dài hoặc chứa thông tin nhạy cảm không cần thiết. Nếu có quick fix, consumer cần preview và review thay đổi; việc SARIF chứa `fixes` không có nghĩa nền tảng tự động áp dụng mà không cần kiểm soát.

## 10. Xuất SARIF từ nhiều scanner

Một pipeline có thể dùng nhiều analyzer: static analyzer cho Java, linter cho TypeScript, scanner security và công cụ kiểm tra IaC. Mỗi tool có thể xuất SARIF riêng hoặc dùng adapter chuyển đổi kết quả sang SARIF.

Khi hợp nhất:

1. Giữ `tool.driver.name` và version đúng nguồn tạo finding.
2. Không gán finding của scanner A vào rule namespace của scanner B.
3. Chuẩn hóa path theo cùng repository root.
4. Giữ rule ID gốc; nếu adapter đổi ID, lưu mapping có thể truy nguyên.
5. Chuẩn hóa severity nhưng vẫn giữ mức gốc.
6. Deduplicate chỉ khi có bằng chứng hai result là cùng một vấn đề.
7. Giữ commit SHA, branch, invocation và thời điểm của từng run.
8. Tránh gộp report từ các commit khác nhau vào cùng một lần upload nếu consumer yêu cầu một revision duy nhất.

Một số nền tảng nhận nhiều SARIF uploads và tổng hợp theo tool/category; nền tảng khác yêu cầu một file hoặc một category cho mỗi upload. Hãy theo hợp đồng của consumer. Không gộp JSON bằng cách nối chuỗi; phải tạo một SARIF log hợp lệ với cấu trúc `runs` đúng.

## 11. Tích hợp SARIF vào CI/CD

Một pipeline cơ bản có thể gồm:

1. Checkout đúng commit và thu thập metadata SCM.
2. Build hoặc chuẩn bị source theo yêu cầu của analyzer.
3. Chạy scanner và xuất SARIF vào đường dẫn artifact xác định.
4. Kiểm tra file tồn tại, JSON parse được và schema hợp lệ.
5. Xác nhận report gắn với đúng repository, commit, branch/ref và tool version.
6. Upload SARIF đến code scanning platform hoặc lưu vào artifact store.
7. Đọc trạng thái upload và kết quả phân tích; không coi upload thành công là Quality Gate đã đạt.
8. Đánh giá Quality Gate bằng policy và kết quả finding/metric tương ứng.

```mermaid
flowchart TD
    A[Checkout đúng commit] --> B[Build / chuẩn bị source]
    B --> C[Chạy static analyzers]
    C --> D[Export SARIF]
    D --> E[Validate JSON và SARIF schema]
    E --> F[Kiểm tra path, rule, fingerprint và commit]
    F --> G[Upload hoặc lưu report]
    G --> H[Consumer nhập và hiển thị findings]
    H --> I[Quality Gate / PR policy]
    I --> J[Pass, Fail hoặc Not evaluated]
```

### Ví dụ pipeline khái niệm

```yaml
steps:
  - name: checkout
    run: checkout_requested_commit_with_required_history

  - name: analyze
    run: run_static_analyzers_and_export_sarif

  - name: validate-report
    run: validate_sarif_json_schema

  - name: publish-report
    run: upload_sarif_for_same_repository_commit_and_ref

  - name: quality-gate
    run: evaluate_required_findings_and_quality_metrics
```

Đây là pseudoconfiguration, không phải cú pháp thực thi của một CI provider. Lệnh validate/upload phải được thay bằng công cụ và action chính thức mà tổ chức sử dụng. Token upload phải được lưu trong secret store và cấp quyền tối thiểu; không ghi token vào YAML, command line log hoặc report.

### Gắn report với đúng revision

Consumer cần biết SARIF thuộc commit nào và ref/branch nào. Nếu report được tạo từ commit A nhưng upload trong job của commit B, annotation có thể không xuất hiện hoặc gắn sai vị trí. Trong PR, cần dùng đúng head SHA và base/ref theo yêu cầu của nền tảng. Khi rebase hoặc cập nhật commit, chạy lại analyzer và xuất report mới.

## 12. Validate SARIF trước khi publish

Một file có phần mở rộng `.sarif` chưa chắc hợp lệ. Kiểm tra nên có nhiều lớp:

### Kiểm tra cú pháp JSON

- File đọc được dưới dạng UTF-8 theo yêu cầu consumer.
- JSON parse thành công.
- Không có dấu phẩy thừa hoặc comment không hợp lệ.
- `version` và `$schema` đúng với SARIF version được hỗ trợ.

### Kiểm tra schema SARIF

- Cấu trúc `runs`, `tool`, `driver` và `results` hợp lệ.
- Rule được tham chiếu có ID tương ứng trong danh sách rule khi có khai báo.
- `level` thuộc tập giá trị cho phép.
- Message và location có đúng kiểu dữ liệu.
- Region dùng số dòng hợp lệ và không có giá trị vô nghĩa.
- Các thuộc tính mở rộng không phá schema hoặc hợp đồng consumer.

### Kiểm tra ngữ nghĩa và tích hợp

- `artifactLocation.uri` ánh xạ đến file trong đúng source revision.
- Dòng finding nằm trong phạm vi file hiện tại.
- Rule link và help URI mở đúng tài liệu/version.
- Fingerprint ổn định qua các lần chạy.
- Commit, branch, repository và category upload chính xác.
- Report không chứa secret, token hoặc đường dẫn nội bộ nhạy cảm.
- Số lượng result hợp lý so với log scanner; report rỗng do scanner lỗi không bị coi là sạch.

Schema validation chứng minh cấu trúc phù hợp, không chứng minh finding chính xác. Cần kiểm tra thêm path mapping, provenance, kết quả scanner và trạng thái consumer sau upload.

## 13. Phân biệt lỗi scanner, lỗi xuất report và lỗi upload

Không nên gom tất cả thành một trạng thái “SARIF failed”. Các giai đoạn có nguyên nhân và owner khác nhau.

| Triệu chứng | Lớp có thể lỗi | Cách điều tra |
|---|---|---|
| Không có file SARIF | Scanner không chạy, không cấu hình export hoặc job dừng sớm | Xem exit code, log scanner và output path |
| File rỗng hoặc JSON lỗi | Exporter lỗi hoặc file bị ghi dở | Kiểm tra log, kích thước file và JSON parser |
| Schema validation thất bại | Cấu trúc không đúng SARIF version | Dùng validator/schema tương ứng, sửa exporter hoặc adapter |
| Upload bị từ chối | Token, permission, API, size limit hoặc category sai | Kiểm tra response upload và quyền của service account |
| Upload thành công nhưng không có annotation | Path/line/commit/ref không khớp hoặc consumer chưa xử lý | Đối chiếu source revision, artifact URI, line và trạng thái processing |
| Finding bị nhân đôi | Fingerprint không ổn định hoặc nhiều scanner phát hiện cùng vấn đề | Kiểm tra rule namespace, fingerprint và dedup policy |
| Finding cũ biến thành mới | Baseline/fingerprint/path mapping thay đổi | So sánh report cũ/mới và metadata scanner |
| Report không có finding dù log có cảnh báo | Exporter bỏ qua rule/result hoặc filter sai | Đối chiếu số finding trong log với số result trong SARIF |

Nếu scanner không chạy thành công hoặc report không đầy đủ, trạng thái phân tích cần là Error/Not evaluated theo policy. Không coi một file SARIF rỗng là bằng chứng codebase không có vấn đề.

## 14. SARIF không thay thế báo cáo Coverage và Test

SARIF tập trung vào kết quả phân tích tĩnh. Các dữ liệu coverage và test có mô hình chuyên biệt:

- JaCoCo XML mô tả coverage Java theo package/class/source file và counters.
- JUnit XML mô tả test suite, test case, thời gian và failure/error.
- LCOV mô tả line/function/branch coverage theo file.
- SBOM như CycloneDX hoặc SPDX mô tả thành phần và quan hệ dependency.

Một hệ thống có thể liên kết các báo cáo này bằng metadata chung:

```yaml
inspection_run:
  id: "quality-run-2026-12-13-001"
  repository: "payment-service"
  commit: "<commit-sha>"
  branch: "feature/payment-timeout"
  reports:
    static_analysis: "artifacts/results.sarif"
    coverage: "artifacts/jacoco.xml"
    tests: "artifacts/junit.xml"
    sbom: "artifacts/sbom.cdx.json"
```

Đây là metadata nội bộ minh họa. Không phải tất cả công cụ đều cần hoặc hiểu schema này. Mục tiêu là giữ cùng `inspection_run`, commit và artifact provenance để dashboard có thể ghép dữ liệu đúng lần chạy.

Nếu Quality Gate yêu cầu coverage tối thiểu, đọc coverage report chuyên biệt. Nếu gate yêu cầu không có finding mới thuộc một rule set, dùng SARIF hoặc kết quả finding của scanner. Không suy ra coverage từ SARIF result count hoặc suy ra test pass từ finding rỗng.

## 15. Bảo vệ dữ liệu trong báo cáo

Machine-readable report thường được upload sang nền tảng khác, lưu trong artifact store hoặc giữ lại lâu hơn log job. Nó có thể chứa thông tin về cấu trúc repository, file path, tên module, code snippet, message, code flow và thông tin môi trường.

Trước khi publish:

- Không đưa token, password, private key hoặc secret vào message/properties.
- Tránh absolute path chứa tên user, tên máy hoặc cấu trúc workspace nội bộ.
- Không đính kèm toàn bộ source code nếu consumer chỉ cần location và message.
- Giới hạn code snippet và code flow ở mức cần thiết để giải thích finding.
- Kiểm soát quyền đọc report và thời hạn lưu artifact.
- Dùng token upload có quyền tối thiểu và luân chuyển theo chính sách.
- Kiểm tra report trước khi gửi ra nền tảng bên ngoài tổ chức.
- Không ghi dữ liệu cá nhân hoặc thông tin khách hàng vào custom properties.

SARIF là định dạng trao đổi, không tự cung cấp cơ chế bảo mật hoặc phân quyền. Những điều đó thuộc về pipeline, artifact storage và consumer.

## 16. Versioning và tính tương thích

Để báo cáo có thể sử dụng lâu dài, cần phân biệt version của format, tool và rule:

- **SARIF version:** phiên bản schema, ví dụ `2.1.0`.
- **Tool version:** phiên bản scanner/exporter đã tạo report.
- **Rule version:** version hoặc revision của rule set khi có hỗ trợ.
- **Profile/gate version:** cấu hình chính sách dùng để đánh giá kết quả.
- **Report schema nội bộ:** version của các custom properties hoặc wrapper metadata.

Khi nâng scanner hoặc thay exporter, chạy thử trên một tập commit đại diện và so sánh số finding, rule ID, severity, path, fingerprint và trạng thái upload. Nếu format hoặc custom schema thay đổi, version hóa adapter và duy trì backward compatibility trong thời gian consumer chuyển đổi.

Không đổi rule ID tùy tiện vì consumer có thể dùng nó để lưu lịch sử, deduplicate và liên kết tài liệu. Nếu cần đổi, cung cấp mapping từ ID cũ sang ID mới và ghi nhận thời điểm chuyển.

## 17. Những lỗi thường gặp khi xuất báo cáo máy đọc được

1. **Chỉ đổi đuôi file thành `.sarif`:** nội dung JSON không tự động trở thành SARIF hợp lệ.
2. **Thiếu rule metadata:** result có `ruleId` nhưng consumer không tìm thấy mô tả rule hoặc help link.
3. **Dùng severity mapping tùy tiện:** mức gốc bị mất hoặc tất cả finding bị đẩy thành error.
4. **Dùng absolute path của runner:** report không ánh xạ được về source trên nền tảng đích.
5. **Line number thuộc commit khác:** annotation xuất hiện sai dòng hoặc bị bỏ qua.
6. **Fingerprint phụ thuộc line/path tuyệt đối:** finding bị tạo mới sau mỗi lần format hoặc di chuyển file.
7. **Gộp report bằng cách nối JSON:** tạo cấu trúc không hợp lệ thay vì một SARIF log có nhiều run.
8. **Coi upload thành công là Quality Gate đạt:** upload chỉ xác nhận dữ liệu được nhận, không quyết định policy.
9. **Dùng SARIF thay JaCoCo/JUnit:** mất dữ liệu coverage hoặc test chuyên biệt.
10. **Không kiểm tra report rỗng:** scanner lỗi có thể bị hiểu nhầm là không có finding.
11. **Không giữ commit và tool version:** không thể truy nguyên vì sao kết quả thay đổi.
12. **Đưa secret vào report:** tạo rủi ro rò rỉ khi upload hoặc lưu trữ.

## 18. Checklist trước khi tích hợp report vào CI

- [ ] Đã chọn đúng định dạng cho từng loại dữ liệu.
- [ ] SARIF có version và schema hợp lệ.
- [ ] Tool name/version và rule metadata được khai báo đúng.
- [ ] Mỗi result có rule ID, message và location phù hợp.
- [ ] Severity mapping được tài liệu hóa và giữ được mức gốc khi cần.
- [ ] Source URI tương đối/URI base ánh xạ đúng repository và commit.
- [ ] Line/region nằm trong source revision được upload.
- [ ] Fingerprint hỗ trợ nhận diện finding ổn định qua các lần chạy.
- [ ] Report được validate cú pháp JSON và SARIF schema trước upload.
- [ ] Upload gắn đúng repository, commit, branch/ref và category.
- [ ] Upload result được phân biệt với scanner status và Quality Gate.
- [ ] Coverage, test và SBOM vẫn dùng report chuyên biệt phù hợp.
- [ ] Report có inspection run ID hoặc metadata để liên kết các artifact.
- [ ] Không có secret, token hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Có lưu artifact, log và version để truy nguyên khi cần.

## 19. Nguyên tắc thực hành

- Xuất báo cáo máy đọc được cùng với báo cáo HTML khi cần cả tích hợp tự động và review trực quan.
- Dùng SARIF 2.1.0 cho static analysis findings khi scanner và consumer hỗ trợ.
- Phân biệt tool, rule và result; giữ rule ID và version có thể truy nguyên.
- Chuẩn hóa severity, source URI, line region và fingerprint trước khi upload.
- Gắn report với đúng commit, branch/ref, repository và inspection run.
- Validate JSON, SARIF schema và path mapping; không chỉ kiểm tra file có tồn tại.
- Dùng JaCoCo/JUnit/LCOV/SBOM format chuyên biệt cho coverage, test và dependency inventory.
- Giữ provenance, scanner/profile version và lịch sử report để giải thích thay đổi.
- Phân biệt scanner error, report export error, upload error và Quality Gate failure.
- Bảo vệ report khỏi secret, path nội bộ và dữ liệu nhạy cảm.

Báo cáo máy đọc được tạo cầu nối giữa scanner và các công cụ trong quy trình phát triển. SARIF chuẩn hóa cách mô tả rule, finding và vị trí mã để kết quả có thể được tích hợp vào code review và code scanning platform. Khi chọn đúng định dạng cho từng loại bằng chứng, chuẩn hóa đường dẫn và fingerprint, xác thực report và gắn nó với đúng commit, continuous inspection có thể chia sẻ kết quả nhất quán mà vẫn giữ được nguồn gốc và khả năng kiểm tra.
