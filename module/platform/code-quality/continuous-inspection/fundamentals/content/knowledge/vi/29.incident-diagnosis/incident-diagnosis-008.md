# Phát hiện cũ tái xuất hiện sau đổi tên, refactor hoặc đổi định danh

Một finding đã được sửa và đóng có thể xuất hiện trở lại trong lần continuous inspection tiếp theo. Điều này không phải lúc nào cũng có nghĩa lỗi cũ đã quay lại. Finding có thể được scanner nhận diện lại vì file được đổi tên, code được di chuyển, cấu trúc refactor làm fingerprint thay đổi, rule hoặc analyzer được nâng cấp, project/module được đổi định danh hoặc trạng thái issue không được đồng bộ giữa các nhánh.

Ngược lại, finding xuất hiện với vị trí mới cũng có thể là một vấn đề thực sự tái phát: cùng một lỗi logic được viết lại ở nơi khác, bản sửa bị revert, một nhánh chưa nhận bản sửa hoặc refactor vô tình khôi phục đường code không an toàn. Vì vậy, không nên chỉ dựa vào issue key, file path hoặc dòng mã để kết luận đây là finding cũ hay mới.

Chẩn đoán đúng cần kết hợp danh tính finding, rule, code context, lịch sử commit, trạng thái lifecycle và bằng chứng phân tích trước/sau. Mục tiêu là xác định quan hệ giữa finding hiện tại với finding lịch sử, giữ nguyên audit trail và chọn cách xử lý phù hợp: xác nhận đã sửa, mở lại, liên kết trùng lặp, ghi nhận tái phát hoặc tạo finding mới.

## 1. Hiểu các trường hợp finding xuất hiện trở lại

Trước khi điều tra, cần thống nhất các khái niệm. Cùng một cảnh báo nhìn thấy trên dashboard có thể thuộc nhiều tình huống khác nhau.

| Trường hợp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Reopened finding | Finding cũ được mở lại vì vấn đề tương ứng vẫn tồn tại hoặc bản sửa không còn hiệu lực. | Issue được đánh dấu resolved nhưng scan mới xác nhận cùng code path vẫn vi phạm. |
| Recurrence/regression | Vấn đề đã được sửa, sau đó xuất hiện lại do thay đổi mới. | Commit sau revert bản sửa hoặc đưa lại đoạn code lỗi. |
| Duplicate finding | Hai bản ghi scanner mô tả cùng một vấn đề logic hoặc cùng root cause. | Một issue xuất hiện ở hai branch hoặc hai project mirror. |
| New finding | Vấn đề mới, dù có cùng rule và loại cảnh báo với issue cũ. | Một method khác được thêm cùng lỗi null handling. |
| Re-identified finding | Scanner không nối được identity cũ do rename/refactor/migration nên tạo key mới cho vấn đề có thể là issue cũ. | File được chuyển thư mục và fingerprint dựa vào path thay đổi. |
| Stale finding | Bản ghi cũ không còn phản ánh trạng thái source hiện tại. | Dashboard còn issue từ branch đã bị xóa hoặc analysis cũ. |
| False reopen | Issue bị mở lại do mapping, merge, rule hoặc trạng thái dữ liệu sai, trong khi code đã được sửa. | Issue cũ bị ghép với finding khác sau đổi rule key. |

Các khái niệm này không phải lúc nào cũng là trạng thái có sẵn trong scanner. Chúng là cách phân loại nghiệp vụ giúp nhóm triage nhất quán.

### 1.1. Phân biệt “cùng finding” và “cùng loại vấn đề”

Hai finding cùng rule ID chưa chắc là cùng một finding. Chúng có thể ở hai method, hai file hoặc hai đường dữ liệu khác nhau. Ngược lại, một finding cũ có thể đổi file path, dòng mã và issue key sau refactor nhưng vẫn đại diện cho cùng một vấn đề logic.

Hãy phân biệt:

- **Issue type:** nhóm vấn đề như bug, vulnerability hoặc code smell.
- **Rule identity:** rule/analyzer tạo ra finding.
- **Finding identity:** định danh của một instance cụ thể trong source.
- **Root cause:** nguyên nhân kỹ thuật sâu hơn có thể tạo ra nhiều finding.
- **Lifecycle identity:** chuỗi trạng thái và lịch sử của finding theo thời gian.

Không gộp tất cả finding cùng rule thành một issue. Cũng không coi mọi issue key khác nhau là vấn đề mới.

## 2. Những thay đổi làm finding mất liên kết lịch sử

Finding tracking phụ thuộc vào cách scanner tạo fingerprint, nhận diện component, mapping source và lưu trạng thái. Một thay đổi ở bất kỳ lớp nào cũng có thể làm issue cũ được nhận diện thành một bản ghi khác.

### 2.1. Đổi tên file hoặc di chuyển thư mục

Một số công cụ dùng path hoặc component identity như một phần của finding key. Khi file được rename hoặc move:

- Path trong finding mới khác path cũ.
- Scanner có thể không tìm được file cũ.
- Issue tracking có thể tạo key mới.
- Dashboard có thể hiển thị issue mới dù code context gần như không đổi.

Ví dụ:

~~~text
Trước:
src/main/java/com/acme/legacy/PaymentUtil.java

Sau:
src/main/java/com/acme/payment/PaymentCalculator.java
~~~

Nếu method và đoạn code gây vấn đề được chuyển gần như nguyên vẹn, cần kiểm tra lịch sử rename và diff trước khi phân loại là new finding.

### 2.2. Refactor method, class hoặc package

Refactor có thể:

- Đổi tên symbol.
- Chia một method thành nhiều method nhỏ.
- Gộp nhiều method thành một abstraction.
- Chuyển logic sang class/service khác.
- Đổi package hoặc namespace.
- Thay API hoặc wrapper quanh một lời gọi.

Fingerprint dựa trên vị trí, symbol hoặc code fragment có thể thay đổi. Một vấn đề cũ có thể chuyển sang location mới hoặc tách thành nhiều finding. Cũng có thể một finding cũ được loại bỏ thật sự và một finding mới phát sinh từ logic khác.

### 2.3. Thay đổi định danh project/module/branch

Các thay đổi sau có thể làm đứt liên kết issue history:

- Project key được đổi.
- Repository được chuyển sang tổ chức khác.
- Module ID hoặc build coordinates thay đổi.
- Branch được đổi tên hoặc reference branch thay đổi.
- Project bị tách/gộp.
- Scanner server được migrate.
- Issue database hoặc project binding được khôi phục từ snapshot.

Khi định danh thay đổi, cần kiểm tra mapping cũ/mới và chính sách chuyển lịch sử. Không mặc định hai project có tên gần giống nhau là cùng một project.

### 2.4. Đổi rule, profile hoặc analyzer

Finding có thể xuất hiện lại vì:

- Rule key thay đổi sau nâng cấp.
- Một rule cũ được tách thành nhiều rule.
- Nhiều rule được hợp nhất.
- Parameter hoặc severity thay đổi.
- Analyzer bổ sung framework model hoặc source/sink.
- Cách tính fingerprint thay đổi.
- Profile mới bật lại rule từng bị tắt.

Nếu rule key thay đổi, so sánh mô tả rule, semantics, parameters và mapping version. Tên hiển thị giống nhau chưa đủ chứng minh hai rule tương đương.

### 2.5. Thay đổi baseline hoặc lifecycle

Một finding có thể được xem là mới khi:

- New-code baseline được chuyển.
- Reference branch thay đổi.
- Issue history bị reset.
- Branch analysis không có dữ liệu trước đó.
- Finding được merge từ nhánh khác với trạng thái khác.
- Scanner không nhận được trạng thái resolved của lần trước.

Trước khi điều tra code, kiểm tra baseline, branch mapping và lịch sử analysis.

## 3. Cách scanner có thể định danh finding

Không có một thuật toán fingerprint chung cho mọi scanner. Tuy nhiên, các hệ thống thường kết hợp một số thông tin để theo dõi issue qua các lần phân tích.

Các tín hiệu có thể gồm:

- Project/component key.
- Rule key và analyzer version.
- File path hoặc source component.
- Symbol/method/class.
- Dòng mã hoặc vùng code.
- Code fragment hoặc fingerprint.
- Data-flow/source-sink path đối với một số security finding.
- SCM metadata và commit history.
- Issue key do server cấp.

### 3.1. Vị trí dòng mã không phải identity ổn định

Thêm một import hoặc comment ở đầu file có thể làm mọi line number phía dưới dịch chuyển. Nếu chỉ dùng file path và line number, cùng một finding có thể bị xem là khác. Tương tự, hai issue khác nhau có thể cùng rơi vào một dòng sau khi code được gộp.

Line number hữu ích để điều hướng tới source hiện tại, nhưng không nên là bằng chứng duy nhất cho identity.

### 3.2. Fingerprint có thể thay đổi

Fingerprint thường là một giá trị được tạo từ các thuộc tính của finding. Nó giúp scanner nhận diện issue qua các lần scan, nhưng không phải lúc nào cũng bền vững qua refactor lớn hoặc thay đổi rule semantics.

Nếu fingerprint thay đổi, cần xem:

- Thuật toán hoặc version tạo fingerprint có đổi không?
- Rule key có đổi không?
- Source component có đổi không?
- Code fragment có được di chuyển hoặc biến đổi không?
- Finding có cùng data-flow hoặc điều kiện logic không?

Không tự tạo fingerprint thay thế bằng cách ghép file và line nếu chưa hiểu semantics của công cụ.

### 3.3. Issue key của server và finding fingerprint là hai thứ khác nhau

Issue key có thể là định danh bản ghi trong server. Fingerprint có thể là tín hiệu dùng để ghép finding giữa các analysis. Hai khái niệm có thể liên quan nhưng không đồng nhất.

Khi server tạo issue key mới, điều đó không tự chứng minh source có vấn đề mới. Khi issue key cũ vẫn tồn tại, điều đó cũng không tự chứng minh finding chưa được sửa. Cần đọc source và lifecycle evidence.

## 4. Quy trình điều tra finding tái xuất hiện

Nên dùng một quy trình thống nhất để tránh đóng nhầm, suppress nhầm hoặc tạo duplicate.

~~~text
Finding xuất hiện lại
        |
        v
Xác minh analysis hiện tại
        |
        v
Đối chiếu project / branch / revision
        |
        v
So sánh rule và analyzer version
        |
        v
Truy vết file rename / refactor / commit
        |
        v
So sánh code context và root cause
        |
        v
Phân loại:
reopen / recurrence / duplicate / new / stale / false reopen
        |
        v
Cập nhật lifecycle và liên kết evidence
        |
        v
Scan lại và xác minh trạng thái cuối
~~~

### Bước 1: Xác minh analysis hiện tại

Kiểm tra:

- Analysis đã completed chưa?
- Project key, branch và commit SHA có đúng không?
- Source scope và exclusions có thay đổi không?
- Scanner/analyzer/profile version nào được dùng?
- Finding có thuộc analysis mới nhất không?
- Dashboard có hiển thị dữ liệu stale không?

Không điều tra dựa trên một issue list chưa xác minh revision.

### Bước 2: Thu thập finding cũ và finding mới

Lưu các trường:

- Issue key/finding ID.
- Project/component key.
- Rule key và rule description.
- Severity/type/status.
- File path, symbol và line range.
- Fingerprint nếu scanner cung cấp.
- First seen, last seen, resolved date.
- Analysis ID và commit SHA.
- Link tới report gốc.

Giữ snapshot trước và sau để có thể so sánh. Không chỉ chụp màn hình trạng thái hiện tại.

### Bước 3: Đối chiếu project, branch và revision

Xác nhận hai finding thuộc cùng repository lineage hay không. Nếu project bị split/merge hoặc branch được đổi tên, tìm change record hoặc migration mapping. So sánh commit ancestry để biết bản sửa cũ có nằm trong branch hiện tại không.

### Bước 4: Đối chiếu rule semantics

Kiểm tra rule key, mô tả, parameter, severity và analyzer version. Nếu rule đã đổi, xác định mapping cũ/mới. Một rule mới có thể phát hiện thêm một trường hợp mà rule cũ không kiểm tra.

### Bước 5: Truy vết file và symbol

Dùng lịch sử SCM để kiểm tra:

- File có rename hoặc move không?
- Method/class có đổi tên không?
- Code block được chuyển sang file khác không?
- Logic cũ có được tách hoặc gộp không?
- Commit nào thực hiện thay đổi?

Git rename detection là heuristic dựa trên độ tương đồng; kết quả cần được kiểm tra bằng diff và nội dung, nhất là khi file được chia/gộp.

### Bước 6: So sánh ngữ nghĩa và root cause

Đặt câu hỏi:

- Cùng điều kiện gây lỗi có còn tồn tại không?
- Source/sink hoặc đường dữ liệu có giống nhau không?
- Bản sửa trước có thực sự loại bỏ nguyên nhân không?
- Code mới có tái tạo cùng hành vi ở location khác không?
- Finding mới có cùng root cause nhưng là instance độc lập không?

### Bước 7: Chọn phân loại và cập nhật lifecycle

Chỉ sau khi có bằng chứng mới chọn reopened, recurrence, duplicate, new hoặc stale. Ghi lý do, người triage và liên kết với issue lịch sử.

### Bước 8: Xác minh bằng analysis mới

Sau khi sửa hoặc điều chỉnh mapping, chạy analysis trên đúng revision. Kiểm tra issue status, source scope và gate result. Ticket đóng không thay thế bằng chứng scanner đã xác nhận finding được xử lý.

## 5. Phân biệt reopen, recurrence, duplicate và new finding

Đây là quyết định quan trọng nhất trong triage. Bảng dưới đây là hướng dẫn, không phải thay thế quy tắc lifecycle cụ thể của scanner.

| Kiểm tra | Reopen | Recurrence | Duplicate | New finding |
| --- | --- | --- | --- | --- |
| Finding cũ đã resolved? | Có thể có | Có | Có thể có | Không liên quan |
| Code issue tương ứng vẫn tồn tại? | Có, bản sửa không thực sự loại bỏ issue hoặc status sai | Vấn đề đã biến mất rồi xuất hiện lại | Cùng một vấn đề đã có bản ghi khác | Có vấn đề độc lập mới |
| Có thay đổi tạo ra issue? | Có thể do scan/status correction | Thường có commit mới, revert hoặc refactor | Không nhất thiết | Có thay đổi mới |
| Vị trí | Có thể giống hoặc đã dịch chuyển | Có thể giống hoặc khác | Thường trùng/ngữ nghĩa tương đương | Có location/instance độc lập |
| Cách xử lý | Mở lại issue cũ, giữ lịch sử | Liên kết với issue gốc như recurrence/regression theo policy | Gộp hoặc liên kết duplicate, giữ canonical issue | Tạo issue mới |

### 5.1. Khi nào nên reopen?

Reopen phù hợp khi:

- Finding cũ được đánh dấu resolved nhưng code tương ứng chưa được sửa.
- Bản sửa chỉ che triệu chứng, root cause vẫn còn.
- Analysis trước đó không đủ scope và issue bị đóng nhầm.
- Finding hiện tại có thể được đối chiếu rõ với cùng instance và lifecycle cũ.

Reopen giữ được lịch sử và thời gian tồn tại của issue. Không tạo một issue mới chỉ vì line number hoặc path thay đổi nếu đã xác minh cùng instance.

### 5.2. Khi nào ghi recurrence/regression?

Recurrence phù hợp khi issue thực sự đã được sửa và xác nhận resolved, sau đó một thay đổi mới làm vấn đề xuất hiện trở lại. Ví dụ:

- Commit revert bản sửa.
- Refactor đưa lại logic không an toàn.
- Một implementation khác tái tạo cùng lỗi.
- Merge branch chưa có fix vào branch đã được sửa.

Liên kết finding mới với finding gốc để phân tích nguyên nhân tái phát. Không xóa trạng thái resolved trước đây.

### 5.3. Khi nào ghi duplicate?

Duplicate phù hợp khi hai bản ghi đại diện cho cùng một instance hoặc cùng một issue cần một luồng xử lý duy nhất. Cần xác định canonical issue, giữ liên kết và không làm mất bằng chứng từ bản ghi còn lại.

Nếu cùng root cause nhưng có nhiều instance độc lập ở các method khác nhau, không tự động gộp thành duplicate. Có thể tạo parent/root-cause ticket và giữ từng finding như child issue.

### 5.4. Khi nào tạo finding mới?

Tạo finding mới khi:

- Code location và behavior độc lập.
- Root cause khác.
- Cùng rule nhưng instance khác.
- Finding cũ đã được sửa và issue hiện tại phát sinh từ thay đổi mới khác.
- Mapping không chứng minh được identity chung và bằng chứng cho thấy đây là vấn đề riêng.

Không ép ghép finding mới vào issue cũ chỉ để giữ số backlog thấp.

## 6. Dùng lịch sử Git để truy vết rename và refactor

Source control cung cấp bằng chứng về quan hệ giữa file/symbol qua các commit.

### 6.1. Kiểm tra file rename hoặc move

Với Git, các lệnh thường dùng:

~~~bash
git log --follow -- path/to/current/File.java
git log --find-renames --summary -- path/to/current/File.java
git diff --find-renames <old-revision> <new-revision> -- path/
~~~

Các lệnh này hỗ trợ tìm lịch sử và rename candidate. Git không lưu một sự kiện rename tuyệt đối; nó suy luận dựa trên similarity. Khi file vừa rename vừa refactor lớn, có thể cần xem parent commit, tree và nội dung thủ công.

### 6.2. Kiểm tra symbol và code movement

Nếu method được chuyển giữa các file:

- So sánh method signature và body.
- Xem commit chứa move/refactor.
- Tìm call sites và data flow.
- Kiểm tra thay đổi semantics trong cùng commit.
- Xác định finding cũ còn áp dụng ở code mới không.

Không dựa vào tên method giống nhau. Hai method cùng tên có thể xử lý dữ liệu và quyền truy cập khác nhau.

### 6.3. Dùng blame đúng cách

SCM blame có thể giúp tìm commit cuối sửa từng dòng, nhưng không xác định đầy đủ người tạo ra nguyên nhân. Dòng code có thể được copy, move hoặc sửa bởi nhiều người. Blame cũng có thể thay đổi sau rename/refactor.

Sử dụng blame để tìm điểm bắt đầu điều tra, không dùng nó để tự động quy trách nhiệm cá nhân.

## 7. Kiểm tra rule và analyzer migration

Khi scanner nâng cấp, finding cũ có thể được tạo lại vì semantics hoặc định danh thay đổi.

### 7.1. Lập mapping rule cũ và mới

Một mapping cần lưu:

- Old rule key và tool version.
- New rule key và tool version.
- Rule description và mục tiêu.
- Parameter trước/sau.
- Severity mapping.
- Ngôn ngữ/framework hỗ trợ.
- Mapping status: exact, partial, approximate hoặc no equivalent.
- Fixture/conformance evidence.

Không coi rule mới cùng tên là tương đương nếu logic phát hiện khác.

### 7.2. So sánh trên cùng revision

Nếu có thể, chạy analyzer cũ và mới trên cùng commit, cùng source scope. Phân loại:

- Finding xuất hiện ở cả hai.
- Finding chỉ xuất hiện ở analyzer cũ.
- Finding chỉ xuất hiện ở analyzer mới.
- Finding tương ứng nhưng rule/severity/location khác.
- Metric thay đổi do công thức hoặc denominator.

Điều này giúp tách tác động của scanner upgrade khỏi thay đổi source code.

### 7.3. Không xóa history khi thay rule

Giữ liên kết giữa finding cũ và mới khi có bằng chứng tương đương. Nếu không thể ghép chắc chắn, lưu migration relation với mức confidence và để trạng thái cần review. Không giả định issue history được bảo toàn tự động qua mọi nâng cấp.

## 8. Kiểm tra project, module và branch identity

Khi đổi project key hoặc tách/gộp repository, cần xác định lineage rõ ràng.

### 8.1. Project rename

Nếu project chỉ đổi display name nhưng key giữ nguyên, issue identity có thể không đổi. Nếu project key thay đổi, server có thể xem đây là project mới. Cần kiểm tra cơ chế rename/migration chính thức của công cụ và giữ mapping old key/new key.

### 8.2. Repository split hoặc merge

Khi một repository tách thành nhiều repository:

- Xác định finding nào đi theo module/file nào.
- Lưu old project key và new project key.
- Giữ commit ancestry nếu lịch sử được bảo toàn.
- Tránh copy cùng issue vào nhiều project mà không đánh dấu quan hệ.

Khi merge nhiều repository, cần tránh gộp issue chỉ vì path trùng nhau. Project lineage và component identity phải được xác minh.

### 8.3. Branch và pull request

Finding trên feature branch có thể khác trạng thái với main branch. Khi branch bị rebase hoặc merge:

- Xác nhận commit base và head.
- Kiểm tra finding đã có trên target branch chưa.
- Phân biệt finding introduced by PR với finding existing.
- Kiểm tra reference branch và new-code definition.
- Không đóng issue toàn project chỉ vì PR branch không còn hiển thị finding.

Branch analysis và main analysis có thể có lifecycle khác nhau. Cần biết nguồn dữ liệu có thẩm quyền cho trạng thái cuối.

## 9. Root cause và nhiều finding liên quan

Một nguyên nhân gốc có thể tạo nhiều finding. Ví dụ, một API wrapper không kiểm tra quyền truy cập có thể được gọi từ nhiều endpoint.

### 9.1. Finding instance và root-cause issue

Giữ hai cấp:

- Finding instance: vị trí và điều kiện cụ thể mà scanner phát hiện.
- Root-cause issue: nguyên nhân chung cần một thay đổi hoặc quyết định kiến trúc để xử lý.

Một root-cause ticket có thể liên kết nhiều finding instances. Khi sửa root cause, scan lại tất cả instance liên quan để xác nhận.

### 9.2. Tránh gộp quá rộng

Không gom mọi finding cùng rule thành một root cause. Ví dụ, nhiều null dereference có thể phát sinh từ các API và invariant khác nhau. Cần bằng chứng về cùng nguyên nhân trước khi nhóm.

### 9.3. Tránh chia nhỏ giả tạo

Ngược lại, cùng một finding bị scanner tạo lại ở nhiều line do refactor không nên trở thành nhiều ticket độc lập nếu thực tế chỉ có một vấn đề cần sửa. Dùng canonical issue và relation để giữ số liệu rõ ràng.

## 10. Dữ liệu và mô hình liên kết lịch sử

Một mô hình dữ liệu hữu ích cần giữ identity gốc, canonical relation và trạng thái theo thời gian.

Ví dụ minh họa:

~~~yaml
finding:
  canonical_id: FIND-CANON-2048
  source:
    tool: static-analyzer
    tool_version: 5.4
    project_key: billing-service
    native_issue_key: ISSUE-7781
    rule_key: SEC-INPUT-17
    fingerprint: "native-fingerprint-value"
  location:
    path: src/main/java/com/acme/payment/PaymentHandler.java
    symbol: PaymentHandler.submit
    line: 84
  revision:
    first_seen: abc123
    last_seen: def456
  lifecycle:
    status: reopened
    first_detected_at: 2026-10-01
    resolved_at: 2026-10-18
    reopened_at: 2026-12-12
  relations:
    previous_finding: FIND-CANON-1902
    relation_type: reidentified-after-refactor
    confidence: high
    evidence:
      - git-rename-diff-882
      - analysis-2026-12-12
~~~

Đây là schema khái niệm, không phải format bắt buộc của scanner. Không tự tạo fingerprint hoặc native issue key. Các giá trị nguồn phải được lấy từ report/tool; canonical ID và relation do quy trình quản lý issue tạo.

### 10.1. Lưu lịch sử trạng thái

Không chỉ lưu status hiện tại. Cần ghi event:

- Created.
- Confirmed.
- Assigned.
- Resolved.
- Reopened.
- Marked duplicate.
- Accepted risk.
- Suppressed.
- Superseded.

Mỗi event có actor, timestamp, reason và evidence reference. Lịch sử cho phép biết issue đã được đóng khi nào và vì sao nó xuất hiện lại.

### 10.2. Lưu confidence của liên kết

Khi finding mới được ghép với finding cũ sau refactor, có thể ghi mức confidence:

- High: cùng code context/logic, rename history rõ và rule semantics tương đương.
- Medium: cùng root cause có khả năng cao nhưng code đã thay đổi đáng kể.
- Low: chỉ trùng rule hoặc path gần giống, chưa đủ bằng chứng.

Confidence là tín hiệu để ưu tiên review, không thay thế quyết định triage. Với finding bảo mật nghiêm trọng, cần người có chuyên môn xác nhận.

## 11. Xử lý finding sau khi đã phân loại

### 11.1. Reopen

- Giữ canonical finding ID nếu scanner/workflow hỗ trợ.
- Cập nhật status và lý do reopen.
- Ghi analysis/revision chứng minh issue còn tồn tại.
- Gán owner và priority hiện tại.
- Không xóa resolved event trước đó.

### 11.2. Recurrence

- Tạo hoặc giữ finding instance mới theo lifecycle policy.
- Liên kết với finding gốc.
- Ghi commit gây tái phát hoặc revert.
- Xác định vì sao test/review trước không ngăn được regression.
- Bổ sung test hoặc control để tránh tái phát.

### 11.3. Duplicate

- Chọn canonical issue.
- Liên kết duplicate với canonical.
- Giữ source issue key và evidence.
- Không xóa record gốc nếu cần audit.
- Kiểm tra các branch/project liên quan.

### 11.4. New finding

- Tạo record riêng.
- Ghi source rule, location, revision và evidence.
- Phân loại severity/priority.
- Gán owner phù hợp.
- Không gắn vào issue cũ chỉ vì cùng rule.

### 11.5. False reopen hoặc stale

- Kiểm tra project/branch/analysis identity.
- Xác minh rule mapping và lifecycle sync.
- Khôi phục trạng thái phù hợp theo quy trình.
- Ghi rõ lý do và người xác nhận.
- Không suppress finding thật để làm dashboard sạch.

## 12. Các ví dụ chẩn đoán

### Tình huống A: File đổi tên, finding có issue key mới

Trước:

~~~text
PaymentUtil.java, line 120
Rule: SEC-INPUT-17
Issue: ISSUE-100
Status: Resolved
~~~

Sau:

~~~text
PaymentHandler.java, line 84
Rule: SEC-INPUT-17
Issue: ISSUE-908
Status: Open
~~~

Điều tra:

1. Git history cho thấy file được rename.
2. Diff cho thấy method submit được di chuyển gần như nguyên vẹn.
3. Rule và analyzer version không đổi.
4. Code path có cùng input và sink.
5. Analysis mới xác nhận cùng điều kiện vẫn tồn tại.

Kết luận có thể là re-identified/reopened finding. Liên kết ISSUE-908 với ISSUE-100 và giữ history. Không coi issue key mới là bằng chứng một lỗi mới.

### Tình huống B: Refactor đã loại bỏ lỗi, một lỗi khác xuất hiện ở method mới

Trước:

~~~text
LegacyParser.parse()
Rule: BUG-NULL-04
Status: Resolved
~~~

Sau refactor:

~~~text
RequestMapper.map()
Rule: BUG-NULL-04
Status: Open
~~~

Điều tra cho thấy code cũ đã được loại bỏ, nhưng method mới có một nhánh null handling độc lập. Đây có thể là new finding, dù cùng rule. Nếu cả hai cùng bắt nguồn từ một invariant chưa được xác định, có thể liên kết cùng root-cause ticket nhưng giữ hai instance.

### Tình huống C: Analyzer mới tạo thêm finding

Sau khi nâng analyzer, một rule security bổ sung model cho framework nội bộ. Nhiều finding xuất hiện trên cùng commit cũ.

Điều tra:

- So sánh tool version và rule mapping.
- Chạy analyzer cũ/mới trên cùng revision.
- Kiểm tra positive/negative fixtures.
- Xác minh finding có thật trong code.
- Ghi change record và đánh dấu điểm chuyển đổi trend.

Nếu finding là thật, tạo/ghi nhận issue theo policy hiện hành. Không gọi tất cả là regression do developer vừa tạo.

### Tình huống D: Finding biến mất trên PR nhưng vẫn có trên main

Điều tra:

- PR analysis có dùng đúng base branch không?
- Fix đã merge vào main chưa?
- Main analysis có chạy sau merge không?
- Branch có bị rebase hoặc force-push không?
- Finding status có được đồng bộ từ PR sang main không?

Không đóng issue toàn project chỉ vì PR check không còn hiển thị finding. Cần kết quả analysis trên branch có thẩm quyền.

## 13. Ngăn finding tái xuất hiện

Chẩn đoán đúng giúp xử lý sự cố hiện tại. Phòng ngừa cần cải thiện identity tracking, test, migration và quy trình lifecycle.

### 13.1. Bảo toàn SCM history

Khi đổi repository hoặc project:

- Giữ commit history nếu có thể.
- Dùng rename/move thay vì xóa rồi tạo lại khi thao tác tương ứng.
- Ghi mapping old path/new path và old project/new project.
- Lưu commit SHA và analysis metadata trước migration.
- Kiểm tra công cụ hỗ trợ project rename hoặc issue migration chính thức.

Không phải scanner nào cũng dùng SCM history để match issue, nhưng history vẫn là bằng chứng quan trọng cho điều tra.

### 13.2. Dùng canonical finding relation

Nếu tổ chức có nhiều scanner/project/branch, duy trì relation registry có:

- Canonical finding ID.
- Native issue keys theo tool/project.
- Rule mapping.
- Source location history.
- Commit/revision lineage.
- Relation type và confidence.
- Lifecycle events.

Registry cần có owner và quy tắc cập nhật. Không tạo một lớp dedup phức tạp nếu chỉ có một scanner và native tracking đã đáp ứng nhu cầu.

### 13.3. Bảo vệ fix bằng test

Nếu finding tái phát do regression, thêm test nhắm vào hành vi hoặc invariant đã bị vi phạm:

- Unit test cho logic cục bộ.
- Integration test cho đường dữ liệu hoặc API.
- Security regression test cho source/sink.
- Contract test khi lỗi liên quan interface.
- Test cho nhánh boundary và exception.

Test cần xác minh behavior, không chỉ thực thi dòng code để tăng coverage.

### 13.4. Kiểm tra finding lifecycle sau migration

Trước khi đổi project key, scanner hoặc rule profile:

1. Export snapshot finding hiện tại.
2. Lưu analysis ID, revision và issue state.
3. Lập mapping rule/project/path.
4. Chạy thử trên cùng revision.
5. So sánh issue identity và status.
6. Xử lý unmatched findings.
7. Phê duyệt migration mapping và lưu ngày hiệu lực.

## 14. Chỉ số theo dõi finding recurrence và tracking quality

Không nên chỉ theo dõi tổng số finding reopened. Cần phân loại nguyên nhân và mẫu số.

| Chỉ số | Định nghĩa gợi ý | Mục đích |
| --- | --- | --- |
| Reopen rate | Finding reopened / finding đã resolved trong kỳ | Theo dõi chất lượng xác minh và độ bền của fix. |
| Recurrence rate | Finding tái phát do thay đổi mới / finding đã resolved có theo dõi | Phát hiện regression. |
| Duplicate rate | Finding duplicate / tổng finding được triage | Đánh giá tracking/dedup. |
| Re-identification rate | Finding có identity mới nhưng được liên kết với issue lịch sử / finding mới được triage | Phát hiện ảnh hưởng rename/refactor/migration. |
| Unmatched rate | Finding mới chưa ghép được với lịch sử / finding cần đối chiếu | Xác định gap trong tracking. |
| Reopen confirmation time | Thời gian từ reopen tới xác minh | Đánh giá tốc độ triage. |
| Fix verification rate | Finding resolved có scan xác nhận / finding được đánh dấu resolved | Đánh giá tính đầy đủ của lifecycle. |

Các chỉ số này nên được xem ở cấp project/module/rule và theo thời gian. Không dùng reopen rate để xếp hạng developer. Tỷ lệ cao có thể do test thiếu, issue tracking yếu, scanner upgrade hoặc một đợt refactor lớn.

### 14.1. Phân tích theo nguyên nhân

Phân loại recurrence/reopen theo:

- Fix bị revert.
- Incomplete fix.
- Refactor/move làm đổi fingerprint.
- Rule/analyzer upgrade.
- Project/branch migration.
- Baseline/lifecycle sync.
- Duplicate hoặc mapping error.
- Unknown cần điều tra.

Một tỷ lệ tổng không chỉ ra được hành động. Nhóm cần biết nguyên nhân nào đang chiếm nhiều để chọn biện pháp phù hợp.

## 15. Các lỗi xử lý cần tránh

**Coi issue key mới là finding mới:** key có thể thay đổi sau rename/refactor hoặc migration. Đối chiếu code context và history.

**Coi cùng rule là cùng issue:** cùng rule có thể tạo nhiều instance độc lập. Kiểm tra location và root cause.

**Dùng line number làm identity:** line có thể dịch chuyển sau thay đổi nhỏ. Dùng nhiều tín hiệu và source history.

**Gộp mọi issue cùng root cause:** có thể che các instance độc lập và mất khả năng theo dõi fix. Giữ finding instance cùng parent relation.

**Đóng issue khi chỉ biến mất khỏi PR:** main branch có thể vẫn còn finding. Xác minh analysis trên branch có thẩm quyền.

**Suppress finding vì nó xuất hiện nhiều lần:** lặp lại có thể là regression thật. Xác minh nguyên nhân trước khi miễn trừ.

**Nâng analyzer nhưng không lưu version:** finding mới bị hiểu nhầm là do commit mới. Lưu tool/rule version và chạy so sánh cùng revision.

**Migrate project mà không lưu snapshot:** không thể đối chiếu issue history sau khi đổi key. Export evidence và mapping trước migration.

**Gán blame tự động cho tác giả dòng mã:** rename, copy và pair programming làm attribution không đáng tin. Dùng SCM để điều tra, không để tự động xếp hạng.

**Đóng ticket mà không scan xác nhận:** trạng thái quản lý và trạng thái code bị lệch. Yêu cầu verification evidence.

## 16. Checklist chẩn đoán finding cũ tái xuất hiện

- [ ] Analysis hiện tại completed và thuộc đúng project, branch, commit SHA.
- [ ] Source scope, exclusions, baseline và profile được xác minh.
- [ ] Có finding snapshot cũ và mới cùng analysis references.
- [ ] Rule key, description, parameter và analyzer version được so sánh.
- [ ] Project key, module ID và branch mapping được kiểm tra.
- [ ] File rename/move được truy vết bằng SCM history và diff.
- [ ] Symbol/method movement và code context được so sánh.
- [ ] Line number không được dùng làm identity duy nhất.
- [ ] Finding identity được phân biệt với issue type và root cause.
- [ ] Đã xác định finding là reopen, recurrence, duplicate, new, stale hoặc false reopen.
- [ ] Nếu liên kết issue cũ/mới, có relation type, confidence và evidence.
- [ ] Duplicate giữ canonical issue và không xóa lịch sử gốc.
- [ ] Reopen/recurrence có owner, priority và nguyên nhân.
- [ ] Fix được xác minh bằng analysis trên revision hiện tại.
- [ ] Regression quan trọng có test bảo vệ behavior.
- [ ] Project/rule migration có snapshot, mapping và effective time.
- [ ] Lifecycle events được lưu thay vì ghi đè trạng thái.
- [ ] Trend được đánh dấu khi scanner, rule, scope hoặc baseline thay đổi.
- [ ] Không dùng finding recurrence hoặc SCM blame để xếp hạng cá nhân.

Finding cũ xuất hiện trở lại cần được xem là tín hiệu để điều tra, không phải kết luận sẵn rằng developer đã tạo lỗi mới hoặc bản sửa trước thất bại. Bằng cách đối chiếu identity, rule semantics, code context, SCM lineage, project/branch mapping và lifecycle evidence, nhóm có thể phân biệt reopen, recurrence, duplicate và new finding. Lưu quan hệ giữa các bản ghi cùng bằng chứng xác minh giúp dashboard phản ánh đúng lịch sử, hỗ trợ remediation và ngăn việc đếm trùng hoặc che giấu regression.
