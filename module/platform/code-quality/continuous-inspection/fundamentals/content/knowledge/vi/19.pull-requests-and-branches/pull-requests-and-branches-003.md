# Phân biệt phân tích commit đầu nhánh và commit hợp nhất thử nghiệm

Khi một pull request (PR) được tạo, hệ thống continuous inspection có thể phân tích mã ở commit đầu nhánh nguồn (branch head) hoặc phân tích một commit hợp nhất thử nghiệm được tạo từ nhánh nguồn và nhánh đích. Hai lần phân tích trả lời hai câu hỏi khác nhau.

Phân tích branch head cho biết trạng thái mã hiện tại của nhánh nguồn có đáp ứng rule, test và quality gate hay không. Phân tích commit hợp nhất thử nghiệm cho biết khi ghép thay đổi của PR với trạng thái nhánh đích được chọn, kết quả tích hợp có biên dịch, kiểm thử và đáp ứng chính sách chất lượng hay không.

Một PR có thể xanh khi phân tích branch head nhưng thất bại khi kiểm tra merge result vì nhánh đích đã thay đổi, có xung đột logic hoặc tương tác giữa hai nhánh làm phát sinh lỗi. Ngược lại, phân tích merge result thành công không có nghĩa branch head đã được đánh giá đầy đủ theo chính sách riêng của nhánh nguồn. Nhóm cần hiểu rõ commit nào được phân tích, base nào được dùng, report gắn với SHA nào và điều kiện nào khiến kết quả mất hiệu lực.

Trong continuous inspection, phân biệt hai loại phân tích giúp quality gate phản ánh đúng mã sẽ được tích hợp, giữ feedback sớm cho developer và tránh dùng một kết quả CI cũ để cho phép merge một revision khác.

## 1. Hai đối tượng phân tích khác nhau

Một PR thường có hai nhánh liên quan:

- **Source branch:** nhánh chứa thay đổi đề xuất.
- **Target branch:** nhánh mà PR muốn hợp nhất vào, ví dụ main hoặc develop.

Tại một thời điểm, source branch có một commit đầu nhánh (head), còn target branch có một commit hiện tại (base tip). Hệ thống có thể phân tích riêng từng trạng thái hoặc tạo một commit hợp nhất thử nghiệm từ hai trạng thái đó.

### 1.1. Phân tích branch head

Branch head là commit mới nhất của source branch tại thời điểm phân tích. Analyzer kiểm tra cây mã của commit này và có thể so sánh nó với target branch hoặc merge base để xác định phần mã mới.

Phân tích branch head trả lời:

- Source branch hiện tại có biên dịch không?
- Test của source branch có pass không?
- Mã mới có finding, coverage thấp hoặc duplication vượt chính sách không?
- Các thay đổi trong PR có làm quality gate thất bại không?
- Developer đã sửa đúng revision đang được review chưa?

Điểm mạnh là phản hồi nhanh và dễ liên kết với commit do developer tạo. Tuy nhiên, branch head riêng lẻ chưa chắc đại diện cho kết quả sau khi tích hợp với target branch mới nhất.

### 1.2. Phân tích commit hợp nhất thử nghiệm

Commit hợp nhất thử nghiệm (test merge commit hoặc synthetic merge commit) là một commit tạm được hệ thống tạo để mô phỏng kết quả ghép source branch vào target branch. Nó thường có hai parent: commit của target branch và commit đầu nhánh nguồn, tùy cách nền tảng tạo merge result.

Phân tích này trả lời:

- Hai nhánh có thể kết hợp thành một cây mã hợp lệ không?
- Kết quả tích hợp có biên dịch không?
- Unit test và integration test có pass khi hai thay đổi cùng tồn tại không?
- Thay đổi của PR có xung đột với các cập nhật mới trên target branch không?
- Quality gate trên trạng thái dự kiến tích hợp có đạt không?

Commit thử nghiệm là snapshot phục vụ xác minh. Nó không nhất thiết là commit cuối cùng được tạo sau thao tác merge thực tế.

### 1.3. So sánh nhanh

| Khía cạnh | Branch head analysis | Test merge commit analysis |
|---|---|---|
| Mã được kiểm tra | Cây mã ở commit đầu nhánh nguồn | Cây mã sau khi ghép source với target |
| Câu hỏi chính | Thay đổi của nhánh nguồn có đạt chuẩn không? | Kết quả tích hợp dự kiến có hoạt động không? |
| Target branch | Có thể dùng làm baseline/diff | Là một phần trực tiếp của cây mã được kiểm tra |
| Phát hiện tương tác giữa hai nhánh | Hạn chế | Tốt hơn vì kiểm tra snapshot kết hợp |
| Liên kết report | Source head SHA và analysis ID | Synthetic merge SHA và analysis ID |
| Khi target branch thay đổi | Kết quả branch head có thể vẫn đúng cho source SHA, nhưng không phản ánh base mới | Merge result cũ cần tạo và phân tích lại |
| Giá trị | Feedback sớm, review chất lượng thay đổi | Xác minh tính tương thích khi tích hợp |

Hai loại phân tích bổ sung cho nhau. Tùy chính sách, một pipeline có thể chạy cả hai hoặc dùng branch head cho feedback sớm và merge result làm điều kiện cuối trước khi merge.

## 2. Các commit và mốc trong một pull request

Để đọc đúng kết quả, cần hiểu những mốc Git liên quan.

Giả sử:

- B: commit hiện tại trên target branch.
- H: commit đầu nhánh nguồn.
- M: merge base chung gần nhất của hai nhánh.
- T: commit hợp nhất thử nghiệm được tạo từ B và H.

~~~mermaid
gitGraph
    commit id: "M"
    branch main
    checkout main
    commit id: "B"
    checkout main
    branch feature
    commit id: "H1"
    commit id: "H"
    checkout main
    merge feature id: "T test merge"
~~~

Sơ đồ chỉ minh họa quan hệ lịch sử. Nền tảng có thể tạo synthetic merge ref hoặc merge commit theo cách riêng; SHA và parent chính xác cần lấy từ CI metadata.

### 2.1. Merge base

Merge base là commit tổ tiên chung được Git dùng làm điểm tham chiếu khi so sánh hoặc hợp nhất hai nhánh. Diff của PR thường dựa trên thay đổi từ merge base đến source head, nhưng giao diện và API có thể biểu diễn diff theo cách khác.

Khi target branch tiến thêm commit mới, merge base hoặc nội dung diff có thể thay đổi. Vì vậy, cùng một source head có thể tạo ra merge result khác khi ghép với target branch mới.

### 2.2. Source head

Source head là snapshot mới nhất mà developer đã push lên nhánh nguồn. Mọi lần push có thể tạo SHA mới và làm kết quả phân tích trước đó không còn đại diện cho trạng thái PR hiện tại.

Một PR có nhiều commit vẫn có một head hiện tại. Phân tích branch head kiểm tra cây mã tại commit cuối nhánh; diff PR có thể chứa tổng thay đổi từ merge base đến head, không chỉ phần nội dung của commit cuối cùng.

### 2.3. Target tip

Target tip là commit đầu nhánh hiện tại của nhánh đích. Nó có thể thay đổi trong lúc PR đang được review vì PR khác được merge hoặc maintainer cập nhật target branch.

Nếu merge result được tạo từ target tip cũ, kết quả đó không chứng minh PR còn tích hợp được với target tip mới.

### 2.4. Test merge commit

Test merge commit thường kết hợp source head và target tip tại một thời điểm cụ thể. SHA này nhận diện chính xác cây mã được test. Nếu một trong hai parent thay đổi, synthetic merge commit mới cần được tạo.

Không nên chỉ ghi “PR đã xanh”. Cần biết PR ở source SHA nào, target SHA nào và merge result SHA nào đã được xác minh.

## 3. Branch head analysis kiểm tra những gì?

Phân tích branch head tập trung vào chất lượng của nhánh nguồn và thay đổi mà developer đang đề xuất.

Các kiểm tra thường gặp:

- Biên dịch source và test source.
- Unit test hoặc test suite được chọn.
- Static analysis theo quality profile.
- Coverage và branch coverage.
- Duplication trong mã mới.
- Complexity của method/class/module bị thay đổi.
- Secret, dependency và security scan.
- Quality gate của PR hoặc branch.

### 3.1. Phân tích toàn nhánh và phân tích mã mới

Analyzer có thể phân tích toàn bộ cây mã của branch head, sau đó hiển thị finding mới so với baseline hoặc merge base. Cần phân biệt:

- **Full branch analysis:** quét phạm vi repository được cấu hình.
- **New code analysis:** đánh giá phần mã được xác định là mới.
- **PR diff analysis:** tập trung vào file hoặc dòng thuộc thay đổi của PR.

Các cách này không giống nhau. Một báo cáo có thể quét toàn repository nhưng quality gate chỉ áp dụng điều kiện cho mã mới. Công cụ khác có thể chỉ gửi diff hoặc chỉ phân tích file thay đổi.

Khi đọc kết quả, cần biết scope thực tế để không kết luận rằng toàn bộ repository đã được kiểm tra nếu pipeline chỉ chạy subset.

### 3.2. Ưu điểm của branch head analysis

- Có thể chạy ngay sau mỗi lần push.
- Developer nhận feedback trực tiếp trên commit do mình tạo.
- Finding dễ gắn với dòng mã và diff của PR.
- Phù hợp để chặn lỗi hoặc vi phạm chất lượng mới.
- Không cần chờ hệ thống tạo merge result nếu mục tiêu chỉ là kiểm tra source branch.

### 3.3. Giới hạn của branch head analysis

Branch head không bao gồm những thay đổi chỉ có trên target branch. Ví dụ, source branch vẫn dùng API cũ trong khi target branch vừa đổi interface. Branch head có thể biên dịch thành công trên snapshot riêng của nó, nhưng merge result có thể thất bại.

Tương tự, hai nhánh có thể cùng sửa một quy tắc nghiệp vụ ở các module khác nhau. Mỗi nhánh riêng lẻ đều pass test, nhưng khi tích hợp, giả định giữa chúng không còn đúng.

Do đó, branch head analysis không thay thế kiểm tra kết quả tích hợp khi PR cần merge vào một target branch đang thay đổi.

## 4. Test merge commit analysis kiểm tra những gì?

Test merge commit analysis chạy trên cây mã mô phỏng sau khi source branch được ghép vào target branch. Nó giúp phát hiện vấn đề chỉ xuất hiện khi hai tập thay đổi cùng tồn tại.

### 4.1. Các lỗi có thể chỉ xuất hiện sau merge

- API hoặc method trên target branch đã thay đổi.
- Dependency version được cập nhật ở target branch.
- Cả hai nhánh cùng thay đổi schema hoặc cấu hình.
- Hai thay đổi riêng lẻ đều hợp lệ nhưng phá vỡ invariant khi kết hợp.
- Test fixture hoặc resource bị trùng tên.
- Build script của hai nhánh không tương thích.
- Dependency graph tạo cycle mới.
- Coverage hoặc static analysis thay đổi vì cây mã kết hợp khác baseline.

Ví dụ, source branch thêm lời gọi calculateFee(order, region) trong khi target branch đổi chữ ký thành calculateFee(order, region, policy). Nếu các thay đổi được merge, compile có thể thất bại dù source branch từng compile thành công với phiên bản API cũ.

### 4.2. Ưu điểm

- Xác minh được snapshot dự kiến tích hợp.
- Phát hiện compile/test failure do thay đổi từ target branch.
- Hỗ trợ bảo vệ nhánh chính trước các PR tương tác với nhau.
- Có thể là cơ sở cho merge queue hoặc merge train.
- Cho thấy quality gate trên trạng thái gần với mã sẽ được tích hợp hơn.

### 4.3. Giới hạn

Test merge commit chỉ đại diện cho hai parent cụ thể và cách merge cụ thể tại thời điểm tạo. Nó có thể không phải commit cuối cùng sau khi:
- Target branch tiếp tục tiến.
- Source branch nhận thêm commit.
- PR được rebase.
- Chiến lược merge đổi từ merge commit sang squash hoặc rebase.
- Merge queue ghép thêm PR khác.
- Maintainer sửa conflict theo cách khác với synthetic merge.

Vì vậy, cần gắn report với SHA và parent của merge result, đồng thời tạo lại kết quả khi đầu vào thay đổi.

## 5. Một PR có thể xanh ở branch head nhưng đỏ ở merge result

Đây là tình huống thường gặp và không nhất thiết có nghĩa analyzer chạy sai.

Ví dụ:
- Target branch tại commit B có API PaymentService.authorize(amount).
- Source branch tại commit H gọi API này và test pass.
- Trong lúc PR đang review, target branch được cập nhật và đổi API thành authorize(amount, currency).
- Branch head H vẫn dựa trên trạng thái cũ của target khi developer tạo nhánh.
- Test merge commit T kết hợp B mới với H, compilation thất bại vì lời gọi API không tương thích.

| Kiểm tra | Branch head H | Test merge T |
|---|---|---|
| Source code riêng | Pass | Có trong cây tích hợp |
| API target mới | Không có trong snapshot | Được đưa vào |
| Compile | Pass | Fail |
| Kết luận | Nhánh nguồn tự thân hợp lệ trên snapshot của nó | PR cần cập nhật để tương thích với target mới |

Cách xử lý:
1. Xem source SHA và target SHA của merge result thất bại.
2. Xác định thay đổi API hoặc dependency gây lỗi.
3. Cập nhật source branch bằng merge/rebase theo chính sách nhóm.
4. Sửa code và test theo hợp đồng mới.
5. Push revision mới.
6. Chờ branch head và merge result analysis mới hoàn tất.
7. Chỉ dùng kết quả gắn với revision hiện tại để quyết định merge.

Không nên bỏ qua merge result đỏ chỉ vì branch head xanh. Hai kết quả kiểm tra hai trạng thái mã khác nhau.

## 6. Một PR có thể đỏ ở branch head nhưng xanh ở merge result?

Điều này có thể xảy ra do khác biệt môi trường, cấu hình hoặc phạm vi phân tích, nhưng cần điều tra kỹ.

Một số nguyên nhân:
- Branch head job dùng JDK hoặc dependency cache khác.
- Merge result pipeline có cấu hình test khác.
- Một task chỉ chạy ở pipeline loại này.
- Test flaky hoặc phụ thuộc thứ tự.
- Merge result chứa một thay đổi trên target đã sửa lỗi hoặc thay đổi fixture.
- Analyzer áp dụng baseline/scope khác giữa branch và PR.
- Một report cũ được gắn nhầm vào commit hiện tại.

Không nên kết luận merge result xanh tự động xóa lỗi branch head. Trước tiên, xác định hai pipeline chạy cùng các kiểm tra bắt buộc hay không, và report có gắn đúng commit không.

Nếu branch head failure là lỗi thật, cần sửa hoặc có quyết định ngoại lệ theo chính sách. Nếu đó là lỗi hạ tầng, chạy lại sau khi xác minh nguyên nhân và lưu trạng thái failure ban đầu.

## 7. Phân tích PR diff và baseline

Quality platform thường cần xác định finding nào là mới và finding nào đã tồn tại trước PR. Điều này phụ thuộc cách xác định baseline.

### 7.1. Baseline theo target branch

Một số hệ thống so sánh source branch với target branch hoặc merge base để xác định mã mới. Khi target branch thay đổi, phạm vi diff có thể thay đổi.

Cần ghi:
- Target branch name.
- Target commit SHA.
- Merge base SHA nếu được sử dụng.
- Source head SHA.
- Analysis ID.
- Rule profile revision.
- Cách xác định new code.

### 7.2. Baseline theo ngày hoặc phiên bản

Một số chính sách định nghĩa mã mới theo khoảng thời gian hoặc mốc release. Khi đó, branch head và merge result có thể dùng cùng một định nghĩa new code nhưng snapshot code khác nhau.

Không nên giả định mọi công cụ đều định nghĩa new code theo merge base. Hãy đọc cấu hình và tài liệu của analyzer.

### 7.3. Finding trên merge result

Khi finding được phát hiện trên test merge commit, cần xác định nó thuộc:
- Mã mới trong source branch.
- Mã đã tồn tại trên target branch.
- Tương tác giữa hai thay đổi.
- Vùng mã được tạo ra do merge resolution.
- Một finding cũ đổi vị trí hoặc fingerprint.

Nếu không phân biệt, PR có thể bị gán trách nhiệm cho finding đã có trên target branch hoặc bỏ qua finding mới do tích hợp.

### 7.4. Coverage trên PR

Coverage có thể được đo trên toàn cây merge result hoặc chỉ mã mới trong diff. Hai số liệu này trả lời các câu hỏi khác nhau:

- Coverage toàn cây: test run bao phủ bao nhiêu mã trong snapshot tích hợp?
- Coverage mã mới: phần code mới của PR được test thực thi đến mức nào?
- Coverage diff: các dòng thay đổi có được test đi qua không?

Cần ghi rõ loại coverage trong status check và report. Một tỷ lệ coverage toàn repository cao không chứng minh phần mã PR mới được kiểm tra đầy đủ.

## 8. Cách CI tạo và xác minh test merge commit

Cách tạo merge result tùy nền tảng Git hosting và chiến lược merge. Một số nền tảng tạo synthetic merge ref; một số dùng merged-results pipeline hoặc merge train.

Quy trình khái niệm:

~~~mermaid
flowchart TD
    A[Push source branch] --> B[Nhận source head SHA]
    C[Đọc target branch tip SHA] --> D[Tạo test merge result]
    B --> D
    D --> E[Nhận merge result SHA]
    E --> F[Checkout đúng merge result]
    F --> G[Build và test]
    G --> H[Coverage và static analysis]
    H --> I[Quality gate]
    I --> J[Publish status gắn với SHA]
    J --> K{Đầu vào còn mới?}
    K -- Có --> L[Cho phép merge theo policy]
    K -- Không --> M[Tạo merge result mới và chạy lại]
~~~

Các bước quan trọng:

1. Lấy source head SHA.
2. Lấy target tip SHA.
3. Tạo merge result theo quy tắc của nền tảng.
4. Lưu synthetic merge SHA và hai parent.
5. Checkout đúng cây mã để build.
6. Chạy cùng các bước xác minh bắt buộc.
7. Gắn status/check với đúng SHA.
8. Trước merge, xác minh kết quả vẫn tương ứng với source và target hiện tại.

Nếu nền tảng tạo merge ref tạm, CI cần checkout ref đó thay vì checkout source branch mặc định. Nếu pipeline chạy trên branch head trong khi status được hiển thị như merge result, trạng thái có thể gây hiểu nhầm.

## 9. Status check phải gắn với đúng commit

Một status check chỉ có ý nghĩa cho revision mà nó đã kiểm tra. Nếu status được gắn vào source head SHA nhưng nội dung pipeline thực tế kiểm tra merge SHA, hoặc ngược lại, người review khó biết cây mã nào đã được xác minh.

Nên lưu và hiển thị tối thiểu:
- PR ID.
- Source branch và source head SHA.
- Target branch và target tip SHA.
- Merge base SHA nếu có.
- Test merge SHA nếu có.
- Analysis/build ID.
- Kết quả từng bước bắt buộc.
- Thời điểm hoàn tất.
- Toolchain, analyzer và quality profile version.

### 9.1. Không tái sử dụng status của SHA cũ

Khi developer push commit mới, source head SHA thay đổi. Check pass của SHA trước không chứng minh SHA mới pass.

Khi target branch tiến, merge result SHA có thể thay đổi dù source head không đổi. Check merge result cũ không chứng minh kết quả tích hợp mới pass.

Status cũ có thể vẫn hữu ích cho lịch sử, nhưng không được xem là bằng chứng hiện hành nếu policy yêu cầu kiểm tra revision mới nhất.

### 9.2. Phân biệt Pending, Failed, Passed và Error

CI nên phân biệt:
- **Pending:** pipeline đang chạy hoặc chưa có kết quả cuối.
- **Passed:** tất cả check bắt buộc trên đúng SHA đã hoàn tất và đạt.
- **Failed:** một hoặc nhiều điều kiện chất lượng/test không đạt.
- **Error/Infrastructure failure:** pipeline không thể đưa ra kết luận do môi trường, analyzer hoặc dịch vụ lỗi.
- **Stale:** kết quả đã hoàn tất nhưng gắn với revision cũ.

Không nên hiển thị Error hoặc Missing report như Passed. Cũng không nên coi một pipeline đang chạy là kết quả cuối cùng.

## 10. Khi nào cần chạy lại merge analysis?

Cần tạo lại hoặc xác minh lại merge result khi một trong các đầu vào thay đổi:

- Source branch nhận commit mới.
- Target branch nhận commit mới và chính sách yêu cầu kiểm tra với target tip hiện tại.
- PR được rebase hoặc merge target vào source.
- Conflict được giải quyết theo cách thay đổi cây mã.
- Merge strategy hoặc merge queue candidate thay đổi.
- Build configuration, test data hoặc quality profile thay đổi theo chính sách.
- Report trước đó thất bại do lỗi hạ tầng và chưa có kết quả hợp lệ.

Không nhất thiết mọi thay đổi metadata của PR đều cần chạy lại toàn bộ build. Nhưng bất cứ thay đổi nào làm thay đổi cây mã, môi trường xác minh hoặc policy bắt buộc đều cần đánh giá hiệu lực của status cũ.

### 10.1. Target branch tiến trong lúc PR đang chờ review

Ví dụ:
- PR đã được phân tích trên target SHA B1.
- Một PR khác merge, target branch tiến thành B2.
- Source head H không đổi.
- Merge result cũ T1 = merge(B1, H) không còn đại diện cho trạng thái hiện tại.
- Cần tạo T2 = merge(B2, H) và chạy lại các check bắt buộc.

Nếu merge result mới có conflict, developer phải cập nhật source branch hoặc giải quyết theo quy trình của nền tảng. Không thể dùng kết quả T1 để chứng minh T2 hợp lệ.

## 11. Merge queue và merge train

Một số nền tảng dùng merge queue hoặc merge train để kiểm tra thay đổi theo thứ tự dự kiến tích hợp. Khái niệm này mở rộng từ test merge commit đơn lẻ.

### 11.1. Merge queue

Merge queue xếp các PR đã đạt điều kiện review vào hàng đợi. Nền tảng tạo candidate integration commit để kiểm tra PR với target branch và có thể với các PR đứng trước trong queue.

Candidate có thể thay đổi khi:
- PR trước được merge hoặc bị loại khỏi queue.
- Target branch tiến.
- PR trong queue cập nhật source head.
- Thứ tự tích hợp thay đổi.

Vì vậy, status của candidate queue chỉ hợp lệ cho candidate cụ thể.

### 11.2. Merge train

Merge train thường tạo chuỗi kết quả thử nghiệm theo thứ tự tích hợp dự kiến. Một PR có thể được test cùng những thay đổi sẽ vào trước nó.

Điều này giúp phát hiện tương tác giữa các PR trước khi chúng cùng được đưa vào target branch. Tuy nhiên, nếu candidate train thay đổi, cần xác minh lại theo candidate mới.

### 11.3. Không nhầm merge queue candidate với commit cuối cùng

Candidate integration commit là snapshot để kiểm tra. Commit cuối cùng trên target branch có thể có SHA khác do nền tảng tạo merge commit, squash hoặc rebase. Điều quan trọng là cây mã cuối cùng phải tương ứng với candidate đã được xác minh theo chính sách merge.

Nếu nền tảng có thể thay đổi nội dung khi hoàn tất merge, cần cấu hình để đảm bảo merge chỉ xảy ra khi kết quả được kiểm tra vẫn còn hiệu lực hoặc chạy xác minh hậu merge thích hợp.

## 12. Chiến lược merge ảnh hưởng đến cách hiểu kết quả

Các chiến lược merge phổ biến:

- **Merge commit:** tạo commit có hai parent để giữ lịch sử nhánh.
- **Squash merge:** gộp các commit của PR thành một commit trên target.
- **Rebase merge:** phát lại các commit source lên target branch rồi cập nhật lịch sử.

Chiến lược này có thể tạo SHA cuối khác synthetic merge SHA. Không nên so sánh chỉ bằng commit ID. Cần xác định cây mã và nội dung được xác minh có tương đương với kết quả tích hợp cuối hay không.

### 12.1. Merge commit

Nếu nền tảng tạo merge commit cuối có cùng parent và tree với test merge result, kết quả test có thể áp dụng theo chính sách của nền tảng. Cần xác nhận không có bước sửa hoặc hook thay đổi tree giữa lúc kiểm tra và merge.

### 12.2. Squash merge

Squash tạo commit mới chứa thay đổi tổng hợp. Cây mã có thể tương đương test merge result, nhưng SHA khác. Nếu quy trình yêu cầu status trên SHA cuối, có thể cần post-merge verification hoặc nền tảng đảm bảo tree đã kiểm tra là tree được merge.

### 12.3. Rebase merge

Rebase tạo commit mới trên target branch. Commit SHA thay đổi vì parent thay đổi, dù nội dung patch có thể giữ nguyên. Nếu target tiến hoặc conflict được xử lý, tree cuối có thể khác kết quả đã test. Cần kiểm tra candidate mới theo policy.

### 12.4. Chính sách an toàn

Không nên chỉ nói “CI của PR xanh” mà bỏ qua strategy. Nên ghi rõ:
- Strategy được phép.
- Nền tảng tạo merge candidate ra sao.
- Điều kiện status còn hiệu lực.
- Khi nào phải chạy lại pipeline.
- Có cần xác minh sau merge hay không.

## 13. Quality gate cho branch head và merge result

Quality gate có thể áp dụng ở hai tầng với mục đích khác nhau.

| Gate | Mục tiêu | Ví dụ điều kiện |
|---|---|---|
| Source branch gate | Kiểm soát chất lượng thay đổi do PR tạo ra | Test pass, finding mới không vượt mức, coverage mã mới đạt chính sách |
| Merge result gate | Kiểm tra trạng thái tích hợp | Compile/test pass trên cây kết hợp, không có regression do tương tác |
| Target branch gate | Bảo vệ chất lượng của nhánh chính | Full verification và scan theo chính sách |
| Release gate | Xác minh artifact trước phát hành | Test, security, compatibility và artifact checks |

### 13.1. Tránh kiểm tra trùng lặp không cần thiết

Có thể chạy một số bước ở branch head và merge result, nhưng không phải mọi bước đều cần chạy hai lần. Nhóm có thể:
- Chạy lint nhanh trên branch head.
- Chạy unit test và PR analysis trên branch head.
- Chạy integration/full verification trên merge result.
- Chạy full repository scan theo lịch hoặc trên target branch.

Quyết định cần dựa trên thời gian feedback và rủi ro. Các kiểm tra có khả năng phát hiện lỗi tương tác phải chạy trên merge result hoặc một candidate tích hợp tương đương.

### 13.2. Gate phải rõ điều kiện và phạm vi

Một status tổng hợp như “Quality Gate Passed” nên liên kết đến:
- Các condition đã đánh giá.
- Scope (new code, full branch hay merge result).
- Commit SHA.
- Report và analysis ID.
- Finding mới và ngoại lệ.
- Trạng thái dữ liệu (complete, partial, error).

Nếu scan chưa hoàn tất hoặc thiếu report, gate không nên chuyển sang Passed.

## 14. Ví dụ thực tế: PR thay đổi schema và repository

Giả sử source branch thêm trường currency vào model Order và cập nhật repository để ghi trường này. Cùng lúc, target branch thay đổi migration và cập nhật API đọc đơn hàng.

### 14.1. Branch head analysis

Source branch được tạo từ target cũ. Nó:
- Biên dịch thành công.
- Unit test pass.
- Coverage mã mới đạt ngưỡng.
- Static analysis không có finding mới.

Kết quả cho biết source branch hợp lệ trong snapshot mà nó đang chứa.

### 14.2. Merge result analysis

Target branch đã có migration mới và đổi tên cột cũ. Test merge commit kết hợp hai nhánh cho thấy repository ghi vào cột cũ không còn tồn tại. Integration test thất bại.

Đây là lỗi tương tác giữa hai nhánh, không thể phát hiện chỉ bằng phân tích source branch độc lập.

### 14.3. Remediation

Developer:
1. Xem target SHA và merge SHA đã được kiểm tra.
2. Cập nhật source branch với thay đổi schema mới.
3. Điều chỉnh repository mapping.
4. Bổ sung integration test cho đọc/ghi currency.
5. Push commit mới.
6. Chạy lại branch head analysis.
7. Chờ test merge result mới.
8. Xác nhận status checks gắn với SHA mới đều hoàn tất.

### 14.4. Điều kiện merge

PR chỉ được merge khi:
- Source head mới nhất đã qua các check bắt buộc.
- Merge result dựa trên target tip hiện tại đã qua integration checks.
- Không có required check ở trạng thái Pending, Failed, Error hoặc Stale.
- Review và policy khác đã hoàn tất.

## 15. Điều tra khi kết quả hai loại phân tích không khớp

Khi branch head và merge result cho kết quả khác nhau, hãy so sánh dữ liệu trước khi kết luận.

Checklist điều tra:

1. Source head SHA có giống nhau không?
2. Target tip SHA có giống với lần phân tích trước không?
3. Merge base có thay đổi không?
4. Merge result SHA được tạo từ những parent nào?
5. Pipeline chạy cùng JDK, build tool, dependency và environment không?
6. Task/goal nào thực sự được thực thi?
7. Test nào pass, fail, skip hoặc không được phát hiện?
8. Analyzer dùng cùng quality profile và baseline không?
9. Report có thuộc đúng commit không?
10. Có cache hoặc artifact cũ được dùng lại không?
11. Có flaky test hoặc lỗi hạ tầng không?
12. Merge strategy có tạo tree khác candidate đã kiểm tra không?

Không nên chọn kết quả xanh hơn làm kết quả cuối. Hãy xác định snapshot và policy mà mỗi kết quả đại diện.

## 16. Lưu metadata và report để truy nguyên

Mỗi lần phân tích nên lưu metadata đủ để xác định trạng thái mã đã được kiểm tra.

Một record khái niệm:

~~~yaml
pull_request_analysis:
  pull_request: 123
  source:
    branch: feature/order-currency
    head_sha: 8a4f2c1
  target:
    branch: main
    tip_sha: b71d992
  merge:
    strategy: test-merge
    merge_base_sha: 1f09abc
    synthetic_sha: c42e810
  analysis:
    id: analysis-8842
    type: merge-result
    status: passed
    completed_at: 2026-12-13T10:15:00Z
  verification:
    build_tool: gradle
    java_version: 21
    test_report: artifacts/test-report.xml
    coverage_report: artifacts/jacoco.xml
    quality_profile_revision: quality-profile-17
~~~

Đây là ví dụ mô tả dữ liệu, không phải schema bắt buộc của một nền tảng cụ thể. Cần bảo đảm report path và metadata được lưu trong hệ thống CI thực tế.

Nên lưu cả:
- Analysis của branch head.
- Analysis của merge result.
- Parent SHA của merge result.
- Target tip tại thời điểm chạy.
- Quality profile revision.
- Lịch sử status check.
- Thời điểm kết quả trở thành stale.
- Commit cuối cùng được merge.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ phân tích branch head | Bỏ sót lỗi tương tác với target branch | Chạy merge result verification khi policy yêu cầu |
| Coi merge result cũ luôn còn hiệu lực | Target branch có thể đã tiến | So sánh parent SHA và tạo candidate mới |
| Checkout source branch trong job merge result | Pipeline không test cây tích hợp | Checkout đúng synthetic merge ref/SHA |
| Gắn status vào sai SHA | PR hiển thị xanh cho revision chưa được kiểm tra | Gắn check với commit thực sự được test |
| Coi finding biến mất là fixed | Có thể do scope hoặc baseline thay đổi | Kiểm tra diff, profile và report |
| Dùng report cũ sau lần push mới | Kết luận không thuộc source head hiện tại | Kiểm tra SHA và analysis ID |
| Merge khi check còn pending | Tích hợp trước khi có kết quả cuối | Chỉ cho merge khi required checks hoàn tất |
| Bỏ qua merge result đỏ vì branch head xanh | Tích hợp có thể làm hỏng target | Xử lý nguyên nhân trên candidate mới |
| Chạy hai pipeline với cấu hình khác nhau mà không ghi nhận | Không thể giải thích kết quả khác nhau | Chuẩn hóa toolchain và metadata |
| Coi synthetic merge SHA là commit cuối | Lịch sử và report bị hiểu sai | Lưu rõ loại commit và parent |
| Không chạy lại sau target update | Test trên base cũ | Dùng merge queue hoặc yêu cầu cập nhật candidate |
| Chỉ kiểm tra tổng coverage | Mã mới có thể thiếu test | Xem coverage mã mới/diff riêng |

## 18. Checklist trước khi cho phép merge

- [ ] Biết pipeline đang phân tích branch head hay test merge commit.
- [ ] Source branch và target branch được xác định rõ.
- [ ] Source head SHA được lưu.
- [ ] Target tip SHA và merge base được lưu nếu dùng.
- [ ] Synthetic merge SHA và parent được lưu khi có merge result.
- [ ] Job checkout đúng cây mã cần xác minh.
- [ ] Unit test và integration test bắt buộc đã chạy.
- [ ] Coverage report thuộc đúng commit và scope được ghi rõ.
- [ ] Static analysis dùng đúng profile và baseline.
- [ ] Finding mới được phân biệt với finding cũ trên target.
- [ ] Status check gắn với SHA đã được kiểm tra.
- [ ] Không có required check ở trạng thái Pending, Failed, Error hoặc Stale.
- [ ] Nếu source head thay đổi, các check cần thiết đã chạy lại.
- [ ] Nếu target tip thay đổi, merge result được cập nhật theo policy.
- [ ] Merge queue/merge train candidate còn đúng với thứ tự tích hợp hiện tại.
- [ ] Merge strategy không tạo tree khác với tree đã xác minh mà không có kiểm tra bổ sung.
- [ ] Report, build ID và commit metadata có thể truy nguyên sau merge.

Phân tích branch head và phân tích commit hợp nhất thử nghiệm kiểm tra hai trạng thái mã khác nhau. Branch head analysis xác minh nhánh nguồn và hỗ trợ feedback sớm; test merge commit analysis xác minh kết quả khi ghép với target branch tại một revision cụ thể. Một kết quả chỉ có giá trị cho SHA, parent, cấu hình và lần chạy đã tạo ra nó. Khi lưu metadata đầy đủ, chạy lại kiểm tra nếu source hoặc target thay đổi và chỉ cho phép merge sau khi các required check trên candidate hiện hành hoàn tất, nhóm có thể phát hiện lỗi tích hợp trước khi chúng đi vào nhánh chính.

