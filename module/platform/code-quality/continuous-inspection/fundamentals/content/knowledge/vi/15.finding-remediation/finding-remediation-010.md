# Liên kết phát hiện với thay đổi mã và quyết định của người đánh giá

Trong quy trình đánh giá chất lượng mã liên tục, một finding chỉ hữu ích khi nhóm biết nó xuất hiện ở đâu, liên quan tới thay đổi nào, ai chịu trách nhiệm xác minh và quyết định xử lý dựa trên bằng chứng nào. Nếu báo cáo phân tích chỉ hiển thị một cảnh báo rời rạc mà không gắn với commit, pull request (PR) hoặc quyết định review, nhóm khó phân biệt vấn đề mới với nợ kỹ thuật cũ, dễ sửa nhầm vị trí và khó chứng minh rằng vấn đề đã được giải quyết.

Liên kết finding với thay đổi mã tạo ra một chuỗi truy vết từ **quy tắc phát hiện → vị trí mã → revision → PR/commit → quyết định của reviewer → thay đổi khắc phục → kết quả xác minh**. Chuỗi này giúp lập trình viên xử lý đúng nguyên nhân, reviewer đưa ra quyết định nhất quán và nhóm theo dõi chất lượng qua commit, PR và CI.

## 1. Finding cần được gắn với ngữ cảnh thay đổi

**Finding (phát hiện)** là kết quả từ analyzer, công cụ kiểm thử, scanner bảo mật hoặc quy trình review, cho biết một vị trí hay phạm vi mã có dấu hiệu cần xem xét. Một finding thường chứa rule ID, thông điệp, loại vấn đề, mức độ, đường dẫn tệp và vị trí dòng.

Để đưa ra quyết định, cần bổ sung các thông tin sau:

- **Project/repository:** finding thuộc codebase nào.
- **Branch và commit SHA:** revision nào đã được phân tích.
- **Pull request:** thay đổi nào đang được review, nếu finding phát sinh trong PR.
- **File path và vị trí:** tệp, dòng hoặc block mã liên quan.
- **Rule ID và analyzer version:** quy tắc và phiên bản công cụ tạo finding.
- **Baseline/diff:** finding thuộc phần mã mới, phần mã cũ hay nằm ngoài phạm vi thay đổi.
- **Trạng thái xử lý:** mới, đang xác minh, đã xác nhận, đã sửa, không áp dụng hoặc trạng thái tương đương của nền tảng.
- **Quyết định review:** ai đã đánh giá, kết luận gì và dựa trên bằng chứng nào.

Các trường cụ thể khác nhau giữa nền tảng. Dù công cụ không lưu toàn bộ thông tin trong một bản ghi, nhóm nên bảo đảm có liên kết hoặc mã tham chiếu để truy xuất được các dữ liệu cần thiết.

## 2. Vì sao cần liên kết finding với commit và PR?

Một finding được phát hiện trong lần phân tích toàn dự án có thể đã tồn tại từ nhiều tháng trước. Nếu không có ngữ cảnh revision, người nhận có thể nhầm rằng PR hiện tại vừa tạo ra vấn đề đó.

Liên kết với commit và PR giúp:

1. **Xác định trách nhiệm xử lý:** biết thay đổi nào làm finding xuất hiện hoặc làm nó lộ rõ trong lần phân tích mới.
2. **Phân biệt mới và cũ:** tránh quy kết finding lịch sử cho tác giả PR hiện tại.
3. **Giữ đúng vị trí:** khi mã thay đổi hoặc dòng dịch chuyển, reviewer vẫn có thể truy lại revision gốc.
4. **Kiểm tra tính liên quan:** biết finding có nằm trong diff hoặc có bị ảnh hưởng bởi thay đổi không.
5. **Theo dõi sửa chữa:** liên kết finding ban đầu với commit khắc phục và kết quả phân tích sau sửa.
6. **Hỗ trợ quyết định gate:** xác định finding nào thuộc mã mới và có nằm trong điều kiện chặn merge hay không.
7. **Tạo lịch sử kiểm toán:** biết ai xác minh, chấp nhận ngoại lệ hoặc phê duyệt rủi ro.

Liên kết này không nhằm xếp lỗi cho một cá nhân. Git author, người mở PR, người review và người sở hữu thành phần có thể là những người khác nhau. Mục đích là truy vết thay đổi và phân công công việc đúng vai trò.

## 3. Xác định finding có liên quan tới thay đổi hay không

Không phải finding nào xuất hiện trong báo cáo sau một commit cũng do commit đó tạo ra. Có thể phân thành một số tình huống:

| Tình huống | Cách hiểu | Hướng xử lý |
|---|---|---|
| Finding nằm trên dòng mới được thêm | Có khả năng phát sinh từ thay đổi hiện tại | Xác minh logic và điều kiện xảy ra; giao tác giả xử lý nếu đúng |
| Finding nằm trên dòng được sửa | Thay đổi có thể đã tạo ra hoặc làm lộ vấn đề | So sánh trước/sau, kiểm tra hành vi và phạm vi ảnh hưởng |
| Finding nằm trong mã không đổi | Có thể là nợ kỹ thuật cũ hoặc được phát hiện do rule/analyzer mới | Không tự động quy cho PR; đánh giá mức liên quan và ghi nhận backlog nếu cần |
| Finding ở file khác nhưng có quan hệ phụ thuộc | Thay đổi hiện tại có thể ảnh hưởng gián tiếp tới hành vi | Kiểm tra call site, hợp đồng, dữ liệu và test liên quan |
| Finding xuất hiện sau khi nâng analyzer/profile | Có thể là kết quả mới do công cụ hoặc cấu hình thay đổi | So sánh phiên bản, rule set, baseline và phạm vi quét |
| Finding trùng với issue đã có | Có thể là cùng nguyên nhân được báo lại ở revision khác | Kiểm tra fingerprint và liên kết tới bản ghi đang quản lý |

### Diff là điểm bắt đầu, không phải ranh giới tuyệt đối

Diff giúp tìm các dòng được thêm, sửa và xóa. Tuy nhiên, thay đổi có thể ảnh hưởng tới mã không nằm trong diff, ví dụ:

- Thay đổi hợp đồng của một hàm làm caller ở nơi khác sử dụng sai.
- Thay đổi quyền truy cập hoặc cấu hình khiến một đường đi cũ trở nên có thể tiếp cận.
- Thay đổi schema dữ liệu ảnh hưởng tới module phụ thuộc.
- Thay đổi một hàm dùng chung làm thay đổi hành vi của nhiều caller.

Vì vậy, finding ở ngoài diff vẫn có thể liên quan tới PR. Reviewer cần xem quan hệ phụ thuộc và hành vi hệ thống, thay vì chỉ kiểm tra vị trí dòng.

### Kiểm tra baseline và revision

Khi phân loại finding mới/cũ, cần xác nhận:

1. Source branch và target branch của PR.
2. Commit SHA đang được phân tích.
3. Merge base hoặc baseline được dùng để xác định mã mới.
4. Phiên bản analyzer và quality profile.
5. Finding đã tồn tại ở lần phân tích trước hay chưa.

Nếu baseline sai, finding cũ có thể bị phân loại nhầm thành mới hoặc finding mới bị bỏ qua. Khi không đủ dữ liệu để xác định, nên ghi trạng thái chưa rõ và điều tra thêm, không suy đoán.

## 4. Định danh finding qua các lần phân tích

Sau mỗi commit, số dòng và vị trí mã có thể thay đổi. Một finding ban đầu ở dòng 42 có thể xuất hiện ở dòng 57 sau khi thêm phần đầu hàm. Nếu chỉ dùng cặp `file + line`, hệ thống có thể coi đó là finding mới hoặc mất liên kết với finding cũ.

Nhiều nền tảng dùng fingerprint hoặc cơ chế nhận diện dựa trên rule, nội dung, cấu trúc và vị trí tương đối để liên kết cùng một finding qua các lần phân tích. Cách tính fingerprint phụ thuộc công cụ và không phải lúc nào cũng ổn định khi mã được viết lại hoặc di chuyển.

Nhóm nên lưu hoặc truy xuất được:

- Finding ID hiện tại và fingerprint nếu có.
- Rule ID và thông điệp gốc.
- Revision lần đầu phát hiện và revision gần nhất.
- Đường dẫn, vị trí và đoạn mã liên quan tại từng revision.
- Trạng thái trước và sau mỗi lần phân tích.
- Liên kết tới PR, issue hoặc commit đã xử lý.

Khi finding biến mất khỏi báo cáo, không nên mặc định nó đã được sửa. Có thể mã đã bị loại khỏi phạm vi quét, rule bị tắt, file được đổi tên, baseline thay đổi hoặc analyzer không còn nhận diện được. Cần kiểm tra nguyên nhân biến mất trước khi đóng finding.

## 5. Vòng đời xử lý finding

Tên trạng thái thay đổi theo sản phẩm, nhưng quy trình thường gồm các bước logic:

1. **Detected/New:** công cụ tạo finding trên một revision.
2. **Triage/Under review:** người có trách nhiệm xác minh tính đúng, phạm vi và tác động.
3. **Confirmed:** finding được xác nhận là vấn đề cần xử lý.
4. **Assigned:** finding được giao cho owner hoặc gắn với issue/PR cụ thể.
5. **Fixed/Resolved:** thay đổi khắc phục đã được tạo.
6. **Verified/Closed:** phân tích hoặc kiểm thử lại xác nhận vấn đề đã được giải quyết.

Một số kết luận khác có thể được dùng trong bước triage:

- **False positive/Not applicable:** cảnh báo không áp dụng trong ngữ cảnh đã xác minh.
- **Accepted risk/Won't fix:** nhóm có quyết định chấp nhận rủi ro hoặc chưa xử lý theo chính sách.
- **Duplicate:** cùng vấn đề đã được theo dõi ở một bản ghi khác.
- **Needs information:** chưa đủ dữ liệu để kết luận.

Đây là các khái niệm nghiệp vụ; không phải nền tảng nào cũng có cùng tên trạng thái. Cần ánh xạ chúng vào workflow thực tế và tránh dùng một trạng thái chung như “Closed” cho nhiều loại quyết định khác nhau.

```mermaid
flowchart TD
    A[Finding được tạo trên revision] --> B[Triage và kiểm tra diff/baseline]
    B --> C{Đủ bằng chứng?}
    C -- Chưa --> D[Needs information / điều tra thêm]
    D --> B
    C -- Có --> E{Kết luận}
    E -- Vấn đề thật --> F[Confirmed và giao owner]
    E -- Không áp dụng --> G[Not applicable với lý do]
    E -- Trùng finding khác --> H[Liên kết bản ghi chính]
    E -- Chấp nhận rủi ro --> I[Phê duyệt ngoại lệ có thời hạn]
    F --> J[Commit/PR khắc phục]
    J --> K[CI phân tích lại]
    K --> L{Đã xác minh?}
    L -- Chưa --> F
    L -- Rồi --> M[Verified / Closed]
    G --> N[Lưu quyết định và bằng chứng]
    H --> N
    I --> N
```

## 6. Vai trò của lập trình viên, reviewer và chủ sở hữu mã

### Lập trình viên (tác giả thay đổi)

- Đọc finding và kiểm tra đoạn mã, rule ID, revision liên quan.
- Xác định finding có liên quan tới phần mình thay đổi hoặc có tác động gián tiếp không.
- Tái hiện vấn đề nếu có thể và cung cấp ngữ cảnh kỹ thuật.
- Sửa nguyên nhân, bổ sung test hồi quy và liên kết commit khắc phục với finding/issue.
- Chạy lại kiểm tra trên revision mới và cung cấp kết quả cho reviewer.

Tác giả không nên tự đóng finding chỉ vì đã sửa một dòng hoặc vì báo cáo tạm thời không còn hiển thị. Cần có kết quả xác minh và tuân theo quyền trạng thái của nền tảng.

### Reviewer

- Kiểm tra finding có được phân loại đúng và có bằng chứng hỗ trợ không.
- Đánh giá thay đổi khắc phục có xử lý nguyên nhân hay chỉ che cảnh báo.
- Xem test mới có xác minh hành vi lỗi và trường hợp biên không.
- Xác nhận thay đổi không làm hỏng hợp đồng hoặc tạo rủi ro ở caller khác.
- Ghi rõ quyết định: yêu cầu sửa, chấp nhận, không áp dụng hoặc cần thêm thông tin.
- Kiểm tra kết quả phân tích lại trước khi phê duyệt phần thuộc trách nhiệm review.

### Chủ sở hữu mã (code owner)

Chủ sở hữu mã cung cấp ngữ cảnh về kiến trúc, lịch sử, hợp đồng và rủi ro của thành phần. Họ cần tham gia khi finding ảnh hưởng tới nhiều module, chính sách nghiệp vụ hoặc quyết định ngoại lệ có tác động dài hạn.

### Người quản lý quy tắc hoặc chuyên gia liên quan

Khi finding có dấu hiệu dương tính giả do rule hoặc analyzer, người quản lý quy tắc có thể kiểm tra cấu hình, phiên bản và khả năng tái hiện. Với vấn đề bảo mật, chủ sở hữu mã có thể cần phối hợp với chuyên gia bảo mật để đánh giá đường đi dữ liệu và biện pháp kiểm soát.

## 7. Ghi nhận quyết định của reviewer

Một quyết định review tốt cần cho người đọc sau này biết:

- Finding nào đã được xem xét.
- Revision và vị trí mã được đánh giá.
- Vấn đề có liên quan tới thay đổi hiện tại không.
- Bằng chứng nào hỗ trợ kết luận.
- Hành động được yêu cầu hoặc lý do không cần sửa.
- Ai đưa ra quyết định và ai phê duyệt nếu có ngoại lệ.
- Khi nào cần xem xét lại nếu rủi ro được chấp nhận tạm thời.

### Mẫu ghi nhận quyết định

```yaml
finding_review:
  finding_id: FND-318
  rule_id: possible-null-dereference
  project: order-service
  pull_request: PR-482
  analyzed_commit: 8ac41d2
  classification: confirmed_bug
  relevance: introduced_by_changed_code
  evidence:
    - "Request có thể không chứa optional customer field."
    - "Test tái hiện lỗi khi customer bị thiếu."
  decision: fix_required
  action:
    - "Thêm kiểm tra dữ liệu đầu vào."
    - "Bổ sung regression test cho trường hợp thiếu customer."
  owner: order-service-team
  reviewer: assigned-reviewer
```

Đây là ví dụ minh họa, không phải schema bắt buộc của nền tảng. Tên trường, trạng thái và quy tắc phê duyệt cần theo workflow thực tế. Không đưa token, dữ liệu cá nhân hoặc thông tin bí mật vào nhận xét review; dùng dữ liệu giả lập hoặc đã che khi mô tả bằng chứng.

### Ví dụ nhận xét review có thể hành động

Một nhận xét hữu ích có thể viết theo cấu trúc:

> Finding `FND-318` nằm trên nhánh xử lý khi `customer` không có trong request. Test hiện tại chỉ kiểm tra trường hợp có dữ liệu. Vui lòng xác nhận hành vi mong đợi khi thiếu trường này, bổ sung kiểm tra phù hợp và test hồi quy. Sau khi cập nhật, liên kết commit mới để chúng ta xác minh finding đã được xử lý.

Nhận xét nêu vị trí, điều kiện, khoảng trống bằng chứng và hành động tiếp theo. Nó giúp tác giả hiểu việc cần làm mà không quy kết cá nhân.

## 8. Ví dụ: từ finding đến quyết định và commit khắc phục

Giả sử analyzer báo một finding có thể truy cập thuộc tính của `customer` mà không kiểm tra null. Finding xuất hiện trong PR thêm endpoint tạo đơn hàng.

### Bước 1: Xác minh liên quan

Reviewer kiểm tra diff và thấy dòng truy cập thuộc tính được thêm trong PR. Git metadata cho biết finding thuộc commit hiện tại; baseline xác nhận đây là mã mới. Tác giả xác minh request có thể thiếu trường `customer` theo hợp đồng API.

### Bước 2: Xác nhận vấn đề

Nhóm viết test tái hiện request thiếu trường và quan sát lỗi runtime. Finding được phân loại là bug, giao cho tác giả PR và gắn với issue hoặc trạng thái tương ứng.

### Bước 3: Khắc phục

Tác giả cập nhật kiểm tra đầu vào và định nghĩa phản hồi phù hợp:

```javascript
function createOrder(request) {
  if (!request.customer) {
    return { ok: false, error: "customer_required" };
  }

  return saveOrder(request.customer, request.items);
}
```

Đoạn mã minh họa cần được điều chỉnh theo hợp đồng API và cách xử lý lỗi của ứng dụng thực tế.

### Bước 4: Xác minh sau sửa

- Unit test kiểm tra cả request hợp lệ và thiếu customer.
- Integration test xác nhận endpoint trả đúng phản hồi theo hợp đồng.
- Analyzer chạy lại trên commit mới.
- Finding được liên kết với commit khắc phục và trạng thái mới.
- Reviewer xác nhận nguyên nhân đã được xử lý, test có ý nghĩa và không có hồi quy.

Finding chỉ được đóng khi có kết quả phù hợp theo workflow của dự án. Nếu analyzer vẫn báo do không hiểu kiểm tra đầu vào ở một lớp khác, nhóm cần cung cấp bằng chứng hoặc điều chỉnh rule qua quy trình quản trị, thay vì xóa finding mà không giải thích.

## 9. Xử lý finding cũ, finding ngoài diff và finding không áp dụng

### Finding tồn tại từ trước

Nếu finding nằm trên mã không đổi và không bị ảnh hưởng bởi PR, không nên tự động chặn PR trừ khi quality gate hoặc chính sách dự án yêu cầu. Có thể liên kết finding với technical debt backlog, chỉ định owner và ưu tiên theo tác động.

Nếu PR thay đổi một hàm gọi tới đoạn mã cũ hoặc làm thay đổi điều kiện thực thi, finding cũ vẫn có thể trở nên liên quan. Reviewer cần đánh giá theo hành vi, không chỉ theo vị trí dòng.

### Finding ngoài diff nhưng có ảnh hưởng gián tiếp

Một thay đổi chữ ký hàm có thể làm caller cũ sai; một thay đổi cấu hình có thể mở đường tới mã chưa từng được gọi; một thay đổi schema có thể ảnh hưởng consumer khác. Trong các trường hợp này, cần liên kết finding với PR qua quan hệ phụ thuộc hoặc hợp đồng bị tác động và yêu cầu test phù hợp.

### False positive hoặc không áp dụng

Khi cho rằng finding không áp dụng, reviewer cần ghi:

- Điều kiện mà rule giả định.
- Ngữ cảnh thực tế khiến điều kiện đó không thể xảy ra hoặc đã được kiểm soát.
- Bằng chứng như luồng dữ liệu, test, cấu hình hoặc hợp đồng.
- Người xác minh và lý do kết luận.

Không nên đóng finding chỉ vì “không tái hiện được” nếu chưa biết cách tái hiện hoặc chưa kiểm tra đúng môi trường. Khi thiếu thông tin, dùng trạng thái cần điều tra hoặc yêu cầu thêm bằng chứng.

### Chấp nhận rủi ro

Nếu chưa thể sửa, quyết định chấp nhận rủi ro cần có người phê duyệt đúng thẩm quyền, phạm vi, lý do, biện pháp giảm thiểu và thời hạn xem xét lại. Với vulnerability nghiêm trọng, phải tuân theo quy trình bảo mật của tổ chức. Một nhận xét trong PR không thay thế phê duyệt chính thức nếu chính sách yêu cầu workflow riêng.

## 10. Liên kết finding với quality gate và CI

Quality gate có thể sử dụng finding mới hoặc finding theo mức độ làm điều kiện chặn merge. Để hoạt động chính xác, pipeline cần biết finding thuộc revision nào và đã được xử lý tới đâu.

Luồng tham khảo:

```mermaid
sequenceDiagram
    participant Dev as Lập trình viên
    participant CI as CI Pipeline
    participant Analyzer as Analyzer
    participant Platform as Nền tảng chất lượng
    participant Reviewer as Reviewer
    Dev->>CI: Push commit / cập nhật PR
    CI->>Analyzer: Phân tích revision và diff
    Analyzer-->>CI: Finding và metadata
    CI->>Platform: Gửi báo cáo gắn commit SHA
    Platform->>Platform: Liên kết finding, baseline và PR
    Platform-->>Reviewer: Hiển thị finding mới và cũ
    Reviewer->>Dev: Yêu cầu sửa hoặc ghi quyết định
    Dev->>CI: Push commit khắc phục và test
    CI->>Analyzer: Phân tích lại revision mới
    Analyzer-->>Platform: Kết quả mới
    Platform->>Platform: Cập nhật trạng thái finding và gate
    Platform-->>Reviewer: Kết quả xác minh
```

### Nguyên tắc tích hợp

- Mọi báo cáo phải gắn với đúng project, branch, PR và commit SHA.
- Baseline phải được xác định nhất quán để phân loại finding mới/cũ.
- Finding được hiển thị cùng rule ID, vị trí và liên kết tới revision.
- CI không nên dùng kết quả passed của commit cũ để đại diện cho HEAD mới.
- Gate cần phân biệt finding mới, finding cũ và ngoại lệ đã được phê duyệt.
- Khi phân tích lỗi hoặc thiếu dữ liệu, không coi finding biến mất là đã được sửa.
- Kết quả sau sửa phải được lưu cùng commit khắc phục và liên kết tới finding ban đầu.

## 11. Truy vết khi dòng mã thay đổi hoặc finding biến mất

Trong quá trình sửa, dòng mã có thể dịch chuyển, file có thể đổi tên hoặc logic có thể được trích xuất sang hàm khác. Hệ thống cần cố gắng duy trì liên kết finding bằng fingerprint hoặc cơ chế tương đương, nhưng người review vẫn cần xác minh thủ công khi vị trí thay đổi lớn.

Một finding có thể biến mất vì:

- Nguyên nhân thực sự đã được sửa.
- Đoạn mã được xóa hoặc chuyển sang vị trí khác.
- File không còn nằm trong phạm vi quét.
- Rule bị tắt hoặc quality profile thay đổi.
- Analyzer version thay đổi cách nhận diện.
- Baseline thay đổi khiến finding được phân loại lại.
- Lỗi phân tích khiến báo cáo không đầy đủ.

Do đó, trạng thái “không còn xuất hiện” chỉ là tín hiệu. Để xác nhận đã sửa, cần xem diff, test và kết quả phân tích trên revision mới. Nếu mã được di chuyển, kiểm tra vị trí mới và hành vi tương đương.

## 12. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Gán mọi finding sau CI cho tác giả PR | Quy kết sai nợ kỹ thuật cũ | Kiểm tra baseline, diff và lịch sử finding |
| Chỉ dùng file và số dòng làm định danh | Mất liên kết khi dòng dịch chuyển | Dùng finding ID/fingerprint và revision |
| Đóng finding khi nó biến mất khỏi dashboard | Có thể bỏ sót do đổi rule, phạm vi hoặc lỗi phân tích | Xác minh nguyên nhân biến mất và chạy lại kiểm tra |
| Reviewer chỉ ghi “fix this” | Tác giả không hiểu điều kiện và tác động | Nêu vị trí, bằng chứng, hậu quả và hành động mong đợi |
| Tác giả tự tắt rule để làm gate đạt | Làm mất kiểm soát chung và che finding thật | Đề xuất thay đổi rule qua quy trình quản trị |
| Không liên kết commit sửa với finding | Khó truy vết và đo thời gian xử lý | Gắn PR/commit khắc phục và kết quả xác minh |
| Chấp nhận ngoại lệ không có thời hạn | Nợ kỹ thuật hoặc rủi ro tồn tại vô thời hạn | Ghi owner, lý do, phạm vi và ngày xem xét lại |
| Chỉ xem finding trong diff | Bỏ qua ảnh hưởng gián tiếp qua caller/hợp đồng | Kiểm tra phụ thuộc và phạm vi hành vi liên quan |

## 13. Checklist liên kết finding và quyết định review

- [ ] Finding gắn với project, branch, commit SHA và PR chính xác.
- [ ] Có rule ID, analyzer version, file path và vị trí liên quan.
- [ ] Baseline và diff được xác minh trước khi phân loại finding mới/cũ.
- [ ] Đã xem xét ảnh hưởng gián tiếp ngoài diff khi thay đổi hợp đồng hoặc phụ thuộc.
- [ ] Finding ID/fingerprint được dùng để theo dõi qua các lần phân tích nếu nền tảng hỗ trợ.
- [ ] Reviewer ghi rõ kết luận, bằng chứng và hành động tiếp theo.
- [ ] Finding thật có owner, PR/issue xử lý và tiêu chí xác minh.
- [ ] False positive hoặc không áp dụng có lý do và bằng chứng có thể xem lại.
- [ ] Ngoại lệ chấp nhận rủi ro có người phê duyệt, phạm vi và thời hạn.
- [ ] Commit khắc phục được liên kết với finding ban đầu.
- [ ] CI chạy lại trên revision mới và kết quả được xác nhận trước khi đóng.
- [ ] Việc finding biến mất được kiểm tra để loại trừ thay đổi rule, baseline hoặc phạm vi quét.

## Kết luận

Liên kết finding với thay đổi mã và quyết định review giúp nhóm theo dõi một vấn đề từ lúc công cụ phát hiện tới khi được xác minh và xử lý. Git revision, diff, baseline và fingerprint hỗ trợ xác định finding mới hay cũ; tác giả cung cấp sửa chữa và test; reviewer xác minh tính đúng đắn của quyết định; chủ sở hữu mã và người quản lý quy tắc bổ sung ngữ cảnh khi cần. Khi mỗi quyết định có bằng chứng, owner và liên kết tới commit khắc phục, CI và quality gate có thể phản ánh đúng trạng thái của thay đổi, đồng thời giữ được lịch sử xử lý để cải thiện chất lượng mã lâu dài.
