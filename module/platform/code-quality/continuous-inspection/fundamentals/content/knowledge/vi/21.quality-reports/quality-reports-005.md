# Liên kết phát hiện với tệp, dòng mã, commit và lần phân tích

Một báo cáo chất lượng chỉ hữu ích khi người đọc có thể lần ngược từ cảnh báo đến đúng phần mã đã tạo ra nó, biết thay đổi thuộc commit nào và hiểu kết quả được tạo trong lần phân tích nào. Một dòng như “có 12 issue mới” không đủ để developer điều tra. Báo cáo cần cho biết issue nằm trong repository, module, tệp và vị trí nào; rule nào phát hiện; commit nào đang được đánh giá; analyzer và cấu hình nào được dùng; lần chạy có hoàn tất đầy đủ hay không; và bằng chứng nào hỗ trợ kết luận.

Liên kết này cũng giúp tránh các quyết định sai. Nếu chỉ lưu tên file và số dòng, một lần refactor hoặc thêm dòng có thể khiến vị trí cảnh báo bị lệch. Nếu chỉ lưu commit mà không lưu mã lần phân tích, nhóm khó phân biệt hai lần chạy trên cùng commit với cấu hình khác nhau. Nếu chỉ lưu analysis run ID mà không ghi commit SHA, người đọc không biết chính xác mã nguồn nào đã được quét. Vì vậy, báo cáo cần liên kết nhiều lớp định danh: **vị trí mã, định danh phát hiện, phiên bản mã và lần phân tích**.

## Bốn lớp thông tin cần liên kết

Một phát hiện (finding) trong báo cáo nên được hiểu qua bốn lớp có quan hệ với nhau:

1. **Vị trí mã:** repository, module, đường dẫn tệp, dòng hoặc vùng mã, symbol và ngữ cảnh liên quan.
2. **Định danh phát hiện:** finding ID, rule ID, fingerprint và các ID nguồn từ analyzer.
3. **Phiên bản mã:** commit SHA, nhánh, pull request (PR), merge base hoặc revision thực sự được phân tích.
4. **Lần phân tích:** analysis/run ID, thời điểm, trạng thái, phiên bản công cụ, quality profile, quality gate và phạm vi đã quét.

Các lớp này không thể thay thế nhau. Hai lần phân tích khác nhau có thể kiểm tra cùng commit; cùng một finding có thể xuất hiện ở nhiều commit; một file có thể chứa nhiều finding; và một finding có thể có nhiều vị trí nếu nó mô tả luồng dữ liệu từ nguồn đến điểm sử dụng.

| Lớp | Câu hỏi cần trả lời | Ví dụ định danh |
|---|---|---|
| Vị trí mã | Vấn đề nằm ở đâu? | `src/main/java/.../OrderService.java`, dòng 84–91, method `calculateTotal` |
| Finding | Vấn đề cụ thể nào? | `ISSUE-2041`, rule `java:Sxxxx`, fingerprint |
| Phiên bản mã | Mã nào đã được kiểm tra? | Commit SHA đầy đủ, branch `feature/order-total` |
| Lần phân tích | Báo cáo nào đã phát hiện vấn đề? | Analysis ID, run ID, thời điểm và tool version |

Khi báo cáo hỗ trợ truy vết cả bốn lớp, developer có thể mở đúng file và commit, reviewer hiểu vì sao issue xuất hiện, còn nhóm vận hành có thể giải thích sự khác nhau giữa hai lần phân tích.

## Liên kết phát hiện với repository và đường dẫn tệp

Đường dẫn tệp là điểm bắt đầu để người đọc mở vị trí phát hiện. Để đường dẫn có thể sử dụng ổn định giữa local, CI và hệ thống báo cáo, nên chuẩn hóa đường dẫn theo repository root thay vì lưu đường dẫn tuyệt đối của máy runner.

Ví dụ, đường dẫn sau khó tái sử dụng:

```text
/home/runner/work/commerce/commerce/src/main/java/com/example/OrderService.java
```

Đường dẫn tương đối theo repository rõ ràng hơn:

```text
src/main/java/com/example/OrderService.java
```

Đường dẫn tuyệt đối có thể thay đổi theo máy, container, workspace hoặc runner. Đường dẫn tương đối giúp báo cáo liên kết tới Git repository và hiển thị trong PR, miễn là hệ thống biết repository và revision tương ứng.

### Các trường nên lưu cho vị trí tệp

- Repository hoặc project ID ổn định.
- Module/component nếu repository có nhiều module.
- Đường dẫn tương đối từ repository root.
- Tên tệp và loại ngôn ngữ nếu cần cho giao diện.
- Symbol như class, method, function hoặc property nếu analyzer cung cấp.
- Dòng bắt đầu và dòng kết thúc.
- Cột bắt đầu và cột kết thúc nếu công cụ có thông tin chính xác.
- Đoạn code context hoặc hash ngữ cảnh để hỗ trợ đối chiếu khi dòng dịch chuyển.
- Loại vị trí: primary location, secondary location hoặc vị trí trong dataflow.

Không phải finding nào cũng có vị trí dòng. Một số cảnh báo thuộc dependency, cấu hình project, container image, secret store hoặc toàn bộ module. Khi không có dòng mã, báo cáo nên dùng định danh phù hợp như package, manifest, resource hoặc component; không tự tạo số dòng giả.

### Chuẩn hóa đường dẫn

Các hệ điều hành và công cụ có thể biểu diễn đường dẫn khác nhau. Ví dụ:

```text
src\\main\\java\\com\\example\\OrderService.java
src/main/java/com/example/OrderService.java
```

Hệ thống tổng hợp có thể chuẩn hóa dấu phân cách về `/`, loại bỏ prefix workspace và chuẩn hóa tên module theo quy ước. Tuy nhiên, cần giữ đường dẫn nguồn gốc do tool cung cấp để điều tra khi mapping bị sai.

Một số điểm cần chú ý:

- Phân biệt chữ hoa/chữ thường theo filesystem và quy tắc repository.
- Không loại bỏ segment `..` hoặc symbolic link một cách tùy tiện nếu điều đó làm thay đổi đối tượng thực tế.
- Không gộp hai file cùng tên ở hai module khác nhau.
- Dùng repository root làm mốc nhất quán cho report và PR annotation.
- Với monorepo, lưu module/component cùng đường dẫn để tránh va chạm.
- Với file được sinh tự động, ghi nhận nguồn sinh hoặc quy tắc mapping nếu analyzer liên kết về template.

## Liên kết với dòng mã và vùng mã

Số dòng giúp người đọc tìm nhanh vị trí, nhưng không phải định danh bền vững. Khi developer thêm import, format file hoặc sửa một đoạn ở phía trên, finding có thể dịch chuyển từ dòng 84 sang dòng 91 dù nguyên nhân vẫn còn. Do đó, dòng mã nên được xem là vị trí tại một revision cụ thể.

Một vị trí report nên gắn với commit hoặc revision mà dòng đó thuộc về. Không nên lấy số dòng từ report của commit cũ rồi mở trực tiếp trên phiên bản mới nhất mà không kiểm tra mapping.

### Dòng bắt đầu và kết thúc

Finding có thể chiếm một dòng hoặc cả vùng mã. Ví dụ, một rule phát hiện biểu thức nối chuỗi không an toàn có thể chỉ ra dòng chứa biểu thức; một finding về hàm quá phức tạp có thể chỉ ra toàn bộ method. Báo cáo nên lưu `start_line` và `end_line` nếu nguồn cung cấp, đồng thời ghi rõ đây là line range trong revision nào.

Nếu analyzer cung cấp cột, lưu cả `start_column` và `end_column` để giao diện có thể đánh dấu chính xác biểu thức. Khi chỉ có dòng, không nên giả định cột bắt đầu hoặc kết thúc là chính xác.

### Primary và secondary locations

Một finding có thể liên quan đến nhiều vị trí. Ví dụ, cảnh báo dataflow có thể có:

- **Source:** nơi dữ liệu không tin cậy đi vào hệ thống.
- **Intermediate steps:** các phép biến đổi hoặc hàm trung gian.
- **Sink:** nơi dữ liệu được dùng trong truy vấn, lệnh hoặc API nhạy cảm.

Nếu báo cáo chỉ lưu vị trí sink, người đọc có thể không hiểu dữ liệu đến từ đâu. Nếu chỉ lưu source, họ có thể không thấy thao tác gây rủi ro. Cần giữ primary location và các secondary locations hoặc code flow do analyzer cung cấp.

Với rule maintainability, vị trí chính có thể là method; với dependency vulnerability, vị trí chính có thể là manifest khai báo dependency, còn dependency path chỉ ra module nào kéo package vào. Mô hình report cần đủ linh hoạt cho nhiều loại vị trí.

### Đoạn code context

Đoạn mã ngắn xung quanh finding có thể giúp nhận diện vấn đề khi line number dịch chuyển. Context nên giới hạn ở phần cần thiết và tuân thủ chính sách bảo mật, vì report có thể được gửi tới hệ thống ngoài repository.

Có thể lưu hash của đoạn mã chuẩn hóa thay vì lưu toàn bộ source snippet trong hệ thống tổng hợp. Khi cần hiển thị source, hệ thống mở file ở đúng commit trong Git. Với secret finding, tuyệt đối không lưu giá trị secret nguyên bản vào context hoặc comment; dùng fingerprint an toàn do scanner cung cấp.

## Finding ID, rule ID và fingerprint có vai trò khác nhau

Ba định danh này thường bị nhầm lẫn:

| Định danh | Đại diện cho | Tính ổn định thường mong muốn |
|---|---|---|
| Rule ID | Quy tắc đã phát hiện vấn đề | Ổn định qua các lần chạy cùng analyzer/rule set; có thể thay đổi khi rule được đổi tên hoặc thay thế |
| Finding ID | Bản ghi issue do nền tảng hoặc scanner quản lý | Ổn định trong vòng đời issue theo hệ thống nguồn |
| Fingerprint | Dấu vân tay dùng để nhận diện cùng finding qua nhiều lần phân tích | Ổn định khi vấn đề vẫn là cùng một vấn đề, kể cả khi dòng mã dịch chuyển trong phạm vi cho phép |

Một rule có thể tạo hàng trăm finding trong nhiều file. Một finding có thể được nhiều công cụ phát hiện. Một fingerprint có thể giúp đối chiếu finding qua các commit, nhưng nếu thiết kế quá rộng sẽ gộp nhầm những vấn đề khác nhau.

Vì vậy, báo cáo nên lưu cả ba khi có thể. Không dùng rule ID thay cho finding ID, và không giả định finding ID của hai công cụ là giống nhau.

## Gắn phát hiện với commit SHA

Commit SHA xác định chính xác một revision trong Git. Báo cáo nên lưu SHA đầy đủ của revision mà analyzer thực sự kiểm tra, thay vì chỉ lưu tên nhánh hoặc short SHA.

Tên nhánh có thể thay đổi khi rebase hoặc force-push. Nhánh `feature/payment` hôm nay có thể trỏ tới commit khác ngày mai. Short SHA thuận tiện cho giao diện nhưng có thể mơ hồ trong một repository lớn hoặc qua thời gian; lưu SHA đầy đủ giúp truy vết chính xác.

### Các loại revision cần phân biệt trong PR

Trong phân tích PR, có thể có nhiều revision liên quan:

- **Head commit:** commit mới nhất của nhánh nguồn PR.
- **Base commit:** commit của nhánh đích được dùng làm mốc so sánh.
- **Merge base:** commit chung gần nhất giữa nhánh nguồn và nhánh đích.
- **Synthetic merge commit:** commit tạm do nền tảng CI tạo để kiểm tra kết quả ghép nhánh.
- **Analyzed revision:** revision mà scanner thực sự đọc và phân tích.

Những giá trị này có thể khác nhau. Nếu CI phân tích synthetic merge commit, report cần lưu revision đó cùng head/base SHA để người đọc hiểu kết quả đại diện cho trạng thái nào. Không nên ghi head SHA như thể scanner đã phân tích trực tiếp head nếu thực tế scanner chạy trên merge commit.

### Ví dụ metadata Git cho một PR

```json
{
  "repository": "https://git.example.com/platform/commerce.git",
  "source_branch": "feature/payment-validation",
  "target_branch": "main",
  "head_sha": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
  "base_sha": "8b12f0a1d2c3e4f5a6b7c8d9e0f1a2b3c4d5e6f7",
  "merge_base_sha": "8b12f0a1d2c3e4f5a6b7c8d9e0f1a2b3c4d5e6f7",
  "analyzed_revision": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
  "pull_request": 4821
}
```

Các giá trị SHA và URL trong ví dụ chỉ minh họa cấu trúc metadata. Hệ thống thực tế phải lấy giá trị từ checkout và sự kiện CI, không tự tạo hoặc đoán SHA.

## Gắn phát hiện với lần phân tích

Commit cho biết mã nào được kiểm tra; analysis run cho biết công cụ đã kiểm tra mã đó trong điều kiện nào và kết quả ra sao. Hai lần phân tích có thể cùng commit nhưng khác nhau vì:

- Analyzer hoặc plugin được nâng phiên bản.
- Quality profile hoặc rule set thay đổi.
- Scanner được chạy với phạm vi file khác.
- Dependency hoặc toolchain được resolve khác.
- Report coverage được tạo lại hoặc bị thiếu.
- Baseline hoặc quality gate được điều chỉnh.
- Lần chạy đầu bị lỗi hoặc phân tích không đầy đủ, lần chạy sau hoàn tất.

Do đó, báo cáo cần một định danh riêng cho mỗi lần phân tích, chẳng hạn `analysis_id`, `pipeline_id`, `job_id` hoặc `run_id` tùy hệ thống.

### Metadata tối thiểu của analysis run

| Trường | Mục đích |
|---|---|
| `analysis_id` | Định danh duy nhất của kết quả phân tích trong nền tảng |
| `pipeline_id` / `run_id` | Liên kết với lần chạy CI |
| `job_id` | Xác định job cụ thể tạo report |
| `started_at`, `finished_at` | Biết thời điểm và thời lượng phân tích |
| `status` | Success, failed, partial, canceled hoặc trạng thái tương đương |
| `analyzed_revision` | SHA của mã thực sự được phân tích |
| `branch` / `pull_request` | Ngữ cảnh nhánh và PR |
| `tool_name`, `tool_version` | Công cụ và phiên bản analyzer |
| `profile_id` / `profile_version` | Bộ rule đã áp dụng |
| `quality_gate_id` / `gate_version` | Chính sách dùng để đánh giá kết quả |
| `scope` | Module, thư mục, ngôn ngữ hoặc phạm vi file đã quét |
| `report_status` | Report hợp lệ, thiếu, một phần hoặc không đọc được |

Analysis ID không nên được tái sử dụng cho lần chạy khác. Nếu pipeline retry, tạo run/attempt riêng và liên kết retry với lần chạy gốc. Điều này giúp điều tra sự khác biệt mà không ghi đè bằng chứng.

### Một commit có thể có nhiều lần phân tích

Ví dụ, commit `4f82a1c...` được phân tích ba lần:

| Analysis run | Tool/profile | Trạng thái | Ý nghĩa |
|---|---|---|---|
| `AN-1001` | Analyzer 1.8, profile A | Error | Scanner dừng vì thiếu bytecode |
| `AN-1002` | Analyzer 1.8, profile A | Success | Phân tích hoàn tất sau khi sửa pipeline |
| `AN-1003` | Analyzer 1.9, profile B | Success | Phân tích lại sau khi cập nhật rule set |

Không nên gộp ba kết quả thành một bản ghi không có lịch sử. `AN-1001` cho biết lần chạy lỗi; `AN-1002` là kết quả hợp lệ theo cấu hình cũ; `AN-1003` phản ánh kết quả theo analyzer/profile mới. Người đọc cần chọn đúng analysis run khi so sánh hoặc kiểm toán.

## Liên kết finding với commit và analysis run

Một mô hình dữ liệu có thể biểu diễn quan hệ như sau:

```mermaid
erDiagram
    REPOSITORY ||--o{ COMMIT : contains
    COMMIT ||--o{ ANALYSIS_RUN : analyzed_by
    ANALYSIS_RUN ||--o{ FINDING_OCCURRENCE : reports
    FINDING ||--o{ FINDING_OCCURRENCE : appears_as
    FINDING ||--o{ SOURCE_RECORD : sourced_from
    FINDING_OCCURRENCE ||--o{ CODE_LOCATION : points_to
    ANALYSIS_RUN ||--o{ REPORT_ARTIFACT : produces

    REPOSITORY {
        string repository_id
        string repository_uri
    }
    COMMIT {
        string commit_sha
        string branch
    }
    ANALYSIS_RUN {
        string analysis_id
        string analyzed_revision
        string tool_version
        string status
    }
    FINDING {
        string finding_id
        string rule_id
        string fingerprint
        string lifecycle_status
    }
    FINDING_OCCURRENCE {
        string occurrence_id
        string analysis_id
        string commit_sha
    }
    CODE_LOCATION {
        string file_path
        int start_line
        int end_line
        string symbol
    }
    SOURCE_RECORD {
        string source_tool
        string source_finding_id
    }
    REPORT_ARTIFACT {
        string artifact_id
        string report_type
        string report_status
    }
```

Sơ đồ tách **finding** khỏi **finding occurrence**. Finding là vấn đề được theo dõi qua vòng đời; occurrence là lần vấn đề xuất hiện trong một commit và analysis run cụ thể. Một finding có thể có nhiều occurrence, còn mỗi occurrence có thể lưu một hoặc nhiều vị trí mã.

Việc tách này hữu ích khi finding dịch chuyển dòng, xuất hiện ở commit mới, được phát hiện bởi analyzer khác hoặc được tái mở sau khi đã xử lý. Báo cáo vẫn giữ lịch sử vị trí và bằng chứng của từng lần phân tích.

## Ví dụ schema finding gắn với file, commit và analysis run

Một báo cáo tổng hợp có thể dùng cấu trúc JSON minh họa sau:

```json
{
  "finding": {
    "finding_id": "ISSUE-2041",
    "rule_id": "java:unsafe-query-construction",
    "fingerprint": "fp:9c71a2...",
    "category": "security",
    "severity": "high",
    "lifecycle_status": "open"
  },
  "occurrence": {
    "occurrence_id": "OCC-2041-AN-1002",
    "analysis_id": "AN-1002",
    "commit_sha": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
    "branch": "feature/search-filter",
    "pull_request": 4821
  },
  "location": {
    "repository_id": "commerce-platform",
    "module": "search-service",
    "file_path": "src/main/java/com/example/SearchRepository.java",
    "start_line": 84,
    "end_line": 87,
    "symbol": "SearchRepository.findByQuery"
  },
  "analysis": {
    "analysis_id": "AN-1002",
    "pipeline_id": "98142",
    "job_id": "verify-3",
    "status": "success",
    "started_at": "2026-12-13T09:15:00Z",
    "finished_at": "2026-12-13T09:19:42Z",
    "tool_name": "quality-scanner",
    "tool_version": "1.9.0",
    "profile_id": "java-default-v4",
    "quality_gate_id": "new-code-gate-v2"
  },
  "source": {
    "source_tool": "sast-scanner",
    "source_finding_id": "SAST-771",
    "source_url": "https://quality.example.invalid/issues/SAST-771"
  }
}
```

Đây là schema khái niệm để minh họa các liên kết, không phải chuẩn bắt buộc. Trong hệ thống thật, không nhất thiết lặp `analysis_id` ở nhiều cấp nếu quan hệ được biểu diễn bằng khóa ngoại. Điều quan trọng là finding, occurrence, location, commit và analysis run có thể truy vấn độc lập và liên kết rõ ràng.

## Sử dụng định dạng báo cáo có cấu trúc

Log văn bản hữu ích cho điều tra, nhưng khó tích hợp chính xác với PR, IDE hoặc hệ thống quản lý issue. Định dạng có cấu trúc giúp công cụ khác đọc vị trí, rule, fingerprint và thông tin revision mà không phải phân tích chuỗi log.

### SARIF

Static Analysis Results Interchange Format (SARIF) là định dạng chuẩn hóa để trao đổi kết quả phân tích tĩnh. Trong SARIF, một run có thể chứa thông tin tool, invocation, kết quả và vị trí. Các trường thường hữu ích gồm:

- `tool.driver.name` và `tool.driver.version` để nhận diện công cụ.
- `results[].ruleId` để biết rule phát hiện.
- `results[].message` để hiển thị mô tả.
- `results[].locations[].physicalLocation.artifactLocation.uri` để chỉ đường dẫn artifact/tệp.
- `results[].locations[].physicalLocation.region.startLine` và `endLine` để chỉ vùng mã.
- `results[].partialFingerprints` để hỗ trợ nhận diện finding giữa các lần chạy.
- `versionControlProvenance` để ghi nhận repository, revision hoặc branch khi công cụ xuất các metadata tương ứng.
- `invocations` để mô tả lần thực thi và trạng thái của tool.

Không phải scanner nào cũng điền đủ mọi trường. Hệ thống nhận SARIF cần kiểm tra schema, xử lý trường tùy chọn và giữ thông tin nguồn. Không nên giả định mọi SARIF report đều có commit SHA hoặc fingerprint hoàn chỉnh.

### Ví dụ SARIF rút gọn

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Example Static Analyzer",
          "version": "3.2.1",
          "rules": [
            {
              "id": "UNSAFE-QUERY",
              "shortDescription": {
                "text": "Unsafe query construction"
              }
            }
          ]
        }
      },
      "versionControlProvenance": [
        {
          "repositoryUri": "https://git.example.com/platform/commerce.git",
          "revisionId": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
          "branch": "refs/heads/feature/search-filter"
        }
      ],
      "results": [
        {
          "ruleId": "UNSAFE-QUERY",
          "level": "error",
          "message": {
            "text": "Input is concatenated into a query."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/example/SearchRepository.java"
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

Ví dụ được rút gọn để minh họa quan hệ giữa tool, rule, revision, file và dòng mã. Giá trị fingerprint là chuỗi giả lập, không phải thuật toán chuẩn. Khi tạo hoặc nhập SARIF thực tế, cần tuân thủ schema và semantics của phiên bản SARIF đang dùng.

### Định dạng riêng của nền tảng phân tích

Một nền tảng chất lượng có thể cung cấp API hoặc report riêng với issue key, component key, line, branch, project, analysis ID và link tới dashboard. Khi tích hợp, cần lưu phiên bản API, định nghĩa field và cách mapping sang mô hình chung. Không nên chỉ lưu URL giao diện vì link có thể hết hiệu lực hoặc yêu cầu quyền truy cập; hãy lưu cả định danh máy đọc được.

## Xử lý thay đổi dòng, đổi tên và di chuyển tệp

Vị trí finding có thể thay đổi khi mã được chỉnh sửa. Hệ thống cần phân biệt finding vẫn tồn tại nhưng vị trí thay đổi với finding đã được sửa và một finding mới xuất hiện.

### Dòng mã dịch chuyển

Nếu developer thêm dòng ở đầu file, line number của finding có thể tăng. Scanner chạy lại trên commit mới thường tạo location mới. Fingerprint dựa trên symbol, rule và code context có thể giúp nối finding mới với issue cũ, nhưng không bảo đảm đúng trong mọi trường hợp.

Nếu không thể đối chiếu chắc chắn, nên đánh dấu finding là candidate/review required thay vì tự đóng issue cũ và mở issue mới mà không có liên kết.

### Tệp được đổi tên hoặc di chuyển

Git có thể nhận diện rename dựa trên similarity, nhưng không phải mọi công cụ report đều cung cấp mapping cũ/mới. CI hoặc bộ tổng hợp có thể dùng diff/rename metadata để liên kết:

- Đường dẫn trước thay đổi.
- Đường dẫn sau thay đổi.
- Commit chứa rename.
- Similarity hoặc bằng chứng mapping nếu có.
- Finding ID/fingerprint trước và sau.

Không gộp chỉ vì nội dung hai file giống nhau. Trong một lần refactor, file cũ có thể được tách thành nhiều file mới; finding cũ có thể tương ứng với một trong các vị trí mới hoặc đã được loại bỏ. Cần xem nội dung và ngữ nghĩa.

### Tệp bị xóa

Nếu file bị xóa, finding trong file đó có thể không còn xuất hiện. Tuy nhiên, cần xác minh file không được di chuyển sang vị trí khác và hành vi liên quan không được tái triển khai ở nơi khác. Việc scanner không còn report file đã xóa chưa đủ để đóng một issue nếu logic rủi ro vẫn tồn tại trong code mới.

### Generated code và source mapping

Một số analyzer quét bytecode, bundle hoặc mã được sinh tự động. Vị trí trong artifact sinh có thể khác vị trí source mà developer sửa. Nếu compiler hoặc bundler cung cấp source map, report có thể ánh xạ về file nguồn. Nếu không có mapping đáng tin cậy, cần hiển thị rõ vị trí là generated artifact và liên kết tới generator/template khi có thể.

Không nên gán finding vào file nguồn chỉ dựa trên tên gần giống. Sai mapping khiến developer sửa nhầm nơi và cảnh báo vẫn tồn tại sau lần chạy tiếp theo.

## Báo cáo cho monorepo và dự án nhiều module

Trong monorepo, nhiều module có thể chứa file trùng tên hoặc cùng package name. Một đường dẫn như `src/main/java/Service.java` không đủ xác định vị trí nếu thiếu module hoặc repository root.

Nên lưu:

- Repository ID và root tương ứng.
- Module/component ID.
- Đường dẫn tương đối từ repository root.
- Source set hoặc project path nếu build tool dùng cấu trúc đa project.
- Commit SHA của repository chứa module.
- Analysis run và danh sách module đã quét.

Với hệ thống có nhiều repository, một finding có thể thuộc repository phụ thuộc hoặc dependency source. Báo cáo cần phân biệt nơi khai báo dependency với nơi sử dụng dependency, đồng thời lưu dependency path nếu có.

### Tránh va chạm đường dẫn

Giả sử hai module có cùng file `src/main/java/Config.java`. Nếu hệ thống chỉ lưu tên file, hai finding có thể bị gộp nhầm. Cần dùng đường dẫn từ root hoặc khóa component/module kết hợp đường dẫn.

Ví dụ:

```text
services/payment/src/main/java/Config.java
services/catalog/src/main/java/Config.java
```

Hai file có tên giống nhau nhưng là hai vị trí khác nhau. Cùng một rule xuất hiện ở cả hai nơi phải được quản lý riêng trừ khi có bằng chứng cho thấy chúng là cùng một issue theo mô hình của hệ thống.

## Liên kết báo cáo với pull request và commit trên giao diện

PR thường hiển thị finding dưới dạng annotation gắn vào diff. Để comment đúng dòng, integration cần biết:

- Repository và PR ID.
- Commit SHA đang được phân tích.
- File path trong repository.
- Dòng hoặc vùng mã tương ứng.
- Finding ID/fingerprint để cập nhật comment cũ.
- Diff hoặc revision mà annotation được tạo.

Nếu finding nằm ngoài diff, một số nền tảng không thể gắn inline comment vào dòng đó. Khi ấy nên hiển thị trong summary hoặc liên kết tới dashboard, đồng thời ghi rõ issue là finding ở mã cũ hoặc ngoài phần thay đổi. Không nên thay đổi vị trí để ép finding xuất hiện trong diff.

Khi PR được push commit mới, annotation cũ có thể trở thành outdated. Hệ thống nên đối chiếu fingerprint và location mới để cập nhật hoặc đánh dấu comment cũ; trạng thái outdated không đồng nghĩa finding đã resolved.

## Theo dõi lịch sử finding qua nhiều lần phân tích

Một báo cáo chỉ phản ánh một lần chạy; quản lý chất lượng cần xem chuỗi kết quả theo thời gian. Mỗi lần phân tích nên tạo snapshot hoặc occurrence riêng, liên kết với finding chính.

Các sự kiện vòng đời có thể gồm:

- **First seen:** lần đầu finding xuất hiện trong phạm vi được phân tích.
- **Seen again:** finding vẫn còn trong lần phân tích mới.
- **Moved:** finding được đối chiếu với cùng issue nhưng vị trí thay đổi.
- **Resolved candidate:** lần chạy mới không còn phát hiện, cần xác minh phạm vi.
- **Resolved:** có bằng chứng phân tích hoàn tất và issue đã được xử lý.
- **Reopened/reintroduced:** issue quay lại hoặc được phát hiện lại sau khi đã đóng.
- **Not analyzed:** component hoặc file không nằm trong phạm vi lần chạy.
- **Unknown:** không đủ dữ liệu để kết luận trạng thái.

Không nên coi finding biến mất trong report là đã sửa nếu analysis run bị lỗi, report thiếu hoặc module bị loại khỏi phạm vi. Cần dùng trạng thái run và scope để diễn giải sự vắng mặt của finding.

### So sánh hai lần phân tích

Khi so sánh analysis run A và B, cần xác nhận:

1. Commit và nhánh được phân tích.
2. Tool version và rule/profile có thay đổi không.
3. Scope module/file có giống nhau không.
4. Report đầu vào như coverage có đầy đủ không.
5. Baseline hoặc quality gate có thay đổi không.
6. Run có hoàn tất thành công và không bị partial không.

Nếu một trong các yếu tố khác nhau, metric có thể thay đổi vì phương pháp hoặc phạm vi đo, không nhất thiết do mã nguồn. Báo cáo xu hướng nên ghi nhận thay đổi cấu hình để người đọc không diễn giải sai.

## Ví dụ truy vết một finding từ PR đến báo cáo

Một PR thêm chức năng tìm kiếm vào `search-service`. Scanner phát hiện một truy vấn được tạo bằng cách nối chuỗi đầu vào. Hệ thống cần cho phép reviewer đi theo chuỗi sau:

1. Mở PR `4821` và xác định head commit đang được kiểm tra.
2. Mở required check tương ứng và xem analysis run `AN-1002` đã hoàn tất.
3. Mở finding `ISSUE-2041`, xem rule, severity, message và fingerprint.
4. Mở file `src/main/java/com/example/SearchRepository.java` tại commit SHA đã phân tích.
5. Xem vùng dòng 84–87 và secondary location nếu analyzer có dataflow.
6. Mở report gốc hoặc SARIF artifact để xem bằng chứng và tool version.
7. Xem lần phân tích trước để biết finding mới hay đã tồn tại.
8. Sau khi sửa, chạy analysis run mới trên commit mới và xác minh finding đã được xử lý.

Chuỗi liên kết này giúp developer không phải tìm thủ công giữa nhiều dashboard, đồng thời cho reviewer biết trạng thái hiện tại được tạo từ đúng commit nào.

## Những sai lầm thường gặp khi liên kết finding

- **Chỉ lưu số dòng:** vị trí dịch chuyển khiến báo cáo trỏ sai code.
- **Chỉ lưu tên file:** file cùng tên ở nhiều module có thể bị nhầm.
- **Dùng đường dẫn tuyệt đối của runner:** đường dẫn không dùng được trên máy khác hoặc sau khi workspace bị xóa.
- **Chỉ lưu tên branch:** branch có thể trỏ tới commit khác sau rebase hoặc force-push.
- **Dùng short SHA làm định danh duy nhất:** có thể không đủ duy nhất và khó truy vết lâu dài.
- **Không lưu analyzed revision:** người đọc không biết scanner đã phân tích head hay synthetic merge commit.
- **Dùng finding ID thay cho analysis ID:** mất khả năng phân biệt các lần chạy.
- **Dùng rule ID làm finding ID:** nhiều vị trí cùng rule bị gộp nhầm.
- **Không lưu tool/profile version:** khó giải thích vì sao kết quả thay đổi giữa hai lần chạy.
- **Không lưu scope và trạng thái run:** finding biến mất do module bị bỏ qua có thể bị hiểu là đã sửa.
- **Chỉ lưu primary location cho dataflow:** mất thông tin source/sink và đường đi dữ liệu.
- **Gộp finding khi file được rename mà không xác minh:** có thể liên kết sai vấn đề.
- **Đóng issue khi comment PR outdated:** vị trí annotation thay đổi không phải bằng chứng khắc phục.
- **Lưu secret hoặc dữ liệu nhạy cảm trong code context:** tạo thêm bản sao dữ liệu cần bảo vệ.
- **Ghi đè report cũ bằng lần retry:** mất bằng chứng của lần chạy lỗi hoặc kết quả khác cấu hình.

## Quy ước vận hành để bảo đảm khả năng truy vết

Nhóm có thể áp dụng các quy ước sau:

1. Mọi finding có repository/component và đường dẫn tương đối theo repository root nếu loại finding có vị trí file.
2. Vị trí dòng luôn gắn với commit/revision cụ thể; không dùng line number như định danh bền vững.
3. Lưu finding ID, rule ID, fingerprint và ID nguồn riêng biệt.
4. Mỗi analysis run có ID duy nhất, trạng thái, thời gian, tool version, profile, gate và scope.
5. Với PR, lưu head SHA, base SHA, merge base và analyzed revision khi các giá trị này khác nhau hoặc được công cụ cung cấp.
6. Tách finding khỏi occurrence để theo dõi cùng vấn đề qua nhiều commit và lần phân tích.
7. Giữ primary/secondary locations và code flow nếu analyzer cung cấp.
8. Với monorepo, lưu module/component để tránh va chạm đường dẫn.
9. Với generated code, ghi rõ mapping nguồn hoặc đánh dấu vị trí thuộc artifact sinh.
10. Chỉ chuyển issue sang resolved khi analysis hoàn tất trên phạm vi cần thiết và có bằng chứng phù hợp.
11. Lưu lịch sử report theo run/attempt; không ghi đè bằng chứng cũ.
12. Không lưu secret value hoặc context nhạy cảm trong finding, fingerprint và PR annotation.

## Checklist kiểm tra báo cáo chất lượng

- [ ] Finding có ID ổn định và rule ID rõ ràng.
- [ ] Có fingerprint hoặc cơ chế đối chiếu qua các lần chạy.
- [ ] Repository, module và đường dẫn tệp được chuẩn hóa.
- [ ] Dòng bắt đầu/kết thúc gắn với đúng revision.
- [ ] Symbol, cột, code context hoặc secondary locations được lưu khi có.
- [ ] Commit SHA đầy đủ của mã thực sự được phân tích được ghi nhận.
- [ ] Với PR, head/base/merge-base/analyzed revision được phân biệt khi cần.
- [ ] Analysis run có ID, thời gian, trạng thái và pipeline/job liên quan.
- [ ] Tool version, profile, quality gate và scope được ghi nhận.
- [ ] Report cho biết phân tích hoàn tất, partial, failed hay canceled.
- [ ] Finding được tách khỏi occurrence để giữ lịch sử qua nhiều commit.
- [ ] Report và annotation liên kết đúng PR, file và dòng của commit tương ứng.
- [ ] Việc đổi dòng, rename, delete và generated code được xử lý có kiểm chứng.
- [ ] Không đóng issue chỉ vì report thiếu, module bị skip hoặc comment outdated.
- [ ] Không đưa secret hoặc dữ liệu nhạy cảm vào report và code context.

## Kết luận

Liên kết phát hiện với tệp, dòng mã, commit và lần phân tích tạo nền tảng cho báo cáo chất lượng có thể truy vết. Vị trí mã cho biết vấn đề nằm ở đâu; finding ID, rule ID và fingerprint cho biết vấn đề nào; commit SHA xác định phiên bản mã; còn analysis run mô tả công cụ, cấu hình, phạm vi và trạng thái đã tạo kết quả. Khi tách finding khỏi occurrence, chuẩn hóa đường dẫn, lưu revision đầy đủ và giữ lịch sử từng lần chạy, nhóm có thể theo dõi vấn đề qua thay đổi dòng, rename và nhiều commit mà không nhầm kết quả cũ với kết quả hiện tại. Báo cáo cần thể hiện cả trường hợp phân tích thiếu hoặc thất bại để việc finding không xuất hiện không bị hiểu nhầm thành đã khắc phục. Với các liên kết rõ ràng và bằng chứng được bảo toàn, developer, reviewer và nhóm chất lượng có thể mở đúng mã, hiểu đúng kết quả và đưa ra quyết định dựa trên dữ liệu có thể kiểm chứng.
