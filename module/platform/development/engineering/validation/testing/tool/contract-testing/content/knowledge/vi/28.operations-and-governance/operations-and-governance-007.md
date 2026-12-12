# Tránh chạy theo số hợp đồng hoặc tỷ lệ kiểm thử xanh

## Mục tiêu bài học

Một chương trình contract testing có thể báo cáo hàng nghìn Pact interactions, hàng trăm Spring Cloud Contract definitions và tỷ lệ verification xanh gần 100%, nhưng production vẫn gặp lỗi tích hợp. Điều đó xảy ra khi team đo số lượng artifact hoặc trạng thái pipeline thay vì đo khả năng bảo vệ những tương tác thực sự quan trọng.

**Số lượng hợp đồng và tỷ lệ kiểm thử xanh là tín hiệu hoạt động, không phải bằng chứng đầy đủ về chất lượng tích hợp.** Chúng chỉ có ý nghĩa khi biết hợp đồng nào được kiểm tra, consumer/provider versions nào nằm trong phạm vi, test có khả năng phát hiện thay đổi sai hay không, và lỗi tích hợp có còn lọt ra môi trường thật hay không.

Bài học này xây dựng cách quản trị contract testing dựa trên kết quả. Ta xác định chỉ số có định nghĩa rõ, gắn với rủi ro và hành vi triển khai, kết hợp bằng chứng từ Pact Broker, Spring Cloud Contract, CI/CD và production. Ta cũng xem các cách KPI dễ bị thao túng và cách thiết kế review để không khuyến khích tạo thêm test vô ích hoặc làm matcher quá rộng chỉ để pipeline xanh.

Module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** hướng dẫn tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, cô lập dữ liệu, quản lý version, phát hiện breaking changes và kết nối CI/CD.

Sau bài học, bạn có thể:

- Phân biệt input/output metrics với outcome metrics.
- Giải thích vì sao số Pact files, số contract definitions và pass rate đơn lẻ dễ gây hiểu lầm.
- Xây dựng scorecard đo coverage theo rủi ro, verification freshness và consumer/provider compatibility.
- Định nghĩa numerator, denominator, thời gian đo và phạm vi cho từng metric.
- Đo lỗi tích hợp lọt production, thời gian phát hiện và thời gian khôi phục.
- Đánh giá chất lượng contract tests bằng negative checks và mutation testing.
- Dùng Pact Broker deployment records, selectors và verification results đúng ngữ cảnh.
- Kết hợp Spring Cloud Contract generated tests/stubs với bằng chứng runtime.
- Tránh đặt quota làm tăng số lượng contract nhưng không tăng độ bảo vệ.
- Thiết kế governance review và dashboard để thúc đẩy cải tiến thay vì xếp hạng team.

## 1. Đo điều gì khi đầu tư vào contract testing?

Mục đích của contract testing là giảm rủi ro khi một service thay đổi mà service khác phụ thuộc vào nó. Vì vậy, câu hỏi quản trị nên là:

- Những tương tác quan trọng nào đã được xác định và bảo vệ?
- Phiên bản consumer/provider đang chạy có bằng chứng tương thích đủ mới không?
- Một thay đổi phá vỡ contract có bị phát hiện trước khi triển khai không?
- Khi contract test fail, team có tìm được nguyên nhân và xử lý kịp thời không?
- Những lỗi tích hợp nào vẫn lọt production?
- Chi phí duy trì contract tests có tương xứng với rủi ro chúng giảm được không?

Những câu hỏi này hướng tới kết quả vận hành. Đếm số file hoặc số job xanh chỉ trả lời một phần nhỏ.

### 1.1. Ba lớp metrics

Có thể chia metrics thành ba lớp:

| Lớp | Đo gì | Ví dụ | Cách dùng |
| --- | --- | --- | --- |
| Input/activity | Nỗ lực hoặc hoạt động đã thực hiện | Số Pact được publish, số provider tests được sinh | Theo dõi adoption, tìm bất thường |
| Output/quality signal | Kết quả trực tiếp của quy trình kiểm tra | Tỷ lệ consumer versions được verify, verification freshness, test reliability | Đánh giá phạm vi và độ tin cậy |
| Outcome | Tác động đến tích hợp và delivery | Contract defects lọt production, thời gian phát hiện, thời gian khôi phục | Đánh giá hiệu quả thực tế |

Input metrics hữu ích để hiểu quy mô chương trình, nhưng không nên dùng làm mục tiêu chất lượng độc lập. Output metrics cho biết cơ chế kiểm soát đang hoạt động đến đâu. Outcome metrics cho biết rủi ro thực tế có giảm hay không.

### 1.2. Chuỗi bằng chứng

Một chuỗi bằng chứng hợp lý:

~~~text
Inventory tương tác quan trọng
        |
        v
Consumer tests tạo contract đúng nhu cầu
        |
        v
Pact / SCC artifacts được version hóa
        |
        v
Provider verification chạy trên versions liên quan
        |
        v
can-i-deploy kiểm tra environment target
        |
        v
Deployment record ghi version thực sự được triển khai
        |
        v
Production telemetry ghi nhận lỗi tích hợp
        |
        v
Review xác định rủi ro còn lại và cải tiến
~~~

Mỗi bước có thể tạo metric, nhưng không bước nào riêng lẻ chứng minh toàn bộ chuỗi an toàn. Ví dụ, provider verification PASS không chứng minh provider version đã được deploy; deployment record cũng không chứng minh mọi consumer được chọn đầy đủ.

## 2. Vì sao số lượng hợp đồng là vanity metric?

Giả sử hai team:

- Team A có 600 Pact interactions, nhiều interaction kiểm tra cùng một response cơ bản.
- Team B có 45 interactions tập trung vào các luồng thanh toán, hoàn tiền và đối soát có rủi ro cao.

Team A có số lượng lớn hơn, nhưng chưa chắc có mức bảo vệ tốt hơn. Có thể 500 interactions của Team A trùng lặp hoặc kiểm tra các field không quan trọng, trong khi Team B bảo vệ các failure modes có tác động lớn.

Số lượng không cho biết:

- Bao nhiêu business flows quan trọng được bảo vệ.
- Bao nhiêu consumer versions còn deployed được đưa vào verification.
- Contract có được publish và verify gần đây không.
- Matcher có đủ chặt để phát hiện breaking changes không.
- Provider verification có chạy trên implementation thật không.
- Tests có ổn định hay thường xuyên flaky.
- Consumer có thực sự dùng endpoint/message được mô tả không.
- Contract cũ có còn được giữ lại dù không còn ai sử dụng không.

### 2.1. Một interaction không tương đương một đơn vị coverage

Một Pact có thể chứa nhiều interactions. Một interaction có thể kiểm tra một endpoint với vài fields. Nhưng coverage không thể tính đơn giản bằng tổng số interactions vì:

- Nhiều interactions có thể cùng bảo vệ một luồng.
- Một interaction có thể kiểm tra một nhánh hiếm nhưng rủi ro rất cao.
- Một contract có thể chứa matcher quá rộng, không bắt được sai type.
- Một consumer có thể publish pact nhưng provider chưa verify.
- Một provider có thể verify pact nhưng version đó không phải version production đang chạy.

Đơn vị quản trị phù hợp hơn thường là **tương tác consumer-provider có ý nghĩa nghiệp vụ**, kèm các scenario quan trọng và version/deployment context.

### 2.2. Ví dụ contract count tăng nhưng coverage không tăng

Trước:

- Checkout gọi Pricing.
- Một Pact interaction kiểm tra response giá.
- Provider verification chạy với Pricing release version.

Sau một đợt KPI:

- Team tạo 20 interactions gần giống nhau với SKU khác nhau.
- Mỗi interaction chỉ kiểm tra status code và body có tồn tại.
- Không kiểm tra currency, nullability, error response hoặc rounding assumptions.
- Không bổ sung consumer versions đang deployed.
- Provider selectors vẫn chọn một consumer version cũ.

Dashboard cho thấy Pact count tăng mạnh. Rủi ro tích hợp gần như không đổi.

### 2.3. Số lượng vẫn có thể hữu ích nếu đặt đúng vai trò

Có thể theo dõi số lượng để:

- Biết mức adoption của công cụ.
- Phát hiện một service chưa publish contract nào dù có nhiều consumers.
- Tìm pact artifacts trùng lặp hoặc không còn được sử dụng.
- Ước lượng chi phí lưu trữ và verification time.
- Theo dõi tốc độ onboarding một boundary mới.

Nhưng cần ghép với ownership, active consumer/provider relationships, verification results và mức độ quan trọng của interaction. Không đặt “mỗi service phải có ít nhất N Pact files” làm định nghĩa chất lượng.

## 3. Vì sao tỷ lệ kiểm thử xanh dễ gây hiểu lầm?

Một tỷ lệ như 99,8% green builds nghe có vẻ tốt. Nhưng nó có thể cao vì:

- Provider chỉ verify một consumer version dễ pass.
- Selectors bỏ sót consumer versions đang deployed.
- Pact mới không được publish.
- Contract matcher quá rộng.
- Tests không chạy do pipeline condition bị skip.
- Verification job fail nhưng pipeline không coi là required.
- Pending failures bị nhầm là pass.
- Consumer tests chỉ dùng mock nội bộ, không kiểm tra HTTP/message boundary.
- Provider version được xác minh khác version chuẩn bị deploy.

Tỷ lệ xanh cần đi kèm mẫu số, selection policy và trạng thái test thực tế.

### 3.1. Không gộp các trạng thái thành PASS/FAIL duy nhất

Một dashboard nên phân biệt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Passed | Interaction được chạy và xác minh thành công |
| Failed | Interaction được chạy nhưng không đáp ứng contract |
| Pending failure | Verification thất bại nhưng pending policy có thể không chặn provider build |
| Skipped | Không chạy do điều kiện pipeline hoặc cấu hình |
| Not selected | Pact không nằm trong tập verifier chọn |
| No result | Chưa có verification result được publish |
| Stale | Có result nhưng không còn đại diện cho versions hiện hành |
| Flaky | Kết quả thay đổi không ổn định giữa các lần chạy cùng input |

Không tính Skipped, Not selected hoặc No result vào nhóm Passed. Không diễn giải Pending failure thành compatibility success.

### 3.2. Mẫu số phải phản ánh phạm vi cần bảo vệ

Ví dụ team báo cáo 98/100 pact verifications pass. Cần hỏi:

- 100 là toàn bộ consumer versions cần bảo vệ hay chỉ 100 versions được chọn?
- Những consumer versions đang deployed production có nằm trong đó không?
- Có 20 pact không được chọn nhưng bị bỏ khỏi mẫu số không?
- 98 PASS có gắn với provider version định deploy không?
- Kết quả có còn mới sau lần thay đổi provider gần nhất không?

Nếu mẫu số chỉ là các pact đã được chọn, metric mô tả tỷ lệ pass trong tập đã chọn, không phải tỷ lệ tương thích của toàn bộ ecosystem.

## 4. Thiết kế scorecard dựa trên rủi ro

Một scorecard tốt kết hợp phạm vi, chất lượng, độ mới, khả năng phát hiện và kết quả production.

Có thể dùng các nhóm:

1. **Coverage of critical interactions:** tương tác quan trọng đã được bảo vệ.
2. **Compatibility evidence:** versions liên quan đã được verify.
3. **Freshness:** bằng chứng verification còn đại diện cho version hiện tại.
4. **Detection effectiveness:** thay đổi phá vỡ có bị phát hiện trước deploy.
5. **Operational outcome:** lỗi tích hợp lọt production và thời gian xử lý.
6. **Test reliability:** flaky/skip và chi phí bảo trì.
7. **Governance health:** ownership, pending debt và lifecycle hygiene.

Không nhất thiết gộp tất cả thành một điểm số. Dashboard có thể cho thấy các chiều riêng để không che một rủi ro lớn bằng nhiều metric tốt khác.

### 4.1. Trọng số theo criticality

Không phải mọi interaction có rủi ro ngang nhau.

| Nhóm | Tác động khi lỗi | Ví dụ | Cách ưu tiên |
| --- | --- | --- | --- |
| Critical | Giao dịch, tiền hoặc dữ liệu quan trọng bị sai | Payment authorization, refund, ledger posting | Coverage và verification bắt buộc |
| High | Luồng cốt lõi bị gián đoạn | Checkout pricing, order creation | Gate theo release |
| Medium | Một capability phụ bị lỗi | Product recommendations | Verification theo cadence phù hợp |
| Low | Chức năng ít ảnh hưởng hoặc nội bộ | Metadata enrichment không critical | Có thể dùng kiểm soát nhẹ hơn |

Có thể gán risk tier cho từng consumer-provider relationship dựa trên business impact, blast radius, traffic, dữ liệu và khả năng phục hồi. Trọng số phải được review bởi product/service owners; không gán chỉ dựa vào số request.

## 5. Metric 1 — Coverage của tương tác quan trọng

**Câu hỏi:** Bao nhiêu tương tác consumer-provider quan trọng đã có contract tests có ý nghĩa và có owner?

Một định nghĩa có thể dùng:

\[
\text{Critical interaction coverage} =
\frac{\text{Số critical interactions có contract test đạt tiêu chí}}
{\text{Tổng critical interactions trong inventory}}
\times 100\%
\]

Tử số chỉ tính interaction khi:

- Có consumer/provider identity rõ ràng.
- Có owner.
- Có request/response hoặc message scenario cụ thể.
- Matcher kiểm tra các fields/headers mà consumer phụ thuộc.
- Test được chạy trong pipeline bắt buộc.
- Provider verification hoặc cơ chế xác minh tương ứng có bằng chứng.
- Test gắn với version có thể truy vết.

Mẫu số phải đến từ inventory tương tác, architecture map hoặc service ownership registry, không lấy số Pact đã publish làm mẫu số.

### 5.1. Ví dụ tính toán

Inventory có 40 critical interactions. Trong đó:

- 30 có Pact/SCC tests.
- 26 được chạy trong CI bắt buộc.
- 22 có provider verification mới cho versions liên quan.
- 4 tests chỉ chạy trên mock và chưa có boundary evidence.

Nếu tiêu chí coverage yêu cầu contract test và provider verification, tử số là 22:

\[
22/40 = 55\%
\]

Không báo cáo 30/40 = 75% như thể toàn bộ interactions đã được bảo vệ. Có thể hiển thị các giai đoạn riêng: authored 75%, required in CI 65%, verified 55%.

### 5.2. Tránh tăng coverage bằng cách hạ tiêu chí

Đừng tính một interaction là covered chỉ vì có file Pact. Cần tiêu chí tối thiểu về:

- Scenario có ý nghĩa với consumer.
- Required fields và data types được kiểm tra.
- Error behavior quan trọng được mô tả.
- Provider verification chạy trên implementation.
- Version/branch metadata đúng.
- CI không silently skip test.

Coverage tăng do bổ sung interaction quan trọng là tiến bộ. Coverage tăng do nới định nghĩa covered là thay đổi báo cáo.

## 6. Metric 2 — Consumer versions được bảo vệ

**Câu hỏi:** Những consumer versions đang deployed hoặc released còn được hỗ trợ có được đưa vào provider verification policy không?

Một metric hữu ích:

\[
\text{Deployed consumer protection} =
\frac{\text{Consumer versions đang deployed được chọn và có verification result phù hợp}}
{\text{Tổng consumer versions đang deployed cần bảo vệ}}
\times 100\%
\]

Phạm vi có thể tính theo environment:

- Production.
- Staging nếu là release gate.
- Một environment có support contract riêng.

Không trộn các versions đã hết support vào mẫu số nếu policy đã chính thức loại chúng; nhưng cũng không được tự loại version cũ chỉ để metric tăng.

### 6.1. Pact Broker selectors và deployment records

Pact Broker có thể lưu branch/version metadata, verification results và deployment records. Dùng chúng để xác định versions đang deployed và lựa chọn consumer versions phù hợp trong provider verification.

Cần bảo đảm:

- Consumer version gắn với build bất biến.
- Branch metadata được publish đúng.
- Deployment record chỉ được ghi sau khi deploy thành công.
- Provider verifier selectors bao phủ versions đang deployed/released theo policy.
- Provider version và branch của verification result chính xác.

Một Pact mới nhất trên main không thay thế bằng chứng cho consumer version cũ đang chạy production.

### 6.2. Ví dụ

Production có:

- Checkout 4.1.2.
- Mobile BFF 3.4.0.
- Order Reconciliation 2.6.1.

Provider verification policy chỉ chọn Checkout latest 4.2.0 và Mobile BFF latest 3.5.0. Dashboard có thể cho thấy tất cả selected pacts PASS, nhưng coverage của deployed consumers vẫn thấp vì versions thực tế đang chạy không được bảo vệ.

Metric này giúp phát hiện khoảng trống mà pass rate không thể hiện.

## 7. Metric 3 — Verification freshness

**Câu hỏi:** Verification result có được tạo cho provider và consumer versions hiện hành hay đã cũ?

Một metric có thể đo:

\[
\text{Fresh verification coverage} =
\frac{\text{Critical relationships có result cho đúng version pair trong freshness window}}
{\text{Tổng critical relationships cần verify}}
\times 100\%
\]

Freshness window không nên chỉ là “trong 7 ngày”. Điều quan trọng hơn là result phải gắn với provider version đang xét và consumer version liên quan.

Ví dụ:

- Pricing 3.8.1 được verify với Checkout 4.2.0 hôm qua.
- Pricing 3.8.2 được build hôm nay sau khi thay đổi serializer.
- Verification result của 3.8.1 không chứng minh 3.8.2 tương thích.

Có thể dùng thời gian làm cảnh báo stale, nhưng version identity mới là điều kiện chính.

### 7.1. Các dạng stale evidence

- Provider code thay đổi sau verification.
- Consumer pact version mới được publish nhưng chưa verify.
- Provider branch đã đổi nhưng result gắn branch cũ.
- Stub artifact cũ vẫn được consumer test sử dụng.
- Pact content thay đổi nhưng dashboard chỉ hiển thị pacticipant name.
- Verification result được publish lên Broker khác với Broker dùng cho release.

### 7.2. Hiển thị freshness bằng trạng thái

Thay vì một tỷ lệ đơn lẻ, có thể phân loại:

- Current: đúng version pair cần deploy.
- Recent but not current: gần đây nhưng khác provider/consumer version.
- Stale: quá freshness window hoặc đã có version mới.
- Missing: chưa có result.
- Invalid context: sai branch, environment hoặc Broker.

Metric freshness giúp tránh dùng một verification xanh cũ để cấp release approval cho artifact mới.

## 8. Metric 4 — Contract defect escape rate

**Câu hỏi:** Bao nhiêu lỗi tích hợp thuộc phạm vi contract đã lọt tới môi trường sau khi release?

Một định nghĩa cần được thống nhất:

\[
\text{Contract defect escape rate} =
\frac{\text{Số lỗi tích hợp có thể phát hiện bằng contract verification và được phát hiện sau deploy}}
{\text{Tổng số lỗi contract được phát hiện trước và sau deploy}}
\times 100\%
\]

Đây là một cách đo xu hướng, không phải công thức chuẩn duy nhất. Có thể thay denominator bằng số releases hoặc số critical changes, miễn định nghĩa được giữ ổn định.

Mỗi incident cần phân loại nguyên nhân:

- Contract source không mô tả behavior consumer thực sự cần.
- Pact/SCC matcher quá rộng hoặc thiếu assertion.
- Provider verification không chạy.
- Consumer version selectors bỏ sót deployed version.
- Verification chạy trên artifact khác với artifact deploy.
- Runtime configuration/serialization khác test.
- Dependency, broker hoặc infrastructure issue ngoài phạm vi contract.
- Deployment sequence tạo ra version pair chưa được kiểm tra.

Không gắn mọi incident integration vào contract defect. Chỉ tính lỗi mà contract testing hợp lý có thể phát hiện theo scope đã thống nhất.

### 8.1. Kết hợp với severity và blast radius

Một lỗi sai currency trong payment response có tác động khác một optional description bị thiếu. Có thể phân nhóm:

- Critical escaped defects.
- High escaped defects.
- Medium/low escaped defects.

Theo dõi cả số lượng và mức độ. Một incident nghiêm trọng không nên bị che bởi hàng trăm tests pass.

### 8.2. Ví dụ

Trong quý:

- 12 contract-related defects được phát hiện trước deploy.
- 3 contract-related defects được phát hiện sau deploy.

Escape rate:

\[
3/(12+3)=20\%
\]

Nếu quý sau số lượng giảm còn 1 lỗi sau deploy và 14 lỗi trước deploy:

\[
1/(14+1)\approx 6.7\%
\]

Đây là dấu hiệu cải thiện nếu cách phân loại và mức độ traffic tương đương. Nhưng hãy đọc incident narratives; số lượng nhỏ có thể biến động mạnh theo release volume.

## 9. Metric 5 — Detection lead time và recovery time

Pass rate không cho biết team phát hiện incompatibility nhanh đến đâu.

### 9.1. Time to detect

Đo thời gian từ lúc thay đổi gây incompatibility xuất hiện trong build/contract đến khi hệ thống báo lỗi có thể hành động.

Ví dụ:

- Commit thay đổi response type lúc 10:00.
- Consumer/provider verification fail lúc 10:04.
- Developer nhận được thông báo lúc 10:05.

Detection lead time là khoảng từ thay đổi tới cảnh báo hữu ích, không phải thời gian từ lúc mở dashboard đến lúc đọc thấy màu đỏ.

### 9.2. Time to diagnose

Đo thời gian từ cảnh báo đến khi xác định được nguyên nhân và owner.

Một contract test có error message rõ như “expected integer, received string at $.priceMinor” giúp rút ngắn thời gian này so với log chung “verification failed”.

### 9.3. Time to restore compatibility

Đo từ lúc incompatibility được xác nhận đến khi provider/consumer đã có version tương thích và evidence mới được publish.

Không dừng đồng hồ chỉ khi code đã merge. Với release safety, cần result verification tương ứng và deployment state được cập nhật khi thích hợp.

### 9.4. Đo theo percentile

Thời gian thường có phân phối lệch. Median có thể đẹp trong khi một số sự cố kéo dài nhiều ngày.

Hiển thị:

- Median (P50).
- P90.
- Số incident vượt support target.
- Phân nhóm theo criticality và service boundary.

Không dùng trung bình duy nhất nếu một incident rất dài làm méo bức tranh.

## 10. Metric 6 — Test effectiveness, không chỉ test execution

Một test có thể chạy và pass nhưng không phát hiện được thay đổi phá vỡ. Cần đánh giá test có đủ nhạy với các lỗi mà contract nhằm ngăn chặn hay không.

### 10.1. Negative tests

Với một response contract, tạo các biến thể sai có chủ đích:

- Đổi priceMinor từ integer sang string.
- Bỏ required field.
- Đổi currency sang giá trị không hỗ trợ.
- Trả null khi consumer không cho phép.
- Đổi HTTP status hoặc content type.
- Bỏ message header mà consumer cần.
- Gửi message tới sai destination.

Xác minh test fail vì đúng assertion. Nếu test vẫn pass, contract/matcher có thể quá rộng hoặc test không chạy trên boundary cần kiểm tra.

### 10.2. Mutation testing ở mức contract

Mutation testing tạo thay đổi nhỏ trong provider response hoặc contract fixture để kiểm tra suite có bắt được không.

Ví dụ:

| Mutation | Kết quả mong đợi |
| --- | --- |
| priceMinor từ 199000 thành "199000" | Fail nếu consumer yêu cầu number |
| Bỏ sku | Fail nếu required |
| currency VND thành GBP | Fail nếu interaction chỉ hỗ trợ VND |
| Bỏ correlationId | Fail nếu consumer phụ thuộc header |
| Đổi route/destination | Fail nếu consumer dùng destination đó |
| Thêm field không liên quan | Có thể PASS nếu contract tolerant với additive fields |

Không cần mutation mọi field trong mọi build. Chọn mutations đại diện cho critical assumptions và chạy theo cadence phù hợp.

### 10.3. Mutation score có giới hạn

Có thể tính:

\[
\text{Mutation score} =
\frac{\text{Mutations bị test phát hiện}}
{\text{Tổng mutations có thể đánh giá}}
\times 100\%
\]

Nhưng mutation score cũng có thể trở thành vanity metric nếu:

- Mutations không đại diện rủi ro thực tế.
- Mutations equivalent bị tính như lỗi test.
- Suite được viết để kill mutations nhưng không phản ánh consumer behavior.
- Chỉ chạy mutation trên những field dễ phát hiện.
- Team tối ưu score mà bỏ qua escaped defects.

Dùng mutation score như một chẩn đoán chất lượng matcher, không làm mục tiêu duy nhất.

## 11. Metric 7 — Test reliability và flakiness

Một contract test không đáng tin nếu cùng source, same dependencies và same environment mà lúc pass lúc fail.

Có thể đo:

\[
\text{Flaky test rate} =
\frac{\text{Số test executions được xác định là flaky}}
{\text{Tổng test executions}}
\times 100\%
\]

Phải định nghĩa thế nào là flaky, ví dụ cùng commit/configuration có kết quả khác nhau mà không có thay đổi input hợp lệ. Không gắn nhãn flaky cho mọi test fail; lỗi do contract mismatch thực sự là tín hiệu quan trọng.

Nguồn flakiness thường gặp:

- Shared queues hoặc test data không được cô lập.
- Async message timing và timeout thiếu ổn định.
- Test phụ thuộc thứ tự chạy.
- Provider state không idempotent.
- Stub server port xung đột.
- Snapshot artifacts thay đổi trong lúc test.
- External repository/broker tạm thời unavailable.
- Clock/random values không được kiểm soát.

### 11.1. Theo dõi skipped tests riêng

Nếu pipeline thường xuyên skip provider verification do điều kiện branch, thiếu credentials hoặc timeout, pass rate của phần tests còn lại vẫn có thể cao.

Theo dõi:

- Required tests expected.
- Tests actually executed.
- Tests skipped.
- Jobs canceled.
- Jobs failed due infrastructure.
- Jobs failed due contract mismatch.

Một required verification bị skip phải được nhìn thấy như coverage gap, không biến thành PASS.

## 12. Metric 8 — Pending age và verification backlog

Pending Pacts giúp provider tiếp nhận contract mới mà không chặn ngay mọi build, nhưng pending failures kéo dài tạo ra nợ tương thích.

Theo dõi:

- Số pending failures đang mở.
- Tuổi pending theo ngày.
- Số critical interactions pending.
- Pending failures không có owner.
- Tỷ lệ pending được giải quyết trong support window.
- Pending do provider chưa triển khai, consumer contract sai hay test setup lỗi.

Một metric có thể là:

\[
\text{Pending resolution time} =
\text{Thời điểm successful verification}
-
\text{Thời điểm pending failure đầu tiên}
\]

Nếu pact bị thay thế hoặc branch bị bỏ, cần phân loại rõ trạng thái lifecycle thay vì để pending tồn tại vô hạn.

**Pending failure vẫn là failure.** Không tính nó là pass chỉ vì provider build được phép tiếp tục. WIP selection cũng không phải approval cho release.

## 13. Metric 9 — Verification cost và feedback time

Contract testing phải cung cấp feedback nhanh đủ để developer sử dụng. Đo:

- Thời gian consumer test.
- Thời gian provider verification.
- Thời gian tải stubs từ Maven repository/Pact Broker.
- Thời gian khởi động broker/test infrastructure.
- Thời gian từ publish pact đến provider verification result.
- Tỷ lệ build phải retry do hạ tầng.

Nếu suite quá chậm, team có thể bắt đầu bỏ qua hoặc chuyển test ra khỏi required pipeline. Nhưng giảm runtime bằng cách bỏ consumer versions quan trọng hoặc bỏ broker-backed checks có thể làm coverage suy giảm.

Tối ưu theo tầng:

- Consumer unit/adapter tests nhanh.
- Contract generation và verification trong CI.
- Broker-backed integration tests theo phạm vi cần.
- Release gates bao phủ versions/environment quan trọng.

Đừng so sánh thời gian giữa hai team nếu một team kiểm tra nhiều consumer versions và một team chỉ kiểm tra một version.

## 14. Metric 10 — Ownership và lifecycle hygiene

Một contract không có owner dễ trở thành artifact mồ côi.

Theo dõi:

- Tỷ lệ critical relationships có owner ở cả consumer và provider.
- Số pact versions không còn liên quan deployment/release policy.
- Số provider branches không publish branch metadata đúng.
- Số stub artifacts không truy được về commit/build.
- Số consumer versions deployed không có verification evidence.
- Số contract removals không có deprecation/approval record.
- Tỷ lệ incident có postmortem action được hoàn thành.

Lifecycle hygiene không đồng nghĩa xóa mọi pact cũ. Giữ lại artifact cần cho audit/reproducibility theo retention policy; phân biệt artifact lịch sử với version còn nằm trong compatibility scope.

## 15. Định nghĩa metric có thể kiểm toán

Mỗi metric phải có specification ngắn, rõ ràng. Ví dụ:

~~~text
Metric: Deployed consumer protection
Purpose: Đo deployed consumer versions có provider verification evidence
Numerator: Deployed consumer versions trong environment được chọn
            và có successful verification cho provider version cần deploy
Denominator: Tất cả deployed consumer versions trong scope cần bảo vệ
Window: Tại thời điểm release gate
Source: Pact Broker deployment records + verification results
Exclusions: Versions hết support theo policy đã phê duyệt
Owner: Provider team + platform governance
Known limits: Không bao phủ consumers chưa được đăng ký hoặc không publish metadata
~~~

Không thay đổi công thức âm thầm giữa các quý. Nếu scope hoặc cách tính thay đổi, ghi phiên bản metric và giải thích để người đọc không so sánh sai.

### 15.1. Các câu hỏi phải trả lời

- Đối tượng đếm là interaction, pacticipant version, consumer-provider relationship hay deployment?
- Một đối tượng có thể xuất hiện nhiều lần không?
- Mẫu số đến từ Broker hay inventory độc lập?
- Thời điểm snapshot là lúc nào?
- Missing data được tính thế nào?
- Skipped và pending được phân loại ra sao?
- Có environment nào bị loại không?
- Ai chịu trách nhiệm sửa khi metric xấu?
- Metric có thể bị cải thiện giả tạo bằng cách thay selector, matcher hoặc scope không?

Nếu chưa trả lời được, metric chưa đủ rõ để dùng cho governance decision.

## 16. Xây dựng dashboard theo nhiều chiều

Một dashboard tốt giúp người xem hiểu rủi ro và hành động tiếp theo, không chỉ hiển thị màu xanh/đỏ.

Ví dụ scorecard:

| Dimension | Metric | Current view | Hành động khi xấu |
| --- | --- | --- | --- |
| Coverage | Critical interaction coverage | Theo risk tier | Bổ sung scenario và owner |
| Compatibility | Deployed consumer protection | Theo environment/provider | Sửa selectors hoặc verify missing versions |
| Freshness | Current version-pair evidence | Current/stale/missing | Chạy lại verification đúng version |
| Effectiveness | Escaped contract defects | Theo severity | Cải thiện matcher và release gate |
| Detection | Detection lead time P50/P90 | Theo boundary | Rút ngắn feedback loop |
| Reliability | Flaky/skip rate | Theo suite/job | Cô lập data và sửa infrastructure |
| Pending | Pending age/backlog | Theo owner/criticality | Xử lý hoặc retire đúng lifecycle |
| Delivery | Verification feedback time | Theo provider/consumer | Tối ưu tầng test |
| Governance | Ownership completeness | Theo critical relationship | Chỉ định owner và support policy |

Không nhất thiết dashboard phải có một điểm tổng hợp. Nếu dùng điểm tổng, giữ các metric critical riêng như hard guardrail; không để coverage cao bù cho một critical consumer đang thiếu verification.

### 16.1. Phân tầng dashboard

Có thể cung cấp ba góc nhìn:

- **Executive:** xu hướng escaped defects, critical coverage, deployment risk và thời gian xử lý.
- **Service owner:** consumer/provider relationships, versions đang deployed, stale evidence, pending backlog.
- **Developer:** failing interaction, expected/actual values, test duration, stub version và log có thể hành động.

Mỗi vai trò cần mức chi tiết khác nhau. Executive không cần danh sách hàng nghìn pact files; developer cần chi tiết assertion cụ thể.

## 17. Ví dụ scorecard theo quý

Một tổ chức có 12 provider services và 35 consumer-provider relationships critical. Sau một quý, nhóm governance tổng hợp:

| Metric | Đầu quý | Cuối quý | Cách diễn giải |
| --- | ---: | ---: | --- |
| Critical interaction coverage | 54% | 71% | Thêm bảo vệ cho các flow quan trọng |
| Deployed consumer protection | 62% | 91% | Selectors/deployment inventory bao phủ tốt hơn |
| Current verification evidence | 70% | 88% | Ít version pairs stale hơn |
| Contract defects escaped | 5 | 2 | Ít lỗi lọt hơn; cần xem severity |
| Detection lead time P90 | 46 phút | 18 phút | Feedback sớm hơn |
| Flaky execution rate | 4.8% | 1.6% | Test đáng tin hơn |
| Pending critical failures quá 14 ngày | 7 | 2 | Pending debt giảm |
| Pact artifacts published | 420 | 510 | Chỉ là activity context, không tự chứng minh chất lượng |

Số Pact tăng từ 420 lên 510 không phải lý do chính kết luận chương trình tốt hơn. Bằng chứng mạnh hơn là deployed consumer protection và freshness tăng, escaped defects giảm và feedback nhanh hơn.

Cũng cần xem xét volume thay đổi: nếu cuối quý có ít release hơn, số defect escaped có thể giảm do ít cơ hội phát sinh lỗi. Có thể chuẩn hóa theo số releases hoặc số critical changes, đồng thời giữ số tuyệt đối và severity.

## 18. Tránh KPI tạo hành vi sai

KPI ảnh hưởng cách team làm việc. Nếu chỉ thưởng số contract, team sẽ có động lực tạo nhiều contract nhỏ. Nếu thưởng pass rate, team có thể làm matcher rộng hơn, bỏ tests khó hoặc giảm selectors.

| KPI sai lệch | Hành vi có thể xuất hiện | Thay thế tốt hơn |
| --- | --- | --- |
| Mỗi service phải có N Pact files | Chia nhỏ interactions để đạt quota | Coverage theo critical relationships |
| Verification pass rate phải 100% | Nới matcher, bỏ pact fail | Phân loại failure và đo escaped defects |
| Tăng số provider tests hàng tháng | Sinh tests trùng hoặc ít giá trị | Test effectiveness và risk coverage |
| Không được có pending failures | Tắt WIP/pending hoặc che lỗi | Pending age, owner và resolution evidence |
| Giảm runtime bằng mọi giá | Bỏ consumer versions hoặc broker tests | Feedback time cùng coverage guardrails |
| Không có CI build đỏ | Skip required jobs hoặc retry đến khi xanh | Execution completeness, flaky rate và failure transparency |
| Xóa contract cũ để giảm inventory | Mất evidence cho deployed consumers | Lifecycle status và support policy |
| Team nào có coverage cao nhất | Tranh thứ hạng, scope khác nhau | Xu hướng theo risk tier và improvement actions |

### 18.1. Không dùng metrics để xếp hạng cá nhân

Contract testing là trách nhiệm phối hợp giữa consumer, provider, platform và release teams. Một provider có thể có nhiều consumer relationships hơn một provider khác; so sánh số lượng tuyệt đối không công bằng.

Dùng metrics để tìm điểm nghẽn và hỗ trợ team:

- Consumer chưa publish pact.
- Provider chưa verify version mới.
- Platform repository làm stub download chậm.
- Ownership chưa rõ.
- Test flaky do shared broker.
- Deployment metadata thiếu.

Không biến dashboard thành bảng xếp hạng cá nhân hoặc công cụ phạt team vì một failure có ích đã được phát hiện trước deploy.

## 19. Đọc pass rate cùng selection policy

Một công thức phổ biến:

\[
\text{Verification pass rate} =
\frac{\text{Successful verification results}}
{\text{Completed verification results}}
\times 100\%
\]

Công thức này chỉ mô tả những result đã hoàn thành. Nó không bao gồm pact không được chọn, jobs bị skip hoặc result còn thiếu.

Vì vậy, luôn hiển thị bên cạnh:

- Số relationships expected.
- Số pact versions selected.
- Số verification completed.
- Số PASS.
- Số FAIL.
- Số pending failures.
- Số skipped/canceled.
- Số missing/stale results.
- Selector policy và provider version được đo.

### 19.1. Ví dụ

Policy cần bảo vệ 50 critical consumer-provider relationships:

- 40 được chọn.
- 38 verification hoàn thành.
- 37 PASS.
- 1 FAIL.
- 10 không được chọn.

Pass rate trong completed results:

\[
37/38 \approx 97.4\%
\]

Nhưng selection coverage chỉ là:

\[
40/50 = 80\%
\]

Và completion coverage trong toàn bộ scope:

\[
38/50 = 76\%
\]

Báo cáo 97.4% một mình sẽ che mất 24% scope chưa có verification result. Đây là ví dụ điển hình vì sao pass rate không thể đứng riêng.

## 20. Gắn metrics với Pact Broker và Spring Cloud Contract

### 20.1. Pact Broker

Có thể dùng Broker làm nguồn cho:

- Pact versions và consumer/provider identities.
- Branch metadata.
- Provider verification results.
- Pending/WIP context nếu feature được bật.
- Deployment/release records.
- Relationships giữa versions và environments.

Nhưng Broker không nhất thiết biết toàn bộ consumer ngoài hệ thống, job chưa publish pact hoặc traffic thực tế. Ghép Broker data với deployment inventory và telemetry.

### 20.2. Spring Cloud Contract

Với SCC, có thể thu thập:

- Contract sources theo provider.
- Generated provider test count và execution result.
- Stub artifact coordinates/version/checksum.
- Provider verification reports.
- Consumer test results sử dụng stub artifact.
- Build provenance và release identity.

Không coi số generated tests là coverage tự động. Cần biết contract nào được sinh, tests có chạy, provider implementation có được gọi và artifact có được consumer dùng đúng version hay không.

### 20.3. Không trộn Pact và SCC artifacts thành một mẫu số mơ hồ

Một module có thể dùng Pact cho một boundary và SCC cho boundary khác. Khi tổng hợp:

- Chuẩn hóa đơn vị đo là consumer-provider relationship hoặc critical interaction.
- Giữ nguồn contract type để phân tích.
- Tránh đếm cùng một behavior hai lần nếu nó được mô tả ở cả hai hệ.
- Không so sánh raw artifact counts giữa hai tool.
- Ghi rõ verification evidence tương ứng với workflow nào.

## 21. Quản trị review: từ dashboard đến hành động

Một review hiệu quả không chỉ đọc số. Nó trả lời:

1. Rủi ro nào tăng hoặc giảm?
2. Những consumer/provider versions nào chưa có bằng chứng?
3. Incident nào lọt production và tại sao contract tests không bắt được?
4. Tests nào flaky hoặc bị skip?
5. Pending failures nào quá hạn?
6. Có matcher nào quá rộng hoặc test nào trùng lặp?
7. Thay đổi sắp tới có thể phá compatibility không?
8. Ai là owner và hành động cụ thể là gì?

Mỗi action nên có:

- Boundary/service owner.
- Vấn đề quan sát được.
- Rủi ro hoặc impact.
- Hành động sửa.
- Bằng chứng hoàn tất.
- Thời hạn phù hợp với criticality.

Không tạo action chỉ để cải thiện màu dashboard. Action phải giảm một rủi ro cụ thể hoặc giảm chi phí feedback.

### 21.1. Ví dụ action có chất lượng

Kém:

~~~text
Tăng số Pact của Pricing thêm 20%.
~~~

Tốt hơn:

~~~text
Pricing còn 3 deployed consumers chưa có verification evidence cho release candidate.
Owner: Pricing team.
Action: cập nhật selectors và chạy provider verification cho đúng versions.
Done when: Broker có successful results gắn với provider candidate và consumer versions đang deployed.
~~~

Action thứ hai có phạm vi, owner và bằng chứng hoàn thành rõ.

## 22. Bài tập thực hành

Bạn quản lý chương trình contract testing cho ba services:

- Checkout gọi Pricing.
- Checkout publish OrderCreated cho Inventory.
- Billing gọi Payment.

Dashboard hiện báo:

- 800 Pact interactions.
- 98.9% verification pass rate.
- 100% provider builds xanh.
- 12 pending failures.
- 0 escaped contract defects.

Nhưng Billing vừa gặp lỗi production do provider trả amount dưới dạng string thay vì integer. Team phát hiện sau deploy.

### Phần A — Đánh giá metrics hiện tại

1. Xác định mẫu số của 98.9% pass rate.
2. Liệt kê pact/consumer versions không được chọn.
3. Kiểm tra provider build xanh có pending failures hay skipped jobs không.
4. Xác định Billing consumer version đang deployed.
5. Kiểm tra provider version được verify có phải version đã deploy không.
6. Xác định Pact matcher có kiểm tra numeric type hay chỉ kiểm tra field tồn tại.
7. Kiểm tra incident có nằm trong định nghĩa escaped contract defect không.
8. Xác định vì sao dashboard báo 0 escaped defects dù incident đã xảy ra.

### Phần B — Thiết kế scorecard mới

9. Tạo inventory critical interactions.
10. Định nghĩa critical interaction coverage.
11. Định nghĩa deployed consumer protection.
12. Định nghĩa verification freshness.
13. Định nghĩa escaped contract defect rate.
14. Định nghĩa detection lead time và recovery time.
15. Định nghĩa flaky/skipped/pending metrics riêng.
16. Ghi numerator, denominator, source, owner và exclusions cho từng metric.
17. Phân loại metric activity, output và outcome.

### Phần C — Cải thiện test effectiveness

18. Tạo negative fixture với amount là chuỗi "1000".
19. Xác minh consumer/provider contract test fail vì type mismatch.
20. Kiểm tra Spring Cloud Contract matcher hoặc Pact matching rule có đủ chặt.
21. Xác minh provider verification chạy trên implementation thật.
22. Cập nhật selectors để bao phủ Billing versions đang deployed.
23. Chạy lại verification và publish result gắn với version/branch đúng.
24. Cập nhật incident record và theo dõi action phòng ngừa.

### Phần D — Governance

25. Đề xuất dashboard cho executive, service owner và developer.
26. Thay KPI “800 Pact interactions” bằng coverage theo risk tier.
27. Thay KPI “100% builds green” bằng execution completeness, selection coverage và result breakdown.
28. Thiết kế review pending failures theo tuổi và criticality.
29. Viết một action có owner và evidence of completion.
30. Nêu rõ những giới hạn còn lại của metrics mới.

**Tiêu chí đạt:** không kết luận chất lượng từ raw contract count hoặc pass rate; định nghĩa được mẫu số và scope; tìm ra lỗ hổng type matcher và selection; thiết kế scorecard gắn với deployed versions, freshness và escaped defects; đề xuất governance action có thể kiểm chứng.

## 23. Checklist trước khi dùng metrics cho quyết định quản trị

### Metric definition

- [ ] Mỗi metric có mục đích rõ.
- [ ] Numerator và denominator được định nghĩa.
- [ ] Scope/environment/time window được ghi lại.
- [ ] Missing, skipped, pending và stale được phân biệt.
- [ ] Nguồn dữ liệu và giới hạn của nguồn được ghi rõ.
- [ ] Thay đổi công thức có version/changelog.

### Coverage và compatibility

- [ ] Có inventory critical consumer-provider relationships.
- [ ] Mẫu số không chỉ lấy từ Pact files đã publish.
- [ ] Consumer versions đang deployed/released được bảo vệ.
- [ ] Provider verification gắn với version/branch đúng.
- [ ] Freshness được xét theo version pair, không chỉ thời gian.
- [ ] Pact/SCC tests kiểm tra behavior consumer thực sự phụ thuộc.

### Effectiveness và outcome

- [ ] Có negative tests cho type, required fields, headers và routing.
- [ ] Có escaped-defect classification.
- [ ] Detection/diagnosis/recovery times được đo.
- [ ] Flaky và skipped executions được hiển thị riêng.
- [ ] Pending failures có owner và tuổi.
- [ ] Production incidents được dùng để cải tiến contracts/tests.

### Governance

- [ ] Không đặt quota số Pact files như mục tiêu chất lượng.
- [ ] Không ép pass rate 100% bằng cách nới matcher hoặc bỏ tests.
- [ ] Không dùng metrics để xếp hạng cá nhân.
- [ ] Dashboard dẫn tới actions có owner và evidence.
- [ ] Critical guardrails không bị bù trừ bởi metrics tốt khác.
- [ ] Review policy cùng consumer/provider/platform owners.

## Tổng kết

**Đừng tối ưu số hợp đồng hoặc tỷ lệ xanh; hãy đo xem các tương tác quan trọng có được bảo vệ bằng bằng chứng mới và có khả năng phát hiện lỗi hay không.** Số Pact files và pass rate là activity/output signals, không tự chứng minh coverage hoặc production safety. Hãy dùng inventory critical relationships, deployed consumer protection, verification freshness, escaped contract defects, detection/recovery time, test reliability và pending backlog để có bức tranh cân bằng. Định nghĩa rõ numerator, denominator, selectors, version context và giới hạn dữ liệu. Kết hợp Pact Broker, Spring Cloud Contract, CI/CD và production telemetry; review metrics để tìm rủi ro và giao action có owner, không để KPI khuyến khích tạo tests trùng lặp, nới matcher hoặc che giấu failures.
