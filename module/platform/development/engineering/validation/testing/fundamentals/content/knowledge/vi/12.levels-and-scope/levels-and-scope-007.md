# Kiểm thử E2E theo một hành trình xuyên suốt

**Chương:** Cấp độ và phạm vi  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích kiểm thử đầu-cuối (end-to-end testing, E2E) và nhận diện một hành trình nghiệp vụ xuyên qua các thành phần liên quan.
2. Chọn hành trình E2E có giá trị dựa trên nhu cầu người dùng, rủi ro và mục tiêu phát hành.
3. Xác định điểm bắt đầu, kết thúc, hệ thống tham gia, phụ thuộc, trạng thái và bất biến cần được bảo vệ.
4. Thiết kế kịch bản E2E với điều kiện trước, dữ liệu, bước thao tác, expected, điểm quan sát và cách dọn dữ liệu.
5. Chuẩn bị môi trường tích hợp, tài khoản và dữ liệu cô lập; xử lý dependency bên ngoài, tác vụ bất đồng bộ và kết quả không xác định.
6. Tổ chức E2E test sao cho ổn định, có thể chẩn đoán và phù hợp với CI, kiểm thử phát hành và theo dõi vận hành.
7. Phân biệt bằng chứng E2E với bằng chứng từ unit, component, contract và integration test; đánh giá đúng giới hạn của kết quả.

## 1. Vì sao cần kiểm thử một hành trình xuyên suốt?

Một khách hàng có thể thêm sản phẩm vào giỏ hàng thành công, áp dụng mã giảm giá thành công và mở được trang thanh toán. Tuy nhiên, khi xác nhận thanh toán, hệ thống có thể tạo giao dịch ở cổng thanh toán nhưng không lưu trạng thái đơn hàng. Giao diện vẫn hiển thị “Đang xử lý”, email xác nhận không được gửi và lịch sử mua hàng không có đơn mới.

Mỗi thành phần riêng lẻ có thể đã vượt qua unit test hoặc component test. Vấn đề nằm ở cách các thành phần phối hợp trong một luồng nghiệp vụ hoàn chỉnh.

**Kiểm thử đầu-cuối (E2E)** đánh giá hành vi của một hành trình từ điểm bắt đầu đến kết quả nghiệp vụ cuối cùng, qua những thành phần và ranh giới cần thiết của hệ thống tích hợp. Một E2E test thường kiểm tra cách người dùng hoặc hệ thống bên ngoài khởi tạo hành động, cách sản phẩm phối hợp các thành phần và kết quả cuối mà bên sử dụng có thể nhận biết.

Ví dụ hành trình mua hàng:

1. Người mua đăng nhập.
2. Tìm sản phẩm và thêm vào giỏ.
3. Áp dụng mã giảm giá.
4. Chọn địa chỉ và phương thức giao hàng.
5. Xác nhận thanh toán qua môi trường thử nghiệm.
6. Nhận trạng thái đơn hàng đã được xác nhận.
7. Mở lịch sử mua hàng và thấy đúng đơn, số tiền, trạng thái.

Hành trình này đi qua giao diện, API, dịch vụ giỏ hàng, khuyến mãi, đơn hàng, tồn kho, thanh toán, lưu trữ và có thể cả thông báo. E2E giúp phát hiện các sai lệch chỉ xuất hiện khi toàn bộ chuỗi phối hợp.

**E2E không có nghĩa là phải kiểm tra mọi chức năng, mọi tổ hợp và mọi hệ thống phụ thuộc trong một test duy nhất.** Phạm vi cần được chọn theo một hành trình có ý nghĩa, với điểm bắt đầu/kết thúc rõ ràng và các bất biến nghiệp vụ cần xác minh.

## 2. Phạm vi E2E: từ hành động khởi đầu đến kết quả nghiệp vụ

### 2.1. Xác định điểm bắt đầu và điểm kết thúc

Một hành trình phải có ranh giới cụ thể. Nếu chỉ nói “kiểm tra thanh toán”, phạm vi vẫn còn mơ hồ.

| Thành phần phạm vi | Câu hỏi cần trả lời | Ví dụ mua hàng |
|---|---|---|
| Tác nhân khởi tạo | Ai hoặc hệ thống nào bắt đầu hành trình? | Người mua đã đăng nhập |
| Điểm bắt đầu | Sự kiện nào đánh dấu hành trình bắt đầu? | Người mua mở trang sản phẩm hoặc tạo giỏ |
| Điều kiện trước | Dữ liệu, quyền và trạng thái ban đầu nào cần có? | Tài khoản hợp lệ, sản phẩm còn hàng |
| Các bước nghiệp vụ | Những hành động nào tạo nên hành trình? | Thêm giỏ, áp mã, chọn giao hàng, thanh toán |
| Hệ thống tham gia | Thành phần nào xử lý hoặc lưu dữ liệu? | Web, Order, Inventory, Promotion, Payment |
| Điểm kết thúc | Kết quả nào chứng minh mục tiêu đã đạt? | Đơn được xác nhận với đúng tổng tiền và trạng thái |
| Bằng chứng | Quan sát ở đâu để biết kết quả? | UI, API, đơn hàng, giao dịch sandbox, sự kiện |
| Dọn dẹp | Dữ liệu thử được xử lý thế nào? | Hủy đơn thử hoặc đánh dấu dữ liệu test |

Điểm kết thúc phải phản ánh kết quả nghiệp vụ, không chỉ là bước cuối cùng của giao diện. Ví dụ, bấm nút “Thanh toán” không chứng minh thanh toán thành công; cần xác minh trạng thái cuối theo hợp đồng của hệ thống.

### 2.2. Hành trình người dùng và hành trình hệ thống

Hai góc nhìn có liên quan nhưng không giống nhau:

- **Hành trình người dùng:** các bước, quyết định và phản hồi mà người dùng trải nghiệm. Ví dụ, người mua tìm sản phẩm, thêm vào giỏ và nhận xác nhận đơn.
- **Hành trình hệ thống:** các yêu cầu, sự kiện, trạng thái và trao đổi dữ liệu giữa các thành phần để tạo ra trải nghiệm đó. Ví dụ, Order Service giữ tồn kho, gọi Payment Adapter, nhận callback và phát sự kiện.

E2E test tốt liên kết được hai góc nhìn. Một luồng giao diện có thể trông đúng nhưng hệ thống ghi dữ liệu sai; một luồng backend có thể hoàn tất nhưng giao diện không thông báo cho người dùng. Cần xác định tiêu chí ở cả kết quả nghiệp vụ và trải nghiệm mà phạm vi test cam kết.

### 2.3. Không nên kéo toàn bộ hệ sinh thái vào mọi E2E test

Một hành trình có thể đi qua nhiều hệ thống bên ngoài như ngân hàng, nhà vận chuyển, email, SMS hoặc dịch vụ bản đồ. Việc kết nối tất cả trong mọi lần chạy khiến test chậm, khó ổn định và tốn chi phí.

Hãy phân biệt:

- Thành phần bắt buộc để chứng minh hành trình.
- Thành phần có thể dùng sandbox hoặc mô phỏng có kiểm soát.
- Thành phần chỉ cần kiểm tra bằng contract/integration test riêng.
- Thành phần không thuộc phạm vi của hành trình đang đánh giá.

Nếu thay gateway thật bằng sandbox, phải ghi rõ test đã xác minh tích hợp trong sandbox. Không diễn đạt kết quả đó thành bằng chứng rằng mọi hành vi của nhà cung cấp production đã được kiểm tra.

## 3. Phân biệt E2E với các cấp kiểm thử khác

Các cấp độ bổ sung cho nhau. Tên gọi cụ thể có thể khác giữa tổ chức, vì vậy nhóm nên thống nhất định nghĩa phạm vi trong dự án.

| Cấp độ | Phạm vi chính | Ví dụ | Giá trị nổi bật |
|---|---|---|---|
| Unit | Một hàm hoặc đơn vị nhỏ | Tính giảm giá 10% | Phản hồi nhanh, khoanh vùng logic |
| Component | Một module/thành phần với dependency được kiểm soát | Order Service xử lý trạng thái đơn | Kiểm tra trách nhiệm của thành phần |
| Integration | Tương tác giữa một số thành phần | Order Service ghi DB và phát event | Phát hiện lỗi hợp đồng, mapping, giao tiếp |
| System | Hệ thống tích hợp theo yêu cầu hệ thống | Kiểm tra chức năng và hiệu năng của ứng dụng mua hàng | Đánh giá hành vi sản phẩm ở phạm vi hệ thống |
| End-to-end | Một hành trình hoàn chỉnh qua các ranh giới liên quan | Từ chọn sản phẩm đến đơn được xác nhận | Xác minh kết quả nghiệp vụ xuyên suốt |
| Acceptance | Sự phù hợp với nhu cầu và tiêu chí chấp nhận của bên liên quan | Người mua hoàn tất luồng đặt hàng theo quy tắc kinh doanh | Hỗ trợ quyết định chấp nhận sản phẩm |

E2E thường có phạm vi rộng hơn integration test và có thể trùng một phần với system/acceptance test. Tuy nhiên, **E2E nhấn mạnh tính hoàn chỉnh của hành trình và kết quả cuối**, trong khi integration tập trung vào sự tương tác giữa các thành phần cụ thể.

### 3.1. Vì sao không thể chỉ dùng E2E?

E2E test thường:

- Chạy chậm hơn unit/component test.
- Cần môi trường và dữ liệu tích hợp.
- Có nhiều dependency và điểm lỗi.
- Khó xác định thành phần gây failure nếu thiếu log/trace.
- Dễ flaky nếu dựa vào thời gian, trạng thái dùng chung hoặc nhà cung cấp không ổn định.
- Tốn công bảo trì khi giao diện hoặc luồng thay đổi.

Nếu mọi quy tắc đều được kiểm tra qua E2E, nhóm có thể có một bộ test chậm và khó chẩn đoán mà vẫn bỏ sót giá trị biên. Hãy kiểm tra logic chi tiết ở cấp thấp, hợp đồng ở cấp tích hợp và giữ E2E cho một số hành trình có rủi ro/giá trị cao.

## 4. Chọn hành trình E2E đáng kiểm tra

Không phải mọi luồng người dùng đều có giá trị ngang nhau. Nên ưu tiên hành trình có tác động trực tiếp tới mục tiêu sản phẩm, dữ liệu hoặc quyền lợi người dùng.

### 4.1. Tiêu chí lựa chọn

| Tiêu chí | Câu hỏi | Ví dụ ưu tiên |
|---|---|---|
| Giá trị nghiệp vụ | Hành trình có tạo ra kết quả cốt lõi không? | Đặt hàng, chuyển tiền, đăng ký khóa học |
| Mức sử dụng | Có nhiều người dùng thực hiện không? | Đăng nhập, tìm kiếm, thanh toán |
| Tác động khi hỏng | Có mất tiền, dữ liệu, quyền truy cập hoặc cơ hội không? | Thanh toán, xác nhận ghi danh |
| Phụ thuộc | Có đi qua nhiều hệ thống hoặc ranh giới dễ lỗi không? | Payment gateway, kho, webhook |
| Lịch sử defect | Luồng có từng gây sự cố hoặc regression không? | Retry thanh toán, áp mã giảm giá |
| Khả năng phát hiện | Failure có dễ được nhận ra trước khi ảnh hưởng người dùng không? | Đơn tạo nhưng không gửi xác nhận |
| Khả năng phục hồi | Có thể rollback hoặc sửa dữ liệu dễ không? | Giao dịch tài chính khó hoàn tác |

Một cách xếp hạng đơn giản là chấm khả năng xảy ra và mức tác động, sau đó bổ sung tần suất sử dụng, độ phức tạp và chi phí phục hồi. Điểm số chỉ giúp thảo luận thứ tự, không thay thế quyết định của người chịu trách nhiệm sản phẩm.

### 4.2. Chọn một tập hành trình nhỏ nhưng có ý nghĩa

Ví dụ một cửa hàng trực tuyến có thể chọn:

1. **Mua hàng thành công:** người mua đặt hàng và nhận xác nhận.
2. **Thanh toán bị từ chối:** đơn không bị đánh dấu PAID, người mua nhận thông báo phù hợp.
3. **Hết hàng trong lúc checkout:** không tạo đơn vượt tồn kho.
4. **Áp dụng khuyến mãi:** tổng tiền và điều kiện mã chính xác.
5. **Hủy đơn:** trạng thái, tồn kho và hoàn tiền được xử lý theo quy tắc.

Không cần gộp cả năm hành trình vào một test. Mỗi hành trình nên có mục tiêu và điểm kết thúc riêng để failure dễ hiểu.

### 4.3. Phân biệt luồng chính và luồng ngoại lệ

Luồng thành công thường là điểm bắt đầu tốt, nhưng không đủ để đánh giá toàn bộ hành trình. Với mỗi hành trình quan trọng, hãy hỏi:

- Người dùng bị từ chối vì điều kiện nghiệp vụ nào?
- Dependency timeout hoặc trả kết quả không rõ thì sao?
- Người dùng gửi lại yêu cầu có tạo tác động trùng không?
- Người dùng rời trang giữa chừng thì trạng thái ra sao?
- Có callback hoặc event đến trễ/sai thứ tự không?
- Có thể tiếp tục hoặc phục hồi hành trình sau lỗi không?

Không cần tự động hóa mọi biến thể ở E2E. Chọn ngoại lệ có rủi ro cao và kiểm tra phần còn lại ở cấp thấp hơn.

## 5. Căn cứ, bất biến và tiêu chí thành công của hành trình

Trước khi viết test, xác định căn cứ nào quyết định hành vi đúng:

- Yêu cầu nghiệp vụ và acceptance criteria.
- User journey, use case và quy tắc trạng thái.
- API/event contract và sơ đồ thành phần.
- Mô hình dữ liệu và các ràng buộc.
- Quy tắc bảo mật, quyền riêng tư và phân quyền.
- SLA/SLO, yêu cầu hiệu năng và phục hồi.

### 5.1. Xác định bất biến nghiệp vụ

**Bất biến (invariant)** là điều phải luôn đúng trong phạm vi quy tắc đã thống nhất, kể cả khi luồng trải qua nhiều thành phần.

Ví dụ với mua hàng:

- Tổng tiền đơn hàng bằng tiền hàng trừ giảm giá cộng phí và thuế theo quy tắc.
- Không có hai giao dịch charge thành công cho cùng một thao tác thanh toán.
- Đơn chỉ chuyển PAID khi có xác nhận hợp lệ.
- Số lượng đã giữ không vượt tồn kho có thể bán.
- Người dùng chỉ truy cập dữ liệu thuộc quyền của mình.
- Sự kiện OrderPaid chỉ được phát khi điều kiện chuyển trạng thái đã thỏa.

Các bất biến thường có giá trị hơn việc kiểm tra một thông báo đơn lẻ, vì chúng bảo vệ kết quả xuyên suốt nhiều thành phần.

### 5.2. Xác định tiêu chí thành công có thể quan sát

Tránh tiêu chí chung chung như “đặt hàng thành công”. Hãy cụ thể hóa:

| Tiêu chí | Cách quan sát |
|---|---|
| Đơn được tạo | Mã đơn hợp lệ xuất hiện trong response và lịch sử mua |
| Tổng tiền đúng | Đối chiếu UI, API và bản ghi đơn theo công thức đã duyệt |
| Thanh toán đúng | Transaction sandbox có trạng thái cuối tương ứng |
| Không charge trùng | Chỉ có một giao dịch thành công cho cùng idempotency key |
| Tồn kho nhất quán | Số lượng giữ/trừ theo đúng quy tắc |
| Thông báo phù hợp | Email thử hoặc event được tạo theo hợp đồng |
| Quyền truy cập đúng | Tài khoản khác không xem được đơn |

Không phải mọi tiêu chí đều cần truy vấn trực tiếp database trong một E2E black-box. Có thể dùng API công khai, giao diện, báo cáo kiểm thử hoặc observability được cấp quyền. Nếu cần kiểm tra trạng thái nội bộ để xác minh bất biến, hãy nêu rõ đó là điểm quan sát bổ sung và dùng quyền phù hợp.

### 5.3. Làm rõ expected trước khi tự động hóa

Nếu tài liệu nói “thanh toán hoàn tất” nhưng không định nghĩa trạng thái nào được xem là cuối, không thể tự đoán rằng HTTP 200 là thành công. Cần làm rõ trạng thái giao dịch, callback, đối soát và điều kiện chuyển đơn. Expected mơ hồ sẽ làm E2E test trở thành một script thao tác mà không có oracle đáng tin cậy.

## 6. Thiết kế kịch bản E2E

Một kịch bản tốt cần đủ thông tin để người khác chạy lại và hiểu kết quả.

### 6.1. Cấu trúc cơ bản

| Thành phần | Nội dung |
|---|---|
| ID / tên | Mã duy nhất và hành trình cần kiểm tra |
| Mục tiêu | Rủi ro hoặc giá trị nghiệp vụ cần bảo vệ |
| Căn cứ | Requirement/AC/contract và phiên bản |
| Tác nhân | Vai trò người dùng hoặc hệ thống khởi tạo |
| Tiền điều kiện | Tài khoản, trạng thái, quyền và dữ liệu nền |
| Hành trình | Các bước chính theo thứ tự |
| Dependency | Dịch vụ thật, sandbox hoặc test double |
| Expected | Kết quả cuối và các bất biến |
| Điểm quan sát | UI, API, event, DB, log, metric hoặc trace |
| Bằng chứng | Screenshot, response, transaction ID, trace ID |
| Cleanup | Cách hủy, hoàn tác hoặc dọn dữ liệu thử |

### 6.2. Chia hành trình thành các mốc có thể kiểm tra

Một hành trình dài nên có checkpoint ở các mốc nghiệp vụ quan trọng:

1. Giỏ hàng được tạo với sản phẩm và số lượng đúng.
2. Giá và khuyến mãi được tính đúng.
3. Đơn được tạo ở trạng thái chờ thanh toán.
4. Thanh toán được xác nhận theo hợp đồng.
5. Đơn chuyển sang trạng thái cuối đúng.
6. Lịch sử mua và thông báo phản ánh cùng kết quả.

Checkpoint giúp khoanh vùng khi failure xuất hiện. Tuy nhiên, không nên biến mỗi checkpoint thành một assertion phụ thuộc chi tiết nội bộ không được hợp đồng cam kết.

### 6.3. Mô hình hóa luồng bằng sơ đồ

~~~mermaid
flowchart TD
    A["Người mua đăng nhập"] --> B["Chọn sản phẩm"]
    B --> C["Thêm vào giỏ"]
    C --> D["Áp dụng mã và tính tổng"]
    D --> E["Chọn giao hàng"]
    E --> F["Tạo đơn ở trạng thái chờ"]
    F --> G["Khởi tạo thanh toán sandbox"]
    G --> H{"Kết quả gateway"}
    H -->|APPROVED| I["Xác nhận thanh toán"]
    H -->|PENDING| J["Giữ trạng thái chờ"]
    H -->|DECLINED| K["Thông báo từ chối"]
    I --> L["Đơn PAID / xác nhận đơn"]
    L --> M["Lịch sử mua và thông báo"]
~~~

Sơ đồ minh họa các nhánh quan trọng. Một bộ E2E nên tách hành trình thành công, pending và declined thành các test độc lập nếu chúng có tiêu chí kết thúc khác nhau.

## 7. Chuẩn bị môi trường E2E

E2E cần môi trường tích hợp có đủ thành phần để hành trình hoạt động. Môi trường không nhất thiết giống production hoàn toàn, nhưng các khác biệt phải được biết và đánh giá.

### 7.1. Những thành phần thường cần

- Frontend hoặc client đang được kiểm thử.
- API gateway và các dịch vụ nội bộ liên quan.
- Database, cache và message broker theo kiến trúc.
- Dependency bên ngoài ở sandbox hoặc môi trường thử nghiệm được phép.
- Dữ liệu và tài khoản test.
- Hệ thống log, metric, trace và công cụ thu thập artifact.
- Cấu hình feature flag, endpoint và credential đúng môi trường.

### 7.2. Ma trận môi trường

| Môi trường | Mục tiêu | Giới hạn cần ghi nhận |
|---|---|---|
| Local / developer | Phát triển và kiểm tra hành trình rút gọn | Có thể dùng nhiều fake/mock, không đại diện tích hợp thật |
| Integration | Kiểm tra các dịch vụ nội bộ phối hợp | Dữ liệu và tải có thể nhỏ hơn production |
| Staging | Kiểm tra hành trình gần cấu hình phát hành | Có thể khác quota, dữ liệu và latency của nhà cung cấp |
| Sandbox bên ngoài | Xác minh giao thức và luồng nhà cung cấp mô phỏng | Không chứng minh mọi hành vi production |
| Production | Quan sát và kiểm tra an toàn đã được duyệt | Tránh tạo giao dịch, dữ liệu hoặc tải gây tác động thật |

### 7.3. Cấu hình phải được kiểm soát

Ghi lại:

- Phiên bản build của từng thành phần liên quan.
- API/schema version.
- Endpoint và chế độ sandbox/production.
- Timeout, retry, feature flag.
- Tài khoản và quyền test.
- Múi giờ, locale và đồng hồ.
- Dữ liệu khởi tạo và cơ chế cleanup.

Một E2E test có thể thất bại vì các dịch vụ chạy các phiên bản không tương thích. Khi điều tra, cần xác định build của toàn chuỗi chứ không chỉ build giao diện.

## 8. Dữ liệu và tính cô lập giữa các lần chạy

### 8.1. Dữ liệu E2E cần có vòng đời

Dữ liệu dùng trong hành trình phải được tạo, nhận diện, sử dụng và dọn dẹp có kiểm soát.

Một cách thực hiện:

1. Tạo tài khoản test hoặc chọn tài khoản trong namespace riêng.
2. Tạo sản phẩm/đơn hàng/khuyến mãi thử với ID duy nhất cho lần chạy.
3. Ghi lại ID và trạng thái ban đầu.
4. Thực hiện hành trình.
5. Thu thập bằng chứng.
6. Hủy đơn, hoàn tác reservation hoặc đánh dấu dữ liệu thử theo quy trình.

Không nên dùng một tài khoản hoặc giỏ hàng dùng chung cho nhiều test chạy song song nếu chúng có thể thay đổi cùng trạng thái.

### 8.2. Tạo dữ liệu theo mục tiêu

| Kịch bản | Dữ liệu cần chuẩn bị |
|---|---|
| Mua hàng thành công | Tài khoản hợp lệ, sản phẩm còn hàng, địa chỉ thử, phương thức thanh toán sandbox |
| Mã giảm giá hợp lệ | Mã còn hiệu lực, điều kiện tiền hàng đạt, giới hạn chưa dùng hết |
| Thanh toán bị từ chối | Token/phương thức sandbox tạo kết quả DECLINED theo tài liệu thử |
| Đơn đang chờ | Gateway sandbox trả PENDING hoặc callback được kiểm soát |
| Hết hàng | Sản phẩm có tồn kho bằng 0 hoặc đã được giữ hết |
| Người dùng không có quyền | Tài khoản khác chủ đơn, quyền không đủ |

Dữ liệu phải được chuẩn bị theo căn cứ và môi trường. Không nên giả định một mã thử hoặc số thẻ giả lập hoạt động giống nhau ở mọi nhà cung cấp.

### 8.3. Chạy song song an toàn

Để tránh test tranh chấp dữ liệu:

- Dùng ID duy nhất cho mỗi run.
- Dùng namespace, tenant hoặc tài khoản riêng nếu hệ thống hỗ trợ.
- Không tái sử dụng đơn hàng đã thanh toán hoặc trạng thái đã kết thúc.
- Tránh phụ thuộc thứ tự test.
- Đảm bảo cleanup không xóa dữ liệu của test khác.
- Nếu kiểm tra cạnh tranh đồng thời, tạo một test chuyên biệt có điều kiện và kỳ vọng rõ.

### 8.4. Không để cleanup che giấu failure

Cleanup nên chạy kể cả khi test thất bại, nhưng phải giữ lại bằng chứng trước khi dọn. Với giao dịch tài chính hoặc side effect bên ngoài, chỉ cleanup theo cơ chế sandbox/được cho phép; không tự tạo thao tác hoàn tiền hoặc xóa dữ liệu production.

## 9. Tương tác với dependency và tác vụ bất đồng bộ

Một hành trình E2E thường có các bước không hoàn tất ngay:

- Gateway xử lý thanh toán và gửi webhook.
- Message broker chuyển event đến consumer.
- Email provider nhận yêu cầu gửi thư.
- Job nền cập nhật trạng thái hoặc giải phóng reservation.

### 9.1. Chờ theo điều kiện, không chờ cố định

Không nên dùng lệnh chờ cố định 10 giây như bằng chứng rằng một event chắc chắn đã được xử lý. Thay vào đó:

- Chờ điều kiện có ý nghĩa như trạng thái đơn đã chuyển sang PAID.
- Có deadline tối đa theo yêu cầu hoặc timeout test.
- Khi hết hạn, ghi trạng thái cuối và trace để chẩn đoán.
- Dùng polling có khoảng nghỉ hợp lý hoặc cơ chế chờ event.

Ví dụ pseudocode:

~~~text
deadline = now + 30 seconds
while now < deadline:
    order = read_order(order_id)
    if order.status == "PAID":
        assert order.payment_id is present
        PASS
    wait_for_short_interval()

FAIL: order did not reach PAID before deadline
record order state, event IDs and trace
~~~

Giá trị 30 giây chỉ là ví dụ; thời hạn thực tế phải dựa trên SLA/SLO và đặc tính môi trường.

### 9.2. Timeout không chứng minh giao dịch thất bại

Nếu gateway đã xử lý charge nhưng phản hồi bị mất, việc gửi lại một yêu cầu mới có thể tạo charge trùng. E2E cần xác minh hệ thống tra cứu/đối soát hoặc retry cùng idempotency key theo hợp đồng.

Một test an toàn nên dùng sandbox và quan sát:

- Số giao dịch thành công.
- Idempotency key.
- Trạng thái đơn và giao dịch.
- Callback đã nhận.
- Sự kiện phát ra và side effect.

### 9.3. Dependency bên ngoài

Chọn cách xử lý theo mục tiêu:

- Dùng sandbox khi cần kiểm tra giao thức và luồng thực do nhà cung cấp mô phỏng.
- Dùng test double khi cần tạo lỗi hiếm hoặc kiểm soát chính xác thứ tự.
- Dùng contract test để xác minh hai phía tuân thủ hợp đồng.
- Ghi rõ phần chưa được xác minh nếu sandbox không mô phỏng được một tình huống.

Không dùng E2E production để thử charge thật, gửi tin nhắn thật hoặc gây lỗi dependency khi chưa có phê duyệt và phương án kiểm soát tác động.

## 10. Tự động hóa E2E

### 10.1. Khi nào nên tự động hóa?

Tự động hóa phù hợp khi:

- Hành trình quan trọng, ổn định và có expected rõ.
- Cần chạy lặp lại ở mỗi lần phát hành hoặc trên CI.
- Dữ liệu và môi trường có thể chuẩn bị/cô lập.
- Kết quả có thể quan sát bằng giao diện, API hoặc trạng thái nghiệp vụ.
- Chi phí bảo trì hợp lý so với giá trị phát hiện failure.

Không nên tự động hóa ngay một hành trình còn thay đổi liên tục, chưa có test oracle hoặc phụ thuộc vào dữ liệu production khó kiểm soát. Có thể khám phá thủ công trước rồi tự động hóa phần đã ổn định.

### 10.2. Nguyên tắc viết E2E test dễ bảo trì

- Dùng locator ổn định dựa trên role, label hoặc test ID có chủ đích.
- Tránh selector phụ thuộc sâu vào cấu trúc DOM hoặc vị trí hiển thị.
- Không dùng sleep dài; chờ điều kiện với deadline.
- Giữ test độc lập và dữ liệu riêng.
- Dùng helper/page object khi chúng làm rõ thao tác nghiệp vụ, không che giấu logic.
- Ghi artifact khi thất bại: screenshot, video nếu phù hợp, console/network log, trace.
- Không hard-code credential hoặc secret trong mã nguồn.
- Tách test setup qua API khi phù hợp, nhưng vẫn thực hiện hành trình người dùng cần kiểm tra.

### 10.3. Ví dụ pseudocode E2E

Ví dụ sau minh họa một kịch bản bằng phong cách Playwright. Tên locator và API chỉ mang tính minh họa; dự án thực tế phải dùng selector, hợp đồng và fixture của ứng dụng.

~~~typescript
test("buyer completes an order with a valid discount", async ({ page, request }) => {
  const runId = createUniqueRunId();
  const buyer = await createTestBuyer(request, runId);
  const product = await createAvailableProduct(request, runId);

  await page.goto("/login");
  await page.getByLabel("Email").fill(buyer.email);
  await page.getByLabel("Password").fill(buyer.password);
  await page.getByRole("button", { name: "Sign in" }).click();

  await page.goto("/products/" + product.id);
  await page.getByRole("button", { name: "Add to cart" }).click();
  await page.goto("/cart");
  await page.getByLabel("Discount code").fill("GIAM10");
  await page.getByRole("button", { name: "Apply" }).click();

  await expect(page.getByTestId("discount-amount")).toHaveText("20,000");
  await page.getByRole("button", { name: "Checkout" }).click();
  await completeCheckoutWithSandboxPayment(page);

  await expect(page.getByTestId("order-status")).toHaveText("Paid");
  const orderId = await page.getByTestId("order-id").textContent();
  const order = await readOrder(request, orderId);
  expect(order.status).toBe("PAID");

  await cleanupTestRun(request, runId);
});
~~~

Trong test thực tế, cleanup nên nằm trong cơ chế finally/fixture teardown để vẫn chạy khi assertion thất bại; ví dụ rút gọn trên chỉ thể hiện ý tưởng luồng. Nếu thanh toán sandbox tạo giao dịch cần đóng hoặc hủy riêng, fixture phải thực hiện theo API sandbox được tài liệu hóa.

### 10.4. Không biến E2E thành chuỗi thao tác mù

Script chỉ click qua các trang và kiểm tra một thông báo cuối có thể bỏ qua sai lệch ở các bước trước. Hãy thêm assertion tại những mốc nghiệp vụ trọng yếu: giá, quyền, trạng thái đơn, giao dịch và kết quả cuối. Đồng thời tránh kiểm tra quá nhiều chi tiết nội bộ khiến test gắn chặt vào implementation.

## 11. E2E cho luồng thành công và luồng lỗi

Một bộ E2E cân bằng cần có các hành trình chính và một số nhánh thất bại quan trọng.

### 11.1. Bảng kịch bản mua hàng

| ID | Hành trình | Điều kiện trọng yếu | Kết quả cuối mong đợi |
|---|---|---|---|
| E2E-ORDER-01 | Mua hàng thành công | Sản phẩm còn hàng, mã hợp lệ, gateway APPROVED | Đơn PAID, tổng tiền đúng, tồn kho được cập nhật |
| E2E-ORDER-02 | Thanh toán bị từ chối | Gateway DECLINED | Đơn không PAID, người mua nhận thông báo phù hợp |
| E2E-ORDER-03 | Thanh toán PENDING | Gateway chưa có kết quả cuối | Đơn giữ trạng thái chờ, không phát xác nhận PAID |
| E2E-ORDER-04 | Hết hàng trước khi xác nhận | Tồn kho bị thay đổi trong checkout | Không tạo đơn vượt tồn kho; thông báo đúng |
| E2E-ORDER-05 | Mã giảm giá không đủ điều kiện | Tiền hàng dưới ngưỡng | Không giảm giá; tổng tiền đúng |
| E2E-ORDER-06 | Retry sau timeout | Gateway có thể đã xử lý lần đầu | Không charge trùng; trạng thái được đối soát |
| E2E-ORDER-07 | Người dùng không có quyền xem đơn | Tài khoản khác chủ đơn | Truy cập bị từ chối, dữ liệu không bị lộ |
| E2E-ORDER-08 | Hủy đơn theo quy tắc | Đơn đủ điều kiện hủy | Trạng thái, tồn kho và hoàn tiền nhất quán |

### 11.2. Tách test theo kết quả nghiệp vụ

Không nên tạo một test khổng lồ có nhiều nhánh if để kiểm tra mọi kết quả. Mỗi hành trình có trạng thái cuối khác nhau nên thường tách thành test riêng. Điều này giúp:

- Xác định rõ test nào thất bại.
- Dữ liệu và expected dễ đọc.
- Có thể chạy lại đúng trường hợp.
- Không phụ thuộc vào thứ tự nhánh trước.
- Báo cáo CI có ý nghĩa hơn.

### 11.3. Bất biến phải được giữ xuyên suốt

Ngay cả khi kết quả là từ chối hoặc pending, một số điều vẫn phải đúng:

- Không có giao dịch charge thành công nếu gateway từ chối.
- Không có đơn PAID khi giao dịch còn PENDING.
- Không trừ tồn kho hai lần do callback hoặc retry lặp.
- Người dùng không có quyền không xem được dữ liệu đơn.
- Tổng tiền không đổi ngoài quy tắc đã duyệt.

Đây là các assertion có giá trị vì chúng kiểm tra tác động xuyên suốt, không chỉ nội dung thông báo.

## 12. Chẩn đoán failure trong một hành trình dài

Khi E2E FAIL, không nên đoán ngay thành phần gây lỗi. Hành trình đi qua nhiều ranh giới, vì vậy cần bằng chứng liên kết.

### 12.1. Dùng correlation ID và trace

Nếu mỗi request có correlation ID/trace ID, có thể theo dõi:

1. Request từ UI tới API.
2. API gọi Order Service.
3. Order Service gọi Inventory và Payment Adapter.
4. Payment Adapter giao tiếp gateway sandbox.
5. Callback hoặc event trở về.
6. Order Service cập nhật trạng thái và phát sự kiện.
7. Notification Service xử lý thông báo.

Ghi lại timestamp, build, service version, event ID và transaction ID thử nghiệm. Không đưa token, secret hoặc dữ liệu cá nhân vào log.

### 12.2. Khoanh vùng theo checkpoint

| Checkpoint | Điều quan sát | Nếu sai, hướng kiểm tra |
|---|---|---|
| Giỏ hàng | Sản phẩm và số lượng | UI, cart API, dữ liệu catalog |
| Tính giá | Tiền hàng, giảm giá, phí | Promotion/Pricing service, quy tắc và mapping |
| Tạo đơn | Order ID, trạng thái ban đầu | Order API, DB, validation |
| Thanh toán | Request, transaction state | Payment Adapter, gateway sandbox |
| Callback | Chữ ký, event ID, trạng thái | Webhook endpoint, retry, idempotency |
| Cập nhật đơn | Trạng thái cuối | Order Service, transaction, event consumer |
| Lịch sử/thông báo | Nội dung người dùng nhận | Query API, cache, notification service |

Checkpoint giúp thu hẹp phạm vi nhưng không thay thế phân tích nguyên nhân. Một thành phần có thể nhận dữ liệu sai từ bước trước hoặc phát hiện sai lệch do dependency.

### 12.3. Phân biệt lỗi sản phẩm với lỗi môi trường/test

Kiểm tra:

- Build và cấu hình có đúng không?
- Sandbox/dependency có sẵn sàng không?
- Dữ liệu có bị test trước thay đổi không?
- Tài khoản có đúng quyền không?
- Test có chờ sai điều kiện hoặc dùng selector không ổn định không?
- Có rate limit hoặc tài nguyên dùng chung không?

Nếu không đủ bằng chứng, ghi kết quả INCONCLUSIVE hoặc BLOCKED theo tình huống; không ép kết luận FAIL của sản phẩm khi môi trường không đáp ứng điều kiện, và không đánh dấu PASS.

## 13. Làm cho E2E ổn định

### 13.1. Flaky test

Flaky test là test có kết quả thay đổi giữa các lần chạy dù thay đổi sản phẩm và điều kiện được cho là giống nhau. Nguyên nhân thường gặp:

- Chờ thời gian cố định thay vì chờ trạng thái.
- Dữ liệu dùng chung giữa test.
- Test phụ thuộc thứ tự chạy.
- Race condition hoặc event bất đồng bộ.
- Sandbox/network không ổn định.
- Locator phụ thuộc cấu trúc giao diện dễ đổi.
- Cleanup chưa hoàn tất trước lần chạy kế tiếp.

Không nên tự động retry nhiều lần rồi chỉ ghi nhận lần PASS cuối. Retry có thể che giấu vấn đề thực. Hãy lưu mọi lần chạy, điều kiện và trace để xác định nguyên nhân.

### 13.2. Cô lập và tái lập

- Tạo dữ liệu riêng cho mỗi lần chạy.
- Reset trạng thái theo cách được phép.
- Dùng fixture có setup/teardown rõ ràng.
- Không phụ thuộc test khác đã chạy.
- Kiểm soát đồng hồ và timezone khi kiểm thử hạn/hiệu lực.
- Dùng sandbox/test double phù hợp cho lỗi cần mô phỏng.
- Chạy song song chỉ khi dữ liệu và tài nguyên đã được cô lập.

### 13.3. Chờ theo điều kiện

Thay vì chờ 10 giây rồi giả định event đã đến, hãy chờ trạng thái hoặc sự kiện có ý nghĩa với deadline rõ. Nếu hết deadline, ghi trạng thái cuối và bằng chứng. Deadline phải phù hợp yêu cầu hệ thống, không chọn quá ngắn khiến test báo lỗi giả hoặc quá dài làm phản hồi chậm.

### 13.4. Quản lý thay đổi giao diện

Giao diện có thể thay đổi bố cục mà không thay đổi hành vi. Ưu tiên locator theo role, label hoặc test ID ổn định. Nếu test thất bại chỉ vì selector, cập nhật test sau khi xác nhận hành vi sản phẩm vẫn đúng; không được bỏ qua assertion nghiệp vụ.

### 13.5. Giới hạn kích thước bộ E2E

Giữ E2E suite tập trung vào hành trình quan trọng. Khi một test chỉ kiểm tra quy tắc thuần như tính giảm giá, chuyển nó xuống unit/component. Khi mục tiêu là hợp đồng giữa hai API, cân nhắc contract/integration test. E2E nên giữ bằng chứng cho hành trình xuyên suốt và các bất biến quan trọng.

## 14. Tích hợp E2E vào CI và quy trình phát hành

### 14.1. Chạy theo tầng

Một pipeline minh họa:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build + static checks"]
    B --> C["Unit / component"]
    C --> D["Contract / integration"]
    D --> E["E2E smoke: hành trình trọng yếu"]
    E --> F{"Các kiểm tra bắt buộc đạt?"}
    F -- "Không" --> G["Phản hồi failure và điều tra"]
    F -- "Có" --> H["Deploy staging / pre-production"]
    H --> I["E2E regression có chọn lọc"]
    I --> J["Đánh giá rủi ro và quyết định phát hành"]
~~~

Không nhất thiết chạy toàn bộ E2E suite ở mọi commit. Có thể chạy smoke journey ngắn trong pull request, tập E2E rộng hơn trên staging hoặc theo lịch. Tuy nhiên, test rủi ro cao không được bỏ qua chỉ để pipeline nhanh.

### 14.2. Tiêu chí phát hành

Kết quả E2E là một phần bằng chứng, không tự quyết định phát hành. Người ra quyết định cần biết:

- Hành trình trọng yếu nào đã chạy và kết quả.
- Phiên bản của các thành phần.
- Dependency thật hay sandbox.
- Test bị blocked hoặc inconclusive.
- Defect còn mở và tác động.
- Rủi ro chưa được kiểm tra.
- Kế hoạch giám sát, rollback và ứng phó sau triển khai.

Một hành trình PASS trên staging không chứng minh mọi hành vi production sẽ đúng. Cần xét khác biệt dữ liệu, tải, cấu hình, quyền, nhà cung cấp và quy trình vận hành.

### 14.3. Smoke test sau triển khai

Sau khi phát hành, có thể chạy một tập kiểm tra an toàn để xác nhận dịch vụ hoạt động:

- Trang chủ hoặc API health có phản hồi.
- Người dùng test có thể đăng nhập.
- Một hành trình synthetic không tạo tác động thật có thể hoàn tất.
- Metric và cảnh báo quan trọng hoạt động.

Nếu hành trình có giao dịch, email hoặc side effect thật, phải dùng cơ chế test được phê duyệt, tài khoản thử và cleanup rõ ràng. Không chạy giao dịch thật chỉ để có một dòng PASS.

## 15. Anti-patterns trong kiểm thử E2E

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Một test bao phủ toàn bộ sản phẩm | Chậm, khó chẩn đoán, nhiều phụ thuộc | Chia thành các hành trình có mục tiêu và điểm kết thúc riêng |
| Chỉ kiểm tra thông báo cuối | Bỏ sót dữ liệu hoặc trạng thái sai ở giữa | Kiểm tra checkpoint và bất biến nghiệp vụ quan trọng |
| Dùng E2E cho mọi quy tắc nhỏ | Suite nặng và bảo trì tốn kém | Đưa logic chi tiết xuống unit/component |
| Dùng mock cho toàn bộ chuỗi rồi gọi là E2E thật | Không xác minh tích hợp thực | Ghi rõ phạm vi giả lập; bổ sung contract/sandbox |
| Dùng dữ liệu dùng chung | Test tranh chấp và flaky | Cô lập theo run, tài khoản hoặc namespace |
| Chờ cố định lâu | Test chậm và vẫn có thể race | Chờ điều kiện với deadline |
| Retry failure cho tới khi PASS | Che giấu lỗi không ổn định | Ghi mọi lần chạy và điều tra nguyên nhân |
| Dùng selector dễ thay đổi | UI refactor làm test hỏng giả | Dùng locator theo vai trò/label/test ID ổn định |
| Chạy E2E trên production không kiểm soát | Gây giao dịch, gửi thông báo hoặc thay đổi dữ liệu thật | Dùng sandbox và kiểm tra production an toàn có phê duyệt |
| Không lưu trace/log | Failure khó khoanh vùng | Thu artifact và correlation ID phù hợp |

## 16. Đánh giá hiệu quả của bộ E2E

Không nên đánh giá E2E chỉ bằng số lượng test hoặc phần trăm PASS. Có thể theo dõi:

| Chỉ số | Ý nghĩa | Giới hạn |
|---|---|---|
| Tỷ lệ hành trình trọng yếu được bao phủ | Mức độ các luồng quan trọng có bằng chứng | Có test không có nghĩa test đủ sâu |
| E2E pass rate | Tỷ lệ test đạt trong lần chạy | Cần tách failure sản phẩm, môi trường và flaky |
| Flaky rate | Mức độ kết quả không ổn định | Cần phân loại nguyên nhân |
| Thời gian chạy suite | Chi phí phản hồi | Nhanh không đảm bảo chất lượng |
| Thời gian chẩn đoán failure | Khả năng tìm đúng điểm lỗi | Phụ thuộc log, trace và thiết kế test |
| Defect leakage | Failure xuyên hành trình lọt tới giai đoạn sau | Cần xác định nguồn phát hiện và phạm vi |
| Chi phí bảo trì | Nỗ lực cập nhật test khi sản phẩm đổi | Cần so với giá trị rủi ro được bảo vệ |

Một bộ E2E hữu ích có thể nhỏ nhưng bảo vệ các hành trình tạo giá trị lớn, chạy ổn định và cung cấp thông tin chẩn đoán tốt. Nếu suite lớn nhưng thường xuyên flaky, không ai tin kết quả hoặc failure không xác định được nguyên nhân, cần xem lại thiết kế.

## 17. Bài tập vận dụng

### Bài tập 1 — Xác định phạm vi hành trình

**Tình huống:** Người học đăng ký một khóa học trực tuyến. Hành trình đi qua web, Enrollment Service, dịch vụ thanh toán học phí và dịch vụ gửi email. Hãy xác định điểm bắt đầu, kết thúc, các hệ thống tham gia, ba bất biến và bằng chứng cần thu thập.

**Gợi ý đáp án:**

- Bắt đầu: người học đã đăng nhập và chọn khóa học đang mở.
- Kết thúc: ghi danh được xác nhận theo chính sách thanh toán; người học thấy trạng thái đúng trong lịch sử.
- Hệ thống: Web, Enrollment API/Service, database, Payment Adapter/Gateway sandbox, event broker, Notification Service.
- Bất biến: không ghi danh Confirmed khi điều kiện học phí chưa được thỏa; không thu tiền trùng cho cùng thao tác; sức chứa không vượt giới hạn.
- Bằng chứng: enrollment ID, trạng thái thanh toán sandbox, trạng thái ghi danh, event ID, trace ID và thông báo thử.

### Bài tập 2 — Chọn test nào nên là E2E

**Tình huống:** Nhóm có các yêu cầu:

1. Công thức tính giảm giá 10%.
2. API Order gọi Inventory Service đúng schema.
3. Người mua hoàn tất mua hàng và thấy đơn trong lịch sử.
4. Hàm kiểm tra quyền từ chối role không hợp lệ.

Hãy phân loại cấp kiểm thử phù hợp và giải thích.

**Gợi ý đáp án:**

- (1) Unit test cho logic tính toán, thêm boundary cases.
- (2) Contract/integration test giữa Order và Inventory.
- (3) E2E vì cần xác minh hành trình xuyên suốt từ người mua đến kết quả đơn hàng.
- (4) Unit/component test cho logic quyền, bổ sung system/E2E cho một số hành trình truy cập nhạy cảm nếu rủi ro yêu cầu.

### Bài tập 3 — Điều tra E2E thất bại

**Tình huống:** E2E test tạo đơn, gateway sandbox trả APPROVED, nhưng test hết thời hạn chờ mà đơn vẫn PENDING. Log cho thấy webhook đã được gửi nhưng không có trace cập nhật đơn.

Hãy nêu ít nhất bốn hướng kiểm tra và trạng thái kết quả tạm thời nên ghi.

**Gợi ý đáp án:**

1. Xác minh webhook endpoint có nhận request không và phản hồi gì.
2. Kiểm tra chữ ký, timestamp, event ID và schema.
3. Kiểm tra consumer/broker có nhận và xử lý event không; có dead-letter hoặc retry không.
4. Đối chiếu correlation ID, transaction ID, service build và cấu hình.
5. Kiểm tra dữ liệu đơn và trạng thái trước/sau.

Nếu test đã thực thi nhưng chưa đủ bằng chứng để xác định lỗi sản phẩm hay môi trường, có thể ghi INCONCLUSIVE hoặc BLOCKED tùy nguyên nhân; không đánh dấu PASS. Khi đã xác nhận webhook hợp lệ bị xử lý sai, tạo defect với bằng chứng và trace.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Đặc điểm cốt lõi của E2E testing là gì?  
**Đáp án:** Đánh giá một hành trình nghiệp vụ từ điểm bắt đầu đến kết quả cuối qua các thành phần và ranh giới cần thiết của hệ thống tích hợp.

**Câu 2.** Vì sao không nên dùng E2E để kiểm tra mọi giá trị biên của một hàm tính tiền?  
**Đáp án:** Unit/component test nhanh và khoanh vùng tốt hơn cho logic thuần; E2E nên tập trung vào hành trình và bất biến xuyên suốt.

**Câu 3.** E2E test dùng gateway sandbox PASS chứng minh điều gì?  
**Đáp án:** Hành trình đạt trong phạm vi môi trường và hành vi sandbox đã kiểm tra; không chứng minh mọi điều kiện của gateway production.

**Câu 4.** Vì sao phải kiểm tra cả trạng thái đơn và giao dịch thanh toán?  
**Đáp án:** UI hoặc response có thể báo thành công trong khi trạng thái lưu và giao dịch không nhất quán; cần xác minh bất biến nghiệp vụ xuyên hệ thống.

**Câu 5.** Cách chờ một event bất đồng bộ đáng tin cậy là gì?  
**Đáp án:** Chờ điều kiện có ý nghĩa với deadline phù hợp, ghi trạng thái cuối và trace nếu hết hạn; tránh sleep cố định như bằng chứng.

**Câu 6.** Khi E2E FAIL, có thể kết luận ngay thành phần cuối cùng trong hành trình là nguyên nhân không?  
**Đáp án:** Không. Cần dùng checkpoint, log, trace và dữ liệu để khoanh vùng; lỗi có thể bắt nguồn từ đầu vào hoặc dependency trước đó.

## Ghi nhớ

Kiểm thử E2E xác minh **một hành trình nghiệp vụ hoàn chỉnh** từ hành động khởi đầu đến kết quả mà người dùng hoặc hệ thống cần nhận được. Hãy chọn hành trình theo giá trị và rủi ro, xác định điểm bắt đầu/kết thúc, căn cứ, bất biến, thành phần tham gia và điểm quan sát.

E2E cần môi trường tích hợp, dữ liệu cô lập, xử lý dependency và tác vụ bất đồng bộ có kiểm soát. Giữ bộ test tập trung vào hành trình trọng yếu; dùng unit/component để kiểm tra logic chi tiết, contract/integration để kiểm tra ranh giới và E2E để xác minh sự phối hợp xuyên suốt. Khi test thất bại, lưu checkpoint, correlation ID và bằng chứng để khoanh vùng; khi test đạt, chỉ kết luận trong phạm vi điều kiện đã thực sự kiểm tra.
