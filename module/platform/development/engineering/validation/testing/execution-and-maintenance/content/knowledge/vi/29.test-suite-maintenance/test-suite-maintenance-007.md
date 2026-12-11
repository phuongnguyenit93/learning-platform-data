# Phân bổ công việc bảo trì cùng thay đổi sản phẩm

Bảo trì test suite thường bị dồn thành một backlog riêng và chỉ được xử lý khi có thời gian rảnh. Cách làm này khiến test không theo kịp thay đổi sản phẩm: API đã đổi nhưng contract test vẫn cũ, fixture không còn phản ánh dữ liệu thực, selector UI liên tục hỏng, hoặc pipeline tiếp tục chạy một nhóm test chậm và thất thường. Đến khi lỗi xuất hiện trong release, nhóm phải vừa sửa sản phẩm vừa xử lý khoản nợ kiểm thử đã tích tụ.

Một cách vận hành bền vững là **đánh giá và phân bổ công việc bảo trì ngay khi lập kế hoạch thay đổi sản phẩm**. Mỗi thay đổi cần xem xét tác động tới test, dữ liệu, môi trường, bằng chứng và CI/CD; phần bảo trì phát sinh được ước lượng, giao owner và theo dõi cùng công việc sản phẩm. Điều đó không có nghĩa mọi thay đổi đều phải tạo thêm test. Mục tiêu là giữ test suite đồng bộ với hành vi và rủi ro mới, đồng thời dành năng lực riêng để xử lý nợ kỹ thuật không gắn với một feature cụ thể.

## 1. Vì sao cần lập kế hoạch bảo trì cùng thay đổi sản phẩm?

Một thay đổi sản phẩm thường tác động tới nhiều phần hơn code chạy trong production. Ví dụ, thay đổi hợp đồng API có thể cần cập nhật:

- Unit test cho logic và quy tắc validation.
- Contract/integration test cho request, response và tương thích ngược.
- Test data, fixture, mock và service giả lập.
- Test end-to-end hoặc smoke test đi qua luồng nghiệp vụ.
- Test selection, shard, timeout và cấu hình CI.
- Report, expected result, tài liệu tái hiện và bằng chứng.

Nếu chỉ giao feature mà không tính phần việc này, test bị cập nhật muộn hoặc không được cập nhật. Khi đó, test cũ có thể fail giả, test mới không phát hiện regression, hoặc nhóm phải tạm quarantine test để tiếp tục release. Chi phí bảo trì không biến mất; nó chỉ chuyển sang giai đoạn có ít thời gian và nhiều áp lực hơn.

Phân bổ bảo trì cùng thay đổi giúp:

1. Phát hiện sớm test và tài nguyên kiểm thử bị ảnh hưởng.
2. Ước lượng đủ công sức cho code sản phẩm lẫn test suite.
3. Giao trách nhiệm cho người hiểu thay đổi và người sở hữu test.
4. Đưa bằng chứng kiểm thử vào cùng quyết định review và release.
5. Giảm nợ kiểm thử, flaky test và chi phí sửa chữa sau này.

## 2. Phân loại công việc bảo trì

Không phải mọi công việc bảo trì đều có cùng nguồn phát sinh hoặc mức ưu tiên. Phân loại giúp chọn đúng thời điểm, owner và ngân sách.

| Loại công việc | Nguồn phát sinh | Ví dụ | Thời điểm nên xử lý |
| --- | --- | --- | --- |
| Bảo trì gắn với thay đổi (change-driven) | Feature, bug fix, refactor hoặc thay đổi contract | Cập nhật assertion, fixture, API schema và regression test | Cùng story/PR hoặc trước khi release thay đổi |
| Bảo trì do defect (defect-driven) | Lỗi sản phẩm hoặc lỗi test đã được điều tra | Thêm test tái hiện defect, sửa setup gây lỗi | Cùng kế hoạch sửa defect |
| Bảo trì độ tin cậy (reliability) | Flaky test, phụ thuộc thứ tự, retry và timeout | Thay sleep cố định bằng wait theo điều kiện | Theo backlog ưu tiên và SLO của CI |
| Bảo trì hiệu năng (performance) | Suite chậm, shard mất cân bằng, fixture nặng | Tối ưu test chậm, giảm setup lặp | Khi xu hướng thời gian vượt ngưỡng |
| Bảo trì nền tảng (platform/lifecycle) | Runtime, browser, framework, runner hoặc dependency thay đổi | Nâng phiên bản, thay API đã ngừng hỗ trợ | Theo lịch nâng cấp và vòng đời hỗ trợ |
| Bảo trì phạm vi (coverage/quality) | Requirement hoặc rủi ro mới chưa được kiểm tra | Bổ sung test phân quyền, biên dữ liệu hoặc luồng lỗi | Khi review rủi ro hoặc phát hiện defect escape |
| Bảo trì quản trị (governance) | Thiếu owner, tài liệu, metadata hoặc quarantine quá hạn | Gán owner, chuẩn hóa ID, khôi phục test bị cách ly | Trong review định kỳ |

Một hạng mục có thể thuộc nhiều loại. Ví dụ, thay đổi database schema là change-driven, nhưng nếu nó làm fixture dùng chung mất ổn định thì còn là reliability work. Ghi loại chính và tác động phụ để báo cáo không đếm trùng effort.

## 3. Đánh giá tác động kiểm thử ngay khi refinement

Khi một story hoặc defect được đưa vào refinement, nhóm sản phẩm và kiểm thử cần xác định những phần test suite bị ảnh hưởng. Không cần tạo một test mới cho mọi thay đổi; cần giải thích test hiện có vẫn phù hợp, cần cập nhật hay cần bổ sung phạm vi.

Một impact assessment có thể xem các chiều sau:

| Chiều tác động | Câu hỏi cần đặt ra | Công việc có thể phát sinh |
| --- | --- | --- |
| Hành vi nghiệp vụ | Quy tắc, trạng thái hoặc kết quả mong đợi có đổi không? | Cập nhật acceptance test và regression test |
| API/contract | Schema, status code, event hoặc semantics có đổi không? | Cập nhật contract test, consumer test và tài liệu |
| Giao diện | Selector, navigation, validation hoặc accessibility có đổi không? | Sửa UI test theo hành vi, cập nhật visual baseline khi cần |
| Dữ liệu | Schema, seed, fixture, tenant hoặc vòng đời dữ liệu có đổi không? | Migration fixture, dữ liệu biên và cleanup |
| Tích hợp | Dependency, message, queue hoặc service boundary có đổi không? | Cập nhật integration test, stub và môi trường |
| Bảo mật/phân quyền | Role, policy, secret hoặc trust boundary có đổi không? | Bổ sung kiểm tra quyền được phép và bị từ chối |
| CI/CD | Thời lượng, dependency, runner, shard hoặc artifact có đổi không? | Điều chỉnh pipeline, test selection và resource |
| Bằng chứng | Assertion hoặc quy trình điều tra cần thông tin mới không? | Cập nhật log, trace, report và metadata |

Kết quả refinement nên ghi một trong các quyết định cho từng chiều liên quan: **không ảnh hưởng** kèm lý do, **cập nhật test hiện có**, **bổ sung test**, **thay thế test cũ** hoặc **cần spike/điều tra**. Cách ghi này tránh tình trạng mọi người mặc định “QA sẽ tự xử lý sau”.

### Ví dụ: thay đổi quy tắc tính phí giao hàng

Một feature bổ sung mức phí theo vùng và trọng lượng có thể cần:

- Unit test cho các nhánh tính phí và giá trị biên.
- Parameterized test cho vùng, trọng lượng, miễn phí và dữ liệu không hợp lệ.
- Integration test xác minh API trả đúng tổng tiền.
- Regression test cho luồng checkout hiện tại.
- Cập nhật fixture địa chỉ và dữ liệu test.
- Kiểm tra report hoặc log có thể xác định vùng và rule version khi thất bại.

Nhóm có thể quyết định không thêm UI test cho mọi tổ hợp nếu unit và integration test đã kiểm tra logic đầy đủ; UI test chỉ cần xác nhận người dùng nhìn thấy tổng phí đúng trong một số luồng đại diện. Quan trọng là lý do phân bổ tầng kiểm thử được ghi rõ.

## 4. Gắn trách nhiệm bảo trì với quyền sở hữu thay đổi

Người thực hiện feature thường hiểu rõ ý định và tác động của thay đổi. Vì vậy, người sở hữu thay đổi cần chịu trách nhiệm xác định và hoàn tất phần test liên quan; nhóm test automation hoặc QA hỗ trợ thiết kế chiến lược, framework, dữ liệu và bằng chứng.

Một mô hình trách nhiệm tham khảo:

| Vai trò | Trách nhiệm |
| --- | --- |
| Product owner/analyst | Làm rõ hành vi, acceptance criteria và rủi ro nghiệp vụ |
| Developer/feature owner | Cập nhật unit/component test, contract bị ảnh hưởng và sửa test hỏng do thay đổi |
| QA/test engineer | Đánh giá phạm vi, tầng kiểm thử, dữ liệu, regression và tiêu chí xác minh |
| Test automation/platform owner | Hỗ trợ framework, fixture dùng chung, runner, shard và pipeline |
| Service/component owner | Xác nhận contract, dependency và tác động tới consumer |
| Reviewer | Kiểm tra cả thay đổi sản phẩm và bằng chứng kiểm thử |

Với test dùng chung nhiều module, không tự ý chuyển trách nhiệm sang một nhóm khác chỉ vì test nằm trong repository của họ. Xác định component owner, consumer bị ảnh hưởng và người điều phối thay đổi. Có thể chia task cho nhiều nhóm nhưng phải có một owner điều phối để bảo đảm tất cả phần việc được hoàn tất.

### Ma trận RACI rút gọn

RACI giúp làm rõ ai thực hiện (Responsible), ai chịu trách nhiệm cuối (Accountable), ai cần tham vấn (Consulted) và ai cần được thông báo (Informed).

| Công việc | Product owner | Developer | QA | Platform/component owner |
| --- | --- | --- | --- | --- |
| Xác định hành vi và rủi ro | A | R/C | R/C | C |
| Đánh giá test bị ảnh hưởng | C | R | A/R | C |
| Cập nhật unit/component test | I | A/R | C | C |
| Cập nhật test end-to-end/regression | C | R/C | A/R | C |
| Thay đổi fixture/framework/CI dùng chung | I | C | R/C | A/R |
| Xác nhận gate và bằng chứng release | A | R | R | C |

Đây là ví dụ để điều chỉnh theo cơ cấu tổ chức. Mỗi hạng mục cần một người hoặc vai trò Accountable rõ ràng; tránh tình trạng nhiều nhóm cùng được ghi là owner nhưng không ai chịu trách nhiệm cuối.

## 5. Ước lượng và phân bổ năng lực

Nếu kế hoạch sprint chỉ ước lượng feature code, công việc bảo trì sẽ liên tục bị đẩy ra ngoài. Có hai cách phổ biến:

**Ước lượng trực tiếp trong story:** thêm task cập nhật test, fixture, pipeline và evidence vào cùng story. Cách này phù hợp với công việc phát sinh trực tiếp từ thay đổi.

**Dành năng lực bảo trì định kỳ:** giữ một phần capacity cho reliability, nâng cấp nền tảng, giảm thời lượng suite, xử lý quarantine và nợ kiểm thử không gắn với một feature cụ thể.

Hai cách nên được dùng kết hợp. Không cộng cùng một hạng mục vào cả estimate của story và ngân sách bảo trì, vì sẽ làm số liệu effort bị đếm hai lần.

### Lập ngân sách dựa trên dữ liệu

Không có một tỷ lệ capacity cố định phù hợp với mọi nhóm. Có thể bắt đầu bằng cách xem effort thực tế trong vài chu kỳ:

- Bao nhiêu giờ mỗi sprint được dùng để sửa test hỏng do thay đổi sản phẩm?
- Bao nhiêu effort dành cho flaky test, quarantine và CI?
- Bao nhiêu công việc nâng cấp runtime, browser, framework và dependency?
- Bao nhiêu defect lọt qua cần bổ sung regression coverage?
- Bao nhiêu hạng mục bảo trì bị trì hoãn và tuổi backlog tăng?

Từ dữ liệu đó, đặt capacity reserve phù hợp và review lại sau mỗi chu kỳ. Ví dụ minh họa, một nhóm có thể lập kế hoạch 70% capacity cho feature, 20% cho bảo trì có kế hoạch và 10% cho công việc phát sinh; đây chỉ là điểm khởi đầu để thảo luận, không phải chuẩn chung. Nhóm có nhiều nợ flaky hoặc đang nâng nền tảng có thể cần tỷ lệ bảo trì cao hơn trong một giai đoạn.

Khi nhu cầu vượt capacity, ưu tiên theo rủi ro và tác động. Không tự động cắt mọi việc test đầu tiên để bảo vệ feature commitment; cần nêu rõ rủi ro của phần kiểm thử bị hoãn và người chấp nhận rủi ro.

## 6. Ưu tiên công việc bảo trì

Một backlog bảo trì thường có nhiều loại việc cạnh tranh: test lỗi thời, suite chậm, flaky test, dependency sắp hết hỗ trợ, thiếu coverage và thiếu bằng chứng. Dùng một tiêu chí ưu tiên thống nhất giúp tránh quyết định chỉ dựa trên tiếng ồn của pipeline gần nhất.

Các yếu tố đánh giá:

- **Tác động nếu không xử lý:** khả năng defect lọt qua, ảnh hưởng khách hàng, dữ liệu hoặc release.
- **Khả năng tái diễn:** tần suất failure, số lần retry, số nhóm bị ảnh hưởng.
- **Phạm vi ảnh hưởng:** một test, một component, nhiều consumer hay toàn pipeline.
- **Mức độ chắc chắn:** nguyên nhân đã xác nhận hay mới là giả thuyết.
- **Chi phí trì hoãn:** nợ tăng theo mỗi thay đổi, dependency sắp hết hỗ trợ hoặc thời gian CI tiếp tục tăng.
- **Chi phí và phụ thuộc:** effort, kỹ năng, cửa sổ triển khai và các nhóm cần phối hợp.

| Mức ưu tiên | Tình huống điển hình | Hướng phân bổ |
| --- | --- | --- |
| P0/Khẩn cấp | Test hoặc kiểm soát bị mất ở luồng có rủi ro nghiêm trọng; pipeline triển khai sai artifact | Khoanh vùng ngay, giao owner và xử lý trước công việc ít rủi ro |
| P1/Cao | Flaky test chặn nhiều PR, defect escape lặp lại, dependency sắp hết hỗ trợ | Đưa vào chu kỳ gần nhất, có mốc xác minh |
| P2/Trung bình | Suite chậm, fixture khó bảo trì, coverage thiếu ở luồng ít thay đổi | Lên kế hoạch theo capacity reserve |
| P3/Thấp | Dọn dẹp trùng lặp hoặc tài liệu ít ảnh hưởng tới vận hành | Gom theo component hoặc xử lý khi có thay đổi liên quan |

Severity của defect và priority của công việc bảo trì không hoàn toàn giống nhau. Một defect nghiêm trọng có thể đã được khoanh vùng, trong khi một lỗi test nhỏ nhưng làm mọi PR bị chặn có thể cần xử lý sớm để khôi phục dòng phản hồi. Ghi rõ cả rủi ro sản phẩm lẫn tác động vận hành.

## 7. Đưa bảo trì vào quy trình phát triển

Một luồng làm việc có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A[Đề xuất thay đổi sản phẩm] --> B[Refinement và risk review]
    B --> C[Đánh giá tác động tới test]
    C --> D[Ước lượng feature và maintenance tasks]
    D --> E[Phân owner, capacity và dependency]
    E --> F[Triển khai code và cập nhật test song song]
    F --> G[CI chạy test và thu thập bằng chứng]
    G --> H{Quality gate đạt?}
    H -->|Không| I[Phân loại defect/test/environment]
    I --> J[Sửa hoặc lập action có owner]
    J --> G
    H -->|Có| K[Review và release]
    K --> L[Theo dõi sau release, cập nhật backlog]
~~~

Ở mỗi giai đoạn cần có đầu ra rõ:

1. **Refinement:** danh sách hành vi và test bị ảnh hưởng; quyết định cập nhật, bổ sung hoặc không cần thay đổi.
2. **Planning:** task bảo trì, effort, owner, ưu tiên và dependency được liên kết với story.
3. **Development:** test được cập nhật cùng code; thay đổi framework hoặc fixture dùng chung có review riêng.
4. **CI:** chạy đúng tầng test, lưu report và bằng chứng; phân loại failure.
5. **Review:** xác minh assertion phản ánh yêu cầu, không chỉ sửa để pipeline xanh.
6. **Release/operation:** theo dõi defect escape, flaky rate, duration và nợ bảo trì phát sinh.

### Liên kết task bảo trì với story/PR

Task bảo trì nên tham chiếu story hoặc defect tạo ra nó. Ví dụ:

- STORY-241: thêm phí giao hàng theo vùng.
- TEST-318: cập nhật parameterized test cho bảng giá vùng.
- TEST-319: cập nhật fixture địa chỉ và dữ liệu biên.
- CI-077: điều chỉnh shard cho integration test mới.

Nếu một task dùng chung cho nhiều story, tạo một epic hoặc maintenance item riêng và liên kết các thay đổi phụ thuộc. Không tạo task rời không có nguồn gốc, vì sau này khó biết vì sao công việc được yêu cầu và release nào cần chờ nó.

## 8. Definition of Ready và Definition of Done cho phần kiểm thử

Đưa bảo trì vào workflow cần tiêu chí rõ để task không bị quên.

### Definition of Ready

Một story sẵn sàng để triển khai khi:

- Hành vi mới hoặc thay đổi đã có acceptance criteria có thể kiểm tra.
- Rủi ro và phạm vi component/dependency được xác định.
- Các tầng test bị ảnh hưởng đã được xem xét.
- Dữ liệu, fixture, môi trường và quyền cần thiết đã được nhận diện.
- Công việc bảo trì phát sinh đã được ước lượng hoặc có kế hoạch điều tra.
- Owner và dependency liên nhóm đã được xác định.

### Definition of Done

Một thay đổi hoàn tất khi các điều kiện áp dụng đã được đáp ứng:

- Test hiện có được cập nhật hoặc có lý do rõ vì sao không cần thay đổi.
- Test mới kiểm tra đúng hành vi và các trường hợp biên quan trọng.
- Fixture, seed, mock và cleanup phản ánh trạng thái cần thiết, có thể tái lập.
- Test liên quan chạy trong CI và report được lưu.
- Failure được phân loại; flaky test hoặc test bị quarantine có owner và thời hạn.
- Tài liệu, test ID, metadata hoặc dashboard được cập nhật khi cần.
- Regression test được thêm cho defect đã sửa.

Không bắt buộc mọi story đều có UI test hoặc end-to-end test. Definition of Done yêu cầu đánh giá và cung cấp bằng chứng phù hợp với rủi ro, không yêu cầu thêm test ở mọi tầng một cách máy móc.

## 9. Phối hợp công việc song song mà không tạo xung đột

Feature code và test maintenance có thể triển khai song song nếu dependency rõ. Ví dụ, developer cập nhật API contract trong khi QA chuẩn bị test matrix và fixture; platform owner cập nhật runner trong một nhánh riêng. Tuy nhiên, các phần việc cần đồng bộ ở điểm contract hoặc artifact thay đổi.

Để phối hợp:

- Xác định interface/contract sẽ được dùng chung trước khi chia task.
- Ghi rõ file, module hoặc resource có thể xung đột.
- Chia task theo component và owner, không chia theo thao tác nhỏ thiếu ngữ cảnh.
- Dùng branch/PR riêng khi thay đổi framework hoặc fixture có phạm vi rộng.
- Tích hợp thường xuyên để phát hiện test không tương thích sớm.
- Có một người điều phối xác nhận các phần việc đã hoàn tất trước gate/release.

Không để hai nhóm cùng sửa một fixture hoặc test helper mà không thống nhất owner. Nếu test dùng chung phục vụ nhiều module, component owner cần review tác động tới consumer trước khi thay đổi.

## 10. Quản lý công việc bảo trì phát sinh và công việc bị hoãn

Trong sprint, có thể xuất hiện defect mới, runner outage hoặc dependency thay đổi ngoài kế hoạch. Nhóm cần phân biệt công việc khẩn cấp với nợ có thể lên lịch:

**Công việc khẩn cấp:** ảnh hưởng tới tính đúng đắn, dữ liệu, bảo mật, release hoặc khả năng chạy gate. Khoanh vùng và phân công ngay, đồng thời điều chỉnh capacity công khai.

**Công việc có thể lên lịch:** tối ưu test chậm chưa vượt ngưỡng, dọn test trùng lặp hoặc cập nhật tài liệu. Đưa vào backlog có priority, owner và ngày review.

Khi hoãn một hạng mục, ghi:

- Lý do và người quyết định hoãn.
- Rủi ro hoặc phạm vi kiểm thử bị giảm.
- Biện pháp tạm thời, nếu có.
- Các story/release có thể bị ảnh hưởng.
- Ngày review lại hoặc điều kiện kích hoạt xử lý.

Không để các hạng mục hoãn biến mất khỏi backlog sau khi story gốc đóng. Có thể dùng label maintenance-deferred hoặc liên kết defect/debt record, nhưng phải bảo đảm chúng xuất hiện trong báo cáo định kỳ.

## 11. Ví dụ lập kế hoạch cho một thay đổi sản phẩm

Một nhóm chuẩn bị thay đổi chức năng đăng nhập: bổ sung xác thực bằng passkey, giữ phương thức mật khẩu và cập nhật giới hạn session. Sau impact assessment, nhóm nhận diện:

| Hạng mục | Công việc bảo trì/kiểm thử | Owner dự kiến | Mốc cần hoàn tất |
| --- | --- | --- | --- |
| Logic xác thực | Unit test cho trạng thái passkey hợp lệ, hết hạn và bị từ chối | Developer authentication | Cùng thay đổi code |
| Contract | Cập nhật API/schema và kiểm tra client cũ | Developer + API owner | Trước tích hợp |
| Luồng người dùng | Bổ sung integration/UI test cho passkey và fallback mật khẩu | QA + feature owner | Trước merge/release theo gate |
| Session | Regression test cho hết hạn, thu hồi và nhiều thiết bị | QA | Trước release |
| Dữ liệu | Fixture cho tài khoản có/không có passkey, cleanup credential test | Test automation owner | Trước CI |
| CI | Bảo đảm runner hỗ trợ browser/WebAuthn test phù hợp | Platform owner | Trước chạy pipeline bắt buộc |
| Bằng chứng | Log kết quả xác thực không chứa secret, gắn correlation ID | Developer + QA | Cùng triển khai |

Nhóm có thể chia các task này thành nhiều PR, nhưng tất cả cùng liên kết với story đăng nhập. Nếu runner chưa hỗ trợ passkey test, cần một quyết định rõ: bổ sung năng lực runner, dùng test contract ở tầng phù hợp hoặc giới hạn rollout có kiểm soát. Không đánh dấu feature hoàn tất chỉ vì code đã merge trong khi phần kiểm chứng quan trọng chưa có kế hoạch.

## 12. Đo xem cách phân bổ có hiệu quả không

Sau vài chu kỳ, cần xem bảo trì đã thực sự được thực hiện cùng thay đổi hay chỉ chuyển từ backlog này sang backlog khác.

| Chỉ số | Cách đo | Điều cần quan sát |
| --- | --- | --- |
| Change-linked maintenance completion | Task bảo trì gắn với story đã hoàn tất / task bảo trì đã cam kết | Phần test work có bị bỏ lại sau feature không? |
| Test impact assessment coverage | Thay đổi có đánh giá test impact / tổng thay đổi thuộc phạm vi | Nhóm có bỏ sót bước đánh giá không? |
| Deferred maintenance age | Tuổi trung vị và P90 của task bảo trì bị hoãn | Nợ có tích tụ lâu hơn không? |
| Maintenance effort ratio | Effort bảo trì / tổng effort phát triển trong kỳ | Capacity có phản ánh nhu cầu thực tế không? |
| Flaky/retry trend | First-attempt failure và retry rate theo test | Reliability có cải thiện không? |
| CI feedback time | Thời gian từ commit tới kết quả gate | Bảo trì có giúp feedback nhanh và ổn định hơn không? |
| Defect escape trend | Defect sau release theo loại/rủi ro | Test có tiếp tục bảo vệ hành vi quan trọng không? |
| Unowned/overdue items | Số task không owner hoặc quá hạn | Công việc có được quản lý tới khi hoàn tất không? |

Định nghĩa mẫu số nhất quán và hiển thị cả số lượng tuyệt đối. Ví dụ, maintenance completion 90% có thể trông tốt nhưng nếu 10 task còn lại đều là test bảo vệ thanh toán hoặc phân quyền thì rủi ro vẫn cao. Kết hợp metric với phân loại rủi ro và review bằng chứng.

Không dùng maintenance effort ratio để đánh giá năng suất cá nhân. Tỷ lệ tăng có thể do nhóm đang trả nợ kỹ thuật cần thiết; tỷ lệ giảm có thể do bảo trì bị trì hoãn. Chỉ số này dùng để điều chỉnh capacity và phát hiện xu hướng, không phải mục tiêu tối ưu độc lập.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ ước lượng feature code | Test và fixture bị bỏ lại, phát sinh nợ sau release | Đánh giá test impact ngay trong refinement |
| Mặc định QA chịu toàn bộ trách nhiệm test | Developer không duy trì unit/contract test, QA trở thành nút thắt | Chia trách nhiệm theo component và tầng kiểm thử |
| Dồn mọi việc bảo trì vào sprint riêng | Test luôn chậm một nhịp so với sản phẩm | Gắn change-driven maintenance với story; dành capacity cho nợ chung |
| Thêm test ở mọi tầng cho mọi thay đổi | Suite chậm và trùng lặp | Chọn tầng theo rủi ro và giá trị bằng chứng |
| Hoãn task mà không ghi rủi ro | Nợ biến mất khỏi kế hoạch và không có người theo dõi | Ghi owner, lý do, mitigation và ngày review |
| Đếm effort trùng giữa story và backlog | Capacity report không chính xác | Một task có một nguồn estimate chính và liên kết tham chiếu |
| Đóng story khi test chưa có kết quả | Gate và release thiếu bằng chứng | Dùng Definition of Done có điều kiện kiểm thử |
| Chỉ đo số lượng test mới | Không biết test có đáng tin cậy hoặc hữu ích không | Theo dõi reliability, coverage, defect detection và maintenance cost |

## 14. Tiêu chí hoàn thành

Việc phân bổ bảo trì cùng thay đổi sản phẩm có thể xem là vận hành tốt khi:

- Mỗi thay đổi có impact assessment xác định test, dữ liệu, môi trường, CI và evidence bị ảnh hưởng.
- Công việc cập nhật hoặc bổ sung test được ước lượng và liên kết với story/defect tương ứng.
- Owner theo từng tầng và component được xác định; test dùng chung có người điều phối.
- Capacity bảo trì định kỳ được điều chỉnh theo effort và nợ thực tế.
- Priority phản ánh rủi ro, khả năng tái diễn, phạm vi và chi phí trì hoãn.
- Definition of Ready/Done có tiêu chí kiểm thử phù hợp với loại thay đổi.
- Task bị hoãn vẫn có owner, rủi ro, biện pháp tạm thời và ngày review.
- Kết quả được đo qua completion, deferred age, reliability, CI feedback và defect escape.

Hãy chọn một thay đổi sản phẩm sắp triển khai và lập bản đồ tác động từ requirement tới test, fixture, môi trường, CI và bằng chứng. Ước lượng phần bảo trì, giao owner, gắn task vào story và kiểm tra lại trong review/release. Nếu nhóm có thể giải thích phần kiểm thử nào được cập nhật, phần nào được giữ nguyên và lý do, cùng bằng chứng xác nhận gate, công việc bảo trì đã trở thành một phần có kế hoạch của thay đổi sản phẩm thay vì khoản nợ phát sinh sau đó.
