# Kiểm thử động và quan sát hành vi dưới điều kiện cụ thể

**Chương:** Kiểm thử tĩnh và động  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích kiểm thử động là gì, khi nào cần thực thi phần mềm và vì sao kết quả phải được đánh giá trong những điều kiện xác định.
2. Phân biệt kiểm thử động với kiểm thử tĩnh, đồng thời hiểu cách hai hoạt động bổ trợ nhau.
3. Xác định điều kiện trước, đầu vào, trạng thái, môi trường, phụ thuộc và thời điểm có thể ảnh hưởng tới hành vi được quan sát.
4. Thiết lập kết quả mong đợi (expected), test oracle, dữ liệu và điểm quan sát để so sánh với kết quả thực tế (actual).
5. Chọn cách tiếp cận, cấp độ và kỹ thuật kiểm thử động phù hợp với mục tiêu và rủi ro.
6. Ghi nhận kết quả PASS, FAIL, BLOCKED hoặc INCONCLUSIVE một cách chính xác, có bằng chứng và giới hạn rõ ràng.

## 1. Vì sao phải quan sát phần mềm khi nó đang chạy?

Một hàm tính tổng có thể trông hợp lý khi đọc mã nguồn, nhưng vẫn trả kết quả sai khi nhận giá trị ở ranh giới. Một API có thể có schema đúng, nhưng khi chạy trong môi trường tích hợp lại timeout. Một giao diện có thể được review kỹ, nhưng trên thiết bị có màn hình nhỏ, người dùng không thể hoàn tất thao tác.

Để hiểu những tình huống đó, cần đưa phần mềm vào hoạt động với dữ liệu và điều kiện được chọn, sau đó quan sát hành vi thực tế. Đây là trọng tâm của **kiểm thử động (dynamic testing)**.

Kiểm thử động là hoạt động đánh giá phần mềm hoặc thành phần bằng cách thực thi nó, cung cấp đầu vào hoặc kích hoạt sự kiện, quan sát đầu ra/trạng thái/tác động và so sánh kết quả với tiêu chí mong đợi. Việc chạy có thể diễn ra ở cấp một hàm, một thành phần, một nhóm dịch vụ hoặc toàn bộ sản phẩm.

Ví dụ, quy tắc khuyến mãi quy định đơn hàng có tiền hàng từ 200.000 đồng được giảm 10%. Người kiểm thử chuẩn bị giỏ hàng đúng 200.000 đồng, áp dụng mã, rồi quan sát:

- Giao diện hiển thị mức giảm bao nhiêu?
- API trả về tổng tiền nào?
- Dữ liệu đơn hàng lưu mức giảm ra sao?
- Hệ thống có gửi đúng số tiền sang dịch vụ thanh toán không?

Nếu expected là giảm 20.000 đồng nhưng actual là 0 đồng, đó là một sai lệch có thể ghi nhận và điều tra. Nếu chỉ đọc mã nguồn, người kiểm thử có thể nghi ngờ điều kiện so sánh sai; nhưng thực thi với dữ liệu đúng ngưỡng mới cho thấy hành vi đó thực sự biểu hiện trong điều kiện đã thử.

**Kiểm thử động tạo bằng chứng về hành vi khi phần mềm chạy trong một phạm vi điều kiện cụ thể.** Kết quả luôn gắn với dữ liệu, trạng thái, phiên bản, môi trường và cách quan sát đã dùng.

## 2. Kiểm thử động và kiểm thử tĩnh

Hai cách tiếp cận trả lời các câu hỏi khác nhau và thường được sử dụng bổ trợ.

| Góc nhìn | Kiểm thử tĩnh (static testing) | Kiểm thử động (dynamic testing) |
|---|---|---|
| Có thực thi phần mềm không? | Không cần chạy phần mềm để đánh giá tạo phẩm. | Có thực thi phần mềm hoặc thành phần được kiểm tra. |
| Đối tượng thường gặp | Yêu cầu, thiết kế, mã nguồn, test case, tài liệu, cấu hình. | Hàm, module, API, dịch vụ, ứng dụng, hệ thống đang chạy. |
| Hoạt động | Review, walkthrough, inspection, phân tích tĩnh, lint, type checking. | Chạy test, nhập dữ liệu, kích hoạt luồng, quan sát phản hồi và trạng thái. |
| Loại vấn đề có thể phát hiện | Mơ hồ, mâu thuẫn, thiếu quy tắc, vi phạm chuẩn mã, một số lỗi cấu trúc. | Failure khi chạy, sai đầu ra, lỗi tích hợp, hiệu năng, hành vi theo trạng thái. |
| Bằng chứng | Nhận xét review, kết quả phân tích mã, danh sách phát hiện. | Test result, actual/expected, log, response, trace, metric, ảnh hoặc video. |
| Giới hạn | Không chứng minh hành vi thực tế ở môi trường chạy. | Chỉ kiểm tra các điều kiện đã thực thi; không thể chạy hết mọi đầu vào và trạng thái. |

Ví dụ với chức năng đăng nhập:

- Review yêu cầu có thể phát hiện chưa quy định số lần nhập sai tối đa.
- Phân tích tĩnh có thể phát hiện một nhánh xử lý giá trị null chưa được bảo vệ.
- Kiểm thử động có thể xác minh tài khoản bị khóa sau số lần thất bại đã thống nhất, token hết hạn bị từ chối và phiên đăng nhập được tạo đúng.

Một review tốt không thay thế việc chạy phần mềm. Một bộ test động tốt cũng không thay thế review yêu cầu, bởi test có thể chạy đúng theo một đặc tả còn thiếu hoặc sai nhu cầu. Kết hợp hai hoạt động giúp phát hiện vấn đề sớm và có bằng chứng ở nhiều góc nhìn.

## 3. Hành vi được quan sát phụ thuộc vào điều kiện nào?

Kết quả một lần chạy không chỉ phụ thuộc vào dòng mã được gọi. Nó còn phụ thuộc vào dữ liệu, trạng thái ban đầu, cấu hình, phụ thuộc bên ngoài và thời điểm thực thi.

### 3.1. Đầu vào

Đầu vào có thể là:

- Giá trị người dùng nhập vào biểu mẫu.
- Request gửi đến API.
- Message hoặc event được đưa vào hàng đợi.
- Tệp import, dữ liệu truy vấn hoặc bản ghi trong cơ sở dữ liệu.
- Tín hiệu từ thiết bị, cảm biến hoặc hệ thống bên ngoài.

Chọn đầu vào đại diện cho các phân hoạch hợp lệ, không hợp lệ, rỗng, null, quá dài, biên và các tổ hợp quan trọng. Cần ghi đơn vị và định dạng. Ví dụ 200.000 đồng khác với 200.000 đơn vị nhỏ nhất của tiền tệ; ngày 01/02 có thể mang nghĩa khác nhau theo định dạng vùng.

### 3.2. Trạng thái ban đầu

Trạng thái trước khi chạy có thể quyết định kết quả:

- Người dùng đã đăng nhập hay chưa?
- Đơn hàng đang PENDING, PAID hay CANCELLED?
- Kho còn bao nhiêu sản phẩm?
- Token đã được sử dụng hoặc hết hạn chưa?
- Cache có dữ liệu cũ không?
- Message đã được consumer xử lý trước đó chưa?

Nếu không kiểm soát trạng thái ban đầu, cùng một test có thể cho kết quả khác nhau giữa các lần chạy. Hãy mô tả rõ điều kiện trước và cách chuẩn bị dữ liệu.

### 3.3. Môi trường và cấu hình

Các yếu tố thường ảnh hưởng:

- Phiên bản ứng dụng, build, commit và schema.
- Hệ điều hành, trình duyệt, thiết bị, độ phân giải.
- Endpoint, feature flag, biến môi trường và quyền truy cập.
- Phiên bản database, message broker, runtime và thư viện.
- Múi giờ, locale, đồng hồ hệ thống, encoding.
- Tài nguyên CPU, bộ nhớ, kết nối mạng và giới hạn dịch vụ.

Một test PASS trên máy cá nhân không tự động chứng minh test sẽ PASS trên staging hoặc production. Khi kết quả khác nhau, cần so sánh điều kiện môi trường trước khi kết luận nguyên nhân.

### 3.4. Phụ thuộc và tương tác

Phần mềm có thể gọi dịch vụ khác, đọc/ghi cơ sở dữ liệu, phát sự kiện hoặc gửi yêu cầu tới nhà cung cấp bên ngoài. Các phụ thuộc có thể:

- Trả dữ liệu khác dự kiến.
- Phản hồi chậm hoặc timeout.
- Từ chối xác thực hoặc giới hạn tốc độ.
- Gửi callback lặp hoặc sai thứ tự.
- Thay đổi schema/phiên bản.

Khi kiểm thử một điểm tích hợp, cần xác định phụ thuộc nào dùng thật, phụ thuộc nào được giả lập và giới hạn của bằng chứng thu được.

### 3.5. Thời gian và tính đồng thời

Một số failure chỉ xuất hiện khi:

- Token vừa hết hạn.
- Job chạy đúng thời điểm chuyển ngày.
- Hai người cùng cập nhật một bản ghi.
- Callback đến trước phản hồi đồng bộ.
- Timeout xảy ra sau khi bên nhận đã xử lý yêu cầu.
- Hàng đợi tích tụ hoặc dịch vụ chịu tải cao.

Không nên chỉ dùng các test chạy tuần tự cho chức năng có rủi ro cạnh tranh. Hãy tạo điều kiện đồng thời có kiểm soát và quan sát trạng thái cuối.

## 4. Các bước thực hiện một hoạt động kiểm thử động

Một quy trình thực hành có thể chia thành tám bước:

### Bước 1. Xác định mục tiêu và phạm vi

Nêu rõ điều gì cần được xác minh hoặc đánh giá, đối tượng nào sẽ chạy và rủi ro nào cần bằng chứng. Ví dụ: xác minh API không cho người dùng xem hồ sơ của tài khoản khác.

### Bước 2. Xác định căn cứ và expected

Lấy expected từ yêu cầu, tiêu chí chấp nhận, hợp đồng API hoặc quy tắc đã được phê duyệt. Nếu căn cứ mâu thuẫn hoặc mơ hồ, cần làm rõ trước khi kết luận PASS/FAIL.

### Bước 3. Chọn điều kiện và dữ liệu

Xác định đầu vào, trạng thái ban đầu, vai trò, giá trị biên, phụ thuộc và điều kiện lỗi cần tạo. Dữ liệu phải đủ để kích hoạt hành vi đang kiểm tra.

### Bước 4. Chuẩn bị môi trường

Kiểm tra build, cấu hình, dịch vụ phụ thuộc, credential, dữ liệu nền, quyền truy cập và khả năng quan sát. Ghi nhận khác biệt quan trọng so với môi trường mục tiêu.

### Bước 5. Xác định cách thực thi

Chọn thao tác thủ công, script, framework tự động hoặc kết hợp. Với kiểm thử tự động, bảo đảm setup và teardown có thể lặp lại, test có timeout hợp lý và failure có thông tin chẩn đoán.

### Bước 6. Thực thi và quan sát

Chạy theo bước đã định. Thu thập kết quả ở các điểm cần thiết: giao diện, API, dữ liệu lưu, log, metric, trace hoặc sự kiện. Ghi thời điểm và định danh để liên kết bằng chứng.

### Bước 7. So sánh expected với actual

Đánh giá từng tiêu chí, không chỉ nhìn một thông báo tổng quát. Nếu có nhiều điều kiện, ghi rõ điều kiện nào đạt, điều kiện nào không đạt hoặc chưa thể xác minh.

### Bước 8. Ghi nhận, xử lý và chạy lại khi cần

Nếu actual khác expected, tạo defect với bước tái hiện và bằng chứng. Nếu test bị chặn, ghi rõ nguyên nhân. Sau khi có bản sửa, retest và regression theo phạm vi rủi ro.

~~~mermaid
flowchart TD
    A["Mục tiêu và căn cứ"] --> B["Điều kiện, dữ liệu, trạng thái"]
    B --> C["Chuẩn bị môi trường"]
    C --> D["Thực thi phần mềm"]
    D --> E["Quan sát actual và thu bằng chứng"]
    E --> F{"So với expected"}
    F -- "Khớp" --> G["Ghi PASS trong phạm vi đã thử"]
    F -- "Sai lệch" --> H["Ghi FAIL và tạo defect"]
    F -- "Không thể đánh giá" --> I["BLOCKED / INCONCLUSIVE"]
    H --> J["Sửa, retest, regression"]
    J --> C
~~~

## 5. Expected, actual và test oracle

### 5.1. Expected phải đến từ căn cứ đáng tin cậy

**Expected result** là kết quả mong đợi trong điều kiện đã nêu. Nó có thể là:

- Một giá trị cụ thể.
- Một trạng thái sau thao tác.
- Một phản hồi API hoặc thông báo.
- Một bất biến phải luôn được giữ.
- Một ngưỡng thời gian, tải hoặc mức sử dụng tài nguyên.
- Một hành vi từ chối hoặc không tạo side effect.

**Test oracle** là nguồn hoặc phương pháp giúp xác định expected. Ví dụ: đặc tả nghiệp vụ đã duyệt, bảng tính độc lập, công thức đã xác nhận, hợp đồng API, tiêu chuẩn hoặc kết quả tham chiếu có thẩm quyền.

Không nên dùng chính hàm đang kiểm thử để tính expected rồi so sánh với kết quả của nó. Nếu cùng một lỗi nằm trong cả hai phép tính, test có thể PASS giả.

### 5.2. Actual cần phản ánh điều hệ thống thực sự làm

Actual là kết quả quan sát khi chạy. Tùy test, cần kiểm tra nhiều lớp:

- Nội dung hiển thị trên UI.
- Status code và body của API.
- Trạng thái dữ liệu được lưu.
- Side effect như gửi email, trừ tồn kho hoặc tạo giao dịch.
- Sự kiện được phát hoặc tiêu thụ.
- Thời gian đáp ứng và tài nguyên.

Ví dụ API trả HTTP 200 nhưng đơn hàng chưa được lưu, hoặc UI báo thành công trong khi transaction bị rollback. Chỉ quan sát một lớp có thể bỏ sót sai lệch.

### 5.3. Các trạng thái kết quả

| Kết quả | Ý nghĩa | Ví dụ |
|---|---|---|
| **PASS** | Các tiêu chí đã xác định đều đạt trong điều kiện đã chạy | API trả 403 khi tài khoản không có quyền, dữ liệu không thay đổi |
| **FAIL** | Có ít nhất một tiêu chí không đạt và sai lệch được quan sát | Người không có quyền nhận dữ liệu hồ sơ riêng tư |
| **BLOCKED** | Không thể thực thi vì thiếu điều kiện cần thiết | Sandbox thanh toán ngừng hoạt động, không có credential hợp lệ |
| **INCONCLUSIVE** | Đã thực thi nhưng bằng chứng không đủ để kết luận | Log bị mất, kết quả không xác định được do môi trường bất ổn |
| **NOT RUN** | Chưa thực hiện | Test được lên kế hoạch nhưng chưa tới lượt |

PASS không có nghĩa toàn bộ sản phẩm không còn lỗi; nó chỉ nói rằng tiêu chí đã kiểm tra đạt trong điều kiện cụ thể. BLOCKED hoặc INCONCLUSIVE cũng không nên được tính như PASS.

## 6. Chọn cách tiếp cận và cấp độ kiểm thử động

### 6.1. Theo mức độ biết về cấu trúc bên trong

| Cách tiếp cận | Trọng tâm | Ví dụ |
|---|---|---|
| **Black-box** | Kiểm tra đầu vào/đầu ra và hành vi theo yêu cầu, không cần biết cấu trúc nội bộ | Gửi API request và xác minh response theo hợp đồng |
| **White-box** | Dùng hiểu biết về cấu trúc, nhánh, đường đi hoặc trạng thái nội bộ để thiết kế test | Kiểm tra từng nhánh điều kiện và exception path |
| **Grey-box** | Kết hợp hành vi bên ngoài với một phần hiểu biết nội bộ | Kiểm tra API đồng thời quan sát DB, queue và trace |

Đây là các góc nhìn thiết kế test, không phải ba loại sản phẩm tách biệt. Một hoạt động kiểm thử có thể kết hợp nhiều góc nhìn.

### 6.2. Theo cấp độ

| Cấp độ | Phạm vi thực thi | Câu hỏi chính |
|---|---|---|
| **Unit** | Hàm hoặc đơn vị nhỏ, thường cô lập dependency | Logic này có trả kết quả đúng với dữ liệu đã chọn không? |
| **Component** | Thành phần/module có thể gồm nhiều đơn vị | Thành phần có thực hiện đúng trách nhiệm và hợp đồng nội bộ không? |
| **Integration** | Tương tác giữa hai hay nhiều thành phần | Dữ liệu, giao thức, trạng thái và lỗi được trao đổi đúng không? |
| **System** | Hệ thống tích hợp như một sản phẩm | Các yêu cầu chức năng và phi chức năng có được đáp ứng không? |
| **Acceptance** | Hành vi theo nhu cầu và tiêu chí chấp nhận của bên liên quan | Sản phẩm có phù hợp mục đích sử dụng đã thống nhất không? |

Không nên đồng nhất cấp độ với loại kỹ thuật. Ví dụ, kiểm thử hiệu năng có thể được thực hiện ở cấp thành phần hoặc hệ thống; kiểm thử bảo mật có thể xuất hiện ở nhiều cấp.

### 6.3. Theo mục tiêu kiểm thử

- **Functional testing:** xác minh chức năng và quy tắc nghiệp vụ.
- **Non-functional testing:** đánh giá hiệu năng, khả năng sử dụng, tương thích, tin cậy, bảo mật và các đặc tính chất lượng khác.
- **Confirmation testing / retesting:** chạy lại điều kiện từng thất bại để xác minh bản sửa.
- **Regression testing:** kiểm tra hành vi hiện có có bị ảnh hưởng bởi thay đổi không.
- **Exploratory testing:** người kiểm thử vừa học sản phẩm, thiết kế thử nghiệm và quan sát kết quả, có ghi chép mục tiêu và phát hiện.

Một test có thể phục vụ nhiều mục tiêu, nhưng cần nói rõ tiêu chí nào đang được đánh giá để tránh kết luận quá rộng.

### 6.4. Thủ công và tự động

**Kiểm thử thủ công** phù hợp khi cần khám phá hành vi, đánh giá trải nghiệm, thử tương tác mới hoặc quan sát những tình huống khó mô tả đầy đủ bằng script.

**Kiểm thử tự động** phù hợp với quy tắc ổn định, chạy lặp lại thường xuyên, có expected rõ và có thể quan sát bằng máy. Tự động hóa giúp tăng tốc phản hồi và giảm thao tác lặp, nhưng cần đầu tư dữ liệu, môi trường, bảo trì và chẩn đoán.

Hai cách tiếp cận bổ trợ. Một nhóm có thể khám phá thủ công để tìm điều kiện lỗi, sau đó chuyển trường hợp ổn định thành test tự động ở cấp phù hợp.

## 7. Kỹ thuật thiết kế kiểm thử động

Chọn kỹ thuật dựa trên loại dữ liệu, quy tắc, trạng thái và rủi ro.

### 7.1. Phân hoạch tương đương

Chia đầu vào thành các nhóm được kỳ vọng xử lý tương tự, rồi chọn giá trị đại diện.

Ví dụ trường số lượng sản phẩm cho phép từ 1 đến 10:

| Phân hoạch | Giá trị thử | Expected |
|---|---:|---|
| Nhỏ hơn miền hợp lệ | 0 | Từ chối |
| Trong miền hợp lệ | 5 | Chấp nhận nếu còn hàng |
| Lớn hơn miền hợp lệ | 11 | Từ chối |
| Không phải số | abc | Báo lỗi dữ liệu |
| Bỏ trống | rỗng | Báo thiếu trường |

### 7.2. Phân tích giá trị biên

Kiểm tra ngay dưới, tại và ngay trên ranh giới. Với số lượng từ 1 đến 10, thử 0, 1, 2, 9, 10 và 11. Với tiền, thời gian và dung lượng, cần xác định đơn vị, độ chính xác và quy tắc làm tròn.

### 7.3. Bảng quyết định

Khi kết quả phụ thuộc nhiều điều kiện, lập bảng để thấy tổ hợp.

Ví dụ quyền xem báo cáo:

| Điều kiện / Quy tắc | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Đã đăng nhập | Có | Có | Có | Không |
| Có quyền REPORT_VIEW | Có | Không | Có | Có |
| Báo cáo thuộc phạm vi được phép | Có | Có | Không | Có |
| **Expected** | Cho phép | Từ chối | Từ chối | Yêu cầu đăng nhập |

### 7.4. Chuyển trạng thái

Phù hợp với đơn hàng, thanh toán, phiên đăng nhập, workflow và hàng đợi.

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Approved: xác nhận hợp lệ
    Pending --> Declined: bị từ chối
    Pending --> Expired: hết hạn
    Approved --> Refunded: hoàn tiền hợp lệ
    Declined --> [*]
    Expired --> [*]
~~~

Kiểm tra trạng thái hợp lệ, trạng thái bị cấm, sự kiện lặp và thứ tự sự kiện. Không chỉ kiểm tra rằng mỗi trạng thái có thể xuất hiện.

### 7.5. Exploratory testing

Đặt mục tiêu khám phá, ví dụ “tìm cách khiến tổng tiền hiển thị và tổng tiền được lưu không nhất quán”. Trong một phiên khám phá:

1. Xác định phạm vi và thời lượng.
2. Chuẩn bị dữ liệu và môi trường.
3. Nêu giả thuyết hoặc câu hỏi cần khám phá.
4. Thử các luồng, biến thể và điều kiện bất thường.
5. Ghi lại thao tác, quan sát và phát hiện.
6. Tạo test case tái hiện cho failure quan trọng.

Exploratory testing không có nghĩa là thao tác ngẫu nhiên không ghi chép. Nó cần mục tiêu, quan sát và khả năng chuyển phát hiện thành bằng chứng có thể lặp lại.

### 7.6. Kiểm thử lỗi và khả năng phục hồi

Tạo điều kiện lỗi có kiểm soát:

- Timeout trước hoặc sau khi dependency xử lý.
- Mất kết nối giữa các bước.
- Dữ liệu sai schema hoặc thiếu trường.
- Message lặp hoặc sai thứ tự.
- Dịch vụ phụ thuộc trả 429, 500 hoặc lỗi xác thực.
- Tài nguyên cạn hoặc hàng đợi tăng.

Expected không nhất thiết là hệ thống luôn thành công. Expected có thể là từ chối an toàn, giữ trạng thái nhất quán, không tạo side effect lặp và cung cấp thông tin phù hợp.

## 8. Quan sát hành vi: cần nhìn ở đâu?

Một test chỉ có giá trị khi có cách xác định actual. Chọn điểm quan sát theo rủi ro và kiến trúc.

| Điểm quan sát | Thông tin | Ví dụ |
|---|---|---|
| UI | Trạng thái, thông báo, nội dung, tương tác | Nút thanh toán chuyển sang trạng thái đang xử lý |
| API | Status, header, body, schema, latency | API trả 403 cho người không có quyền |
| Database | Bản ghi, trạng thái, ràng buộc và tính nhất quán | Không có đơn PAID khi giao dịch còn PENDING |
| Event/message | Event được phát, payload, ID, số lần giao | Một sự kiện OrderPaid được xử lý idempotent |
| Log | Lỗi, nhánh xử lý, cảnh báo | Timeout từ Payment Gateway |
| Metric | Tỷ lệ lỗi, latency, throughput, tài nguyên | p95 API dưới ngưỡng đã thống nhất |
| Trace | Đường đi xuyên dịch vụ và thời gian từng span | Xác định dịch vụ nào làm chậm luồng |
| Thiết bị/đầu ra vật lý | Tín hiệu, trạng thái phần cứng | Thiết bị thực sự bật/tắt theo lệnh |

### 8.1. Log, metric và trace bổ trợ nhau

- **Log** ghi sự kiện hoặc thông tin tại một thời điểm.
- **Metric** tổng hợp số liệu theo thời gian như tỷ lệ lỗi, độ trễ và mức sử dụng tài nguyên.
- **Trace** nối các bước của một request qua nhiều thành phần.

Với lỗi tích hợp, correlation ID hoặc trace ID giúp liên kết request từ đầu đến cuối. Cần đồng bộ thời gian hoặc ghi timezone để so sánh chính xác. Không log mật khẩu, token, secret hoặc dữ liệu cá nhân không cần thiết.

### 8.2. Quan sát phải có tiêu chí

Không nên thu thập mọi thứ rồi hy vọng tìm được vấn đề. Trước khi chạy, xác định:

- Cần quan sát biến nào?
- Nguồn nào là đáng tin cậy?
- Khi nào ghi nhận?
- Giá trị nào được xem là đạt?
- Có sai khác hợp lệ giữa UI, API và DB không?
- Dữ liệu quan sát có thể bị cache hoặc cập nhật trễ không?

Ví dụ, giao diện có thể cập nhật bất đồng bộ sau khi API trả về. Nếu yêu cầu cho phép eventual consistency trong 3 giây, test phải chờ theo điều kiện và deadline được xác định, thay vì yêu cầu UI đổi trạng thái tức thì.

## 9. Chuẩn bị môi trường và dữ liệu để kết quả có thể tái lập

### 9.1. Kiểm tra môi trường trước khi chạy

Checklist chuẩn bị:

- Build và phiên bản đúng với mục tiêu kiểm thử.
- Cấu hình, feature flag và endpoint đã xác nhận.
- Dependency cần thiết đang hoạt động hoặc được giả lập có chủ đích.
- Credential và quyền thử nghiệm còn hiệu lực.
- Database/schema tương thích với build.
- Đồng hồ, timezone và locale đúng điều kiện.
- Dữ liệu nền đã được tạo, cô lập và có thể dọn.
- Log/metric/trace đủ để quan sát nhưng không lộ dữ liệu nhạy cảm.

### 9.2. Dữ liệu thử

Ưu tiên dữ liệu giả hoặc dữ liệu đã được ẩn danh. Mỗi test nên có dữ liệu riêng khi có thể, nhất là khi chạy song song.

Với dữ liệu quan trọng, ghi:

- ID hoặc cách tạo dữ liệu.
- Trạng thái ban đầu.
- Các trường ảnh hưởng expected.
- Quy tắc làm sạch hoặc khôi phục.
- Những lần chạy trước có thể đã thay đổi dữ liệu không.

### 9.3. Kiểm soát phụ thuộc

Quyết định dùng dependency thật, sandbox hay test double:

- Test double giúp tạo phản hồi xác định và mô phỏng lỗi khó xảy ra.
- Sandbox xác minh giao thức và tích hợp thực ở mức nhà cung cấp cho phép.
- Môi trường tích hợp nội bộ kiểm tra các thành phần thật phối hợp.
- Production chỉ nên dùng giám sát hoặc phép thử an toàn đã được phê duyệt.

Ghi rõ phần nào đã dùng giả lập. Test với mock không chứng minh provider thật hoạt động đúng; test sandbox cũng không chứng minh mọi tải và lỗi production đã được bao phủ.

## 10. Ví dụ thực hành: kiểm thử động luồng thanh toán

### 10.1. Căn cứ và mục tiêu

Giả sử quy tắc nghiệp vụ đã được phê duyệt:

1. Khi gateway xác nhận APPROVED, đơn hàng được chuyển sang PAID.
2. Khi gateway trả PENDING, đơn hàng vẫn ở trạng thái chờ xác nhận.
3. Khi gateway trả DECLINED, đơn hàng không chuyển PAID.
4. Một thao tác thanh toán không được tạo hai giao dịch thu tiền thành công do retry hoặc callback lặp.
5. Callback phải được xác thực trước khi cập nhật trạng thái.

Mục tiêu: quan sát hành vi của Order Service và Payment Adapter trong các kết quả bình thường và lỗi, đồng thời kiểm tra trạng thái đơn và số giao dịch thực tế.

### 10.2. Các test case động

| ID | Điều kiện | Hành động | Expected |
|---|---|---|---|
| PAY-DYN-01 | Gateway trả APPROVED | Gửi yêu cầu thanh toán hợp lệ | Một giao dịch thành công; đơn chuyển PAID |
| PAY-DYN-02 | Gateway trả PENDING | Gửi yêu cầu hợp lệ | Đơn giữ trạng thái chờ; chưa đánh dấu PAID |
| PAY-DYN-03 | Gateway trả DECLINED | Gửi yêu cầu hợp lệ | Đơn không PAID; thông báo phù hợp |
| PAY-DYN-04 | Timeout trước khi gateway nhận request | Mô phỏng mất kết nối sớm | Không ghi nhận charge; retry theo chính sách |
| PAY-DYN-05 | Gateway đã xử lý nhưng response bị mất | Mô phỏng timeout sau xử lý | Tra cứu/retry an toàn; không thu tiền lần hai |
| PAY-DYN-06 | Callback hợp lệ được gửi hai lần | Phát lại cùng event ID trong sandbox | Trạng thái và side effect chỉ được áp dụng một cách idempotent |
| PAY-DYN-07 | Callback sai chữ ký | Gửi payload không hợp lệ | Bị từ chối; trạng thái đơn không đổi |
| PAY-DYN-08 | Callback cũ đến sau APPROVED | Gửi event theo thứ tự bất thường | Trạng thái không quay lùi trái quy tắc |

### 10.3. Test case chi tiết

| Thuộc tính | Nội dung |
|---|---|
| ID | PAY-DYN-02 |
| Mục tiêu | Xác minh PENDING không bị hiểu nhầm là thanh toán thành công |
| Điều kiện trước | Đơn hàng ở trạng thái AWAITING_PAYMENT; sandbox được cấu hình trả PENDING |
| Dữ liệu | Order ID thử nghiệm, amount/currency hợp lệ, idempotency key duy nhất |
| Bước 1 | Gửi yêu cầu khởi tạo thanh toán |
| Bước 2 | Quan sát response từ gateway adapter |
| Bước 3 | Kiểm tra trạng thái đơn trong API và DB |
| Bước 4 | Kiểm tra event đã phát và log/trace liên quan |
| Expected | Response biểu diễn PENDING; đơn vẫn chờ; không phát OrderPaid; không có charge thành công |
| Bằng chứng | Request/response đã che dữ liệu nhạy cảm, transaction ID sandbox, trạng thái DB, trace ID |
| Cleanup | Hủy hoặc đóng giao dịch sandbox theo quy trình thử nghiệm |

### 10.4. Quan sát nhiều lớp

Không kết luận chỉ từ response của gateway. Hãy đối chiếu:

1. Adapter đã chuyển đúng trạng thái PENDING chưa?
2. Order Service có giữ trạng thái chờ không?
3. Database có cập nhật đúng bản ghi và thời điểm không?
4. Có event OrderPaid bị phát nhầm không?
5. UI có hiển thị thông điệp “đang xác nhận” phù hợp không?

Nếu UI hiển thị đúng nhưng DB đã chuyển PAID, test vẫn FAIL. Nếu DB đúng nhưng event sai, test tích hợp cũng FAIL theo tiêu chí đã xác định.

### 10.5. Giới hạn của ví dụ

Các test dùng sandbox chỉ chứng minh hành vi trong phạm vi hợp đồng và khả năng mô phỏng của sandbox. Nếu sandbox không hỗ trợ timeout sau khi đã xử lý, cần dùng test double/fault injection ở lớp phù hợp và ghi rõ chưa xác minh trực tiếp hành vi của nhà cung cấp trong kịch bản đó.

Không tạo giao dịch thu tiền thật hoặc gửi tải lớn trên production để thử lỗi nếu chưa có phê duyệt và cơ chế an toàn. Dynamic testing phải kiểm soát tác động tới người dùng và dữ liệu.

## 11. Đọc kết quả và xử lý sai lệch

### 11.1. Khi test FAIL

Ghi nhận:

- Test ID, build, môi trường và thời điểm.
- Điều kiện trước và dữ liệu.
- Expected và actual.
- Tần suất tái hiện.
- Bằng chứng và correlation ID.
- Phạm vi/tác động quan sát được.

Sau đó xác định có thể tái hiện không, failure nằm ở UI/API/DB/dependency hay do test setup. Không kết luận root cause chỉ từ một triệu chứng.

### 11.2. Khi test BLOCKED

Ví dụ môi trường sandbox không hoạt động hoặc credential hết hạn. Ghi rõ điều kiện thiếu, ai có thể khôi phục, test nào bị ảnh hưởng và rủi ro chưa có bằng chứng. Không đánh dấu PASS để hoàn tất báo cáo.

### 11.3. Khi test INCONCLUSIVE

Có thể test đã chạy nhưng:

- Log bị thiếu.
- Trạng thái cuối chưa thể xác định.
- Môi trường thay đổi giữa chừng.
- Kết quả dao động mà chưa biết do sản phẩm hay môi trường.
- Expected chưa đủ rõ.

Hãy ghi bằng chứng hiện có và câu hỏi cần giải quyết. Có thể cần chạy lại sau khi khôi phục môi trường, thêm quan sát hoặc làm rõ căn cứ.

### 11.4. Retest và regression

Sau khi có bản sửa:

- Retest đúng điều kiện từng gây failure.
- Kiểm tra dữ liệu biên và nhánh gần đó.
- Chạy regression ở các luồng bị ảnh hưởng.
- Xác nhận phiên bản/build có chứa bản sửa.
- Ghi actual mới và bằng chứng.

Retest PASS chỉ xác nhận failure đã không còn trong điều kiện đã chạy; regression cung cấp thêm bằng chứng rằng thay đổi không phá vỡ hành vi liên quan.

## 12. Các vấn đề làm kết quả kiểm thử động thiếu tin cậy

### 12.1. Flaky test

Flaky test cho kết quả khác nhau giữa các lần chạy dù mã và điều kiện được cho là giống nhau. Nguyên nhân có thể là race condition, dữ liệu dùng chung, timing, phụ thuộc ngoài, thứ tự test, tài nguyên hoặc chính assertion không ổn định.

Không nên bỏ qua failure ngẫu nhiên. Ghi tần suất, build, môi trường, thời gian, trace và các lần chạy thành công/thất bại. Sau đó cô lập dữ liệu, kiểm soát đồng thời, thay dependency hoặc điều chỉnh cơ chế chờ theo deadline có căn cứ.

### 12.2. False positive và false negative

- **False positive:** test báo lỗi dù hành vi sản phẩm thực tế đáp ứng yêu cầu, thường do expected sai, môi trường hoặc test không ổn định.
- **False negative:** test PASS dù sản phẩm có lỗi, thường do assertion yếu, dữ liệu không kích hoạt defect hoặc test oracle dùng chung logic sai.

Ví dụ, test chỉ xác nhận API trả 200 nên không phát hiện đơn hàng bị lưu sai số tiền. Đây là test có thể tạo false negative đối với yêu cầu tính tiền.

### 12.3. Môi trường không đại diện

Một test PASS với database trống, một người dùng và không có tải không chứng minh hành vi đúng khi dữ liệu lớn, nhiều người dùng đồng thời hoặc dependency chậm. Ghi rõ giới hạn của môi trường và bổ sung kiểm thử theo rủi ro.

### 12.4. Assertion quá yếu hoặc quá chặt

- Quá yếu: chỉ kiểm tra status code, không kiểm tra trạng thái nghiệp vụ.
- Quá chặt: so sánh toàn bộ chuỗi lỗi hoặc thứ tự thuộc tính JSON không được hợp đồng quy định.

Assertion nên tập trung vào điều hợp đồng yêu cầu. Tránh kiểm tra những chi tiết không có ý nghĩa hoặc không ổn định.

### 12.5. Chạy test làm thay đổi dữ liệu dùng chung

Một test có thể tạo đơn, gửi email hoặc trừ tồn kho. Nếu không dọn dữ liệu hoặc cô lập tài khoản, test sau sẽ có kết quả khác. Dùng namespace/test account riêng, định danh theo lần chạy và quy trình cleanup an toàn.

## 13. An toàn và trách nhiệm khi thực thi

Kiểm thử động có thể gây tác động thật. Trước khi chạy:

- Xác nhận môi trường và quyền thực hiện.
- Dùng dữ liệu giả hoặc dữ liệu đã được phép.
- Không gửi email/SMS thật cho người dùng ngoài phạm vi thử.
- Không tạo giao dịch tài chính thật ngoài quy trình được duyệt.
- Không thử tải hoặc fault injection trên production khi chưa có kiểm soát.
- Bảo vệ token, cookie, secret, dữ liệu cá nhân và thông tin thanh toán.
- Có cách dừng, rollback, dọn dữ liệu và liên hệ người phụ trách khi cần.

Trong production, các hoạt động phù hợp thường là giám sát, smoke check an toàn, synthetic transaction được kiểm soát hoặc canary theo quy trình. Việc cố ý gây gián đoạn cần phê duyệt, phạm vi, thời gian và phương án khôi phục rõ ràng.

## 14. Checklist trước, trong và sau khi chạy test

### Trước khi chạy

- [ ] Mục tiêu và căn cứ kiểm thử đã rõ.
- [ ] Expected và test oracle có nguồn đáng tin cậy.
- [ ] Điều kiện trước, dữ liệu và vai trò đã được chuẩn bị.
- [ ] Build, môi trường, cấu hình và dependency đã được xác nhận.
- [ ] Điểm quan sát và bằng chứng cần thu thập đã xác định.
- [ ] Tác động của test và cách cleanup đã được đánh giá.

### Trong khi chạy

- [ ] Thực hiện đúng bước và ghi nhận sai khác.
- [ ] Ghi thời điểm, test ID, build và correlation ID.
- [ ] Quan sát các lớp liên quan, không chỉ UI hoặc status code.
- [ ] Không bỏ qua lỗi hoặc thay đổi dữ liệu để ép test PASS.

### Sau khi chạy

- [ ] Kết quả được phân loại PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT RUN.
- [ ] Expected và actual được lưu cùng bằng chứng.
- [ ] Defect được tạo hoặc liên kết khi có sai lệch.
- [ ] Dữ liệu thử được dọn/khôi phục theo quy trình.
- [ ] Giới hạn môi trường và rủi ro chưa kiểm tra được ghi rõ.

## 15. Bài tập vận dụng

### Bài tập 1 — Thiết kế test động cho giá trị biên

**Tình huống:** API đặt số lượng sản phẩm cho phép từ 1 đến 10. Hãy thiết kế các đầu vào và expected để kiểm tra miền hợp lệ.

**Gợi ý đáp án:**

- 0: từ chối vì dưới miền.
- 1: chấp nhận nếu sản phẩm còn hàng.
- 2: chấp nhận.
- 9: chấp nhận.
- 10: chấp nhận nếu còn đủ tồn kho.
- 11: từ chối vì vượt miền.
- Chuỗi không phải số, null và trường bị thiếu: xử lý theo hợp đồng validation.

Ngoài response, cần kiểm tra dữ liệu đơn hàng hoặc tồn kho không bị thay đổi khi request bị từ chối.

### Bài tập 2 — Phân biệt PASS và BLOCKED

**Tình huống:** Test thanh toán được thiết kế đúng, nhưng sandbox của nhà cung cấp đang bảo trì. Developer đề nghị đánh dấu PASS vì mã adapter đã được unit test.

**Gợi ý đáp án:**

Không thể đánh dấu integration test PASS. Kết quả integration là BLOCKED do dependency không sẵn sàng. Unit test của adapter có thể PASS như một bằng chứng riêng, nhưng không thay thế kiểm tra giao tiếp sandbox. Ghi rõ phần đã xác minh và phần còn thiếu.

### Bài tập 3 — Quan sát nhiều lớp

**Tình huống:** API trả 200 và UI hiện “Đăng ký thành công”, nhưng database không có bản ghi ghi danh.

Hãy phân loại kết quả và nêu bằng chứng cần thu thập.

**Gợi ý đáp án:**

Đây là FAIL nếu căn cứ yêu cầu phải lưu đăng ký trước khi thông báo thành công. Thu thập request/response, build, correlation ID, log giao dịch, trạng thái DB, trace và thời điểm kiểm tra. Kiểm tra khả năng cập nhật bất đồng bộ hoặc đọc nhầm replica trước khi kết luận cơ chế lỗi. Expected/actual cần nêu rõ thời gian chờ được phép nếu hệ thống dùng eventual consistency.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Kiểm thử động khác kiểm thử tĩnh ở điểm cốt lõi nào?  
**Đáp án:** Kiểm thử động thực thi phần mềm và quan sát hành vi; kiểm thử tĩnh đánh giá tạo phẩm mà không cần chạy phần mềm.

**Câu 2.** Vì sao phải ghi điều kiện môi trường khi báo cáo kết quả?  
**Đáp án:** Vì hành vi có thể phụ thuộc build, cấu hình, dữ liệu, dependency, thiết bị và thời điểm; thiếu ngữ cảnh làm kết quả khó tái hiện.

**Câu 3.** HTTP 200 có đủ để đánh dấu test thanh toán PASS không?  
**Đáp án:** Không. Cần kiểm tra trạng thái nghiệp vụ, giao dịch, dữ liệu lưu và side effect theo hợp đồng.

**Câu 4.** Khi nào nên đánh dấu BLOCKED?  
**Đáp án:** Khi không thể thực thi do thiếu điều kiện cần thiết như môi trường, quyền, dữ liệu hoặc dependency; không được tính như PASS.

**Câu 5.** Vì sao cần test lại sau khi sửa defect?  
**Đáp án:** Retest xác minh failure ban đầu đã được xử lý; regression kiểm tra thay đổi không làm hỏng hành vi liên quan.

**Câu 6.** Một test PASS chứng minh điều gì?  
**Đáp án:** Các tiêu chí cụ thể đã kiểm tra đạt trong điều kiện, dữ liệu, phiên bản và môi trường đã ghi; nó không chứng minh toàn bộ phần mềm không còn lỗi.

## Ghi nhớ

Kiểm thử động đánh giá phần mềm bằng cách **thực thi trong điều kiện xác định, quan sát actual và so sánh với expected có căn cứ**. Kết quả chỉ đáng tin khi người kiểm thử kiểm soát được dữ liệu, trạng thái, môi trường, dependency, thời điểm và cách quan sát.

Chọn cấp độ, phương pháp và kỹ thuật theo mục tiêu/rủi ro; kết hợp UI, API, DB, event, log, metric và trace khi cần. Ghi rõ PASS, FAIL, BLOCKED hay INCONCLUSIVE, bảo vệ dữ liệu và giới hạn tác động. Kiểm thử động cung cấp bằng chứng về hành vi đã chạy, còn kiểm thử tĩnh và các hoạt động chất lượng khác giúp mở rộng phạm vi đánh giá sản phẩm.
