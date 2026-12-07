# Chuẩn hóa kết quả và trao đổi phát hiện bằng định dạng SARIF khi được hỗ trợ

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **SARIF (Static Analysis Results Interchange Format)** là gì, vì sao kết quả bảo mật từ nhiều công cụ cần chuẩn hóa, và phạm vi mà một tệp SARIF **không thể bảo đảm**.
- Đọc cấu trúc **SARIF 2.1.0** gồm version, runs, tool.driver, rules, results, ruleId, level, message, locations, codeFlows và fingerprint.
- Xuất hoặc tiếp nhận kết quả của **Semgrep** và **CodeQL** theo định dạng được phiên bản công cụ hỗ trợ; biết khi nào không nên tự giả định **OWASP ZAP** có SARIF exporter.
- Thiết kế quy trình ánh xạ cảnh báo từ nhiều nguồn nhưng **không đánh mất bằng chứng gốc**, không đánh đồng độ nghiêm trọng, độ tin cậy, trạng thái triage và mức ưu tiên.
- Phân biệt finding mới, finding đã tồn tại, finding thay đổi, bản ghi trùng, false positive và những trường hợp **không thể liên kết chắc chắn** giữa SAST với DAST.
- Kiểm soát dữ liệu nhạy cảm trong artifact, lưu trace phục vụ kiểm toán, kiểm tra lỗi định dạng và đưa việc trao đổi finding vào **CI/CD**.
- Thực hành đọc SARIF, phân loại ca thử, lập hồ sơ finding chuẩn hóa và thiết kế gate theo bằng chứng.

## 1. Vì sao cần định dạng trao đổi kết quả?

Trong module **DEVSECOPS_SAST_DAST**, chúng ta cần phân biệt và phối hợp:

- **SAST:** xem xét mã nguồn, cú pháp và luồng dữ liệu để tìm những vùng có khả năng chứa lỗ hổng trước khi chạy ứng dụng. Ví dụ Semgrep hoặc CodeQL phát hiện dữ liệu request đi tới một sink nguy hiểm.
- **DAST:** gửi request tới ứng dụng đang chạy, quan sát HTTP response, session, tác dụng và bằng chứng runtime. Ví dụ OWASP ZAP cảnh báo thiếu header hoặc một API trả dữ liệu ngoài quyền.
- **Triage:** xác minh finding, phân loại cảnh báo sai/chưa đủ bằng chứng, liên kết chủ sở hữu và quyết định có cần sửa/gate release không.

Các công cụ thường sinh **định dạng đầu ra khác nhau**: JSON, SARIF, CSV, HTML, XML, log hoặc báo cáo riêng. Nếu pipeline chỉ tổng hợp bằng cách chép mọi alert vào cùng một danh sách, rất dễ gặp:

- Cùng một vị trí mã được quét hai lần rồi tính là hai lỗ hổng.
- Công cụ khác nhau dùng **severity** không cùng ngữ nghĩa, bị gộp thành nhãn HIGH/CRITICAL một cách tùy tiện.
- Bị mất **đường dữ liệu source → sink**, vị trí dòng, commit hoặc bằng chứng HTTP khi chuyển đổi.
- Một cảnh báo chưa xác minh bị tính như lỗ hổng đã khai thác được.
- Một phát hiện cũ xuất hiện lại ở mỗi pull request vì không có baseline/identity ổn định.
- Thông tin nhạy cảm từ request, file path, URL hoặc code snippet lọt vào artifact/report.

**SARIF** là một định dạng JSON tiêu chuẩn hóa để **trao đổi kết quả phân tích** giữa công cụ, nền tảng lưu trữ và hệ thống review. SARIF không phải bộ quét, không tự thực hiện SAST/DAST, không tự xác minh khả năng khai thác và không định nghĩa chính sách release của tổ chức.

### 1.1. Khi nào SARIF có giá trị?

| Nhu cầu | SARIF hỗ trợ | Việc vẫn cần làm riêng |
|---|---|---|
| Đưa kết quả SAST vào giao diện review mã | Rule, message, vị trí mã, đường flow, metadata khi có | Xác minh rule, nguồn input và reachability |
| Trao đổi kết quả giữa pipeline và nền tảng code scanning | Cấu trúc dữ liệu thống nhất, có version/schema | Xác nhận nền tảng nhận đúng phiên bản và fields |
| Nhận diện finding qua các lần quét | Fingerprint, rule identity, location, baseline metadata | Thiết kế identity và đo độ ổn định khi code dịch dòng |
| Chia sẻ finding với nhóm khác | Thông điệp, công cụ, rule, code location, tham chiếu | Owner, tác động nghiệp vụ, SLA, trạng thái triage |
| Liên hệ SAST và DAST | Có thể dùng thông tin chung và correlation bên ngoài | Không mặc định một finding DAST có mã nguồn tương ứng |
| Bảo toàn đường đi dữ liệu | codeFlows và các vị trí liên quan nếu exporter cung cấp | Không tự dựng đường flow không có bằng chứng |
| Đánh giá thay đổi theo commit | Metadata phiên bản, artifact URI và baseline | Pipeline phải gắn đúng scan với revision |

**Quy tắc trọng tâm:** Chỉ sử dụng SARIF **khi công cụ hoặc bộ chuyển đổi có hỗ trợ được kiểm chứng**. Nếu không, giữ định dạng gốc và lưu một bản ghi triage chung; không dựng một tệp có đuôi .sarif nhưng sai schema hoặc thiếu dữ liệu thiết yếu rồi coi là tích hợp thành công.

## 2. SARIF là gì và phạm vi phiên bản

**SARIF** là viết tắt của *Static Analysis Results Interchange Format*. **SARIF 2.1.0** là phiên bản tiêu chuẩn OASIS thường được các nền tảng code scanning sử dụng. Mặc dù tên nhấn mạnh *static analysis*, cấu trúc của SARIF có thể biểu diễn nhiều dạng kết quả phân tích khác nếu công cụ/converter làm đúng; tuy nhiên **không có nghĩa mọi kết quả DAST phù hợp để hiển thị như một cảnh báo dòng mã**.

Một tệp SARIF cơ bản:

~~~text
report.sarif (JSON, version 2.1.0)
 |
 +-- version
 +-- $schema (tùy chọn)
 +-- runs[]
      |
      +-- tool
      |    +-- driver
      |         +-- name
      |         +-- rules[]
      |
      +-- artifacts[] (tùy chọn)
      +-- invocations[] (tùy chọn)
      +-- results[]
           +-- ruleId
           +-- level
           +-- message
           +-- locations[]
           +-- codeFlows[] (tùy chọn)
           +-- fingerprints / partialFingerprints (tùy chọn)
           +-- properties (tùy chọn)
           +-- suppressions (tùy chọn)
~~~

**Một tệp có thể chứa nhiều runs**; mỗi run đại diện một lần thực thi công cụ/phân tích cùng ngữ cảnh tương ứng. Một công cụ có thể cung cấp rule definitions chi tiết, kết quả, dữ liệu flow và metadata; một công cụ khác chỉ xuất được một tập con.

### 2.1. Các trường cần đọc đầu tiên

| Trường SARIF | Ý nghĩa | Bẫy thường gặp |
|---|---|---|
| version | Phiên bản SARIF, ví dụ 2.1.0 | Nhầm với phiên bản Semgrep/CodeQL |
| $schema | URI tham chiếu schema JSON, thường tùy chọn | Có URI không có nghĩa tệp đã được kiểm chứng schema |
| runs | Các lần chạy/phân tích | Đếm tổng results mà không kiểm tra các run có cùng phạm vi không |
| tool.driver.name | Tên công cụ phát hiện | Tự gộp rule của hai công cụ chỉ vì ruleId giống |
| tool.driver.rules | Định nghĩa rule, mô tả, metadata | Rule description không phải bằng chứng runtime |
| results | Các phát hiện do run báo | Không tự đồng nghĩa với số lỗ hổng duy nhất |
| ruleId | ID rule mà kết quả viện dẫn | Cần liên kết với tool và rule definition |
| level | Mức thông báo của finding | Không phải severity CVSS hay mức ưu tiên triage phổ quát |
| message.text | Diễn giải từ công cụ | Có thể bị cắt gọn, thiếu ngữ cảnh hoặc chứa dữ liệu nhạy cảm |
| locations | Vị trí/điểm được gắn với kết quả | DAST có thể không có dòng mã |
| codeFlows | Các bước đường dữ liệu/sự kiện theo mô hình công cụ | Không phải lúc nào cũng có, không đồng nghĩa exploit thực |
| fingerprints | Dấu định danh do công cụ/chuỗi xử lý tạo | Không bảo đảm ổn định nếu cách tính thay đổi |
| properties | Metadata bổ sung của công cụ | Có thể là quy ước riêng, không phải schema severity chung |

### 2.2. Mức độ thông báo không bằng mức độ nghiêm trọng

SARIF 2.1.0 sử dụng các giá trị **level** như:

| level | Diễn giải giao diện thông thường | Điều không nên suy |
|---|---|---|
| error | Kết quả công cụ xem là lỗi cần lưu ý | Không nhất thiết là critical vulnerability |
| warning | Cảnh báo đáng review | Không nhất thiết là medium severity |
| note | Thông tin/lưu ý | Không chắc là không có rủi ro |
| none | Không có level thông báo thông thường | Không tự là false positive |

Các phân loại **Critical, High, Medium, Low**, độ tin cậy, CVSS và mức ưu tiên sửa **không phải một ánh xạ bắt buộc từ level**. Một số exporter hoặc nền tảng dùng các trường riêng trong properties, tags hoặc rule metadata để truyền security severity. Cần đọc tài liệu và phiên bản của hệ sinh thái nhận kết quả trước khi ánh xạ.

Đặc biệt, không ghi trong dashboard rằng **SARIF level=error → CRITICAL đã xác minh**. Một finding error có thể là lỗi chất lượng mã, warning có thể là vấn đề bảo mật nghiêm trọng. **Severity** phải dựa trên định nghĩa của công cụ, chính sách của tổ chức và tác động thực tế đã xác minh.

## 3. Một ví dụ SARIF tối giản nhưng có đủ ngữ cảnh

Giả sử trong bài lab Java/Spring, một quy tắc SAST nội bộ đánh dấu chỗ ghép dữ liệu không tin cậy vào câu SQL. Tệp SARIF minh họa:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "version": "1.0.0",
          "rules": [
            {
              "id": "lab.java.sql-concat",
              "shortDescription": {
                "text": "Review dynamic SQL construction"
              },
              "fullDescription": {
                "text": "Untrusted values may reach a SQL query string."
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
          "ruleId": "lab.java.sql-concat",
          "level": "warning",
          "message": {
            "text": "Review user-controlled input in SQL construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/ReportRepository.java"
                },
                "region": {
                  "startLine": 48,
                  "startColumn": 9
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

**Lưu ý:** ExampleSAST là công cụ **giả định của bài tập**, không phải báo cáo do Semgrep/CodeQL thực sự tạo; vị trí dòng là fixture. JSON này minh họa cấu trúc SARIF 2.1.0, không mang bằng chứng mã nguồn hay môi trường chạy thật.

### 3.1. Đọc ví dụ từng bước

1. **version** cho biết phiên bản **định dạng**; không phải bản của công cụ.
2. **runs[0].tool.driver.name** xác định nhà phát hiện của run: ExampleSAST.
3. **rules[0].id** định nghĩa **một quy tắc**; **results[0].ruleId** viện dẫn ID đó.
4. **level: warning** thể hiện mức thông báo; không có trường nào xác nhận severity nghiệp vụ.
5. **message.text** mô tả **giả thuyết** về dữ liệu không tin cậy.
6. **locations[0].physicalLocation.artifactLocation.uri** trỏ tới **file trong repo**.
7. **region.startLine=48** và **startColumn=9** là tọa độ trong source của bản phân tích.
8. Chưa có **codeFlows**: không thể suy SARIF đã chứng minh nguồn HTTP nối tới sink.
9. Chưa có fingerprint/baseline: không thể dựa vào ví dụ để đối chiếu ổn định giữa các lần chạy.

**Không nên tạo finding “SQL injection đã được khai thác” chỉ từ JSON trên.** Reviewer còn phải kiểm tra dữ liệu có do user điều khiển không, câu truy vấn có dùng prepared statement/binding không, code có reachable không và có các biện pháp kiểm soát khác không.

### 3.2. Quy tắc về đường dẫn và dòng mã

Trong SARIF, **artifactLocation.uri** thường là URI tương đối với repo/workspace hoặc URI được định nghĩa bằng **uriBaseId**. **region.startLine** là số dòng bắt đầu từ 1. Khi ingest:

- Gắn finding với đúng **repository và commit/revision**.
- Chuẩn hóa dấu phân tách đường dẫn và thư mục gốc của scanner.
- Không tự sửa URI thành path tuyệt đối của máy CI trên artifact công khai.
- Không mặc định source path trong một container khớp với root của giao diện code scanning.
- Khi dùng **uriBaseId**, cần giữ ánh xạ URI base theo ngữ cảnh run.
- Nếu file đã được di chuyển/đổi tên, phải dựa trên commit và thông tin baseline; không lấy path mới rồi suy vị trí cũ là cùng finding.

Nếu một cảnh báo không có physical location (ví dụ chỉ biết endpoint HTTP), không nên **bịa dòng mã** để bắt buộc công cụ hiển thị một annotation.

## 4. Đọc đường dữ liệu và bằng chứng mở rộng trong SARIF

### 4.1. Một kết quả có thể có codeFlows

Giả sử CodeQL hoặc một engine phân tích luồng dữ liệu nhận biết request parameter đi qua service rồi tới nơi ghép truy vấn. Một đoạn result SARIF **rút gọn** có thể có:

~~~json
{
  "ruleId": "lab.java.sql-concat",
  "level": "warning",
  "message": {
    "text": "Potential user-controlled value reaches SQL construction."
  },
  "locations": [
    {
      "physicalLocation": {
        "artifactLocation": {
          "uri": "src/main/java/example/ReportRepository.java"
        },
        "region": {
          "startLine": 48
        }
      }
    }
  ],
  "codeFlows": [
    {
      "threadFlows": [
        {
          "locations": [
            {
              "location": {
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/example/ReportController.java"
                  },
                  "region": {
                    "startLine": 22
                  }
                }
              }
            },
            {
              "location": {
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/example/ReportRepository.java"
                  },
                  "region": {
                    "startLine": 48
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
~~~

Đây là **một result fragment**, không phải file SARIF hoàn chỉnh; muốn tạo file hợp lệ phải đặt nó trong runs[].results của cấu trúc phù hợp. Những vị trí và rule đều là **fixture minh họa**.

### 4.2. Phân biệt primary location với các bước của flow

- **Primary location:** Vị trí chính của finding, thường là sink hoặc dòng code mà người sửa nên xem.
- **Code flow:** Một hay nhiều đường mà công cụ mô hình hóa, ví dụ giá trị từ source HTTP qua helper tới sink.
- **Related locations:** Vị trí liên quan, ví dụ định nghĩa cấu hình, dòng gọi hàm hoặc điều kiện kiểm tra.
- **Logical locations:** Định danh logic của hàm, symbol, cấu phần hoặc phạm vi khi phù hợp.

Đừng giả định thứ tự codeFlow tự động tương ứng với toàn bộ trình tự thực thi ở runtime; SAST mô hình hóa **đường đi khả dĩ theo giả định của engine**. Khi đọc một flow hãy hỏi:

1. Source có thật sự do client hoặc một actor kém tin cậy kiểm soát không?
2. Luồng propagation có đi đúng qua các nhánh điều kiện khi service chạy không?
3. Có guard hoặc sanitizer đúng ngữ cảnh mà công cụ chưa mô hình không?
4. Sink có thật sự thực hiện hành động nguy hiểm theo loại dữ liệu đó không?
5. Endpoint có được triển khai và principal có quyền gọi tới nhánh code không?
6. Có bằng chứng integration/DAST nào xác nhận hoặc bác bỏ một giả thuyết cụ thể không?

Ví dụ một chuỗi được chuyển thành tham số của **prepared statement** khác với việc ghép trực tiếp chuỗi vào SQL. Nếu rule chỉ nhìn cú pháp ghép chuỗi mà không biết cách tạo truy vấn cuối, chưa thể kết luận SQL injection thực tế.

### 4.3. Fingerprint và baseline

SARIF cho phép metadata như **fingerprints**, **partialFingerprints**, **baselineState**, **suppressions**. Những trường này phục vụ nhận diện/baseline/trình bày khi exporter và consumer có hỗ trợ; không được coi chúng là chứng cứ về mức ảnh hưởng.

| Thành phần | Mục đích | Thận trọng |
|---|---|---|
| fingerprints | Dấu định danh do producer tạo | Cách tính không do mọi công cụ thống nhất |
| partialFingerprints | Các dấu một phần, thường dựa vào location/context | Có thể thay khi đổi tên file, code, rule hoặc thuật toán |
| baselineState | Trạng thái so với baseline như new, unchanged, updated, absent | Cần biết baseline là commit/run nào, không suy tool tự so đúng |
| suppressions | Thông tin chấp nhận/bỏ qua kết quả có thể được biểu diễn | Không tự đồng nghĩa finding đã hết nguy cơ |
| fixes | Gợi ý sửa tự động khi công cụ cung cấp | Không áp dụng tự động nếu chưa review hiệu ứng |
| properties | Metadata mở rộng của producer | Không biến mọi property thành trường tiêu chuẩn phổ quát |

**BaselineState=absent** có thể có ý nghĩa trong luồng baseline của một producer, nhưng không phải cứ thiếu một finding ở scan mới là đã được sửa. Nó cũng có thể biến mất do thay đổi rule, scope, path, cấu hình phân tích hoặc lỗi công cụ. Cần phân biệt **fixed**, **not observed** và **out of coverage** trong trạng thái nội bộ.

### 4.4. Metadata không thuộc chuẩn cố định

Nhiều nền tảng cần thêm thông tin:

~~~text
repository, branch, commit SHA, scan started/completed at,
environment (dev/staging/prod), module, service, owner,
tool version, rule-pack version, profile/config,
triage status, severity rationale, proof, fix reference, deadline
~~~

Một số có thể được biểu diễn trong SARIF bằng trường có ý nghĩa tương ứng hoặc **properties**; số khác nên nằm trong **manifest/record quản trị ngoài SARIF**.

Không tự nhét credential, HTTP body chứa dữ liệu riêng hoặc kết quả DAST chưa được che vào properties. Quan trọng hơn, **thêm metadata riêng không bảo đảm consumer hiển thị hoặc lưu chúng**. Cần thử một file đại diện qua hệ thống nhận.

## 5. Xuất SARIF từ Semgrep và CodeQL khi phiên bản hỗ trợ

### 5.1. Với Semgrep

Semgrep có các chế độ xuất kết quả, trong đó các phiên bản hỗ trợ có thể xuất **SARIF**. Ví dụ minh họa một lệnh scan trong repo kiểm thử:

~~~bash
# Tham số và hành vi exit code cần kiểm tra theo Semgrep CLI đã cài.
semgrep scan --config p/security --sarif \
  --output semgrep.sarif .
~~~

Không mặc định mọi edition/CLI version có cùng tham số, rule registry, license hoặc khả năng trả đường dataflow. Cần xem **help của phiên bản được pin trong CI**, test lệnh trên fixture, rồi kiểm tra file tạo ra:

- Tệp thực sự là JSON với version SARIF được consumer chấp nhận.
- Tên tool.driver là Semgrep hoặc thông tin producer tương đương đúng thực tế.
- Rule ID và mô tả khớp bộ rule đã dùng.
- Vị trí mã được map tới **repo root** và commit của bản scan.
- Nếu rule là taint mode, codeFlows/trace chỉ được giữ khi exporter có cung cấp; **không tự dựng**.
- Severity, confidence và các tags vẫn được bảo toàn ở trường nguồn hoặc mapping có tài liệu.

Một cảnh báo Semgrep chỉ khớp pattern **không tự là lỗ hổng đã được xác minh**. Ví dụ quy tắc tìm ProcessBuilder dùng sh -c có thể báo đúng sự hiện diện của shell, nhưng cần biết input có nguồn user không và kiểm soát thực tế ra sao.

### 5.2. Với CodeQL

CodeQL có cơ chế xuất kết quả phân tích sang SARIF. Ví dụ cú pháp mang tính hướng dẫn:

~~~bash
# Chuẩn bị CodeQL database và query suite theo dự án.
# Tên format/suite phải được xác nhận theo CodeQL CLI đã pin.
codeql database analyze codeql-db codeql/java-queries \
  --format=sarifv2.1.0 \
  --output=codeql.sarif
~~~

Trong thực tế, **database, query pack/suite, code scanning category, ngôn ngữ và bản CodeQL CLI** phải khớp với repo. Một số môi trường sử dụng format alias như sarif-latest hoặc action tích hợp thay vì lệnh CLI trực tiếp. Đừng trộn tệp xuất của các **lần phân tích không cùng revision** mà không lưu nguồn gốc.

Khi đọc SARIF từ CodeQL cần chú ý:

- Đường **source-to-sink** có thể xuất dưới codeFlows khi query hỗ trợ.
- Rule help, tag, severity metadata và thông tin precision phụ thuộc rule/query pack.
- Có thể có nhiều kết quả cùng rule tại các source/sink khác nhau; không gộp chỉ theo ruleId.
- Sự vắng mặt của finding không chứng minh code an toàn nếu database build không đầy đủ, ngôn ngữ chưa được phân tích hoặc suite thiếu query phù hợp.
- Không tự suy runtime reachability, quyền tài khoản hoặc khả năng khai thác chỉ từ truy vấn tĩnh.

### 5.3. Lưu raw output song song

Mỗi lần scan nên giữ **raw result** (theo quyền truy cập/retention được phê duyệt), tệp SARIF xuất chính thức, scan metadata và log công cụ đã che thông tin nhạy cảm.

Ví dụ bố cục artifact **khái niệm**:

~~~text
security-report-package/
  scan-manifest.json
  semgrep.sarif
  codeql.sarif
  zap-native-report.json
  normalized-findings.json
  validation-summary.json
~~~

Không bắt buộc có tất cả các tệp; ví dụ chỉ mô tả một **gói kết quả có truy vết nguồn**. Đặc biệt không tự đổi tên báo cáo JSON của ZAP thành .sarif.

## 6. ZAP và DAST: chuyển đổi chỉ khi có hỗ trợ thực sự

### 6.1. Vì sao kết quả DAST khó biểu diễn giống SAST?

SAST thường có:

~~~text
Rule: insecure-command-construction
Location: src/main/java/.../Service.java:52
Flow: request field -> helper -> shell sink
Commit: <source revision>
~~~

Một finding DAST thường có:

~~~text
Tool: OWASP ZAP
Alert: possible missing security header
HTTP: GET https://app-staging.example.test/api/catalog
Evidence: response headers/body
Identity: ANON or test account
Environment: staging, deployment revision
~~~

DAST có thể không biết file source hoặc dòng lỗi. Một cảnh báo thiếu header có thể do **ingress/gateway** hoặc CDN chứ không nằm trong mã Java. Nếu converter gán mọi alert vào file Controller.java ở dòng bất kỳ để vượt qua yêu cầu của một nền tảng code scanning, kết quả sẽ **gây hiểu nhầm và khó sửa**.

### 6.2. Quy trình quyết định có chuyển DAST sang SARIF

1. **Kiểm tra phiên bản và exporter** của ZAP hoặc integration đang dùng: có xuất SARIF được kiểm chứng không, hay chỉ có JSON/XML/HTML?
2. Nếu dùng converter của tổ chức/bên thứ ba, **đọc hợp đồng mapping**, schema, cách lưu URL/evidence, risk/confidence và quy trình cập nhật.
3. Chạy thử với **alert fixture không chứa thông tin nhạy cảm**, dùng consumer để xác minh phần dữ liệu thực sự được nhập.
4. Với alert không có code location, biểu diễn dưới dạng **logical location hoặc thuộc tính được hỗ trợ**, nếu consumer chấp nhận; nếu không, giữ trong báo cáo DAST gốc.
5. Không đổi DAST risk/confidence thành SARIF level hoặc security severity bằng công thức không được phê duyệt.
6. Không bỏ qua HTTP method, host, route, identity, response evidence, giới hạn thử nghiệm và trạng thái xác minh.
7. Đặt **nguồn producer rõ ràng**, tránh consumer tưởng một DAST alert là kết quả CodeQL.

**Lựa chọn tốt có thể là không chuyển**. Một dashboard riêng cho DAST, được nối tới SAST finding bằng link/correlation ID có thể giữ thông tin tốt hơn một bản chuyển đổi thiếu HTTP evidence.

### 6.3. Bản ghi DAST trung gian, không giả mạo SARIF

Ví dụ minh họa một finding DAST chưa xác minh:

~~~json
{
  "sourceTool": "OWASP ZAP",
  "sourceFormat": "native-json",
  "scannerAlertId": "EXAMPLE-ALERT-01",
  "title": "Potential security header issue",
  "url": "https://app-staging.example.test/public/catalog",
  "method": "GET",
  "environment": "staging",
  "actor": "ANON",
  "sourceRisk": "source-reported-risk",
  "sourceConfidence": "source-reported-confidence",
  "verificationStatus": "NEEDS_REVIEW",
  "evidenceRef": "redacted-test-trace-01",
  "codeLocation": null
}
~~~

Đây là **schema nội bộ minh họa**, không phải SARIF và không phải báo cáo ZAP thật. Nó thể hiện vì sao cần giữ **URL, method, môi trường, identity và evidence reference** thay vì bịa source location.

Nếu có converter tạo SARIF có logical location, phải test consumer thực tế: một số hệ thống code scanning chủ yếu hiển thị alert theo **physical code location** và có thể không nhận/hiển thị finding chỉ có URL logic.

### 6.4. DAST không xác minh mọi cảnh báo SAST

Một finding SAST có thể báo command injection trong đường code chưa chạy ở staging; ZAP không tìm thấy hiệu ứng không tự khiến finding trở thành false positive. Ngược lại, một ZAP alert về header thiếu có thể xảy ra ở gateway ngay cả khi mã nguồn Spring đã cấu hình đúng header tại backend.

SAST và DAST nên được **correlate theo giả thuyết và bằng chứng**, không đơn giản deduplicate mọi alert có cùng tên CWE. Một kết quả SAST và một kết quả DAST có thể cùng mô tả một lỗi nhưng vẫn là **hai nguồn evidence độc lập** cần bảo toàn.

## 7. Thiết kế mô hình finding chuẩn hóa mà không làm mất nguồn

### 7.1. Tách thông tin nguồn với kết luận của tổ chức

Khi nhận từ nhiều tool, nên phân biệt:

**Lớp producer/source:**

- Tool, phiên bản, ruleId gốc, level/severity gốc, confidence gốc nếu có.
- File và vị trí nguồn, codeFlows hay HTTP method/URL khi công cụ cung cấp.
- Scan configuration, query pack/rule version, repository/commit hoặc environment.
- Raw report reference, invocation result và tình trạng hoàn thành scan.

**Lớp triage/canonical:**

- ID nội bộ, nhóm finding và người chịu trách nhiệm.
- Trạng thái: chưa xem, đang xác minh, xác nhận cần sửa, false positive, rủi ro chấp nhận, đã sửa, chưa đủ bằng chứng.
- Lý do severity/priority và tác động hệ thống được đánh giá.
- Chính sách suppression/waiver, thời hạn, chủ phê duyệt.
- Link tới bản sửa, PR, test hồi quy, việc kiểm chứng lại.

**Không nên ghi đè nhãn nguồn**. Ví dụ nếu ZAP dùng một nhãn risk và CodeQL dùng một property security severity khác, hãy lưu cả hai ở trường gốc tương ứng. Nhãn ưu tiên chung chỉ có nghĩa sau khi áp một **mapping được định nghĩa và version hóa**.

### 7.2. Bảng mapping gợi ý

| Khái niệm chung | SARIF/SAST | DAST/ZAP native | Trường nội bộ |
|---|---|---|---|
| Nguồn | runs.tool.driver.name | Scanner name/version | source.tool, source.version |
| Rule | results.ruleId | Alert/plugin ID | source.ruleId |
| Tên phát hiện | rules[].shortDescription, message | Alert name | title |
| Mức thông báo | results.level | Không nhất thiết tương đương | source.level |
| Độ nghiêm trọng nguồn | tool-specific rule properties | Risk gốc | source.severity |
| Độ tin cậy nguồn | tool-specific precision/confidence | Confidence gốc | source.confidence |
| Vị trí mã | physicalLocation, region | Thường không có | source.codeLocation |
| Luồng dữ liệu | codeFlows khi có | HTTP evidence, không mặc định là codeflow | source.flowRef |
| Endpoint runtime | Có thể không có | URL, method, parameter | source.http |
| Danh tính/phiên | Thường không có | Test principal/session | context.actor |
| Phiên bản | commit, query config, run metadata | Deployment revision, environment | context.revision |
| Trạng thái xác minh | Không suy từ level | Không suy từ risk | triage.status |
| Quyết định release | Không thuộc SARIF chuẩn | Không thuộc ZAP alert | policy.gateDecision |

Đây là mô hình **đề xuất cho ứng dụng nội bộ**, không phải các trường bắt buộc của SARIF. Một file SARIF có thể thiếu nhiều trường; khi ingest phải để **unknown/not supplied**, không tự tạo giá trị như “confidence=high” hay “verified=true” chỉ vì producer không cung cấp.

### 7.3. Ví dụ finding canonical có tham chiếu SARIF

~~~json
{
  "findingId": "FND-EXAMPLE-001",
  "source": {
    "tool": "ExampleSAST",
    "version": "1.0.0",
    "format": "SARIF 2.1.0",
    "ruleId": "lab.java.sql-concat",
    "level": "warning",
    "rawReportRef": "artifact://scan-001/example.sarif"
  },
  "context": {
    "repository": "example/reports-api",
    "revision": "EXAMPLE-COMMIT",
    "location": {
      "uri": "src/main/java/example/ReportRepository.java",
      "startLine": 48
    },
    "environment": null
  },
  "triage": {
    "status": "NEEDS_REVIEW",
    "confirmedImpact": null,
    "priority": null,
    "owner": "team-reports",
    "evidenceRefs": []
  }
}
~~~

Đây là **JSON canonical minh họa**, không phải SARIF. Trong hệ thống thật, một URI kiểu artifact:// chỉ có ý nghĩa nếu kho artifact nội bộ định nghĩa và phân quyền cho nó; không coi placeholder trên là liên kết tải được.

### 7.4. Lựa chọn trường bắt buộc theo loại nguồn

Với SAST, một finding thiếu source revision, rule hoặc file location có thể không dùng được cho annotation chính xác; nên gắn cờ **INCOMPLETE_SOURCE_CONTEXT**. Nhưng một kết quả lint chỉ có logical location vẫn có thể là bản ghi hữu ích nếu hệ thống nhận hỗ trợ.

Với DAST, một finding thiếu HTTP method, host/origin, account/role hoặc thời điểm có thể rất khó xác minh. Đừng dùng source code location giả để che đi việc thiếu bối cảnh runtime.

**Trường không có dữ liệu phải được biểu diễn là null/unknown hoặc omitted theo schema**, không nên điền các giá trị phỏng đoán.

## 8. Nhận diện trùng lặp, liên kết và baseline

### 8.1. “Hai alert” có thể là một lỗi hoặc hai lỗi

Xét các trường hợp:

| A | B | Có nên gộp? | Lý do |
|---|---|---|---|
| Cùng tool/rule, file, sink, source flow trong cùng revision | Bản scan lặp với cùng config | Có thể duplicate theo scan identity | Tránh đếm đôi |
| Cùng rule, cùng file nhưng source A khác source B | Hai luồng dữ liệu riêng | Không tự gộp | Có thể cần sửa hai đường độc lập |
| Cùng rule và một dòng, một alert thuộc branch khác | Bản commit khác | Chỉ liên kết bằng baseline | Dòng/cấu trúc đã thay đổi |
| Semgrep báo rule injection | CodeQL báo cùng source→sink | Có thể cùng root cause, **liên kết** | Giữ cả hai bằng chứng |
| CodeQL báo path nguy hiểm | ZAP thấy lỗi runtime cùng API | Có thể là một issue đã được hỗ trợ thêm evidence | Không xóa dữ liệu của hai công cụ |
| ZAP thấy header thiếu ở hai route | Cùng gateway config | Có thể cùng root cause | Cần xác minh các route đi qua gateway đó |
| Hai DAST alerts cùng URL nhưng khác method/user | Khác quyền/ngữ cảnh | Không tự gộp | Có thể tác động khác |
| Rule ID đổi sau cập nhật rule pack | Finding tương tự | Có thể cần migration mapping | Không mặc định tìm thấy lỗi mới |

**Cùng CWE không đủ** để kết luận duplicate. CWE mô tả lớp lỗi rộng, không phải danh tính của instance.

### 8.2. Xây identity ổn định cho SAST

Một khóa ứng viên cho nhận diện finding giữa scan:

~~~text
source_tool
+ normalized_rule_id / rule_semantics_version
+ repository_identity
+ stable_location_or_fingerprint
+ sink_or_flow_identity_when_available
~~~

**Không nên** sử dụng mỗi path + line làm khóa duy nhất. Chỉ cần thêm vài dòng đầu file là số dòng thay đổi; cũng có thể có hai finding khác nhau cùng dòng. Các fingerprints do exporter cung cấp có thể hữu ích nhưng phải đánh giá **độ ổn định qua các phép refactor nhỏ**.

Khi dùng fingerprint nội bộ, chỉ nên hash **giá trị chuẩn hóa, không chứa secret**, ví dụ rule identity và ngữ cảnh cấu trúc đã rút gọn. Không hash một bearer token rồi tự coi nó không còn nhạy cảm: hash của secret ngắn/có thể đoán vẫn có rủi ro và không cần thiết cho finding identity.

### 8.3. Không tạo fingerprint chỉ từ severity

Severity có thể thay đổi sau khi triage hoặc cập nhật rule metadata. Nếu severity nằm trong fingerprint, một finding bị nâng từ medium lên high sẽ bị coi là **finding mới** dù vị trí và root cause không đổi. Tương tự, thời điểm scan và tên branch thường không phù hợp là thành phần cốt lõi của danh tính issue xuyên các lần chạy.

Mặt khác, thiếu branch/commit trong **ngữ cảnh scan** lại làm việc theo dõi thay đổi không đáng tin. Hãy tách **identity của issue** khỏi **identity của một lần quan sát**.

### 8.4. Phân biệt deduplication với correlation

**Deduplication:** nhiều bản ghi được xác định là **cùng một observation/instance** do scan trùng hoặc pipeline lặp. Có thể giảm việc tính đếm, nhưng vẫn cần giữ nguồn và lịch sử nếu phục vụ kiểm toán.

**Correlation:** nhiều alerts **có liên quan** về nguyên nhân, cùng endpoint, cùng code path hoặc cùng security control. Chúng có thể khác loại bằng chứng; nên link theo correlationGroup/issueRef chứ không xóa đi một nguồn.

Ví dụ SAST cho thấy dữ liệu request vào command string; DAST trong lab có bằng chứng shell diễn giải marker. Hai nguồn cùng hỗ trợ một issue, nhưng một bản ghi giữ **code flow** và bản kia giữ **HTTP + môi trường + principal + runtime evidence**.

### 8.5. Baseline phải có phạm vi cố định

Một baseline có ý nghĩa khi so các lần chạy mà:

- Cùng repo/module và loại phân tích tương thích.
- Có mốc commit hoặc reference branch rõ ràng.
- Công cụ, rule pack, path inclusion/exclusion và framework model được ghi lại.
- Scanner thực sự hoàn tất và quét đủ các thành phần mong đợi.
- Không nhầm kết quả production DAST với một branch code chưa deploy.

Nếu thay đổi rule pack, thêm ngôn ngữ hoặc mở rộng đường dẫn scan, số lượng finding mới có thể tăng dù code không phát sinh lỗi mới. Cần hiển thị **scope/rule change** cạnh số liệu baseline.

### 8.6. Những trạng thái nên dùng cho lần quan sát

| Trạng thái nội bộ | Ý nghĩa có thể kiểm chứng |
|---|---|
| FIRST_SEEN | Lần đầu phát hiện theo identity và scope đã định nghĩa |
| OBSERVED_AGAIN | Có bằng chứng cùng finding trong scan mới |
| CHANGED | Finding thay đổi location/flow/context cần review |
| NOT_OBSERVED | Không thấy trong scan hiện tại nhưng chưa xác nhận đã sửa |
| FIXED_VERIFIED | Đã có bản sửa và test/scan hồi quy phù hợp xác minh |
| OUT_OF_COVERAGE | Khu vực/rule bị loại hoặc scanner không quét được |
| NEEDS_CORRELATION_REVIEW | Có kết quả giống nhau nhưng chưa đủ chắc để gộp |

Đây là **trạng thái của hệ thống quản trị**, không phải một danh sách enum tiêu chuẩn SARIF. Nếu có baselineState gốc, giữ nguyên trong dữ liệu source và ánh xạ có tài liệu riêng.

## 9. Triage: từ cảnh báo nguồn tới quyết định xử lý

### 9.1. Quy trình chứng cứ cho một finding

~~~mermaid
flowchart TD
    A[Exporter tạo SARIF / báo cáo gốc] --> B[Kiểm tra cấu trúc, version, run status]
    B --> C[Chuẩn hóa tool, rule, location, context]
    C --> D[Dedup quan sát + correlate bằng chứng]
    D --> E[Review source, flow, runtime, quyền, dữ liệu]
    E --> F{Đã đủ bằng chứng?}
    F -->|Có lỗi thật| G[CONFIRMED, owner và kế hoạch sửa]
    F -->|Có chứng cứ phủ định phù hợp| H[FALSE_POSITIVE có lý do]
    F -->|Chưa đủ| I[NEEDS_REVIEW / INCONCLUSIVE]
    G --> J[Fix, PR, test hồi quy]
    J --> K[Re-scan + xác minh bản deploy]
~~~

Không được dùng việc xuất SARIF thành công làm bước xác minh lỗ hổng. **Tệp có cấu trúc hợp lệ** chỉ chứng minh dữ liệu có thể được đọc theo schema đã kiểm tra, không chứng minh cảnh báo đúng về bảo mật.

### 9.2. Phân biệt các chiều của mức độ đánh giá

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| Tool level | Công cụ gắn nhãn thông báo nào? | warning |
| Tool severity/risk | Nhà sản xuất đánh giá mức nào? | Một nhãn riêng của scanner |
| Confidence/precision | Bằng chứng mô hình có đáng tin cậy không? | Taint flow rõ nhưng chưa có runtime |
| Reachability | Đường code/endpoint có thể đến được không? | Feature flag đang tắt ở staging |
| Exposure | Ai có thể gửi input/gọi endpoint? | ANON, MEMBER hoặc chỉ internal |
| Impact | Nếu điều kiện đúng, ảnh hưởng dữ liệu/tính toàn vẹn là gì? | Có thể rò báo cáo thử |
| Triage status | Nhóm đã xác minh ở mức nào? | NEEDS_REVIEW, CONFIRMED |
| Remediation priority | Khi nào cần sửa theo policy? | P1/P2 do nhóm quyết định |

Không gộp confidence và severity: một rule **high confidence, low impact** khác với finding **low confidence, potentially high impact**. Cả hai có thể cần review nhưng theo thứ tự khác.

### 9.3. False positive cần bằng chứng phù hợp với lời khẳng định

Ví dụ Semgrep tìm **ProcessBuilder**:

- Nếu rule chỉ tuyên bố “có lời gọi shell cần review”, việc có ProcessBuilder đúng là rule đã bắt đúng mẫu.
- Nếu finding khẳng định user input được shell diễn giải, cần xem code/flow có thật như vậy không.
- Nếu input là enum được server map vào một danh sách lệnh cố định và không có đường điều khiển khác, có thể đóng false positive cho giả thuyết injection **sau khi xác minh**.
- Nếu DAST không tái hiện vì token hết hạn hoặc endpoint không deploy, kết quả là **inconclusive/blocked**, không tự là false positive.

**Không chỉ dựa vào một payload thử thất bại** để khẳng định source-to-sink đã an toàn. Với DAST, HTTP 403 có thể do CSRF/WAF trước logic được kiểm thử; cần biết tầng nào từ chối.

### 9.4. Mẫu trạng thái triage và suppression

| Trạng thái | Khi sử dụng | Yêu cầu |
|---|---|---|
| NEW | Vừa được công cụ đưa vào | Chưa khẳng định lỗ hổng |
| NEEDS_REVIEW | Thiếu nguồn, flow, runtime hoặc owner | Ghi điều cần xác minh |
| CONFIRMED | Đủ bằng chứng lỗi theo policy | Nêu impact, scope, mức ưu tiên |
| FALSE_POSITIVE | Có bằng chứng giả thuyết scanner không đúng | Lý do, nguồn, reviewer |
| ACCEPTED_RISK | Lỗi có thể tồn tại nhưng được chấp nhận có thời hạn | Phê duyệt, expiry, compensating controls |
| FIX_IN_PROGRESS | Có owner/PR | Mốc sửa và test |
| FIXED_VERIFIED | Bản sửa và kiểm tra hồi quy đã đạt | Commit/deploy/scan evidence |
| BLOCKED | Không thể xác minh do quyền/môi trường | Không tính như PASS |

SARIF có thể biểu diễn suppression trong một số workflow, nhưng **suppression không có nghĩa finding biến mất**. Hệ thống quản trị nên lưu **ai chấp thuận, lý do, scope và ngày hết hạn** theo policy riêng; không tự động xóa bản ghi khỏi lịch sử kiểm toán.

### 9.5. Đừng nhầm “tắt rule” với “sửa lỗi”

Nếu một rule ồn, có thể cần:

- Nâng chất lượng rule, sửa source/sink/sanitizer model.
- Giảm phạm vi theo đường mã thực tế.
- Điều chỉnh severity theo ngữ nghĩa, có quy trình review.
- Ghi ngoại lệ cụ thể tại vị trí có căn cứ.

Không tắt toàn bộ rule hoặc loại repository khỏi scan chỉ để số finding giảm. Khi rule/scope thay đổi, số liệu cần gắn nhãn **coverage changed** để tránh báo thành tích sửa lỗi giả.

## 10. Kiểm tra SARIF có đọc được, đúng schema và đủ dữ liệu không?

### 10.1. Ba tầng kiểm tra riêng biệt

**Tầng A — JSON syntax**

Tệp parse được dưới dạng JSON hợp lệ. Điều này chưa nói gì về SARIF schema.

**Tầng B — SARIF schema / phiên bản**

Tệp có các cấu trúc và kiểu dữ liệu phù hợp với **SARIF 2.1.0** theo schema được chọn. Khi consumer chỉ nhận một tập con hoặc có quy định riêng, tệp đúng schema vẫn có thể bị từ chối vì chính sách ingest.

**Tầng C — Semantic/completeness check**

Đảm bảo tool, rule, location, commit, dữ liệu flow và các phần cần cho nghiệp vụ đều có ý nghĩa. Một file SARIF trống results hoặc một bản scan thất bại nhưng vẫn tạo file JSON hoàn chỉnh **không chứng minh không có lỗ hổng**.

| Kiểm tra | Ví dụ điều kiện | Khi lỗi |
|---|---|---|
| Parse JSON | Tệp là JSON hợp lệ | Không ingest, ghi FORMAT_ERROR |
| Version | version được hỗ trợ | Từ chối hoặc dùng converter có kiểm chứng |
| Runs | runs là mảng, có tool.driver | Không suy “scan thành công” |
| Results | Là mảng theo schema khi được khai báo | Phân biệt không có finding với scan thiếu dữ liệu |
| Rule identity | ruleId xác định được rule phù hợp | Gắn cờ thiếu metadata hoặc lỗi exporter |
| Location | URI, line và root đúng revision | Không tạo annotation giả |
| Source provenance | Commit, tool/config version được lưu | Gắn cờ INCOMPLETE_SCAN_CONTEXT |
| Sensitive data | Không có token/PII/raw HTTP body nguy hiểm | Chặn công bố, kiểm tra lại artifact |
| Consumer compatibility | Nền tảng nhận và hiển thị các alert test | Không tuyên bố “đã tích hợp” khi upload bị bỏ qua |

### 10.2. Một phép kiểm tra cấu trúc nhanh bằng jq

Ví dụ trong môi trường đã cài jq:

~~~bash
# Chỉ kiểm tra một số thuộc tính; KHÔNG thay thế JSON Schema validation.
jq -e '
  .version == "2.1.0"
  and (.runs | type == "array")
  and all(.runs[]; .tool.driver.name | type == "string")
' semgrep.sarif
~~~

Lệnh trên chỉ đánh giá một **tập điều kiện đơn giản**; nó có thể trả thành công dù file không đáp ứng SARIF schema đầy đủ hoặc không có result. Khi kết nối với một consumer, nên dùng **JSON Schema validator** theo bản schema SARIF được pin và thử một file fixture có result, location và flow.

Một lệnh đọc danh sách alert để điều tra:

~~~bash
# In tool, rule, level, file và message; tránh in raw code snippets có secret.
jq -r '
  .runs[]
  | .tool.driver.name as $tool
  | (.results // [])[]
  | [
      $tool,
      (.ruleId // "unknown-rule"),
      (.level // "unspecified"),
      (.locations[0].physicalLocation.artifactLocation.uri // "no-file"),
      (.message.text // "")
    ]
  | @tsv
' semgrep.sarif
~~~

**Thận trọng:** Message có thể chứa dữ liệu nguồn/đầu vào nhạy cảm. Dùng lệnh với fixture hoặc môi trường log hạn chế quyền; không đẩy stdout đầy đủ vào public CI log. Một tool trả exit code không-zero có thể vì phát hiện alert hoặc vì lỗi scan tùy tham số; phải tách **scan failure** với **policy gate failure** theo hợp đồng của từng công cụ.

### 10.3. Kiểm tra ruleId và vị trí bằng logic nội bộ

~~~text
For each run:
  assert tool.driver.name is known or explicitly registered
  record tool version and scan configuration
  for each result:
    identify ruleId and rule definition if available
    record primary location and code flow without inventing missing data
    normalize path relative to the correct repository revision
    preserve source level/severity/confidence without forced conversion
    attach original finding provenance
    classify missing context as NEEDS_REVIEW
~~~

Đây là **pseudocode vận hành**, không phải phần của schema SARIF hay một chương trình hoàn chỉnh.

### 10.4. “0 results” cần kiểm tra gì?

Một file có mảng results rỗng có thể do:

- Mã không vi phạm rule nào trong phạm vi quét.
- Rule pack không được nạp hoặc toàn bộ thư mục bị exclude.
- Database CodeQL bị thiếu source/generated code hoặc build không đầy đủ.
- Pipeline chỉ quét một ngôn ngữ nhưng repo có nhiều ngôn ngữ.
- Quét branch/commit khác bản deploy hoặc khác PR.
- Lỗi trình export/converter đã bỏ kết quả.
- Scan không hoàn tất nhưng vẫn có file output.

Do đó báo cáo nên có **scan completed, analyzed scope, rule count, file count, tool exit result và ingestion status**, không chỉ một con số “0 alerts”.

### 10.5. Trạng thái của run không phải trạng thái của từng finding

Thông tin run/invocation (nếu exporter cung cấp) có thể mô tả tool được gọi và thành công kỹ thuật hay không. Một result có thể mô tả một cảnh báo, còn triage nội bộ có thể nói false positive. Đừng viết logic:

~~~text
SARIF file exists       => PASS
results.length == 0     => secure
result.level == error   => confirmed critical
scanner exit code != 0  => vulnerability detected
~~~

Tất cả các suy luận đó đều **không đủ điều kiện**. Cần xem hợp đồng chạy của producer, scope, rule, error status và policy cụ thể.

## 11. Bảo mật artifact và dữ liệu trao đổi

### 11.1. Bản thân báo cáo có thể nhạy cảm

SARIF và báo cáo scan có thể chứa:

- Đường dẫn source, tên repository, tên function hoặc namespace nội bộ.
- Đoạn code hoặc ký tự gần vị trí lỗi, đôi khi gồm secret bị hardcode.
- Tham số request, URL với query chứa ticket/token nếu converter chép trực tiếp.
- Đường source-to-sink cung cấp thông tin hữu ích về bề mặt tấn công.
- Tên người dùng, tenant, hostname nội bộ, artifact URI tuyệt đối.
- Mô tả lỗ hổng chưa sửa và vị trí chính xác của nó.

**Không mặc định SARIF là tài liệu công khai.** Kể cả khi chỉ có vị trí mã, nó có thể làm lộ cấu trúc hệ thống. Công cụ nhập/kho artifact cần phân quyền và retention phù hợp.

### 11.2. Giảm thiểu dữ liệu nhạy cảm

| Nguy cơ | Biện pháp |
|---|---|
| Token/cookie trong HTTP trace | Không copy raw header; che/loại bỏ trước export |
| Secret trong code snippet | Không xuất snippet nguyên văn khi không cần; triage ở kho hạn chế |
| Đường tuyệt đối của CI worker | Chuẩn hóa URI theo repo root và chỉ giữ máy/path nội bộ khi cần |
| URL có token trong query | Chỉ lưu route template hoặc loại query nhạy cảm |
| Data DAST từ khách hàng thật | Dùng dữ liệu giả; khi lộ thật, dừng và xử lý theo quy trình |
| Fingerprint chứa secret | Hash chỉ metadata an toàn, không dùng raw credential |
| Public build artifact | Lưu artifact có kiểm soát quyền, retention và mã hóa phù hợp |
| Gửi báo cáo sang dịch vụ khác | Review phạm vi dữ liệu, quyền chia sẻ, vùng lưu trữ và cam kết bảo mật |

**Che dữ liệu trước khi upload** vào một consumer bên ngoài, không chỉ che ở dashboard sau khi upload. Cần kiểm tra cả file gốc, log chuyển đổi, exception message, artifact URL và thông báo lỗi từ API ingest.

### 11.3. Bằng chứng không được phép tự tái tạo bằng dữ liệu nhạy cảm

Khi cần xác minh một finding DAST về authentication/authorization, không trích xuất tài liệu riêng thật để đưa vào SARIF. Dùng account test, object fixture và một tóm tắt bằng chứng không nhạy cảm:

~~~text
Finding: MEMBER_B read a synthetic object owned by MEMBER_A
Route: GET /api/reports/{id}
Environment: isolated staging
Evidence reference: secure-test-archive/TRACE-01
Direct body contents: omitted from shared SARIF
Verification state: confirmed in test environment
~~~

Lưu **evidence reference** chỉ khi kho tham chiếu có quyền truy cập và lifecycle phù hợp. Không ghi một đường link công khai tới toàn bộ request/response.

### 11.4. Truy xuất nguồn gốc và tính toàn vẹn

Đối với một gói báo cáo dùng trong release review, nên lưu:

1. Repository, commit SHA, scan source/scope.
2. Tool version, ruleset/query pack version, config hash nếu hợp lý.
3. Thời gian và môi trường chạy.
4. Trạng thái scan và số lượng file/rules thực sự được phân tích.
5. Raw report hash/checksum và identifier của lần ingest.
6. Mapping/converter version, nếu có.
7. Trạng thái triage và thay đổi sau scan, với người phê duyệt.
8. Chính sách giữ, xóa và truy cập artifact.

Checksum giúp phát hiện dữ liệu có bị thay đổi không nhưng **không chứng minh kết quả chính xác về bảo mật**. Một tệp bị lỗi logic vẫn có hash hợp lệ.

## 12. Tích hợp SARIF vào CI/CD mà không đánh đồng chất lượng và số lượng

### 12.1. Kiến trúc pipeline đề xuất

~~~mermaid
flowchart TD
    A[Pull request / commit] --> B[SAST: Semgrep và CodeQL]
    A --> C[DAST: ZAP trên staging có scope]
    B --> D[Raw output + SARIF nếu hỗ trợ]
    C --> E[Native DAST report + evidence]
    D --> F[Kiểm tra JSON, SARIF schema, run status]
    E --> G[Kiểm tra cấu trúc nguồn và quyền truy cập]
    F --> H[Normalize với provenance]
    G --> H
    H --> I[Dedup observation, correlate related findings]
    I --> J[Triage, owner, severity/priority]
    J --> K[CI gate theo policy]
    J --> L[Dashboard và artifact bảo mật]
    K --> M[Fix + test hồi quy + rescans]
~~~

Tách các pha làm ba điều quan trọng:

- Một **lỗi chạy scanner** không bị báo thành “phát hiện lỗ hổng” và một scanner tạo 0 results không tự báo PASS.
- Kết quả SAST có **source location** được giữ nguyên; DAST có **HTTP/runtime evidence** được giữ nguyên.
- Quyết định merge/release dùng **policy và triage**, không dựa trên phép cộng thô các alert từ nhiều nguồn.

### 12.2. Phân biệt scan gate và security gate

**Scan health gate:** Scanner đã thực thi và xuất tệp có thể đọc được, với phạm vi và rule set dự kiến. Nếu scanner lỗi hoặc database trống bất thường, không tự đóng pipeline với nhãn “secure”.

**Security policy gate:** Dựa trên finding mới/đã xác nhận, mức ưu tiên, phạm vi thay đổi và ngoại lệ được phê duyệt. Có thể yêu cầu review với finding chưa chắc chắn, thay vì đánh dấu tất cả high severity scanner như đã xác nhận.

Ví dụ chính sách:

| Trường hợp | Quyết định minh họa |
|---|---|
| SARIF không hợp lệ hoặc scan không hoàn tất | FAIL_SCAN, không có kết luận bảo mật |
| Result mới, cần review, impact chưa rõ | PENDING_TRIAGE; tùy policy có thể chặn merge |
| Finding đã xác nhận và vượt ngưỡng release | FAIL_SECURITY_GATE |
| Finding false positive có bằng chứng và owner | Suppression có phạm vi/thời hạn nếu policy cho phép |
| Finding đã sửa, test và scan hồi quy đạt | FIXED_VERIFIED |
| DAST không chạy được do auth hoặc environment | BLOCKED; không được tính PASS |
| Không có finding, scan coverage đạt yêu cầu | PASS_SCAN; vẫn không tuyên bố bảo đảm tuyệt đối |

### 12.3. Một workflow YAML khái niệm

~~~yaml
# Đây là mô hình pipeline, KHÔNG phải cú pháp đầy đủ của một CI runner.
workflow: security-findings
trigger: pull_request
stages:
  - name: prepare
    actions:
      - "Pin scanner versions and rule packs"
      - "Record repository/commit and scan scope"
  - name: sast
    actions:
      - "Run Semgrep; export SARIF when supported"
      - "Run CodeQL; export SARIF when supported"
      - "Preserve scan logs and errors separately from findings"
  - name: validate
    actions:
      - "Parse JSON and validate SARIF 2.1.0 schema"
      - "Check source paths, rules, scan completion and secrets"
  - name: dast
    actions:
      - "Run approved ZAP/API tests against isolated staging"
      - "Keep native DAST report and redact sensitive evidence"
  - name: normalize
    actions:
      - "Attach provenance, deduplicate observations"
      - "Correlate related SAST/DAST findings without deleting sources"
  - name: triage
    actions:
      - "Apply owner, risk policy, expiry and exception workflow"
  - name: gate
    actions:
      - "Fail on invalid scan/confirmed policy violations"
      - "Report blocked/inconclusive coverage separately"
~~~

**Lưu ý:** Workflow trên **không chạy trực tiếp** trong GitHub Actions/GitLab CI/Jenkins. Khi triển khai, cần dùng syntax và action version phù hợp với nền tảng đang dùng, pin các phụ thuộc, bảo vệ secret và đặt artifact permissions đúng chính sách. Không nên copy một phiên bản action chưa kiểm chứng từ tài liệu cũ.

### 12.4. Upload SARIF vào hệ thống code scanning

Một số nền tảng code scanning hỗ trợ **SARIF 2.1.0**, nhưng còn có ràng buộc về:

- Định dạng và phiên bản SARIF được chấp nhận.
- Vị trí source thuộc repository/commit đang được upload.
- Quyền token hoặc identity của job và repository.
- Giới hạn số run/result/size, categories và ingest semantics.
- Hiển thị severity, fingerprint, codeFlows, locations và suppressions.
- Cách các run cùng tool/category được baseline hoặc thay thế.

**Kiểm tra trực tiếp tài liệu của nền tảng được sử dụng và chạy một tệp fixture** trước khi kết luận tương thích. Không giả định mọi consumer xử lý properties tùy biến hoặc alert không có physical source location theo cùng một cách.

Một lần upload HTTP thành công chỉ chứng minh dịch vụ nhận request; cần xác minh **số result được ingest, cảnh báo được hiển thị ở đúng file/commit, không bị mất rule hoặc flow**, và phân quyền người được xem.

### 12.5. Tránh đếm đôi khi nhiều run hoặc nhiều tool

Nếu cả Semgrep và CodeQL phát hiện cùng một root cause, dashboard có thể hiển thị:

~~~text
Source alerts:
  Semgrep: 1
  CodeQL: 1

Correlated issues:
  Issue A: 1, backed by 2 independent source alerts
~~~

Đó là minh họa; không được **tự gộp** khi chưa có bằng chứng cùng nguyên nhân. Một issue có thể có hai source/sink độc lập và cần hai bản sửa. Hãy giữ cả **source alert counts** và **correlated issue counts**, mô tả chính sách gộp rõ ràng.

### 12.6. Phép đo có ích hơn tổng số alert

| Chỉ số | Ý nghĩa | Bẫy |
|---|---|---|
| Scan completeness | Mức bao phủ file, ngôn ngữ, rule và run health | 0 alerts không nói gì nếu tool không quét đủ |
| New findings | Kết quả mới theo baseline tương thích | Rule pack đổi có thể làm tăng giả |
| Confirmed issues | Lỗi được xác minh theo policy | Không tự suy từ tool severity |
| False positive rate | Tỷ lệ trong tập đã triage | Không dùng mẫu chưa review làm mẫu số |
| Triage latency | Thời gian từ phát hiện tới quyết định | Không thay thế độ nghiêm trọng |
| Remediation latency | Thời gian đến bản sửa và xác minh | Cần phân biệt code fixed vs deployed fixed |
| Blocked/inconclusive tests | Phạm vi chưa đánh giá | Không gộp với PASS |
| Correlation quality | Số cặp liên kết đúng sau review | Cần đo cả merge nhầm và missed links |

Ví dụ một đợt có 50 source alerts, 20 đã review, 8 false positive, 12 confirmed. Tỷ lệ false positive **trong tập đã review** là 8/20 = **40%**, không phải 8/50 nếu 30 alerts chưa được phân loại. Không suy rằng công cụ có tỷ lệ false positive chính xác 40% trên toàn bộ tương lai.

## 13. Những lỗi thường gặp khi trao đổi kết quả

### 13.1. Bảng lỗi và hướng khắc phục

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/hành động |
|---|---|---|
| Consumer từ chối file .sarif | JSON sai, version khác, trường sai kiểu hoặc giới hạn riêng | Parse JSON, validate schema theo version, xem lỗi ingest |
| Consumer chấp nhận nhưng không có alert | Không có result, rule bị filter, location không map được, category/commit sai | Đếm results trước upload, thử fixture có physical location |
| Alert xuất hiện ở file khác | Repo root, URI base hoặc path normalization sai | Đối chiếu source revision và uriBaseId |
| Alert “nhân đôi” mỗi PR | Fingerprint/path không ổn định, runs khác category, scan trùng | Review identity và baseline algorithm |
| Alert biến mất sau đổi rule pack | Rule bị xóa/đổi ID hoặc scan scope giảm | Ghi rule version và trạng thái OUT_OF_COVERAGE |
| Code flow không hiển thị | Exporter không xuất hoặc consumer không hỗ trợ | Xem SARIF gốc, không bịa codeFlows |
| Severity sau nhập sai | Map SARIF level sang HIGH/CRITICAL tùy tiện | Xây mapping có version và giữ nhãn gốc |
| DAST alert bị gán vào file Java không liên quan | Converter ép physical source location | Giữ DAST native hoặc logical context đúng |
| ZAP không xuất SARIF | Phiên bản/add-on không hỗ trợ như giả định | Dùng native report; converter chỉ khi được kiểm chứng |
| File có 0 results trong khi biết code có mẫu lỗi | Tool fail, rule không nạp, scope khác, build thiếu | Kiểm tra run health, file count, rule count và fixture |
| Bị lộ token trong report | Chép HTTP trace/snippet raw | Cách ly artifact, che dữ liệu và áp quy trình ứng phó |
| Suppression bị mất khi đổi nền tảng | Consumer không giữ field riêng | Lưu quyết định triage ở nguồn có thẩm quyền |

### 13.2. Bốn kiểu mất dữ liệu khi convert

**Mất vị trí:** Chỉ còn rule name và message, không có source path/line. Với SAST, reviewer khó tìm đúng chỗ sửa.

**Mất đường flow:** Từ source-to-sink trở thành một cảnh báo một dòng. Lúc này không nên vẫn viết “đã xác nhận luồng taint” nếu consumer chỉ nhận primary location.

**Mất context runtime:** Một ZAP finding từ một request dùng ANON trên staging bị convert thành tên “Missing Authorization”, nhưng mất method, URL, role và dấu vết response. Không thể đánh giá quyền khi thiếu những thông tin đó.

**Mất trạng thái triage:** Đã được review là false positive hoặc accepted risk ở hệ thống cũ nhưng khi import lại trở thành NEW; dashboard số liệu tăng giả. Cần một nơi lưu trạng thái triage có thẩm quyền, hoặc mapping được kiểm chứng.

Một converter tốt không nhất thiết phải nhét mọi dữ liệu vào một tệp duy nhất. Có thể lưu **link tới raw report và evidence được bảo vệ**, một bản canonical dùng cho triage và SARIF để annotation theo source.

### 13.3. Tình huống có hai finding ở cùng dòng

Trong một dòng Java có thể chứa cả việc gọi API xử lý URL không an toàn và việc ghi log dữ liệu nhạy cảm. Nếu identity chỉ dựa vào **file + line**, hai finding khác rule/nguồn sẽ bị gộp sai. Tương tự một taint query có nhiều source cùng tới một sink; chiến lược de-dup phải hiểu ngữ nghĩa của loại rule.

Nên có bộ fixture kiểm thử cho identity:

- Chèn một dòng trống ở đầu file: finding có còn được nhận diện là cùng issue không?
- Đổi tên một biến nhưng giữ cấu trúc lỗi: identity có thay đổi như mong muốn không?
- Di chuyển function sang file khác: có cần review liên kết không?
- Thay rule pack version: mapping có chuyển được rule ID cũ sang mới không?
- Hai source khác nhau cùng tới một sink: có bị merge sai không?
- Hai tools cùng tìm một root cause: có giữ hai nguồn evidence không?

Không cần đạt một thuật toán fingerprint hoàn hảo; cần **quy tắc được tài liệu hóa và kiểm tra các trường hợp dễ sai**.

## 14. Bài thực hành: đọc, chuẩn hóa và trao đổi ba kết quả

### Bối cảnh lab

Một nhóm DevSecOps đang kiểm tra dịch vụ Java/Spring **reports-api** tại commit giả định EXAMPLE-COMMIT-42. Semgrep và CodeQL quét đúng revision đó; ZAP thử riêng ứng dụng staging được triển khai từ cùng commit với dữ liệu giả. Không có dữ liệu khách hàng thật, không thử hành động phá hoại.

Nhóm cần gửi kết quả cho hai nơi:

1. **Code review interface** nhận SARIF 2.1.0 và chủ yếu hiển thị alert theo source location.
2. **Hệ thống triage nội bộ** lưu cả nguồn SAST/DAST, owner, tình trạng xác minh và bằng chứng runtime.

Các alert nguồn minh họa:

| ID nguồn | Tool | Rule / mô tả | Vị trí | Bằng chứng |
|---|---|---|---|---|
| S-01 | Semgrep | lab.java.command-string | PreviewService.java:52 | Mẫu code ghép chuỗi với shell, cần review nguồn input |
| C-01 | CodeQL | lab.java.command-flow | PreviewController.java:20 → PreviewService.java:52 | Có flow từ request tới shell sink theo mô hình query |
| Z-01 | ZAP | lab.http.missing-header | GET /public/catalog | Một response fixture thiếu header theo policy |
| Z-02 | ZAP | lab.api.object-access | GET /api/reports/RPT-A, MEMBER_B | Fixture RPT-A thuộc A được trả cho B trong lab; cần xác minh sharing/cache |

**Chú ý:** Đây là dữ liệu bài tập, không phải kết quả từ những rule ID có thật trong bộ query chính thức. Dòng mã, tên rule, URL và account đều giả định.

### Nhiệm vụ A — Đọc SARIF và không suy quá mức

Cho tệp SARIF giả định:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "rules": [
            {
              "id": "lab.java.command-string",
              "shortDescription": {
                "text": "Review command constructed from strings"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "lab.java.command-string",
          "level": "warning",
          "message": {
            "text": "Potential command string construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/PreviewService.java"
                },
                "region": {
                  "startLine": 52
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Hãy trả lời:

1. Tên tool, version SARIF, rule ID, level và primary location là gì?
2. JSON có xác nhận endpoint public bị command injection không? Vì sao?
3. File có codeFlows và fingerprint không? Điều gì không thể kết luận nếu thiếu chúng?
4. Dòng mã 52 có thể hiển thị sai khi nào?

### Nhiệm vụ B — Đề xuất mapping

Từ bảng nguồn S-01, C-01, Z-01, Z-02, hãy lập một bản ghi canonical cho từng cảnh báo, có:

- source.tool, source.ruleId, source.level hoặc nhãn rủi ro gốc;
- context.repository, revision, environment (nếu có);
- codeLocation hoặc HTTP method/URL/role theo loại nguồn;
- triage.status, owner và điều còn cần xác minh;
- rawReportRef và evidenceRef được phân quyền.

Không được bịa vị trí mã cho Z-01/Z-02 chỉ để upload vào hệ thống code scanning.

### Nhiệm vụ C — Correlation và deduplication

Giả sử S-01 và C-01 liên quan tới cùng shell sink ở PreviewService.java:52. Z-01 lại là thiếu header HTTP; Z-02 là nghi ngờ BOLA.

Hãy phân biệt:

1. S-01/C-01 có thể là **hai cảnh báo từ hai producer hỗ trợ một root cause** hay không?
2. Có nên xóa C-01 và chỉ giữ S-01 không?
3. Có nên gộp Z-01 với S-01 vì cùng service không?
4. Có thể gộp Z-02 với một finding SAST về repository thiếu owner check chỉ từ cùng CWE không?

### Nhiệm vụ D — Triage sau khi kiểm tra code

Giả sử review thực tế cho thấy:

- S-01/C-01: Input được map từ một enum cố định phía server trước khi tạo command, không có đường user-controlled tới shell trong revision đang xét.
- Z-01: Header thực sự thiếu trên response public và policy yêu cầu nó.
- Z-02: MEMBER_B không có quyền chia sẻ, response có dữ liệu fixture của MEMBER_A; kiểm tra /api/me chứng minh principal là B và cache được loại trừ.

Hãy gắn trạng thái cho ba nhóm và giải thích bằng chứng nào quyết định:

- S-01/C-01: có đủ cơ sở đóng false positive đối với **giả thuyết user-controlled injection** không?
- Z-01: finding cấu hình đã xác nhận hay chỉ advisory?
- Z-02: có bằng chứng lỗi phân quyền theo đối tượng trong **lab** không?

Nêu lý do vì sao **level=warning** không tự đặt severity cuối cùng cho ba nhóm.

### Nhiệm vụ E — Kiểm tra CI và lỗi nhập

Pipeline có hai file SARIF: Semgrep có 12 results, CodeQL có 8 results. Hệ thống nhận hiển thị 18 alerts, nhưng chưa có báo cáo trùng lặp/ingest errors. Được phép nói “có 20 lỗ hổng” không? Bạn cần kiểm tra những yếu tố nào trước khi tính số lượng:

- Result bị filter hoặc consumer không hỗ trợ fields?
- Hai alert cùng issue hay hai finding độc lập?
- Cùng repository/commit và path mapping không?
- Dòng/flow bị mất khi upload không?
- Scanner và ruleset đã thực thi đủ phạm vi chưa?

### Nhiệm vụ F — Phân tích số liệu triage

Trong tháng, nhóm nhận **80 alerts nguồn**. Có **50 alerts đã được review**, trong đó 14 false positive, 25 confirmed, 11 inconclusive. Còn 30 alerts chưa review.

1. Tính tỷ lệ false positive **trong tập đã review**.
2. Tính tỷ lệ confirmed **trong tập đã review**.
3. Nêu vì sao không được lấy 25/80 làm tỷ lệ lỗi thật của toàn bộ dữ liệu một cách chắc chắn.
4. Giả sử 5 confirmed alerts được xác minh là cùng một issue: có nên xóa lịch sử nguồn không?

### Nhiệm vụ G — Thiết kế chính sách artifact

Một bản chuyển đổi DAST muốn chèn toàn bộ Authorization header và body response private vào SARIF để “có bằng chứng mạnh”. Hãy đề xuất quy tắc **che secret, lưu evidence reference, giới hạn quyền truy cập và retention** mà vẫn đủ để reviewer xác minh qua kho nội bộ được cấp quyền.

### Gợi ý đáp án

**A — Đọc kết quả:** Format version là 2.1.0, tool ExampleSAST, rule lab.java.command-string, level warning, source PreviewService.java dòng 52. Tệp chỉ cho thấy một pattern cần review; không có codeFlows hoặc fingerprint và không có bằng chứng runtime. Nếu sai repo root/commit, annotation có thể vào dòng khác.

**B — Mapping:** S-01/C-01 có physical code location; Z-01/Z-02 có route/method/runtime context, không tạo file/line giả. Cả bốn giữ rawReportRef, identity nguồn và trạng thái NEEDS_REVIEW ban đầu.

**C — Liên kết:** S-01/C-01 có thể correlated theo sink/root cause, nhưng giữ cả hai nguồn; Z-01 khác chủ đề, không gộp; Z-02 chỉ liên kết với SAST khi có bằng chứng cùng đối tượng và lỗi thực, không chỉ CWE hoặc cùng tên API.

**D — Triage:** Với giả định enum mapping đúng và đã kiểm tra mọi đường vào, giả thuyết injection có thể là false positive theo mục tiêu rule; rule chỉ tìm lời gọi shell vẫn có thể báo đúng cấu trúc. Z-01 là vi phạm chính sách header đã xác minh khi scope/response đúng. Z-02 là lỗi object authorization được xác nhận **trong lab fixture**, nhưng còn phải đánh giá phạm vi bản production trước khi suy mức ảnh hưởng ngoài lab. Severity/priority cần chính sách và impact, không suy từ warning.

**E — CI:** Không thể gọi 20 alerts là 20 lỗ hổng duy nhất. Cần phân biệt số results gốc, số đã ingest, số source alerts sau filter, số correlated issues và số confirmed. Mất 2 alerts có thể do filter, path/line, schema, category hoặc ingest error; không đoán.

**F — Số liệu:** False positive trong tập đã review = **14/50 = 28%**; confirmed trong tập đã review = **25/50 = 50%**; inconclusive = **11/50 = 22%**. Chưa thể suy 30 alerts còn lại có phân bố tương tự nếu chưa có phương pháp lấy mẫu đáng tin. Khi 5 alerts thành một issue, giữ provenance của cả năm, chỉ thể hiện correlation ở lớp tổng hợp.

**G — Bảo mật:** Không đưa raw Authorization hoặc body private vào artifact SARIF trao đổi rộng. Che nội dung, ghi route template, principal test và tóm tắt không nhạy cảm; lưu HTTP trace trong kho evidence có quyền, expiry/retention, audit và link tham chiếu. Nếu dữ liệu thật bị lộ, xử lý theo quy trình ứng phó trước khi chia sẻ.

### Tiêu chí hoàn thành bài thực hành

- Đọc đúng SARIF fields và phân biệt result với rule, run, baseline và công cụ.
- Không suy severity hay exploitability chỉ từ level, message hoặc kết quả quét.
- Không đánh mất codeFlows khi có, không tạo codeFlows giả khi không có.
- Không bịa dòng mã cho DAST alert.
- Phân biệt deduplication, correlation, false positive và inconclusive.
- Tính đúng mẫu số của chỉ số đã review/được ingest.
- Có kế hoạch bảo vệ artifact và kết nối tới bằng chứng gốc đã được che.
- Release gate dựa trên scan health, scope và policy, không chỉ alert count.

## 15. Checklist chuẩn hóa và trao đổi SARIF

### Kiểm tra nguồn và định dạng

- [ ] Đã xác định producer, phiên bản công cụ, rule pack/query suite và cấu hình.
- [ ] SARIF chỉ được dùng khi exporter/converter thực sự hỗ trợ và đã kiểm chứng.
- [ ] JSON parse được và SARIF schema/version được validator kiểm tra.
- [ ] Có source revision, repository, branch/context và trạng thái run phù hợp.
- [ ] File path/uriBaseId/line mapping đúng source root và commit.
- [ ] RuleId, message, level, rule metadata và codeFlows được giữ khi nguồn cung cấp.
- [ ] Không giả định exporter có mọi trường; missing field được ghi rõ là unknown.
- [ ] Không nhầm SARIF level với severity/priority hoặc trạng thái lỗ hổng xác nhận.

### Mapping và triage

- [ ] Đã giữ source severity/confidence/risk nguyên gốc.
- [ ] Có canonical issue ID, owner và trạng thái triage độc lập.
- [ ] Có phương pháp fingerprint/dedup được kiểm thử với refactor và rule change.
- [ ] Đã tách deduplication khỏi correlation giữa Semgrep/CodeQL/ZAP.
- [ ] Không gộp finding chỉ dựa trên CWE, rule ID hoặc cùng dòng mã.
- [ ] Chỉ đóng false positive khi có bằng chứng đúng với giả thuyết scanner.
- [ ] Không coi finding không còn xuất hiện là đã sửa nếu scope/rule thay đổi.
- [ ] Mọi suppression/accepted risk có người phê duyệt, lý do và thời hạn.
- [ ] Có bằng chứng fix/deploy/test hồi quy cho trạng thái FIXED_VERIFIED.

### DAST, CI/CD và bảo mật dữ liệu

- [ ] ZAP alert giữ HTTP method, URL/route, actor, environment và evidence gốc.
- [ ] Không tạo source location giả cho DAST khi consumer yêu cầu dòng mã.
- [ ] Đã thử consumer với fixture có rule/location/flow và kiểm tra số kết quả được nhận.
- [ ] Scan failure và security policy failure được phân biệt trong pipeline.
- [ ] Không báo PASS khi scan thiếu rule, thiếu ngôn ngữ hoặc database build lỗi.
- [ ] Không đưa Cookie, Authorization, secret, PII hay body private vào artifact công khai.
- [ ] Raw report/evidence có phân quyền, retention, checksum và audit theo chính sách.
- [ ] Dashboard báo riêng source alerts, correlated issues, confirmed và unreviewed.
- [ ] Tỷ lệ false positive dùng đúng mẫu số đã triage, không tự suy toàn bộ.
- [ ] Đã ghi hạn chế, môi trường, tool/schema/converter version và người chịu trách nhiệm.

## Tổng kết

**SARIF 2.1.0** giúp biểu diễn và trao đổi một số loại kết quả phân tích qua các cấu trúc như **runs, rules, results, locations, codeFlows và fingerprints**. Nó hữu ích khi đưa kết quả **Semgrep/CodeQL** vào quy trình review mã và theo dõi qua các lần quét, nhưng **không tự xác nhận lỗ hổng, mức độ nghiêm trọng hay khả năng khai thác**.

Khi kết hợp với **OWASP ZAP**, cần tôn trọng khác biệt giữa **vị trí mã/đường dữ liệu của SAST** và **HTTP/phiên/môi trường/bằng chứng runtime của DAST**. Chỉ chuyển DAST sang SARIF khi có exporter/converter và consumer tương thích; nếu không, báo cáo native với liên kết đến nguồn khác thường đáng tin hơn việc bịa code location.

Một pipeline DevSecOps có chất lượng không chỉ đếm alerts. Nó **xác minh tính hợp lệ của kết quả, giữ nguyên provenance, kiểm soát dữ liệu nhạy cảm, đối chiếu baseline một cách có phạm vi, phân biệt trùng lặp với tương quan và gắn kết luận triage với bằng chứng**. Đó mới là nền tảng để các nhóm sử dụng SARIF như một định dạng trao đổi hữu ích trong CI/CD, thay vì nhầm một tệp báo cáo hợp lệ với bảo đảm rằng ứng dụng đã an toàn.
