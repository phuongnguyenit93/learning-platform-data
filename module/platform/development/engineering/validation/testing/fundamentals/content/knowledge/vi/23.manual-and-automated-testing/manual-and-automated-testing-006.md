# Khả năng tái sử dụng dữ liệu, môi trường và bằng chứng

## Mục tiêu học tập

Một test case có thể được thực hiện thủ công bởi kiểm thử viên, chạy tự động trong pipeline hoặc được dùng lại trong nhiều vòng kiểm thử. Nếu mỗi cách thực hiện tự tạo dữ liệu, cấu hình môi trường và lưu bằng chứng theo một định dạng riêng, nhóm sẽ khó so sánh kết quả, khó chuyển test thủ công thành tự động và khó tái hiện lỗi. Ngược lại, nếu chia sẻ mọi thứ một cách máy móc, dữ liệu mutable có thể làm các lần chạy ảnh hưởng lẫn nhau, môi trường có thể không còn phù hợp và bằng chứng có thể mất ngữ cảnh.

Tái sử dụng có ích khi tài sản kiểm thử giữ được ý nghĩa, nguồn gốc, tính tương thích và khả năng tái lập. Bài học này trình bày cách thiết kế dữ liệu, môi trường và bằng chứng để dùng được giữa kiểm thử thủ công và tự động mà vẫn kiểm soát trạng thái và rủi ro.

Sau bài học, người học có thể:

- Giải thích dữ liệu, môi trường và bằng chứng nào có thể tái sử dụng giữa nhiều test và nhiều phương thức thực hiện.
- Phân biệt tái sử dụng tài sản với chia sẻ trạng thái mutable.
- Thiết kế dữ liệu kiểm thử có định danh, tham số, phiên bản và nguồn gốc rõ ràng.
- Tạo hồ sơ môi trường và cấu hình có thể tái lập trên nhiều máy hoặc pipeline.
- Chuẩn hóa bằng chứng để người thực hiện thủ công và automation có thể đọc, đối chiếu và truy vết.
- Chuyển một test case thủ công thành tự động mà vẫn giữ mục tiêu, dữ liệu và oracle.
- Bảo vệ dữ liệu nhạy cảm, tránh artifact lỗi thời và xác định giới hạn khi tái sử dụng.
- Đánh giá chất lượng tài sản dùng chung theo tính đúng, khả năng di chuyển, cô lập và chi phí bảo trì.

## 1. Tái sử dụng trong kiểm thử nghĩa là gì?

**Tái sử dụng tài sản kiểm thử (test asset reuse)** là sử dụng lại một tài sản đã được định nghĩa và xác minh trong nhiều lần kiểm thử hoặc nhiều cách thực hiện, mà vẫn giữ được ý nghĩa của mục tiêu kiểm thử. Tài sản có thể là dữ liệu, fixture, cấu hình môi trường, kịch bản, oracle, mẫu báo cáo hoặc bằng chứng.

Ví dụ, một quy tắc tính phí giao hàng có thể được kiểm tra thủ công và tự động với cùng tập dữ liệu đại diện:

- Đơn có giá trị ngay dưới ngưỡng miễn phí.
- Đơn có giá trị đúng ngưỡng.
- Đơn có giá trị ngay trên ngưỡng.

Kiểm thử viên thủ công có thể nhập các giá trị vào giao diện; automation có thể gửi cùng các giá trị qua API. Nếu cả hai dùng cùng định nghĩa dữ liệu, cùng expected result và cùng yêu cầu liên quan, nhóm có thể so sánh kết quả và giảm nguy cơ hai cách kiểm thử đang kiểm tra hai quy tắc khác nhau.

Tuy nhiên, dùng cùng một tên fixture không bảo đảm trạng thái thực tế giống nhau. Một lần chạy có thể đã tiêu thụ mã giảm giá hoặc thay đổi tồn kho. Vì vậy, tài sản nên được tái sử dụng theo cách có kiểm soát: dùng lại định nghĩa, tạo trạng thái riêng cho mỗi lần chạy hoặc reset về trạng thái chuẩn.

### 1.1. Ba nhóm tài sản có thể tái sử dụng

| Tài sản | Ví dụ | Giá trị khi dùng lại |
| --- | --- | --- |
| Dữ liệu kiểm thử | Dataset, fixture, tài khoản giả lập, payload | Cùng điều kiện đầu vào và phân vùng |
| Môi trường kiểm thử | Environment profile, container, feature flag, endpoint | Cùng cấu hình và điều kiện thực thi |
| Bằng chứng kiểm thử | Expected result, log, screenshot, trace, report schema | Có thể đối chiếu, truy vết và đánh giá nhất quán |

Ba nhóm liên quan nhưng có vòng đời khác nhau. Dataset có thể tồn tại lâu trong repository; môi trường tạm có thể được tạo cho mỗi pipeline; bằng chứng của một lần chạy phải gắn với execution ID và không được ghi đè bởi lần chạy sau.

### 1.2. Tái sử dụng định nghĩa và tái sử dụng trạng thái

Phân biệt hai hình thức:

- **Tái sử dụng định nghĩa:** dùng lại schema, template, dataset logic, environment profile hoặc expected result.
- **Tái sử dụng trạng thái:** nhiều test cùng thao tác trên một tài khoản, đơn hàng, database hoặc queue.

Tái sử dụng định nghĩa thường có lợi. Tái sử dụng trạng thái mutable cần được đánh giá cẩn thận vì có thể gây phụ thuộc thứ tự, race condition hoặc kết quả không tái lập.

## 2. Bắt đầu từ mục tiêu và hợp đồng kiểm thử

Muốn tái sử dụng, trước hết cần biết tài sản đang phục vụ mục tiêu nào. Một tập dữ liệu không nên chỉ được đặt tên là common-data; cần nêu nó đại diện cho quy tắc hoặc rủi ro nào.

### 2.1. Liên kết với yêu cầu và điều kiện kiểm thử

Mỗi tài sản quan trọng nên liên kết đến:

- Requirement hoặc tiêu chí chấp nhận.
- Test condition hoặc rủi ro.
- Test case hoặc test suite sử dụng.
- Các biến thể dữ liệu và expected result.
- Môi trường hoặc cấu hình tương thích.

Ví dụ dataset shipping-threshold-v2 có thể liên kết đến yêu cầu miễn phí giao hàng từ 500.000 VND và chứa các trường hợp 499.999, 500.000, 500.001. Khi ngưỡng thay đổi, nhóm biết dataset nào cần review.

### 2.2. Không để quy tắc bị sao chép nhiều nơi

Nếu expected result được viết riêng trong test thủ công, script automation, bảng tính và tài liệu báo cáo, các bản có thể lệch nhau. Nên có một nguồn định nghĩa được quản lý, sau đó các cách thực hiện tham chiếu đến cùng quy tắc.

Điều này không có nghĩa mọi công cụ phải đọc trực tiếp cùng một file. Có thể có bước chuyển đổi sang định dạng phù hợp, nhưng cần biết nguồn nào là chuẩn, phiên bản nào đã được tạo và cách phát hiện bản chuyển đổi lỗi thời.

### 2.3. Giữ oracle độc lập

Expected result phải dựa trên yêu cầu, công thức hoặc quy tắc đã xác nhận. Không tạo expected result bằng cách gọi lại chính chức năng đang kiểm thử. Nếu cả test thủ công và automation cùng lấy kết quả từ một nguồn tính sai, hai cách kiểm thử có thể đồng ý với nhau nhưng vẫn sai.

## 3. Thiết kế dữ liệu dùng lại giữa thủ công và tự động

Dữ liệu dùng lại cần vừa dễ hiểu với người thực hiện thủ công vừa có cấu trúc ổn định cho automation.

### 3.1. Dataset có schema rõ ràng

Mỗi dataset nên xác định:

- Dataset ID và phiên bản.
- Mục đích hoặc yêu cầu liên quan.
- Các trường, kiểu dữ liệu và đơn vị.
- Tiền điều kiện hoặc quan hệ giữa các trường.
- Expected result hoặc mã oracle.
- Nhãn phân vùng, biên và mức rủi ro.
- Cách tạo, reset và dọn dữ liệu.
- Môi trường hoặc schema tương thích.

Không nên để ý nghĩa của một cột chỉ nằm trong trí nhớ của người tạo. Ví dụ amount phải nêu rõ đơn vị, tiền tệ và đây là giá trị trước hay sau giảm giá.

### 3.2. Ví dụ dataset tham số

~~~csv
case_id,cart_total_vnd,shipping_fee_expected_vnd,partition
SHIP-LOW,499999,30000,below-threshold
SHIP-AT,500000,0,at-threshold
SHIP-HIGH,500001,0,above-threshold
~~~

Kiểm thử viên có thể đọc bảng để nhập dữ liệu vào giao diện. Automation có thể nạp từng dòng làm tham số. case_id giữ liên kết giữa test result và trường hợp dữ liệu cụ thể.

Dataset chỉ hợp lệ khi chính sách thực tế xác nhận ngưỡng, đơn vị và cách tính. Nếu có giảm giá, thuế hoặc vùng giao khác ảnh hưởng kết quả, phải mô tả rõ điều kiện được giữ cố định.

### 3.3. Tách dữ liệu logic khỏi ID môi trường

Một dataset dùng chung không nên phụ thuộc cứng vào ID của một tài khoản chỉ tồn tại ở staging A. Thay vào đó, mô tả vai trò hoặc trạng thái cần có:

- Khách hàng đang hoạt động.
- Có quyền đặt hàng.
- Có giỏ hàng đủ điều kiện.
- Sản phẩm còn tồn kho.

Mỗi môi trường có thể ánh xạ các vai trò logic này sang tài khoản hoặc fixture ID riêng. Việc ánh xạ phải có thể kiểm tra và không làm thay đổi ý nghĩa test.

### 3.4. Dữ liệu độc lập và dữ liệu có trạng thái

Phân loại dữ liệu:

- **Bất biến hoặc chỉ đọc:** danh mục tham chiếu, bảng mã cố định, cấu hình chuẩn.
- **Có thể tạo mới:** tài khoản, đơn hàng, giỏ hàng, tệp import.
- **Mutable hoặc tiêu thụ được:** tồn kho, quota, số dư, mã giới hạn lượt, token dùng một lần.

Tài sản bất biến có thể được chia sẻ rộng hơn. Dữ liệu mutable thường cần namespace, fixture riêng hoặc reset cho từng execution.

### 3.5. Tham số hóa thay vì nhân bản

Nếu nhiều ca cùng kiểm tra một quy tắc nhưng khác dữ liệu, dùng template với tham số có thể giảm lặp. Mỗi dòng dữ liệu vẫn cần kết quả riêng để biết biến thể nào thất bại.

Không gộp những trường hợp có mục tiêu, tiền điều kiện hoặc expected result khác nhau chỉ để giảm số test ID. Mục tiêu là tái sử dụng phần chung mà vẫn giữ khả năng truy vết từng rủi ro.

## 4. Tạo và quản lý dữ liệu cho từng lần chạy

Một dataset dùng lại không nhất thiết là một bản ghi dùng chung. Có thể giữ định nghĩa chung rồi tạo dữ liệu riêng cho mỗi lần chạy.

### 4.1. Fixture theo execution

Quy trình:

1. Đọc dataset và xác định phiên bản.
2. Tạo namespace theo execution ID.
3. Tạo bản ghi theo vai trò logic.
4. Ghi lại ID thực tế được tạo.
5. Xác minh tiền điều kiện.
6. Chạy test thủ công hoặc tự động.
7. Thu bằng chứng và liên kết với execution ID.
8. Dọn dữ liệu theo namespace hoặc giữ theo chính sách điều tra.

Cùng một dataset có thể được dùng ở nhiều môi trường nhưng tạo ra ID khác nhau. Điều quan trọng là dữ liệu thực tế đáp ứng cùng điều kiện logic.

### 4.2. Reset dữ liệu

Reset phù hợp khi cần đưa tài nguyên về trạng thái chuẩn:

- Khôi phục số dư.
- Đưa tồn kho về giá trị xác định.
- Đặt mã giảm giá về trạng thái còn lượt.
- Xóa hoặc đóng đơn hàng thử nghiệm.
- Khôi phục feature flag hoặc cấu hình.

Reset phải có phạm vi rõ và chỉ tác động dữ liệu được cấp cho test. Không reset toàn bộ môi trường nếu nhiều nhóm đang dùng chung mà không có điều phối.

### 4.3. Tránh phụ thuộc thứ tự

Nếu test A tiêu thụ quota rồi test B dùng lại cùng mã, kết quả B phụ thuộc việc A chạy trước hay sau. Có thể giải quyết bằng:

- Cấp mã riêng cho từng test.
- Tạo fixture mới theo execution.
- Reset quota trước mỗi lần chạy.
- Chạy tuần tự khi tài nguyên không thể cô lập.

Đừng coi thứ tự chạy trong máy cá nhân là hợp đồng của suite. Pipeline có thể chạy song song hoặc chọn test theo thứ tự khác.

### 4.4. Dữ liệu cho kiểm thử thủ công

Người thực hiện thủ công cần hướng dẫn dễ thao tác:

- Tài khoản hoặc vai trò cần dùng.
- Cách tạo dữ liệu hoặc fixture ID.
- Giá trị cần nhập.
- Trạng thái cần xác minh trước khi bắt đầu.
- Cách reset sau test.
- Các giá trị nhạy cảm không được chia sẻ.

Tránh yêu cầu kiểm thử viên tự tạo dữ liệu theo trí nhớ. Một hướng dẫn ngắn có ID dataset và trạng thái mong đợi giúp lần chạy khác có thể tái lập.

## 5. Tái sử dụng hồ sơ môi trường

Môi trường kiểm thử cần có cấu hình được mô tả rõ để cùng một test có thể chạy trên máy phát triển, môi trường tích hợp hoặc pipeline.

### 5.1. Environment profile

Một hồ sơ môi trường có thể gồm:

- Environment ID và mục đích.
- Base URL hoặc service endpoint.
- Phiên bản ứng dụng và schema.
- Feature flag và cấu hình nghiệp vụ.
- Locale, timezone và đơn vị.
- Cách xác thực và vai trò test.
- Dịch vụ thật, sandbox, stub hoặc mock.
- Tài nguyên và giới hạn.
- Cách tạo dữ liệu và cleanup.

Không đưa password, token hoặc secret trực tiếp vào profile. Profile chỉ tham chiếu đến secret store hoặc biến môi trường an toàn.

### 5.2. Cấu hình theo mã

Quản lý cấu hình bằng mã hoặc file có version giúp:

- Review thay đổi.
- So sánh giữa môi trường.
- Tái tạo cấu hình.
- Phát hiện drift.
- Tự động dựng môi trường tạm.

Ví dụ cấu hình không chứa bí mật:

~~~yaml
profile: staging-orders
application:
  baseUrl: https://staging.example.test
  build: 4.8.2
  schemaVersion: 2026.11.3
settings:
  locale: vi-VN
  timezone: Asia/Ho_Chi_Minh
  currency: VND
dependencies:
  payment: sandbox
  email: test-sink
  inventory: staging-service
data:
  fixtureVersion: orders-v3
  namespacePerRun: true
~~~

Đây là cấu trúc minh họa. URL, build, schema và phụ thuộc thực tế phải lấy từ cấu hình được quản lý của dự án. Tên profile không chứng minh cấu hình đã được áp dụng; cần xác minh giá trị thực tế lúc chạy.

### 5.3. Cùng profile, khác endpoint

Có thể tái sử dụng một profile logic cho nhiều môi trường bằng cách thay endpoint và secret binding. Ví dụ orders-integration và orders-staging cùng dùng locale, currency và feature flag nhưng trỏ đến endpoint khác.

Không nên chỉ đổi base URL nếu schema, quyền hoặc dịch vụ phụ thuộc khác nhau. Mọi khác biệt ảnh hưởng kết quả cần được mô tả và xác minh.

### 5.4. Môi trường tạm thời

Ephemeral environment được tạo cho một nhánh, pull request hoặc pipeline rồi hủy sau khi hoàn tất. Cách này giúp cô lập, giảm drift và cho phép chạy song song. Cần quản lý:

- Thời gian tạo và sẵn sàng.
- Phiên bản image và schema.
- Dữ liệu seed.
- Endpoint và credential tạm.
- Artifact cần giữ khi failure.
- Cleanup kể cả khi pipeline bị hủy.

## 6. Chuyển đổi giữa môi trường thủ công và tự động

Kiểm thử thủ công và tự động có thể dùng chung profile logic nhưng có nhu cầu thao tác khác nhau.

### 6.1. Những phần nên dùng chung

- Dataset ID, schema và expected result.
- Requirement/test condition.
- Vai trò người dùng và quyền cần có.
- Feature flag, locale và timezone.
- Quy tắc tạo/reset dữ liệu.
- Tiêu chí PASS/FAIL và mã trạng thái.
- Cấu trúc bằng chứng và metadata lần chạy.

### 6.2. Những phần cần thích ứng

- Cách đăng nhập hoặc cấp token.
- Cách mở giao diện so với gọi API.
- Cách chờ trạng thái bất đồng bộ.
- Cách chụp screenshot hoặc thu log.
- Cách dọn dữ liệu sau thao tác.
- Cách nhập tham số vào công cụ hoặc framework.

Không ép người kiểm thử thủ công dùng cú pháp automation, cũng không buộc script phải diễn giải hướng dẫn tự nhiên. Hai phương thức nên chia sẻ ý nghĩa và hợp đồng, sau đó có adapter phù hợp.

### 6.3. Ví dụ cùng test condition

Yêu cầu: mã giảm giá hợp lệ được áp dụng khi đơn đạt ngưỡng 500.000 VND.

| Thành phần | Thủ công | Tự động |
| --- | --- | --- |
| Dataset | Chọn dòng SHIP-AT | Nạp tham số SHIP-AT |
| Setup | Đăng nhập, tạo giỏ hàng qua giao diện hoặc fixture | Gọi fixture API hoặc seed |
| Act | Nhập mã và chọn Áp dụng | Gửi request apply coupon |
| Assert | Quan sát mức giảm và tổng tiền | Kiểm tra response và trạng thái lưu |
| Evidence | Screenshot, ID giỏ hàng, ghi chú | Request/response, log, assertion |
| Cleanup | Xóa giỏ hàng theo hướng dẫn | Cleanup theo namespace |

Hai cách có thể kiểm tra các lớp khác nhau. Giao diện thủ công có thể phát hiện vấn đề hiển thị; API automation có thể kiểm tra hợp đồng và dữ liệu lưu. Cần nói rõ phạm vi thay vì coi chúng hoàn toàn tương đương.

## 7. Chuẩn hóa bằng chứng để có thể đối chiếu

Bằng chứng chỉ có giá trị khi biết nó đến từ đâu, dùng điều kiện nào và hỗ trợ kết luận nào.

### 7.1. Metadata tối thiểu

Mỗi execution nên có:

- Execution ID.
- Test ID và dataset ID/version.
- Environment profile/version.
- Build hoặc commit.
- Thời điểm và timezone.
- Người hoặc automation runner thực hiện.
- Actual result và trạng thái.
- Expected result hoặc oracle reference.
- Artifact reference: log, screenshot, trace, request/response.
- Defect ID nếu có.

Metadata giúp đối chiếu kết quả thủ công và tự động mà không nhầm lẫn giữa hai lần chạy.

### 7.2. Evidence theo loại test

| Bằng chứng | Thủ công | Tự động |
| --- | --- | --- |
| Đầu vào | Ghi dataset ID và giá trị đã nhập | Lưu tham số hoặc request |
| Actual result | Ghi quan sát, screenshot | Assertion output, response |
| Trạng thái | Ghi trạng thái trước/sau | Query hoặc API readback |
| Môi trường | Chọn profile và ghi build | Runner lưu profile/build |
| Thời gian | Timestamp và timezone | Timestamp tự động |
| Lỗi | Mô tả, bước tái hiện, ảnh | Stack trace, log, trace |

Không yêu cầu screenshot cho mọi test. Chọn bằng chứng phù hợp với hành vi cần xác minh. Screenshot không thay thế dữ liệu có cấu trúc nếu cần đối chiếu số tiền, trạng thái hoặc request.

### 7.3. Không ghi đè bằng chứng

Mỗi execution cần thư mục hoặc ID artifact riêng. Không lưu mọi kết quả vào latest.log nếu pipeline song song có thể ghi đè. Có thể dùng cấu trúc:

~~~text
artifacts/
  RUN-2026-12-14-001/
    manifest.json
    input.json
    actual-response.json
    application.log
    trace-link.txt
    screenshot.png
  RUN-2026-12-14-002/
    manifest.json
    input.json
    actual-response.json
    application.log
~~~

Ví dụ này minh họa cách tổ chức. Artifact thật cần tuân thủ chính sách lưu trữ và quyền truy cập.

### 7.4. Liên kết bằng chứng với kết luận

Mỗi kết luận FAIL nên trỏ đến actual result và expected result cụ thể. Mỗi kết luận PASS nên xác định điều kiện và phạm vi đã kiểm tra. Nếu bằng chứng thiếu hoặc môi trường bị chặn, dùng BLOCKED hoặc ghi giới hạn thay vì suy đoán.

## 8. Tái sử dụng bằng chứng và dữ liệu khi chuyển test thủ công thành tự động

Chuyển test thủ công thành automation không chỉ là chuyển các bước click thành script. Cần bảo toàn mục tiêu, dữ liệu, oracle và bằng chứng.

### 8.1. Quy trình chuyển đổi

1. Chọn test thủ công có mục tiêu và expected result rõ.
2. Xác định dữ liệu, trạng thái và môi trường cần thiết.
3. Chuẩn hóa dataset và fixture.
4. Xác định hành động nào có thể tự động hóa.
5. Chọn điểm quan sát tương đương hoặc tốt hơn.
6. Viết automation và liên kết cùng Test ID hoặc ID biến thể.
7. Chạy cả hai cách trên cùng điều kiện logic.
8. So sánh actual result và bằng chứng.
9. Ghi rõ phần chỉ thủ công hoặc chỉ tự động có thể kiểm tra.

### 8.2. Giữ nguyên oracle

Nếu test thủ công mong đợi tổng tiền 540.000 VND, automation phải dùng cùng quy tắc tính độc lập. Không để script tự lấy actual result từ UI rồi coi đó là expected result.

### 8.3. Không bắt buộc từng bước phải giống nhau

Người kiểm thử có thể quan sát một thông báo trên UI, trong khi automation kiểm tra response API và trạng thái database. Hai điểm quan sát khác nhau có thể bổ sung bằng chứng, nhưng cần xác định chúng đang chứng minh thuộc tính nào.

Nếu mục tiêu là khả năng sử dụng, API test không thay thế được quan sát tương tác người dùng. Nếu mục tiêu là tính toàn vẹn dữ liệu, screenshot có thể chưa đủ.

## 9. Versioning và tương thích tài sản dùng lại

Dataset, environment profile và evidence schema thay đổi theo thời gian. Không có versioning, một test có thể âm thầm chạy với dữ liệu hoặc cấu hình khác.

### 9.1. Version dataset

Tăng phiên bản khi thay đổi:

- Cấu trúc trường hoặc kiểu dữ liệu.
- Ý nghĩa giá trị.
- Tiền điều kiện.
- Expected result.
- Quy tắc tạo hoặc reset.

Thay đổi nhãn hoặc mô tả không ảnh hưởng ngữ nghĩa có thể không cần đổi major version, tùy quy ước nhóm. Điều quan trọng là biết execution đã dùng phiên bản nào.

### 9.2. Version môi trường

Ghi build, schema, image, cấu hình và dependency version. Environment profile có thể có version riêng, nhưng execution vẫn cần lưu phiên bản thực tế đã triển khai.

### 9.3. Version evidence schema

Nếu mẫu báo cáo thay đổi, giữ khả năng đọc artifact cũ hoặc có bước chuyển đổi. Không đổi tên trường khiến dữ liệu lịch sử không còn truy vấn được mà không có migration.

### 9.4. Tương thích ngược

Khi dataset mới bổ sung trường, automation cũ có thể không hiểu. Có thể:

- Giữ trường mới optional trong một khoảng thời gian.
- Tạo version mới và khai báo test runner tương thích.
- Cập nhật adapter hoặc validator.
- Từ chối chạy rõ ràng khi không tương thích.

Tránh bỏ qua trường không hiểu một cách âm thầm nếu nó có thể ảnh hưởng expected result.

## 10. Khả năng di chuyển giữa máy và pipeline

Một tài sản dùng lại cần tránh phụ thuộc ngầm vào máy của một cá nhân.

### 10.1. Tránh cấu hình cục bộ

Không hardcode:

- Đường dẫn thư mục cá nhân.
- Port cố định có thể xung đột.
- Username hoặc password.
- Endpoint chỉ tồn tại trên một máy.
- Múi giờ mặc định của máy.
- File dữ liệu không được quản lý trong repository.

Dùng biến môi trường, profile và secret binding được quản lý. Ghi rõ giá trị nào cần cung cấp và cách xác minh.

### 10.2. Chuẩn hóa runtime

Ghi phiên bản runtime, dependency và trình duyệt nếu cần. Container hoặc toolchain có version giúp giảm sai khác giữa máy phát triển và CI.

### 10.3. Đường dẫn và encoding

Dataset nên dùng encoding xác định, thường là UTF-8, và đường dẫn tương đối theo workspace hoặc artifact root. Kiểm tra ký tự Unicode, newline và dấu phân cách khi dữ liệu được dùng trên nhiều hệ điều hành.

### 10.4. Khả năng chạy lại

Một run nên có thể được tái tạo bằng manifest chứa:

- Dataset ID/version.
- Environment profile/version.
- Build và test code version.
- Tham số.
- Random seed nếu có.
- Clock/timezone nếu có.
- Tài khoản hoặc fixture reference an toàn.

Không cần lưu mọi biến môi trường; chỉ lưu các biến có ảnh hưởng đến hành vi và không chứa bí mật.

## 11. Bảo mật và quyền sử dụng tài sản

Tài sản dùng lại thường được nhiều người hoặc pipeline truy cập, vì vậy rủi ro dữ liệu tăng theo phạm vi chia sẻ.

### 11.1. Dữ liệu giả lập và ẩn danh

Ưu tiên synthetic data hoặc dữ liệu đã khử nhận dạng. Giữ các đặc tính cần cho test như độ dài, phân bố, quan hệ và biên, nhưng không giữ thông tin cá nhân thật nếu không cần.

### 11.2. Secret và credential

Không lưu password, API key, token, cookie hoặc private key trong dataset, environment profile hay evidence. Dùng secret store và cấp quyền tối thiểu. Log cần che giá trị nhạy cảm.

### 11.3. Phân quyền

Phân biệt quyền:

- Đọc dataset dùng chung.
- Tạo fixture trong môi trường.
- Chạy test có side effect.
- Xóa hoặc reset dữ liệu.
- Đọc artifact có chứa thông tin nhạy cảm.

Không phải mọi người có quyền đọc kết quả đều cần quyền xóa dữ liệu hoặc thay đổi environment profile.

### 11.4. Retention và cleanup

Định nghĩa thời hạn lưu cho dataset, snapshot, log và screenshot. Giữ bằng chứng cần cho điều tra theo chính sách; xóa artifact không còn mục đích và thu hồi credential tạm.

## 12. Đo lường hiệu quả tái sử dụng

Tái sử dụng không chỉ được đánh giá bằng số lần một file được tham chiếu. Cần xem lợi ích và chi phí bảo trì.

### 12.1. Chỉ số có thể theo dõi

- Số test dùng chung dataset hoặc environment profile.
- Tỷ lệ fixture tạo thành công.
- Tỷ lệ test flaky do dữ liệu hoặc môi trường.
- Thời gian setup và cleanup.
- Tỷ lệ artifact có đầy đủ metadata.
- Số lần phát hiện drift hoặc dataset lỗi thời.
- Thời gian tái hiện defect từ khi nhận báo cáo.
- Số test bị ảnh hưởng khi thay đổi tài sản dùng chung.

### 12.2. Cảnh giác với reuse quá mức

Một dataset khổng lồ được hàng trăm test dùng chung có thể trở thành điểm lỗi tập trung. Một environment profile có nhiều điều kiện đặc biệt có thể khó hiểu và khó bảo trì. Một mẫu evidence quá phức tạp có thể làm người thực hiện bỏ qua trường.

Tách tài sản khi mục tiêu, trạng thái, vòng đời hoặc quyền truy cập khác nhau. Dùng chung phần thực sự ổn định, không dùng chung chỉ để giảm số file.

### 12.3. Đánh giá tính ổn định

Theo dõi tỷ lệ test thất bại do:

- Fixture không tạo được.
- Dữ liệu bị thay đổi.
- Environment drift.
- Credential hết hạn.
- Artifact không thu thập được.
- Adapter giữa thủ công và automation không tương thích.

Nếu tỷ lệ này cao, vấn đề có thể nằm ở nền tảng tài sản dùng lại hơn là logic sản phẩm.

## 13. Ví dụ xuyên suốt: dùng chung dữ liệu kiểm tra quyền truy cập

Yêu cầu: người dùng chỉ xem được hồ sơ thuộc tenant của mình; quản trị viên tenant có thể xem hồ sơ trong tenant đó; người dùng tenant khác không được truy cập.

### 13.1. Dataset logic

| Dataset ID | Vai trò | Tenant | Hồ sơ | Expected |
| --- | --- | --- | --- | --- |
| ACL-OWNER | User | TENANT-A | PROFILE-A1 | Cho phép |
| ACL-ADMIN | Tenant admin | TENANT-A | PROFILE-A2 | Cho phép |
| ACL-CROSS | User | TENANT-B | PROFILE-A1 | Từ chối |
| ACL-NO-ROLE | Không có role hợp lệ | TENANT-A | PROFILE-A1 | Từ chối |

Các ID là dữ liệu giả lập. Mỗi môi trường có thể tạo bản ghi và tài khoản riêng nhưng giữ cùng vai trò, tenant và quan hệ logic.

### 13.2. Môi trường

- API endpoint thuộc môi trường test.
- Tenant isolation được bật.
- Tài khoản giả lập có vai trò đúng.
- Database schema tương thích.
- Log có request ID và tenant context.
- Không có dữ liệu production.

### 13.3. Thực hiện thủ công

1. Đăng nhập bằng user TENANT-A.
2. Mở PROFILE-A1 và xác minh được phép.
3. Đăng nhập bằng user TENANT-B.
4. Thử truy cập PROFILE-A1.
5. Ghi response, request ID và kết quả.

### 13.4. Thực hiện tự động

1. Nạp cùng dataset logic vào fixture riêng cho run.
2. Cấp token theo vai trò và tenant.
3. Gửi request đọc hồ sơ.
4. Assert response và không rò rỉ nội dung hồ sơ khi bị từ chối.
5. Lưu request/response đã che credential.

### 13.5. Đối chiếu bằng chứng

Hai cách thực hiện cần liên kết đến cùng dataset ID và requirement. Bằng chứng UI có thể cho thấy trang không hiển thị hồ sơ; API evidence có thể cho thấy mã từ chối và payload không chứa dữ liệu. Cả hai bổ sung cho nhau.

Nếu môi trường thủ công có tenant isolation bật nhưng automation vô tình dùng profile khác, kết quả không thể so sánh trực tiếp. Environment profile và manifest cần ghi rõ cấu hình thực tế.

## 14. Mẫu manifest tài sản kiểm thử

Một manifest có thể liên kết dữ liệu, môi trường và bằng chứng của một execution:

~~~yaml
executionId: RUN-2026-12-14-001
testId: ACL-CROSS-TENANT-01
requirementId: REQ-ACCESS-07
executionMode: manual | automated
dataset:
  id: access-control-fixtures
  version: 2
  caseId: ACL-CROSS
environment:
  profile: staging-access
  version: 4
  applicationBuild: <commit-or-digest>
  schemaVersion: <schema-version>
  timezone: Asia/Ho_Chi_Minh
runner:
  identity: <tester-or-ci-job>
  toolVersion: <tool-version>
result:
  status: PASS | FAIL | BLOCKED | NOT_RUN
  expectedReference: REQ-ACCESS-07
  actualSummary: <observed-result>
evidence:
  requestId: <request-id>
  artifacts:
    - <safe-artifact-reference>
  defectId: <optional-defect-reference>
~~~

Manifest là ví dụ cấu trúc, không phải một chuẩn bắt buộc. Không ghi token, password hoặc dữ liệu cá nhân vào đây. Với lần chạy thủ công, runner có thể là người thực hiện; với automation, có thể là job hoặc agent.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng chung một bản ghi mutable | Các test ảnh hưởng lẫn nhau | Dùng fixture theo execution hoặc reset |
| Dataset không có schema | Người dùng hiểu khác ý nghĩa trường | Ghi kiểu, đơn vị, miền và expected result |
| Expected result sao chép nhiều nơi | Thủ công và automation lệch nhau | Dùng nguồn quy tắc chuẩn và version |
| Environment profile chứa secret | Lộ credential khi chia sẻ | Tham chiếu secret store |
| Chỉ ghi tên môi trường | Không biết build và cấu hình thực tế | Lưu profile version, build và schema |
| Evidence không có execution ID | Khó truy vết và dễ ghi đè | Mỗi run có ID và artifact riêng |
| Chỉ dùng screenshot | Thiếu dữ liệu cấu trúc để điều tra | Thu request, response, log hoặc state |
| Tự động hóa nhưng đổi oracle | Test mới không còn kiểm tra cùng mục tiêu | Giữ requirement và expected result đã xác nhận |
| Chia sẻ fixture quá rộng | Thay đổi nhỏ làm nhiều suite hỏng | Phân chia theo mục tiêu và vòng đời |
| Không version dataset | Không tái tạo được kết quả lịch sử | Gắn dataset version vào execution |
| Không kiểm tra drift | Kết quả khác nhau giữa máy và pipeline | So sánh cấu hình thực tế |
| Giữ artifact không thời hạn | Tăng rủi ro bảo mật và chi phí | Đặt retention và cleanup |

## 16. Checklist trước khi công bố tài sản dùng lại

1. **Mục tiêu:** Tài sản liên kết với requirement, test condition hoặc rủi ro nào?
2. **Ngữ nghĩa:** Dữ liệu và expected result có định nghĩa rõ không?
3. **Schema:** Kiểu, đơn vị, nullable và ràng buộc có được ghi không?
4. **Định danh:** Dataset, profile và execution có ID ổn định không?
5. **Phiên bản:** Có version và tương thích với build/schema không?
6. **Cô lập:** Dữ liệu mutable có được tạo riêng hoặc reset không?
7. **Môi trường:** Cấu hình thực tế có thể xác minh và tái lập không?
8. **Thủ công/tự động:** Cả hai cách có thể dùng cùng ý nghĩa và oracle không?
9. **Bằng chứng:** Artifact có metadata, timestamp và liên kết đến test không?
10. **Bảo mật:** Secret và dữ liệu cá nhân đã được bảo vệ chưa?
11. **Di chuyển:** Tài sản có chạy được trên máy khác và CI không?
12. **Bảo trì:** Ai sở hữu và cập nhật tài sản khi yêu cầu thay đổi?
13. **Retention:** Có thời hạn lưu và cách cleanup không?
14. **Giới hạn:** Các điều kiện chưa được mô phỏng hoặc chưa được kiểm tra đã được ghi chưa?

## 17. Bài tập tự kiểm tra

Một nhóm kiểm thử đang kiểm tra chức năng đăng nhập. Nhóm thủ công có một tài khoản dùng chung với mật khẩu lưu trong bảng tính. Automation cũng dùng tài khoản đó. Sau mỗi lần đăng nhập, hệ thống tăng bộ đếm đăng nhập thất bại và có thể khóa tài khoản. Screenshot được lưu cùng tên login-result.png, nên các lần chạy thường ghi đè nhau. Môi trường thủ công và CI dùng hai phiên bản feature flag khác nhau.

Hãy đề xuất cách tổ chức lại dữ liệu, môi trường và bằng chứng để hai phương thức có thể dùng lại tài sản mà không gây ảnh hưởng lẫn nhau.

<details>
<summary>Gợi ý đáp án</summary>

- Tạo dataset logic mô tả các trạng thái: tài khoản hoạt động, tài khoản khóa, mật khẩu đúng và mật khẩu sai. Không lưu mật khẩu thật trong bảng tính.
- Cấp fixture riêng cho mỗi execution hoặc reset bộ đếm và trạng thái khóa trước khi chạy. Không cho manual và automation cùng thay đổi một tài khoản mutable.
- Dùng secret store cho credential test; giới hạn quyền và thời gian sử dụng.
- Tạo environment profile có version, ghi feature flag thực tế và build/schema. Chỉ so sánh kết quả khi các cấu hình ảnh hưởng đến đăng nhập tương thích.
- Giữ cùng requirement, dataset ID, expected result và test ID cho hai cách thực hiện; adapter riêng cho thao tác UI và API.
- Mỗi lần chạy có execution ID riêng. Screenshot, request/response, log và trace lưu trong thư mục hoặc kho artifact riêng, không ghi đè.
- Ghi người thực hiện hoặc CI job, timestamp, timezone, profile version và kết quả.
- Đặt cleanup/reset an toàn và retention cho artifact; không xóa bằng chứng cần điều tra.

</details>

## Ghi nhớ

Tái sử dụng hiệu quả là dùng chung định nghĩa, quy tắc, cấu hình và cấu trúc bằng chứng trong khi kiểm soát trạng thái của từng lần chạy. Dataset cần schema, mục tiêu, expected result và version; môi trường cần profile có thể xác minh; evidence cần execution ID, provenance và artifact riêng. Kiểm thử thủ công và tự động nên dùng cùng ý nghĩa và oracle, nhưng có thể dùng adapter và điểm quan sát khác nhau. Tránh chia sẻ dữ liệu mutable, hardcode cấu hình cục bộ hoặc ghi đè bằng chứng. Mọi tài sản dùng lại cần có chủ sở hữu, giới hạn, chính sách bảo mật và vòng đời bảo trì rõ ràng.
