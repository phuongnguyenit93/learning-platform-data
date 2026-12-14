# Vai trò của SARIF trong trao đổi kết quả phân tích

Một dự án Java có thể chạy nhiều công cụ phân tích tĩnh: một bộ rule duyệt mã nguồn để kiểm tra cấu trúc, một bộ kiểm tra bytecode để tìm mẫu bug, một bộ phân tích taint lần theo dữ liệu chưa tin cậy đến sink và một bộ luật kiến trúc kiểm tra quan hệ giữa các module. Mỗi công cụ có thể ghi report theo một định dạng khác nhau. Nếu muốn hiển thị cảnh báo trong cùng giao diện, đính kèm vào pull request, so sánh giữa các commit hoặc lưu bằng chứng kiểm toán, nhóm cần một **cách biểu diễn kết quả chung**.

**SARIF** — *Static Analysis Results Interchange Format* — là định dạng trao đổi kết quả phân tích tĩnh, dựa trên **JSON**. SARIF giúp công cụ phát hiện và hệ thống tiêu thụ báo cáo cùng nói về **rule nào tạo finding**, **finding nói gì**, **nằm ở đâu**, **có đường dữ liệu/điều khiển liên quan không** và **có metadata nào giúp đối chiếu qua các lần quét**.

Điểm cần nhớ nhất: **SARIF là định dạng trình bày và trao đổi bằng chứng, không phải bộ máy phát hiện lỗi**. Chuyển một warning sang SARIF không làm nó chính xác hơn, không biến một phân tích cú pháp thành phân tích liên phương thức, và không chứng minh toàn bộ dự án đã được quét.

Bài thuộc chương **Báo cáo và CI** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, nơi người học tìm hiểu nguyên lý phân tích tĩnh mã nguồn và bytecode Java, đọc cảnh báo, nhận diện false positive/false negative và đưa công cụ vào IDE, build, CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **SARIF 2.1.0** dùng để làm gì và ranh giới giữa **analyzer**, **SARIF producer**, **SARIF consumer**.
2. Đọc cấu trúc chính `version → runs → tool → rules/results → message/location`.
3. Phân biệt **finding**, **rule descriptor**, **artifact**, **location**, **related location**, **code flow**, **fingerprint** và **baseline state**.
4. Đọc một file SARIF thực tế, truy từ Java source/bytecode đến cảnh báo trong IDE/CI và đánh giá bằng chứng của rule.
5. Hiểu cách SARIF hỗ trợ **tổng hợp, trao đổi, hiển thị, đối chiếu và lưu trữ kết quả** mà không đồng nhất mọi rule.
6. Nhận biết các vấn đề với **URI, đường dẫn, source mapping, fingerprint, severity mapping, suppression và kết quả trùng**.
7. Thiết kế pipeline **compile → analyze → validate SARIF → upload → quality gate** không coi report rỗng hoặc thiếu phạm vi là kết quả sạch.
8. Tự kiểm tra báo cáo bằng JSON/schema và đối chiếu phạm vi bắt buộc, không suy ra completeness chỉ từ `results: []`.

## 1. SARIF giải quyết bài toán gì?

Giả sử hệ thống chạy ba analyzer:

```text
                       Repository Java
                              |
                    Compile / source setup
                              |
              +---------------+---------------+
              |               |               |
          Source rule     Bytecode bug     Security/taint
            analyzer        analyzer          analyzer
              |               |               |
         Native report   Native report    Native report
              |               |               |
          SARIF export    SARIF export     SARIF export
              |               |               |
              +---------------+---------------+
                              |
                        SARIF consumer
                              |
               PR annotations / dashboard / archive
```

Nếu không có định dạng trao đổi, một hệ thống nhận cảnh báo có thể phải viết parser riêng cho từng tool/version. SARIF đưa ra **mô hình dữ liệu chung** cho kết quả tĩnh để:

- **Trao đổi** giữa analyzer và hệ thống hiển thị hoặc lưu trữ.
- **Gắn vị trí** cảnh báo vào tệp, dòng/cột và những thành phần mã liên quan.
- **Cung cấp ngữ cảnh rule**: ID, mô tả, đường dẫn tài liệu, cấu hình mặc định.
- **Mô tả vết** phân tích khi analyzer có thông tin source-to-sink hoặc các bước trung gian.
- **Hỗ trợ đối chiếu** logical issue giữa các lần quét qua fingerprint và metadata.
- **Giúp tự động hóa CI**: xuất report máy đọc được, upload, tạo annotation và áp chính sách phù hợp.
- **Lưu lại bằng chứng**: analyzer version, run, invocation và các thuộc tính bổ sung.

Tuy vậy, định dạng không buộc tất cả producer phải cung cấp một mức chi tiết giống nhau. Một analyzer chỉ biết AST có thể xuất một location; một taint analyzer có thể xuất thêm nhiều bước code flow.

## 2. SARIF không phải gì?

| SARIF **có thể** giúp | SARIF **không tự làm** |
|---|---|
| Biểu diễn một finding `PossibleNullDereference` | Chứng minh dereference null thực sự khả thi |
| Ghi nhiều vị trí trong một đường taint | Tự tìm source, sanitizer và sink |
| Giữ ID và thông tin mô tả rule | Quyết định rule nào nên bật cho doanh nghiệp |
| Mang fingerprint để hỗ trợ so sánh | Bảo đảm ghép đúng mọi issue sau refactor |
| Mang metadata về invocation | Chứng minh mọi module/rule bắt buộc đã chạy |
| Truyền thông tin suppression hoặc baseline khi producer hỗ trợ | Sửa bug hoặc tự phê duyệt ngoại lệ |
| Tạo đầu vào cho dashboard/gate | Bảo đảm uploader/platform đã nhận đúng report |
| Kết hợp kết quả nhiều lần chạy | Làm cho severity/priority của các tool tự tương đương |

**Một report SARIF hợp lệ về cú pháp có thể chứa dữ liệu thiếu, stale, sai đường dẫn hoặc findings có false positive.** Chất lượng kết quả vẫn phụ thuộc bộ phân tích, phạm vi, cấu hình và quá trình triage.

## 3. Phiên bản, chuẩn và cách hiểu `SARIF 2.1.0`

SARIF được chuẩn hóa dưới dạng một đặc tả và mô hình dữ liệu; **SARIF 2.1.0** là phiên bản phổ biến trong các tích hợp phân tích tĩnh hiện đại. Tệp SARIF thường có đuôi `.sarif` và được mã hóa dưới dạng JSON.

Một khung tối giản:

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": []
}
```

Trong ví dụ:

- `version` chỉ phiên bản mô hình SARIF của tài liệu.
- `$schema` là liên kết schema giúp validator/editor hỗ trợ cấu trúc; một tài liệu có thể không khai báo trường này tùy producer/consumer.
- `runs` là danh sách những lần phân tích được biểu diễn trong tài liệu.

**Cảnh báo quan trọng:** `"runs": []` chỉ có nghĩa **tệp không chứa run nào**. Nó không chứng minh source đã được quét và không có lỗi.

### 3.1. JSON hợp lệ khác SARIF hợp lệ

Tệp sau là JSON hợp lệ về cú pháp:

```json
{
  "version": "2.1.0",
  "runs": "no problems"
}
```

Nhưng `runs` phải có kiểu **array**, không phải string. Vì vậy cần phân biệt:

1. **JSON parse validity**: có đúng ngữ pháp JSON không?
2. **SARIF schema validity**: các property/kiểu/giá trị có đúng cấu trúc đã quy định không?
3. **Semantic integrity**: rule ID, location, artifact, fingerprint và những tham chiếu có khớp logic không?
4. **Analysis completeness**: mã/rule bắt buộc có thật sự được xử lý đầy đủ không?

Bước 1–3 không tự suy ra bước 4.

## 4. Cấu trúc tổng thể: `runs`, `tool`, `results`

Một run thường biểu diễn một lần thực thi hoặc một tập kết quả mà producer xuất thành một khối. Những thành phần quan trọng:

```text
SARIF document
├── version
├── $schema (optional)
└── runs[]
    ├── tool
    │   └── driver
    │       ├── name, version
    │       └── rules[]
    ├── results[]
    │   ├── ruleId
    │   ├── level
    │   ├── message
    │   ├── locations[]
    │   ├── relatedLocations[] (optional)
    │   ├── codeFlows[] (optional)
    │   ├── partialFingerprints / fingerprints (optional)
    │   └── baselineState / suppressions (optional)
    ├── artifacts[] (optional)
    ├── invocations[] (optional)
    └── properties (optional)
```

Đây là **sơ đồ học các trường tiêu biểu**, không phải liệt kê đầy đủ mọi property của chuẩn SARIF.

### 4.1. Một run không nhất thiết tương đương một repository

Một tài liệu có thể chứa:

- Một run cho analyzer A trong module `gateway`.
- Một run cho analyzer B trong module `billing`.
- Nhiều run của cùng tool cho những phạm vi hoặc cấu hình khác nhau.

Vì vậy, khi thấy `runs.length === 1`, không được kết luận “đã quét cả repo một lần đầy đủ”. **Phạm vi thực tế do cấu hình và bằng chứng thực thi quyết định**, không phải chỉ số phần tử trong JSON.

## 5. Ví dụ SARIF đầy đủ, nhỏ và có thể đọc bằng tay

Giả sử file Java `src/main/java/com/acme/UserEndpoint.java` chứa:

```java
package com.acme;
public final class UserEndpoint {
    public int length(String raw) {
        String userName = raw;
        return userName.length();
    }
}
```

Trong ví dụ này, `raw` có thể null theo hợp đồng caller. Khi gọi `length(null)`, câu `userName.length()` ném `NullPointerException`. Một analyzer có thể phát cảnh báo về dereference.

Một **SARIF mẫu minh họa**:

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleJavaAnalyzer",
          "version": "1.0.0",
          "rules": [
            {
              "id": "JAVA_NULL_001",
              "shortDescription": {
                "text": "Possible null dereference"
              },
              "defaultConfiguration": {
                "level": "warning"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA_NULL_001",
          "level": "warning",
          "message": {
            "text": "userName may be null when length() is called."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/acme/UserEndpoint.java"
                },
                "region": {
                  "startLine": 5,
                  "startColumn": 16
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

**Đây là dữ liệu ví dụ tự tạo**, không phải output thật của PMD, SpotBugs, Error Prone hoặc CodeQL. Các ID và message được chọn để minh họa cấu trúc.

### 5.1. Từng trường nói gì?

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `runs[0].tool.driver.name` | `ExampleJavaAnalyzer` | Tên producer/phân tích |
| `driver.version` | `1.0.0` | Phiên bản analyzer trong run |
| `driver.rules[0].id` | `JAVA_NULL_001` | Descriptor của luật |
| `results[0].ruleId` | `JAVA_NULL_001` | Luật gắn với finding |
| `results[0].level` | `warning` | Mức kết quả theo cách SARIF biểu diễn |
| `results[0].message.text` | Chuỗi mô tả | Thông điệp chính của finding |
| `locations[0].physicalLocation` | URI + dòng/cột | Vị trí vật lý được báo |
| `region.startLine` | `5` | Dòng đầu tiên của vị trí, tính từ 1 |

Đọc từ ngoài vào trong: **tool → rule → result → vị trí → mã nguồn**. Sau đó mới xem liệu rule có đủ dữ liệu đường đi, hợp đồng và context để kết luận warning đúng hay sai.

## 6. `Rule descriptor` khác `result`

**Rule descriptor** mô tả loại vấn đề mà bộ phân tích có khả năng phát hiện. **Result** mô tả một trường hợp cụ thể mà rule được áp dụng và báo ra.

Ví dụ:

```json
{
  "id": "JAVA_RESOURCE_002",
  "shortDescription": {
    "text": "Resource may remain open on method exit"
  },
  "fullDescription": {
    "text": "Checks a specified resource lifecycle property."
  },
  "defaultConfiguration": {
    "level": "warning"
  }
}
```

Đây là một **rule descriptor minh họa**, không phải finding. Nó không chỉ định:

- File nào bị vi phạm.
- Đường `throw` hoặc `return` cụ thể.
- Resource object nào chưa đóng.
- Một finding có bị accepted/suppressed không.

Những thông tin ấy nằm trong **result** và các phần liên quan.

### 6.1. Vì sao không thể chỉ dựa vào `ruleId`?

Hai tool có thể dùng ID gần giống hoặc thậm chí trùng chuỗi, nhưng **định nghĩa detection, priority và phạm vi khác nhau**. Khi hợp nhất report, nên dùng định danh đầy đủ hơn như:

```text
(tool identity, tool version, rule ID, ruleset/configuration)
```

và khi cần xác định issue còn phải có **logical finding identity**.

Nếu consumer gộp mọi rule tên `NULL_DEREFERENCE` thành một loại có cùng độ chính xác, nó có thể làm sai thống kê và chính sách ưu tiên.

## 7. `Result`: thông điệp, mức cảnh báo và chứng cứ

Một `result` đại diện cho **một sự kiện báo cáo theo mô hình của producer**, không nhất thiết là một bug độc lập ở runtime.

Một result có thể chứa:

- `ruleId`: ID rule.
- `level`: ví dụ `error`, `warning`, `note`, `none` theo semantics SARIF.
- `message`: mô tả findings; thường là `text` hoặc tham chiếu message template.
- `locations`: một hoặc nhiều vị trí.
- `relatedLocations`: vị trí liên quan nhưng không nhất thiết là primary finding location.
- `codeFlows`: đường điều khiển/dữ liệu nếu producer xây được trace.
- `fingerprints` và `partialFingerprints`: hỗ trợ ghép issue.
- `baselineState`: tình trạng so với baseline nếu producer có thông tin.
- `suppressions`: metadata suppression khi được biểu diễn.

**Không phải mọi trường đều bắt buộc trong mọi trường hợp**. Một producer có thể xuất finding không có code flow; việc không có code flow **không tự chứng minh finding sai**, nhưng khiến việc xác minh đường đi khó hơn.

### 7.1. `level` không tương đương severity bảo mật phổ quát

Nếu finding có:

```json
{
  "ruleId": "JAVA_STYLE_010",
  "level": "error",
  "message": {
    "text": "Code violates the configured style rule."
  }
}
```

Không thể tự kết luận đây là **lỗ hổng bảo mật critical**. `level` thể hiện cách **producer/consumer** biểu diễn mức báo cáo, có thể được map từ priority/severity của tool.

Một số tích hợp hỗ trợ **thuộc tính mở rộng** cho mức severity bảo mật, precision hoặc category. Nhưng key, thang điểm và cách hiển thị **phụ thuộc nền tảng nhận SARIF**. Không nên mặc định mọi hệ thống hiểu một số score thành cùng mức rủi ro.

## 8. `Location`: file, dòng, cột và định danh artifact

Để hiển thị warning ngay trong IDE hoặc PR diff, consumer cần tìm được vị trí code liên quan.

Ví dụ:

```json
{
  "physicalLocation": {
    "artifactLocation": {
      "uri": "src/main/java/com/acme/UserEndpoint.java"
    },
    "region": {
      "startLine": 5,
      "startColumn": 16,
      "endLine": 5,
      "endColumn": 24
    }
  }
}
```

Các giá trị dòng/cột trong SARIF được dùng để mô tả vùng văn bản; quy tắc về **column encoding**, dấu kết thúc và mapping phụ thuộc mô hình SARIF cùng công cụ. **Không thể bảo đảm** bộ tọa độ đúng chỉ bằng việc biết source “dòng 5”: cần kiểm tra encoding, compiler/source mapping và file đúng commit.

### 8.1. Cạm bẫy đường dẫn

Có ba dạng URI hay gặp:

```text
src/main/java/com/acme/UserEndpoint.java
file:///workspace/repo/src/main/java/com/acme/UserEndpoint.java
file:///C:/agent/work/repo/src/main/java/com/acme/UserEndpoint.java
```

Đường dẫn tuyệt đối của CI có thể:

- Không tồn tại trên máy developer.
- Tiết lộ cấu trúc workspace nội bộ.
- Khiến consumer không gắn được annotation vào file repository.
- Thay đổi sau mỗi runner hoặc OS.

**Ưu tiên URI ổn định tương đối repository**, theo quy tắc của consumer, và sử dụng base URI hợp lệ khi cần. Không tự động xóa mọi dấu slash hoặc thay thế `file:///` bằng đường dẫn tùy ý; phải bảo đảm phép resolve đúng.

### 8.2. URI base và chuẩn hóa path

SARIF cho phép biểu diễn vị trí với `artifactLocation.uri` và các cơ chế base URI. Một producer có thể biểu diễn khái niệm:

```json
{
  "artifactLocation": {
    "uri": "src/main/java/com/acme/UserEndpoint.java",
    "uriBaseId": "%SRCROOT%"
  }
}
```

Trong ví dụ này, `%SRCROOT%` chỉ là **một định danh cơ sở được chọn cho run**; nếu dùng, cần định nghĩa và truyền base URI theo đúng schema/ngữ nghĩa SARIF, không để consumer phải đoán. Tích hợp với một dịch vụ cụ thể có thể yêu cầu chuẩn hóa path khác.

Trước khi upload, nên lấy một finding và kiểm chứng **nhấp vào URI mở đúng phiên bản file**. Nếu mọi cảnh báo đều gắn vào `/tmp/agent/Unknown.java`, report có thể đúng JSON nhưng kém hữu ích.

## 9. `Artifacts` và số đường dẫn trong một report

Một `run` có thể mô tả các artifact liên quan, ví dụ file mã nguồn hoặc những thành phần mà analyzer dùng. Trong các phiên bản/công cụ có hỗ trợ, `run.artifacts` giúp tập trung thông tin artifact.

Ví dụ rút gọn:

```json
{
  "artifacts": [
    {
      "location": {
        "uri": "src/main/java/com/acme/UserEndpoint.java"
      }
    },
    {
      "location": {
        "uri": "src/main/java/com/acme/SqlGateway.java"
      }
    }
  ]
}
```

Đây là **một mảnh của run**, không phải tài liệu SARIF đầy đủ.

**Cần phân biệt:**

1. Artifact được **tham chiếu trong finding**.
2. Artifact có mặt trong danh sách `artifacts`.
3. Artifact được **parser đọc**.
4. Artifact được **từng rule bắt buộc phân tích thành công**.

Bốn tập này không mặc nhiên bằng nhau. Một file không có finding vẫn có thể được quét; một file có trong `artifacts` chưa chắc mọi rule đã hoàn tất trên nó.

## 10. `CodeFlows`: truyền đạt đường đi của cảnh báo phức tạp

Một cảnh báo taint không chỉ cần chỉ ra **sink**. Người kiểm tra còn muốn biết input đi qua những bước nào:

```text
HTTP input (source)
      |
      v
value = requestParameter
      |
      v
sql = SQL literal + value
      |
      v
Statement.executeQuery(sql) (sink)
```

Khi producer có được trace, SARIF cung cấp `codeFlows`, chứa các `threadFlows` và chuỗi `locations` để diễn đạt những bước trong một dòng thực thi/phân tích.

### 10.1. Ví dụ `codeFlows` rút gọn

Giả sử `SqlGateway.java` có input tại dòng 8, nối query ở dòng 11 và chạy query ở dòng 13. Trong một result, có thể mang:

```json
{
  "ruleId": "JAVA_SQL_TAINT",
  "level": "error",
  "message": {
    "text": "Untrusted input may influence SQL command text."
  },
  "codeFlows": [
    {
      "threadFlows": [
        {
          "locations": [
            {
              "location": {
                "message": {
                  "text": "Untrusted data enters."
                },
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/com/acme/SqlGateway.java"
                  },
                  "region": {
                    "startLine": 8
                  }
                }
              }
            },
            {
              "location": {
                "message": {
                  "text": "Value is concatenated into SQL text."
                },
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/com/acme/SqlGateway.java"
                  },
                  "region": {
                    "startLine": 11
                  }
                }
              }
            },
            {
              "location": {
                "message": {
                  "text": "SQL statement is executed."
                },
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/com/acme/SqlGateway.java"
                  },
                  "region": {
                    "startLine": 13
                  }
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

Đây là **mảnh result minh họa**. Một finding hoàn chỉnh có thể còn có primary `locations` và metadata tool/rule trong run chứa nó.

### 10.2. Trace trong SARIF không phải chứng minh tự thân

Một analyzer có thể lưu một đường **trừu tượng** có chứa nhánh không khả thi do gộp state, thiếu context hoặc call graph quá rộng. Vì vậy:

- `codeFlows` giúp **hiểu giả thuyết** của analyzer.
- Cần kiểm tra **guard, alias, source/sink contract và exceptional edges**.
- Một trace có thể bị **rút gọn**, không chứa mọi lệnh trung gian.
- Không có trace không chứng minh rule sai, nhưng giới hạn khả năng kiểm toán.
- Nếu analyzer thiếu implementation hoặc timeout, trace có thể không bao phủ đường thật.

Hãy đọc trace cùng **mã nguồn đúng phiên bản** thay vì chỉ tin vào mũi tên hiển thị.

## 11. `RelatedLocations` khác bước trong `codeFlows`

`relatedLocations` cung cấp vị trí liên quan giúp giải thích finding; chúng **không mặc nhiên là thứ tự các bước thực thi**.

Ví dụ, một cảnh báo có thể nêu:

- Vị trí chính: `return value.length()` có thể NPE.
- Vị trí liên quan: method parameter được khai báo `@Nullable`.
- Vị trí liên quan khác: caller trả giá trị null.

Hai vị trí “related” có thể hỗ trợ reviewer tìm ngữ cảnh, nhưng muốn diễn đạt **source → propagation → sink** theo trình tự, `codeFlows` thường phù hợp hơn khi tool có trace tương ứng.

Đừng đảo lẫn:

| Loại thông tin | Mục đích |
|---|---|
| `locations` | Vị trí chính của finding |
| `relatedLocations` | Điểm liên quan cần xem |
| `codeFlows` | Trình tự vị trí theo đường phân tích |
| `logicalLocations` (khi có) | Class, method, namespace hay vị trí logic khác |
| `fixes` (khi có) | Đề xuất chỉnh sửa, cần review trước khi áp dụng |

Không phải mọi producer hỗ trợ mọi trường, và consumer có thể chỉ hiển thị **một phần** thông tin đó.

## 12. Fingerprint: ghép finding giữa các lần quét

Trong CI, một file có thể đổi dòng do thêm import hoặc refactor. Nếu hệ thống nhận diện finding chỉ bằng `ruleId + file + line`, warning cũ có thể bị coi là **finding mới** sau khi dịch dòng.

SARIF hỗ trợ các cơ chế như `fingerprints` và `partialFingerprints` để producer/consumer có thêm tín hiệu nhận dạng logic.

Một mảnh result minh họa:

```json
{
  "ruleId": "JAVA_NULL_001",
  "message": {
    "text": "Possible null dereference."
  },
  "partialFingerprints": {
    "logicalSourceSinkContext": "example-case-001"
  }
}
```

Key `logicalSourceSinkContext` và giá trị trên **là dữ liệu mẫu do producer giả định**, không phải fingerprint chuẩn buộc mọi tool phải dùng. Những converter khác nhau có thể sử dụng thuật toán, key và thông tin đầu vào khác nhau.

### 12.1. Fingerprint quá yếu gây lỗi gì?

Giả sử trong `AccountDao.java` có hai vị trí SQL injection khác nhau:

```text
Rule: SQL_INJECTION
File: AccountDao.java
Method: findByName  -> finding F1
Method: findByEmail -> finding F2
```

Nếu fingerprint chỉ dùng:

```text
(ruleId, filePath)
```

thì cả F1 và F2 cùng một khóa. Khi baseline đã chấp nhận F1, một consumer ghép yếu có thể **ẩn nhầm F2 là lỗi cũ**.

### 12.2. Fingerprint quá nhạy cũng gây lỗi

Nếu fingerprint bao gồm **số dòng** hoặc toàn bộ chuỗi source chính xác, chỉ thêm một dòng comment có thể đổi fingerprint; finding cũ bị phân loại thành `NEW`.

Do đó, fingerprint là **công cụ hỗ trợ so sánh**, không phải định danh hoàn hảo. Muốn kiểm toán chính xác cần kết hợp:

- Rule identity và tool/ruleset.
- Class/method/logical location.
- Trace hoặc loại dữ liệu/đối tượng gây lỗi.
- Ngữ cảnh code đủ ổn định.
- Kiểm tra ambiguity và **số lượng occurrence**.
- Tình trạng compile/source mapping và report provenance.

## 13. Baseline và trạng thái finding qua các lần chạy

SARIF có trường `baselineState` để diễn đạt trạng thái của result tương đối với baseline, khi producer có thông tin so sánh. Những giá trị thường dùng trong SARIF 2.1.0 bao gồm:

- `new`: finding được coi là mới so với baseline.
- `unchanged`: finding được coi là tiếp tục tồn tại và không thay đổi đáng kể.
- `updated`: finding được nhận diện là cùng logical issue nhưng có thay đổi.
- `absent`: tình huống producer biểu diễn một finding từ baseline không xuất hiện trong lần phân tích mới.

**Lưu ý:** không phải mọi producer điền trường này, và platform có thể **tự phân loại** dựa trên dữ liệu run/fingerprint hoặc lịch sử upload. Không được suy từ `baselineState` hiện diện rằng phép ghép **chính xác tuyệt đối**.

### 13.1. Ví dụ so sánh

```text
Commit C1:
  F1 = possible NPE at UserEndpoint.length
  F2 = SQL injection at ReportDao.queryByName

Commit C2:
  F1 = no longer reported after guard fix
  F2 = still present, same logical issue
  F3 = new SQL injection at ReportDao.queryByRegion
```

Một báo cáo khác biệt mong muốn:

| Logical issue | Trạng thái mong đợi | Hành động |
|---|---|---|
| F1 | Resolved candidate / absent | Xác minh rule và scope vẫn chạy; code thật sự đã sửa |
| F2 | Unchanged | Theo dõi backlog hoặc xử lý |
| F3 | New | Review độc lập, không kế thừa baseline của F2 |

Nếu F3 cùng `ruleId` và file với F2, vẫn phải xem là **vấn đề riêng** khi có nguồn/sink hoặc logical location khác.

### 13.2. “Không thấy nữa” chưa chắc là “đã sửa”

Finding có thể biến mất vì:

1. Code thay đổi và lỗi được loại.
2. File/class bị exclude hoặc module bị skip.
3. Rule bị tắt, severity filter hoặc suppression mới.
4. Analyzer timeout hay parse lỗi.
5. Bytecode được quét là artifact cũ hoặc không đủ.
6. Fingerprint thay đổi và consumer ghép sai.
7. Report không thuộc commit hiện tại.

**SARIF thiếu một finding không tự chứng minh lý do số 1.**

## 14. Suppression và ranh giới chấp nhận rủi ro

SARIF có thể mang metadata về suppression đối với một result. Trong một số hệ thống, suppression được áp dụng tại source; ở hệ thống khác, người quản lý báo cáo áp chính sách sau khi phát hiện.

Ví dụ mảnh result minh họa:

```json
{
  "ruleId": "JAVA_RESOURCE_002",
  "message": {
    "text": "Potentially unclosed resource."
  },
  "suppressions": [
    {
      "kind": "external",
      "justification": "Reviewed ownership transfer for this specific finding."
    }
  ]
}
```

`kind` và `justification` cần theo schema SARIF, và **việc tiêu thụ các trường suppression** tùy nền tảng. Đoạn JSON này không có nghĩa report được hệ thống duyệt ngoại lệ tự động công nhận.

### 14.1. Phân biệt các khái niệm

- **False positive:** rule báo một đường nguy hiểm nhưng có bằng chứng thuộc tính ấy không bị vi phạm.
- **True positive accepted risk:** lỗi có thể thật nhưng nhóm quyết định tạm chấp nhận.
- **Suppressed:** finding không hiển thị hoặc không chặn gate theo cơ chế chính sách.
- **Baselined:** finding cũ được theo dõi nhưng có thể không chặn thay đổi mới.
- **Resolved:** bằng chứng sau sửa cho thấy finding được loại.
- **Unknown:** chưa có kết quả đầy đủ.

Không được coi toàn bộ finding `suppressed` là **false positive**, hoặc xem chúng đã được sửa vì không hiển thị trong PR.

### 14.2. Ngoại lệ cần đủ hẹp

Một suppression theo **cả package** có thể che thêm NPE hoặc SQL injection mới. Một baseline theo khóa `(rule, file)` có thể nhận nhầm issue khác ở cùng file. Nên theo dõi **logical finding, lý do, owner, người phê duyệt và điều kiện xem lại** — ngoài khả năng biểu diễn của chính SARIF nếu cần hệ thống quản trị riêng.

## 15. Severity, priority, confidence và thuộc tính mở rộng

Khi tổng hợp nhiều công cụ, cần chuẩn hóa cách gọi nhưng **không xóa mất ý nghĩa gốc**.

| Trường/khái niệm | Có thể nghĩa là | Không được suy ra |
|---|---|---|
| SARIF `level` | Mức kết quả như `error/warning/note/none` | Mức CVSS hoặc xác suất lỗi |
| PMD priority | Ưu tiên rule theo PMD/config | Severity bảo mật tương đương tool khác |
| SpotBugs rank/priority | Thang xếp hạng bug pattern | Cùng thang điểm với PMD |
| Taint confidence | Mức chắc chắn của trace theo analyzer | Hầu hết nguồn là input độc hại |
| SARIF `properties` | Metadata mở rộng do producer/consumer quy ước | Mọi consumer đều hiểu cùng key |

Một converter có thể map ưu tiên của tool thành SARIF `level`; chính sách map ấy phải **được ghi rõ** và có test.

### 15.1. Quy tắc an toàn khi chuyển đổi mức độ

1. Lưu **giá trị gốc** khi có thể, không chỉ mức đã map.
2. Ghi **rule ID và analyzer identity** để đọc đúng thang gốc.
3. Không nâng hoặc hạ severity một cách cơ học theo chữ “high/medium”.
4. Nếu cần security severity, dùng metadata được **consumer hỗ trợ** và tài liệu cấu hình tương ứng.
5. Không để một rule style nghiêm ngặt làm lu mờ finding bảo mật có confidence thấp nhưng impact cao.

## 16. Nhiều analyzer, nhiều run: tổng hợp nhưng không xóa nguồn gốc

Một pipeline Java có thể kết hợp:

```text
PMD                -> SARIF run A (source/AST rules)
SpotBugs           -> SARIF run B (bytecode bug patterns)
Security analyzer  -> SARIF run C (taint paths)
Architecture check -> SARIF run D (dependency policy)
```

Về mặt khái niệm, một tài liệu SARIF có thể chứa nhiều `runs`. Tuy nhiên, mỗi run phải giữ **tool metadata, ruleset, input scope và result interpretation**.

### 16.1. Những điều dễ làm sai khi gộp

- Xóa `tool.driver` riêng và thay bằng tên “StaticAnalyzer” duy nhất: làm mất nguồn gốc rule.
- Dùng cùng `ruleId` cho hai quy tắc có semantics khác.
- Cộng số warning của các tool mà không kiểm tra **trùng logical bug**.
- Chuyển mọi priority thành một mức `error` không có chính sách.
- Làm phẳng `codeFlows` thành một message, khiến reviewer mất trace.
- Gộp `artifacts` nhưng không cập nhật tham chiếu/indices đúng.
- Đánh dấu một run `complete` vì run khác đã hoàn tất.
- Chấp nhận report đã quét `api` như bằng chứng quét cả `gateway`.

**Phép nối JSON array `runs` đơn thuần chưa chắc đủ** khi có những tham chiếu tài nguyên hoặc metadata mà converter thay đổi. Nếu công cụ merger không hiểu schema, cần test tính toàn vẹn sau chuyển đổi.

## 17. SARIF trong IDE, pull request và CI

Một pipeline thường có ba nơi tiêu thụ thông tin:

1. **IDE hoặc editor:** đưa finding tới file/vị trí và hỗ trợ developer đọc message.
2. **Pull request:** làm annotation hoặc bình luận tại dòng có thay đổi, hỗ trợ review những finding mới.
3. **CI/dashboard:** lưu lịch sử scan, theo dõi rule và áp chính sách chặn merge/release.

Không phải mọi IDE hay nền tảng đều hỗ trợ **SARIF trực tiếp**. Một số yêu cầu plugin, converter hoặc dịch vụ trung gian. Việc SARIF là định dạng tiêu chuẩn **không bảo đảm** mọi nền tảng hiển thị tất cả các field của nó.

### 17.1. Sơ đồ pipeline có kiểm tra

```text
                  [Git commit C]
                         |
                         v
             [Build/compile Java code]
                         |
                 code/artifact C
                         |
                         v
              [Run configured analyzers]
                         |
                  native findings
                         |
                         v
                 [Export to SARIF]
                         |
                         v
          [Validate JSON, SARIF schema,
             locations & rule references]
                         |
                         v
           [Verify analysis completeness]
                    /             \
                 missing          complete
                    |                |
               INCOMPLETE        [Upload SARIF]
                                      |
                                upload success?
                                /          \
                               no           yes
                               |             |
                           INCOMPLETE   [Compare/gate]
                                            |
                               PASS / FAIL according policy
```

**Quan trọng:** có thể chọn thứ tự upload và gate khác nhau theo hệ thống, nhưng phải **tách thất bại upload khỏi kết luận không có finding**. Không nên coi “upload lỗi nên dashboard trống” thành PASS.

## 18. Ví dụ workflow từ Java source tới finding hiển thị

Một đường đi mang tính minh họa:

```text
1. Developer sửa UserEndpoint.java
2. Gradle/Maven compile mã đúng source set
3. Analyzer đọc source hoặc classfile mới
4. Analyzer phát hiện JAVA_NULL_001 ở dòng 5
5. SARIF exporter tạo runs[0].results[0]
6. Validator xác minh JSON/schema/path/rule
7. CI uploader gửi tài liệu cho nền tảng nhận
8. Nền tảng hiển thị finding gần UserEndpoint.java:5
9. Developer xem trace và xác minh điều kiện null
10. Sau sửa, chạy lại build/test/analysis và so kết quả
```

Những bước nào cần compile phụ thuộc **tool đầu vào**. PMD thường đọc Java source; SpotBugs thường cần bytecode. Không nên buộc mọi source analyzer phải có một JAR mới nếu tool không dùng JAR, nhưng build vẫn hữu ích để xác nhận patch hợp lệ.

### 18.1. Ví dụ Gradle/Maven kiểm tra trước khi xuất SARIF

```bash
# Nếu dự án dùng Gradle và task được cấu hình:
./gradlew --no-daemon check

# Nếu dự án dùng Maven với plugin/goal gắn vào lifecycle:
mvn -B -ntp verify
```

**Hai lệnh trên là ví dụ quy trình**, không được thực thi trong bài. Không có bảo đảm `check` hoặc `verify` tự chạy và xuất SARIF của mọi analyzer. Cần xem **task/goal, plugin, báo cáo và converter thực tế của từng dự án**.

### 18.2. Ví dụ cấu trúc job CI ở mức ý tưởng

```yaml
# MINH HỌA PIPELINE LOGIC, KHÔNG PHẢI workflow
# của một nền tảng CI cụ thể.
jobs:
  java-analysis:
    steps:
      - checkout: expected-commit
      - compile: required-production-modules
      - run-analyzers: required-rulesets
      - export: reports/java-analysis.sarif
      - validate-sarif: schema-and-references
      - verify-coverage: expected-vs-successfully-analyzed
      - upload: reports/java-analysis.sarif
      - evaluate-policy: pass-fail-incomplete
```

Bản cấu hình thực tế cần dùng **plugin/action/command tương ứng nền tảng**. Không chép đoạn YAML này vào GitHub Actions, GitLab CI hay một sản phẩm khác rồi kỳ vọng chạy được.

## 19. Vì sao uploader thành công vẫn chưa đủ?

Một dịch vụ nhận SARIF có thể trả “upload successful”, nhưng:

- Report thuộc **commit cũ**.
- Tool chỉ quét module `api`, bỏ `gateway`.
- Rule security cần thiết đã bị tắt.
- Chỉ có `results: []` do analyzer bị skip.
- URI không map tới file trong repository.
- Một số finding bị filter trước khi export.
- Tài liệu thiếu code flows do converter không hỗ trợ.
- Report thứ hai upload sau đã thay thế hoặc gây trùng dữ liệu tùy nền tảng.

**Upload success** chứng minh hệ thống **đã nhận payload theo hợp đồng upload**, không chứng minh mã đã phân tích đầy đủ hoặc không có false negative.

### 19.1. Phải kiểm tra đúng commit/build

Một record provenance có thể lưu:

```text
Repository: shop
Commit: C2
Analyzer: ExampleJavaAnalyzer 1.0.0
Ruleset: java-security-v4 (hash...)
JDK/target: Java 17
Scope: api/main, gateway/main, billing/main
Source/bytecode artifact build ID: A2
Report path: reports/java-security.sarif
Report generation status: COMPLETE
Upload: SUCCESS
```

Dữ liệu này có thể nằm **ngoài SARIF** ở CI manifest và vẫn rất quan trọng. SARIF không thay thế toàn bộ hệ thống provenance.

## 20. Ranh giới với quy tắc hoàn tất phân tích

Một report gồm:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer"
        }
      },
      "results": []
    }
  ]
}
```

Có thể là:

1. Analyzer chạy đủ, không phát hiện finding theo ruleset.
2. Analyzer chạy trên tập file rỗng do source set sai.
3. Analyzer chỉ được gọi cho một module không có lỗi, nhưng module khác bị bỏ.
4. Rule phát hiện vấn đề đã tắt.
5. Converter tạo report rỗng khi gặp exception.
6. Kết quả bị suppression/filter trước xuất report.

**Không thể phân biệt các tình huống ấy chỉ từ `results: []`.**

### 20.1. Expected inventory và analyzed inventory

Ký hiệu:

- `E`: tập đơn vị **bắt buộc phải phân tích** theo chính sách, có thể là `(module, class/file, rule)`.
- `A`: tập đơn vị có bằng chứng **đã phân tích thành công**.
- `U=E\setminus A`: tập đơn vị chưa có kết quả đáng tin.

Điều kiện hoàn tất phạm vi:

\[
U=\varnothing.
\]

Với `|E|>0`, tỷ lệ hoàn tất:

\[
C=\frac{|E\cap A|}{|E|}\times100\%.
\]

Nếu `E` rỗng ngoài dự kiến, phải điều tra inventory hoặc cấu hình, không mặc định 100%.

### 20.2. Ví dụ

```text
Expected rule-target units:       200
Successfully analyzed:           185
Timed out:                         10
Unexpectedly skipped:              5
Findings in SARIF:                 0

Analysis completion:            92.5%
Correct gate:              INCOMPLETE
```

Dù SARIF có cấu trúc hợp lệ, còn 15 đơn vị bắt buộc thiếu kết quả.

## 21. `invocations` và thông báo lỗi phân tích

SARIF có thể ghi thông tin về việc chạy tool, chẳng hạn command, trạng thái và thông báo thực thi ở `invocations`. Một producer phù hợp có thể ghi:

```json
{
  "invocations": [
    {
      "executionSuccessful": false,
      "toolExecutionNotifications": [
        {
          "level": "error",
          "message": {
            "text": "Analysis could not finish for a required target."
          }
        }
      ]
    }
  ]
}
```

Đây là **mảnh của run**, không phải tài liệu đầy đủ. Các thuộc tính và ý nghĩa phải theo schema/version; mỗi analyzer có thể điền các trường khác nhau.

### 21.1. `executionSuccessful: true` vẫn không chứng minh chính sách được đáp ứng

Một tool có thể chạy thành công trên **scope bị cấu hình sai**. Chẳng hạn, command hoàn tất `executionSuccessful=true` với 30 file được quét, nhưng policy yêu cầu 120 file.

Vì vậy, muốn quyết định PASS cần ít nhất:

1. Tập input được mong đợi độc lập.
2. Tập input/rule phân tích thành công.
3. Trạng thái parse, timeout, unresolved dependencies.
4. Findings và baseline/suppression.
5. Tool/ruleset/commit/artefact provenance.
6. Quy tắc chất lượng do nhóm công bố.

Một trường boolean trong SARIF **không thay toàn bộ kiểm chứng này**.

## 22. Chuyển đổi native report sang SARIF: giữ ngữ nghĩa rule

Không phải analyzer nào cũng xuất SARIF trực tiếp. Có thể có bước **converter** đọc native report và tạo SARIF. Nhưng converter phải tôn trọng:

- ID rule, tên tool và version.
- Nội dung message và thuộc tính/điểm ưu tiên gốc.
- Source file path, line/column mapping.
- Chứng cứ trace nếu native report có.
- Phân biệt **warning loại mã nguồn** với **bug pattern bytecode**.
- Trạng thái suppression, baseline, errors nếu có dữ liệu.
- File/source set đã được quét và không được quét.
- Tính toàn vẹn của JSON/schema, số finding trước và sau chuyển đổi.

### 22.1. Hai lỗi chuyển đổi nguy hiểm

**Lỗi A — mất finding:**

```text
Native report:  17 results
SARIF export:   14 results
Missing:         3 results
```

Có thể converter bỏ rule không được map, báo lỗi và tiếp tục, hoặc chỉ xuất severity cao. Nếu chính sách yêu cầu cả 17 thì phải **giải thích rõ** ba trường hợp mất, không tự coi phần biến mất là đã sửa.

**Lỗi B — mất đường đi:**

```text
Native analyzer:
  source -> helper -> field -> SQL sink

SARIF consumer:
  "Possible SQL injection" at sink only
```

Nếu converter không xuất `codeFlows` dù native trace có, người review khó đánh giá false positive. Finding vẫn tồn tại, nhưng **chất lượng bằng chứng bị suy giảm**.

### 22.2. Đối chiếu theo rule

Một phép kiểm tra tốt so:

```text
(rule ID, logical result ID, primary location)
Native count vs SARIF count
Native source/sink count vs SARIF trace count
Raw vs filtered/suppressed findings
Converter error/warning count
```

Số kết quả bằng nhau chưa đủ nếu converter **đổi rule ID hoặc location sai**; cần test semantic mapping trên một bộ mẫu được biết trước.

## 23. SARIF và khả năng bảo vệ thông tin nhạy cảm

Tệp SARIF có thể chứa:

- Đường dẫn repository và workspace CI.
- Tên class, package, method hoặc endpoint nội bộ.
- Đoạn snippet của source.
- Code flow mô tả vị trí xử lý dữ liệu.
- Thông điệp analyzer có chứa literal hoặc tên cấu hình.
- URI tài liệu hoặc metadata build.

Do đó, SARIF cần được xử lý như **artifact kỹ thuật có thể nhạy cảm**, nhất là với security findings.

### 23.1. Nguyên tắc vận hành

1. Không chèn token, mật khẩu hay dữ liệu người dùng thật vào `message.text`.
2. Xem lại việc xuất code snippet và đường dẫn tuyệt đối.
3. Giới hạn quyền xem report theo policy repository/CI.
4. Chọn thời hạn lưu trữ và xóa artifact phù hợp.
5. Tránh đưa URL nguồn nội bộ hoặc metadata người dùng vào dashboard công khai.
6. Nếu cần redact, kiểm tra lại **schema, tham chiếu location và fingerprint** sau khi đổi dữ liệu.
7. Không giả định upload lên một dịch vụ bên ngoài là phù hợp với chính sách bảo mật của tổ chức.

Điều này đặc biệt quan trọng vì trace có thể để lộ **đường đi của kiểm soát an ninh**, dù bản thân finding không chứa secret.

## 24. Triage false positive khi nhận một SARIF result

Một reviewer có thể dùng trình tự:

1. **Đọc tool và rule:** analyzer nào, phiên bản và rule ID nào?
2. **Đọc thông điệp:** rule đang khẳng định điều kiện gì?
3. **Mở primary location:** có đúng commit/source được quét không?
4. **Đọc related locations/code flows:** input, guard, alias, callee, sink hoặc exit nào có liên quan?
5. **Kiểm tra hợp đồng Java:** receiver nullable, resource ownership, exception flow, prepared statement hoặc mutable field.
6. **Kiểm tra đường thực thi khả thi:** source-to-sink path có mâu thuẫn điều kiện nhánh không?
7. **Xem giới hạn analyzer:** rule có thực sự path-sensitive/interprocedural không?
8. **Kiểm tra completeness:** module/rule có chạy xong và classpath đầy đủ không?
9. **Kết luận:** bug thật, false positive có chứng cứ, accepted risk hoặc unknown.
10. **Đối chiếu sau sửa:** compile/test/rerun; không chỉ xem finding biến mất trong SARIF.

### 24.1. Ví dụ guard ở Java

```java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Nếu SARIF chứa warning về possible NPE ở `input.length()`, người review có thể chứng minh **đối với local input không bị gán lại**, đường tới lệnh đã qua cạnh `input != null`.

Đây có thể là **false positive của rule** nếu cảnh báo thực sự nhắm NPE do `input` null. Nhưng với mutable field hoặc callback, guard có thể không bảo toàn trạng thái. Không đánh giá đúng/sai chỉ từ `level` hoặc message; cần đọc **code và trace**.

## 25. Một finding có thể không xuất hiện dù bug thật tồn tại

Người học cần nhớ **false negative không được SARIF tự ghi đầy đủ**. Nếu analyzer không tìm ra một lỗi, nó **không có result** để xuất.

Nguyên nhân có thể gồm:

- Rule chưa bật hoặc không hỗ trợ mẫu lỗi.
- Source/class chưa được quét do include/exclude.
- Bytecode artifact cũ hoặc thiếu dependency.
- Reflection, dynamic dispatch, alias/callback chưa được mô hình.
- Thiếu method summary, source/sink hoặc sanitizer model.
- Timeout, parser failure, OOM hoặc lỗi trong converter.
- Suppression/report filter ẩn finding đã phát hiện.
- Scan incremental bị invalidation sai.

Do đó, kiểm thử SARIF cần kết hợp **corpus mẫu có nhãn**, sentinel có warning dự kiến và kiểm tra scope độc lập. Report chuẩn hóa giúp **nhìn rõ những gì analyzer báo**, chứ không tự nhìn thấy mọi lỗi mà analyzer bỏ sót.

## 26. Kiểm thử độ tin cậy của pipeline bằng sentinel

Một **sentinel** là một case nhỏ được kiểm soát để buộc rule phát hiện một điều kiện đã biết trong môi trường test/CI.

Ví dụ, với rule có thể nhận biết null dereference đơn giản:

```java
final class NullSentinel {
    static int trigger() {
        String value = null;
        return value.length();
    }
}
```

Đây là **fixture cố ý có lỗi**, chỉ dùng trong môi trường thử nghiệm, không đưa vào artifact production.

Một pipeline kiểm tra:

```text
Sentinel source/class được include?
            |
            v
Parser/bytecode analyzer xử lý thành công?
            |
            v
Expected rule thực sự chạy?
            |
            v
Raw finding được tạo?
            |
            v
SARIF có đúng ruleId + location?
            |
            v
Consumer nhận và hiển thị?
            |
            v
Quality gate nhận diện finding đúng policy?
```

### 26.1. Vì sao sentinel có ích?

Nó bắt những sai lệch như:

- Task không chạy hoặc `NO-SOURCE`.
- Rule bị disable ngoài dự kiến.
- Converter đánh rơi finding.
- URI sai nên annotation không xuất hiện.
- Suppression wildcard che finding mới.
- Uploader báo thành công nhưng consumer không hiển thị đúng nơi.

**Giới hạn:** một sentinel được phát hiện không chứng minh analyzer phát hiện **mọi** đường nullness hoặc mọi lỗi SQL injection. Nó chỉ kiểm chứng **một đường vận hành được kiểm soát**.

## 27. Thiết kế quality gate dựa trên SARIF và bằng chứng bổ sung

Một quality gate cần phân biệt:

| Trạng thái | Điều kiện | Ý nghĩa |
|---|---|---|
| **PASS** | Scope/rule bắt buộc hoàn tất, report hợp lệ và không finding vi phạm policy | Đạt trong phạm vi đã khai báo |
| **FAIL** | Có finding thật hoặc chưa được chấp nhận vượt chính sách | Cần sửa/duyệt theo policy |
| **INCOMPLETE** | Chưa có bằng chứng đầy đủ: timeout, skip, report sai, upload lỗi theo yêu cầu, module thiếu | Không được coi là “clean” |

Nếu có **cả finding và incomplete**, nên giữ hai dấu hiệu, ví dụ:

```text
findingPolicyViolation = true
analysisComplete = false
finalDecision = INCOMPLETE_WITH_FINDINGS
```

Tên trạng thái tùy hệ thống; vấn đề là **không xóa finding đã có hoặc đánh dấu PASS chỉ vì pipeline thiếu dữ liệu**.

### 27.1. Giả mã gate

```text
function evaluate(scan, sarif, policy, manifest):
    if not scan.started:
        return INCOMPLETE("Analyzer not started")

    if not validJsonAndSarifSchema(sarif):
        return INCOMPLETE("Invalid SARIF document")

    if not reportMatchesCommitToolAndRuleset(scan, sarif):
        return INCOMPLETE("Stale or mismatched report")

    expected = approvedRequiredUnits(policy)
    analyzed = successfullyCompletedUnits(manifest)

    if expected unexpectedly empty:
        return INCOMPLETE("Suspicious empty scope")

    if any required unit missing from analyzed:
        return INCOMPLETE("Missing class/file/rule coverage")

    if scan.hasRequiredTimeoutOrParserError:
        return INCOMPLETE("Analysis incomplete")

    if policy.requiresUpload and not uploadSucceeded:
        return INCOMPLETE("Required SARIF upload failed")

    unmatched = unsuppressedResultsExceedingPolicy(
        sarif.results, policy.approvedExceptions
    )

    if unmatched not empty:
        return FAIL("Unaccepted findings")

    return PASS("Complete scan and policy satisfied")
```

Giả mã này cố ý tách `manifest` khỏi SARIF vì **không có bảo đảm tất cả producer ghi expected/analyzed units** vào report. Không dùng `sarif.results` như một API chuẩn; `results` nằm trong **từng `run`**, nên implementation phải duyệt toàn bộ các run liên quan.

## 28. Tình huống tổng hợp: 0 finding nhưng ba kết luận khác nhau

Giả sử chương trình Java gồm:

```text
app       70 classes
gateway   40 classes
billing   30 classes
----------------------
total    140 production classes
```

Policy yêu cầu rule security hoàn tất trên mọi đơn vị bắt buộc.

### 28.1. Lần A — phân tích hoàn tất

```text
Expected:                  140
Successfully analyzed:     140
Required rules complete:   yes
SARIF results:               0
Gate:                     PASS
```

Kết luận: không có finding vượt policy trong **phạm vi và mô hình đã xác minh**. Không kết luận mọi lỗi tiềm ẩn của chương trình đều không tồn tại.

### 28.2. Lần B — gateway bị bỏ qua

```text
Expected:                  140
Successfully analyzed:     100
Unexpected skip:            40
SARIF results:               0
Gate:              INCOMPLETE
```

40 class gateway chưa có kết quả. SARIF có thể vẫn hợp lệ, nhưng **độ bao phủ sai chính sách**.

### 28.3. Lần C — có findings nhưng bị lọc trước export

```text
Expected:                  140
Successfully analyzed:     140
Native raw findings:         4
Approved suppressions:       1
Unknown filtered findings:   3
SARIF results:               0
Gate:           FAIL / REVIEW
```

Độ bao phủ có thể đầy đủ, nhưng **converter/filter không giữ những finding chưa được phê duyệt**. Cần sửa quy trình phân loại và export. Không được coi tình trạng C tương đương PASS của A.

### 28.4. Bài học

**JSON schema hợp lệ, upload thành công, số finding bằng 0 và policy PASS là bốn khẳng định khác nhau.** Muốn đi đến kết luận cuối, cần chứng cứ liên kết chúng trong một pipeline đầy đủ.

## 29. Bài tập tự kiểm tra

### Bài 1 — SARIF có vai trò gì?

PMD xuất báo cáo, SpotBugs xuất báo cáo khác, một hệ thống PR muốn hiển thị chúng trong cùng giao diện. SARIF giúp gì? Nó có trực tiếp chạy hai bộ phân tích này không?

### Bài 2 — Đọc run

Cho:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": { "name": "AnalyzerA" }
      },
      "results": []
    }
  ]
}
```

Bạn kết luận được những gì? Điều gì chưa biết về module và rule?

### Bài 3 — Từ rule tới finding

Trong một run, `tool.driver.rules` có ba descriptor và `results` có bảy result. Có thể nói chương trình có đúng ba lỗi hoặc bảy bug runtime độc lập không? Vì sao?

### Bài 4 — Vị trí cảnh báo

`artifactLocation.uri` trỏ tới `file:///tmp/ci/job42/src/Service.java`. Vì sao annotation PR có thể không hoạt động? Cần kiểm tra điều gì?

### Bài 5 — Code flow

Một result có ba bước: source HTTP input, helper, SQL sink. Trace này giúp reviewer thế nào? Nó có tự chứng minh đường đi khả thi không?

### Bài 6 — Severity mapping

Một converter chuyển PMD priority của rule naming thành SARIF `error`, còn finding SQL taint được chuyển thành `warning`. Có thể suy rằng naming risk cao hơn SQL taint không? Cần chính sách gì?

### Bài 7 — Fingerprint quá yếu

Một baseline đã chấp nhận `SQL_INJECTION` trong `ReportDao.java`. PR thêm đường SQL injection khác trong cùng file; fingerprint chỉ dùng `(ruleId,filePath)`. Rủi ro gì?

### Bài 8 — Baseline state

Một result có `baselineState: "unchanged"`. Có thể coi kết quả đó đã sửa hoặc false positive không? Vì sao?

### Bài 9 — Suppression

Một result bị `suppressions` che. Cần phân biệt những trường hợp nào trước khi kết luận đó là ngoại lệ hợp lệ?

### Bài 10 — Completion

Một report SARIF hợp lệ với `results: []`, nhưng analyzer chỉ chạy trên 90/120 class bắt buộc. Gate đúng là gì và coverage bằng bao nhiêu?

### Bài 11 — Converter

Native report có 18 finding, SARIF chỉ xuất 16. Có thể upload để kết luận toàn bộ report đã được chuyển đổi chính xác không? Cần kiểm tra gì?

### Bài 12 — Source/bytecode

Developer sửa `Customer.java` nhưng analyzer bytecode đọc JAR trước sửa. SARIF mới có thể nói gì sai? Cần đối chiếu những thông tin nào?

### Bài 13 — Sentinel

Một fixture `NullSentinel` phải sinh finding nhưng dashboard không hiện. Nêu ít nhất bốn lớp có thể gây sự cố từ source đến consumer.

### Bài 14 — Tích hợp CI

Một uploader trả `SUCCESS` nhưng rule bảo mật đã bị tắt. Có thể gọi policy PASS không? Vì sao?

### Bài 15 — Thiết kế kiểm toán

Đề xuất một danh sách tối thiểu để lưu cho mỗi lần xuất SARIF, giúp so sánh trước/sau và tìm các trường hợp false negative do scope.

### Gợi ý đáp án

- **Bài 1:** SARIF chuẩn hóa cách biểu diễn rule/result/location/trace để consumer đọc; không tự chạy PMD/SpotBugs hoặc phát hiện bug.
- **Bài 2:** Có một run của `AnalyzerA`, không chứa result. Chưa biết rule nào bật, file nào quét, analyzer có hoàn tất không hay report có bị lọc không.
- **Bài 3:** Ba descriptor là ba loại rule, bảy result là bảy trường hợp báo cáo; có thể nhiều result về cùng logical bug hoặc false positive.
- **Bài 4:** URI tuyệt đối môi trường CI không map tới checkout của PR. Cần path tương đối phù hợp, base URI, commit và quy tắc resolver của consumer.
- **Bài 5:** Giúp lần theo dữ liệu/source/sink và điều kiện cần xem. Trace có thể là đường trừu tượng, cần xác minh guard, alias, callee và sanitizer.
- **Bài 6:** Không. SARIF level không tự phản ánh cùng một thang severity giữa tool. Cần chính sách map giữ raw priority, severity/impact và rule identity.
- **Bài 7:** F2 có thể bị ghép nhầm là F1 và bị ẩn. Phải dùng logical location/trace đủ phân biệt và kiểm tra số occurrence.
- **Bài 8:** Không. `unchanged` chỉ là trạng thái so baseline theo producer, không chứng minh bug đúng/sai hay đã sửa.
- **Bài 9:** Phân biệt false positive có chứng cứ, true positive accepted risk, suppression policy và unknown; xem owner, lý do, phạm vi, hạn và tool semantics.
- **Bài 10:** `INCOMPLETE`; coverage `90/120=75%`. `results: []` không chứng minh 30 class còn lại sạch.
- **Bài 11:** Chưa. Kiểm tra rule ID mapping, các finding thiếu, filter/suppression, message, location và trace; nếu mất finding bắt buộc, không chấp nhận converter.
- **Bài 12:** Finding có thể vẫn tồn tại do JAR cũ hoặc biến mất không đúng. Kiểm tra commit, build ID, classfile, classpath, task compile và tool version.
- **Bài 13:** File không được include, parser/compile lỗi, rule disabled, analyzer timeout, converter bỏ result, URI không map, uploader lỗi, consumer/filter suppression.
- **Bài 14:** Không. Report upload thành công không chứng minh rule bắt buộc chạy; gate phải kiểm tra rule inventory và execution status.
- **Bài 15:** Lưu commit, build/artifact ID, source set/module, tool/version, ruleset/hash, expected/analyzed units, timeout/skip/errors, SARIF path/hash, raw vs displayed findings, fingerprints, baseline/suppression, uploader status và gate decision.

## 30. Checklist thực hành khi dùng SARIF cho phân tích Java

- [ ] Biết **SARIF là định dạng trao đổi kết quả**, không phải analyzer.
- [ ] Xác định **SARIF version** và schema mà producer/consumer hỗ trợ.
- [ ] Kiểm tra `runs`, `tool.driver`, `rules` và `results` đúng cấu trúc.
- [ ] Đã đọc **rule ID, message, level và chính xác vị trí** thay vì chỉ nhìn số lượng.
- [ ] Biết `level`, priority, confidence và security severity **không mặc định tương đương**.
- [ ] URI và source mapping mở đúng file/commit trong IDE hoặc PR.
- [ ] Nếu có `codeFlows`, đọc đường đi nhưng vẫn kiểm tra khả thi với CFG, data flow và contract.
- [ ] Không suy nghĩa trình tự thực thi từ `relatedLocations`.
- [ ] Fingerprint không chỉ dựa vào `(rule,file)` nếu nhiều logical finding cùng file.
- [ ] Baseline/suppression không che vi phạm mới và có bằng chứng duyệt.
- [ ] Converter không làm mất **rule, finding, location, severity nguồn hoặc trace cần thiết**.
- [ ] Report không chứa secret, dữ liệu cá nhân hoặc URI nhạy cảm không cần thiết.
- [ ] Đã kiểm tra **JSON parse, SARIF schema và semantic references**.
- [ ] Có inventory độc lập của **module, source set, file/class và rule bắt buộc**.
- [ ] Build/analyzer chạy trên **đúng commit và artifact mới**, không dùng class/JAR cũ.
- [ ] Không có `SKIPPED`, `NO-SOURCE` ngoài dự kiến, timeout hoặc parser failure bị coi là clean.
- [ ] Upload status được kiểm tra tách biệt với **analysis completeness**.
- [ ] Quality gate phân biệt **PASS, FAIL, INCOMPLETE**, lưu cả findings nếu có lỗi thực thi.
- [ ] Có sentinel/regression test giúp phát hiện rule bị tắt hoặc result bị converter làm mất.
- [ ] Tái chạy compile, test và analyzer sau sửa trước khi tuyên bố finding đã giải quyết.

## 31. Tổng kết

**SARIF cung cấp một ngôn ngữ chung để trao đổi kết quả phân tích tĩnh giữa công cụ, IDE và hệ thống CI.** Định dạng này mô tả **run, tool, rule, result, thông điệp, vị trí và những vết phân tích** mà producer có khả năng cung cấp. Nó giúp tổng hợp và hiển thị cảnh báo từ các công cụ phân tích mã nguồn/bytecode Java, phục vụ code review, so sánh giữa các commit và lưu báo cáo có thể kiểm toán.

Nhưng **tính hợp lệ của SARIF không chứng minh tính đúng đắn hoặc độ hoàn tất của phân tích**. Những câu hỏi như “đường null có khả thi không?”, “input đã được sanitize chưa?”, “resource có được đóng trên exceptional path không?” vẫn cần suy luận về **CFG, data flow, abstract interpretation, alias, call graph và hợp đồng API**. Một finding biến mất còn có thể do module bị skip, rule tắt, fingerprint sai hoặc converter làm mất kết quả.

Quy trình tốt là **compile đúng artifact → chạy analyzer đúng scope/ruleset → tạo SARIF → validate schema và ngữ nghĩa → kiểm tra coverage độc lập → upload → triage và quality gate → rerun sau sửa**. Khi giữ được provenance, bằng chứng rule và trạng thái hoàn tất, SARIF trở thành cầu nối hiệu quả giữa phân tích tĩnh và quy trình phát triển Java, thay vì chỉ là một tệp JSON với bảng cảnh báo trống.
