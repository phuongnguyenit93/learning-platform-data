# Cấu hình quét trên máy lập trình viên và trong CI

Trong dự án có nhiều lập trình viên, chạy quét bảo mật một lần trên máy cá nhân chưa đủ để bảo đảm các thay đổi sau đó vẫn được kiểm tra. Ngược lại, nếu chỉ đợi pipeline CI/CD mới chạy SAST, lập trình viên có thể phải sửa một lỗi nhỏ sau khi đã mở pull request và chờ kết quả. Cách làm hiệu quả là **dùng cùng bộ quy tắc đã được quản lý phiên bản trên máy phát triển và trong CI**, đồng thời quy định rõ phạm vi quét, cách lưu bằng chứng và tiêu chí xử lý kết quả.

Bài học thuộc chương **Thiết lập SAST** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là cấu hình quét mã nguồn với **Semgrep** và **CodeQL** trong công việc hàng ngày và trong CI; đọc kết quả, kiểm tra cảnh báo sai và thiết kế cổng chất lượng (*quality gate*) phù hợp. **OWASP ZAP** được đề cập để chỉ ra phần việc cần kiểm chứng bổ sung bằng DAST trên ứng dụng đang chạy.

> **Phạm vi ví dụ:** các lệnh và tệp cấu hình minh họa dùng dự án JavaScript/TypeScript, Git và GitHub Actions. Với GitLab CI, Jenkins, Azure Pipelines hoặc ngôn ngữ khác, nguyên tắc vẫn tương tự nhưng cú pháp, cách build database, phiên bản công cụ và quyền tích hợp phải điều chỉnh. Các ví dụ trong bài không giả định đã có sẵn những tệp cấu hình ấy trong repository hiện tại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mục đích khác nhau của **quét cục bộ** và **quét tự động trong CI**, cùng yêu cầu để hai kết quả có thể đối chiếu.
2. Thiết lập và chạy Semgrep với quy tắc riêng, chọn thư mục quét, đọc JSON/SARIF và hiểu tác động của mã thoát trong pipeline.
3. Mô tả các bước chuẩn bị, tạo database và phân tích CodeQL, cũng như tích hợp CodeQL vào một workflow CI.
4. Quản lý quy tắc, phạm vi file, phiên bản và ngoại lệ theo cách có thể kiểm toán.
5. Phân biệt **scanner chạy thành công**, **không có cảnh báo**, **kiểm thử bảo mật đạt** và **phân tích bị thiếu phạm vi**.
6. Thiết kế bước phân loại finding và lựa chọn lúc dùng DAST/ZAP để xác minh ứng dụng đang chạy.

## 2. Vì sao cần cả máy lập trình viên và CI?

SAST (*Static Application Security Testing*) phân tích mã nguồn hoặc biểu diễn trung gian của chương trình mà không phải khởi động ứng dụng web. Nó có thể tìm mẫu dùng API nguy hiểm, các đường dữ liệu đáng ngờ từ đầu vào không tin cậy đến thao tác nhạy cảm hoặc những cách thực hiện trái quy ước bảo mật của dự án.

| Tiêu chí | Quét trên máy lập trình viên | Quét trong CI |
| --- | --- | --- |
| **Khi chạy** | Trước commit, trước khi mở PR hoặc khi đang sửa lỗi | Khi mở/cập nhật PR, push nhánh chính, hoặc theo lịch |
| **Mục tiêu** | Phản hồi nhanh, hỗ trợ sửa ngay tại mã đang viết | Kiểm tra lặp lại trên commit xác định và áp dụng chính sách chung |
| **Phạm vi thường dùng** | File/thư mục vừa sửa, rule trọng tâm; có thể chạy toàn repo | Phạm vi được khai báo nhất quán, thường bao phủ mã của commit hoặc nhánh |
| **Bằng chứng** | Output terminal, file báo cáo tạm | Log, artifact, SARIF, trạng thái job, commit và ruleset |
| **Điểm mạnh** | Nhanh, dễ thử nghiệm rule và xác minh cảnh báo | Dễ truy vết, ít phụ thuộc thói quen cá nhân, kết nối với review/phát hành |
| **Giới hạn** | Môi trường, phiên bản và mức quét có thể khác nhau; có thể bị bỏ qua | Tốn tài nguyên, cần cấp quyền phù hợp, có thể thiếu ngữ cảnh runtime |

Một lỗi thường gặp là để lập trình viên dùng bộ rule A, CI dùng rule B; người phát triển thấy quét cục bộ sạch nhưng PR lại xuất hiện các cảnh báo mới. Để giảm chênh lệch, hãy lưu **quy tắc của dự án**, cấu hình loại trừ và phiên bản được phê duyệt trong hệ thống quản lý mã, rồi sử dụng cùng đầu vào ở cả hai nơi khi có thể.

### 2.1. Luồng đề xuất

```mermaid
flowchart TD
    EDIT[Lập trình viên sửa mã] --> LOCAL[Semgrep nhanh trên máy cá nhân]
    LOCAL --> FIX[Sửa finding và chạy test liên quan]
    FIX --> PR[Push commit / mở pull request]
    PR --> CI[CI: Semgrep + CodeQL theo cấu hình dự án]
    CI --> TRIAGE{Finding cần xử lý hoặc test lỗi?}
    TRIAGE -->|Có| REVIEW[Đọc đường dữ liệu, kiểm tra cảnh báo, sửa và quét lại]
    REVIEW --> PR
    TRIAGE -->|Không| BUILD[Build / triển khai staging có dữ liệu giả]
    BUILD --> DAST[ZAP và kiểm thử API theo phạm vi được phép]
    DAST --> DECISION[Quyết định phát hành theo chính sách]
```

SAST và DAST phục vụ hai mục đích bổ sung: **Semgrep/CodeQL** xem cấu trúc và luồng mã nguồn; **ZAP** quan sát request/response của ứng dụng đã chạy. Một lần SAST không có finding không chứng minh rằng các ràng buộc quyền truy cập theo người dùng, trạng thái nghiệp vụ hoặc cấu hình reverse proxy đã đúng.

## 3. Chuẩn bị trước khi bật quét

### 3.1. Xác định mã và tài sản cần bảo vệ

Trước khi chọn lệnh quét, nhóm cần ghi lại:

- **Ngôn ngữ và framework:** JavaScript/TypeScript, Python, Java, C#, Go…; backend, frontend, service và script có vai trò khác nhau.
- **Đường vào có rủi ro:** API nhận input từ HTTP, webhook, file upload, job nhận message, script xử lý dữ liệu từ bên ngoài.
- **Thao tác nhạy cảm:** truy vấn SQL, chạy lệnh hệ thống, truy cập file, tạo HTML, kiểm tra quyền, sử dụng token/secret.
- **Phần mã tự viết và phần mã sinh:** phân biệt ứng dụng, test, generated code, thư viện bên thứ ba, ví dụ và build output.
- **Chiến lược xử lý finding cũ:** sửa dần, tạo baseline hoặc đánh dấu ngoại lệ có hạn; không tắt toàn bộ bộ quy tắc chỉ vì repository đang có nhiều cảnh báo.

SAST theo mã nguồn **không thay thế** quét dependency/SCA, kiểm tra secret chuyên dụng, cấu hình IaC, kiểm thử API hoặc rà soát thủ công. Có thể kết hợp các phép kiểm tra ấy trong CI, nhưng cần ghi riêng loại bằng chứng và điều kiện thành công.

### 3.2. Những yếu tố phải đồng nhất giữa local và CI

| Thành phần | Cách quản lý | Tác động nếu không đồng nhất |
| --- | --- | --- |
| Phiên bản scanner | Khóa phiên bản Semgrep/CodeQL CLI hoặc action/image đã duyệt | Quy tắc xử lý cú pháp và khả năng phân tích có thể khác |
| Quy tắc / query pack | Lưu quy tắc nội bộ theo Git; pin dependency của ruleset khi cần | Số và loại finding thay đổi khó giải thích |
| Commit và nhánh | Ghi commit SHA, phân biệt working tree chưa commit và mã trên CI | Hai nơi thực ra đang quét hai phiên bản khác nhau |
| Danh sách file và loại trừ | Khai báo và review cùng quy tắc | CI có thể bỏ qua một phần source mà local vẫn quét |
| Phiên bản runtime/build | Cài dependency theo lockfile; CodeQL build phù hợp ngôn ngữ | Trích xuất mã thiếu hoặc cấu trúc phân tích khác |
| Mức lỗi và chất lượng gate | Chính sách nhất quán: findings mới, độ ưu tiên, ngoại lệ | Lập trình viên không dự đoán được khi nào CI bị chặn |
| Quyền truy cập và kết nối | Tối thiểu cần thiết; lưu secret trong CI khi phải dùng dịch vụ ngoài | Lỗi xác thực, mất nguồn rule hoặc lộ thông tin mã nguồn |

**Nguyên tắc bảo mật của pipeline:** một pull request có thể chứa mã do người đóng góp chưa được tin cậy viết. Tránh chạy mã PR với token có quyền cao; giới hạn quyền GitHub Actions/GitLab runner; không cung cấp production secrets cho scanner hoặc bước build không cần chúng. Không dùng `pull_request_target` để checkout và thực thi mã PR không tin cậy với quyền nâng cao.

## 4. Quét Semgrep trên máy lập trình viên

Semgrep hỗ trợ quét mã bằng **rule theo mẫu cú pháp**, và một số chế độ/rule có khả năng phân tích luồng dữ liệu. Nó phù hợp để phát hiện nhanh mẫu code đáng ngờ trên máy phát triển, đặc biệt khi dự án có các quy ước rõ như “không dùng `eval` trên dữ liệu không tin cậy” hoặc “không nối dữ liệu HTTP trực tiếp vào SQL”.

### 4.1. Cài đặt và kiểm tra phiên bản

Một cách cài đặt Semgrep CLI trong môi trường Python có hỗ trợ:

```bash
# Thao tác minh họa trên máy lập trình viên hoặc môi trường ảo riêng.
python -m pip install semgrep
semgrep --version
```

Trong dự án thật, nên **pin phiên bản đã kiểm chứng** bằng cấu hình môi trường hoặc image digest và cập nhật có kế hoạch. Không coi `pip install semgrep` không pin phiên bản là cách tái lập chính xác trong CI. Trên Windows, nếu công cụ chưa hỗ trợ trực tiếp môi trường đã chọn, có thể dùng WSL hoặc container tương thích; cần bảo đảm đường dẫn và quyền mount đúng với repository được quét.

Nếu dùng rule từ Semgrep Registry, ví dụ:

```bash
# Chạy tại thư mục gốc dự án, cần có kết nối đến Registry.
semgrep scan --config p/default .
```

`p/default` là tập quy tắc có sẵn phục vụ quét tham khảo. Nội dung và phiên bản của tập quy tắc được tải từ xa có thể thay đổi. Khi cần khả năng tái lập và chạy offline, nên quản lý rule theo Git hoặc khóa nguồn rule/version phù hợp với chính sách dự án.

### 4.2. Tạo một rule đơn giản trong repository

Ví dụ một cấu trúc **đề xuất** (không phải các tệp đã được tạo trong tác vụ này):

```text
project/
├── src/
├── tests/
├── .semgrep/
│   └── security.yml
└── .github/
    └── workflows/
        └── sast.yml
```

Tệp `.semgrep/security.yml` có thể chứa:

```yaml
rules:
  - id: project.javascript.avoid-eval
    languages:
      - javascript
      - typescript
    severity: WARNING
    message: "Rà soát việc dùng eval: có thể thực thi chuỗi như mã nguồn."
    pattern: eval(...)
```

Rule minh họa yêu cầu rà soát lời gọi `eval(...)` trong JavaScript/TypeScript. Khi thấy `eval(request.query.expression)`, rule gợi ý một vấn đề đáng điều tra. Nhưng ngay cả `eval("1 + 2")` cũng có thể khớp; một finding **chưa chứng minh** dữ liệu từ kẻ tấn công có thể điều khiển lời gọi. Để phân biệt nguồn không tin cậy, cần rule/taint analysis thích hợp và đọc ngữ cảnh mã.

Để quét bằng rule nội bộ:

```bash
semgrep scan --config .semgrep/security.yml src/
```

Quét toàn repository với cùng rule:

```bash
semgrep scan --config .semgrep/security.yml .
```

Sự khác nhau nằm ở **phạm vi `src/` và `.`**. Nếu mã ứng dụng, cấu hình quan trọng hoặc route nằm ngoài `src/`, lệnh đầu có thể bỏ sót. Nếu quét toàn bộ `.` không kiểm soát, mã sinh tự động và dependencies có thể tạo cảnh báo nhiễu hoặc kéo dài thời gian. Hãy định nghĩa phạm vi theo kiến trúc thật, tránh giả định mọi dự án đều có cùng cấu trúc thư mục.

### 4.3. Lưu đầu ra JSON hoặc SARIF

Đầu ra terminal phù hợp để xem nhanh; định dạng máy đọc được thuận tiện cho lưu artifact và xử lý tập trung:

```bash
# Kết quả JSON để phân tích tự động.
semgrep scan --config .semgrep/security.yml --json --output semgrep-results.json .

# SARIF để tích hợp hệ thống xem cảnh báo hỗ trợ định dạng này.
semgrep scan --config .semgrep/security.yml --sarif --output semgrep-results.sarif .
```

**SARIF (Static Analysis Results Interchange Format)** là định dạng biểu diễn kết quả phân tích tĩnh; thường chứa thông tin quy tắc, vị trí phát hiện, thông điệp và đôi khi có đường dữ liệu. Việc tạo ra file `.sarif` **không tự động tải nó lên** hệ thống code scanning: thao tác upload, token và quyền của nền tảng phải được cấu hình riêng.

Một số báo cáo có thể chứa đoạn code, đường dẫn nội bộ hoặc dữ liệu nhạy cảm. Giới hạn quyền xem artifact, thời gian lưu và tránh đưa token/secret vào log trước khi công bố.

### 4.4. Hiểu mã thoát và `--error`

Lệnh quét có hai loại kết quả cần tách biệt: **công cụ có chạy thành công không** và **công cụ có tìm thấy finding không**. Với Semgrep, tùy chế độ chạy và tham số, finding không nhất thiết luôn làm lệnh thất bại. Tùy chọn `--error` được dùng khi muốn scanner trả mã thoát báo lỗi khi có finding phù hợp với chế độ quét:

```bash
semgrep scan --config .semgrep/security.yml --error .
```

**Không nên hiểu `--error` là “chỉ chặn finding nghiêm trọng”**. Với rule minh họa severity `WARNING`, việc đặt `--error` có thể làm CI thất bại ngay khi có kết quả khớp. Nhóm cần lựa chọn chính sách rõ ràng: chặn tất cả finding của bộ rule đã lọc, chỉ chặn một số rule quan trọng, hoặc ghi finding để phân loại trước. Nếu dùng nhiều bộ quy tắc với độ tin cậy khác nhau, hãy tách chúng thành các job/bước và quy định gate tương ứng.

## 5. Từ rule cục bộ đến bộ quy tắc có chất lượng

Quy tắc SAST tốt không chỉ **khớp được mẫu nguy hiểm**; nó cần tránh đánh đồng code an toàn với code không an toàn và có phạm vi áp dụng rõ ràng.

### 5.1. Test dương tính, âm tính và trường hợp biên

Với rule `project.javascript.avoid-eval`, có thể thiết kế các ví dụ học tập sau:

```js
// A. Có lời gọi eval với dữ liệu do client kiểm soát: cần cảnh báo và điều tra.
function evaluate(req) {
  return eval(req.query.expression);
}

// B. Không có eval; parse dữ liệu theo cấu trúc JSON.
function decode(req) {
  return JSON.parse(req.body.payload);
}

// C. Dữ liệu cố định, nhưng vẫn gọi API mà rule muốn rà soát.
function constantExample() {
  return eval('2 + 2');
}
```

| Ca | Quy tắc cú pháp có thể làm gì? | Việc người đọc cần xác minh |
| --- | --- | --- |
| A | Cảnh báo vì có `eval(...)` | Dữ liệu client có thực sự tới `eval`, quyền tiếp cận và tác động là gì? |
| B | Không báo theo rule `eval(...)` | `JSON.parse` có thể cần xử lý lỗi và giới hạn dữ liệu, nhưng không phải `eval` |
| C | Cảnh báo do lời gọi `eval` | Có thể là cảnh báo quá rộng so với mục tiêu “thực thi dữ liệu không tin cậy”; vẫn nên tránh dùng API không cần thiết |

Khi thay rule đơn giản bằng rule theo nguồn–đích (*taint*), bổ sung test truyền dữ liệu qua biến và hàm. Tên chức năng, nguồn dữ liệu và mức hỗ trợ liên hàm thay đổi theo engine, ngôn ngữ và chế độ chạy; không giả định quy tắc mẫu ở trên có khả năng phân tích liên hàm.

### 5.2. Phân loại cảnh báo trước khi sửa hoặc bỏ qua

Một quy trình rà soát finding gồm:

1. Xác định **rule ID**, đường dẫn, dòng, commit và mã thực tế.
2. Kiểm tra **giả thuyết bảo mật** mà rule muốn phát hiện: nguồn không tin cậy là gì, sink ở đâu, yếu tố nào làm mẫu nguy hiểm?
3. Đối chiếu **luồng thực thi**: mã đang được sử dụng hay nằm trong ví dụ, test fixture hoặc tính năng không triển khai?
4. Tìm biện pháp bảo vệ có hiệu lực: ràng buộc tham số SQL, kiểm tra ủy quyền, allowlist đáng tin, xử lý đầu ra theo ngữ cảnh.
5. Kết luận `confirmed`, `needs review`, `false positive` hoặc `not applicable` theo bằng chứng; không coi “khó khai thác” đồng nghĩa “false positive”.
6. Sửa tại nguyên nhân, thêm kiểm thử hồi quy và quét lại; nếu chấp nhận rủi ro tạm thời, ghi chủ sở hữu và thời hạn xem xét.

Một cảnh báo sai có thể do công cụ **không hiểu wrapper an toàn**; một cảnh báo bỏ sót có thể do rule không theo dõi giá trị qua nhiều hàm. Việc sửa một rule cần đánh giá cả **false positive** và **false negative** trên các trường hợp thử đã biết.

## 6. CodeQL trên máy lập trình viên: khi cần phân tích sâu hơn

CodeQL trích xuất mã thành một **database phân tích** và chạy truy vấn QL với các thư viện riêng cho từng ngôn ngữ. Các truy vấn có thể xem cấu trúc AST, luồng dữ liệu nội hàm và, khi có mô hình phù hợp, luồng dữ liệu xuyên hàm. Điều này hữu ích trong codebase có route → service → repository hoặc helper che khuất thao tác nhạy cảm.

### 6.1. Chuẩn bị CodeQL CLI

Trên máy phát triển, cần cài **CodeQL CLI/bundle phù hợp**, cấu hình PATH và các công cụ build cần thiết cho ngôn ngữ được chọn. Kiểm tra trước:

```bash
codeql version
```

Với ví dụ JavaScript/TypeScript, có thể tạo database trong một thư mục riêng:

```bash
# Chạy tại root repository, CodeQL CLI đã được cài và có quyền truy cập mã.
codeql database create codeql-db --language=javascript-typescript --source-root=.
```

Sau khi tạo database thành công, chạy bộ truy vấn bảo mật phù hợp:

```bash
# Sử dụng query pack JavaScript/TypeScript tương thích CodeQL CLI đã cài.
codeql database analyze codeql-db codeql/javascript-queries --format=sarif-latest --output=codeql-results.sarif
```

`codeql-db` là **thư mục dữ liệu phân tích**, không phải code sản phẩm; nên đưa ra ngoài vùng mã được scan hoặc loại khỏi Git và backup không cần thiết. Tên query pack, phiên bản bundle và cách cài đặt phụ thuộc cấu hình thực tế; nếu không tìm thấy `codeql/javascript-queries`, cần kiểm tra pack/bundle và phiên bản đang sử dụng theo tài liệu phù hợp, không coi lệnh thất bại là “0 lỗ hổng”.

**Lưu ý về build:** một số ngôn ngữ có thể được trích xuất không cần chạy build; nhiều ngôn ngữ được biên dịch cần chế độ build phù hợp để trích xuất đủ mã. Đừng sao chép lệnh JavaScript/TypeScript cho Java/C#/C++ rồi kết luận kết quả sẽ tương đương. Mục tiêu là tạo database **đầy đủ cho các thành phần có rủi ro**, không chỉ tạo được một thư mục trên đĩa.

### 6.2. Đọc kết quả CodeQL theo đường dữ liệu

Ví dụ CodeQL hoặc một rule phân tích taint có thể đưa ra đường nguồn–đích:

```text
HTTP input: req.query.id
      ↓
routeHandler(req)
      ↓
userService.findUser(id)
      ↓
queryBuilder.makeSql(id)
      ↓
repository.execute(statement)
      ↓
db.query(statement)      [SQL text sink]
```

Đường trên là **minh họa**, không phải kết quả đã chạy. Khi đọc finding, cần kiểm tra nguồn HTTP thật sự không tin cậy, các cạnh truyền tham số/giá trị trả về có hợp lý không và driver DB có đang nhận một chuỗi SQL động hay một câu truy vấn **tham số hóa**. CodeQL không tự biết toàn bộ chính sách quyền của sản phẩm hoặc mọi đường thực thi runtime; một finding có đường đi tĩnh vẫn cần xác minh.

### 6.3. Semgrep và CodeQL dùng cùng nhau ra sao?

| Mục tiêu | Semgrep | CodeQL |
| --- | --- | --- |
| Phản hồi nhanh cho mẫu API hoặc quy ước mã | Thường phù hợp với rule pattern ngắn | Có thể làm được nhưng cần cấu hình database/truy vấn |
| Truy vấn quan hệ giữa biểu thức và lời gọi | Pattern AST và điều kiện rule | Truy vấn AST, bảng ký hiệu, quan hệ trích xuất |
| Theo dõi input qua nhiều lớp | Cần rule taint và engine/chế độ có hỗ trợ phạm vi tương ứng | Dùng truy vấn data flow/taint toàn cục với mô hình phù hợp |
| Độ lặp lại | Pin CLI, rule, path, cấu hình | Pin CLI, query packs, database build/extraction |
| Giới hạn | Không mọi rule đều theo dõi được dữ liệu liên hàm | Truy vấn/model/extractor có thể bỏ sót một số đường và ngữ cảnh |
| Xác nhận ứng dụng chạy thật có thể khai thác | Không chỉ từ SAST | Không chỉ từ SAST |

Nên chọn công cụ theo **bằng chứng cần tìm** và **độ bao phủ đã kiểm tra**, thay vì mặc định một công cụ luôn thay thế được công cụ kia.

## 7. Thiết lập Semgrep và CodeQL trong CI

Mẫu dưới đây minh họa **GitHub Actions** cho một repository JavaScript/TypeScript có tệp rule `.semgrep/security.yml` như ở phần trước. Mục tiêu là nhìn rõ các thành phần: checkout commit, cài công cụ, chọn ruleset và chạy phân tích. Trước khi dùng thật, nhóm cần kiểm tra **phiên bản action còn được hỗ trợ**, quyền Code Scanning của repository và pin các action vào commit SHA nếu chính sách chuỗi cung ứng yêu cầu.

```yaml
# .github/workflows/sast.yml (ví dụ tham khảo)
name: SAST

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install Semgrep
        run: python -m pip install semgrep
      - name: Scan project rules
        run: semgrep scan --config .semgrep/security.yml --error .

  codeql:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write
    steps:
      - uses: actions/checkout@v4
      - uses: github/codeql-action/init@v4
        with:
          languages: javascript-typescript
          queries: security-extended
      - uses: github/codeql-action/analyze@v4
```

Đây là **mẫu cấu hình để học cấu trúc pipeline**, không phải cam kết mọi repository đều chạy được nguyên văn. Bản thực tế cần pin phiên bản Semgrep đã đánh giá; kiểm tra phiên bản `github/codeql-action` được hỗ trợ theo thời điểm sử dụng; chọn ngôn ngữ/query suite phù hợp và bổ sung build mode khi ngôn ngữ yêu cầu. Một số tính năng tải kết quả CodeQL lên GitHub Code Scanning phụ thuộc quyền repository, sản phẩm/dịch vụ và quyền token hiện hành.

### 7.1. Phân tích ý nghĩa từng bước

**`checkout`:** lấy đúng commit của sự kiện PR/push. Nếu bước này quét nhánh khác hoặc code chưa checkout đầy đủ, kết quả không đối chiếu được với thay đổi cần review.

**`setup-python` và `pip install`:** cung cấp công cụ cho Semgrep. Trong hệ thống production, hãy pin package và môi trường chạy thay vì cập nhật không kiểm soát ở mỗi lần CI. Có thể dùng container image Semgrep đã pin digest để giảm khác biệt môi trường.

**`semgrep scan --config ... --error .`:** quét từ root với rule của repository và trả trạng thái không thành công khi có finding theo chế độ đã chọn. Như vậy **bất kỳ finding mới hoặc cũ của rule đang quét cũng có thể chặn job**. Nếu repo có nhiều findings tồn đọng, nhóm cần thiết kế chiến lược baseline hoặc bộ rule chặn cụ thể trước khi áp dụng.

**`codeql-action/init`:** thiết lập ngôn ngữ và bộ truy vấn; action có thể tự quyết định quy trình trích xuất/build phù hợp với một số ngôn ngữ. Với ngôn ngữ yêu cầu build, phải kiểm tra extraction và bổ sung bước build hoặc cấu hình build mode. Không có bước `autobuild` trong ví dụ vì mẫu chỉ dành cho JavaScript/TypeScript.

**`codeql-action/analyze`:** thực hiện phân tích và tích hợp kết quả theo hành vi của action và quyền repository. **Job CodeQL thành công không có nghĩa mọi security alert đều đã được xử lý**; việc hiển thị alert và chặn merge theo mức rủi ro cần chính sách riêng.

**`permissions`:** quyền đọc mã ở cấp workflow, quyền `security-events: write` cấp riêng cho job CodeQL khi cần tải kết quả. Nguyên tắc là chỉ cấp token/secret đúng cho bước thực sự cần chúng. Với PR từ fork hoặc môi trường hạn chế token, khả năng upload có thể khác; kiểm tra log chính xác thay vì mở rộng quyền bừa bãi.

### 7.2. Phân biệt scan job lỗi với finding bảo mật

| Trạng thái job | Khả năng xảy ra | Cách xử lý |
| --- | --- | --- |
| Semgrep trả mã khác 0 do có finding với `--error` | Rule đã khớp mã hiện tại | Đọc rule/path và bằng chứng, sửa hoặc phân loại theo chính sách |
| Semgrep không tải được rule từ Registry | Mạng, phiên bản, quyền hoặc tham chiếu rule lỗi | Khắc phục cấu hình nguồn rule; không xem là scan sạch |
| CodeQL không tạo được database | Build, extractor, dependency, bộ nhớ hoặc ngôn ngữ không đúng | Sửa bước trích xuất; xác nhận file được bao phủ |
| CodeQL phân tích thành công và tạo cảnh báo | Có kết quả cần phân loại trong code scanning | Triaging riêng và áp dụng gate theo chính sách |
| Scanner báo không có finding | Không có kết quả khớp trong **phạm vi và ruleset đã quét** | Xác minh độ bao phủ; vẫn cần các loại test khác |
| Job timeout, bị hủy hoặc thiếu permission | Quét không hoàn tất hoặc chưa xuất bản kết quả | Ghi `analysis incomplete`, điều tra hạ tầng/quyền |

Không sử dụng cách cấu hình `continue-on-error: true` cho mọi bước quét rồi coi workflow màu xanh là bằng chứng đã qua kiểm tra. Nếu cần giữ pipeline chạy để thu thêm báo cáo, ghi rõ **trạng thái phân tích** và tạo bước/gate quyết định riêng theo yêu cầu bảo mật.

## 8. Quản lý phạm vi quét và ngoại lệ

### 8.1. Chọn file theo rủi ro, không chỉ theo kích thước

Khu vực thường có giá trị cao gồm route API, middleware xác thực/phân quyền, service xử lý thanh toán, truy vấn DB, code xử lý file, webhook, mã quản lý secret, build/deploy script và cấu hình IaC. Tuy vậy, không nên coi frontend hoặc test code đương nhiên không có rủi ro: chúng có thể làm lộ secret hoặc mô tả những cách gọi API cần xem xét.

Một danh sách loại trừ nên có giải thích:

| Đối tượng | Có thể loại trừ khi nào? | Điều cần tránh |
| --- | --- | --- |
| Dependency được cài về (`node_modules`, cache, vendor) | Đã được quản lý bằng công cụ SCA và không phải mã dự án trực tiếp sửa | Không quét dependency bằng SAST rồi kết luận mọi rủi ro thư viện đã được xử lý |
| Mã sinh từ schema/build | Có nguồn sinh đáng tin, được rà soát riêng và scanner gây nhiễu không hữu ích | Loại trừ cả file generator có lỗi hoặc mã runtime quan trọng |
| Bundle/minified | Đã quét nguồn gốc tương ứng trước khi build | Chỉ quét nguồn nhưng đưa vào sản phẩm một bundle khác commit |
| Fixture/test mẫu | Có chính sách xử lý riêng và không mang secret thật | Bỏ sót mẫu copy vào production hoặc dữ liệu thật trong fixture |
| Thư mục tạm của công cụ | Chỉ chứa report, database hoặc cache từ lần chạy | Để report/tokens bị commit, hoặc quét lặp tạo nhiễu |

Nếu dùng cơ chế ignore của Semgrep hoặc cơ chế exclude theo công cụ, hãy kiểm tra **thực tế file nào được đưa vào đầu vào**; tránh thêm wildcard rộng như bỏ toàn bộ `src/` hoặc `app/`. Một “scan sạch” do quét sai đường dẫn chính là **khoảng trống bao phủ**, không phải đạt yêu cầu bảo mật.

### 8.2. Baseline và finding mới

Với dự án lâu năm, nhiều cảnh báo đã tồn tại trước khi tích hợp CI. Hai cách chính thường được cân nhắc:

- **Cải thiện ngay những lỗi có tác động lớn**, đặc biệt khi có bằng chứng đường khai thác và tài sản nhạy cảm.
- **Quản lý tồn đọng có kiểm soát**, dùng hệ thống quản lý finding hoặc cơ chế baseline/diff phù hợp để ưu tiên chặn **vấn đề mới** trên PR, có chủ sở hữu và lịch xử lý vấn đề cũ.

Đừng dùng baseline để xóa biến mất rủi ro. Cần lưu **điểm gốc tham chiếu**, commit/nhánh, quy tắc tương ứng và cơ chế phát hiện khi code cũ thay đổi. Các tham số quét khác biệt giữa CLI Semgrep độc lập và sản phẩm quản lý CI của Semgrep; không tự suy ra một flag “diff” sẽ hoạt động giống nhau ở mọi phiên bản.

### 8.3. Ngoại lệ và suppression có thể kiểm toán

Nếu một finding đã được xác minh là false positive, có thể tinh chỉnh rule, làm rõ mô hình source–sink hoặc tạo exception **phạm vi nhỏ nhất** theo cơ chế công cụ đang dùng. Ghi **rule ID, vị trí, lý do, bằng chứng, người duyệt và thời điểm xem xét lại**. Chỉ sử dụng suppression trong code theo đúng cú pháp và chính sách được hỗ trợ; không chép comment “bỏ qua mọi kiểm tra” sang nhiều nơi.

Đối với **lỗ hổng thật nhưng rủi ro được chấp nhận tạm thời**, phải ghi kết luận khác với false positive; kèm biện pháp giảm thiểu và thời hạn kiểm tra. Một finding **khó khai thác** không tự biến thành cảnh báo sai.

## 9. Chọn chất lượng gate cho pull request và phát hành

**Quality gate** là điều kiện quyết định workflow được tiếp tục, cần review hoặc bị chặn. Nó thường kết hợp tình trạng phân tích, mức rủi ro của finding và kết quả kiểm thử bảo mật, thay vì dùng một con số duy nhất.

| Tình huống | Quyết định minh họa | Lý do |
| --- | --- | --- |
| Parser/extractor thất bại, nhiều file không được quét | **Chặn hoặc yêu cầu sửa CI** | Không có bằng chứng phân tích hoàn chỉnh |
| Test phân quyền quan trọng thất bại | **Chặn phát hành theo chính sách** | Có hành vi trái quyền trong dữ liệu thử đã biết |
| Finding mới có tác động lớn, nguồn–đích rõ và đã xác minh | **Ưu tiên sửa trước merge/release** | Có bằng chứng thực tế đủ mạnh |
| Rule thử nghiệm độ tin cậy thấp phát sinh finding | **Yêu cầu phân loại** | Cần điều chỉnh rule hoặc xác minh bối cảnh |
| Cảnh báo cũ có owner và kế hoạch xử lý | **Theo chính sách baseline/rủi ro** | Không nên làm mất trách nhiệm xử lý bằng việc ẩn kết quả |
| Semgrep và CodeQL không báo finding | **Chỉ xác nhận scanner đã hoàn tất trong phạm vi** | Chưa kiểm chứng cấu hình/runtime và logic nghiệp vụ |

Trong pipeline minh họa, Semgrep dùng `--error` như một gate đơn giản. Với dự án lớn, có thể tách **bộ quy tắc chặn** và **bộ quy tắc chỉ báo cáo**: rule chặn cần được kiểm thử đủ để số cảnh báo sai thấp; findings cần điều tra có thể được lưu SARIF và tạo nhiệm vụ cho người phụ trách. Tránh quy tắc “mọi `WARNING` đều thất bại” nếu bộ rule đang gồm nhiều cảnh báo mang tính thông tin.

## 10. Đối chiếu kết quả giữa máy cá nhân và CI

Khi một lập trình viên thấy **local không có lỗi** nhưng CI báo finding, hãy kiểm tra theo thứ tự:

1. **Commit khác nhau?** Local có thay đổi chưa commit hoặc PR đang quét bản code mới hơn không?
2. **Scanner khác phiên bản?** Chạy `semgrep --version`, `codeql version`, kiểm tra bản action và query pack trong CI.
3. **Rule khác nhau?** Local quét `p/default` trong khi CI quét `.semgrep/security.yml` hoặc có bộ truy vấn bổ sung.
4. **Đường dẫn khác nhau?** Local chỉ chạy `src/`, CI chạy cả backend và scripts; hoặc các file không được checkout ở runner.
5. **Loại trừ khác nhau?** `.gitignore`, rule ignore, generated files và config scan có đang thay đổi phạm vi không?
6. **Dependency/build khác nhau?** CodeQL đã trích xuất đúng project, dependency, generated source và các bước build tương ứng chưa?
7. **Chính sách mã thoát khác nhau?** Local không có `--error`, còn CI có; một bên chỉ hiển thị WARNING, bên kia chặn job.
8. **Quyền, mạng hoặc license khác nhau?** CI không thể tải registry/query pack hay upload SARIF; phân biệt lỗi tích hợp với finding.

Lưu kết quả theo **commit SHA, scanner version, ruleset/query version, phạm vi và môi trường** giúp tái hiện vấn đề. Nếu hai lượt quét thật sự dùng cùng đầu vào nhưng kết quả khác, mới điều tra khả năng không xác định của tool hoặc cấu hình hệ thống.

## 11. Tích hợp DAST sau SAST: vì sao cần môi trường chạy?

Semgrep và CodeQL xem xét mã nguồn; chúng **không gửi request thử vào ứng dụng đang triển khai** để chứng minh đường mạng, xác thực, WAF, session hoặc cấu hình runtime. Với kết quả nghi vấn SQL injection, XSS, SSRF hay kiểm soát truy cập, nhóm có thể cần **kiểm thử có kiểm soát** trên môi trường được phép để xác nhận tác động.

ZAP là công cụ DAST thường dùng. Một cấu hình hợp lý cần xác định **URL đích, phạm vi, đường dẫn cần khám phá, danh tính kiểm thử, môi trường và dữ liệu giả**. Passive scan chủ yếu quan sát request/response; active scan gửi request kiểm thử và có thể gây thay đổi trạng thái, nên chỉ chạy khi được cho phép và có giới hạn cường độ/tài nguyên.

Ví dụ đối chiếu:

| Nghi vấn xuất phát từ SAST | Kiểm tra runtime bổ sung | Điều không được kết luận vội |
| --- | --- | --- |
| `db.query` nhận chuỗi dựng từ HTTP input | Kiểm tra API trong staging, đường data flow và cách tham số hóa | ZAP không báo lỗi **không chứng minh** mã an toàn nếu endpoint chưa được khám phá |
| Route có `requireAuthenticated` nhưng không rõ kiểm tra chủ sở hữu | Test A đọc đơn của A rồi B cố đọc đơn A, ghi response và tác động | Đăng nhập thành công **không chứng minh** quyền truy cập đối tượng đúng |
| Có thể thiếu security headers | Quét qua proxy/TLS có cấu hình đại diện | Quét trực tiếp HTTP nội bộ không phản ánh lớp proxy production |
| Cảnh báo script/log có thể lộ token | Rà log ở staging với dữ liệu giả và quyền đọc hợp lệ | Scanner không thấy token ở response không chứng minh log nội bộ không lộ |

Một lần CI toàn diện có thể chạy **SAST trên PR** và **DAST sau khi triển khai staging**, nhưng không nên tự động active scan vào production mỗi khi có commit. Phạm vi quét phải thuộc quyền kiểm soát của dự án; dữ liệu test cần có thể tạo/xóa độc lập với hệ thống thật.

## 12. Bài thực hành: thiết kế quy trình quét cho một API

**Bối cảnh:** dự án Node.js có các route `GET /api/orders/{id}`, `POST /api/orders`, `POST /api/payments/webhook`. Các nguy cơ cần quan tâm là SQL injection từ tham số lọc, lộ dữ liệu đơn hàng của người khác và webhook giả mạo. Nhóm muốn nhận feedback trên máy lập trình viên, chạy quét trên PR và kiểm chứng runtime trong staging.

### 12.1. Yêu cầu bài tập

1. Chọn tập file cần quét và nêu rõ những loại trừ có căn cứ.
2. Đề xuất **một lệnh Semgrep local**, một bước Semgrep CI và cách chạy CodeQL phù hợp để xem xét luồng dữ liệu.
3. Với mỗi nguy cơ, cho biết SAST có thể cung cấp gì và bằng chứng nào phải lấy bằng API/DAST.
4. Nêu hai tình huống khiến kết quả quét “không có cảnh báo” nhưng chưa đủ để phát hành.
5. Đề xuất quality gate và cách giải quyết khi có một finding được chứng minh là false positive.

### 12.2. Lời giải tham khảo

**Phạm vi:** quét route, middleware, service, repository, webhook handler, mã quản lý cấu hình và phần mã do dự án viết. Có thể loại trừ `node_modules` và build output khi đã quét được nguồn gốc tương ứng; ghi rõ rule và cách theo dõi dependency riêng.

**Local:** đặt quy tắc bảo mật dự án trong `.semgrep/security.yml`, sau đó chạy:

```bash
semgrep scan --config .semgrep/security.yml src/
```

**CI:** checkout commit PR, dùng cùng rule và bản CLI đã pin; tạo báo cáo SARIF/JSON và chặn các rule trọng yếu đã được kiểm chứng độ tin cậy. **CodeQL:** trích xuất toàn bộ backend liên quan, chạy các truy vấn data flow/taint thích hợp với JavaScript/TypeScript để xem đường HTTP input → query builder → DB sink; kiểm tra database hoàn tất, không chỉ đọc số alert.

| Đe dọa | Bằng chứng từ SAST | Bổ sung cần làm |
| --- | --- | --- |
| SQL injection trong tìm kiếm đơn | Phép nối SQL, đường taint vào đối số SQL text | Xem driver, tham số hóa; xác minh hành vi ở staging khi cần |
| Đọc đơn hàng vượt quyền | Cấu trúc route và nơi kiểm tra quyền/chủ sở hữu | Dùng hai tài khoản A, B và đơn hàng của A; B không được đọc |
| Webhook giả mạo | Nhánh mã xác minh chữ ký hoặc thiếu xác minh, so sánh signature | Gửi sự kiện giả với dữ liệu test; không thay đổi trạng thái thanh toán |

**Hai ví dụ khoảng trống:** (1) CI quét chỉ `frontend/` trong khi route và DB nằm tại `backend/`; (2) ZAP chỉ truy cập được trang đăng nhập hoặc quét bằng tài khoản admin, không bao phủ phân quyền giữa khách A/B. Cả hai không được ghi là đã xác minh toàn hệ thống.

**Quality gate:** chặn khi phân tích thất bại, phát hiện mới có tác động lớn đã được xác nhận, hoặc test phân quyền trọng yếu thất bại. Với cảnh báo sai, cung cấp bằng chứng kiểm tra nguồn–đích và biện pháp bảo vệ, tinh chỉnh rule hoặc giới hạn ngoại lệ, gắn người phụ trách và thêm ca âm tính để tránh cảnh báo lặp lại.

## 13. Những lỗi cấu hình thường gặp

| Biểu hiện | Nguyên nhân khả dĩ | Cách khắc phục |
| --- | --- | --- |
| Semgrep không nhận diện một loại file | Ngôn ngữ không được cấu hình, file bị ignore, version parser không hỗ trợ | Kiểm tra danh sách file/quy tắc và lỗi parser |
| CI không tìm thấy `.semgrep/security.yml` | Không checkout đúng mã, path sai hoặc file chưa commit | Kiểm tra nhánh/commit và đường dẫn từ root job |
| Cùng đoạn code có alert local nhưng không có trên CI | Khác phạm vi, rule, version hoặc ignore | So sánh đầu vào của hai lượt quét, không đoán từ màu xanh của job |
| Semgrep fail trên nhiều finding cũ | `--error` chặn mọi finding thuộc bộ rule quét | Phân loại tồn đọng, thiết kế baseline/gate chính xác |
| CodeQL tạo database lỗi | Sai ngôn ngữ, thiếu dependency/build, extractor không hỗ trợ | Kiểm tra log extract/build và cấu hình ngôn ngữ |
| CodeQL scan thành công nhưng upload không có alert | Chưa có quyền code scanning, thiếu tích hợp hoặc kết quả không có alert | Phân biệt upload lỗi với phân tích không có finding |
| Kết quả quá nhiều cảnh báo sai | Rule rộng, không hiểu framework, code sinh hoặc chính sách dự án | Bổ sung test âm tính, mô hình wrapper, thu hẹp phạm vi có căn cứ |
| Quét quá chậm trên PR | Scan dependencies/build output, truy vấn quá rộng, giới hạn runner | Quét nhanh trên PR, quét sâu theo lịch hoặc thay đổi quan trọng |
| ZAP không kiểm tra được API sau đăng nhập | Chưa cấu hình session/token, không có dữ liệu hoặc route cần nhiều bước | Tạo tài khoản giả, khám phá endpoint và kiểm thử nghiệp vụ |

## 14. Checklist đưa quét SAST vào nhóm phát triển

- [ ] Đã xác định **mục tiêu quét, ngôn ngữ, framework, ranh giới bảo mật** và người chịu trách nhiệm.
- [ ] Local và CI sử dụng **cùng bộ quy tắc nội bộ**, phạm vi file có căn cứ và phiên bản scanner được quản lý.
- [ ] Có lệnh Semgrep quét nhanh trên máy và lệnh/step tương ứng trong CI.
- [ ] Đã xác định khi nào cần **CodeQL** và cấu hình đúng extraction/build/query suite cho ngôn ngữ.
- [ ] Có ca dương tính và âm tính để xác minh chất lượng rule; hiểu giới hạn của phân tích nội hàm và liên hàm.
- [ ] Đã quản lý các loại trừ, baseline, suppression và finding tồn đọng với lý do kiểm toán được.
- [ ] Kết quả quét gắn được với commit, phiên bản, ruleset, đường dẫn, dòng và thời điểm chạy.
- [ ] Pipeline phân biệt **scan thành công**, **có finding**, **không có finding** và **analysis incomplete**.
- [ ] Chính sách gate không đánh đồng mọi WARNING với lỗ hổng đã xác nhận.
- [ ] Runner và token dùng quyền tối thiểu; PR không tin cậy không được truy cập production secrets.
- [ ] Báo cáo JSON/SARIF được lưu và chia sẻ đúng quyền; log không làm lộ token hoặc dữ liệu nhạy cảm.
- [ ] Có quy trình đọc finding, xác minh source–sink, xử lý false positive và kiểm thử hồi quy.
- [ ] Có kế hoạch kiểm thử API và **DAST/ZAP trên staging được phép** cho những vấn đề cần bằng chứng runtime.
- [ ] Các thay đổi về rule, phiên bản, phạm vi và chính sách gate được review như code ứng dụng.

**Ghi nhớ:** quét SAST trên máy lập trình viên giúp phát hiện và sửa sớm; quét trong CI giữ cho việc kiểm tra **lặp lại, truy vết được và áp dụng cùng chính sách**. Semgrep phù hợp để bắt đầu với các quy tắc rõ ràng, CodeQL hữu ích cho phân tích sâu các quan hệ và đường dữ liệu, còn ZAP bổ sung bằng chứng từ ứng dụng đang chạy. Một pipeline bảo mật có giá trị khi **phân tích đúng mã, báo cáo đúng phạm vi, xác minh đúng ngữ cảnh và xử lý kết quả tới nơi**.
