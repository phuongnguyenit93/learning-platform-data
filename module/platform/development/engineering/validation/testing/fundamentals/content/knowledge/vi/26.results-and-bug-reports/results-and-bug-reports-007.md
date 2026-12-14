# Kết quả mong đợi, kết quả thực tế và bằng chứng đi kèm

> **Chương: Kết quả và báo lỗi** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một ca kiểm thử chỉ tạo ra kết luận đáng tin khi người thực hiện biết trước điều gì được kỳ vọng, quan sát chính xác điều gì đã xảy ra và lưu bằng chứng đủ để người khác kiểm tra lại. Kết quả mong đợi mơ hồ khiến pass/fail tùy thuộc vào cách hiểu của từng người; kết quả thực tế chỉ ghi “không hoạt động” không giúp tái hiện; ảnh chụp hoặc log thiếu ngữ cảnh có thể dẫn tới kết luận sai. Bài học này hướng dẫn xác định expected result từ oracle có thẩm quyền, thu thập actual result tại đúng điểm quan sát, chọn và bảo toàn evidence, đánh giá sai lệch theo tiêu chí chấp nhận, rồi ghi kết quả để hỗ trợ triage và quyết định chất lượng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt kết quả mong đợi, kết quả thực tế, tiêu chí chấp nhận và bằng chứng kiểm thử.
2. Xác định expected result từ requirement, contract, quy tắc nghiệp vụ hoặc oracle được phê duyệt.
3. Mô tả actual result bằng dữ kiện quan sát được, không trộn lẫn giả thuyết và kết luận.
4. Chọn observation point phù hợp cho response, state, side effect, UI, event và hành vi bất đồng bộ.
5. Thu thập evidence có ngữ cảnh: build, môi trường, dữ liệu, thời điểm, bước thực hiện và correlation ID.
6. Phân biệt sai lệch thực với khác biệt được phép, sai số đo, eventual consistency hoặc điều kiện môi trường.
7. Ghi lại kết quả pass, fail, blocked và not run đúng phạm vi.
8. Tổ chức evidence để người khác có thể xác minh và tái hiện mà không làm lộ secret hoặc dữ liệu nhạy cảm.
9. Viết kết quả kiểm thử và bug report rõ ràng, có thể hành động và truy vết được.

## 2. Bốn thành phần của một kết luận kiểm thử

Một kết luận kiểm thử có căn cứ thường liên kết bốn thành phần:

| Thành phần | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| **Test basis / oracle** | Nguồn xác định hành vi đúng | Dựa vào quy tắc hoặc contract nào? |
| **Expected result** | Điều phải xảy ra trong điều kiện test | Với dữ liệu và trạng thái này, kết quả đúng là gì? |
| **Actual result** | Điều thực sự được quan sát khi chạy | Hệ thống đã trả về, lưu hoặc thực hiện điều gì? |
| **Evidence** | Dữ liệu hỗ trợ kết luận | Có thể kiểm tra lại kết quả từ nguồn nào? |

Các thành phần này phải liên kết với nhau. Một ảnh chụp màn hình không tự tạo ra expected result; một requirement không chứng minh actual result; một test pass không có nghĩa toàn bộ tính năng đã được xác minh.

### 2.1. Ví dụ ngắn

Yêu cầu đã được phê duyệt: đơn giao tiêu chuẩn trong nước được miễn phí giao hàng khi tổng sau giảm giá lớn hơn hoặc bằng 500.000 VND.

| Thành phần | Nội dung |
| --- | --- |
| Test condition | Đơn trong nước, giao tiêu chuẩn, tổng sau giảm giá đúng 500.000 VND |
| Oracle | Chính sách giao hàng phiên bản đang có hiệu lực |
| Expected result | Phí giao hàng bằng 0 VND |
| Actual result | API quote trả phí giao hàng 30.000 VND |
| Evidence | Request/response đã ẩn dữ liệu nhạy cảm, build ID, môi trường, policy version và correlation ID |
| Kết luận | Fail nếu điều kiện test và oracle đã được xác nhận |

Nếu chỉ ghi “phí giao hàng sai”, người đọc không biết giá trị nào được gửi, ngưỡng nào áp dụng và căn cứ nào xác định kết quả đúng.

## 3. Kết quả mong đợi là gì?

**Expected result** là kết quả được xác định trước khi thực thi test, dựa trên một nguồn chuẩn có thẩm quyền. Nó mô tả điều hệ thống phải làm hoặc trạng thái phải đạt khi tiền điều kiện, dữ liệu và hành động đã xác định.

Expected result có thể mô tả:

- Giá trị trả về hoặc HTTP response.
- Trạng thái domain object hoặc bản ghi được lưu.
- Chuyển trạng thái được phép hoặc bị cấm.
- Event, message hoặc tác động phụ cần được tạo.
- Tương tác với collaborator, nếu tương tác đó thuộc contract.
- Nội dung hiển thị, thông báo và khả năng hoàn thành nhiệm vụ.
- Giới hạn phi chức năng như latency, throughput hoặc mức tiêu thụ tài nguyên.
- Hành vi khi lỗi, timeout, dữ liệu không hợp lệ hoặc thiếu quyền.

### 3.1. Nguồn expected result

Ưu tiên nguồn theo tính thẩm quyền và phạm vi áp dụng:

1. Requirement hoặc acceptance criteria đã được phê duyệt và còn hiệu lực.
2. API, event, schema hoặc integration contract đã thống nhất.
3. Quy tắc nghiệp vụ, chính sách hoặc quyết định có owner và version.
4. Tiêu chuẩn kỹ thuật, bảo mật, accessibility hoặc vận hành được áp dụng.
5. Mô hình tham chiếu độc lập, bảng tính chuẩn hoặc dữ liệu tính tay đã được review.

Không tự suy ra expected result chỉ từ:

- Hành vi hiện tại của ứng dụng.
- Một response được copy từ lần chạy trước.
- Một test cũ chưa xác nhận còn hiệu lực.
- Ý kiến cá nhân của người viết test.
- Một mock được cấu hình tùy ý.

Nếu các nguồn mâu thuẫn, dừng kết luận và yêu cầu owner làm rõ. Không chọn nguồn thuận tiện nhất để làm test pass.

### 3.2. Luồng từ test basis tới kết luận

Sơ đồ dưới đây thể hiện cách expected, actual và evidence được liên kết trước khi kết luận:

```mermaid
flowchart TD
    A["Requirement / contract / policy"] --> B["Expected result + oracle"]
    C["Precondition + test data"] --> D["Execute test"]
    D --> E["Actual result"]
    D --> F["Evidence with run context"]
    B --> G{"Compare against criteria"}
    E --> G
    F --> H["Verify and support conclusion"]
    G --> H
    H --> I{"Sufficient and matching?"}
    I -->|Yes| J["Pass within tested scope"]
    I -->|No| K["Fail / blocked / inconclusive triage"]
```

### 3.3. Expected result cần đủ cụ thể

Các câu như “nhanh”, “đúng”, “hợp lệ”, “thân thiện”, “không mất dữ liệu” thường chưa đủ để tạo assertion.

Hãy cụ thể hóa:

| Mô tả mơ hồ | Expected result có thể kiểm tra |
| --- | --- |
| Trang tải nhanh | p95 không vượt ngưỡng đã duyệt trong workload và môi trường được xác định |
| Đơn hợp lệ được tạo | Response chứa order ID; đơn được lưu ở trạng thái theo state model |
| Tài khoản bị khóa không đăng nhập | Request bị từ chối theo contract và không tạo session hợp lệ |
| Event được gửi | Event đúng type/schema và định danh được ghi tại observation point đã quy định |
| Dữ liệu không bị mất | Các bản ghi/field thuộc phạm vi được giữ nguyên hoặc cập nhật theo hậu điều kiện đã xác định |

Không tự đặt ngưỡng số khi requirement chưa có. Việc lượng hóa phải được owner hoặc tiêu chuẩn áp dụng xác nhận.

### 3.4. Expected result có thể gồm nhiều assertion

Một hành động có thể có nhiều hậu điều kiện. Ví dụ tạo đơn:

- Response trả mã đơn.
- Đơn được lưu với tổng tiền đúng.
- Reservation được tạo nếu tồn kho đủ.
- Payment request được gửi theo contract.
- Event được ghi theo quy trình.

Mỗi assertion nên liên kết với một claim. Nếu một test có nhiều claim, cần bảo đảm failure report chỉ rõ claim nào không đạt.

## 4. Kết quả thực tế là gì?

**Actual result** là dữ kiện được quan sát khi thực thi test trong một bối cảnh cụ thể. Nó cần mô tả điều đã xảy ra, không phải điều người kiểm thử nghĩ rằng hệ thống định làm.

Actual result có thể gồm:

- Status code, response body và header.
- Giá trị trả về, exception hoặc lỗi.
- Bản ghi/trạng thái được đọc lại.
- Nội dung UI, trạng thái loading, thông báo và thao tác thực tế.
- Event, message, audit record hoặc transaction reference.
- Thời gian phản hồi và các chỉ số đo.
- Log, trace, metric và thông tin của dependency.

### 4.1. Ghi nhận sự kiện trước khi diễn giải

Phân biệt ba lớp:

- **Quan sát:** API trả HTTP 500 với error code PAY-DEPENDENCY-TIMEOUT.
- **Giả thuyết:** payment provider có thể đã timeout.
- **Kết luận:** chỉ xác nhận sau khi đối chiếu trace, trạng thái giao dịch và contract.

Không viết giả thuyết thành sự thật. Ví dụ, “database làm mất dữ liệu” là kết luận nguyên nhân; nếu mới thấy response không chứa bản ghi, hãy ghi đúng quan sát và tiếp tục điều tra.

### 4.2. Actual result cần bám theo từng bước

Khi một scenario có nhiều bước, ghi kết quả ở những điểm quan trọng:

1. Tiền điều kiện đã đạt hay chưa.
2. Hành động đã được gửi thành công hay chưa.
3. Response tức thời là gì.
4. Trạng thái sau xử lý là gì.
5. Tác động phụ có xuất hiện không.
6. Hệ thống bất đồng bộ có hoàn tất trong thời hạn không.

Nếu bước setup không thành công, test có thể phải được đánh dấu blocked thay vì fail chức năng đang kiểm tra.

## 5. Bằng chứng kiểm thử là gì?

**Test evidence** là dữ liệu, bản ghi hoặc hiện vật hỗ trợ xác minh rằng test đã được thực hiện và actual result được ghi nhận đúng.

Evidence có thể bao gồm:

- Test run ID, test case ID và kết quả thực thi.
- Build number, commit, image digest hoặc version.
- Environment ID, cấu hình liên quan và dependency version.
- Request/response, payload hoặc dữ liệu đã được lọc.
- Screenshot, video hoặc bản ghi thao tác.
- Log, trace, correlation ID và timestamp.
- Database/read-model snapshot hoặc query result trong phạm vi được phép.
- Event/outbox record, transaction reference hoặc message metadata.
- File output, checksum hoặc báo cáo sinh ra.
- Số đo hiệu năng và cấu hình workload.

### 5.1. Evidence phải chứng minh đúng claim

| Claim | Evidence phù hợp | Evidence chưa đủ nếu dùng riêng |
| --- | --- | --- |
| API trả đúng response | Request/response, contract assertion | Ảnh UI không thể hiện response |
| Dữ liệu được lưu | Read-back qua API/repository hoặc DB theo quyền | HTTP 201 đơn lẻ |
| Event được ghi vào outbox | Outbox record và transaction result | Log “publish started” |
| Broker nhận message | Broker acknowledgement/record tại điểm quan sát | Mock publisher được gọi |
| Email được provider chấp nhận | Provider sandbox response/reference | Notification command được tạo |
| Người dùng nhìn thấy nội dung đúng | Screenshot/DOM và điều kiện hiển thị | API response nếu UI có thể biến đổi nội dung |
| Latency đạt mục tiêu | Kết quả đo, workload, môi trường và percentile | Một lần bấm bằng tay |

Evidence không cần thật nhiều; cần đúng, có ngữ cảnh và đủ để người khác xác minh.

## 6. Chọn observation point phù hợp

Observation point là nơi lấy actual result. Chọn điểm quan sát gần với claim và phù hợp cấp độ test.

| Điểm quan sát | Phù hợp để kiểm tra | Giới hạn |
| --- | --- | --- |
| Function output | Quy tắc và kết quả của hàm | Không chứng minh side effect bên ngoài |
| API response | Contract phản hồi | Có thể chưa phản ánh commit hoặc xử lý nền |
| UI/DOM | Nội dung và tương tác người dùng nhìn thấy | Không tự chứng minh persistence |
| Repository/database | State được lưu | Cần đúng transaction, read model và quyền |
| Event store/outbox | Event được tạo/ghi | Chưa chứng minh broker/consumer đã xử lý |
| Broker/consumer | Message được nhận/xử lý | Cần xác định mốc ack và trạng thái cuối |
| Provider sandbox | Provider chấp nhận request trong sandbox | Có thể khác production |
| Log/trace/metric | Chẩn đoán và luồng xử lý | Sampling, trễ hoặc thiếu instrumentation có thể giới hạn bằng chứng |
| File/output artifact | Nội dung hoặc file được tạo | Cần xác minh path, encoding, checksum và quyền khi liên quan |

### 6.1. Tránh suy diễn vượt quá observation point

- Mock ghi nhận lời gọi không chứng minh provider thật đã xử lý.
- Outbox record không chứng minh consumer đã chạy.
- Provider chấp nhận gửi email không chứng minh email đã tới inbox.
- API trả thành công không chứng minh mọi side effect đã hoàn tất.
- Screenshot không chứng minh dữ liệu backend đã commit.

Trong report, mô tả chính xác mốc đã quan sát. Nếu claim yêu cầu mốc xa hơn, cần bổ sung test hoặc evidence tương ứng.

## 7. Đối chiếu expected và actual

Đối chiếu không phải lúc nào cũng là so sánh bằng tuyệt đối. Cách so sánh phải phù hợp với contract, kiểu dữ liệu và yêu cầu.

### 7.1. So sánh chính xác

Phù hợp khi contract yêu cầu giá trị chính xác:

- Mã trạng thái.
- Currency hoặc enum.
- Số lượng nguyên.
- ID hoặc key.
- Trường bắt buộc.
- Nội dung event theo schema.

Ví dụ: số lượng tồn kho sau thao tác phải là 0 nếu trước đó là 1 và một đơn giữ đúng 1 sản phẩm.

### 7.2. So sánh theo tolerance

Một số kết quả đo có sai số được phép:

- Floating-point calculation.
- Thời gian xử lý.
- Giá trị cảm biến.
- Phép đo hiệu năng.
- Kết quả gần đúng theo thuật toán.

Tolerance phải có căn cứ, đơn vị và phạm vi rõ:

| Thuộc tính | Ví dụ cách xác định |
| --- | --- |
| Giá trị số thực | Sai số tuyệt đối/tương đối theo đặc tả |
| Latency | p95/p99 trong workload và khoảng đo đã định |
| Timestamp | Độ lệch tối đa theo độ chính xác đồng hồ |
| Kết quả gần đúng | Sai số cho phép theo tiêu chí thuật toán |

Không nới tolerance chỉ để test pass. Nếu sai số thực tế vượt ngưỡng, ghi nhận actual và điều tra.

### 7.3. So sánh cấu trúc thay vì toàn bộ chuỗi

Với JSON/XML hoặc object, kiểm tra:

- Trường bắt buộc.
- Kiểu dữ liệu.
- Giá trị nghiệp vụ.
- Trường không được phép xuất hiện.
- Quy tắc tương thích schema.

Tránh so sánh toàn bộ chuỗi nếu thứ tự field, khoảng trắng hoặc metadata không thuộc contract. Ngược lại, không bỏ qua trường quan trọng chỉ để assertion dễ pass.

### 7.4. Kết quả bất đồng bộ

Nếu hệ thống có eventual consistency, expected result có thể quy định trạng thái đạt trong một khoảng thời gian:

- Message được xử lý trong SLA.
- Read model cập nhật trong thời hạn.
- Notification được provider chấp nhận trong khoảng xác định.

Dùng polling có timeout theo contract, ghi thời gian bắt đầu/kết thúc và correlation ID. Không dùng sleep cố định không có căn cứ hoặc chờ vô hạn.

### 7.5. Kết quả không xác định

Một số test có thể nhận trạng thái chưa kết luận:

- Dependency chưa sẵn sàng.
- Test environment không đáp ứng tiền điều kiện.
- Oracle đang chờ làm rõ.
- Hệ thống đang xử lý và chưa vượt SLA.
- Evidence bị thiếu do instrumentation hoặc quyền.

Trong các trường hợp đó, không ép kết quả thành pass/fail nếu chưa đủ cơ sở. Dùng blocked/pending theo quy trình nhóm và nêu điều kiện cần để tiếp tục.

## 8. Pass, fail, blocked và not run

Trạng thái kết quả cần phản ánh đúng điều đã được xác minh.

| Trạng thái | Khi dùng | Ví dụ |
| --- | --- | --- |
| **Pass** | Actual result đáp ứng toàn bộ expected result trong phạm vi test | Phí giao hàng tại ngưỡng đúng bằng 0 VND |
| **Fail** | Có sai lệch đã xác minh giữa expected và actual | API tính phí 30.000 VND tại ngưỡng được miễn |
| **Blocked** | Không thể thực thi/đánh giá vì tiền điều kiện hoặc dependency không sẵn sàng | QA không kết nối được sandbox provider |
| **Not run** | Test chưa được thực thi | Test nằm trong kế hoạch nhưng chưa chạy |
| **Inconclusive** | Có thực thi nhưng evidence/oracle chưa đủ để kết luận theo quy trình | Trace thiếu correlation ID, không xác định được trạng thái giao dịch |

Tên trạng thái có thể khác theo công cụ. Điều quan trọng là định nghĩa nhất quán và không gộp blocked/not run vào pass.

### 8.1. Phân biệt test fail và môi trường blocked

Ví dụ:

- API trả phí giao hàng sai khi dependency và dữ liệu đã sẵn sàng: có thể là fail.
- Không thể tạo test order vì database QA ngừng hoạt động: blocked.
- Test chưa được đưa vào pipeline: not run.
- Provider trả trạng thái pending nhưng test kết thúc trước SLA: cần chờ hoặc đánh giá inconclusive theo quy trình, không tự kết luận fail.

Nếu failure bắt nguồn từ môi trường, vẫn cần ghi evidence để xử lý môi trường; không bỏ qua hoặc âm thầm retry đến khi pass.

## 9. Bằng chứng cần có ngữ cảnh

Một evidence rời rạc thường không đủ. Người đọc cần biết nó được tạo ra trong điều kiện nào.

### 9.1. Metadata tối thiểu

- Test case ID và test run ID.
- Build/commit/artifact version.
- Environment và cấu hình liên quan.
- Ngày giờ và timezone.
- Test data hoặc định danh dữ liệu đã ẩn danh.
- Người thực hiện hoặc automation job.
- Expected result và nguồn oracle.
- Actual result và observation point.
- Correlation ID/request ID/transaction ID nếu có.
- Tệp evidence liên quan và trạng thái kết luận.

### 9.2. Ví dụ một evidence record

| Trường | Giá trị minh họa |
| --- | --- |
| Test ID | TC-SHIP-BOUNDARY-01 |
| Run ID | RUN-20261214-0042 |
| Build | checkout-service 2.8.1, commit 8f31a2c |
| Environment | QA-2 |
| Oracle | Shipping policy v4.2 |
| Input | LOCAL, STANDARD, total_after_discount=500000 |
| Expected | shipping_fee=0 VND |
| Actual | shipping_fee=30000 VND |
| Observation | Quote API response |
| Correlation ID | corr-7a21-example |
| Result | Fail |

Giá trị trong bảng chỉ minh họa. Không dùng dữ liệu nhận diện thật trong tài liệu đào tạo hoặc report chia sẻ rộng.

### 9.3. Timestamp và thứ tự sự kiện

Với lỗi bất đồng bộ, ghi:

- Timestamp bắt đầu request.
- Timestamp response.
- Timestamp event được tạo/nhận.
- Timestamp trạng thái cuối được quan sát.
- Timezone hoặc chuẩn UTC.

Nếu nhiều service có clock lệch nhau, không kết luận thứ tự chỉ từ timestamp không đồng bộ. Dùng correlation/trace và sequence metadata khi có.

## 10. Thu thập screenshot, log, request/response và dữ liệu

### 10.1. Screenshot hoặc video

Hữu ích khi lỗi liên quan:

- Layout, nội dung hoặc trạng thái hiển thị.
- Nút, form, validation message.
- Focus, responsive hoặc tương tác.
- Trình tự thao tác của người dùng.

Screenshot nên cho thấy:

- Trang/màn hình và trạng thái liên quan.
- Dữ liệu cần thiết để hiểu lỗi.
- Thời điểm hoặc test run ID nếu công cụ hỗ trợ.
- Không chứa thông tin nhạy cảm ngoài phạm vi.

Một ảnh chụp đơn lẻ có thể thiếu bước trước đó, điều kiện viewport hoặc trạng thái backend. Khi cần, đính kèm các bước và ảnh theo thứ tự.

### 10.2. Request và response

Ghi lại:

- Method, path và API version.
- Header liên quan, đã loại bỏ token/secret.
- Payload đã lọc dữ liệu nhạy cảm.
- Status code và response body.
- Correlation/request ID.
- Thời gian gửi/nhận và timeout.

Không đưa Authorization header, cookie, API key hoặc mật khẩu vào bug report.

### 10.3. Log và trace

Thu thập phần log đủ để liên kết sự kiện:

- Timestamp và timezone.
- Service/instance/version.
- Correlation ID.
- Error code và stack trace liên quan.
- Retry count hoặc trạng thái dependency.

Chỉ lấy phạm vi cần thiết. Log lớn, không lọc có thể che mất tín hiệu và làm lộ dữ liệu.

### 10.4. Database và event evidence

Khi được phép, có thể đính kèm:

- Record ID và các field liên quan.
- Trạng thái trước/sau.
- Event type, schema version và message ID.
- Outbox/consumer status.
- Transaction reference.

Ưu tiên query read-only hoặc export đã lọc. Không chụp toàn bộ bảng chứa dữ liệu cá nhân chỉ để chứng minh một field sai.

## 11. Chất lượng và tính toàn vẹn của evidence

Evidence có giá trị khi nó:

- **Relevant:** liên quan trực tiếp tới claim.
- **Authentic:** có nguồn gốc và thời điểm rõ.
- **Complete enough:** đủ ngữ cảnh để hiểu và xác minh.
- **Consistent:** không mâu thuẫn với test run/build đã ghi.
- **Reproducible:** có dữ liệu và bước để tái hiện khi cần.
- **Protected:** được lưu và chia sẻ theo chính sách.

### 11.1. Bảo toàn evidence

Với hệ thống cần audit hoặc quy trình có yêu cầu nghiêm ngặt:

- Lưu artifact gốc từ test runner khi có thể.
- Không chỉnh sửa screenshot/log gốc rồi trình bày như bản gốc.
- Nếu cần che dữ liệu nhạy cảm, tạo bản đã redacted và giữ quy trình truy vết phù hợp.
- Ghi nguồn, thời điểm thu thập và người/job tạo.
- Dùng checksum hoặc cơ chế integrity của hệ thống lưu trữ khi cần.
- Kiểm soát quyền truy cập và thời hạn lưu.

Không phải mọi test case đều cần chain-of-custody hình thức. Mức bảo toàn phải phù hợp rủi ro, yêu cầu pháp lý và chính sách tổ chức.

### 11.2. Evidence không được tạo ra sau để hợp thức hóa kết quả

Không dựng screenshot, sửa log hoặc tạo response giả rồi ghi như bằng chứng từ lần chạy thật. Nếu cần minh họa, phải ghi rõ là dữ liệu mô phỏng. Evidence thực thi và ví dụ đào tạo phải được phân biệt.

## 12. Bảo vệ dữ liệu nhạy cảm trong bằng chứng

Evidence có thể chứa:

- Tên, email, số điện thoại hoặc địa chỉ.
- Dữ liệu tài chính và giao dịch.
- Session cookie, access token và API key.
- Nội dung tài liệu nội bộ.
- Dữ liệu của tenant/khách hàng khác.

Trước khi chia sẻ:

1. Chỉ thu thập dữ liệu tối thiểu cần thiết.
2. Che hoặc thay thế thông tin nhận diện.
3. Loại bỏ secret, token, cookie và credential.
4. Kiểm tra ảnh/video có thông tin nhạy cảm ở vùng nền hoặc tab khác.
5. Giới hạn quyền truy cập vào evidence gốc.
6. Tuân thủ retention và deletion policy.

Redaction phải giữ lại thông tin cần thiết để hiểu lỗi. Ví dụ, có thể giữ định dạng và phần cuối của một ID nếu đủ cho đối chiếu, nhưng không để lộ toàn bộ dữ liệu nhận diện.

## 13. Expected và actual khác nhau: khi nào là defect?

Không phải mọi khác biệt đều là defect. Cần kiểm tra điều kiện, oracle, tolerance và môi trường.

### 13.1. Các câu hỏi triage

- Expected result có đúng requirement/version không?
- Test data có thực sự đáp ứng tiền điều kiện không?
- Actual result được lấy từ đúng build và môi trường không?
- Observation point có phản ánh trạng thái cuối hay chỉ phản hồi tức thời?
- Có tolerance hoặc eventual consistency được quy định không?
- Có dependency/môi trường ngoài bị lỗi không?
- Test script có thao tác sai hoặc assertion sai không?
- Sai lệch có tái hiện được không?

### 13.2. Phân loại sơ bộ

| Phát hiện | Khả năng | Việc cần xác minh |
| --- | --- | --- |
| Actual vi phạm requirement có hiệu lực | Product defect | Tái hiện, impact và evidence |
| Expected lấy từ requirement cũ | Test basis outdated | Xác nhận version và owner |
| Input không đáp ứng precondition | Test data/setup issue | Kiểm tra fixture và dữ liệu |
| Dependency không sẵn sàng | Environment/dependency issue | Health, log, network, credential |
| Assertion so sánh sai field | Test automation defect | Review script và oracle |
| Actual nằm trong tolerance | Không phải defect theo tiêu chí | Xác minh ngưỡng và phép đo |
| Trạng thái chưa hoàn tất nhưng còn trong SLA | Pending/async behavior | Chờ theo contract và quan sát tiếp |

### 13.3. Không sửa expected chỉ để test pass

Khi test fail:

- Không đổi expected result nếu chưa có quyết định thay đổi yêu cầu.
- Không xóa evidence hoặc bỏ assertion để làm pipeline xanh.
- Không gắn nhãn “flaky” khi chưa điều tra nguyên nhân.
- Không đổ lỗi môi trường nếu chưa có bằng chứng.

Nếu requirement thay đổi hợp lệ, cập nhật test basis/version, expected result và traceability theo quy trình.

## 14. Ví dụ end-to-end: báo cáo sai lệch phí giao hàng

### 14.1. Test basis

Chính sách giả định: đơn nội địa, giao tiêu chuẩn được miễn phí khi tổng sau giảm giá từ 500.000 VND trở lên.

### 14.2. Thiết kế test

| Trường | Nội dung |
| --- | --- |
| Test ID | TC-SHIP-BOUNDARY-01 |
| Mục tiêu | Kiểm tra ngưỡng miễn phí |
| Precondition | Đơn nội địa, giao tiêu chuẩn, chính sách v4.2 |
| Input | Tổng sau giảm giá 500.000 VND |
| Action | Gọi API tính phí |
| Oracle | Shipping policy v4.2 |
| Expected | shipping fee = 0 VND |
| Observation | Response quote và read-back của đơn nếu claim yêu cầu |

### 14.3. Actual result

API trả HTTP 200 và response có shipping fee 30.000 VND. Build và environment được ghi lại; request có correlation ID.

### 14.4. Evidence

- Request đã redacted.
- Response body.
- Test run ID và build.
- Environment ID.
- Policy version.
- Correlation ID và log liên quan.

### 14.5. Kết luận

Nếu precondition đúng và oracle còn hiệu lực, kết quả là fail: actual fee khác expected fee. Có thể nghi ngờ điều kiện biên trong implementation, nhưng chưa kết luận nguyên nhân trước khi điều tra.

### 14.6. Bug report rút gọn

**Tiêu đề:** Đơn giao tiêu chuẩn trong nước bị tính phí tại đúng ngưỡng miễn phí.

**Môi trường:** QA-2, checkout-service 2.8.1.

**Bước tái hiện:**

1. Tạo đơn giao tiêu chuẩn trong nước.
2. Áp dụng giảm giá để tổng sau giảm giá bằng 500.000 VND.
3. Gọi chức năng tính phí giao hàng.

**Expected:** Phí giao hàng bằng 0 VND theo chính sách v4.2.

**Actual:** API trả phí giao hàng 30.000 VND.

**Evidence:** Request/response đã redacted, test run ID, correlation ID và policy version đính kèm.

**Phạm vi xác minh:** Sai lệch được quan sát ở quote response; cần kiểm tra thêm phí lưu trên đơn và các phương thức giao khác nếu thuộc phạm vi impact analysis.

## 15. Viết kết quả kiểm thử rõ ràng

Một test result record nên có:

| Trường | Nội dung cần ghi |
| --- | --- |
| Test ID | Định danh ca kiểm thử |
| Requirement/Risk ID | Căn cứ hoặc rủi ro được kiểm tra |
| Build/Environment | Phiên bản và môi trường |
| Preconditions | Trạng thái ban đầu |
| Test data | Input và định danh dữ liệu |
| Steps | Hành động đã thực hiện |
| Expected | Kết quả mong đợi và nguồn oracle |
| Actual | Kết quả thực tế quan sát được |
| Evidence | File, log, trace, response hoặc ảnh |
| Status | Pass/Fail/Blocked/Not run/Inconclusive |
| Notes | Giới hạn, giả thuyết và bước tiếp theo |

### 15.1. Phân biệt actual với root cause

Trong report:

- Actual: “Response trả 30.000 VND tại tổng sau giảm giá 500.000 VND.”
- Giả thuyết: “Có thể điều kiện dùng toán tử lớn hơn thay vì lớn hơn hoặc bằng.”
- Root cause: chỉ ghi sau khi code/trace/điều tra xác nhận.

Phân biệt ba lớp giúp developer không bị dẫn dắt vào một nguyên nhân chưa được chứng minh.

### 15.2. Evidence liên kết với test run

Đặt tên file và liên kết có quy ước:

- RUN-0042-TC-SHIP-BOUNDARY-01-request.json
- RUN-0042-TC-SHIP-BOUNDARY-01-response.json
- RUN-0042-TC-SHIP-BOUNDARY-01-screen.png
- RUN-0042-TC-SHIP-BOUNDARY-01-trace.txt

Tên file chỉ là ví dụ. Không đưa secret hoặc dữ liệu nhạy cảm vào tên file.

## 16. Lỗi thường gặp khi ghi expected, actual và evidence

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Expected viết “hoạt động đúng” | Không có tiêu chí pass/fail | Viết giá trị/hành vi cụ thể theo oracle |
| Expected lấy từ actual hiện tại | Cùng defect có thể được chấp nhận | Dùng nguồn độc lập có version |
| Actual chỉ ghi “không chạy” | Không biết đã thao tác gì và hệ thống phản hồi ra sao | Ghi bước, input, response và trạng thái |
| Chỉ đính kèm screenshot | Thiếu build, dữ liệu, API và backend state | Bổ sung metadata và evidence theo claim |
| Log không có correlation ID | Khó nối sự kiện giữa service | Ghi request/run ID phù hợp |
| So sánh timestamp tuyệt đối không có tolerance | False failure do độ chính xác/clock | Dùng tolerance theo contract |
| Kết luận defect từ response tức thời | Bỏ qua eventual consistency | Quan sát trạng thái cuối trong SLA |
| Mock được gọi nên báo provider thành công | Diễn giải quá phạm vi | Phân biệt mock interaction với provider evidence |
| Đưa token/PII vào bug report | Rủi ro bảo mật và riêng tư | Redact và giới hạn quyền |
| Ghi giả thuyết như root cause | Điều tra sai hướng | Tách observation, hypothesis và confirmed cause |
| Sửa expected để test pass | Mất kiểm soát test basis | Chỉ cập nhật khi requirement được thay đổi hợp lệ |

## 17. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Tìm expected result có căn cứ

Một test case ghi expected: “Trang hiển thị nhanh”. Requirement không có ngưỡng latency.

**Câu hỏi:** Có thể tự đặt ngưỡng 2 giây để viết assertion không?

**Đáp án gợi ý:** Không tự khẳng định đó là yêu cầu. Cần hỏi owner/architect hoặc tiêu chuẩn hiệu năng để xác định workload, percentile, môi trường và ngưỡng. Trước khi có oracle, ghi nhận là yêu cầu cần làm rõ.

### Bài tập 2 — Phân biệt observation và hypothesis

API trả HTTP 500. Tester ghi “database bị hỏng”.

**Câu hỏi:** Cách ghi actual result tốt hơn?

**Đáp án gợi ý:** Ghi HTTP 500, error code/body, request ID, timestamp, build, environment và log/trace liên quan. “Database bị hỏng” chỉ là giả thuyết cho tới khi có evidence xác nhận.

### Bài tập 3 — Chọn evidence

Claim: đơn đã được lưu sau khi API trả HTTP 201.

**Câu hỏi:** Screenshot response có đủ không?

**Đáp án gợi ý:** Chưa. Cần read-back qua API/repository hoặc điểm quan sát persistence phù hợp, với order ID và trạng thái. Screenshot có thể hỗ trợ UI nhưng không chứng minh DB commit.

### Bài tập 4 — Event bất đồng bộ

API trả thành công và outbox có event, nhưng consumer chưa xử lý.

**Câu hỏi:** Có thể báo email đã gửi không?

**Đáp án gợi ý:** Không. Evidence mới chứng minh event được ghi vào outbox. Cần quan sát broker, consumer, provider acceptance hoặc inbox tùy claim.

### Bài tập 5 — Sai số đo

Expected latency tối đa 800 ms, actual đo được 810 ms. Test chạy một lần trên máy chia sẻ.

**Câu hỏi:** Có đủ căn cứ báo defect hiệu năng không?

**Đáp án gợi ý:** Chưa đủ. Cần kiểm tra workload, percentile, môi trường, cấu hình, warm-up, số mẫu và độ nhiễu. Không tự nới ngưỡng; thực hiện phép đo theo phương pháp đã duyệt.

### Bài tập 6 — Test blocked hay fail

Test thanh toán không thể chạy vì sandbox provider ngừng hoạt động trước khi gửi request.

**Câu hỏi:** Nên ghi trạng thái nào?

**Đáp án gợi ý:** Blocked nếu dependency không sẵn sàng làm test không thể thực thi. Ghi evidence về health/timeout và thời điểm. Không báo product fail nếu chưa quan sát hành vi sản phẩm.

### Bài tập 7 — Evidence nhạy cảm

Screenshot bug chứa email khách hàng và access token.

**Câu hỏi:** Cần xử lý thế nào trước khi chia sẻ?

**Đáp án gợi ý:** Không chia sẻ nguyên bản rộng rãi. Tạo bản redacted, loại bỏ token và PII, chỉ giữ thông tin cần thiết, giới hạn quyền vào evidence gốc theo chính sách.

### Bài tập 8 — Tách actual và root cause

Actual: phí giao hàng tại ngưỡng 500.000 VND là 30.000. Tester nghi ngờ code dùng điều kiện lớn hơn.

**Câu hỏi:** Viết thế nào để không khẳng định quá mức?

**Đáp án gợi ý:** Ghi actual là phí 30.000 VND; ghi hypothesis là có thể có sai lệch ở điều kiện biên; chỉ xác nhận root cause sau khi kiểm tra implementation hoặc trace phù hợp.

## 18. Checklist trước khi kết luận test

### Expected result

- [ ] Expected dựa trên requirement/contract/policy có hiệu lực.
- [ ] Oracle có ID/version/owner hoặc nguồn rõ ràng.
- [ ] Tiền điều kiện, dữ liệu, đơn vị và biên được xác định.
- [ ] Tolerance và SLA được nêu nếu áp dụng.

### Actual result

- [ ] Actual được ghi từ điểm quan sát phù hợp.
- [ ] Có response/state/side effect cần thiết.
- [ ] Phân biệt quan sát, giả thuyết và root cause.
- [ ] Bối cảnh thực thi được ghi đủ để tái hiện.

### Evidence

- [ ] Evidence liên kết với test ID và run ID.
- [ ] Build, environment, thời điểm và correlation ID được ghi.
- [ ] Evidence đủ để kiểm tra claim, không chỉ để minh họa.
- [ ] Dữ liệu nhạy cảm và secret đã được loại bỏ/che theo chính sách.
- [ ] Nguồn gốc và tính toàn vẹn được giữ phù hợp với rủi ro.

### Kết luận

- [ ] Pass/fail/blocked/not run/inconclusive dùng đúng định nghĩa.
- [ ] Sai lệch đã được đối chiếu với oracle và tolerance.
- [ ] Không suy diễn vượt quá observation point.
- [ ] Giới hạn và bước điều tra tiếp theo được ghi rõ.

---

## Ghi nhớ

Kết quả mong đợi phải dựa trên oracle có thẩm quyền; kết quả thực tế phải là dữ kiện được quan sát trong điều kiện thực thi cụ thể; evidence phải đủ ngữ cảnh để người khác xác minh và tái hiện. Hãy liên kết test basis, expected, actual và observation point; đối chiếu đúng contract, tolerance và SLA; phân biệt pass, fail, blocked và not run. Thu thập request/response, state, event, screenshot, log và trace theo claim, đồng thời bảo vệ secret và dữ liệu nhạy cảm. Khi có sai lệch, tách observation khỏi hypothesis và root cause; không sửa expected chỉ để test pass. **Một kết luận kiểm thử đáng tin không chỉ nói đúng hay sai, mà còn chỉ ra căn cứ, điều đã quan sát và bằng chứng hỗ trợ kết luận đó.**
