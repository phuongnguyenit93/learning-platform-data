# Lộ trình học từ thuật ngữ đến tự xây dựng một phép kiểm thử

## 1. Đích đến của bài học

Kiểm thử phần mềm là hoạt động thu thập bằng chứng để đánh giá chất lượng sản phẩm và phát hiện rủi ro. Một người mới học thường bắt đầu bằng việc bấm thử giao diện và quan sát kết quả; một người kiểm thử có phương pháp sẽ biết **đang kiểm tra quy tắc nào, vì sao chọn tình huống đó, kết quả đúng phải là gì và cần lưu bằng chứng nào**.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, chúng ta xây dựng nền tảng từ việc phân biệt *error, defect, failure*, hiểu *verification* và *validation*, nhận biết cấp độ và loại kiểm thử, đến thiết kế test case, dữ liệu, môi trường, lựa chọn thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

Sau bài này, bạn có thể:

1. Giải thích các thuật ngữ kiểm thử và dùng đúng chúng trong một tình huống thực tế.
2. Chuyển một yêu cầu nghiệp vụ thành điều kiện có thể kiểm tra và kết quả kỳ vọng rõ ràng.
3. Thiết kế, thực thi và ghi nhận ít nhất một test case có thể lặp lại.
4. Nhận biết lúc nào nên kiểm thử ở mức unit, integration, system hoặc acceptance, và khi nào ưu tiên thủ công hay tự động.
5. Báo cáo một kết quả sai đủ thông tin để người khác tái hiện, sau đó đánh giá phần yêu cầu và rủi ro đã được kiểm tra.

**Sản phẩm học tập cuối bài:** một bộ test case nhỏ cho chức năng áp mã giảm giá, một biên bản thực thi mẫu và một báo cáo lỗi mẫu. Các quy tắc của chức năng này là **giả định phục vụ học tập**, không mặc nhiên áp dụng cho mọi hệ thống thương mại điện tử.

## 2. Bản đồ học tập: từ câu hỏi “đúng hay sai?” đến bằng chứng kiểm thử

| Chặng | Câu hỏi cần trả lời | Hiện vật cần tạo | Dấu hiệu hoàn thành |
| --- | --- | --- | --- |
| 1. Hiểu thuật ngữ | Lỗi của con người, khiếm khuyết trong sản phẩm và lỗi quan sát được khác nhau ra sao? | Sơ đồ quan hệ error → defect → failure | Phân biệt được ba khái niệm bằng ví dụ |
| 2. Hiểu đích kiểm tra | Chúng ta xây đúng đặc tả và xây đúng nhu cầu hay chưa? | Danh sách yêu cầu, điểm chưa rõ | Tách được verification và validation |
| 3. Xác định phạm vi | Kiểm tra ở cấp nào, thuộc loại nào? | Phạm vi kiểm thử và rủi ro | Chọn cấp độ phù hợp với quy tắc cần xét |
| 4. Thiết kế | Đầu vào, thao tác, điều kiện trước, đầu ra kỳ vọng là gì? | Bộ test case có mã định danh | Có ca hợp lệ, không hợp lệ và biên |
| 5. Chuẩn bị và chạy | Cần dữ liệu, môi trường và bằng chứng gì? | Kết quả thực thi có thể tái hiện | Ghi được expected, actual và trạng thái |
| 6. Phản hồi và cải tiến | Khi kết quả sai, làm sao báo lỗi? Đã kiểm tra đủ phần quan trọng chưa? | Bug report, ma trận bao phủ theo rủi ro | Người khác có thể xác minh và quyết định kiểm thử tiếp |

Không có số lượng bước nhấp chuột cố định nào bảo đảm chất lượng. Hãy bắt đầu từ **yêu cầu và rủi ro**, sau đó chọn tình huống có sức phát hiện sai sót tốt nhất.

## 3. Chặng 1 — Nắm vững ngôn ngữ kiểm thử

### 3.1. Error, defect và failure không phải một

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Error** (sai sót của con người) | Một hành động, quyết định hoặc suy luận sai trong quá trình phân tích, thiết kế, lập trình hay vận hành | Lập trình viên hiểu nhầm điều kiện “từ 500.000 đồng” thành “trên 499.000 đồng” |
| **Defect / bug** (khiếm khuyết) | Điểm sai tồn tại trong yêu cầu, thiết kế, mã nguồn hoặc hiện vật khác | Mã nguồn cho phép áp mã khi tổng hàng mới đạt 499.999 đồng |
| **Failure** (sự cố biểu hiện khi chạy) | Hành vi thực tế của hệ thống lệch khỏi hành vi được yêu cầu | Người dùng có giỏ 499.999 đồng vẫn nhận được giảm giá |

Chuỗi nguyên nhân thường gặp là **error → defect → failure**, nhưng không phải cứ có defect là người dùng lập tức nhìn thấy failure. Khiếm khuyết có thể nằm trong nhánh mã chưa chạy đến, hoặc chỉ lộ ra khi dữ liệu và môi trường phù hợp. Một failure cũng có thể có nguyên nhân ở cấu hình, hạ tầng hay dữ liệu; muốn kết luận defect nào gây ra nó cần điều tra.

Các khái niệm liên quan:

- **Test condition:** khía cạnh cần kiểm tra, chẳng hạn “giới hạn đơn hàng tối thiểu”.
- **Test case:** tập điều kiện trước, đầu vào, thao tác, kết quả kỳ vọng và tiêu chí xác định đạt/trượt.
- **Test oracle:** căn cứ để biết kết quả nào là đúng, như yêu cầu đã chốt, quy tắc tính toán, hợp đồng API hoặc nghiệp vụ được xác nhận.
- **Test suite:** nhóm test case được tổ chức để chạy cùng một mục đích.
- **Test evidence:** bằng chứng như log, ảnh chụp, phản hồi API, dữ liệu trước/sau và thời điểm chạy.
- **Regression testing:** kiểm tra lại các chức năng có nguy cơ bị ảnh hưởng sau thay đổi.
- **Retesting / confirmation testing:** chạy lại tình huống đã báo lỗi để xác nhận bản sửa có hiệu lực.

**Điểm cần nhớ:** “Tôi thấy kết quả lạ” mới là quan sát. “Đây là defect” cần dựa trên hành vi kỳ vọng đã được thống nhất, cùng bằng chứng cho sự sai lệch.

### 3.2. Verification và validation trả lời hai câu hỏi khác nhau

| Hoạt động | Câu hỏi trọng tâm | Ví dụ với mã giảm giá |
| --- | --- | --- |
| **Verification** (xác minh) | Sản phẩm có được xây dựng đúng với yêu cầu, thiết kế và quy tắc đã định nghĩa? | So sánh công thức giảm 10%, ngưỡng 500.000 đồng và mức trần 100.000 đồng với đặc tả |
| **Validation** (xác nhận phù hợp nhu cầu) | Sản phẩm xây dựng có đáp ứng nhu cầu sử dụng và mục tiêu nghiệp vụ thực tế? | Kiểm tra khách hàng có hiểu điều kiện dùng mã, biết vì sao mã bị từ chối và hoàn tất thanh toán thuận lợi không |

Verification có thể thực hiện qua review yêu cầu, review thiết kế, phân tích tĩnh và kiểm thử. Validation thường cần đánh giá sản phẩm trong bối cảnh sử dụng thật hoặc gần thật. Hai hoạt động bổ sung cho nhau: một chức năng có thể tuân thủ đặc tả nhưng đặc tả đó lại không giải quyết đúng vấn đề người dùng.

### 3.3. Cấp độ, loại và phương pháp kiểm thử là các trục khác nhau

**Cấp độ kiểm thử** nói về phạm vi thành phần được kiểm tra:

| Cấp độ | Đối tượng chính | Ví dụ |
| --- | --- | --- |
| Unit / component | Một hàm, lớp hoặc đơn vị logic tách biệt | Hàm tính số tiền giảm theo tổng đơn hàng |
| Integration | Tương tác giữa các thành phần | API giỏ hàng gọi dịch vụ mã giảm giá và lưu số tiền sau giảm |
| System | Hệ thống hoàn chỉnh | Khách nhập mã ở giao diện, xem giá trị thanh toán được cập nhật |
| Acceptance | Khả năng đáp ứng điều kiện chấp nhận của người dùng/nghiệp vụ | Đại diện nghiệp vụ xác nhận luồng áp mã phù hợp quy tắc chiến dịch |

**Loại kiểm thử** nói về thuộc tính cần đánh giá: *functional* kiểm tra chức năng, *performance* kiểm tra tốc độ và tải, *security* kiểm tra rủi ro bảo mật, *usability* kiểm tra khả năng sử dụng, *accessibility* kiểm tra khả năng tiếp cận, và nhiều loại khác.

**Phương pháp thực hiện** có thể là thủ công hoặc tự động; **cách tiếp cận** có thể là kiểm tra động (chạy hệ thống) hoặc tĩnh (review, phân tích không cần chạy). Ví dụ, một bài kiểm thử unit có thể là functional và được tự động hóa; kiểm thử system vẫn có thể được thực hiện thủ công. Không nên nhầm các trục phân loại này với nhau.

## 4. Chặng 2 — Từ lời mô tả nghiệp vụ đến yêu cầu có thể kiểm tra

Xét chức năng áp mã giảm giá trong giỏ hàng. Để tập trung vào kỹ thuật kiểm thử, ta **quy ước đặc tả minh họa** như sau:

| Mã yêu cầu | Quy tắc đã thống nhất trong ví dụ |
| --- | --- |
| R1 | Chỉ mã chính xác **SAVE10** mới được chấp nhận. |
| R2 | Tổng tiền hàng đủ điều kiện phải **từ 500.000 VND trở lên**; phí vận chuyển không được cộng vào ngưỡng này. Ví dụ giả định không có chiết khấu khác. |
| R3 | Mã giảm **10% tổng tiền hàng đủ điều kiện**, tối đa **100.000 VND**. Phần lẻ của số tiền giảm được làm tròn xuống đơn vị VND. |
| R4 | Mã hết hiệu lực không được áp dụng. |
| R5 | Mã không được cộng dồn hai lần trên cùng một đơn hàng. |

Đặt rõ quy tắc giúp tạo **test oracle**: với tổng hàng 500.000 đồng, mã SAVE10 còn hiệu lực và chưa áp dụng, mức giảm kỳ vọng là 50.000 đồng. Với tổng hàng 1.200.000 đồng, mức giảm kỳ vọng là 100.000 đồng do có trần.

Tuy nhiên, đặc tả thực tế thường có chỗ mơ hồ. Trước khi kiểm thử, cần hỏi người phụ trách sản phẩm các câu như: “Tổng tiền hàng tính trước hay sau các giảm giá khác?”, “Hiệu lực của mã tính theo múi giờ nào?”, “Nếu mã không hợp lệ, thông báo nào được chấp nhận?”, “Có được kết hợp nhiều loại mã không?”. **Không tự đặt một kết quả kỳ vọng rồi kết luận sản phẩm lỗi** khi chưa có nguồn xác nhận.

Một cách kiểm tra yêu cầu tốt là xem mỗi quy tắc có trả lời được bốn điều: *điều kiện áp dụng, hành vi mong đợi, trường hợp không áp dụng và cách quan sát kết quả*. Quy tắc càng định lượng rõ, test case càng dễ lặp lại.

## 5. Chặng 3 — Chọn các tình huống có khả năng phát hiện lỗi

Không cần thử mọi giá trị từ 0 đến hàng triệu đồng. Ta phân nhóm đầu vào và lấy mẫu có chủ đích.

### 5.1. Phân vùng tương đương và giá trị biên

**Phân vùng tương đương (equivalence partitioning)** chia dữ liệu thành những nhóm được dự kiến xử lý cùng quy tắc, ví dụ: tổng dưới 500.000 đồng, tổng từ 500.000 đồng trở lên; mã hợp lệ và không hợp lệ; mã còn và hết hiệu lực.

**Phân tích giá trị biên (boundary value analysis)** tập trung vào điểm chuyển trạng thái. Với ngưỡng 500.000 đồng, nên thử **499.999, 500.000, 500.001** đồng. Với trần giảm 100.000 đồng, thử tổng 999.990, 1.000.000 và 1.000.010 đồng sẽ giúp thấy mức giảm tăng đến trần rồi không vượt trần.

| Dữ liệu | Điều muốn xác nhận | Mức giảm kỳ vọng khi SAVE10 còn hiệu lực |
| --- | --- | ---: |
| 499.999 VND | Ngay dưới ngưỡng | 0 VND |
| 500.000 VND | Đúng ngưỡng | 50.000 VND |
| 500.001 VND | Ngay trên ngưỡng; quy tắc làm tròn | 50.000 VND |
| 999.990 VND | Ngay trước trần giảm | 99.999 VND |
| 1.000.000 VND | Đúng trần giảm | 100.000 VND |
| 1.000.010 VND | Sau trần giảm | 100.000 VND |

### 5.2. Bảng quyết định cho các điều kiện kết hợp

Một trường hợp giảm giá phụ thuộc đồng thời vào mã, tình trạng hiệu lực và tổng đơn hàng. Bảng quyết định giúp tránh bỏ sót tổ hợp:

| Mã đúng? | Còn hiệu lực? | Đủ 500.000 VND? | Kết quả |
| --- | --- | --- | --- |
| Có | Có | Có | Áp dụng 10%, không vượt 100.000 VND |
| Có | Có | Không | Không giảm |
| Có | Không | Có | Không giảm |
| Không | Có | Có | Không giảm |
| Không | Không | Không | Không giảm |

Nếu sản phẩm có thêm trạng thái “đã áp mã”, cần kiểm tra chuyển trạng thái **chưa áp → đã áp → áp lại**. Việc thử lại không được tăng số tiền giảm.

**Mẹo thực hành:** ưu tiên giá trị biên cho quy tắc số, bảng quyết định cho nhiều điều kiện kết hợp, và kiểm tra chuyển trạng thái cho những hành vi phụ thuộc lịch sử thao tác.

## 6. Chặng 4 — Viết test case đầu tiên

Test case cần đủ thông tin để một người khác chạy lại mà không phải đoán. Mẫu tối thiểu:

| Trường | Nội dung cần ghi |
| --- | --- |
| ID và tên | Định danh ổn định, nói rõ hành vi cần kiểm tra |
| Requirement / priority | Liên kết tới yêu cầu và mức ưu tiên |
| Preconditions | Trạng thái hệ thống, dữ liệu và quyền truy cập trước khi chạy |
| Test data | Đầu vào chính xác, kể cả loại tiền, thời gian hoặc trạng thái |
| Steps | Các thao tác theo thứ tự có thể lặp lại |
| Expected result | Kết quả đúng, đo được hoặc quan sát được |
| Actual result | Kết quả thật khi thực thi; để trống lúc thiết kế |
| Status / evidence | Pass, Fail, Blocked, Not Run và đường dẫn bằng chứng nếu có |

**Ví dụ test case TC-02 — Áp mã đúng tại ngưỡng 500.000 đồng**

- **Yêu cầu:** R1, R2, R3. **Ưu tiên:** High.
- **Điều kiện trước:** Hệ thống thử nghiệm sẵn sàng; giỏ hàng chỉ có sản phẩm với tổng tiền hàng đúng 500.000 VND; mã SAVE10 còn hiệu lực và chưa được áp.
- **Dữ liệu:** code = SAVE10; subtotal = 500.000 VND; shipping = 20.000 VND (không tính vào ngưỡng).
- **Các bước:** (1) Mở giỏ hàng; (2) kiểm tra tổng tiền hàng 500.000 VND; (3) nhập SAVE10; (4) chọn Áp dụng; (5) quan sát khoản giảm và tổng thanh toán.
- **Kết quả kỳ vọng:** Khoản giảm bằng **50.000 VND**; hệ thống thể hiện mã đã được áp; tổng thanh toán, nếu không có khoản khác, là **470.000 VND** (500.000 + 20.000 − 50.000).
- **Thực tế khi thiết kế:** Chưa chạy. **Trạng thái:** Not Run.

Khi chạy thực tế, người kiểm thử thay “Chưa chạy” bằng số liệu quan sát được, trạng thái và bằng chứng. Nếu API trả đúng tiền giảm nhưng giao diện tính sai tổng thanh toán, có thể cần thêm test case ở cấp integration/system.

### 6.1. Bộ test case lõi của ví dụ

| ID | Tình huống | Dữ liệu chính | Kết quả kỳ vọng | Yêu cầu |
| --- | --- | --- | --- | --- |
| TC-01 | Ngay dưới ngưỡng | 499.999; SAVE10; active | Giảm 0 VND | R2 |
| TC-02 | Đúng ngưỡng | 500.000; SAVE10; active | Giảm 50.000 VND | R1–R3 |
| TC-03 | Đúng trần | 1.000.000; SAVE10; active | Giảm 100.000 VND | R3 |
| TC-04 | Vượt trần | 1.200.000; SAVE10; active | Giảm 100.000 VND | R3 |
| TC-05 | Mã không hợp lệ | 650.000; OTHER; active | Giảm 0 VND | R1 |
| TC-06 | Mã hết hiệu lực | 650.000; SAVE10; inactive | Giảm 0 VND | R4 |
| TC-07 | Áp mã hai lần | 500.000; SAVE10; active; áp 2 lần | Tổng giảm vẫn 50.000 VND | R5 |
| TC-08 | Phần lẻ 10% | 500.019; SAVE10; active | Giảm 50.001 VND | R3 |
| TC-09 | Phí giao hàng không tạo đủ ngưỡng | Hàng 490.000; ship 20.000; SAVE10; active | Giảm 0 VND | R2 |

Bộ này là **điểm khởi đầu theo rủi ro**, không phải bằng chứng rằng mọi lỗi đã được loại bỏ. Trong một dự án thật còn có thể cần kiểm thử concurrency (hai yêu cầu áp cùng lúc), tình trạng mã thay đổi trong lúc thanh toán, làm mới trang, tính tiền khi số lượng hàng thay đổi, giao dịch lỗi, quyền truy cập và bảo mật API.

## 7. Chặng 5 — Chuẩn bị dữ liệu, môi trường và thực thi có kiểm soát

### 7.1. Dữ liệu kiểm thử

Một test case có giá trị khi dữ liệu của nó đưa hệ thống vào đúng trạng thái đã mô tả. Với TC-06, phải có mã SAVE10 **thực sự hết hiệu lực** trong nguồn dữ liệu kiểm thử; việc chỉ đặt tên bản ghi là “expired” không có tác dụng nếu hệ thống vẫn coi nó còn hiệu lực.

Cần ghi rõ:

- **Dữ liệu đầu vào:** tổng hàng, mã, trạng thái hiệu lực, số lần áp, phí vận chuyển.
- **Nguồn và cách tạo:** fixture, dữ liệu seed, API tạo giỏ hoặc tài khoản thử nghiệm.
- **Tính độc lập:** mỗi ca nên khởi tạo lại giỏ và trạng thái áp mã để ca trước không ảnh hưởng ca sau.
- **Khả năng lặp lại:** đóng băng thời gian hoặc dùng đồng hồ có kiểm soát khi thử ngày hết hạn; cố định múi giờ và tiền tệ nếu có ảnh hưởng.
- **Bảo vệ dữ liệu:** ưu tiên dữ liệu giả lập; không đưa thông tin cá nhân, mã xác thực hoặc bí mật thật vào log và ảnh chụp.

### 7.2. Môi trường kiểm thử

Ghi lại tên môi trường (local, test, staging), phiên bản ứng dụng/build, cấu hình tính giá, cơ sở dữ liệu/fixture, trình duyệt hoặc thiết bị, dịch vụ ngoài đang dùng và thời điểm chạy. Nếu có tích hợp thanh toán, nên dùng sandbox/mô phỏng phù hợp để giữ kết quả ổn định.

Kiểm tra **điều kiện trước** trước khi ghi Fail. Nếu dịch vụ thử nghiệm không truy cập được hoặc không tạo được dữ liệu bắt buộc, trạng thái hợp lý có thể là **Blocked**, kèm nguyên nhân; không đánh đồng lỗi môi trường với lỗi chức năng.

### 7.3. Một biên bản thực thi minh họa

| Trường | Ví dụ minh họa |
| --- | --- |
| Test case | TC-02 |
| Build / environment | checkout-demo / staging-test |
| Dữ liệu khởi tạo | Giỏ 500.000 VND, ship 20.000 VND, SAVE10 active |
| Expected | Giảm 50.000 VND; tổng thanh toán 470.000 VND |
| Actual (giả lập) | Giảm 50.000 VND; tổng thanh toán 470.000 VND |
| Result | **Pass** |
| Evidence | Tên file ảnh chụp hoặc log/response kèm run ID, nếu có |

Bảng trên chỉ hướng dẫn **cách ghi nhận**; các số liệu “Actual” được giả lập để học cách điền biên bản, không phải kết quả chạy một sản phẩm thật.

### 7.4. Chọn kiểm thử thủ công hay tự động

| Khi ưu tiên thủ công | Khi ưu tiên tự động |
| --- | --- |
| Luồng mới, yêu cầu còn thay đổi, cần quan sát trải nghiệm và tìm hiểu các tình huống bất ngờ | Logic có quy tắc rõ và ổn định, chạy lặp lại thường xuyên |
| Đánh giá khả năng hiểu thông báo, thao tác người dùng, khám phá lỗi | Kiểm tra hồi quy các giá trị biên và tổ hợp dữ liệu |
| Khó có oracle tự động đầy đủ, cần phản hồi của người dùng/nghiệp vụ | Có kết quả kỳ vọng định lượng và dữ liệu/môi trường kiểm soát được |

Hai hình thức có thể kết hợp. Ví dụ, **tự động hóa các kiểm tra tính giảm giá tại unit/API**, sau đó **kiểm thử thủ công luồng giao diện và thông báo**. Không đánh giá mức tự động hóa chỉ bằng số test script: script không ổn định hoặc thiếu assertion hữu ích dễ gây nhiễu.

Một test tự động tối giản bằng **pytest** có thể viết như sau. Đây là **mã minh họa giao diện hàm cần kiểm tra**; tên module và hàm phải được thay theo mã nguồn thực tế:

~~~python
import pytest

from app.checkout import calculate_coupon_discount_vnd


@pytest.mark.parametrize(
    "code,subtotal_vnd,is_active,expected_vnd",
    [
        ("SAVE10", 499_999, True, 0),
        ("SAVE10", 500_000, True, 50_000),
        ("SAVE10", 500_001, True, 50_000),
        ("SAVE10", 999_990, True, 99_999),
        ("SAVE10", 1_000_000, True, 100_000),
        ("SAVE10", 1_200_000, True, 100_000),
        ("OTHER", 650_000, True, 0),
        ("SAVE10", 650_000, False, 0),
        ("SAVE10", 500_019, True, 50_001),
    ],
)
def test_coupon_discount(
    code, subtotal_vnd, is_active, expected_vnd
):
    actual_vnd = calculate_coupon_discount_vnd(
        code=code,
        subtotal_vnd=subtotal_vnd,
        is_active=is_active,
    )
    assert actual_vnd == expected_vnd
~~~

Đoạn kiểm thử trên chỉ bao phủ phần **tính khoản giảm** với một giả định về chữ ký hàm. Nó chưa chứng minh hành vi áp lại mã (R5), loại trừ phí vận chuyển ở đầu vào tích hợp, cập nhật giao diện, đồng thời nhiều yêu cầu hay chất lượng thông báo. Những phần đó cần các ca phù hợp ở cấp integration/system.

## 8. Chặng 6 — Khi kiểm thử thất bại: báo lỗi có thể tái hiện

Giả sử chạy TC-01 trên một bản build thử nghiệm và **quan sát giả định**: giỏ hàng 499.999 đồng vẫn nhận mức giảm 49.999 đồng. Theo R2, mức giảm phải bằng 0 đồng. Hãy viết báo cáo dựa trên sự sai khác này.

### Mẫu bug report

| Trường | Giá trị minh họa |
| --- | --- |
| Bug ID | BUG-COUPON-001 |
| Tiêu đề | SAVE10 vẫn giảm giá khi tổng tiền hàng là 499.999 VND |
| Requirement / Test case | R2 / TC-01 |
| Môi trường | staging-test, checkout-demo, build được ghi trong lần chạy |
| Tiền điều kiện | Giỏ chưa áp mã, tổng hàng 499.999 VND, mã SAVE10 còn hiệu lực |
| Các bước tái hiện | Mở giỏ → nhập SAVE10 → chọn Áp dụng → xem khoản giảm |
| Expected | Hệ thống không giảm tiền vì tổng hàng dưới 500.000 VND |
| Actual (giả lập) | Hiển thị khoản giảm 49.999 VND |
| Tần suất | Chưa xác định; cần chạy lặp lại để xác minh |
| Bằng chứng | Ảnh màn hình, API response, request ID và dữ liệu giỏ sau khi chạy |
| Severity đề xuất | High nếu ảnh hưởng tính đúng đắn của tiền phải thu; cần đối chiếu quy định dự án |
| Status | New / Open theo quy trình dự án |

**Severity** phản ánh mức độ tác động khi defect xảy ra; **priority** phản ánh thứ tự xử lý. Một lỗi ảnh hưởng thanh toán có thể có severity cao, nhưng mức priority cụ thể còn phụ thuộc quy mô ảnh hưởng, thời điểm phát hành và quyết định nhóm.

Sau khi nhà phát triển sửa, chạy lại **TC-01** để xác nhận lỗi gốc đã hết (*retest*), rồi chạy các ca sát ngưỡng và trần như **TC-02, TC-03, TC-04** để tìm tác động ngoài dự kiến (*regression test*). Nếu kết quả không tái hiện được, bổ sung dữ liệu và điều kiện chạy; không tự suy luận nguyên nhân khi thiếu chứng cứ.

## 9. Đánh giá mức bao phủ theo yêu cầu và rủi ro

Đếm số lượng test case hoặc tỷ lệ Pass là chưa đủ để kết luận chất lượng. Nên nhìn đồng thời **đã kiểm tra quy tắc nào**, **mức độ quan trọng của quy tắc**, **còn điều kiện nào chưa được thử** và **mức tin cậy của kết quả**.

### 9.1. Ma trận truy vết yêu cầu → test case

| Yêu cầu | Test case đại diện | Điều kiện trọng tâm | Rủi ro còn có thể chưa phủ |
| --- | --- | --- | --- |
| R1 | TC-02, TC-05 | Mã chính xác và sai mã | Mã chữ thường, khoảng trắng, Unicode |
| R2 | TC-01, TC-02, TC-09 | Biên 500.000, không tính ship | Tổng hàng thay đổi giữa lúc áp và thanh toán |
| R3 | TC-03, TC-04, TC-08 | Trần giảm và làm tròn | Số tiền rất lớn, phép tính tại API/UI khác nhau |
| R4 | TC-06 | Mã hết hiệu lực | Thời điểm hết hạn, múi giờ, trạng thái cập nhật đồng thời |
| R5 | TC-07 | Áp hai lần tuần tự | Hai request áp mã cùng lúc, thử lại do timeout |

Trong ví dụ có **5/5 yêu cầu được liên kết ít nhất một test case**, nhưng đó chỉ là **độ bao phủ yêu cầu ở mức liên kết**, chưa đồng nghĩa với bao phủ nhánh mã, trạng thái, luồng kết hợp hay mọi rủi ro. Coverage cao nhưng assertion sai hoặc dữ liệu không đúng vẫn cho kết quả thiếu tin cậy.

### 9.2. Quyết định thứ tự chạy theo rủi ro

Một cách sắp xếp thực dụng là xem **khả năng xảy ra × mức độ tác động**, rồi xét khả năng phát hiện bằng test hiện có:

| Rủi ro | Tác động nếu xảy ra | Ưu tiên kiểm thử gợi ý |
| --- | --- | --- |
| Tính giảm quá tiền / vượt trần | Sai lệch doanh thu và tiền phải thu | Rất cao: biên và trần tại unit, API, system |
| Nhận mã khi chưa đủ ngưỡng | Áp dụng sai chính sách khuyến mại | Cao: TC-01, TC-02, TC-09 |
| Áp mã trùng do gửi request lặp | Khấu trừ nhiều lần | Cao: TC-07 và kiểm tra đồng thời ở integration |
| Thông báo khó hiểu | Người dùng bỏ dở thanh toán | Trung bình đến cao tùy sản phẩm: kiểm thử thủ công và validation |
| Khác biệt cách hiển thị trên trình duyệt ít sử dụng | Trải nghiệm không đồng nhất | Xếp theo số người dùng và mức độ ảnh hưởng thực tế |

Khi thời gian ít, không chia đều công sức cho mọi tình huống. Chạy những ca chạm đến **tiền, tính nhất quán và đường đi quan trọng** trước; sau đó mở rộng sang tổ hợp hiếm và trải nghiệm phụ. Thứ tự thực tế phải dựa vào dữ liệu sản phẩm và mức độ rủi ro nhóm chấp nhận.

### 9.3. Một quyết định hoàn thành cần những gì?

Một bộ test có thể được xem là đủ để báo cáo kết quả trong phạm vi đã thống nhất khi:

- Các yêu cầu và điều kiện chấp nhận trọng yếu đã có test case có kết quả mới nhất.
- Mọi test bị Fail hoặc Blocked được ghi nguyên nhân và chuyển đúng người xử lý.
- Các defect nghiêm trọng đã được đánh giá và xử lý hoặc có quyết định chấp nhận rủi ro rõ ràng.
- Môi trường, dữ liệu, phiên bản build và bằng chứng đủ để kiểm tra lại.
- Những khoảng trống chưa kiểm thử được liệt kê minh bạch, kèm tác động có thể xảy ra.

**Không tồn tại một tỷ lệ Pass hay coverage duy nhất bảo đảm “không còn lỗi”**. Báo cáo kiểm thử là cách diễn đạt chất lượng bằng bằng chứng cùng giới hạn quan sát của bằng chứng đó.

## 10. Bài thực hành tự làm: từ một quy tắc đến một phép kiểm thử

Hãy dùng ví dụ SAVE10 và tự hoàn thành bài tập sau theo thứ tự:

1. **Giải thích:** Viết 3 câu chỉ ra error, defect và failure giả định khi ứng dụng giảm giá cho giỏ 499.999 VND.
2. **Xác định oracle:** Chọn R2 và R3, ghi công thức và kết quả kỳ vọng cho 499.999, 500.000 và 1.000.010 VND. Với dữ liệu cuối, mức giảm vẫn phải bằng 100.000 VND.
3. **Thiết kế:** Viết một test case mới cho giỏ 490.000 VND có phí vận chuyển 20.000 VND; trình bày ID, điều kiện trước, dữ liệu, các bước và kết quả kỳ vọng.
4. **Thực thi thử:** Trên môi trường học tập hoặc một hàm mô phỏng, chạy test case; ghi phiên bản, actual, Pass/Fail và bằng chứng. Nếu không có ứng dụng để chạy, ghi **Not Run** và nêu rõ đây mới là thiết kế.
5. **Phản hồi:** Giả sử actual là giảm 49.000 VND. Lập bug report với bước tái hiện, expected, actual và tác động. Phân biệt severity và priority.
6. **Đánh giá:** Gắn test case mới với R2, chỉ ra ít nhất hai rủi ro chưa phủ và đề xuất ca tiếp theo.

**Tiêu chí tự chấm:** Một người khác đọc test case có thể chuẩn bị đúng dữ liệu, chạy lại cùng bước, tự tính expected và biết dựa vào đâu để kết luận Pass/Fail. Nếu thiếu một trong các thông tin đó, hãy sửa test case trước khi tăng số lượng ca.

## 11. Những sai lầm người mới học thường gặp

| Thói quen | Hệ quả | Cách sửa |
| --- | --- | --- |
| Bấm thử nhiều nhưng không liên kết với yêu cầu | Khó giải thích đã kiểm tra điều gì | Gắn ID test case với yêu cầu hoặc rủi ro |
| Dùng expected mơ hồ như “hệ thống hoạt động đúng” | Không có tiêu chí Pass/Fail rõ | Ghi số tiền, trạng thái, thông báo hoặc phản hồi cụ thể |
| Chỉ kiểm tra tình huống hợp lệ | Bỏ sót lỗi tại biên và nhánh từ chối | Thêm phân vùng không hợp lệ, giá trị biên và bảng quyết định |
| Dữ liệu ca sau bị ca trước làm thay đổi | Test lúc Pass lúc Fail | Reset fixture/trạng thái; ghi môi trường và thời điểm |
| Đánh dấu Fail khi môi trường chưa sẵn sàng | Báo cáo sai chất lượng sản phẩm | Phân biệt Fail, Blocked và Not Run |
| Tin rằng số lượng test tự động lớn là đủ | Có thể bỏ sót rủi ro nghiệp vụ và trải nghiệm | Đánh giá oracle, mức bao phủ và tác động người dùng |
| Sau sửa lỗi chỉ chạy lại test đã Fail | Không phát hiện lỗi phát sinh do thay đổi | Kết hợp retest và regression test theo vùng ảnh hưởng |

Từ bài tập nhỏ này, bạn có thể áp dụng cùng quy trình cho đăng nhập, tìm kiếm, tạo đơn, chuyển tiền hoặc bất kỳ chức năng nào có điều kiện và kết quả quan sát được: **làm rõ yêu cầu → xác định rủi ro → thiết kế oracle và test case → chuẩn bị dữ liệu/môi trường → chạy và lưu bằng chứng → báo lỗi → đánh giá phạm vi còn thiếu**. Đó là nền tảng để đi xa hơn vào thiết kế kiểm thử và tự động hóa.
