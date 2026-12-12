# Đọc sai trạng thái pending và WIP

## Mục tiêu bài học

Trong Pact Broker, **Pending Pacts** và **WIP Pacts** thường xuất hiện cùng quy trình provider verification. Hai khái niệm này liên quan nhưng không cùng ý nghĩa. Nhầm lẫn chúng có thể khiến team tưởng một verification đã pass trong khi thực tế interaction thất bại, hoặc bỏ sót contract mới vì nghĩ Broker sẽ tự động chọn mọi pact chưa được xác minh.

- **Pending** mô tả cách một pact được phân loại đối với một provider branch và cách xử lý kết quả verification thất bại khi tính trạng thái build.
- **WIP (Work In Progress)** mô tả một quy tắc lựa chọn các pact mới để provider thử xác minh sớm, kể cả khi chúng chưa nằm trong tập consumer versions được chọn thông thường.

Có thể nhớ ngắn gọn: **WIP trả lời “nên lấy pact nào để thử?”; Pending trả lời “nếu pact này chưa từng được xác minh thành công trên provider branch, một lần fail có được chặn build hay không?”** Đây là hai trục khác nhau và thường được cấu hình cùng nhau.

Bài học thuộc chương **Chẩn đoán sự cố** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**: thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, cô lập dữ liệu, quản lý version và CI/CD.

Sau bài học, bạn có thể:

- Giải thích Pending Pacts và WIP Pacts theo đúng vai trò trong Pact Broker.
- Phân biệt trạng thái verification thực tế với việc build có bị fail hay không.
- Hiểu vì sao pending được tính theo provider branch.
- Hiểu WIP date filter và consumer version selectors ảnh hưởng tập pact được xác minh thế nào.
- Chẩn đoán các trường hợp pact mới không được chọn, pact cũ vẫn pending hoặc verification fail nhưng build vẫn xanh.
- Cấu hình provider branch, consumer branch, pending và WIP có chủ đích.
- Đọc log, Broker UI và verification result mà không suy luận nhầm.
- Thiết kế CI/CD để vừa nhận phản hồi sớm từ WIP pacts vừa bảo vệ các consumer versions đang được triển khai.
- Phân biệt pending/WIP với can-i-deploy và deployment records.

## 1. Bối cảnh: Pact Broker chọn pact cho provider verification

Giả sử có hai ứng dụng:

- **Checkout** là consumer, gọi API của **Pricing**.
- **Pricing** là provider, triển khai API mà Checkout sử dụng.

Checkout tạo Pact mô tả các interactions cần thiết rồi publish pact lên Pact Broker. Pricing chạy provider verification để replay những interactions đó trên implementation hiện tại. Kết quả verification được publish lại cho Broker gắn với provider version và provider branch.

Một provider build không nhất thiết xác minh mọi pact từng được publish. Nó thường chọn một tập consumer versions theo selectors, ví dụ:

- Consumer versions đang deployed hoặc released.
- Consumer version mới nhất của một branch được quan tâm.
- Các branch/versions được chỉ định rõ.
- Những pact mới đang được phát triển và cần provider kiểm tra sớm.

Pending và WIP giúp quản lý hai vấn đề khác nhau trong quá trình chọn và đánh giá tập pact đó.

~~~mermaid
flowchart TD
  A["Consumer publish Pact"] --> B["Pact Broker lưu pact + version + branch"]
  B --> C["Provider verifier chọn pact"]
  C --> D["Consumer version selectors"]
  C --> E["WIP selection theo mốc thời gian"]
  D --> F["Tập pact cần xác minh"]
  E --> F
  F --> G["Replay interactions trên provider"]
  G --> H["Kết quả verification"]
  H --> I{"Pact đang pending trên provider branch?"}
  I -- "Có" --> J["Ghi nhận kết quả pending; failure có thể không chặn build"]
  I -- "Không" --> K["Failure có thể làm provider build thất bại"]
  J --> L["Publish verification result"]
  K --> L
~~~

Sơ đồ mô tả ý nghĩa tổng quát. Cách bật feature, tên option và chi tiết kết quả phụ thuộc phiên bản Pact Broker và provider verifier đang dùng.

## 2. Pending Pacts là gì?

Một pact được xem là **pending đối với một provider branch** khi pact đó chưa có lần provider verification thành công đáp ứng điều kiện của Broker cho branch đó.

Pending là trạng thái tương đối, không phải một nhãn vĩnh viễn gắn vào file pact. Cùng một pact có thể đã được xác minh thành công trên provider branch chính nhưng vẫn pending đối với một provider branch khác chưa từng xác minh nó thành công.

Ví dụ:

- Pricing branch main đã xác minh thành công pact của Checkout version 2.8.0.
- Pricing branch feature/new-tax chưa từng xác minh thành công pact đó.
- Với main, pact đã có bằng chứng thành công.
- Với feature/new-tax, pact vẫn có thể pending.

Pending feature giúp provider team tiếp nhận contract mới mà chưa phải chặn ngay mọi build chỉ vì implementation chưa được cập nhật để đáp ứng contract vừa xuất hiện. Provider vẫn chạy verification và Broker vẫn lưu kết quả; cơ chế pending điều chỉnh tác động của failure tới build gate theo cấu hình.

### 2.1. Pending không có nghĩa là verification đã pass

Đây là nhầm lẫn nghiêm trọng nhất.

Giả sử Pact verification chạy và một interaction thất bại:

- Verification result thực tế là **failed**.
- Nếu pact được phân loại pending và pending feature được bật đúng cách, failure có thể được ghi nhận là pending failure.
- Provider build có thể tiếp tục thay vì bị fail bởi pact mới đó.
- Team vẫn cần xem failure, xác định nguyên nhân và xử lý.

Không được diễn giải “pending failure không chặn build” thành “contract tương thích”. Pending không biến response sai thành response đúng, không sửa Pact và không thay thế provider verification.

### 2.2. Khi nào pact hết pending?

Thông thường, một pact không còn pending đối với provider branch sau khi provider branch đó có verification thành công cho pact/version tương ứng theo quy tắc của Broker.

Khi đã có bằng chứng thành công:

- Pact được xem là đã được provider branch xác minh.
- Một lần verification thất bại về sau có thể trở thành failure chặn build.
- Branch khác của cùng provider vẫn có thể có trạng thái pending riêng.

Điểm quan trọng là trạng thái được xét trong mối quan hệ giữa consumer pact/version và provider branch, không nên chỉ nhìn một nhãn chung rồi áp dụng cho mọi branch.

### 2.3. Pending phụ thuộc provider branch

Provider branch phải được truyền chính xác khi chạy verification. Nếu provider build không publish branch metadata hoặc truyền sai branch name, Broker có thể không tính pending theo branch mà team mong đợi.

Ví dụ:

| Provider branch | Đã có successful verification? | Pending đối với branch này? |
| --- | --- | --- |
| main | Có | Không |
| release/2.x | Có | Không |
| feature/new-tax | Chưa | Có thể có |
| feature/new-tax | Có sau khi sửa | Không còn pending theo bằng chứng mới |

Một kết quả trên main không tự chứng minh feature branch đã tương thích. Ngược lại, feature branch pass cũng không tự thay thế bằng chứng cần thiết cho release branch.

## 3. WIP Pacts là gì?

**WIP Pacts** là cơ chế để provider verifier tự động lấy thêm các pact mới đang được phát triển, thường dựa trên mốc thời gian cấu hình, ngoài các pact được chọn bởi consumer version selectors thông thường.

Mục tiêu là giúp provider phát hiện sớm contract mới từ consumer branch. Nếu chỉ chọn consumer versions đang deployed/released, một pact mới từ pull request của Checkout có thể chưa nằm trong tập được chọn. WIP selection giúp provider thử xác minh pact đó trước khi consumer được phát hành.

Ví dụ:

- Checkout tạo branch feature/new-checkout-flow.
- Consumer test publish pact mới lên Broker.
- Checkout version chưa deployed hoặc released.
- Provider selectors chỉ chọn các consumer versions đang deployed.
- Nếu bật WIP selection với mốc thời gian phù hợp, provider verification có thể nhận thêm pact mới này để kiểm tra sớm.

WIP là quy tắc **chọn pact**, không phải kết luận rằng pact đã tương thích hoặc đã được triển khai.

### 3.1. Mốc WIP date có ý nghĩa gì?

Một cấu hình WIP thường có mốc ngày, ví dụ:

~~~text
includeWipPactsSince = 2026-12-01
~~~

Ý nghĩa tổng quát: cho phép provider verifier đưa vào tập kiểm tra những pact thỏa điều kiện WIP được Broker xác định kể từ mốc ngày đó.

Mốc này:

- Là bộ lọc thời gian cho WIP selection.
- Không phải ngày hết hạn của pact.
- Không phải ngày branch được merge.
- Không chứng minh consumer đã release hoặc deploy.
- Không tự động bảo đảm mọi pact cũ hơn đều đã được xác minh.
- Cần được hiểu theo timestamp/publication metadata mà Broker dùng, không nên thay bằng phỏng đoán từ thời điểm commit.

Tên option và cách truyền ngày có thể khác giữa verifier integrations. Luôn đối chiếu tài liệu của Pact Broker và provider verifier version thực tế.

### 3.2. WIP không có nghĩa là Git branch đang ở trạng thái WIP

Một pact có thể được chọn như WIP dù team không dùng nhãn WIP trong Git, Jira hoặc pull request.

WIP trong Pact Broker là thuật ngữ của feature chọn pact. Nó không đọc trạng thái task, không suy ra pull request draft, và không có nghĩa source code chưa commit.

Tương tự, pact từ branch có tên feature không tự động được chọn chỉ vì tên branch chứa chữ feature. Việc chọn còn phụ thuộc Broker metadata, selectors, WIP policy và thời điểm publish.

## 4. Phân biệt hai trục Pending và WIP

| Câu hỏi | Pending Pacts | WIP Pacts |
| --- | --- | --- |
| Mục đích chính | Điều chỉnh cách failure ảnh hưởng provider build | Bổ sung pact mới vào tập verification |
| Trả lời câu hỏi | Pact này đã được xác minh thành công trên provider branch chưa? | Pact mới nào nên được thử xác minh sớm? |
| Phụ thuộc branch | Có, trạng thái được xét theo provider branch | Thường liên quan consumer branch/version metadata và provider verification context |
| Yếu tố thời gian | Không phải bộ lọc thời gian chính | Có mốc WIP date |
| Tác động trực tiếp | Có thể làm pending failure không chặn build | Làm pact mới được chọn để chạy |
| Có chứng minh tương thích? | Không | Không |
| Có thay thế consumer selectors? | Không | Không; thường bổ sung vào tập đã chọn |
| Có thay thế can-i-deploy? | Không | Không |

Một cách đọc đúng là:

1. Consumer selectors chọn các consumer versions mà provider cần bảo vệ.
2. WIP selection có thể bổ sung các pact mới đang phát triển.
3. Provider verifier chạy các interactions đã chọn.
4. Pending logic xác định failure nào thuộc pact chưa được xác minh thành công trên provider branch và được xử lý theo policy pending.
5. Kết quả vẫn được ghi nhận để team xem và theo dõi.

### 4.1. WIP và Pending có thể cùng xuất hiện

Một pact được đưa vào tập verification bởi WIP selection có thể đồng thời là pending đối với provider branch nếu branch đó chưa có successful verification phù hợp.

Hai khái niệm không loại trừ nhau:

- WIP giải thích vì sao pact được đưa vào lần chạy.
- Pending giải thích vì sao failure của pact đó có thể được xử lý khác với failure của pact đã được xác minh thành công trước đây.

Không nên gắn nhãn WIP rồi kết luận nó luôn được miễn fail build. Cũng không nên thấy pending rồi kết luận pact đó chắc chắn được chọn bởi WIP; nó có thể đến từ consumer version selectors thông thường.

## 5. Ví dụ theo dòng thời gian

Giả sử Pricing provider branch main đang xác minh các Pact của Checkout.

| Thời điểm | Sự kiện | Ý nghĩa |
| --- | --- | --- |
| Ngày 1 | Checkout version 2.7.0 publish pact | Pact mới xuất hiện trên Broker |
| Ngày 2 | Pricing main xác minh pact và PASS | Có successful verification trên main |
| Ngày 5 | Checkout version 2.8.0 publish pact có interaction mới | Pact mới có thể pending trên main |
| Ngày 5 | Pricing main chạy WIP selection | Pact mới có thể được chọn sớm |
| Ngày 5 | Verification của pact mới FAIL | Kết quả là failure; nếu được đánh dấu pending, có thể không chặn build |
| Ngày 7 | Pricing thêm implementation và verification PASS | Pact được xác minh thành công trên main |
| Ngày 10 | Pricing vô tình làm hỏng interaction mới | Failure sau successful verification có thể chặn build |

Dòng thời gian cho thấy pending không phải một cách bỏ qua test mãi mãi. Nó tạo khoảng đệm khi contract mới xuất hiện để provider có thể tiếp nhận thay đổi mà không làm mọi provider build thất bại ngay lập tức.

### 5.1. Ví dụ khi provider có nhiều branch

| Consumer pact | Provider main | Provider feature/pricing-v2 |
| --- | --- | --- |
| Checkout 2.7.0 | PASS đã xác minh | Chưa xác minh, có thể pending |
| Checkout 2.8.0 | Pending failure | Pending failure |
| Checkout 2.8.0 sau khi provider sửa | PASS | Chưa chạy lại |
| Checkout 2.8.0 sau khi feature branch sửa | PASS trên main | PASS trên feature/pricing-v2 |

Không sao chép trạng thái verification của main sang feature branch. Cần publish kết quả cho đúng provider version và branch đã chạy test.

## 6. Consumer version selectors vẫn là nền tảng

WIP không thay thế việc chọn các consumer versions đang thực sự sử dụng provider.

Một provider cần xác minh các consumer versions liên quan đến môi trường triển khai, ví dụ:

- Versions đang deployed ở production.
- Versions đã released và vẫn được hỗ trợ.
- Latest version trên các consumer branches quan trọng.
- Các versions do team chọn rõ ràng theo release policy.

WIP selection bổ sung các pact mới để phát hiện vấn đề sớm. Nếu team chỉ dùng WIP mà không chọn deployed/released consumers, provider có thể bỏ sót contract của ứng dụng đang chạy trong production.

### 6.1. Phân biệt selectors với WIP date

| Cấu hình | Vai trò |
| --- | --- |
| Consumer version selectors | Chọn consumer versions cần bảo vệ theo trạng thái/branch/version |
| WIP date | Bổ sung pact mới theo chính sách WIP |
| Provider branch | Xác định branch của provider đang được xác minh |
| Pending enabled | Bật xử lý pending failures theo feature và verifier |
| Provider version | Gắn verification result với bản provider thực sự được test |

Nếu một consumer version đang deployed nhưng pact cũ hơn WIP date, selector vẫn có thể chọn nó. WIP date không nên được dùng như bộ lọc duy nhất cho toàn bộ provider verification.

### 6.2. Ví dụ tập pact được chọn

Giả sử Checkout có các versions:

- 2.6.0 đang deployed production.
- 2.7.0 đã released cho staging.
- 2.8.0 đang phát triển trên feature branch.
- 2.9.0 là pact vừa publish từ một thử nghiệm khác.

Provider policy có thể:

1. Chọn 2.6.0 vì đang deployed.
2. Chọn 2.7.0 vì đã released và còn liên quan.
3. Bổ sung 2.8.0 bằng WIP nếu nằm trong mốc thời gian và thỏa điều kiện.
4. Không nhất thiết chọn 2.9.0 nếu nó nằm ngoài selectors và WIP policy.

Chính sách cụ thể phụ thuộc branch, version metadata, selectors và Broker. Đừng kết luận một pact bị bỏ qua chỉ vì nó chưa deployed; kiểm tra tập selectors và WIP selection thực tế.

## 7. Cấu hình provider branch, pending và WIP

Provider verification cần truyền đủ metadata để Broker tính toán đúng:

- Provider name.
- Provider version bất biến, thường gắn commit/build.
- Provider branch.
- Consumer version selectors.
- Pending feature flag nếu verifier/Broker hỗ trợ.
- WIP date nếu muốn chọn thêm pact mới.
- Broker URL và credentials.
- Kết quả verification được publish trở lại Broker.

### 7.1. Ví dụ cấu hình ở mức ý nghĩa

Một cấu hình minh họa, không phải file cấu hình copy-paste cho mọi verifier:

~~~yaml
providerVerification:
  providerName: pricing-service
  providerVersion: BUILD_COMMIT_SHA
  providerBranch: main
  enablePendingPacts: true
  includeWipPactsSince: "2026-12-01"
  consumerVersionSelectors:
    - deployedOrReleased: true
~~~

Tên property ở trên được dùng để giải thích ý nghĩa. Tên option thực tế có thể khác giữa Pact JVM, Ruby verifier, CLI, plugin Maven/Gradle và các integration version.

Không tự tạo một key YAML rồi cho rằng verifier tự hiểu. Hãy ánh xạ từng ý nghĩa sang option được tài liệu phiên bản đang dùng hỗ trợ.

### 7.2. Provider branch phải là branch đang được build

Ví dụ provider pipeline đang chạy branch:

~~~text
feature/pricing-rounding
~~~

nhưng verifier lại publish metadata:

~~~text
providerBranch = main
~~~

Broker có thể gắn kết quả vào sai branch context. Điều này làm trạng thái pending bị tính sai so với mong đợi và gây nhầm lẫn khi xem Broker UI.

Lấy branch name từ CI environment của đúng job. Đừng hardcode main cho tất cả builds nếu pipeline còn chạy feature/release branches.

### 7.3. Provider version phải bất biến

Provider version nên là commit SHA hoặc build identifier không bị tái sử dụng cho source khác. Nếu nhiều commit dùng cùng version, verification result có thể khó truy vết hoặc ghi đè thông tin mà team cần phân biệt.

Gắn kết quả với:

- Provider version.
- Provider branch.
- Commit SHA.
- Build URL hoặc CI run ID.
- Verifier/tool version.
- Tập consumer pacts đã được xác minh.

## 8. Vì sao pending failure không chặn build?

Pending Pacts được thiết kế để provider có thể nhận pact mới mà không phải biến mọi thay đổi consumer đang phát triển thành lỗi build provider ngay lập tức.

Ví dụ Checkout bổ sung interaction cho trường hợp áp mã giảm giá. Pricing chưa triển khai endpoint hoặc response field mới. Provider verification thất bại là kết quả có ích: nó cho biết contract mới chưa được provider đáp ứng.

Nếu pact đó đang pending và provider verifier được cấu hình đúng, pipeline có thể:

- Ghi nhận interaction failure.
- Đánh dấu kết quả là pending failure.
- Cho phép provider build tiếp tục theo pending policy.
- Giữ failure hiển thị để provider team biết cần hỗ trợ consumer.

Điều này hỗ trợ phát triển song song. Checkout có thể viết contract trước, Pricing có thời gian triển khai, nhưng lỗi vẫn hiện diện trong Broker.

### 8.1. Pending failure không được biến thành “xanh giả”

Một dashboard hoặc log có thể cho thấy provider build PASS vì không có failure chặn build. Nhưng trong chi tiết verification vẫn có pending failures.

Team cần phân biệt:

| Kết quả hiển thị | Cách diễn giải |
| --- | --- |
| Verification PASS | Provider đáp ứng interactions được xác minh |
| Verification FAIL, pact pending | Interaction thất bại nhưng policy pending có thể không chặn build |
| Provider build PASS có pending failures | Build được phép tiếp tục; còn contract chưa đáp ứng |
| Provider build FAIL với non-pending failure | Một pact đã có bằng chứng thành công trước đó hoặc không được xem là pending đã thất bại |
| No pacts to verify | Không có pact được chọn; không đồng nghĩa provider tương thích với mọi consumer |

Nếu chỉ nhìn exit code của CI mà không đọc report, team có thể bỏ sót contract mới đang fail.

### 8.2. Pending không phải cơ chế bỏ qua assertion

Verifier vẫn chạy interactions. Pending không có nghĩa:

- Bỏ qua test body.
- Bỏ qua provider state.
- Không lưu kết quả.
- Tự đánh dấu PASS.
- Xóa pact khỏi Broker.
- Tắt kiểm tra compatibility.

Nó thay đổi tác động của một số failure lên build gate, không thay đổi kỳ vọng của consumer.

## 9. Vì sao WIP pact không xuất hiện?

Một pact mới có thể không được chọn vì nhiều nguyên nhân:

1. Pact chưa được publish lên Broker.
2. Consumer version metadata không có branch hoặc timestamp như mong đợi.
3. Pact nằm ngoài WIP date window.
4. WIP option chưa được truyền vào verifier.
5. Provider verifier version không hỗ trợ option đang dùng.
6. Consumer selectors và WIP policy được cấu hình sai.
7. Broker không có quyền truy cập pact/consumer version.
8. Pact đã được xác minh thành công hoặc không còn đáp ứng điều kiện WIP theo policy.
9. Provider name hoặc pacticipant identity bị sai.
10. Pipeline đang dùng Broker URL/environment khác với nơi consumer publish pact.

Không nên sửa bằng cách mở rộng WIP date thật xa ngay lập tức. Trước hết xác minh pact có tồn tại và metadata nào đã được publish.

### 9.1. Kiểm tra theo thứ tự

| Bước | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| 1 | Pact có nằm trong Broker không? | Pacticipant/version và pact details |
| 2 | Consumer branch có đúng không? | Branch metadata trên version |
| 3 | Pact được publish khi nào? | Publication timestamp |
| 4 | WIP date có bao gồm pact không? | So sánh timestamp và mốc cấu hình |
| 5 | Verifier có nhận WIP option không? | Effective configuration/command log |
| 6 | Provider branch có đúng không? | CI branch metadata và Broker verification |
| 7 | Broker có trả pact cho lần chạy không? | Verifier selection log hoặc request diagnostics |
| 8 | Test có thực sự chạy không? | Verification report và interaction count |

## 10. Vì sao pact vẫn pending sau khi provider đã sửa?

Có nhiều nguyên nhân:

- Verification pass chỉ chạy local nhưng chưa publish result lên Broker.
- Kết quả được publish với provider version khác.
- Provider branch không được gửi hoặc gửi sai.
- Provider verification chạy trên Broker khác.
- Pact mới có nội dung/version khác với pact vừa pass.
- Verification result không gắn đúng consumer version.
- Job publish kết quả bị lỗi hoặc bị bỏ qua.
- Team xem nhầm branch hoặc pacticipant.

### 10.1. Kiểm tra đúng quan hệ version/branch

Đối chiếu cùng một chuỗi thông tin:

~~~text
Consumer: checkout
Consumer version: 2.8.0
Consumer branch: feature/new-checkout-flow
Pact published: timestamp + revision
Provider: pricing-service
Provider version: commit SHA của job verification
Provider branch: main
Verification result: success/failure + timestamp
~~~

Không chỉ xem tên pact file hoặc provider name. Một verification thành công cho consumer 2.7.0 không tự làm pact 2.8.0 hết pending nếu nội dung/identity của pact khác.

### 10.2. Xác nhận kết quả đã được publish

Provider verifier chạy thành công trên máy không đủ để Broker cập nhật trạng thái. Cần xác nhận publish step:

- Có Broker credentials đúng quyền.
- Đã bật publish verification result.
- Provider version và branch metadata đúng.
- Request tới đúng Broker.
- Response từ Broker cho biết result được ghi nhận.
- Broker UI/API hiển thị verification result tương ứng.

Nếu publish step fail, đừng đánh dấu pact đã verified chỉ dựa trên test report local.

## 11. Vì sao một pact đang pending nhưng build vẫn fail?

Pending không phải lời hứa mọi lỗi liên quan đến pact sẽ được bỏ qua. Kiểm tra:

- Pending feature có được bật trong verifier không?
- Provider branch có được truyền không?
- Pact có thực sự được Broker phân loại pending cho branch đó không?
- Failure có phải từ một pact khác không?
- Có generated test, unit test hoặc integration test ngoài Pact đang fail không?
- Có nhiều verifier jobs và một job không dùng pending configuration không?
- Plugin/verifier version có hỗ trợ pending feature không?
- CI có dùng exit code hoặc quality gate riêng ngoài verifier không?

Một build có thể có pending failure nhưng vẫn fail do một non-pending pact khác hoặc do unit test. Đọc log từng failure, không suy từ một dòng tổng kết.

### 11.1. Pending có thể khác nhau giữa các provider branches

Pact đang pending trên feature branch không có nghĩa nó pending trên main. Nếu provider main đã từng xác minh thành công, failure sau đó có thể chặn main dù feature branch vẫn đang trong quá trình tiếp nhận pact.

Vì vậy, hãy kiểm tra provider branch trong kết quả thay vì chỉ xem trạng thái pending chung trong một màn hình tổng hợp.

## 12. WIP date quá rộng hoặc quá hẹp

WIP date là một chính sách lựa chọn. Chọn sai có thể làm provider verification mất tác dụng hoặc trở nên quá nặng.

### 12.1. Mốc quá gần hiện tại

Nếu mốc chỉ bao phủ vài giờ gần nhất:

- Consumer branch publish pact từ hôm trước có thể không được chọn.
- Pact mới từ branch đang được phát triển có thể bị bỏ qua.
- Provider chỉ thấy các pacts được selectors thông thường chọn.

### 12.2. Mốc quá xa

Nếu mốc bao phủ thời gian quá dài:

- Nhiều pact thử nghiệm cũ có thể được đưa vào.
- Provider build có thể mất nhiều thời gian.
- Team nhận nhiều pending failures không còn liên quan.
- Khó phân biệt contract mới cần phối hợp với pact cũ đã bỏ dở.

### 12.3. Chọn policy theo cadence của team

Ví dụ:

- Team deploy nhiều lần mỗi ngày có thể chọn một cửa sổ WIP ngắn nhưng đủ cho vòng đời pull request.
- Team release theo tuần có thể cần cửa sổ dài hơn.
- Branch tồn tại nhiều tháng cần consumer selectors hoặc cleanup policy riêng; không nên trông chờ WIP date giải quyết mọi thứ.

Mốc date nên được review định kỳ cùng tốc độ publish pact và thời gian tồn tại của feature branches.

## 13. Pending debt: pact mới fail quá lâu

Pending giúp provider tiếp nhận contract mới, nhưng pending failures kéo dài là dấu hiệu hai team chưa hoàn tất phối hợp.

Một backlog pending lớn có thể cho thấy:

- Consumer publish contract trước khi provider sẵn sàng.
- Provider không theo dõi WIP failures.
- Consumer branch tồn tại quá lâu.
- Provider selectors thiếu các consumer versions quan trọng.
- Contract được tạo thử nghiệm nhưng không được dọn dẹp.
- Provider branch không publish đúng metadata nên trạng thái không được cập nhật.
- Team hiểu nhầm build xanh là contract đã pass.

### 13.1. Quy trình xử lý pending pact

1. Xác định consumer, version, branch và interaction đang fail.
2. Xem WIP hoặc selector nào đã đưa pact vào verification.
3. Xác định provider branch và provider version của lần chạy.
4. Phân loại lỗi: provider chưa triển khai, contract sai, fixture/state sai, hoặc verifier configuration.
5. Ghi nhận owner và thời điểm cần xử lý.
6. Cập nhật provider hoặc phối hợp điều chỉnh contract.
7. Chạy lại provider verification.
8. Xác nhận successful result đã được publish.
9. Theo dõi pact không còn pending trên provider branch cần bảo vệ.
10. Nếu pact không còn được sử dụng, xử lý branch/version theo policy lifecycle; không xóa bằng chứng chỉ để làm dashboard xanh.

### 13.2. Không để pending trở thành nơi chứa mọi lỗi

Pending failures nên được xem là công việc đang chờ xử lý. Nếu mọi pact mới đều được coi là pending vô thời hạn, provider team mất tín hiệu cảnh báo về thay đổi consumer và release risk.

Đặt ownership giữa consumer/provider teams và có cơ chế theo dõi pending failures theo tuổi, branch và mức độ ảnh hưởng.

## 14. Phân biệt pending/WIP với can-i-deploy

Pending/WIP là feature liên quan đến provider verification và lựa chọn pact. **can-i-deploy** là quyết định compatibility cho việc triển khai một consumer/provider version vào environment dựa trên bằng chứng Broker và deployment state.

Chúng trả lời các câu hỏi khác nhau:

| Công cụ/khái niệm | Câu hỏi |
| --- | --- |
| Consumer version selectors | Consumer versions nào cần được provider xác minh? |
| WIP Pacts | Có pact mới nào nên được đưa vào verification sớm? |
| Pending Pacts | Failure của pact chưa được provider branch xác minh thành công được xử lý thế nào? |
| Verification result | Provider version có đáp ứng pact cụ thể không? |
| can-i-deploy | Version định deploy có tương thích với các versions đang liên quan trong environment không? |
| record-deployment | Version nào thực sự đã được triển khai vào environment? |

Một pending failure không phải bằng chứng deploy được. Một WIP pact được chọn cũng không có nghĩa consumer version đã released. Trước khi triển khai, vẫn cần chạy compatibility check theo environment và ghi deployment record sau khi deploy thành công.

### 14.1. Không bỏ deployed consumers khỏi selectors để giảm failure

Nếu provider build fail vì một consumer version đang deployed, giải pháp không phải bỏ version đó khỏi selector để làm CI xanh. Cần xử lý contract incompatibility hoặc có kế hoạch rollout tương thích.

Pending/WIP giúp phát triển song song, nhưng không được dùng để che rủi ro với versions đang chạy.

## 15. Quy trình đọc Broker UI và verification logs

Khi một trạng thái trông bất thường, đọc thông tin theo cùng một thứ tự.

### 15.1. Trong Pact Broker

Kiểm tra:

- Consumer pacticipant name.
- Consumer version và branch.
- Pact publication timestamp.
- Provider pacticipant name.
- Provider version và branch.
- Verification status/result và thời gian.
- Pact content/revision đang được xem.
- Những consumer versions/branches được provider selectors chọn.
- Thông tin pending nếu Broker UI/version hiển thị.

Đừng chỉ dựa vào màu sắc hoặc một nhãn tổng hợp. Mở chi tiết interaction failure và xác nhận đúng consumer/provider versions.

### 15.2. Trong provider verifier logs

Tìm các thông tin:

- Broker URL/environment.
- Provider name/version/branch.
- Consumer version selectors được truyền.
- WIP date option có được nhận không.
- Pending option có được bật không.
- Số pact được tải/chọn.
- Consumer versions/branches tương ứng.
- Interaction nào pass/fail.
- Pact nào được xem là pending.
- Verification result có được publish hay không.

Nếu log không cho biết pact selection, bật mức log/diagnostics phù hợp theo verifier version. Không suy ra số pact đã kiểm tra từ số file trong thư mục local.

### 15.3. Trong CI job

Đối chiếu:

- Branch name từ CI với provider branch được gửi.
- Commit SHA với provider version.
- Job đang chạy đúng profile/command.
- Secrets và Broker URL.
- Test report và exit code.
- Publish verification step.
- can-i-deploy step nếu pipeline có release gate.

Một provider build có thể chạy nhiều job: unit tests, provider verification, publish result và deployment checks. Xác định job nào tạo ra trạng thái đang xem.

## 16. Ví dụ các tình huống thường gặp

### Tình huống A: WIP pact fail nhưng provider build vẫn PASS

**Hiện tượng:** Checkout vừa publish pact cho feature mới. Pricing build chọn pact bằng WIP và interaction thất bại. CI provider vẫn xanh.

**Diễn giải đúng:** Pact đã được chạy và thất bại; nếu nó pending và pending feature được bật, failure có thể không chặn build. Provider team vẫn phải xem pending failure.

**Cách xử lý:** Mở verification detail, xác định interaction fail, assign owner và chạy lại sau khi provider hỗ trợ contract.

### Tình huống B: WIP pact không xuất hiện trong provider verification

**Hiện tượng:** Consumer publish pact mới nhưng provider job chỉ chạy các consumer versions đã deployed.

**Nguyên nhân có thể:** WIP option không được truyền, date window quá hẹp, consumer branch metadata thiếu hoặc verifier version không hỗ trợ cấu hình đang dùng.

**Cách xử lý:** Xác nhận pact trên Broker, publication time, branch metadata và effective verifier options; sau đó chạy lại với WIP policy phù hợp.

### Tình huống C: Pact pending trên feature branch nhưng không pending trên main

**Hiện tượng:** Cùng một consumer pact có trạng thái khác nhau khi Pricing chạy trên hai branch.

**Diễn giải đúng:** Pending được tính trong ngữ cảnh provider branch. Main có thể đã từng verify thành công, còn feature branch chưa có bằng chứng đó.

**Cách xử lý:** Xem provider branch trong từng verification result và bảo đảm pipeline truyền đúng branch.

### Tình huống D: Pact đã PASS local nhưng Broker vẫn hiển thị pending

**Hiện tượng:** Developer chạy test pass, nhưng Broker không đổi trạng thái.

**Nguyên nhân có thể:** Không publish result, sai Broker URL, thiếu provider branch/version, hoặc publish cho pact version khác.

**Cách xử lý:** Kiểm tra publish step và xác nhận Broker lưu verification result đúng consumer pact, provider version và branch.

### Tình huống E: Provider build fail dù pact được cho là pending

**Hiện tượng:** Team nghĩ pact mới đang pending nên build phải xanh, nhưng CI đỏ.

**Nguyên nhân có thể:** Pending feature không bật, provider branch không đúng, pact không pending theo Broker, một pact khác non-pending fail hoặc test suite khác fail.

**Cách xử lý:** Phân tích từng failure trong log; không tắt toàn bộ provider verification để xử lý một trạng thái.

### Tình huống F: Provider build xanh nhưng can-i-deploy fail

**Hiện tượng:** Provider verification không chặn build do pending failures, nhưng release compatibility check vẫn fail.

**Diễn giải đúng:** Hai bước bảo vệ các mục tiêu khác nhau. Provider build có thể tiếp tục để phát triển contract mới; can-i-deploy vẫn phải bảo vệ versions liên quan đến environment.

**Cách xử lý:** Xác định consumer/provider versions đang deployed/released và xử lý incompatibility trước rollout.

## 17. Checklist cấu hình an toàn

### Broker và identity

- [ ] Provider name khớp pacticipant đã đăng ký.
- [ ] Provider version là immutable build/commit identity.
- [ ] Provider branch là branch thực tế đang chạy.
- [ ] Consumer branch/version metadata được publish đầy đủ.
- [ ] Provider verifier dùng đúng Broker URL và credentials.

### Selection

- [ ] Consumer selectors bao phủ versions đang deployed/released cần bảo vệ.
- [ ] WIP selection được bật nếu team muốn xác minh pact mới sớm.
- [ ] WIP date phù hợp với cadence phát triển.
- [ ] Đã xác nhận verifier version hỗ trợ WIP option.
- [ ] Log cho biết pact nào được chọn và vì sao.
- [ ] Không dùng WIP thay thế selectors cho production consumers.

### Pending behavior

- [ ] Pending feature được bật có chủ đích.
- [ ] Provider branch được truyền để Broker tính trạng thái.
- [ ] Team hiểu pending failure vẫn là verification failure.
- [ ] Pending failures được theo dõi và có owner.
- [ ] Successful verification được publish lên Broker.
- [ ] Branch khác không bị coi là đã verify chỉ vì main đã PASS.

### Release safety

- [ ] Provider verification chạy trên implementation thật.
- [ ] Consumer versions đang deployed không bị loại khỏi compatibility policy.
- [ ] can-i-deploy chạy cho environment mục tiêu.
- [ ] Deployment record chỉ được ghi sau khi triển khai thành công.
- [ ] CI log giữ được provider version, branch và verification details.

## 18. Bài tập thực hành

Bạn có Checkout consumer và Pricing provider. Pact Broker lưu các versions của Checkout trên main và feature branches.

### Phần A — Hiểu trạng thái

1. Publish một pact mới từ Checkout feature branch.
2. Xác minh pact xuất hiện trong Broker với đúng consumer version và branch.
3. Chạy provider verification trên Pricing main.
4. Cố ý để một interaction thất bại.
5. Quan sát pending behavior và phân biệt verification failure với build result.
6. Sửa provider để interaction PASS và publish verification result.
7. Chạy cùng pact trên Pricing feature branch chưa từng verify thành công.
8. So sánh trạng thái pending giữa hai provider branches.

### Phần B — WIP selection

9. Cấu hình WIP date trong provider verifier version đang dùng.
10. Chạy verification với consumer selectors chỉ chọn deployed/released versions.
11. Xác nhận pact mới từ feature branch được bổ sung nếu thỏa điều kiện WIP.
12. Thu hẹp date window và quan sát pact nào không còn được chọn.
13. Mở rộng date window và xem ảnh hưởng số pact/verification time.
14. Ghi rõ WIP option có được verifier nhận trong logs hay không.

### Phần C — Release gate

15. Publish provider verification result với provider version và branch đúng.
16. Xác nhận pending pact không còn pending sau successful verification theo Broker behavior.
17. Cố ý làm hỏng interaction đã verified và quan sát failure có chặn build.
18. Chạy can-i-deploy cho consumer/provider version liên quan đến staging.
19. So sánh pending failure với can-i-deploy failure.
20. Ghi deployment record chỉ sau khi rollout thành công.

**Tiêu chí đạt:** giải thích đúng WIP là selection và pending là failure policy/status theo provider branch; đọc được kết quả thực tế trong Broker; không coi pending failure là pass; không bỏ qua deployed consumer versions; và giữ can-i-deploy làm release gate.

## 19. Troubleshooting nhanh

| Triệu chứng | Cách hiểu sai thường gặp | Kiểm tra đúng |
| --- | --- | --- |
| Build xanh nhưng có pending failures | Nghĩ pact đã pass | Đọc verification detail; pending failure vẫn là failure |
| Pact mới không được xác minh | Nghĩ mọi pact mới tự động là WIP | Kiểm tra WIP option, date và metadata |
| Pact đang WIP nên chắc chắn không fail build | Nghĩ WIP đồng nghĩa pending | Xác minh pending classification và verifier policy |
| Pact pending trên main và feature giống nhau | Nghĩ pending là trạng thái toàn cục | So sánh provider branch |
| Local PASS nhưng Broker vẫn pending | Nghĩ local test tự cập nhật Broker | Xác nhận publish verification result |
| Pact cũ vẫn pending | Nghĩ chỉ cần provider code đã sửa | Xác nhận successful result đúng pact/version/branch |
| Provider build fail dù có pending | Nghĩ pending miễn mọi failure | Xem pact nào fail và pending có bật đúng không |
| can-i-deploy fail sau provider build PASS | Nghĩ hai kết quả mâu thuẫn | Phân biệt provider build policy với environment compatibility |
| WIP chọn quá nhiều pact | Nghĩ càng rộng càng an toàn | Điều chỉnh date window và selectors theo cadence |
| WIP không chọn pact branch mới | Nghĩ tên branch là đủ | Kiểm tra branch metadata và publication time |
| Pact được chọn nhưng không thấy interaction result | Nghĩ selection đồng nghĩa verification đã chạy xong | Kiểm tra verifier logs, test report và timeout |
| Verification result gắn nhầm branch | Nghĩ Broker tự đoán branch | Truyền provider branch từ CI chính xác |

## Tổng kết

**Pending và WIP giải quyết hai vấn đề khác nhau trong Pact Broker.** WIP Pacts bổ sung các pact mới vào tập provider verification để provider phát hiện thay đổi từ consumer branches sớm hơn. Pending Pacts phân loại pact chưa có successful verification trên provider branch và có thể cho phép pending failure không chặn provider build khi feature được bật đúng cách. Một pending failure vẫn là failure; một WIP pact không tự động chứng minh tương thích. Hãy giữ consumer selectors cho versions đang deployed/released, truyền đúng provider branch/version, đọc verifier logs và publish kết quả lên Broker. Cuối cùng, dùng can-i-deploy cho quyết định triển khai theo environment; không dùng trạng thái pending hoặc WIP để thay thế release gate.
