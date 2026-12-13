# Xử lý phát hiện trùng khi nhập nhiều nguồn báo cáo

Một dự án thường chạy nhiều công cụ kiểm tra mã: static analyzer, security scanner, linter, dependency scanner và các rule nội bộ. Nhiều công cụ có thể phát hiện cùng một vấn đề tại một vị trí hoặc cùng một nguyên nhân. Một scanner cũng có thể xuất lại finding qua nhiều lần chạy, nhiều job hoặc nhiều report. Nếu hệ thống nhập tất cả bản ghi như những vấn đề độc lập, số finding sẽ bị phóng đại, dashboard mất độ tin cậy và lập trình viên có thể phải xử lý cùng một lỗi nhiều lần.

Khử trùng lặp (deduplication) là quá trình nhận diện các bản ghi mô tả cùng một vấn đề và liên kết chúng thành một finding chuẩn (canonical finding). Mục tiêu là có một vấn đề để quản lý, đồng thời vẫn giữ tất cả bằng chứng từ các scanner và lần phân tích đã phát hiện nó. Không nên xóa report gốc hoặc gộp mọi cảnh báo có nội dung giống nhau: hai finding có thể liên quan nhưng vẫn là hai rủi ro khác nhau.

Trong continuous inspection, dedup cần cân bằng giữa hai lỗi:

- **False duplicate:** gộp hai vấn đề khác nhau thành một, khiến một rủi ro bị che khuất.
- **Missed duplicate:** không nhận ra các bản ghi cùng vấn đề, làm số lượng finding và công việc xử lý bị nhân lên.

Vì vậy, hệ thống nên phân biệt bản ghi trùng chính xác, finding có khả năng trùng và finding chỉ liên quan. Chỉ tự động gộp khi có đủ bằng chứng; trường hợp chưa chắc chắn cần giữ riêng hoặc đưa vào nhóm review.

## 1. Vì sao nhiều nguồn tạo ra finding trùng?

Một repository có thể chạy nhiều analyzer trong cùng pipeline hoặc trên các giai đoạn khác nhau. Sự chồng lấn có thể xuất hiện theo nhiều cách:

- Hai scanner phát hiện cùng một lỗi, ví dụ luồng dữ liệu không được kiểm tra trước khi truy vấn database.
- Một scanner phát hiện cùng vấn đề qua hai rule có mô tả gần nhau.
- Một finding được xuất trong SARIF và một report JSON/XML riêng của cùng công cụ.
- Cùng report được upload lại sau khi job retry.
- Cùng commit được phân tích ở pipeline PR, pipeline nhánh chính và lịch chạy định kỳ.
- Một project/module được phân tích ở cấp module và cấp repository.
- Một finding được phát hiện lại sau khi code dịch chuyển dòng hoặc đổi tên file.
- Một adapter chuyển đổi report tạo bản ghi mới nhưng không giữ source finding ID.

Ví dụ, scanner bảo mật nhận diện một chuỗi bí mật được hard-code tại `PaymentClient.java`, trong khi scanner quy tắc nội bộ cũng cảnh báo literal có dạng credential tại cùng dòng. Nếu hai bản ghi được tính riêng, dashboard báo hai finding dù nhóm chỉ cần điều tra một đoạn code và một nguyên nhân.

Ngược lại, cùng một file có thể chứa hai credential khác nhau ở hai dòng. Cùng rule và cùng severity không có nghĩa chúng là một vấn đề. Dedup phải xét identity và ngữ cảnh, không chỉ dựa vào số lượng hoặc thông điệp.

## 2. Phân biệt duplicate, related và duplicate code

Ba khái niệm thường bị nhầm:

| Khái niệm | Ý nghĩa | Cách xử lý |
|---|---|---|
| Duplicate finding | Nhiều report mô tả cùng một vấn đề tại cùng vị trí/nguyên nhân | Liên kết về một canonical finding, giữ các source records |
| Related findings | Các finding có liên hệ về nguyên nhân, luồng dữ liệu, component hoặc rule nhưng cần xử lý riêng | Liên kết bằng quan hệ `related_to`, không gộp identity |
| Code duplication | Nhiều đoạn source code giống hoặc gần giống nhau | Là một loại finding về metric/maintainability; bản thân nó không phải cơ chế dedup finding |

Ví dụ:

- Hai scanner phát hiện cùng một mật khẩu hard-coded trong cùng literal: có thể là duplicate finding.
- Một source location truyền dữ liệu không tin cậy tới hai sink khác nhau: có thể là hai finding liên quan, vì mỗi sink tạo một đường khai thác riêng.
- Hai đoạn code sao chép cùng một logic: scanner duplication có thể tạo một finding về code duplication; không có nghĩa mọi finding khác trên hai đoạn code phải gộp.

Dedup finding quản lý danh tính vấn đề. Code duplication đo sự lặp lại của mã nguồn. Không dùng metric duplication để quyết định canonical identity của các issue khác loại.

## 3. Mô hình dữ liệu: source finding và canonical finding

Để không mất provenance, nên tách bản ghi do công cụ tạo ra khỏi finding chuẩn mà nhóm quản lý.

**Source finding** là bản ghi nguyên gốc trong một report cụ thể. Nó thuộc về một tool, rule, run, commit và location. Source finding nên được lưu bất biến hoặc chỉ bổ sung metadata import, không ghi đè nội dung gốc.

**Canonical finding** là thực thể quản lý vấn đề sau khi hệ thống xác định một hoặc nhiều source finding cùng mô tả một vấn đề. Nó có identity ổn định hơn, trạng thái quản lý, owner và liên kết tới các source finding.

```mermaid
flowchart TD
    A[Scanner A report] --> D[Normalize và candidate matching]
    B[Scanner B report] --> D
    C[Scanner C report] --> D
    D --> E{Cùng một vấn đề?}
    E -- Có, độ tin cậy cao --> F[Canonical finding hiện có]
    E -- Chưa chắc --> G[Review group / giữ riêng]
    E -- Không --> H[Canonical finding mới]
    F --> I[Giữ source records và provenance]
    G --> I
    H --> I
    I --> J[Quality Gate và dashboard]
```

Một canonical finding có thể có một hoặc nhiều source finding. Một source finding không nên bị liên kết đồng thời vào nhiều canonical finding đang hoạt động, trừ khi mô hình dữ liệu có lý do và quy tắc rõ ràng cho trường hợp split.

### Ví dụ cấu trúc khái niệm

```yaml
canonical_finding:
  id: CF-2026-00182
  repository: payment-service
  rule_family: hardcoded-credential
  location:
    path: src/main/java/com/example/PaymentClient.java
    symbol: PaymentClient.configure
  status: open
  source_findings:
    - source: scanner-a
      run_id: run-184
      native_id: SEC-991
      fingerprint: "source-fingerprint-a"
    - source: scanner-b
      run_id: run-184
      native_id: JAVA-204
      fingerprint: "source-fingerprint-b"
  first_seen_commit: "<commit-sha>"
  last_seen_commit: "<commit-sha>"
```

Đây là ví dụ schema nội bộ, không phải chuẩn SARIF hoặc schema của một sản phẩm. ID, rule family, path và fingerprint thực tế cần được tạo từ dữ liệu đã xác minh.

## 4. Giữ nguyên provenance của từng nguồn

Khi gộp các source finding thành một canonical finding, cần giữ thông tin cho biết vấn đề được phát hiện bởi công cụ nào và trong lần chạy nào.

Thông tin nên lưu cho mỗi source finding:

- Tên scanner/tool và version.
- Rule ID gốc, rule version và profile nếu có.
- Report ID, run ID và thời điểm tạo.
- Repository, branch/ref, commit SHA và module.
- Native finding ID và fingerprint do scanner cung cấp.
- Message, severity, location và related locations gốc.
- Report artifact URI/digest hoặc reference để truy xuất report.
- Kết quả import, mapping và trạng thái baseline từ nguồn.

Provenance giúp trả lời: scanner nào phát hiện trước, scanner nào bổ sung bằng chứng, rule nào bị ảnh hưởng và vì sao finding được gộp. Nếu chỉ giữ một message sau khi merge, nhóm có thể mất bằng chứng hữu ích từ các scanner khác.

Không nên chọn một nguồn làm “đúng tuyệt đối” cho mọi trường. Ví dụ, scanner A có thể có location chính xác hơn, scanner B có thể có severity taxonomy chi tiết hơn, còn scanner C cung cấp code flow. Giữ các giá trị gốc và xác định quy tắc chọn giá trị hiển thị ở canonical layer.

## 5. Chuẩn hóa dữ liệu trước khi so khớp

Hai report có thể mô tả cùng một finding nhưng dùng cách biểu diễn khác nhau. Trước khi so khớp, cần chuẩn hóa các trường có thể so sánh.

### Repository và revision

- Chuẩn hóa repository/project identity; tránh so sánh hai project chỉ vì tên hiển thị giống nhau.
- Gắn report với commit SHA và branch/ref.
- Phân biệt finding ở cùng commit với finding trên các branch khác nhau.
- Không gộp finding của fork hoặc repository khác chỉ vì path và rule giống nhau.

### File path và module

- Chuẩn hóa path tương đối theo repository root.
- Dùng `/` làm separator trong identity nội bộ.
- Chuẩn hóa prefix workspace như `C:\agent\_work\...` hoặc `/home/runner/work/...` về repository-relative path bằng mapping có kiểm soát.
- Giữ đúng casing nếu hệ thống build phân biệt chữ hoa/chữ thường.
- Phân biệt source file, generated file và file trong module khác.
- Xử lý rename/move bằng SCM metadata khi có thể.

Không xóa tên module khỏi identity nếu cùng một relative path có thể xuất hiện ở nhiều module hoặc package khác nhau. Path `src/main/java/Config.java` trong hai module không nhất thiết chỉ cùng một file.

### Rule và loại vấn đề

- Giữ rule ID gốc của từng tool.
- Có bảng mapping được quản lý giữa rule ID và rule family nội bộ.
- Chuẩn hóa taxonomy như reliability, security, maintainability hoặc style.
- Không gộp chỉ vì hai rule có title gần giống.
- Version hóa mapping vì rule có thể thay đổi phạm vi phát hiện qua các phiên bản.

### Location và symbol

- Chuẩn hóa start/end line và column nếu có.
- Thu thập tên class, method, function hoặc symbol khi scanner cung cấp.
- Dùng code context hoặc token hash nếu có thể tạo ổn định.
- Không phụ thuộc duy nhất vào line number vì thêm dòng hoặc format code có thể làm location dịch chuyển.

## 6. Thiết kế identity và fingerprint

Dedup đáng tin cậy cần một cách xác định “cùng một vấn đề”. Không có một công thức duy nhất phù hợp mọi loại finding, nhưng có thể dùng nhiều lớp identity.

### Native fingerprint

Ưu tiên giữ fingerprint ổn định do scanner cung cấp, ví dụ SARIF `partialFingerprints` hoặc native issue key. Fingerprint có thể giúp nhận diện finding qua các lần chạy của cùng công cụ.

Tuy nhiên, fingerprint giữa hai scanner khác nhau thường không thể so sánh trực tiếp. Hai công cụ có thể dùng thuật toán khác nhau, nên cùng một vấn đề vẫn có hai fingerprint khác nhau. Ngược lại, fingerprint của một scanner có thể trùng trong trường hợp rule hoặc vị trí không đủ phân biệt.

### Canonical identity

Hệ thống có thể tạo canonical identity dựa trên tổ hợp:

- Repository identity.
- Module/component identity.
- Rule family hoặc loại vấn đề đã mapping.
- Repository-relative path.
- Symbol hoặc vùng mã liên quan.
- Code context/token fingerprint.
- Sink/source hoặc resource identity nếu finding có luồng dữ liệu.

Không nên dùng severity, message text hoặc line number đơn lẻ làm canonical identity. Severity có thể khác giữa scanner; message có thể thay đổi theo ngôn ngữ; line number dễ dịch chuyển.

### Các mức matching

| Mức | Bằng chứng | Hành động |
|---|---|---|
| Exact | Cùng source native ID hoặc cùng fingerprint trong cùng tool/run scope | Idempotent upsert vào cùng source record |
| High confidence | Cùng repository/module, rule family tương thích, location/symbol/context khớp mạnh | Tự động liên kết với canonical finding |
| Medium confidence | Path và rule gần nhau nhưng location/context hoặc semantics chưa đủ chắc | Tạo candidate group để review; chưa gộp trạng thái |
| Low confidence | Chỉ giống message, severity hoặc file | Giữ riêng; không tự động gộp |

Đặt ngưỡng matching theo loại finding. Với secret hoặc security issue, false merge có thể che một credential khác; nên yêu cầu bằng chứng chính xác về token/context. Với finding style đơn giản, cùng rule, cùng symbol và cùng vùng có thể đủ để matching tự động.

## 7. Thuật toán candidate matching theo từng bước

Một pipeline dedup có thể thực hiện theo thứ tự:

1. **Validate report:** xác nhận schema, tool metadata, repository và commit.
2. **Tạo source record:** lưu finding gốc với report/run identity để import có thể retry.
3. **Normalize:** chuẩn hóa repository, path, module, rule mapping, location và symbol.
4. **Exact lookup:** tìm source finding đã nhập trước đó theo native ID/fingerprint và run scope.
5. **Candidate search:** tìm canonical finding cùng repository/module, rule family và path hoặc symbol lân cận.
6. **Score evidence:** so sánh location, code context, symbol, data flow, fingerprint và commit relationship.
7. **Classify:** exact/high confidence, medium confidence, related hoặc independent.
8. **Link or create:** liên kết source record với canonical finding phù hợp, tạo review group hoặc tạo canonical finding mới.
9. **Reconcile:** cập nhật last-seen, source coverage, severity evidence và status theo policy.
10. **Audit:** ghi lại quyết định matching, thuật toán/version, bằng chứng và thay đổi trạng thái.

### Không dùng một ngưỡng điểm cho mọi loại rule

Có thể xây dựng scoring model, nhưng cần rule-specific features. Ví dụ, với hard-coded secret, giá trị token đã được che hoặc hash an toàn có thể là bằng chứng mạnh; với complexity, identity có thể dựa vào symbol và method body; với taint analysis, source/sink pair và data-flow path quan trọng hơn line overlap.

Nếu dữ liệu nhạy cảm, không lưu plaintext secret vào fingerprint hoặc canonical record. Dùng fingerprint không thể đảo ngược theo thiết kế bảo mật, đồng thời giới hạn quyền truy cập bằng chứng gốc.

## 8. Ví dụ: hai scanner phát hiện cùng một vấn đề

Giả sử scanner bảo mật A và scanner nội bộ B đều phát hiện literal credential trong cùng method.

| Thuộc tính | Scanner A | Scanner B |
|---|---|---|
| Rule ID | `SEC-SECRET-01` | `JAVA-CONFIG-12` |
| Rule family mapping | `hardcoded-credential` | `hardcoded-credential` |
| File | `PaymentClient.java` | `PaymentClient.java` |
| Line | 84 | 85 |
| Symbol | `configure` | `configure` |
| Message | Credential literal được phát hiện | Giá trị cấu hình nhạy cảm được hard-code |
| Fingerprint | `fp-a...` | `fp-b...` |

Hai line khác nhau một dòng có thể do scanner đếm vùng bắt đầu khác nhau hoặc một scanner trỏ vào literal, scanner kia trỏ vào lời gọi sử dụng literal. Nếu code context và symbol cho thấy cả hai cùng tham chiếu một giá trị, hệ thống có thể liên kết hai source records với một canonical finding.

Canonical finding giữ cả hai rule IDs và locations gốc. UI có thể hiển thị một vị trí chính, đồng thời cho phép mở evidence từ từng scanner. Quality Gate đếm một vấn đề duy nhất ở canonical layer, nhưng vẫn biết hai nguồn đã phát hiện nó.

### Trường hợp không nên gộp

Nếu method chứa hai token khác nhau tại hai literal riêng, dù cùng file, cùng rule family và cùng severity, chúng phải là hai canonical finding. Gộp theo `file + rule family` sẽ che mất một credential.

## 9. Finding liên quan nhưng không phải duplicate

Một số finding có quan hệ nguyên nhân hoặc luồng dữ liệu nhưng cần được quản lý riêng.

Ví dụ, một request parameter không được validate được truyền tới hai sink: một SQL query và một shell command. Scanner có thể báo cùng source location cho cả hai luồng. Chúng liên quan vì cùng nguồn dữ liệu, nhưng hậu quả và remediation khác nhau. Nếu gộp thành một finding, sửa một sink có thể khiến finding canonical đóng dù sink còn lại vẫn tồn tại.

Hệ thống nên hỗ trợ các quan hệ:

- `duplicate_of`: source record hoặc canonical finding trùng với finding chuẩn.
- `related_to`: có quan hệ nhưng vẫn là vấn đề riêng.
- `same_root_cause`: nhiều finding xuất phát từ một nguyên nhân gốc, nhưng vẫn có thể cần remediation riêng.
- `supersedes`: finding mới thay thế record cũ theo migration hoặc rule change.
- `split_from`: một canonical finding trước đây được tách thành nhiều vấn đề độc lập sau khi review.

Tên quan hệ là mô hình khái niệm; chọn schema nhất quán với hệ thống. Không dùng `duplicate_of` để biểu diễn mọi loại liên quan.

## 10. Xử lý cùng finding qua nhiều lần chạy và retry

Dedup không chỉ là hợp nhất nhiều scanner. Một report có thể được nhập lại do retry, webhook lặp hoặc pipeline chạy lại.

### Idempotent import

Import cần có tính idempotent: gửi lại cùng report/run không tạo thêm source finding hoặc canonical finding mới.

Một khóa idempotency có thể dựa trên:

- Repository/project ID.
- Tool ID và tool version.
- Analysis run ID hoặc report digest.
- Native finding ID/fingerprint.
- Commit SHA và branch/ref theo scope.

Nếu không có run ID ổn định, có thể dùng digest report cộng với metadata nguồn. Tuy nhiên, report có timestamp hoặc thứ tự result thay đổi có thể tạo digest khác; khi đó cần native identity và normalized payload để chống trùng.

### Retry và partial import

- Ghi nhận trạng thái từng report và batch.
- Upsert theo source identity, không insert mới vô điều kiện.
- Dùng transaction hoặc checkpoint để tránh một phần import bị nhân đôi khi retry.
- Chỉ đánh dấu report hoàn tất sau khi mọi batch bắt buộc đã xử lý.
- Giữ lỗi theo finding để có thể retry phần thất bại mà không nhân đôi phần thành công.

### Cùng commit ở nhiều pipeline

PR pipeline và main branch pipeline có thể phân tích cùng một commit. Đây có thể là hai run khác nhau nhưng không nhất thiết là hai vấn đề. Lưu run riêng, sau đó liên kết source findings về cùng canonical finding trong cùng repository/revision scope. Không xóa thông tin lần chạy nào đã phát hiện.

## 11. Xử lý finding khi code di chuyển hoặc thay đổi

Finding có thể thay đổi vị trí do thêm dòng, format, rename file hoặc refactor. Dedup nên dùng nhiều tín hiệu để duy trì identity:

- SCM rename/copy detection.
- Symbol identity hoặc qualified method name.
- Fingerprint từ token/context.
- Code region overlap sau khi ánh xạ diff.
- Rule family và semantics của finding.
- Relationship giữa commit cũ và commit mới.

Nếu chỉ dựa vào line number, một finding tại dòng 100 có thể bị xem là biến mất và một finding tại dòng 110 bị xem là mới sau khi thêm 10 dòng phía trên. Nếu fingerprint quá rộng, hai lỗi khác nhau trong cùng method có thể bị gộp. Cần kiểm tra lại candidate khi code thay đổi lớn.

### Baseline state và lifecycle state

Phân biệt:

- **Baseline state:** finding mới, không đổi, cập nhật hoặc không còn xuất hiện so với mốc phân tích.
- **Lifecycle state:** finding đang mở, đang xử lý, fixed, accepted risk, false positive hoặc closed.

Một finding có thể `unchanged` so với baseline nhưng vẫn đang `open`. Một finding không xuất hiện ở lần chạy hiện tại chưa chắc đã `fixed` nếu scanner không chạy đủ hoặc report bị thiếu. Không dùng dedup để tự đóng issue chỉ vì một nguồn không còn phát hiện nó.

## 12. Quy tắc hợp nhất dữ liệu vào canonical finding

Khi nhiều source records được liên kết, hệ thống cần xác định trường nào được tổng hợp và trường nào giữ riêng.

| Trường | Cách xử lý gợi ý |
|---|---|
| Canonical ID | Ổn định, không phụ thuộc scanner cụ thể |
| Source rule IDs | Giữ tất cả rule IDs và tool nguồn |
| Title/message | Dùng mô tả canonical đã review; lưu message gốc từng nguồn |
| Location | Chọn primary location có bằng chứng tốt nhất; giữ related/source locations |
| Severity | Giữ severity gốc từng nguồn; áp dụng policy mapping có giải thích cho canonical severity |
| First seen | Thời điểm sớm nhất được xác nhận trong lịch sử còn tin cậy |
| Last seen | Thời điểm mới nhất một nguồn xác nhận finding còn tồn tại |
| Fingerprints | Giữ fingerprint theo từng tool; có thể thêm canonical fingerprint riêng |
| Status | Quản lý tại canonical layer nhưng đồng bộ theo policy; không ghi đè trạng thái nguồn không rõ nghĩa |
| Owner | Owner theo repository/module hoặc người được phân công, không lấy tùy tiện từ scanner |
| Evidence | Giữ report/run references và code flow của từng nguồn |

### Không lấy severity cao nhất một cách máy móc

Chọn mức nghiêm trọng cao nhất có thể là chính sách an toàn cho một số trường hợp, nhưng cũng có thể làm sai lệch khi các scanner dùng thang severity khác nhau hoặc rule scope khác nhau. Trước khi tổng hợp, cần mapping về taxonomy chung có định nghĩa. Giữ cả severity gốc, confidence và context. Nếu hai scanner đánh giá khác nhau, hiển thị chênh lệch để reviewer hiểu thay vì chỉ ghi một số không giải thích.

### Primary location

Primary location nên được chọn theo độ chính xác và mức hữu ích cho developer: vị trí sink, token, biểu thức vi phạm hoặc vùng mã có thể sửa. Những location khác được giữ như related locations. Không bỏ vị trí scanner còn lại sau khi chọn primary.

## 13. Đồng bộ trạng thái và ngoại lệ

Exception hoặc suppression có thể được tạo từ một source finding nhưng ảnh hưởng tới canonical finding. Cần quy định rõ phạm vi:

- Nếu exception áp dụng cho cùng một vấn đề, canonical layer có thể hiển thị một exception và liên kết tới các source findings liên quan.
- Nếu exception chỉ áp dụng cho một rule/tool cụ thể, không tự động suppress finding từ scanner khác khi chúng kiểm tra điều kiện rộng hơn.
- Nếu finding được xác nhận false positive ở một scanner, không mặc định các scanner khác cũng false positive.
- Nếu exception hết hạn, canonical finding phải quay lại policy theo đúng scope và thời điểm.
- Nếu một source finding không còn xuất hiện nhưng source khác vẫn phát hiện, canonical finding vẫn mở.
- Nếu tất cả nguồn liên quan không còn phát hiện, chỉ đóng sau khi phân tích đầy đủ trên đúng commit và áp dụng lifecycle policy.

Mọi thao tác merge, split, suppress, accept risk hoặc close cần có audit record. Ghi rõ người thực hiện, lý do, source records bị ảnh hưởng và thuật toán/rule mapping version.

## 14. Dedup trong Quality Gate và dashboard

Nếu gate đếm raw source records, một vấn đề được ba scanner phát hiện có thể bị tính thành ba finding. Nếu gate đếm canonical findings, một vấn đề được tính một lần nhưng vẫn giữ nguồn evidence.

Nên phân biệt các chỉ số:

| Metric | Đếm gì | Dùng để làm gì |
|---|---|---|
| Raw source findings | Tổng bản ghi từ tất cả report | Đánh giá độ phủ scanner và kiểm tra import |
| Unique canonical findings | Số vấn đề sau dedup | Theo dõi backlog và Quality Gate |
| Duplicate source records | Số source records được liên kết vào finding đã có | Đánh giá mức overlap giữa scanner/report |
| Related findings | Số finding có quan hệ nhưng vẫn độc lập | Phân tích nhóm nguyên nhân hoặc component |
| Unresolved duplicate candidates | Candidate chưa đủ bằng chứng để gộp | Theo dõi công việc review dedup |
| Import errors/partial records | Report hoặc finding chưa nhập đầy đủ | Đánh giá độ tin cậy của dữ liệu |

Dashboard nên cho phép drill down từ canonical finding tới các source reports. Khi trình bày số finding duy nhất, ghi rõ phương pháp dedup và trạng thái dữ liệu. Nếu một nguồn bị lỗi import, số lượng canonical có thể thấp giả tạo; cần hiển thị coverage/import completeness bên cạnh.

### Quality Gate cần dùng dữ liệu nào?

Với policy “không có issue mới nghiêm trọng”, thường nên đánh giá canonical findings đã được chuẩn hóa và có matching confidence đủ cao. Tuy nhiên, không bỏ qua raw findings chưa được dedup chắc chắn. Có thể đưa candidate chưa giải quyết vào trạng thái review hoặc policy riêng để tránh false merge che vấn đề.

Gate cũng cần phân biệt `Failed` với `Not evaluated`. Nếu một scanner bắt buộc không gửi report, hệ thống không thể kết luận không có finding chỉ dựa trên những scanner còn lại.

## 15. Multi-module, generated code và dependency findings

Các cấu trúc repository phức tạp làm dedup khó hơn:

### Multi-module

Cùng relative path có thể tồn tại trong hai module. Canonical identity cần có module/component identity hoặc project sub-scope. Không gộp hai finding chỉ vì path và line giống nhau.

### Generated code

Một finding có thể xuất hiện trong generated source và source template. Chúng có thể cùng một nguyên nhân nhưng location và remediation khác nhau. Nếu lỗi cần sửa trong template, có thể tạo quan hệ `same_root_cause` hoặc canonical finding trỏ tới template làm primary location, đồng thời giữ generated location làm evidence. Không gộp tự động nếu chưa xác minh nguồn sinh.

### Dependency findings

Một dependency version dễ bị phát hiện bởi nhiều scanner. Identity nên xét package URL (purl), ecosystem, version, advisory/CVE, component scope và artifact/image. Cùng CVE ở hai image hoặc hai version khác nhau có thể là hai finding riêng. Một dependency được dùng ở nhiều module có thể cần một canonical issue cấp repository với các affected locations, hoặc các issue riêng theo khả năng nâng cấp độc lập.

### Secret findings

Không lưu giá trị secret rõ trong canonical identity, message hoặc dashboard. Dùng fingerprint an toàn, che nội dung và hạn chế quyền xem evidence. Hai token khác nhau trong cùng file phải giữ thành hai finding riêng ngay cả khi cùng rule family.

## 16. Ví dụ: cùng một dependency vulnerability từ hai nguồn

Giả sử SCA scanner và container scanner cùng phát hiện thư viện `example-json` phiên bản `1.2.0` có advisory `CVE-20XX-1234`.

Trước khi gộp, kiểm tra:

- Package URL/ecosystem và version có giống nhau không?
- Artifact/container digest và module có cùng phạm vi không?
- Advisory ID có cùng không?
- Một scanner đang báo dependency trong lockfile, scanner kia báo dependency thực sự có trong image nào?
- Có version khác nhau hoặc bản vá được áp dụng ở một artifact nhưng chưa áp dụng ở artifact khác không?

Nếu cùng component/version và cùng release artifact, hai source records có thể liên kết thành một canonical finding với evidence từ SCA và container scan. Nếu cùng package name nhưng khác version hoặc khác image release, cần giữ riêng hoặc nhóm theo component tùy policy.

Sau khi nâng dependency và build image mới, scanner SCA có thể không còn báo nhưng image cũ vẫn tồn tại trong registry. Canonical finding cho image cũ chưa thể đóng chỉ vì report từ source tree đã sạch. Lifecycle cần theo dõi cả artifact đang được triển khai.

## 17. Quản lý thay đổi thuật toán dedup

Rule mapping, path normalization và fingerprint algorithm có thể thay đổi theo thời gian. Thay đổi này có thể làm số canonical findings tăng/giảm mà không có source code thay đổi.

Khi nâng cấp thuật toán:

1. Version hóa normalization rules, rule-family mapping và matching algorithm.
2. Chạy thử trên snapshot report đã lưu.
3. So sánh số canonical, số source records, số duplicate candidates và số finding bị split/merge.
4. Review mẫu false merge và missed duplicate.
5. Lưu mapping từ canonical ID cũ sang ID mới nếu cần.
6. Không xóa audit history của merge/split trước đó.
7. Triển khai theo phạm vi nhỏ và theo dõi dashboard/gate.

Nếu một canonical finding bị phát hiện là đã gộp nhầm hai vấn đề, cần hỗ trợ split thành hai canonical findings, gán lại source records và khôi phục status/owner/exception phù hợp. Nếu hai canonical findings được xác nhận là cùng một vấn đề, merge chúng nhưng giữ redirect hoặc alias từ ID cũ để liên kết issue tracker và lịch sử.

## 18. Kiểm thử chất lượng dedup

Dedup là logic có thể ảnh hưởng đến số finding bị chặn bởi Quality Gate, vì vậy cần kiểm thử bằng bộ dữ liệu có ground truth đã review.

Các nhóm test:

- **Exact duplicate:** cùng report được nhập lại không tạo bản ghi mới.
- **Cross-tool duplicate:** hai scanner phát hiện cùng issue được liên kết đúng.
- **Near duplicate:** location dịch chuyển vài dòng nhưng cùng code context.
- **Distinct same-rule:** hai vấn đề khác nhau trong cùng file không bị gộp.
- **Related not duplicate:** source chung nhưng sink hoặc hậu quả khác nhau vẫn tách.
- **Rename/move:** finding theo file di chuyển được nhận diện theo SCM mapping khi đủ bằng chứng.
- **Multi-module:** cùng path tương đối trong hai module không bị gộp nhầm.
- **Retry/partial import:** retry không nhân đôi records và không làm mất batch.
- **Rule mapping change:** version mapping mới không âm thầm đổi identity.
- **Exception propagation:** exception một nguồn không suppress finding độc lập từ nguồn khác.
- **Missing source:** scanner bắt buộc không gửi report làm trạng thái thành Not evaluated/Error.

### Đo precision và recall

Với tập cặp finding đã được con người gán nhãn duplicate hoặc distinct:

- **Precision** đo tỷ lệ cặp được hệ thống gộp mà thực sự là duplicate.
- **Recall** đo tỷ lệ cặp duplicate thực sự mà hệ thống nhận diện được.

\[
Precision = \frac{TP}{TP + FP}
\qquad
Recall = \frac{TP}{TP + FN}
\]

Trong đó `TP` là cặp duplicate được nhận diện đúng, `FP` là cặp khác nhau bị gộp nhầm, và `FN` là cặp duplicate bị bỏ sót. Với Quality Gate, false merge thường có rủi ro cao vì có thể che một vấn đề; do đó có thể ưu tiên precision cao và đưa candidate chưa chắc chắn cho review. Cần theo dõi cả hai chỉ số, không tối ưu một chỉ số đơn lẻ.

## 19. Vận hành và quan sát pipeline dedup

Ngoài metric chất lượng matching, cần theo dõi hoạt động ingest:

- Số report nhận được theo scanner, repository và run.
- Số report hợp lệ, bị từ chối, nhập một phần hoặc thiếu metadata.
- Số source findings và canonical findings.
- Số duplicate được tự động liên kết, số candidate chờ review và số merge/split thủ công.
- Thời gian xử lý report, độ trễ từ scan đến dashboard.
- Tỷ lệ import retry và lỗi theo định dạng/tool version.
- Tỷ lệ source records không có canonical mapping.
- Tỷ lệ false merge được phát hiện qua review hoặc reopen.
- Phiên bản normalization, mapping và matching algorithm đang chạy.

Khi số canonical findings giảm đột ngột, không mặc định chất lượng mã đã tốt hơn. Có thể report thiếu, scanner không chạy, path mapping thay đổi hoặc thuật toán dedup mới gộp quá rộng. Đối chiếu raw counts và import completeness trước khi kết luận.

## 20. Những lỗi thường gặp khi khử trùng lặp

1. **Gộp theo message text:** nội dung giống nhau nhưng có thể là hai vấn đề khác nhau.
2. **Gộp theo file và rule:** che nhiều occurrence độc lập trong cùng file.
3. **Chỉ dùng line number:** finding bị nhân đôi khi code dịch chuyển.
4. **So fingerprint giữa các tool:** fingerprint khác thuật toán không thể mặc định so trực tiếp.
5. **Xóa source records sau merge:** mất provenance và bằng chứng.
6. **Lấy severity cao nhất mà không mapping:** trộn các thang severity không tương thích.
7. **Gộp related findings:** một remediation làm finding đóng dù một sink hoặc component khác còn lỗi.
8. **Import retry bằng insert mới:** cùng report tạo nhiều bản ghi.
9. **Không tách module:** hai file cùng relative path bị gộp nhầm.
10. **Lan truyền exception quá rộng:** suppression của một scanner che finding độc lập.
11. **Đếm canonical mà không kiểm tra completeness:** report lỗi làm dashboard thấp giả tạo.
12. **Không version hóa thuật toán:** thay đổi số lượng finding không thể giải thích.
13. **Không hỗ trợ split:** phát hiện false merge nhưng không thể phục hồi hai vấn đề riêng.

## 21. Checklist triển khai dedup đa nguồn

### Dữ liệu và identity

- [ ] Source finding được lưu riêng, có native ID/fingerprint và report provenance.
- [ ] Canonical finding có ID ổn định và liên kết đến source records.
- [ ] Repository, commit, branch, module và artifact scope được chuẩn hóa.
- [ ] Rule IDs được mapping qua rule family có version.
- [ ] Path, symbol, location và code context được chuẩn hóa an toàn.
- [ ] Matching không phụ thuộc duy nhất vào message, severity hoặc line number.

### Matching và trạng thái

- [ ] Exact/high/medium/low confidence có hành động riêng.
- [ ] Candidate chưa chắc chắn không bị tự động gộp.
- [ ] Related findings có quan hệ riêng, không bị xem là duplicate.
- [ ] Import retry có tính idempotent.
- [ ] Rename, multi-module và generated code được xử lý có chủ đích.
- [ ] Merge/split có audit trail và giữ alias/history.
- [ ] Exception chỉ lan truyền trong đúng scope đã phê duyệt.

### Quality Gate và vận hành

- [ ] Dashboard phân biệt raw source, canonical, duplicate và related counts.
- [ ] Quality Gate xử lý candidate chưa chắc chắn theo policy rõ.
- [ ] Missing report/import error không bị coi là không có finding.
- [ ] Có test precision/recall trên bộ dữ liệu đã review.
- [ ] Có theo dõi import completeness, latency, retries và false merge.
- [ ] Matching algorithm và mapping version được ghi cùng kết quả.
- [ ] Có quy trình điều tra và khôi phục khi phát hiện false merge.

## 22. Nguyên tắc thực hành

- Lưu source findings và canonical findings thành hai lớp có liên kết.
- Giữ report, tool, rule, fingerprint, commit và run metadata của từng nguồn.
- Chuẩn hóa repository, module, path, rule family, symbol và location trước matching.
- Dùng native fingerprint trong phạm vi tool; không mặc định fingerprint giữa các scanner tương thích.
- Chỉ tự động gộp khi bằng chứng mạnh; đưa candidate chưa chắc chắn vào review.
- Phân biệt duplicate với related finding và code duplication.
- Làm import idempotent để retry không tạo bản ghi mới.
- Giữ severity, location và message gốc; canonical layer chỉ tổng hợp theo policy có giải thích.
- Không tự đóng finding khi một nguồn không còn báo hoặc report bị thiếu.
- Đo raw findings, unique canonical findings, duplicate candidates và import completeness riêng.
- Version hóa normalization, rule mapping và matching algorithm; hỗ trợ merge/split có audit.

Khử trùng lặp tốt giúp nhóm nhìn thấy số vấn đề thực sự cần xử lý mà không đánh mất bằng chứng từ các công cụ. Tách source finding khỏi canonical finding, chuẩn hóa identity, chỉ gộp khi có đủ bằng chứng và giữ trạng thái/provenance riêng giúp continuous inspection tránh đếm trùng nhưng vẫn bảo vệ các rủi ro độc lập. Khi kết hợp import idempotent, kiểm thử precision/recall và dashboard minh bạch, Quality Gate có thể dựa trên dữ liệu đáng tin cậy hơn.
