# Viết báo lỗi có thể tái hiện và xác nhận sau khi sửa

> **Chương:** Thực hành tổng hợp  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — Xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử. Người học biết thiết kế test case, chuẩn bị dữ liệu và môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Từ một lần kiểm thử thất bại đến bằng chứng có thể hành động

Tester phát hiện mã giảm giá không hoạt động khi giỏ hàng đạt đúng số tiền tối thiểu. Ticket chỉ ghi: “Coupon bị lỗi, sửa gấp”. Nhà phát triển hỏi lại: mã nào, phiên bản nào, mặt hàng nào, số tiền nào, rule nào, có thể tái hiện hay không. Tester không nhớ chính xác dữ liệu; vài lần thử lại cho kết quả khác nhau. Thời gian điều tra kéo dài, trong khi ngày mở chiến dịch đang đến gần.

Một báo lỗi đầy đủ có thể ghi: build giao diện và dịch vụ, môi trường QA, tài khoản test, giỏ hàng có tổng tạm tính chính xác 500.000 VND, mã `SAVE10` áp dụng giảm 10% từ 500.000 VND, từng bước thao tác, expected/actual, response API, tần suất 10/10 lần, ảnh chụp và correlation ID đã lọc dữ liệu nhạy cảm.

Sau khi nhà phát triển thông báo “đã sửa”, công việc vẫn chưa kết thúc: tester phải chạy lại trường hợp đã tạo lỗi **trên đúng build chứa bản sửa**, đối chiếu kết quả thực tế với quy tắc, kiểm tra side effect cần thiết và đánh giá tác động hồi quy. Báo lỗi chỉ được đóng khi đáp ứng điều kiện đóng đã thống nhất; một lời nhắn “fixed” chưa đủ.

**Báo lỗi có thể tái hiện** là bản ghi giúp người khác tạo lại điều kiện, hành động và kết quả sai để kiểm chứng độc lập. **Xác nhận sau sửa (retest/confirmation testing)** là thực hiện lại tình huống gây lỗi với phiên bản đã sửa nhằm xác định sai lệch ban đầu đã được khắc phục. **Regression testing** là kiểm tra các hành vi khác có khả năng bị ảnh hưởng bởi thay đổi.

### Mục tiêu học tập

Kết thúc bài, người học có thể:
- Phân biệt failure quan sát được, defect giả định và báo lỗi theo dõi defect.
- Chốt đúng môi trường, build/commit, cấu hình và dữ liệu nền.
- Viết preconditions và các bước tái hiện tối thiểu, rõ thứ tự, không mơ hồ.
- Ghi expected result có nguồn và actual result có bằng chứng.
- Đo tần suất tái hiện, phân biệt lỗi ổn định và lỗi không liên tục.
- Thu thập screenshot, log, request/response và trace hữu ích, an toàn.
- Đánh giá severity riêng với priority và tham gia triage có căn cứ.
- Xác nhận fix trên build đã triển khai, xây dựng regression scope theo rủi ro.
- Phân biệt PASS, FAIL, BLOCKED, INCONCLUSIVE và quyết định reopen/close.
- Tạo một bug report và một retest record có thể bàn giao cho nhóm.

## 2. Phân biệt error, defect, failure, test failure và báo lỗi

| Khái niệm | Ý nghĩa | Ví dụ với coupon |
|---|---|---|
| **Error** | Hành động hoặc suy nghĩ sai của con người có thể đưa sai sót vào sản phẩm. | Hiểu nhầm “từ 500.000” thành “lớn hơn 500.000”. |
| **Defect/Fault** | Sai sót có thể nằm trong mã, cấu hình, dữ liệu, tài liệu hoặc thiết kế. | Điều kiện giới hạn được lập trình sai. |
| **Failure** | Hành vi không đáp ứng yêu cầu khi hệ thống hoạt động. | Giỏ 500.000 VND không nhận giảm giá dù đủ điều kiện. |
| **Test failure** | Test báo FAIL vì actual khác expected hoặc do vấn đề thực thi test. | Assertion `discount === 50000` không đạt. |
| **Defect report** | Bản ghi mô tả quan sát và theo dõi việc điều tra/sửa/xác nhận. | Ticket BUG-204, gắn request ID và rule. |

Một test FAIL chưa tự động chứng minh sản phẩm có defect: có thể dữ liệu test sai, môi trường lệch version, oracle hiểu sai rule hoặc script bị lỗi. Ngược lại, không tái hiện được trong một lần không chứng minh defect không tồn tại. Người báo lỗi nên tách ba lớp thông tin:

1. **Quan sát đã xác minh:** ví dụ response API trả `discount: 0`.
2. **Kỳ vọng có căn cứ:** business rule quy định áp dụng giảm 10% ở mức tối thiểu 500.000 VND.
3. **Giả thuyết nguyên nhân:** có thể dùng dấu `>` thay vì `>=`; chỉ ghi là giả thuyết khi chưa có bằng chứng từ code.

Tiêu đề báo lỗi thường mô tả failure, không khẳng định root cause trước khi được xác minh.

## 3. Chuẩn bị: xác định test basis trước khi báo lỗi

Một báo lỗi tốt bắt đầu bằng câu hỏi: “Hành vi đúng theo nguồn nào?”

Nguồn test basis có thể là:
- Requirement và acceptance criteria đã được phê duyệt.
- Business rule, product policy hoặc bảng tính được nghiệp vụ duyệt.
- API contract, schema, state transition.
- User story, mockup và UI behavior được thống nhất.
- Tiêu chuẩn về bảo mật, quyền truy cập, khả năng tiếp cận hoặc hiệu năng trong phạm vi.
- Hành vi tham chiếu được xác minh độc lập khi requirement cho phép.

### 3.1. Không dùng implementation hiện tại để tự định nghĩa expected

Nếu API hiện trả số tiền 500.000 VND, không thể lấy con số ấy làm expected mà bỏ qua rule giảm giá. Test oracle phải độc lập đủ để phát hiện sai lệch.

Ví dụ rule minh họa **BR-PROMO-17, revision 3**:
- Mã `SAVE10` còn hiệu lực cho hàng đủ điều kiện.
- Giảm 10% trên subtotal các mặt hàng đủ điều kiện.
- Subtotal **từ 500.000 VND trở lên**, bao gồm đúng 500.000.
- Mức giảm tối đa 80.000 VND.
- Ví dụ được đơn giản hóa: không có thuế, phí vận chuyển, quy tắc làm tròn đặc biệt hoặc khuyến mãi chồng nhau.

Với subtotal 500.000 VND, mức giảm mong đợi là 50.000 VND và số phải trả là 450.000 VND. Những giả định tính toán phải được ghi rõ; không suy diễn cách tính trong sản phẩm khác.

### 3.2. Nếu requirement chưa rõ

Đặt câu hỏi hoặc liên kết clarification:
- “Từ 500.000” áp dụng trước hay sau thuế/phí?
- Tổng tiền có bao gồm hàng không đủ điều kiện không?
- Quy tắc làm tròn theo từng dòng hay tổng đơn?
- Mã áp dụng một lần hay nhiều lần?

Có thể ghi issue điều tra trong lúc chờ xác nhận, nhưng cần thể hiện mức độ chưa chắc chắn. Không gắn severity nặng chỉ dựa trên expectation chưa được thống nhất.

## 4. Khóa danh tính môi trường và build

“Tôi đã test trên QA” là thông tin quá rộng. Môi trường có thể thay đổi nhiều lần mỗi ngày.

Một báo lỗi nên lưu:

| Trường | Mẫu giá trị | Ý nghĩa |
|---|---|---|
| Environment | `qa-booking-02` | Nơi hiện tượng xảy ra. |
| UI build | `web-3.4.0-rc.2` | Phiên bản giao diện đã chạy. |
| Service build | `pricing-3.4.0-rc.2` | Phiên bản logic nghiệp vụ. |
| Commit/digest | `7bc91a4` hoặc image digest | Truy xuất source/artifact cụ thể. |
| Feature flags | `coupon-v2=ON` | Hành vi chịu ảnh hưởng cấu hình. |
| Browser/OS | Chromium trên Windows, version đã ghi trong run | Điều kiện tương thích giao diện. |
| Locale/timezone | `vi-VN`, `Asia/Ho_Chi_Minh` | Tác động hiển thị số/giờ. |
| Dependency | Payment sandbox giả lập, DB schema 042 | Nguồn sai lệch tích hợp. |
| Test run ID | `RUN-784` | Liên kết evidence. |

Các định danh trên là ví dụ giả lập, không phải dữ liệu một hệ thống thật.

### 4.1. Build và test phải khớp

Để xác nhận một bản sửa:
- Có commit hoặc PR chứa fix.
- Build được tạo từ commit đó.
- Deployment của môi trường thực sự đang chạy artifact tương ứng.
- Test report/screenshot gắn với build và run ID này.
- Nếu môi trường được redeploy trong lúc test, phải ghi sự kiện và đánh giá lại kết quả.

Test PASS trên `main` không chứng minh release branch hoặc image production đã PASS. Branch name và tag có thể di chuyển; commit SHA và artifact digest mang lại bằng chứng cụ thể hơn.

### 4.2. Ghi đủ thông tin, tránh phơi lộ bí mật

Không đưa token, cookie, mật khẩu, API key, dữ liệu thẻ hoặc danh tính khách hàng thật vào báo lỗi. Account alias, masked reference và dữ liệu synthetic thường đủ để tái hiện.

## 5. Preconditions: làm rõ trạng thái trước khi thử

Precondition là điều kiện cần có trước bước đầu tiên; nó không phải là bước test đã xảy ra một cách ngẫu nhiên.

Ví dụ cho coupon:
- Môi trường QA đã triển khai build mục tiêu.
- Tài khoản synthetic `QA-CUSTOMER-27` đã đăng nhập, có quyền mua hàng.
- Giỏ hàng được reset để không còn item hoặc coupon cũ.
- Có hai sản phẩm đủ điều kiện, mỗi sản phẩm giá 250.000 VND.
- Mã `SAVE10` còn hiệu lực, chưa dùng hết quota; feature flag `coupon-v2` bật.
- Không có thuế, phí giao hàng hoặc coupon khác theo scenario.
- Subtotal đúng bằng 500.000 VND trước khi áp mã.

Nếu giỏ có sẵn phí hoặc sản phẩm không đủ điều kiện, test sẽ không còn chứng minh được rule đang điều tra.

### 5.1. Precondition cần tái tạo được

- Dùng factory/fixture hoặc dữ liệu test có cách seed rõ.
- Ghi record ID, test run namespace và cách reset.
- Không dùng đơn hoặc tài khoản dùng chung bị test khác sửa.
- Với trạng thái phụ thuộc thời gian, cố định clock hoặc ghi thời điểm/expiry.
- Với xử lý bất đồng bộ, ghi task/event ID và điểm quan sát.
- Ghi cleanup để test chạy lại an toàn.

### 5.2. Phân biệt setup với steps to reproduce

Setup có thể tạo sản phẩm hoặc reset giỏ bằng API; steps to reproduce nên chỉ gồm hành động tối thiểu kích hoạt failure. Nếu mục tiêu chính là kiểm tra UI thêm hàng vào giỏ, không được bypass hành vi ấy bằng setup API rồi tuyên bố UI flow đã được kiểm chứng.

## 6. Viết bước tái hiện tối thiểu và đủ chính xác

**Minimal reproducible steps** là chuỗi hành động ngắn nhất vẫn tạo được failure trong điều kiện đã mô tả, tránh những bước không liên quan.

Ví dụ tốt:

1. Đăng nhập vào `qa-booking-02` bằng `QA-CUSTOMER-27`.
2. Reset giỏ, thêm hai sản phẩm đủ điều kiện, mỗi sản phẩm giá 250.000 VND.
3. Mở trang checkout, xác nhận subtotal 500.000 VND.
4. Nhập `SAVE10` vào ô “Mã giảm giá” và chọn “Áp dụng”.
5. Quan sát discount, payable total, thông báo UI và response quote tương ứng.

Ví dụ chưa tốt:
- “Mở app, mua vài thứ, nhập coupon, bị lỗi.”
- “Làm như bình thường.”
- “Refresh khoảng vài lần.”
- “Thử lại cho tới khi có lỗi.”

### 6.1. Cách rút gọn để người khác tái hiện nhanh hơn

Bắt đầu từ failure quan sát được, sau đó:
- Bỏ bước trang trí không làm thay đổi state.
- Tách bước tạo dữ liệu khỏi action gây lỗi.
- Giữ thứ tự hành động khi thứ tự có ảnh hưởng.
- Ghi chính xác input, role và trạng thái.
- Thử lại các bước tối thiểu trên session/fixture mới.
- Lưu tỷ lệ tái hiện sau khi rút gọn.

Một bug report không cần mô tả tất cả thao tác của cả ngày làm việc; nó cần đủ điều kiện để người nhận quan sát cùng sai lệch.

### 6.2. Với concurrency hoặc timing

Nếu defect chỉ xảy ra khi hai request cùng lúc:
- Ghi cách đồng bộ chúng (barrier hoặc harness).
- Ghi khoảng thời gian liên quan.
- Ghi request IDs, event IDs và thứ tự quan sát.
- Ghi số attempt và tần suất.
- Không dùng “gửi gần như cùng lúc” như điều kiện duy nhất nếu có thể tạo barrier xác định.

## 7. Expected result và actual result: phải tách riêng

**Expected result** là kết quả theo test basis, bao gồm output, trạng thái và side effect. **Actual result** là điều đã quan sát được trên build cụ thể.

| Mục | Ví dụ với `SAVE10` |
|---|---|
| Test basis | BR-PROMO-17 rev.3: subtotal đủ điều kiện từ 500.000 VND được giảm 10%, tối đa 80.000 VND. |
| Expected UI | Hiển thị mã hợp lệ; discount 50.000 VND; payable 450.000 VND. |
| Expected API | `eligible=true`, `discount=50000`, `payable=450000`. |
| Actual UI | Hiển thị “Giỏ chưa đạt giá trị tối thiểu”; discount 0; payable 500.000 VND. |
| Actual API | `eligible=false`, `reason=MIN_ORDER_NOT_MET`, `discount=0`. |
| Side effect | Chưa submit payment hoặc tạo order trong scenario này. |

Phải làm rõ đơn vị tiền tệ và điều kiện làm tròn. Tránh “giá sai” nếu có thể ghi chính xác các giá trị. Tránh “API lỗi” nếu status 200 và vấn đề thực sự nằm trong business response.

### 7.1. Observation không đồng nghĩa root cause

Có thể nghi ngờ so sánh biên `>` thay vì `>=`. Đây là **hypothesis**, không phải fact. Developer cần kiểm tra code, config, data và log trước khi xác nhận nguyên nhân. Báo lỗi ban đầu chỉ cần expected/actual được chứng minh.

## 8. Tần suất và điều kiện tái hiện

**Reproducibility** mô tả liệu failure có xuất hiện khi lặp lại cùng điều kiện hay không. Nên ghi cả số lần:

| Ghi nhận | Ví dụ |
|---|---|
| Always | 10/10 lần với subtotal đúng 500.000. |
| Frequent | 8/10 lần khi callback chậm 2 giây. |
| Intermittent | 3/20 lần trong hai browser sessions đồng thời. |
| Once | 1 lần có trace, chưa tái hiện được sau đó. |
| Not reproduced | 0/10 lần trên build khác; chưa kết luận bug biến mất. |

Không viết “random” hoặc “thỉnh thoảng” khi có thể ghi mẫu số, điều kiện, tải, thời gian và môi trường.

### 8.1. Lỗi không tái hiện ổn định vẫn có thể nghiêm trọng

Một lỗi race thỉnh thoảng thu tiền hai lần có mức rủi ro cao dù chỉ xảy ra 1/100 lần. Khi đó cần:
- Giữ evidence gốc.
- Ghi request ID, correlation ID và thời gian.
- So sánh lần PASS với lần FAIL.
- Xem xét clock, concurrency, cache, queue, retry, version và data state.
- Ghi rõ điều kiện nào đã thử nhưng chưa tái hiện.
- Đánh giá impact độc lập với tần suất.

Không tự đóng defect chỉ vì một lần chạy lại PASS.

## 9. Evidence đủ chẩn đoán nhưng an toàn

Evidence có thể gồm:
- Ảnh chụp hoặc video màn hình kèm build, viewport và mốc thời gian.
- Request/response đã loại bỏ auth token và dữ liệu cá nhân.
- Correlation ID, request ID, event ID và trace.
- Log theo component, timestamp và mức độ.
- Record/state trước và sau hành động qua test interface được phép.
- Test runner output, failure assertion và CI run ID.
- Fixture/seed script và dữ liệu tối thiểu.
- Link requirement và test case gốc.

### 9.1. Evidence cần giải thích chứng minh điều gì

Ví dụ:
- `ui-threshold-500k.png`: hiển thị subtotal, coupon và discount sai.
- `quote-response-sanitized.json`: response `MIN_ORDER_NOT_MET` khi subtotal 500.000 VND.
- `trace-RUN-784.txt`: định vị request qua pricing service.
- `BR-PROMO-17-rev3`: căn cứ expected.

Đừng đính kèm ảnh không tên rồi mong người đọc tự suy luận. Mỗi artifact nên liên kết defect ID, execution ID hoặc request ID.

### 9.2. Làm sạch và giới hạn dữ liệu

- Mask cookie, bearer token, secret, mật khẩu và thông tin thẻ.
- Thay dữ liệu khách hàng thật bằng synthetic data.
- Không đăng screenshot chứa thông tin cá nhân vào ticket công khai.
- Không đính kèm dump database nguyên vẹn nếu chỉ cần một record.
- Phân quyền truy cập artifact và thiết lập retention theo chính sách.
- Nếu cần dữ liệu nhạy cảm để điều tra, dùng kênh được phê duyệt.

### 9.3. Không lạm dụng evidence

Một report 200 MB log chưa lọc có thể khó điều tra hơn một request ID chính xác và đoạn trace liên quan. Ưu tiên evidence ngắn, liên kết được và đủ kiểm chứng.

## 10. Severity khác priority

**Severity** đo tác động khi defect xảy ra. **Priority** đo mức khẩn cấp hoặc thứ tự xử lý do nhóm quyết định. Chúng liên quan nhưng không đồng nhất.

| Tình huống | Severity minh họa | Priority có thể |
|---|---|---|
| Lộ dữ liệu giữa tenant | Critical | P0: chặn release |
| Sai tổng tiền khi đủ điều kiện coupon | Major | P1 nếu chiến dịch sắp chạy |
| Nút thiếu dấu trong trang nội bộ ít dùng | Minor | P3 |
| Lỗi thẩm mỹ trên banner cần lên sóng ngày mai | Minor | P1/P2 theo chiến dịch |
| Timeout ngẫu nhiên ở luồng refund | High/Critical tùy ảnh hưởng | P0/P1 theo risk |

Các tên `Critical/Major/Minor` và `P0/P1/P2/P3` chỉ là thang minh họa. Phải dùng định nghĩa của tổ chức.

### 10.1. Các yếu tố để chọn severity

- Có gây mất tiền, sai dữ liệu, lộ thông tin hay vi phạm quyền không?
- Chức năng chính có bị chặn không?
- Bao nhiêu người dùng/tenant bị ảnh hưởng?
- Có mất dữ liệu hoặc side effect không thể hoàn tác?
- Có workaround an toàn, thực tế không?
- Tần suất và khả năng nhân rộng?
- Có rủi ro pháp lý, bảo mật hoặc an toàn không?

### 10.2. Các yếu tố để chọn priority

- Deadline release hoặc chiến dịch.
- Số người dùng sẽ gặp trong giai đoạn hiện tại.
- Chi phí trì hoãn so với công việc khác.
- Workaround và khả năng giảm thiểu.
- Dependency với các tính năng/test khác.
- Mức độ chưa chắc chắn và nhu cầu điều tra.

Trong ví dụ coupon, có thể đề xuất severity **Major (S2)** vì gây tính sai ưu đãi cho khách tại ngưỡng, priority **P1** do chiến dịch ra mắt sắp diễn ra; người triage quyết định mức chính thức. Không tự hạ severity chỉ vì fix bị hoãn.

## 11. Một bug report hoàn chỉnh có những trường nào?

| Nhóm | Trường | Mục đích |
|---|---|---|
| Định danh | Bug ID, title, reporter, date | Tìm và theo dõi. |
| Căn cứ | Requirement/contract/test case | Xác định expected. |
| Phiên bản | Build, commit, environment, config | Tái lập trên đúng phần mềm. |
| Dữ liệu | Precondition, role, fixture, payload | Tạo cùng trạng thái. |
| Tái hiện | Numbered steps, reproducibility | Lặp lại failure. |
| Kết quả | Expected, actual, side effect | Đo sai lệch cụ thể. |
| Rủi ro | Impact, severity, priority, workaround | Triage và lập kế hoạch. |
| Bằng chứng | Screenshot, request, trace, run ID | Điều tra độc lập. |
| Theo dõi | Owner, status, fix link, retest | Quản lý vòng đời. |
| Liên kết | Duplicate, related defects, regression | Không mất ngữ cảnh. |

Tiêu đề nên theo mẫu: **[Khu vực] [Điều kiện] — [Hành vi sai quan sát được]**.

Ví dụ tốt:
- `[Checkout] Subtotal đúng 500.000 VND bị từ chối áp mã SAVE10`.
- `[Auth] User tenant A đọc được booking của tenant B`.
- `[Payment] Callback cùng event ID tạo hai ticket`.

Ví dụ chưa đủ:
- `Bug coupon`.
- `Lỗi gấp!`.
- `Nút không chạy`.

## 12. Ví dụ hoàn chỉnh: BUG-204 — coupon sai tại đúng ngưỡng

Đây là **báo lỗi minh họa dùng dữ liệu giả**. Các build, ID, tài khoản và đường dẫn không đại diện sản phẩm đang chạy.

### 12.1. Thông tin ticket

| Trường | Nội dung |
|---|---|
| ID | `BUG-204` |
| Title | `[Checkout] Subtotal đúng 500.000 VND không áp được SAVE10` |
| Reporter | QA — test run `RUN-784` |
| Created | 2026-12-14, giờ được ghi kèm timezone trong tracker |
| Environment | `qa-booking-02` |
| UI build | `web-3.4.0-rc.2` |
| Pricing service | `pricing-3.4.0-rc.2`, commit `7bc91a4` |
| Config | `coupon-v2=ON`, locale `vi-VN` |
| Test basis | `BR-PROMO-17 rev.3`, `AC-COUPON-04` |
| Test case | `TC-COUPON-014` |
| Severity đề xuất | `Major/S2` |
| Priority đề xuất | `P1` trước chiến dịch, để triage xác nhận |
| Reproducibility | `10/10` lần với fixture được reset |
| Impact | Khách đủ điều kiện có thể không nhận giảm giá; có nguy cơ thanh toán cao hơn ưu đãi đã công bố. |
| Workaround | Chưa xác minh workaround an toàn; không đề nghị khách thêm hàng để vượt ngưỡng. |

### 12.2. Preconditions

- Tài khoản synthetic `QA-CUSTOMER-27`, role `customer`.
- Giỏ trống trước khi test.
- Hai sản phẩm đủ điều kiện, mỗi sản phẩm 250.000 VND.
- Coupon `SAVE10` active, chưa vượt quota.
- BR-PROMO-17 rev.3: giảm 10% khi subtotal đủ điều kiện **>= 500.000 VND**, cap 80.000 VND.
- Không áp dụng phí vận chuyển, thuế hoặc discount khác trong fixture.
- Build và feature flag đúng như bảng ticket.

### 12.3. Steps to reproduce

1. Đăng nhập bằng `QA-CUSTOMER-27` vào checkout QA.
2. Reset giỏ, thêm hai sản phẩm đủ điều kiện, mỗi sản phẩm 250.000 VND.
3. Xác nhận subtotal trước ưu đãi là 500.000 VND.
4. Nhập `SAVE10` và chọn **Áp dụng**.
5. Quan sát thông báo, discount và payable total. Ghi request ID của API quote.

### 12.4. Expected result

Theo `BR-PROMO-17 rev.3`:
- Coupon hợp lệ ở đúng biên dưới 500.000 VND.
- Discount = 500.000 × 10% = **50.000 VND**.
- Payable total = 500.000 − 50.000 = **450.000 VND**.
- Response quote có `eligible=true` và discount phù hợp.
- Chưa có payment/order side effect chỉ từ thao tác preview.

### 12.5. Actual result

- UI hiển thị thông báo “Giỏ chưa đạt giá trị tối thiểu”.
- Discount hiển thị **0 VND**, payable total **500.000 VND**.
- API quote trả `eligible=false`, `reason=MIN_ORDER_NOT_MET`.
- Không submit thanh toán hoặc tạo order trong kịch bản này.

Response đã lược bỏ thông tin xác thực:

~~~json
{
  "cartId": "TEST-CART-784",
  "promoCode": "SAVE10",
  "subtotal": 500000,
  "currency": "VND",
  "eligible": false,
  "reason": "MIN_ORDER_NOT_MET",
  "discount": 0,
  "payable": 500000
}
~~~

### 12.6. Evidence

- `RUN-784/ui-threshold-500k.png` — ảnh UI sau Apply.
- `RUN-784/quote-sanitized.json` — request/response đã mask.
- `RUN-784/trace-quote.txt` — trace với correlation ID `TRACE-784-A`.
- `BR-PROMO-17 rev.3` và `TC-COUPON-014` — expected/test basis.
- Thời điểm bắt đầu, kết thúc và số lần retry ghi trong test execution record.

### 12.7. Ghi chú điều tra

> Giả thuyết cần xác minh: phép so sánh ngưỡng có thể loại trường hợp bằng đúng 500.000. Chưa có kết luận root cause từ code.

Không thay thế observation bằng giả thuyết này. Nếu source code sau điều tra cho thấy lỗi ở eligibility filter, developer cập nhật root cause riêng.

## 13. Dùng API để hỗ trợ tái hiện và phân biệt lỗi UI/backend

Một luồng UI có thể hiển thị sai do frontend mapping, backend rule, dữ liệu hoặc caching. Có thể kiểm tra bằng API trực tiếp trong môi trường cho phép, cùng fixture và build.

Ví dụ request minh họa:

~~~http
POST /api/checkout/quote
Content-Type: application/json
X-Test-Run: RUN-784

{
  "cartId": "TEST-CART-784",
  "promoCode": "SAVE10"
}
~~~

Nếu API response đã trả `discount=0` khi rule yêu cầu 50.000, có bằng chứng nghiêng về logic/state phía server hoặc contract/data, nhưng vẫn cần điều tra. Nếu API trả đúng 50.000 mà UI hiển thị 0, cần xem mapping/rendering/state frontend. Nếu cả hai đúng ở lần thử lại, cần kiểm tra build, fixture, feature flag và timing.

### 13.1. Không đổi scope của test một cách âm thầm

API test bổ sung giúp khoanh vùng; nó không tự chứng minh luồng UI đã đúng. Khi retest bug UI, vẫn phải chạy scenario UI gốc. Không dùng API setup thay cho thao tác đang là mục tiêu kiểm thử.

### 13.2. Thận trọng với response bất đồng bộ

Nếu endpoint trả HTTP 202 hoặc task ID, response tiếp nhận không chứng minh workflow đã hoàn tất. Theo dõi terminal state và side effect theo contract, dùng wait có deadline. Không đánh dấu PASS chỉ vì queue đã nhận message.

## 14. Triage: kiểm tra, phân loại và quyết định hướng xử lý

**Triage** là hoạt động đánh giá thông tin, tính hợp lệ, tác động, mức ưu tiên và người chịu trách nhiệm cho một issue.

Trong buổi triage, các bên cần hỏi:
1. Báo lỗi có đủ build, data, steps, expected/actual và evidence?
2. Requirement/contract có xác nhận hành vi expected?
3. Có tái hiện trên build và môi trường liên quan?
4. Đây là defect sản phẩm, test issue, environment issue hay change request?
5. Có ticket cùng root cause/hành vi hay không?
6. Tác động thực tế và tần suất thế nào?
7. Severity/priority đề xuất có phù hợp?
8. Có workaround/mitigation, owner và thời hạn?
9. Cần bổ sung log, test, reproduction hoặc product clarification nào?

### 14.1. Kết quả triage thường gặp

| Kết quả | Cần làm gì |
|---|---|
| **Accepted** | Xác nhận defect, owner và ưu tiên. |
| **Need information** | Nêu rõ dữ liệu/bằng chứng còn thiếu, giữ ticket truy xuất được. |
| **Duplicate** | Liên kết ticket gốc, giữ evidence mới có giá trị. |
| **Not a defect** | Giải thích căn cứ requirement/contract và ghi lại quyết định. |
| **Environment issue** | Giao owner môi trường, không biến thành product defect chưa xác minh. |
| **Test issue** | Sửa fixture, oracle, script hoặc harness. |
| **Enhancement** | Ghi yêu cầu thay đổi ngoài behavior đã được duyệt. |
| **Deferred** | Ghi risk owner, lý do, thời hạn và quyết định chấp nhận/hoãn nếu có. |

Không xóa ticket ngay khi phát hiện duplicate. Hai ticket có biểu hiện giống nhau nhưng nguyên nhân khác nhau có thể cần giữ riêng và liên kết.

### 14.2. Khi không tái hiện được

Ghi:
- Đã thử trên build nào, dữ liệu nào.
- Số attempt và kết quả.
- Những điều kiện khác với lần fail gốc.
- Có trace/screenshot của lần gốc không.
- Còn rủi ro chưa được giải quyết nào.

Không lấy một lần PASS làm căn cứ duy nhất để đóng issue nghiêm trọng.

## 15. Vòng đời báo lỗi: trạng thái phải phản ánh bằng chứng

Một workflow tham khảo:

~~~mermaid
flowchart TD
  A["Detected"] --> B["New / Reported"]
  B --> C["Triage"]
  C -->|Cần bổ sung| D["Need Information"]
  D --> C
  C -->|Chấp nhận| E["Assigned"]
  C -->|Trùng / sai phân loại| F["Linked / Reclassified"]
  C -->|Hoãn có quyết định| G["Deferred"]
  E --> H["In Progress"]
  H --> I["Resolved / Ready for Retest"]
  I --> J["Retest trên build chứa fix"]
  J -->|Pass và đủ exit criteria| K["Closed"]
  J -->|Cùng lỗi còn tồn tại| L["Reopened"]
  L --> H
  G --> C
~~~

Tên trạng thái và thẩm quyền đóng tùy quy trình. Điểm cốt lõi:
- **Resolved/Fixed** thường có nghĩa team phát triển đã đưa thay đổi vào một build.
- **Ready for Retest** nghĩa QA có thể xác nhận trên build đã triển khai.
- **Closed** cần thỏa điều kiện đóng và evidence đã thống nhất.
- **Reopened** dùng khi cùng defect còn tồn tại trong phạm vi đã sửa.

### 15.1. Trách nhiệm theo vai trò

| Vai trò | Đóng góp |
|---|---|
| Reporter/Tester | Evidence ban đầu, preconditions, expected/actual, retest. |
| QA lead/Test lead | Đánh giá độ đủ của test evidence, regression scope và risk. |
| Developer | Root cause, fix, commit/PR, unit tests, build thông báo. |
| Product owner | Business rule, impact, priority và acceptance clarification. |
| Release owner | Quyết định phát hành/chấp nhận rủi ro theo thẩm quyền. |
| Security/Operations | Hỗ trợ khi lỗi ảnh hưởng bảo mật, dữ liệu hoặc vận hành. |

QA báo PASS cho retest không tự động là người có thẩm quyền chấp nhận mọi rủi ro còn lại của release.

## 16. Developer handoff: thông tin cần có trước khi retest

Một tin nhắn “Đã sửa” chưa đủ. Trước khi retest, cần xác định:
- Fix commit hoặc PR ID.
- Build/tag và artifact digest nếu có.
- Deployment/environment chứa fix.
- Thay đổi behavior liên quan.
- Root cause đã xác nhận hoặc phạm vi fix.
- Migration, seed, flag, config cần áp dụng.
- Data precondition cần reset.
- Developer/unit/contract tests đã chạy.
- Vùng có thể bị ảnh hưởng bởi thay đổi.

Ví dụ handoff minh họa:
- `BUG-204` sửa tại commit `d92e5a1`, build `pricing-3.4.0-rc.3`.
- Rule eligibility nay chấp nhận subtotal bằng ngưỡng.
- Đã thêm boundary unit tests cho dưới/đúng/trên ngưỡng.
- Deploy `qa-booking-02` đã hoàn tất; `coupon-v2=ON`.
- Không có migration; reset quote cache trước lần thử.

Tester nên xác minh build thực sự đã được deploy, không chỉ dựa vào PR đã merge.

## 17. Retest: xác nhận bản sửa của chính failure ban đầu

**Retest** trả lời câu hỏi hẹp: “Failure được ghi ở BUG-204 còn xảy ra trên build chứa fix với đúng điều kiện kích hoạt hay không?”

Quy trình:

1. Xác minh build/deployment/flag có fix.
2. Đọc lại report, test basis, expected/actual và evidence gốc.
3. Tạo mới preconditions đúng; reset cache và state nếu kịch bản yêu cầu.
4. Thực hiện lại các bước tối thiểu đã gây lỗi.
5. Đối chiếu actual với expected.
6. Kiểm tra state và side effect được contract cam kết.
7. Lưu screenshot, request/correlation ID, build và execution record mới.
8. Ghi PASS/FAIL/BLOCKED/INCONCLUSIVE kèm lý do.
9. Nếu PASS, thực hiện regression theo phạm vi rủi ro trước khi đề nghị đóng.

### 17.1. Retest không phải chạy đại một đường đi “tương tự”

Nếu bug ở subtotal bằng 500.000 VND, test với 600.000 VND không đủ. Nếu bug xảy ra khi hai request đồng thời, chạy tuần tự không đủ. Nếu bug chỉ xảy ra ở role hoặc browser cụ thể, thay role/browser có thể che failure.

### 17.2. Retest không chứng minh defect đã hết trong mọi điều kiện

Một lần PASS đúng kịch bản xác minh điều kiện đó trên build ấy. Độ tin cậy tăng khi:
- Có test tự động bảo vệ rule.
- Có negative/boundary cases.
- Có integration test ở dependency liên quan.
- Có regression scope dựa trên thay đổi.
- Có evidence về phiên bản/fixture.

Không tuyên bố “toàn bộ hệ thống đúng” sau một retest.

## 18. Retest record hoàn chỉnh cho BUG-204

Giả sử build mới chứa fix và actual result đã đúng.

| Trường | Ghi nhận minh họa |
|---|---|
| Defect ID | `BUG-204` |
| Fix commit | `d92e5a1` |
| Build under test | `web-3.4.0-rc.3`, `pricing-3.4.0-rc.3` |
| Environment | `qa-booking-02`, `coupon-v2=ON` |
| Test run | `RUN-826` |
| Preconditions | Reset cart, hai sản phẩm đủ điều kiện × 250.000 VND, `SAVE10` active |
| Steps | Lặp lại 5 bước ở BUG-204 |
| Expected | Discount 50.000 VND, payable 450.000 VND |
| Actual | UI và quote API đều ghi 50.000 VND, payable 450.000 VND |
| Side effect | Preview không tạo payment/order; xác minh theo test interface |
| Result | **PASS — original scenario** |
| Evidence | `RUN-826/ui.png`, `quote.json`, `TRACE-826-B` |
| Regression | Boundary/eligibility/cap/API/UI; xem bảng bên dưới |
| Remaining risk | Chưa đánh giá coupon kết hợp phí vận chuyển nếu ngoài scope |
| Next action | Gắn regression results; review điều kiện đóng |

Nếu dữ liệu thực tế không đạt expected, ghi FAIL và evidence; không sửa actual cho khớp mong đợi.

### 18.1. Nếu build không chứa fix

Ghi BLOCKED hoặc “wrong build” theo workflow, nêu deployment ID, không đánh dấu fix FAIL khi chưa thực sự kiểm tra fix. Chuyển cho owner sửa deployment hoặc cung cấp build chính xác.

### 18.2. Nếu lỗi không còn nhưng chưa tái lập precondition

Ví dụ coupon hết hạn trước retest, test hiển thị thông báo “Coupon expired”. Đây không phải PASS cho BUG-204. Cần sửa fixture/điều kiện hoặc ghi BLOCKED/INCONCLUSIVE.

## 19. Retest khác regression testing

| Khía cạnh | Retest / confirmation | Regression |
|---|---|---|
| Câu hỏi | Failure ban đầu đã được sửa chưa? | Thay đổi có làm hỏng hành vi khác không? |
| Cơ sở | Báo lỗi gốc và expected result. | Requirement, dependency map, risk và change diff. |
| Phạm vi | Điều kiện gây lỗi ban đầu. | Trường hợp lân cận, nhánh khác và tích hợp liên quan. |
| Thời điểm | Khi fix có trên build. | Sau thay đổi, theo chiến lược/rủi ro. |
| Bằng chứng | Kết quả tái hiện nguyên trạng. | Kết quả test các hành vi liên quan. |

Cùng một test có thể đóng góp bằng chứng cho cả hai hoạt động, nhưng báo cáo phải nói rõ mục tiêu. Retest PASS không tự động nghĩa regression PASS.

## 20. Chọn regression scope theo tác động của fix

Với BUG-204, fix có thể chạm tới toán tử so sánh ngưỡng, eligibility rule, service quote, UI mapping và cache. Chọn test theo rủi ro, không chỉ chạy lại happy path.

### 20.1. Ma trận regression minh họa

| ID | Dữ liệu/điều kiện | Expected theo rule minh họa | Mục tiêu |
|---|---|---|---|
| REG-01 | Subtotal 490.000 VND, `SAVE10` | Không đủ điều kiện; không giảm | Ngay dưới biên. |
| REG-02 | Subtotal 500.000 VND, `SAVE10` | Giảm 50.000, payable 450.000 | Đúng biên, retest gốc. |
| REG-03 | Subtotal 510.000 VND, `SAVE10` | Giảm 51.000, payable 459.000 | Ngay trên biên. |
| REG-04 | Subtotal 800.000 VND, `SAVE10` | Giảm 80.000, payable 720.000 | Chạm giới hạn cap. |
| REG-05 | Subtotal 900.000 VND, `SAVE10` | Giảm 80.000, payable 820.000 | Không vượt cap. |
| REG-06 | Coupon hết hạn | Không áp dụng, error đúng | Rule thời gian. |
| REG-07 | Item không đủ điều kiện | Subtotal eligible tính đúng | Eligibility. |
| REG-08 | Coupon quota hết | Không áp dụng, không side effect | Rule quota. |
| REG-09 | Hai request quote lặp | Không tạo order/payment từ preview | Idempotency/side effect. |
| REG-10 | Browser và locale được hỗ trợ | Số tiền, thông báo hiển thị đúng | UI mapping/format. |

Giá trị trong bảng dựa trên quy tắc minh họa, không suy diễn logic thuế/phí/rounding của một sản phẩm thật.

### 20.2. Các lớp kiểm thử nên cân nhắc

- **Unit/service:** rule ngưỡng, cap, discount arithmetic, eligible subtotal.
- **API/contract:** quote request/response và error semantics.
- **Integration:** rule config, cache, database/promotion store.
- **UI:** form coupon, message, tổng tiền, loading/error states.
- **E2E:** một journey checkout có coupon theo phạm vi quan trọng.
- **Security:** quyền sử dụng coupon theo account/tenant khi có rủi ro.

Không cần kiểm tra mọi tổ hợp ở UI. Đặt đa số biến thể rule ở lớp thấp đủ chứng minh; dùng E2E cho luồng có hậu quả lớn.

### 20.3. Báo cáo phạm vi và giới hạn

Đối với mỗi test liên quan, ghi:
- Đã chạy hay chưa.
- Trạng thái PASS/FAIL/BLOCKED.
- Build và environment.
- Test data.
- Lý do chọn test.
- Phần chưa kiểm tra và residual risk.

Regression PASS trong phạm vi đã chạy không chứng minh mọi hành vi không liên quan đều an toàn.

## 21. PASS, FAIL, BLOCKED, INCONCLUSIVE và NOT RUN

| Trạng thái | Khi dùng | Ví dụ |
|---|---|---|
| **PASS** | Chạy đúng điều kiện, observation đáp ứng expected. | Quote áp giảm 50.000 ở đúng ngưỡng trên build fix. |
| **FAIL** | Chạy được và thấy sai lệch. | Quote vẫn từ chối `SAVE10` tại 500.000. |
| **BLOCKED** | Không thể chạy/xác nhận vì điều kiện bên ngoài mục tiêu chưa đạt. | Build fix chưa deploy hoặc fixture unavailable. |
| **INCONCLUSIVE** | Có thực thi nhưng evidence không đủ để kết luận. | Trace thiếu phần side effect, data state thay đổi giữa chừng. |
| **NOT RUN** | Chưa thực hiện test. | Regression mobile chưa chạy. |

Không gộp BLOCKED, NOT RUN hoặc INCONCLUSIVE thành PASS. Nếu CI retry một test flaky rồi PASS, vẫn cần giữ attempt đầu và điều tra nguyên nhân biến động.

### 21.1. Có khi nào một test FAIL vì test script?

Có. Khi assertion sai so với requirement, fixture sai hoặc locator không tìm được element do selector quá giòn, failure có thể là test defect. Triage phân loại bằng evidence, rồi sửa test và chạy lại. Không tự kết luận sản phẩm sai khi chỉ biết runner báo đỏ.

## 22. Khi nào reopen, khi nào tạo defect mới?

**Reopen defect gốc** khi:
- Cùng failure vẫn xảy ra trên build được báo có fix.
- Rule/behavior gốc chưa đạt trong phạm vi đã cam kết.
- Fix chỉ giải quyết một phần, vẫn còn sai lệch cốt lõi.
- Evidence mới liên quan trực tiếp defect chưa được xử lý triệt để.

**Tạo defect mới và liên kết** khi:
- Fix đã giải quyết failure gốc nhưng làm hỏng behavior khác.
- Có root cause hoặc requirement khác có thể theo dõi riêng.
- Regression mới cần severity/owner/scope riêng.
- Một lỗi khác xuất hiện cùng thời điểm nhưng không phải tái phát failure gốc.

Ví dụ:
- Gốc: subtotal 500.000 không giảm; sau fix vẫn không giảm → reopen BUG-204.
- Gốc đã giảm đúng 50.000, nhưng coupon hết hạn vẫn được áp → mở BUG-219, liên kết regression với fix.
- Gốc giảm đúng, nhưng trang mobile mất nút Áp dụng → mở UI defect mới, liên kết PR.

Triage quyết định khi ranh giới không rõ; luôn giữ lịch sử và evidence thay vì gộp tùy tiện.

## 23. Điều kiện đóng báo lỗi

Không có một trạng thái “Fixed” duy nhất đủ cho mọi workflow. Trước khi đề nghị Closed, xác minh:

1. Fix đã được triển khai lên build xác định.
2. Retest đúng scenario gốc đã PASS.
3. Expected/actual và side effect được ghi rõ.
4. Evidence mới gắn với build, run, môi trường và fixture.
5. Regression liên quan đã chạy và kết quả được đánh giá.
6. Các test BLOCKED/NOT RUN và residual risk đã công bố.
7. Nếu có defect mới, đã tạo và liên kết.
8. Người có quyền xác nhận đóng theo workflow đã review.
9. Không có gate đặc biệt khác theo security/compliance/release policy.
10. Decision và ngày/giờ đóng có thể truy xuất.

### 23.1. Đóng defect khác với cho phép release

Một defect có thể được đóng sau khi fix được xác nhận, trong khi release vẫn bị chặn bởi defect khác. Ngược lại, tổ chức có thể chấp nhận một defect chưa sửa để release trong phạm vi có thẩm quyền. Quyết định chấp nhận rủi ro không phải bằng chứng defect đã được sửa; không nên đổi trạng thái thành Fixed chỉ để qua release gate.

## 24. Checklist báo lỗi: đủ để người khác tái hiện

- [ ] Tiêu đề có khu vực, điều kiện và sai lệch cụ thể?
- [ ] Có test basis/requirement/contract cho expected?
- [ ] Build, commit, config và environment được định danh?
- [ ] Role/account và fixture là dữ liệu test an toàn?
- [ ] Precondition có thể chuẩn bị lại?
- [ ] Các bước ngắn, tuần tự, xác định?
- [ ] Expected và actual được tách riêng?
- [ ] Số liệu có đơn vị và rule tính rõ?
- [ ] Có tần suất tái hiện với số lần thử?
- [ ] Evidence liên kết đúng request/trace/test run?
- [ ] Screenshot/log/response đã loại secret và PII?
- [ ] Severity và priority được đánh giá độc lập?
- [ ] Có impact, workaround và liên kết ticket liên quan?
- [ ] Root cause chưa biết được ghi là giả thuyết?

## 25. Checklist xác nhận fix và đóng báo lỗi

- [ ] Fix commit/PR đã được cung cấp?
- [ ] Build chứa fix đã deploy và được kiểm chứng?
- [ ] Dữ liệu ban đầu được reset đúng?
- [ ] Chạy lại nguyên scenario gây failure?
- [ ] Expected/actual mới được ghi?
- [ ] State và side effect được xác minh theo contract?
- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE có căn cứ?
- [ ] Giữ evidence trước/sau và lịch sử các attempt?
- [ ] Regression scope được chọn theo change/risk?
- [ ] Các regression test có kết quả và evidence?
- [ ] Test chưa chạy và residual risk được công bố?
- [ ] Cùng defect tồn tại thì reopen, lỗi mới thì liên kết?
- [ ] Người được phân quyền đã xác nhận điều kiện đóng?

## 26. Mẫu sao chép: defect report

Dùng mẫu sau và thay các placeholder bằng thông tin của hệ thống được kiểm thử. Không để trống thông tin quan trọng rồi đánh dấu “reproducible”.

~~~text
DEFECT ID:
TITLE:
REPORTED BY / DATE:
RELATED TEST CASE:
TEST BASIS / REQUIREMENT:

ENVIRONMENT:
- Environment / base URL:
- UI build:
- Service build:
- Commit / artifact digest:
- Browser / OS / locale / timezone:
- Feature flags / configuration:
- Relevant dependencies:

PRECONDITIONS:
- Account alias / role:
- Test data / fixture:
- Initial state:
- Setup / reset procedure:

STEPS TO REPRODUCE:
1.
2.
3.

EXPECTED RESULT:
- Expected behavior:
- Source of expectation:
- Expected state / side effect:

ACTUAL RESULT:
- Observed behavior:
- Error / response details:
- Actual state / side effect:

REPRODUCIBILITY:
- Attempts / failures:
- Conditions / timing:
- Different cases already tried:

IMPACT / SCOPE:
SEVERITY (proposed):
PRIORITY (proposed):
WORKAROUND (verified?):

EVIDENCE:
- Screenshot/video:
- Sanitized request/response:
- Request/correlation/event ID:
- Logs/trace:
- Test run ID:

TRIAGE:
- Classification:
- Owner:
- Related/duplicate issues:
- Root-cause hypothesis (if any, marked as hypothesis):
- Next action:
~~~

### 26.1. Mẫu tiếp nhận fix và retest

~~~text
DEFECT ID:
FIX PR / COMMIT:
FIX BUILD / ARTIFACT:
DEPLOYMENT / ENVIRONMENT:
RETEST EXECUTION ID:
TESTER / DATE:

ORIGINAL PRECONDITIONS:
STEPS EXECUTED:
EXPECTED:
ACTUAL:
STATE / SIDE EFFECT CHECK:
RESULT: PASS / FAIL / BLOCKED / INCONCLUSIVE

EVIDENCE (NEW):
- Build/deployment confirmation:
- Screenshot/response/trace:
- Test run link:

REGRESSION SCOPE:
- Tests run and outcomes:
- Tests blocked/not run:
- Risks/limitations:

DISPOSITION:
- Close / Reopen / New linked defect / Needs information
- Decision owner:
- Next action / due date:
~~~

## 27. Bài tập thực hành: từ lời nhắn mơ hồ đến báo lỗi có thể xác nhận

### Tình huống

Trong một môi trường QA, tester viết:

> “Coupon bị lỗi lúc checkout. Hôm qua được, hôm nay không. Dev sửa nhanh vì sắp release.”

Nhóm phát triển cung cấp thêm dữ kiện:
- Rule `SAVE10` giảm 10% nếu eligible subtotal từ 500.000 VND; cap 80.000 VND.
- UI build `web-3.4.0-rc.2`, pricing service `pricing-3.4.0-rc.2`.
- Tài khoản synthetic có giỏ đúng 500.000 VND, không có phí.
- Response quote trả `eligible=false` và `discount=0`.
- Tester thử 10 lần, cả 10 lần đều sai.
- Bản sửa sẽ ở `pricing-3.4.0-rc.3`.
- Có hai test khác: một test 490.000 VND, một test 800.000 VND.

### Yêu cầu

1. Viết lại tiêu đề theo mẫu khu vực + điều kiện + actual.
2. Liệt kê những trường môi trường/build còn thiếu cần xác minh.
3. Viết preconditions và 5 bước tái hiện tối thiểu.
4. Tính expected discount/payable ở subtotal 500.000 VND.
5. Viết actual result không phỏng đoán root cause.
6. Chọn severity và priority đề xuất, giải thích.
7. Chọn evidence an toàn và hữu ích.
8. Mô tả các khả năng triage nếu kết quả khác nhau trên build khác.
9. Viết kế hoạch retest trên `pricing-3.4.0-rc.3`.
10. Bổ sung ít nhất 5 regression cases, gồm dưới/đúng/trên biên và cap.
11. Quyết định khi nào reopen, tạo defect mới hoặc close.
12. Viết retest record ngắn nếu build mới trả đúng 50.000 VND discount.

### 27.1. Gợi ý đáp án

- Title: `[Checkout] Giỏ đủ đúng 500.000 VND bị từ chối mã SAVE10`.
- Cần xác minh environment ID, commit/digest, deployment, feature flags, browser/locale, fixture và test run ID.
- Preconditions: tài khoản hợp lệ, hai item đủ điều kiện tổng 500.000, coupon active, không có phí/discount khác.
- Các bước: reset giỏ → thêm item → mở checkout → nhập mã → Apply và đọc UI/API.
- Expected discount 50.000; payable 450.000. Actual discount 0; payable 500.000; `eligible=false`.
- Severity có thể Major/S2 do mất ưu đãi hợp lệ; priority P1 nếu campaign sắp phát hành. Triage quyết định theo thang chính thức.
- Evidence: screenshot, sanitized quote response, correlation ID, build, BR-PROMO-17 và 10/10 attempts.
- Nếu chỉ xảy ra ở build cũ nhưng hết ở build mới, cần xác minh fix, config và lịch sử thay đổi; không tự đóng trước retest.
- Retest: xác nhận rc.3 deploy, reset fixture, chạy đúng 5 bước, so expected/actual và lưu response mới.
- Regression: 490.000, 500.000, 510.000, 800.000, 900.000, coupon hết hạn, không đủ điều kiện, API/UI consistency.
- Nếu cùng failure vẫn có: reopen. Nếu fix tạo lỗi cap ở 900.000: tạo linked defect. Nếu retest PASS và regression/risk evidence đạt điều kiện: đề nghị close.
- Ghi retest PASS chỉ cho scenario được chạy; phạm vi chưa thử vẫn phải nêu.

## 28. Ghi nhớ và áp dụng vào dự án

**Báo lỗi có thể tái hiện phải biến một observation thành một phép kiểm tra lặp lại được.** Hãy ghi đúng build và môi trường, tạo precondition rõ, viết các bước tối thiểu, nêu expected theo rule và actual bằng số liệu/bằng chứng. Tần suất và severity giúp đánh giá rủi ro, còn priority được quyết định trong bối cảnh công việc. Hãy tách observation khỏi giả thuyết nguyên nhân.

**Xác nhận sau sửa là một hoạt động kiểm thử thực sự.** Phải chạy lại điều kiện gây failure trên build chứa fix, kiểm tra state/side effect, lưu evidence mới và chọn regression theo thay đổi. Đừng đóng chỉ vì PR merge hoặc thông báo “Fixed”; cũng đừng dùng BLOCKED/NOT RUN như PASS. Việc reopen, tạo defect mới, đóng hay chấp nhận rủi ro cần đúng workflow và thẩm quyền.

Trước khi gửi hoặc đóng một bug report, hãy tự hỏi: **“Một người không tham gia lần test ban đầu có thể tái tạo sai lệch trên đúng build, xác minh bản sửa và hiểu rõ phần hành vi nào còn chưa được kiểm tra không?”**
