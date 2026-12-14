# Mô hình tư duy: đối tượng, điều kiện, thao tác, quan sát và kết luận

Một phép kiểm thử tốt không bắt đầu bằng câu “bấm vào đâu?”, mà bắt đầu bằng câu “đang kiểm tra hành vi nào, trong hoàn cảnh nào và bằng chứng nào cho phép kết luận?”. Nếu chỉ thao tác trên phần mềm rồi thấy màn hình “có vẻ đúng”, người kiểm thử rất dễ bỏ sót lỗi ở dữ liệu, trạng thái, tích hợp hoặc các trường hợp biên. Ngược lại, nếu xác định rõ đối tượng, điều kiện, thao tác, quan sát và kết luận, ta có thể biến một yêu cầu thành một phép thử có thể thực hiện lại, giải thích và đánh giá.

Bài học thuộc **Bức tranh kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**. Mô hình năm thành phần ở đây là nền tảng để học tiếp cách phân biệt error, defect và failure; verification và validation; các cấp độ, loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường; lựa chọn kiểm thử thủ công hoặc tự động; ghi nhận lỗi và đánh giá mức bao phủ dựa trên rủi ro.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò và ranh giới của **đối tượng – điều kiện – thao tác – quan sát – kết luận** trong một phép kiểm thử.
2. Chuyển một quy tắc nghiệp vụ thành test case có dữ liệu đầu vào, các bước thực hiện, kết quả kỳ vọng và tiêu chí phán định rõ ràng.
3. Phân biệt **điều đã quan sát** với **điều kỳ vọng**, cũng như phân biệt một kết quả FAIL với kết luận về nguyên nhân gây lỗi.
4. Nhận biết khi nào phép thử có thể kết luận PASS, FAIL, BLOCKED hoặc INCONCLUSIVE.
5. Áp dụng cùng mô hình cho kiểm thử thủ công, tự động, các cấp độ kiểm thử và lựa chọn kịch bản theo rủi ro.

## 1. Năm câu hỏi tạo nên một phép kiểm thử

Có thể coi mỗi lần kiểm thử như một thí nghiệm có kiểm soát. Ta tạo điều kiện ban đầu, tác động lên hệ thống, quan sát phản ứng và đối chiếu với tiêu chí đã xác định **trước khi chạy**.

| Thành phần | Câu hỏi cần trả lời | Sản phẩm cần ghi lại | Nhầm lẫn thường gặp |
| --- | --- | --- | --- |
| **1. Đối tượng (Object under test)** | Thành phần/hành vi nào đang được kiểm tra? Ranh giới đến đâu? | Tên chức năng, phiên bản, giao diện hoặc quy tắc cần kiểm chứng | Ghi chung chung “kiểm thử website” |
| **2. Điều kiện (Conditions)** | Hệ thống và dữ liệu phải ở trạng thái nào? Những yếu tố nào có thể làm kết quả thay đổi? | Tiền điều kiện, môi trường, dữ liệu, quyền, cấu hình, giả định | Bỏ qua trạng thái trước đó hoặc dữ liệu phụ thuộc |
| **3. Thao tác (Actions)** | Ai/cái gì kích thích hệ thống, theo thứ tự nào? | Chuỗi bước, yêu cầu API, sự kiện hoặc tác động được kiểm soát | Liệt kê cú nhấp chuột mà không nêu mục đích |
| **4. Quan sát (Observations)** | Những tín hiệu nào sẽ được đo/ghi nhận; thực tế xảy ra điều gì? | Kết quả thực tế, phản hồi, thay đổi trạng thái, thời gian, bằng chứng | Xem màn hình hiển thị là bằng chứng duy nhất |
| **5. Kết luận (Verdict)** | Kết quả thực tế có thỏa tiêu chí kỳ vọng đáng tin cậy không? | PASS/FAIL/BLOCKED/INCONCLUSIVE, lý do và liên kết bằng chứng | Gắn nhãn PASS khi chưa đo hoặc FAIL khi chưa rõ quy tắc |

~~~mermaid
flowchart LR
    A["Yêu cầu và rủi ro"] --> B["Đối tượng"]
    B --> C["Điều kiện"]
    C --> D["Thao tác"]
    D --> E["Quan sát thực tế"]
    E --> G["Đối chiếu và kết luận"]
    F["Kết quả kỳ vọng / test oracle"] --> G
~~~

**Điểm mấu chốt:** “Quan sát” là bằng chứng về điều phần mềm **đã làm**, còn “kỳ vọng” là chuẩn về điều phần mềm **phải làm**. Kết luận chỉ có ý nghĩa khi hai vế được so sánh trong đúng điều kiện. Mô hình này áp dụng được cho một hàm nhỏ, một API, cả luồng nghiệp vụ hoặc một thuộc tính chất lượng như hiệu năng.

### 1.1. Xác định đối tượng đủ hẹp để biết mình đang kiểm tra gì

**Đối tượng kiểm thử** (system/component under test, thường viết SUT) có thể là:

- **Đơn vị mã nguồn:** hàm tính phí vận chuyển, hàm kiểm tra mật khẩu, quy tắc giảm giá.
- **Điểm tích hợp:** API đặt hàng gọi dịch vụ thanh toán; đồng bộ trạng thái giữa giao diện và cơ sở dữ liệu.
- **Luồng đầu cuối:** khách tạo đơn, thanh toán giả lập và nhận xác nhận.
- **Thuộc tính:** chỉ người có quyền mới tải được báo cáo; 95% yêu cầu có thời gian phản hồi dưới ngưỡng đã thống nhất.

Đối tượng nên có **ranh giới quan sát được**. “Kiểm tra giỏ hàng” chưa đủ cụ thể; “kiểm tra cách tổng thanh toán được tính khi áp mã giảm giá tại bước checkout” giúp xác định rõ dữ liệu cần chuẩn bị, bước thực hiện và phép so sánh. Với bài kiểm thử tích hợp, cần nêu phần nào là thực, phần nào là mô phỏng (mock/stub), vì ranh giới này ảnh hưởng đến kết luận.

Một yêu cầu có thể sinh nhiều test case. Mỗi test case nên có một **mục tiêu phán định rõ ràng**; trong trường hợp cần kiểm tra tính nhất quán giữa nhiều vị trí, có thể dùng nhiều điều kiện khẳng định (assertion) để kiểm tra cùng mục tiêu đó.

### 1.2. Điều kiện: thiết kế điểm xuất phát, không chỉ chọn dữ liệu đầu vào

Điều kiện là những yếu tố phải đúng **trước khi** hoặc **trong khi** thao tác để phép thử có ý nghĩa. Ít nhất hãy cân nhắc:

| Nhóm điều kiện | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| Dữ liệu | Giá trị, định dạng, biên, quan hệ dữ liệu là gì? | Tổng tiền hàng 600.000 VND, mã SALE10 còn hiệu lực |
| Trạng thái | Hệ thống đã có điều gì từ trước? | Giỏ có hàng; người dùng chưa dùng mã trước đó |
| Danh tính và quyền | Ai thực hiện, được phép làm gì? | Tài khoản đủ điều kiện sử dụng mã |
| Môi trường và phiên bản | Chạy ở đâu, trên bản build nào? | Staging, bản ứng dụng X, API phiên bản Y |
| Phụ thuộc bên ngoài | Dịch vụ nào có thể quyết định kết quả? | Dịch vụ giá, kho, thanh toán giả lập |
| Thời gian và cấu hình | Có phụ thuộc đồng hồ, múi giờ, feature flag? | Mã chưa hết hạn theo múi giờ nghiệp vụ |
| Thiết bị và kết nối | Hệ điều hành, trình duyệt, tốc độ mạng có liên quan? | Trình duyệt được hỗ trợ, mạng ổn định |

Không cần ghi mọi đặc tính của thế giới vào mọi test case. Hãy ghi các điều kiện **có thể làm thay đổi kết quả** hoặc cần để người khác tái hiện thử nghiệm. Một bài kiểm tra logic tính toán thuần túy có thể không cần chỉ rõ trình duyệt; một lỗi chỉ xuất hiện trên thiết bị di động thì nhất thiết phải ghi nền tảng và phiên bản.

Phân biệt hai loại điều kiện:

- **Tiền điều kiện (precondition):** phải đúng để bắt đầu. Ví dụ người dùng đã đăng nhập và giỏ đã có hàng.
- **Dữ liệu/kích thích đầu vào:** giá trị đưa vào lúc thực hiện. Ví dụ nhập SALE10 ở bước áp mã; tổng tiền hàng đã được thiết lập trong quá trình chuẩn bị.

Điều kiện tốt thường **có thể tạo lại** bằng dữ liệu seed, fixture hoặc bước setup, và **có thể dọn dẹp** sau khi chạy. Dùng chung tài khoản hoặc đơn hàng thay đổi không kiểm soát sẽ khiến hai người làm cùng test case cho kết quả khác nhau.

### 1.3. Thao tác: chuỗi tác động có thứ tự và có thể lặp lại

Thao tác mô tả hành động cụ thể của người dùng hoặc hệ thống, ví dụ gửi yêu cầu HTTP, nhấn nút “Áp dụng mã”, đặt lịch một tác vụ hay chủ động làm dịch vụ phụ thuộc trả lỗi.

Một chuỗi thao tác tốt:

1. Có **thứ tự rõ ràng**; nếu thứ tự là bản chất lỗi, phải thể hiện đúng.
2. Nêu **đầu vào cần thiết** ở mỗi bước; không viết “nhập thông tin hợp lệ” nếu giá trị cụ thể quyết định kết quả.
3. Chỉ rõ **điểm quan sát** sau bước quan trọng; không mặc nhiên cho rằng nhấn nút đồng nghĩa xử lý đã hoàn tất.
4. Tránh phụ thuộc vào thao tác ngẫu nhiên, chờ một khoảng tùy ý, hoặc thao tác không liên quan đến mục tiêu kiểm thử.

Ví dụ “đăng nhập và thử mã” không thể tái hiện chắc chắn. “Đăng nhập bằng tài khoản đủ điều kiện A, chuẩn bị giỏ 600.000 VND, nhập SALE10 rồi chọn Áp dụng” rõ ràng hơn. Trong tự động hóa, nên chờ **điều kiện nghiệp vụ đã xảy ra** (phản hồi API, trạng thái cập nhật) thay vì cố định chờ hai giây.

### 1.4. Quan sát: thu thập tín hiệu đủ mạnh để phát hiện sai lệch

Không phải mọi hành vi đúng/sai đều hiện ra ở màn hình. Hãy xác định **điểm quan sát** dựa trên mục tiêu kiểm thử:

- **Đầu ra trực tiếp:** giá trị trả về, mã trạng thái HTTP, nội dung thông báo, số tiền hiển thị.
- **Tác động phụ:** bản ghi đơn hàng, số lần trừ tồn kho, thư thông báo, sự kiện trên hàng đợi.
- **Trạng thái sau thao tác:** quyền truy cập, phiên đăng nhập, số lần nhập sai còn lại, tính bền vững sau tải lại trang.
- **Thuộc tính phi chức năng:** thời gian phản hồi, tỷ lệ lỗi, mức sử dụng tài nguyên, việc dữ liệu nhạy cảm có bị lộ hay không.
- **Bằng chứng hỗ trợ:** timestamp, ID yêu cầu/đơn hàng, log liên quan, ảnh chụp hoặc bản ghi mạng đã loại bỏ thông tin bí mật.

Quan sát là **dữ liệu thực tế**: “API trả tổng tiền 630.000 VND” là quan sát; “API bị lỗi” là diễn giải phải được chứng minh bằng quy tắc kỳ vọng. Một thông báo thành công không chứng minh giao dịch đã được lưu; ngược lại, một bản ghi đã lưu không chứng minh giao diện trả đúng trạng thái cho người dùng. Chọn số điểm đo theo **rủi ro của hành vi**.

Trước khi chạy, xác định **test oracle**: nguồn hoặc nguyên tắc giúp phân biệt kết quả đúng và sai. Oracle có thể là đặc tả được phê duyệt, tiêu chí chấp nhận, công thức nghiệp vụ, hợp đồng API, bất biến toán học hoặc một hệ thống tham chiếu đã được kiểm chứng. Hãy ghi cả **nguồn và phiên bản quy tắc** khi chúng có thể thay đổi.

Oracle không phải chỉ là “hệ thống hiện đang làm như vậy”. Nếu đặc tả chưa nêu cách làm tròn tiền, hai người có thể đo cùng một số tiền nhưng đi đến hai kết luận trái ngược. Khi thiếu oracle, phải làm rõ yêu cầu hoặc ghi kết quả **INCONCLUSIVE**, không tự đặt quy tắc rồi tuyên bố phần mềm sai.

### 1.5. Kết luận: phán định có phạm vi và có bằng chứng

| Kết quả | Khi nào dùng | Ví dụ |
| --- | --- | --- |
| **PASS** | Đã chạy trong điều kiện hợp lệ và **toàn bộ tiêu chí bắt buộc** đều khớp kỳ vọng | Tổng tiền hiển thị và tổng tiền đã lưu cùng bằng 570.000 VND |
| **FAIL** | Đã chạy hợp lệ, có sai lệch giữa thực tế và một tiêu chí kỳ vọng đáng tin cậy | Giao diện hiển thị 570.000 VND nhưng đơn được lưu thành 630.000 VND |
| **BLOCKED** | Không thể thực hiện/hoàn tất phép thử vì thiếu tiền điều kiện hoặc phụ thuộc | Môi trường staging không truy cập được dịch vụ tạo đơn |
| **INCONCLUSIVE** | Có thực thi nhưng chứng cứ hoặc oracle không đủ để xác định đúng/sai | Không có quy tắc làm tròn cho số tiền lẻ; log mất dấu yêu cầu |

Tên trạng thái có thể khác theo công cụ quản lý test, nhưng **ý nghĩa phải được định nghĩa nhất quán** trong nhóm. FAIL là kết quả phép thử, **chưa tự động chứng minh** có defect trong code sản phẩm: nguyên nhân cũng có thể là dữ liệu setup sai, test script sai, môi trường không nhất quán hoặc yêu cầu bị hiểu sai. Cần phân tích thêm để mở bug report chính xác.

Khi kết luận, ghi rõ **phạm vi**: PASS của một test case ở build và môi trường cụ thể không có nghĩa toàn hệ thống không còn lỗi; BLOCKED cũng không được tính như PASS.

## 2. Ví dụ xuyên suốt: kiểm thử mã giảm giá ở checkout

Giả sử đặc tả nghiệp vụ được chốt như sau:

> Mã SALE10 giảm **10% tiền hàng** khi tiền hàng **từ 500.000 VND trở lên**, mức giảm tối đa **100.000 VND**. Phí vận chuyển cố định **30.000 VND** và không được giảm. Tổng phải thanh toán bằng tiền hàng trừ tiền giảm cộng phí vận chuyển. Giao diện checkout và đơn hàng được lưu phải nhất quán.

Trong ví dụ này, quy tắc áp dụng cho tài khoản đủ điều kiện, mã còn hạn, một đơn không dùng khuyến mãi khác và **không phát sinh thuế hoặc phụ phí**. Tiền hàng và phí được biểu diễn bằng số nguyên VND. Những giả định này là **điều kiện của ví dụ**, không phải quy tắc mặc định cho mọi hệ thống.

Công thức oracle:

~~~text
nếu tiền_hàng < 500000:
    giảm_giá = 0
ngược_lại:
    giảm_giá = min(10% × tiền_hàng, 100000)

tổng_thanh_toán = tiền_hàng - giảm_giá + 30000
~~~

Với dữ liệu 600.000 VND, giảm giá là 60.000 VND; tổng thanh toán phải bằng **600.000 − 60.000 + 30.000 = 570.000 VND**.

### 2.1. Viết một test case hoàn chỉnh

**Mã test:** TC-PROMO-001  
**Tên:** Áp SALE10 cho giỏ 600.000 VND và lưu đúng tổng thanh toán  
**Nguồn kỳ vọng:** Quy tắc SALE10 và công thức tính tổng phía trên  
**Mức ưu tiên:** Cao, vì sai tiền có thể ảnh hưởng trực tiếp khách hàng và đối soát.

| Thành phần | Định nghĩa trong test case TC-PROMO-001 |
| --- | --- |
| **Đối tượng** | Luồng tính tiền, hiển thị và lưu tổng thanh toán khi áp SALE10 ở checkout |
| **Điều kiện** | Môi trường staging với thanh toán giả lập; tài khoản đủ điều kiện; mã còn hạn và chưa dùng; giỏ có tiền hàng chính xác 600.000 VND; phí giao 30.000 VND; không có khuyến mãi, thuế hay phụ phí khác |
| **Thao tác** | (1) Mở checkout với giỏ đã chuẩn bị; (2) nhập SALE10; (3) chọn Áp dụng; (4) kiểm tra phần tổng tiền; (5) xác nhận đơn qua thanh toán giả lập; (6) truy xuất đơn vừa tạo theo ID |
| **Quan sát cần thu** | Số tiền giảm, phí giao, tổng thanh toán trên UI; phản hồi đặt hàng; số tiền giảm, phí và tổng trong đơn đã lưu; ID đơn để liên kết bằng chứng |
| **Kỳ vọng/oracle** | Giảm 60.000 VND; phí 30.000 VND; tổng 570.000 VND trên UI và trong đơn đã lưu; một đơn tương ứng được tạo |
| **Kết luận** | PASS nếu mọi tiêu chí bắt buộc đều khớp; FAIL nếu có sai lệch xác minh được; BLOCKED nếu không thể xác nhận đơn vì phụ thuộc hỏng; INCONCLUSIVE nếu dữ liệu quan sát không đủ tin cậy |

**Biên bản chạy giả định:**

| Điểm đo | Kỳ vọng | Thực tế thu được | Đánh giá |
| --- | ---: | ---: | --- |
| Giảm giá trên UI | 60.000 VND | 60.000 VND | Khớp |
| Phí vận chuyển trên UI | 30.000 VND | 30.000 VND | Khớp |
| Tổng thanh toán trên UI | 570.000 VND | 570.000 VND | Khớp |
| Tổng tiền lưu trên đơn | 570.000 VND | 630.000 VND | **Không khớp** |

Trong tình huống giả định này, **TC-PROMO-001 = FAIL**: có bằng chứng về tổng tiền lưu khác quy tắc đã chốt, dù màn hình đúng. Người kiểm thử ghi lại ID đơn, build, dữ liệu đầu vào và phản hồi liên quan; sau đó nhóm phân tích xem sai lệch nằm ở logic lưu đơn, truyền dữ liệu, cấu hình hay một nguyên nhân khác. Chưa nên ghi nguyên nhân “hàm lưu đơn bị lỗi” khi chưa điều tra.

### 2.2. Thay điều kiện để khám phá các lớp hành vi

Giữ đối tượng và quy tắc, thay **tiền hàng** để tạo các phép thử độc lập:

| Nhóm trường hợp | Tiền hàng | Giảm giá kỳ vọng | Tổng phải trả (đã cộng 30.000 phí) | Điều muốn xác minh |
| --- | ---: | ---: | ---: | --- |
| Dưới ngưỡng | 400.000 | 0 | 430.000 | Không được giảm khi chưa đủ điều kiện |
| Sát dưới biên | 499.999 | 0 | 529.999 | Phân biệt nhỏ hơn với từ-ngưỡng-trở-lên |
| Đúng tại biên | 500.000 | 50.000 | 480.000 | Điều kiện “≥ 500.000” được áp dụng đúng |
| Trường hợp điển hình | 600.000 | 60.000 | 570.000 | Tính mức giảm 10% và phí độc lập |
| Vượt trần giảm | 1.500.000 | 100.000 | 1.430.000 | Giảm giá bị chặn ở mức tối đa |

Mỗi hàng là một **bộ điều kiện** có thể cho một test case riêng; bước và điểm quan sát có thể dùng chung. Đây là cách kết hợp **phân hoạch tương đương** (đại diện cho các nhóm đầu vào có hành vi giống nhau) với **phân tích giá trị biên** (đánh mạnh vào điểm chuyển từ nhóm này sang nhóm khác).

Tại giá trị 500.001 VND, phép tính 10% tạo ra phần lẻ của VND. Vì đặc tả ví dụ **chưa quy định cách làm tròn**, không nên tự khẳng định con số cuối cùng. Hãy bổ sung quy tắc làm tròn rồi mới đặt oracle cho trường hợp này. Việc nhận ra một khoảng trống trong đặc tả cũng là kết quả có giá trị của hoạt động thiết kế kiểm thử.

### 2.3. Cùng mục tiêu, hai cách thực hiện

**Kiểm thử thủ công:** người thực hiện chuẩn bị giỏ hàng, nhập mã, quan sát tổng tiền, dùng công cụ nội bộ được phép để đọc đơn đã lưu và ghi chứng cứ. Phù hợp khi luồng mới, giao diện thay đổi nhanh hoặc cần đánh giá yếu tố cảm nhận như độ rõ ràng của thông báo.

**Kiểm thử tự động:** script thiết lập fixture, gọi các hành động tương đương, chờ trạng thái nghiệp vụ ổn định rồi so sánh kết quả với oracle. Một mã giả minh họa:

~~~text
givenAccount(eligible = true, couponUnused = true)
givenCart(goodsTotal = 600000, shippingFee = 30000)

checkout.applyCoupon("SALE10")
checkout.waitUntilTotalsUpdated()
assert(checkout.discount == 60000)
assert(checkout.shipping == 30000)
assert(checkout.total == 570000)

orderId = checkout.placeOrderWithSandboxPayment()
savedOrder = orders.readById(orderId)
assert(savedOrder.discount == 60000)
assert(savedOrder.total == 570000)
~~~

Đây là **mã giả**, không phải đoạn lệnh chạy trực tiếp trên một dự án cụ thể. Một tự động hóa có giá trị cần kiểm soát dữ liệu, đồng bộ đúng thời điểm và kiểm tra **đúng kết quả**, thay vì chỉ xác nhận rằng trình duyệt mở được trang hay thao tác bấm nút không báo lỗi. Nếu script tự tính kỳ vọng bằng chính hàm đang được kiểm thử, cùng một sai sót có thể xuất hiện ở cả hai bên và tạo **PASS giả**; nên lấy kỳ vọng từ quy tắc độc lập khi khả thi.

## 3. Năm thành phần giúp tránh những sai lệch tư duy nào?

### 3.1. Nhầm thao tác với bằng chứng

**Phát biểu yếu:** “Nhấn Đặt hàng thành công, vậy tính tiền đúng.”

**Vấn đề:** đây chỉ là thao tác và có thể là một tín hiệu UI. Chưa biết tổng đã lưu, phí đã cộng hay mã chỉ được dùng một lần.

**Sửa:** nêu đối tượng là tính và lưu tổng đơn; chuẩn bị giỏ cùng mã; thực hiện đặt hàng qua sandbox; quan sát tổng trên UI và đơn đã lưu; so sánh với oracle. Nếu đơn chưa được tạo do gateway gián đoạn thì ghi BLOCKED cho phần cần xác thực, không tự suy diễn PASS.

### 3.2. Nhầm kết quả thực tế với kết quả kỳ vọng

**Phát biểu yếu:** “Hệ thống hiển thị 630.000 VND nên kết quả kỳ vọng là 630.000 VND.”

**Vấn đề:** lấy chính phần mềm làm chuẩn sẽ che giấu defect.

**Sửa:** xác định 570.000 VND từ quy tắc trước khi chạy; lưu 630.000 VND dưới cột **thực tế**; phân tích sai lệch. Nếu nghiệp vụ chưa thống nhất cách tính, đánh dấu oracle chưa đủ và làm rõ trước khi chấm.

### 3.3. Nhầm FAIL với nguyên nhân kỹ thuật

**Phát biểu yếu:** “Test FAIL, chắc chắn API đặt hàng viết sai.”

**Vấn đề:** FAIL xác định **có chênh lệch** ở một điểm đo. Nó chưa chỉ ra nguồn gốc chênh lệch. Chạy sai tài khoản, dùng dữ liệu cũ, môi trường đặt phí khác, hoặc assert nhầm trường cũng có thể tạo FAIL.

**Sửa:** trước tiên xác minh lại điều kiện, nguồn oracle, điểm đo và độ tin cậy của test. Khi chứng cứ cho thấy hành vi của sản phẩm trái yêu cầu, ghi defect và phối hợp tìm nguyên nhân.

### 3.4. Nhầm chạy đủ bước với kiểm thử đủ rủi ro

Một test case PASS ở 600.000 VND không chứng minh đã kiểm tra biên 500.000 VND, trần 100.000 VND, việc dùng lại mã hay ghi nhận đơn. Kiểm thử có chất lượng là chọn **điều kiện và điểm quan sát theo lớp rủi ro**; số lần nhấp chuột hay số lượng test case đơn thuần không nói lên mức bao phủ.

## 4. Liên hệ với những khái niệm nền tảng của kiểm thử

### 4.1. Error, defect và failure nằm ở đâu trong mô hình?

- **Error (sai sót của con người):** một người hiểu nhầm “từ 500.000 trở lên” thành “lớn hơn 500.000”.
- **Defect/fault (khiếm khuyết):** logic thực thi được viết với điều kiện “tiền hàng > 500.000” thay vì “tiền hàng ≥ 500.000”.
- **Failure (biểu hiện sai khi chạy):** ở điều kiện tiền hàng đúng 500.000 VND, hệ thống không giảm 50.000 VND như yêu cầu.

Mô hình năm thành phần giúp **tạo điều kiện** để failure lộ ra (chọn đúng biên), **kích hoạt** nó (áp mã), **quan sát** sai lệch (không có giảm giá) và **kết luận** theo oracle (FAIL). Một defect có thể tồn tại lâu mà chưa bộc lộ failure nếu điều kiện kích hoạt chưa xảy ra; cũng có thể có failure do môi trường hoặc tương tác chưa được giải thích ngay bằng một defect cụ thể.

### 4.2. Verification và validation là hai loại câu hỏi khác nhau

**Verification** hỏi: *Sản phẩm được xây dựng có đúng theo đặc tả, thiết kế hoặc hợp đồng đã xác định không?* Với SALE10, việc so tổng đã lưu với công thức 10%, ngưỡng và trần là một hoạt động verification.

**Validation** hỏi: *Sản phẩm có đáp ứng nhu cầu sử dụng và mục đích nghiệp vụ thực tế không?* Ví dụ dù công thức đúng, nếu tổng thanh toán thay đổi gây bất ngờ cho khách hoặc chương trình khuyến mãi không phù hợp cách người dùng mua hàng, sản phẩm có thể chưa đạt mục tiêu sử dụng. Validation có thể cần kiểm thử chấp nhận, quan sát người dùng hoặc đánh giá bối cảnh thực tế ngoài các phép so sánh công thức.

Cả hai đều có thể dùng cấu trúc năm thành phần; **khác nhau ở câu hỏi, đối tượng đánh giá và nguồn oracle**.

### 4.3. Các cấp độ kiểm thử thay đổi ranh giới đối tượng

| Cấp độ | Đối tượng ví dụ | Điều kiện và thao tác | Quan sát và kết luận |
| --- | --- | --- | --- |
| **Unit** | Hàm tính mức giảm | Truyền tiền hàng 500.000, ngưỡng và trần | Hàm trả 50.000; đối chiếu công thức |
| **Integration** | Checkout phối hợp dịch vụ mã giảm giá | Chuẩn bị giỏ, cấu hình dịch vụ thật hoặc mô phỏng rõ ràng, gọi API | Dữ liệu qua ranh giới dịch vụ đúng; xử lý lỗi phụ thuộc phù hợp hợp đồng |
| **System/end-to-end** | Toàn luồng áp mã và đặt hàng | Tài khoản, giỏ, checkout, thanh toán giả lập | UI, phản hồi và đơn đã lưu nhất quán |
| **Acceptance** | Quy trình dùng khuyến mãi từ góc nhìn nghiệp vụ | Người đại diện nghiệp vụ thực hiện kịch bản đã thống nhất | Đáp ứng tiêu chí chấp nhận và phù hợp cách sử dụng mong đợi |

Một PASS ở unit không thay cho integration; một PASS ở end-to-end không đảm bảo đã xét đủ biên của hàm. Chúng bổ sung nhau vì **đối tượng và điểm quan sát khác nhau**.

### 4.4. Các loại kiểm thử thay đổi thuộc tính được quan sát

Với cùng một luồng đặt hàng:

- **Chức năng:** số tiền tính và lưu có đúng không?
- **Bảo mật/phân quyền:** tài khoản không đủ quyền có thể dùng mã dành riêng không? Có lộ dữ liệu thanh toán khi trả lỗi không?
- **Hiệu năng:** phản hồi áp mã có đạt ngưỡng thời gian đã thỏa thuận dưới tải mục tiêu không?
- **Độ tin cậy/khả năng phục hồi:** nếu dịch vụ khuyến mãi hết thời gian chờ, hệ thống có xử lý theo quy tắc fallback đã xác định không?
- **Khả dụng:** khách có nhìn rõ số tiền được giảm và tổng cuối trước khi xác nhận không?

Không thể kết luận một thuộc tính chỉ bằng oracle của thuộc tính khác: tổng tiền đúng chưa nói lên độ nhanh, tính an toàn hoặc mức độ dễ hiểu.

## 5. Thiết kế test case từ yêu cầu bằng một quy trình thực hành

### Bước 1: Chuyển câu yêu cầu thành hành vi kiểm chứng được

Yêu cầu “mã SALE10 hoạt động đúng” quá rộng. Hãy tách thành các phát biểu dạng **khi – thì**:

> Khi tài khoản đủ điều kiện áp SALE10 cho đơn có tiền hàng từ 500.000 VND, thì số tiền giảm bằng 10% tiền hàng nhưng không quá 100.000 VND; phí giao 30.000 VND không bị giảm.

Ghi nguồn quy tắc, phiên bản và câu hỏi chưa rõ. Đừng lấy cách triển khai hiện tại làm định nghĩa cho “đúng”.

### Bước 2: Xác định ranh giới và các yếu tố làm thay đổi hành vi

Chọn đối tượng cần kiểm thử (hàm, API hay luồng); liệt kê tiền hàng, trạng thái mã, danh tính, phí và phụ thuộc. Phân nhóm điều kiện **hợp lệ – không hợp lệ**, **dưới biên – tại biên – trên biên**, **trạng thái mới – đã sử dụng** nếu nghiệp vụ có quy định về dùng lại.

Không được tự giả định rằng mã hết hạn phải trả thông điệp cụ thể nếu tài liệu chưa nói rõ; đó là điểm cần trao đổi để có oracle.

### Bước 3: Chọn phép thử có giá trị trước

Ưu tiên nơi có **khả năng xảy ra sai lệch và hậu quả lớn**: ví dụ sai tổng đơn ảnh hưởng tiền, sai quyền có thể lộ dữ liệu; lỗi hiển thị thẩm mỹ đơn lẻ thường có tác động khác. Các phép thử có giá trị cao ở đây gồm biên 500.000, trần giảm 100.000, tính nhất quán UI–đơn đã lưu và kiểm soát mã theo quyền.

### Bước 4: Chốt oracle và điểm đo trước khi thao tác

Viết rõ công thức kỳ vọng cho từng trường hợp, thời điểm cần đo và nguồn quan sát phù hợp. Với xử lý bất đồng bộ, định nghĩa **điều kiện hoàn tất** và thời hạn chờ có cơ sở; không khẳng định FAIL chỉ vì kiểm tra quá sớm. Với thuộc tính hiệu năng, phải có ngưỡng, cấu hình tải và cách lấy mẫu đã thỏa thuận.

### Bước 5: Viết bước, chuẩn bị dữ liệu, chạy và ghi kết quả

Cần ít nhất: ID, mục tiêu, nguồn yêu cầu, phiên bản/build, môi trường, tiền điều kiện, dữ liệu, các bước, oracle, các quan sát thực tế, kết luận, bằng chứng và liên kết defect nếu có. Dữ liệu thử cần tái tạo được; hành động tạo đơn nên dùng sandbox hoặc cơ chế an toàn đã được cấp phép. Ẩn hoặc làm giả dữ liệu cá nhân, khóa truy cập, token và thông tin thanh toán trong ảnh chụp/log.

### Bước 6: Phân tích khi kết quả bất thường

Nếu FAIL, hỏi lần lượt: đúng phiên bản yêu cầu chưa; setup và dữ liệu có sạch không; điểm đo có phản ánh đúng giao dịch không; phép so sánh của test có đúng không; sai lệch có tái hiện không? Khi xác định hành vi không phù hợp yêu cầu, tạo báo cáo lỗi có **bước tái hiện, expected/actual, mức ảnh hưởng và chứng cứ**. Nếu không thể chạy, ghi BLOCKED kèm phụ thuộc; nếu thiếu chuẩn phán định, ghi INCONCLUSIVE và làm rõ oracle.

## 6. Đánh giá mức bao phủ theo rủi ro, không theo số lượt bấm

Có thể lập ma trận kiểm thử theo hành vi và rủi ro, ví dụ:

| Rủi ro nghiệp vụ/kỹ thuật | Điều kiện nên ưu tiên | Thao tác và điểm quan sát trọng tâm | Lý do |
| --- | --- | --- | --- |
| Tính sai số tiền | Ngay dưới/tại ngưỡng; vượt trần giảm | Áp mã; so tổng và giảm giá | Tác động trực tiếp đến thanh toán |
| UI và dữ liệu đã lưu lệch nhau | Trường hợp điển hình và biên | Đặt đơn sandbox; so UI/API/bản ghi đơn | Có thể gây đối soát sai dù màn hình đúng |
| Áp dụng sai đối tượng | Tài khoản đủ và không đủ điều kiện | Áp mã; quan sát quyết định cho phép/từ chối | Nguy cơ dùng ưu đãi sai quy tắc |
| Dùng mã nhiều lần trái quy định | Mã đã dùng, nhiều phiên đồng thời | Gửi yêu cầu liên tiếp/đồng thời; kiểm số lần sử dụng | Lỗi trạng thái và race condition |
| Lỗi dịch vụ phụ thuộc | Dịch vụ mã chậm hoặc không phản hồi | Gửi áp mã; quan sát lỗi, timeout, khả năng khôi phục | Tránh đơn hàng rơi vào trạng thái không rõ |

Các hàng về quyền, dùng mã nhiều lần và lỗi phụ thuộc chỉ có thể có **kỳ vọng cụ thể** sau khi nghiệp vụ xác định quy tắc tương ứng. Ma trận chỉ ra **cần làm rõ và cần kiểm tra điều gì**, không tự ban hành yêu cầu cho sản phẩm.

Một cách đơn giản để ưu tiên là xem **mức tác động × khả năng xảy ra**, sau đó cân nhắc khả năng phát hiện lỗi bằng những phép thử hiện có. Không có một phép nhân hay chỉ số phần trăm bao phủ duy nhất đảm bảo chất lượng; thang đánh giá phải nhất quán, minh bạch và phù hợp dự án.

Khi báo cáo bao phủ, hãy gắn test case với **yêu cầu, rủi ro, phân nhóm dữ liệu và điểm quan sát**. Ví dụ “đã kiểm tra 5 nhóm tiền hàng, gồm biên ngưỡng và trần; chưa kiểm tra trường hợp đồng thời vì thiếu quy tắc dùng lại mã” hữu ích hơn “đã chạy 20 test case”. Nếu dùng code coverage, nhớ rằng việc đi qua một dòng hoặc nhánh mã **không tự chứng minh** assert đúng hay oracle đủ mạnh.

## 7. Chẩn đoán nhanh những test case chưa đáng tin

| Dấu hiệu | Thành phần còn yếu | Cách cải thiện |
| --- | --- | --- |
| “Kiểm tra chức năng đặt hàng” | Đối tượng | Nêu hành vi và ranh giới chính xác |
| “Dùng dữ liệu bất kỳ” | Điều kiện | Chọn dữ liệu cụ thể theo nhóm và biên |
| “Thử vài lần rồi xem” | Thao tác | Ghi thứ tự thao tác và cách thiết lập trạng thái |
| “Thấy thông báo thành công là được” | Quan sát | Đo đầu ra và trạng thái tồn tại sau giao dịch |
| “Hình như số tiền sai” | Oracle/kết luận | Ghi công thức, expected, actual và chênh lệch |
| “Tự động hóa lúc được lúc không” | Điều kiện, đồng bộ, quan sát | Kiểm soát fixture, phụ thuộc, thời điểm xác nhận; điều tra test không ổn định (flaky) |
| “Không chạy được nhưng vẫn PASS” | Kết luận | Phân biệt BLOCKED với PASS; ghi nguyên nhân chặn |

Hãy tự hỏi: **Một người khác có thể lặp lại phép thử và đi đến cùng kết luận từ cùng bằng chứng không?** Nếu câu trả lời là không, cần củng cố một hoặc nhiều thành phần của mô hình.

## 8. Bài tập tự luyện và lời giải định hướng

**Tình huống:** một dịch vụ cho phép người dùng đã đăng nhập tải lên tệp PDF dung lượng **không vượt quá 10 MiB** (10 × 1.024 × 1.024 byte). Khi tải thành công, hệ thống phải trả về liên kết tệp. Yêu cầu chưa nêu thời gian phản hồi, xử lý trùng tên hay chính sách đối với tệp không phải PDF.

**Yêu cầu thực hành:**

1. Viết năm thành phần cho kịch bản tải lên một PDF 8 MiB thành công.
2. Đề xuất ba dữ liệu biên để kiểm tra giới hạn dung lượng.
3. Giải thích bạn sẽ ghi kết luận gì nếu dịch vụ lưu trữ không khả dụng; và ghi gì nếu một tệp đuôi .pdf nhưng nội dung không phải PDF được chấp nhận trong khi chưa có quy định kiểm tra nội dung.

**Lời giải định hướng:**

| Thành phần | Kịch bản tải lên PDF 8 MiB |
| --- | --- |
| Đối tượng | Hành vi nhận PDF của API/luồng upload và trả liên kết sau lưu thành công |
| Điều kiện | Tài khoản đăng nhập hợp lệ; môi trường kiểm thử có kho lưu trữ hoạt động; tệp PDF hợp lệ đúng 8 MiB; chưa có dữ liệu thử gây xung đột |
| Thao tác | Chọn tệp, gửi yêu cầu tải lên, chờ xử lý hoàn tất và nhận phản hồi |
| Quan sát | Mã/kết quả phản hồi, liên kết trả về; truy cập được tài nguyên thử theo quyền được quy định nếu có oracle cho điều đó |
| Kết luận | PASS khi phản hồi và liên kết đáp ứng yêu cầu; FAIL nếu hệ thống hoàn tất xử lý nhưng không trả liên kết như yêu cầu; BLOCKED nếu kho lưu trữ không khả dụng làm phép thử không thể hoàn thành |

Ba giá trị biên phù hợp: **10 MiB − 1 byte**, **đúng 10 MiB**, **10 MiB + 1 byte**. Theo quy tắc “không vượt quá 10 MiB”, hai tệp đầu phải được cho phép về **mặt dung lượng**, còn tệp thứ ba phải bị từ chối về mặt dung lượng. Cần thống nhất thêm mã lỗi, thông báo và cách xử lý sau khi từ chối nếu muốn kiểm chứng chi tiết đó.

Với tệp “giả PDF”, nếu yêu cầu chỉ nói “tệp PDF” mà chưa xác định kiểm tra định dạng bằng phần mở rộng, MIME hay nội dung, **chưa đủ cơ sở** để kết luận một cách chắc chắn theo mọi diễn giải. Hãy làm rõ oracle, ghi lại quan sát và dùng INCONCLUSIVE khi cần. Không thể tuyên bố hệ thống an toàn chỉ vì kiểm tra phần mở rộng tệp.

## 9. Danh sách kiểm tra trước khi chốt một test case

- [ ] **Đối tượng** đã đủ rõ: hành vi, ranh giới và phiên bản cần kiểm tra?
- [ ] **Điều kiện** có dữ liệu, trạng thái, quyền, môi trường và phụ thuộc liên quan, đồng thời có thể tái tạo?
- [ ] **Thao tác** có thứ tự và đầu vào đủ rõ cho người khác làm lại?
- [ ] **Quan sát** có điểm đo cho các kết quả quan trọng, kể cả trạng thái sau thao tác nếu cần?
- [ ] **Oracle** có nguồn đáng tin, được xác định trước và không phụ thuộc mù quáng vào chính kết quả cần kiểm thử?
- [ ] **Kết luận** phản ánh đúng PASS/FAIL/BLOCKED/INCONCLUSIVE, có bằng chứng và giới hạn phạm vi?
- [ ] **Rủi ro** có được phản ánh qua điều kiện biên, trường hợp âm, quyền, tích hợp và thuộc tính chất lượng có liên quan?

**Ghi nhớ:** một phép kiểm thử có thể được mô tả bằng câu hoàn chỉnh: *“Với **đối tượng** X, trong **điều kiện** Y, khi thực hiện **thao tác** Z, ta **quan sát** các tín hiệu A, B và **kết luận** dựa trên sự phù hợp với oracle C.”* Từ cách nghĩ đó, test case không còn là danh sách nút bấm; nó trở thành một phép kiểm chứng có thể lặp lại, giải thích và ưu tiên theo rủi ro.
