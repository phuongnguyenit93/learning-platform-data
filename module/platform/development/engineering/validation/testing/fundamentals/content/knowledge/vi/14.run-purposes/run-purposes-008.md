# Vì sao một bộ hồi quy cũ cần được bổ sung và rà soát

Một nhóm phát triển nền tảng đặt vé đã có bộ regression test gồm hàng trăm ca. Trong nhiều tháng, mỗi lần phát hành nhóm đều chạy lại bộ này và báo tỷ lệ pass cao. Sau khi bổ sung ví điện tử, thay đổi quy tắc giữ ghế và chuyển dịch vụ thanh toán sang phiên bản API mới, một sự cố vẫn xảy ra: khách bị trừ tiền nhưng booking ở trạng thái chờ; một số ghế được giữ lâu hơn quy định; màn hình hoàn tiền hiển thị sai số tiền. Khi điều tra, nhóm nhận ra bộ test cũ chủ yếu kiểm tra luồng thanh toán thẻ và happy path. Nhiều test đã chạy lâu đến mức nhóm không còn biết chúng đang bảo vệ yêu cầu nào.

Đây là lý do một bộ hồi quy không thể được xem là danh sách cố định chỉ cần chạy lại mãi mãi. **Regression test suite** cần được bổ sung và rà soát khi sản phẩm, yêu cầu, kiến trúc, dữ liệu, môi trường, cách sử dụng hoặc rủi ro thay đổi. Nếu không, bộ test có thể vẫn xanh nhưng không còn đại diện cho những gì hệ thống cần bảo đảm.

Bài học thuộc chương **Mục đích các lượt chạy** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung giải thích vì sao bộ hồi quy cũ dần mất giá trị, cách nhận diện khoảng trống và test lỗi thời, cách bổ sung ca theo thay đổi và rủi ro, cách loại bỏ trùng lặp có kiểm soát, cũng như cách duy trì một bộ test đáng tin cậy qua nhiều lần phát hành.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích regression testing và mục tiêu của một regression test suite.
2. Nêu các nguyên nhân khiến bộ hồi quy cũ không còn bao phủ rủi ro hiện tại.
3. Nhận diện test lỗi thời, test trùng lặp, test flaky, test không có oracle và test không còn truy vết.
4. Phân tích tác động của thay đổi yêu cầu, code, kiến trúc, dữ liệu và phụ thuộc đến phạm vi hồi quy.
5. Bổ sung test case từ defect, incident, thay đổi tính năng và rủi ro mới.
6. Chọn tập test hồi quy theo phạm vi thay đổi, mức rủi ro và thời gian chạy.
7. Đánh giá một test nên giữ, sửa, bổ sung, tách, hợp nhất hay loại bỏ.
8. Thiết lập quy trình rà soát, chỉ số và trách nhiệm duy trì bộ hồi quy.

## 2. Regression testing và regression test suite

**Regression testing (kiểm thử hồi quy)** là việc thực thi các kiểm thử phù hợp để tìm ra những sai lệch không mong muốn do một thay đổi gây ra ở phần đã hoạt động trước đó hoặc ở vùng có liên quan. Thay đổi có thể là sửa defect, bổ sung chức năng, refactor, nâng cấp thư viện, thay cấu hình, thay schema, thay hạ tầng hoặc cập nhật dịch vụ ngoài.

**Regression test suite (bộ kiểm thử hồi quy)** là tập hợp các test case được duy trì để chạy lại trong những tình huống thay đổi nhằm kiểm tra các chức năng, thuộc tính và rủi ro cần bảo vệ.

Một bộ hồi quy tốt thường có:

- Test case có mục tiêu và căn cứ rõ.
- Liên kết đến yêu cầu, thành phần hoặc rủi ro.
- Expected result độc lập và còn hiệu lực.
- Dữ liệu, môi trường và cách reset có thể tái lập.
- Trạng thái thực thi và bằng chứng có thể truy vết.
- Phạm vi phù hợp với thời gian, mức rủi ro và tần suất thay đổi.

Regression test suite không đồng nghĩa với toàn bộ test case từng được tạo. Một test cũ chỉ nên tiếp tục nằm trong suite nếu nó còn bảo vệ một yêu cầu, hành vi hoặc rủi ro có ý nghĩa và có thể cho kết quả đáng tin.

### 2.1. Phân biệt confirmation testing và regression testing

Hai hoạt động thường chạy gần nhau nhưng có mục tiêu khác nhau:

| Hoạt động | Mục tiêu | Ví dụ |
|---|---|---|
| **Confirmation testing / re-testing** | Xác nhận defect cụ thể đã được sửa | Chạy lại ca đã phát hiện lỗi tính sai phí giao hàng |
| **Regression testing** | Tìm lỗi phát sinh do thay đổi ở vùng liên quan hoặc vùng khác | Sau khi sửa công thức giá, kiểm tra giỏ hàng, thanh toán, hoàn tiền và báo cáo |

Một test có thể được dùng cho cả hai mục tiêu ở các lần chạy khác nhau. Khi sửa defect, trước hết cần xác nhận lỗi cụ thể đã được khắc phục; sau đó chọn regression test dựa trên phạm vi ảnh hưởng.

### 2.2. Mục đích của bộ hồi quy

Một suite được duy trì tốt hỗ trợ:

1. **Bảo vệ hành vi quan trọng:** ngăn chức năng cũ bị hỏng khi thêm hoặc sửa chức năng.
2. **Phát hiện tác động dây chuyền:** nhận ra thay đổi ở một module ảnh hưởng module khác.
3. **Tạo phản hồi trước phát hành:** giúp nhóm biết rủi ro còn lại trước khi đưa phiên bản mới đến người dùng.
4. **Giữ kiến thức sản phẩm:** lưu lại các tình huống quan trọng và defect từng gặp.
5. **Hỗ trợ tự động hóa:** chạy lặp lại các kiểm tra ổn định trong CI/CD.
6. **Cải thiện quyết định:** cung cấp bằng chứng về phần đã kiểm tra, chưa kiểm tra và rủi ro còn lại.

Suite không thể chứng minh không còn defect. Giá trị của nó nằm ở việc phát hiện sớm những sai lệch có khả năng xảy ra và có hậu quả đáng kể.

## 3. Vì sao bộ hồi quy cũ dần mất hiệu lực?

Sản phẩm phần mềm luôn thay đổi. Một test case được viết đúng ở thời điểm ban đầu có thể trở nên không phù hợp khi yêu cầu, hành vi, giao diện, kiến trúc hoặc môi trường thay đổi.

### 3.1. Yêu cầu và quy tắc nghiệp vụ thay đổi

Ví dụ:

- Trước đây mã giảm giá chỉ áp dụng cho tiền hàng; sau đó chính sách cho phép giảm cả phí giao.
- Trước đây khách được hủy trước khi đóng gói; sau đó quy tắc thay đổi theo trạng thái vận chuyển.
- Thời hạn giữ ghế được đổi từ 10 phút thành 7 phút.
- Một vai trò mới được thêm quyền hoàn tiền.

Nếu expected result của test vẫn dựa trên quy tắc cũ, test có thể báo fail giả hoặc vô tình chấp nhận hành vi sai theo chính sách mới. Ngược lại, nếu chỉ sửa expected cho khớp actual mà không xác nhận yêu cầu, test có thể hợp thức hóa defect.

**Cần làm:** rà soát test basis, phiên bản yêu cầu, acceptance criteria và test oracle; cập nhật test case liên quan sau khi người có thẩm quyền xác nhận quy tắc mới.

### 3.2. Chức năng mới tạo ra đường đi và tương tác mới

Một bộ test cũ có thể kiểm tra thanh toán bằng thẻ nhưng chưa có:

- Ví điện tử hoặc phương thức thanh toán mới.
- Thanh toán một phần hoặc nhiều lần.
- Hoàn tiền từng phần.
- Retry sau timeout.
- Callback đến trễ hoặc lặp.
- Hành vi khi khách đổi phương thức thanh toán giữa chừng.

Các chức năng mới thường làm tăng số trạng thái và tổ hợp tương tác. Nếu chỉ bổ sung một test happy path cho chức năng mới, bộ hồi quy vẫn có thể bỏ sót các nhánh liên quan.

### 3.3. Kiến trúc và ranh giới thành phần thay đổi

Ví dụ:

- Tách một dịch vụ lớn thành nhiều service.
- Chuyển xử lý đồng bộ sang message queue.
- Thay database hoặc cache.
- Thêm API gateway.
- Đổi cách xác thực giữa các dịch vụ.
- Chuyển xử lý giá từ frontend sang backend.

Test trước đây có thể không còn kiểm tra đúng ranh giới hoặc phụ thuộc. Một bộ hồi quy chỉ chạy qua giao diện có thể không phát hiện contract giữa hai service bị thay đổi; một bộ integration test cũ có thể vẫn dùng mock không phản ánh luồng mới.

### 3.4. Defect và incident mới bộc lộ rủi ro chưa được kiểm tra

Mỗi defect nghiêm trọng hoặc incident là tín hiệu rằng bộ test hiện tại có khoảng trống, oracle yếu hoặc môi trường không đủ đại diện.

Ví dụ, sự cố bán trùng ghế xảy ra khi hai request đồng thời. Nếu suite chỉ kiểm tra từng request tuần tự, cần bổ sung test concurrency hoặc kiểm tra bất biến trạng thái cuối.

Không phải mọi defect đều cần một test E2E mới. Hãy chọn cấp độ thấp nhất có thể tái hiện và bảo vệ nguyên nhân, đồng thời bổ sung kiểm tra ở cấp tích hợp/hệ thống nếu rủi ro phụ thuộc tương tác xuyên thành phần.

### 3.5. Dữ liệu, tải và hành vi người dùng thay đổi

Một test dùng 20 bản ghi có thể không còn đại diện khi hệ thống có hàng triệu booking. Một test chỉ dùng tài khoản quản trị không thể đại diện cho luồng của khách hàng. Một test chạy trên trình duyệt cũ không đủ nếu nhóm người dùng chuyển sang thiết bị mới.

Dữ liệu và workload cần được rà soát khi:

- Khối lượng dữ liệu tăng hoặc phân bố thay đổi.
- Nhóm người dùng hoặc thị trường mở rộng.
- Có thiết bị, trình duyệt, locale hoặc múi giờ mới.
- Tần suất giao dịch hoặc giờ cao điểm thay đổi.
- Tích hợp ngoài có giới hạn/tốc độ/phản hồi mới.

### 3.6. Môi trường, nền tảng và phụ thuộc thay đổi

Nâng cấp runtime, browser, operating system, database, thư viện, container base image hoặc dịch vụ ngoài có thể tạo hành vi khác dù code nghiệp vụ không đổi.

Ví dụ:

- Phiên bản database mới thay đổi cách xử lý collation hoặc transaction.
- Thư viện thời gian cập nhật quy tắc múi giờ.
- Browser thay đổi hành vi cookie hoặc storage.
- API đối tác bỏ một trường cũ.
- Cấu hình TLS hoặc chính sách token thay đổi.

Suite cần có test phù hợp với vùng chịu ảnh hưởng và ma trận môi trường hiện tại. Không nên mặc định test đã pass trên phiên bản cũ sẽ tiếp tục đại diện cho nền tảng mới.

### 3.7. Test case bị lỗi thời hoặc mất khả năng thực thi

Một test có thể mất giá trị khi:

- Màn hình, API hoặc dữ liệu tiền điều kiện không còn tồn tại.
- Tài khoản/fixture đã bị xóa hoặc không còn quyền.
- Expected result dựa vào quy tắc đã bị thay thế.
- Script phụ thuộc selector, timing hoặc endpoint cũ.
- Test thường xuyên flaky mà không có owner xử lý.
- Không ai biết test bảo vệ yêu cầu hoặc rủi ro nào.

Test cũ không tự động là test tốt. Tuổi của test không quyết định giá trị; **tính phù hợp và độ tin cậy hiện tại** mới quyết định.

## 4. Dấu hiệu bộ hồi quy cần được rà soát

Những tín hiệu sau thường cho thấy suite cần được xem xét:

| Dấu hiệu | Điều có thể đang xảy ra | Hành động cần xem xét |
|---|---|---|
| Test pass liên tục nhưng production vẫn có defect lặp lại | Suite bỏ sót điều kiện/rủi ro thực tế hoặc oracle yếu | Phân tích incident, bổ sung test ở cấp phù hợp |
| Nhiều test fail sau thay đổi giao diện nhưng chức năng không đổi | Test quá phụ thuộc chi tiết UI | Rà soát assertion, chọn điểm quan sát ổn định hơn |
| Test thường xuyên pass/fail không nhất quán | Flaky test, dữ liệu dùng chung hoặc môi trường không ổn định | Phân loại nguyên nhân, sửa hoặc cách ly có thời hạn |
| Suite chạy quá lâu khiến nhóm bỏ qua | Tập test không được phân tầng hoặc có nhiều test dư thừa | Chọn smoke, targeted regression và full regression theo rủi ro |
| Nhiều test có cùng dữ liệu và expected | Trùng lặp, khó bảo trì | Đánh giá hợp nhất nhưng giữ các điều kiện khác biệt |
| Test không có requirement/risk ID | Không rõ vì sao cần chạy | Truy vết lại hoặc xem xét loại bỏ |
| Yêu cầu mới không có test tương ứng | Khoảng trống bao phủ | Thiết kế test condition và test case mới |
| Thay đổi phụ thuộc không kéo theo test liên quan | Impact analysis yếu | Cập nhật dependency map và quy tắc chọn test |
| Expected thường xuyên bị sửa chỉ để làm test pass | Oracle drift hoặc sản phẩm thay đổi không có xác nhận | Xác minh test basis và quyết định nghiệp vụ |
| Không ai chịu trách nhiệm test suite | Test lỗi thời tồn tại lâu | Chỉ định owner và lịch review |

Một dấu hiệu đơn lẻ không đủ để kết luận phải xóa hoặc viết lại suite. Cần xem bằng chứng, mức ảnh hưởng và mục đích của từng test.

## 5. Các loại khoảng trống trong bộ hồi quy

### 5.1. Requirement gap – thiếu yêu cầu mới

Yêu cầu mới chưa có test condition hoặc chưa có bằng chứng thực thi.

Ví dụ, thêm ví điện tử nhưng chỉ có test thanh toán thẻ. Cần bổ sung luồng thành công, từ chối, timeout, callback lặp, hủy và trạng thái đối soát theo contract của ví.

### 5.2. Risk gap – rủi ro chưa được kiểm tra

Một rủi ro đã biết nhưng không có test đủ sức phát hiện.

Ví dụ, đã từng xảy ra truy cập vé trái quyền nhưng suite chỉ kiểm tra UI ẩn nút. Cần bổ sung API authorization test với hai tài khoản độc lập và kiểm tra dữ liệu trả về.

### 5.3. State/transition gap – thiếu trạng thái hoặc chuyển trạng thái

Suite chỉ kiểm tra trạng thái ban đầu và kết quả cuối, bỏ qua trạng thái trung gian hoặc chuyển đổi không hợp lệ.

Ví dụ, thanh toán có các trạng thái INITIATED, PENDING, PAID, FAILED, REFUNDED. Test chỉ kiểm tra INITIATED → PAID nên không phát hiện callback đến muộn sau khi đã hủy.

### 5.4. Boundary and data gap – thiếu giá trị biên và dữ liệu

Suite chỉ dùng dữ liệu điển hình, không kiểm tra:

- Giá trị ngay dưới, đúng và trên giới hạn.
- Dữ liệu rỗng, null, sai kiểu hoặc vượt độ dài.
- Số tiền làm tròn, múi giờ, ngày chuyển đổi.
- Dữ liệu lớn và phân bố lệch.
- Tài khoản/role và trạng thái khác nhau.

### 5.5. Integration gap – thiếu tương tác

Test từng service riêng lẻ nhưng không kiểm tra contract, retry, timeout, message ordering hoặc tính nhất quán giữa các thành phần.

### 5.6. Non-functional gap – thiếu đặc tính chất lượng

Suite chức năng pass nhưng chưa có bằng chứng hiệu năng, bảo mật, usability, accessibility, compatibility, resilience hoặc recovery theo yêu cầu.

### 5.7. Environment gap – thiếu môi trường đại diện

Test chỉ chạy trên một browser, một locale, một cấu hình hoặc một phiên bản phụ thuộc trong khi sản phẩm cam kết hỗ trợ nhiều môi trường.

### 5.8. Oracle gap – thiếu nguồn expected đáng tin

Test có assertion nhưng expected được lấy từ actual, sao chép cùng thuật toán với code sản phẩm hoặc dựa vào tài liệu đã lỗi thời. Đây là khoảng trống nghiêm trọng vì test có thể pass giả.

## 6. Rà soát từng test case trong suite

Không chỉ xem một test có pass hay không. Cần đánh giá nó còn đúng mục tiêu, dữ liệu, oracle, phạm vi và giá trị phát hiện hay không.

### 6.1. Checklist đánh giá test case

| Câu hỏi | Nếu câu trả lời là “không” |
|---|---|
| Test còn liên quan đến yêu cầu/rủi ro hiện tại không? | Truy vết lại, cập nhật hoặc loại bỏ có căn cứ |
| Test basis/expected còn đúng phiên bản không? | Xác minh với owner và cập nhật oracle |
| Test có mục tiêu riêng, dễ hiểu không? | Viết lại hoặc tách |
| Dữ liệu có phân biệt hành vi đúng/sai không? | Chọn dữ liệu có khả năng bộc lộ defect |
| Tiền điều kiện và cleanup có tái lập được không? | Sửa fixture và cách reset |
| Test có ổn định trong môi trường đã định không? | Điều tra flaky, dependency và timing |
| Test có trùng lặp hoàn toàn với test khác không? | Đánh giá hợp nhất hoặc giữ nếu khác rủi ro |
| Có bằng chứng và người sở hữu không? | Bổ sung metadata và owner |
| Thời gian chạy có phù hợp giá trị không? | Tối ưu, chuyển cấp độ hoặc chọn thời điểm chạy |

### 6.2. Giữ, sửa, bổ sung, hợp nhất hay loại bỏ?

| Quyết định | Khi nào dùng | Ví dụ |
|---|---|---|
| **Keep – Giữ** | Test còn đúng, ổn định và bảo vệ rủi ro quan trọng | Kiểm tra khách không xem được vé của tài khoản khác |
| **Update – Sửa** | Mục tiêu còn đúng nhưng yêu cầu, dữ liệu, môi trường hoặc script thay đổi | Cập nhật API version hoặc test data |
| **Add – Bổ sung** | Có yêu cầu, nhánh, defect hoặc rủi ro mới chưa được bao phủ | Thêm callback lặp và timeout |
| **Split – Tách** | Một test chứa nhiều mục tiêu khiến chẩn đoán khó | Tách thanh toán thành công và hoàn tiền |
| **Merge – Hợp nhất** | Nhiều test trùng mục tiêu/dữ liệu/expected và không tạo giá trị riêng | Hợp nhất các ca giống hệt chỉ khác tên |
| **Retire – Ngừng dùng** | Chức năng đã bỏ, yêu cầu không còn hiệu lực hoặc test không còn giá trị và có bằng chứng | Test API cũ đã bị gỡ bỏ sau migration |
| **Quarantine – Cách ly tạm thời** | Test flaky đang được điều tra, cần tránh làm sai tín hiệu suite chính | Đưa vào nhóm theo dõi có owner và hạn xử lý |

Không nên xóa test chỉ vì nó fail hoặc chạy lâu. Trước khi retire, kiểm tra test có đang bảo vệ một yêu cầu bắt buộc, một rủi ro hiếm nhưng nghiêm trọng hoặc một điều kiện vận hành đặc biệt không.

### 6.3. Quản lý flaky test

**Flaky test** là test có kết quả thay đổi giữa các lần chạy trong điều kiện được cho là tương đương, mà không có thay đổi sản phẩm giải thích được.

Nguyên nhân thường gặp:

- Dùng chung dữ liệu hoặc trạng thái giữa test.
- Phụ thuộc thời gian, sleep cố định hoặc timing không ổn định.
- Race condition trong test setup/cleanup.
- Mạng hoặc dịch vụ ngoài không ổn định.
- Assertion quá chặt vào thứ tự hoặc nội dung không được bảo đảm.
- Tài nguyên môi trường thay đổi hoặc load generator không ổn định.

Hướng xử lý:

1. Thu thập lịch sử kết quả, build, môi trường và log.
2. Tái hiện và xác định điều kiện gây dao động.
3. Sửa nguyên nhân ở test, fixture, môi trường hoặc sản phẩm.
4. Chạy lặp đủ để xác nhận tính ổn định trong điều kiện phù hợp.
5. Nếu phải quarantine, ghi owner, lý do, rủi ro bị che và hạn xem xét.

Không nên vô hiệu hóa test flaky vô thời hạn. Cách ly giúp bảo vệ tín hiệu pipeline trong thời gian điều tra, nhưng có thể che một defect thật nếu không quản lý.

## 7. Phân tích tác động thay đổi để chọn test hồi quy

Không cần chạy mọi test sau mọi thay đổi, nhưng cũng không nên chỉ chạy test nằm trong cùng file vừa sửa. Cần hiểu đường phụ thuộc và rủi ro.

### 7.1. Các nguồn thông tin để phân tích tác động

- Diff mã nguồn và module bị thay đổi.
- Requirement/acceptance criteria được cập nhật.
- Dependency graph và sơ đồ kiến trúc.
- API/schema/event contract.
- Cơ sở dữ liệu, migration và dữ liệu dùng chung.
- Feature flag, cấu hình và quyền.
- Test case/automation liên kết đến thành phần.
- Defect lịch sử và incident liên quan.

### 7.2. Quy trình impact analysis

1. Xác định chính xác thay đổi: mục đích, phạm vi, build và thành phần.
2. Truy vết yêu cầu, quy tắc và rủi ro bị tác động trực tiếp.
3. Xác định thành phần phụ thuộc và luồng dữ liệu liên quan.
4. Tìm test case bao phủ các thành phần, hợp đồng, trạng thái và rủi ro đó.
5. Bổ sung test cho hành vi mới hoặc khoảng trống được phát hiện.
6. Chọn tập hồi quy theo mức rủi ro, thời gian và độ tin cậy.
7. Ghi phần chưa chạy, lý do và rủi ro còn lại.

### 7.3. Ví dụ thay đổi công thức giá

Thay đổi: mã khuyến mãi nay giảm 10% trên tiền hàng, tối đa 100.000đ; phí giao hàng không được giảm.

Các vùng có thể bị ảnh hưởng:

| Vùng | Test cần xem xét |
|---|---|
| Pricing service | Công thức, làm tròn, mức trần, tiền hàng bằng 0 |
| Cart/checkout | Thành phần giá hiển thị và tổng tiền |
| Order service | Snapshot giá và trạng thái báo giá |
| Payment | Số tiền gửi sang cổng thanh toán |
| Refund/cancel | Số tiền hoàn và quy tắc hoàn phí |
| Receipt/report | Giá trị hiển thị, lịch sử và đối soát |
| Promotion service | Điều kiện mã, lượt sử dụng, thời hạn |

Một unit test công thức có thể chạy rất nhanh nhưng không đủ bảo đảm các dịch vụ khác đều nhận cùng số tiền. Cần thêm integration/system test ở những ranh giới có rủi ro.

### 7.4. Ví dụ chọn test theo phụ thuộc

~~~text
Thay đổi: pricing.calculate_discount()
        |
        +--> Unit: công thức và giá trị biên
        |
        +--> Cart API: báo giá trả đúng thành phần
        |
        +--> Checkout: tổng tiền trên UI/API
        |
        +--> Payment adapter: amount gửi sang gateway
        |
        +--> Refund: giá trị hoàn theo quy tắc
        |
        +--> Receipt/report: số tiền hiển thị và đối soát
~~~

Sơ đồ phụ thuộc chỉ là khởi đầu. Nhóm cần xác minh các liên kết thực tế trong kiến trúc và contract, tránh suy ra mọi module đều bị ảnh hưởng hoặc bỏ qua một phụ thuộc ẩn.

## 8. Bổ sung test từ defect và incident

Một defect đã xảy ra cung cấp thông tin về một điều kiện mà suite chưa phát hiện hoặc chưa kiểm tra đủ tốt. Bổ sung test cần hướng tới việc ngăn lỗi tái diễn.

### 8.1. Quy trình chuyển defect thành regression test

1. Xác nhận defect và điều kiện tái hiện.
2. Xác định nguyên nhân gốc hoặc cơ chế gây lỗi ở mức đủ tin cậy.
3. Tìm yêu cầu/rủi ro và cấp độ thấp nhất có thể kiểm tra nguyên nhân.
4. Thiết kế test với dữ liệu phân biệt hành vi đúng và sai.
5. Xác định oracle độc lập và expected cụ thể.
6. Chạy test trên phiên bản lỗi để xác nhận test thực sự phát hiện lỗi nếu có thể tái hiện an toàn.
7. Chạy lại sau sửa để xác nhận defect đã được khắc phục.
8. Chọn thêm regression test cho vùng bị ảnh hưởng.
9. Truy vết test mới đến defect, requirement và rủi ro.

### 8.2. Ví dụ callback thanh toán lặp

Incident: cổng thanh toán gửi callback thành công hai lần sau khi phản hồi lần đầu bị timeout. Hệ thống tạo hai bản ghi giao dịch và phát hành hai vé.

Test mới nên kiểm tra:

- Tạo một booking hợp lệ và gửi thanh toán.
- Mô phỏng callback thành công lần đầu.
- Gửi lại cùng callback/event ID.
- Kiểm tra số giao dịch có hiệu lực.
- Kiểm tra số vé phát hành.
- Kiểm tra trạng thái booking, payment và audit log.

Expected: cùng một giao dịch logic chỉ được ghi nhận một lần theo khóa idempotency; không tạo vé thứ hai; trạng thái cuối nhất quán.

Test unit có thể kiểm tra logic idempotency; integration test kiểm tra xử lý event; system test kiểm tra hành trình thanh toán và phát hành vé. Cần chọn cấp độ theo nguyên nhân và rủi ro.

### 8.3. Không biến mọi bug report thành một E2E test

Một suite E2E quá lớn sẽ chậm và khó chẩn đoán. Nếu defect xuất phát từ một hàm tính thuế, unit test với oracle độc lập có thể bảo vệ tốt hơn. Nếu defect xuất phát từ callback giữa hai dịch vụ, integration test có thể là mức chính. E2E chỉ cần bổ sung khi hành vi tổng thể hoặc tác động xuyên hệ thống cần được bảo vệ.

## 9. Rà soát oracle và expected result

Một test có thể chạy ổn định nhiều năm nhưng expected đã sai vì yêu cầu thay đổi hoặc nguồn tham chiếu lỗi thời.

### 9.1. Các dấu hiệu oracle bị drift

- Expected được cập nhật nhiều lần nhưng không có liên kết đến quyết định yêu cầu.
- Test luôn so sánh với snapshot cũ dù dữ liệu nghiệp vụ đã thay đổi.
- Test dùng kết quả từ API hiện tại làm nguồn chuẩn cho chính API đó.
- Test sao chép cùng thuật toán với code sản phẩm.
- Tolerance không còn phù hợp với độ chính xác hoặc ngưỡng chất lượng mới.
- Test kiểm tra thông báo/format cũ sau khi contract thay đổi.

### 9.2. Cách xác minh oracle

- Xác định nguồn test basis và phiên bản có hiệu lực.
- Xác nhận người sở hữu quy tắc hoặc hợp đồng.
- Tính expected độc lập khi có thể.
- Kiểm tra đơn vị, rounding, timezone và precision.
- Xác định trạng thái, tác động phụ và ngoại lệ.
- Ghi lý do thay đổi expected và người phê duyệt.

Ví dụ, nếu phí giao hàng được thêm vào cơ sở tính giảm, không chỉ sửa số expected. Cần cập nhật yêu cầu, công thức tham chiếu, test condition và các test liên quan đến cart, payment, refund.

## 10. Cân bằng độ rộng, thời gian và độ tin cậy của suite

Một suite quá nhỏ có thể bỏ sót rủi ro; suite quá lớn có thể chạy chậm, trùng lặp và khiến nhóm bỏ qua kết quả. Mục tiêu là tối đa hóa giá trị phát hiện trong nguồn lực cho phép.

### 10.1. Phân tầng bộ hồi quy

Một cách tổ chức thường dùng:

| Nhóm | Nội dung | Khi chạy |
|---|---|---|
| **Smoke/sanity** | Các luồng cốt lõi và điều kiện sẵn sàng | Sau build/deploy hoặc trước test sâu |
| **Targeted regression** | Test liên quan trực tiếp đến thay đổi và phụ thuộc | Sau thay đổi cụ thể, trong pull request/CI phù hợp |
| **Critical regression** | Rủi ro cao, chức năng trọng yếu và yêu cầu bắt buộc | Trước release hoặc theo lịch |
| **Full regression** | Tập rộng hơn bao phủ các vùng chính và tích hợp | Trước mốc phát hành lớn, thay đổi nền tảng hoặc theo chiến lược |
| **Extended/non-functional** | Tải dài, security chuyên sâu, recovery, compatibility rộng | Theo lịch, rủi ro và điều kiện môi trường |

Các nhóm có thể chồng lấn; tên và lịch chạy cần phù hợp pipeline của dự án. Smoke test không thay thế full regression, và full regression không nhất thiết phải chạy ở mọi commit.

### 10.2. Tiêu chí chọn test

Có thể xếp hạng test theo:

- Mức nghiêm trọng nếu defect lọt.
- Khả năng xảy ra và mức phơi nhiễm.
- Mức liên quan đến thay đổi.
- Lịch sử defect ở vùng đó.
- Mức độ độc lập và độ tin cậy của test.
- Thời gian chạy và chi phí thiết lập.
- Mức bao phủ bổ sung so với test đã chọn.

Một test mất 15 phút có thể vẫn cần chạy nếu nó bảo vệ giao dịch tiền hoặc dữ liệu quan trọng. Một test nhanh nhưng trùng hoàn toàn với test khác có thể không cần chạy trong mọi vòng, nhưng phải đánh giá tác động trước khi loại bỏ.

### 10.3. Ưu tiên có ràng buộc

Không nên chỉ chọn các test có điểm rủi ro cao rồi bỏ qua các yêu cầu bắt buộc. Ràng buộc hợp đồng, pháp lý, bảo mật và tiêu chí phát hành phải được đưa vào trước; sau đó mới tối ưu tập test còn lại theo thời gian.

Nếu không thể chạy hết, báo rõ:

- Test nào đã chạy và kết quả.
- Test nào chưa chạy hoặc bị blocked.
- Vì sao chọn bỏ qua hoặc trì hoãn.
- Rủi ro bị ảnh hưởng.
- Ai có quyền chấp nhận rủi ro.

## 11. Ví dụ xây dựng lại một bộ hồi quy cho nền tảng đặt vé

Giả sử suite cũ có các ca:

| Test ID cũ | Nội dung | Vấn đề sau thay đổi |
|---|---|---|
| RT-001 | Tìm chuyến và hiển thị danh sách | Chưa kiểm tra tải hoặc locale mới |
| RT-002 | Đặt vé bằng thẻ thành công | Chưa có ví điện tử và callback lặp |
| RT-003 | Giữ ghế 10 phút | Quy tắc mới là 7 phút |
| RT-004 | Khách xem vé của mình | Chưa kiểm tra khách A truy cập vé B |
| RT-005 | Hoàn tiền toàn phần | Chưa có hoàn tiền một phần |
| RT-006 | Email xác nhận | Template mới hiển thị múi giờ địa phương |

### 11.1. Phân tích quyết định

| Test cũ | Quyết định | Lý do/hành động |
|---|---|---|
| RT-001 | Update + bổ sung | Cập nhật môi trường/locale; thêm performance test nếu yêu cầu tải thay đổi |
| RT-002 | Keep + add | Giữ luồng thẻ; thêm ví điện tử, timeout và callback lặp |
| RT-003 | Update | Thay expected theo quy tắc 7 phút; thêm ca ngay trước, đúng và sau mốc |
| RT-004 | Keep + add | Giữ quyền truy cập chính chủ; thêm negative authorization test |
| RT-005 | Keep + add | Giữ hoàn tiền toàn phần; thêm partial refund, giới hạn và đối soát |
| RT-006 | Update | Review oracle giờ địa phương; thêm locale/timezone đại diện |

### 11.2. Suite mới theo nhóm

| Nhóm | Test mới/được cập nhật | Mục tiêu |
|---|---|---|
| Smoke | Tìm chuyến, đăng nhập, tạo booking thử | Xác nhận hệ thống sẵn sàng |
| Payment | Thẻ, ví, timeout, callback lặp | Ngăn thu tiền/vé trùng |
| Inventory | Giữ ghế 7 phút, hết hạn, concurrency | Bảo vệ trạng thái ghế |
| Security | Truy cập vé khác tài khoản, role mới | Ngăn lộ dữ liệu |
| Refund | Hoàn toàn phần và một phần | Bảo đảm số tiền và trạng thái |
| Notification | Locale/timezone, template mới | Hiển thị đúng thông tin |
| Performance | Tìm chuyến ở tải đã duyệt | Đánh giá latency và error rate |

Không nhất thiết mỗi nhóm phải có cùng số test. Phạm vi phản ánh rủi ro và yêu cầu, không phải mục tiêu cân bằng số lượng.

### 11.3. Đánh giá kết quả sau rà soát

Sau khi cập nhật, nhóm nên kiểm tra:

- Test mới có thực sự thất bại trên phiên bản có defect khi điều kiện tái hiện được không?
- Test cũ có còn đúng với yêu cầu hiện tại không?
- Expected có được xác nhận bởi owner không?
- Suite có chạy ổn định và có thời gian phù hợp không?
- Test mới có bao phủ rủi ro khác biệt hay chỉ lặp lại assertion cũ?
- Những vùng không thể kiểm tra có được ghi rõ không?

## 12. Duy trì bộ hồi quy tự động

Tự động hóa giúp chạy lặp lại nhưng làm tăng nhu cầu bảo trì. Một suite tự động tốt cần được quản lý như một phần của sản phẩm.

### 12.1. Quy tắc tổ chức

- Dùng ID ổn định và tên thể hiện hành vi.
- Gắn requirement/risk/defect ID.
- Quản lý test data và fixture có thể tái lập.
- Tách setup/teardown và assertion theo mục tiêu.
- Giữ expected độc lập với logic sản phẩm.
- Gắn nhãn smoke, critical, integration, UI, performance...
- Ghi thời gian chạy, owner và lịch sử flaky.
- Version hóa script cùng thay đổi sản phẩm.

### 12.2. Test pyramid và vị trí regression test

Một chiến lược thường kết hợp:

- Nhiều unit/component test nhanh để bảo vệ logic nhỏ.
- Integration/contract test cho ranh giới dịch vụ.
- Một số system/E2E test cho hành trình quan trọng.
- Các suite phi chức năng riêng cho hiệu năng, bảo mật, recovery và tương thích.

Không có tỷ lệ test cố định phù hợp mọi dự án. Nếu suite chỉ có E2E, feedback có thể chậm và chẩn đoán khó; nếu chỉ có unit test, lỗi tích hợp và hành vi người dùng có thể bị bỏ sót.

### 12.3. Không che lỗi bằng retry tự động

Retry test có thể hữu ích để điều tra tính không ổn định, nhưng nếu pipeline tự retry cho đến khi pass rồi báo xanh, nhóm có thể che flaky test hoặc lỗi thật. Cần:

- Ghi riêng lần chạy đầu và lần retry.
- Định nghĩa chính sách retry rõ.
- Theo dõi flaky rate và owner.
- Không xem retry pass là bằng chứng tương đương một test pass ổn định.
- Điều tra nguyên nhân thay vì tăng số lần retry vô hạn.

## 13. Quy trình review định kỳ bộ hồi quy

Một buổi review suite có thể diễn ra theo các bước:

1. **Chọn phạm vi:** module, luồng, loại test hoặc thay đổi trong kỳ.
2. **Thu thập tín hiệu:** yêu cầu mới, defect, incident, code change, flaky history và thời gian chạy.
3. **Đánh giá truy vết:** tìm test thiếu requirement/risk link và requirement chưa có test.
4. **Rà soát test case:** kiểm tra oracle, dữ liệu, tiền điều kiện, cleanup, môi trường và tính độc lập.
5. **Đánh giá giá trị:** test có phát hiện rủi ro riêng, trùng lặp hoặc lỗi thời không?
6. **Ra quyết định:** keep, update, add, split, merge, retire hoặc quarantine.
7. **Thực hiện và xác minh:** sửa suite, chạy lại, kiểm tra ổn định và lưu bằng chứng.
8. **Báo cáo:** cập nhật coverage, thời gian, flaky test, khoảng trống và owner.

### 13.1. Tần suất review

Không có lịch chung cho mọi dự án. Có thể kết hợp:

- Review nhẹ trong mỗi pull request hoặc thay đổi ảnh hưởng test.
- Review theo sprint/release đối với module thường xuyên thay đổi.
- Review rộng trước mốc phát hành lớn hoặc nâng cấp nền tảng.
- Review sau incident hoặc khi có defect nghiêm trọng lọt production.
- Review định kỳ các test flaky, test lâu và test không còn truy vết.

Tần suất nên dựa trên tốc độ thay đổi và mức rủi ro. Module thanh toán có thể cần rà soát thường xuyên hơn một trang nội dung ít thay đổi.

### 13.2. Trách nhiệm duy trì

| Vai trò | Trách nhiệm |
|---|---|
| Product/BA | Xác nhận yêu cầu và quy tắc mới, giải quyết câu hỏi về expected |
| Developer | Cập nhật unit/component test, hỗ trợ phân tích tác động code và dependency |
| Tester/QA | Phân tích rủi ro, duy trì test condition/case, truy vết và đánh giá suite |
| Automation engineer | Duy trì framework, fixture, độ ổn định và hiệu năng test |
| Architect | Cung cấp dependency map, contract và đánh giá ảnh hưởng kiến trúc |
| Operations/SRE | Phản hồi incident, thay đổi môi trường và yêu cầu vận hành |
| Test owner/team | Điều phối review, quyết định phạm vi suite và theo dõi chỉ số |

Một test case cần có owner hoặc nhóm chịu trách nhiệm. Nếu không ai chịu trách nhiệm, test dễ bị lỗi thời mà không được phát hiện.

## 14. Đo lường sức khỏe của bộ hồi quy

Không nên chỉ đo số lượng test hoặc tỷ lệ pass. Cần nhìn cả độ bao phủ, độ tin cậy, thời gian và khả năng phát hiện vấn đề.

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
|---|---|---|
| Requirement/risk coverage | Phần yêu cầu/rủi ro có test và bằng chứng phù hợp | Test link chưa chắc đã chạy hoặc có oracle đúng |
| Execution rate | Tỷ lệ test trong phạm vi đã thực thi | Không phản ánh chất lượng của test |
| Pass/fail/blocked/not run | Trạng thái thực tế của lần chạy | Không gộp blocked/not run thành pass |
| Flaky rate | Mức test dao động giữa các lần chạy tương đương | Cần tách nguyên nhân test, môi trường và sản phẩm |
| Regression duration | Thời gian chạy suite theo tầng | Suite nhanh nhưng bỏ test quan trọng không phải cải thiện |
| Defect detection/leakage | Vấn đề được phát hiện trước/sau phát hành theo định nghĩa nhóm | Phụ thuộc cách ghi nhận và mức sử dụng |
| Duplicate/redundant tests | Mức trùng mục tiêu hoặc assertion | Trùng một phần không đồng nghĩa hoàn toàn dư thừa |
| Test maintenance effort | Nỗ lực cập nhật, sửa và điều tra suite | Cần so với giá trị giảm rủi ro và tần suất chạy |

### 14.1. Ví dụ dashboard suite

| Nhóm | Tổng test | Đã chạy | Pass | Fail | Blocked/Not run | Thời gian |
|---|---:|---:|---:|---:|---:|---:|
| Smoke | 20 | 20 | 20 | 0 | 0 | 3 phút |
| Unit/component regression | 240 | 240 | 238 | 2 | 0 | 5 phút |
| Integration | 85 | 80 | 77 | 3 | 5 | 18 phút |
| System/E2E | 40 | 36 | 34 | 2 | 4 | 32 phút |
| Performance | 8 | 6 | 5 | 1 | 2 | 45 phút |

Các con số là ví dụ. Báo cáo cần giải thích 5 integration test và 4 E2E test chưa chạy vì sao; nếu chúng liên quan rủi ro cao, quyết định phát hành phải tính đến khoảng trống đó.

## 15. Những sai lầm thường gặp khi duy trì regression suite

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Giữ mọi test cũ mãi mãi | Suite phình to, chạy lâu và khó bảo trì | Review giá trị, truy vết và quyết định retire có căn cứ |
| Xóa test chỉ vì hay fail | Có thể loại bỏ tín hiệu của defect thật | Điều tra oracle, script, môi trường và sản phẩm trước |
| Chỉ thêm test cho bug mới mà không phân tích nguyên nhân | Test mới có thể lặp lại điều kiện nhưng không ngăn lỗi cùng cơ chế | Xác định root cause và cấp độ kiểm tra phù hợp |
| Sửa expected để khớp actual | Hợp thức hóa hành vi sai | Xác nhận test basis và oracle trước khi đổi expected |
| Chỉ chạy full suite hoặc không chạy gì | Feedback quá chậm hoặc thiếu bằng chứng | Phân tầng smoke, targeted, critical và full regression |
| Chỉ kiểm tra module vừa sửa | Bỏ sót ảnh hưởng xuyên thành phần | Dùng dependency map và impact analysis |
| Cách ly flaky test không có hạn | Suite mất dần phạm vi mà không ai nhận ra | Có owner, hạn xử lý và rủi ro được báo cáo |
| Đếm test để chứng minh coverage | Nhiều test vẫn có thể bỏ sót rủi ro | Truy vết yêu cầu/rủi ro và đánh giá chất lượng assertion |
| Không quản lý test data | Kết quả không lặp và phụ thuộc thứ tự | Seed/reset, cô lập và version hóa dữ liệu |
| Không học từ incident | Lỗi tương tự tái diễn | Bổ sung test và cập nhật quy trình sau điều tra |

## 16. Bài tập thực hành

### Bài 1 – Nhận diện lý do cần bổ sung suite

Một ứng dụng trước đây chỉ hỗ trợ thanh toán thẻ, nay thêm ví điện tử. Suite hiện tại vẫn pass toàn bộ. Hãy nêu ít nhất năm test condition mới cần cân nhắc.

**Gợi ý:** thanh toán thành công, bị từ chối, timeout, callback lặp, người dùng hủy, retry, đối soát, hoàn tiền, trạng thái booking và vé phát hành. Chọn theo contract thực tế của ví và rủi ro.

### Bài 2 – Phân biệt confirmation và regression

Sau khi sửa defect tính sai phí giao hàng, nhóm chạy lại ca đã phát hiện lỗi và các ca liên quan đến tổng tiền, payment, refund. Phân loại mục tiêu của từng nhóm.

**Đáp án:** Chạy lại ca đã phát hiện defect là confirmation testing; chạy các ca liên quan để tìm tác động ngoài ý muốn là regression testing.

### Bài 3 – Quyết định xử lý test cũ

Một test UI phụ thuộc vào vị trí pixel của nút, thường fail khi đổi theme nhưng không phát hiện defect nghiệp vụ. Nên làm gì?

**Gợi ý:** Xác định mục tiêu ban đầu. Nếu cần kiểm tra nút thao tác được, thay assertion pixel bằng selector/role và hành vi phù hợp; nếu mục tiêu là visual regression thì giữ test riêng với baseline có quản lý. Không xóa chỉ vì test fail.

### Bài 4 – Phân tích tác động

Hệ thống đổi thời hạn giữ ghế từ 10 phút thành 7 phút. Hãy nêu các vùng và test cần cập nhật.

**Gợi ý:** requirement/acceptance criteria, timer/state model, API/booking/inventory, UI countdown, notification nếu có, cleanup, test trước–đúng–sau biên, concurrency và luồng thanh toán sát hạn.

### Bài 5 – Xử lý flaky test

Một E2E test thanh toán pass 8/10 lần trên cùng build. Hãy đề xuất trình tự điều tra.

**Gợi ý:** lưu build/môi trường/trace, kiểm tra dữ liệu dùng chung, callback bất đồng bộ, timing, retry, sandbox, cleanup và assertion; phân loại nguyên nhân, sửa hoặc quarantine có owner/hạn; không chỉ thêm retry để che lỗi.

### Bài 6 – Review oracle

Test cũ kỳ vọng tổng tiền 750.000đ. Chính sách mới cho phép giảm cả phí giao nên actual là 747.000đ. Có nên sửa expected ngay không?

**Đáp án:** Chưa. Xác nhận yêu cầu và người phê duyệt, cập nhật test basis/công thức độc lập, kiểm tra các vùng cart/payment/refund/receipt, rồi mới cập nhật expected và regression test.

### Bài 7 – Ưu tiên trong thời gian giới hạn

Trước release chỉ còn 30 phút. Có smoke suite 3 phút, targeted regression 12 phút và full regression 90 phút. Nhóm nên làm gì?

**Gợi ý:** Chạy smoke để xác nhận build/sẵn sàng; chạy targeted regression theo thay đổi và rủi ro cao; xem xét các test bắt buộc/critical. Báo rõ full regression chưa chạy, phần rủi ro còn lại và xin quyết định từ người có thẩm quyền. Không tuyên bố full regression pass.

## 17. Checklist rà soát bộ hồi quy

- [ ] Mỗi test còn liên quan đến yêu cầu, chức năng hoặc rủi ro hiện tại.
- [ ] Test basis và expected result đúng phiên bản, có nguồn đáng tin.
- [ ] Test mới được bổ sung cho chức năng, quy tắc, phụ thuộc và rủi ro mới.
- [ ] Defect/incident đã được phân tích để bổ sung regression test phù hợp.
- [ ] Có kiểm tra giá trị biên, trạng thái, ngoại lệ và tương tác quan trọng.
- [ ] Có test phi chức năng theo thuộc tính chất lượng và rủi ro được yêu cầu.
- [ ] Test case có tiền điều kiện, dữ liệu, bước, expected, cleanup và bằng chứng.
- [ ] Test flaky có phân loại, owner, hạn xử lý và chính sách quarantine rõ.
- [ ] Test trùng lặp được đánh giá trước khi hợp nhất/loại bỏ.
- [ ] Test lỗi thời được cập nhật hoặc retire có căn cứ và truy vết.
- [ ] Có phân tầng smoke, targeted, critical, full và extended suite phù hợp.
- [ ] Impact analysis xác định được test liên quan đến thay đổi.
- [ ] Thời gian chạy và độ ổn định được theo dõi.
- [ ] Blocked/not run được báo riêng, không tính thành pass.
- [ ] Rủi ro chưa được kiểm tra và người chấp nhận rủi ro được ghi rõ.
- [ ] Có owner và lịch review định kỳ hoặc theo sự kiện.

## 18. Ghi nhớ

**Bộ hồi quy cũ cần được bổ sung và rà soát vì sản phẩm và rủi ro không đứng yên.** Yêu cầu, chức năng, kiến trúc, dữ liệu, nền tảng, phụ thuộc, nhóm người dùng và defect mới đều có thể làm suite mất tính phù hợp. Một suite chạy pass nhiều lần vẫn có thể bỏ sót rủi ro quan trọng nếu không được cập nhật.

Hãy rà soát cả test basis, oracle, dữ liệu, môi trường, tính ổn định, truy vết và giá trị phát hiện. Khi thay đổi, dùng impact analysis để chọn test; khi có defect/incident, bổ sung test ở cấp độ phù hợp; với test cũ, quyết định giữ, sửa, bổ sung, tách, hợp nhất, retire hoặc quarantine dựa trên bằng chứng.

Một bộ hồi quy đáng tin không phải là bộ có nhiều test nhất. Đó là bộ **bảo vệ đúng yêu cầu và rủi ro hiện tại, cho phản hồi đủ nhanh, có kết quả ổn định, có thể giải thích và được duy trì bởi người chịu trách nhiệm rõ ràng**.
