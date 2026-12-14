# Bằng chứng cho sự phù hợp kỹ thuật và bằng chứng cho giá trị sử dụng

## 1. Một tính năng có thể “đúng đặc tả” nhưng vẫn khó sử dụng

Giả sử nhóm vừa triển khai chức năng **đặt lịch khám trực tuyến**. Các bài kiểm thử tự động đều đạt: hệ thống chỉ nhận lịch còn trống, lưu đúng ngày giờ, trả mã xác nhận và không tạo lịch trùng. Tuy nhiên, trong buổi quan sát thử, nhiều người tham gia không tìm thấy nút Xác nhận; một số người thoát trang vì không chắc lịch đã được ghi nhận.

Sản phẩm có **bằng chứng phù hợp kỹ thuật** nhưng chưa có đủ **bằng chứng đáp ứng nhu cầu sử dụng**. Ở chiều ngược lại, người dùng có thể rất thích giao diện và đặt lịch dễ dàng trong buổi thử nghiệm, nhưng hệ thống vẫn có nguy cơ nhận hai người vào cùng một khung giờ khi tải tăng cao.

Trong chương **Xác minh và xác nhận** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này đi sâu vào cách lựa chọn, tạo, đọc và kết hợp hai nhóm bằng chứng:

- **Verification (xác minh):** sản phẩm hoặc hiện vật được xây dựng **phù hợp với yêu cầu, thiết kế, quy tắc và tiêu chí đã xác định** ở mức nào?
- **Validation (xác nhận):** sản phẩm **phù hợp với nhu cầu, mục đích và bối cảnh sử dụng thực tế** ở mức nào?

Khi hoàn thành bài, bạn sẽ có khả năng:

1. Viết một **nhận định cần chứng minh** (*claim*) trước khi chọn phép kiểm tra.
2. Phân biệt bằng chứng về sự tuân thủ kỹ thuật với bằng chứng về kết quả người dùng và nghiệp vụ.
3. Thiết kế test case có *oracle*, dữ liệu, môi trường, kết quả thực tế và bằng chứng truy xuất được.
4. Xây dựng tiêu chí đánh giá giá trị sử dụng bằng quan sát, nghiên cứu người dùng và chỉ số vận hành thích hợp.
5. Biết bằng chứng nào **đủ để phát biểu một kết luận có giới hạn**, bằng chứng nào còn yếu hoặc thiếu.
6. Kết nối yêu cầu, rủi ro, kiểm thử kỹ thuật, đánh giá sử dụng và quyết định phát hành bằng một ma trận truy vết.

**Lưu ý về phạm vi:** Tình huống đặt lịch khám, mọi tiêu chí và số đo trong bài đều là **giả định minh họa**. Chúng không đại diện cho một bệnh viện, cơ sở y tế hay chính sách vận hành cụ thể. Khi kiểm thử thực tế, phải dùng quy tắc đã được bên có thẩm quyền xác nhận và dữ liệu thử nghiệm không chứa thông tin sức khỏe thật.

## 2. Phân biệt bản chất của verification và validation

### 2.1. Hai câu hỏi có liên quan nhưng không trùng nhau

| Góc nhìn | Verification — Xác minh | Validation — Xác nhận |
| --- | --- | --- |
| **Câu hỏi gốc** | Ta đang xây dựng sản phẩm **đúng theo cơ sở đã định nghĩa** chứ? | Ta đang xây dựng **thứ phù hợp với nhu cầu và mục đích sử dụng** chứ? |
| **Đối chiếu với** | Yêu cầu chức năng/phi chức năng, đặc tả, thiết kế, hợp đồng API, quy tắc dữ liệu, tiêu chí chấp nhận | Công việc và mục tiêu của người dùng, bối cảnh sử dụng, nhu cầu nghiệp vụ, trải nghiệm, tác động thực tế |
| **Đầu ra thường gặp** | Kết quả review, báo cáo phân tích tĩnh, test case Pass/Fail, log, response, đo hiệu năng | Kết quả thử tác vụ, mức hoàn thành công việc, quan sát hành vi, phản hồi người dùng, kết quả pilot và chỉ số sử dụng |
| **Kết luận điển hình** | “Với dữ liệu và build đã kiểm tra, API đáp ứng đúng điều kiện không đặt trùng lịch.” | “Trong bối cảnh thử nghiệm xác định, người tham gia hiểu trạng thái đặt lịch và hoàn thành tác vụ theo mục tiêu.” |
| **Giới hạn** | Đặc tả có thể chưa phản ánh đúng nhu cầu; một số điều kiện chưa được kiểm tra | Người tham gia hoặc bối cảnh có thể không đại diện; đánh giá trải nghiệm không chứng minh mọi quy tắc kỹ thuật đều đúng |

Hai hoạt động đều thuộc bảo đảm chất lượng. Chúng **không tương ứng một-một** với “máy kiểm tra” và “người dùng kiểm tra”. Verification có thể thực hiện qua review thủ công hoặc kiểm thử tự động; validation có thể gồm nghiên cứu người dùng, thử nghiệm có kịch bản, thẩm định nghiệp vụ và phân tích số liệu, đôi khi cũng sử dụng công cụ tự động.

### 2.2. Verification không đồng nghĩa chỉ chạy test

**Verification** có thể được thực hiện trên nhiều hiện vật, ngay cả khi chương trình chưa chạy:

- **Review yêu cầu:** xem quy tắc có rõ ràng, nhất quán, có thể kiểm tra và không mâu thuẫn.
- **Review thiết kế:** xác minh mô hình trạng thái, cơ chế chống đặt trùng và cách xử lý retry.
- **Kiểm tra tĩnh mã nguồn:** lint, type check, static analysis, rà soát khả năng truy cập, review security.
- **Kiểm thử động:** unit, integration, system, kiểm thử hợp đồng API, hiệu năng, bảo mật theo phạm vi được cấp quyền.
- **Kiểm tra hiện vật triển khai:** schema/migration, cấu hình bắt buộc, tương thích phiên bản và khả năng truy vết.

Ví dụ, test API Pass có thể xác minh **một hành vi chạy được**; review thiết kế có thể cung cấp bằng chứng về **cách ngăn cập nhật đồng thời**. Hai loại bằng chứng có điểm mạnh khác nhau và bổ sung cho nhau.

### 2.3. Validation không đồng nghĩa chỉ có UAT

**User Acceptance Testing (UAT)** có thể đóng góp cho validation nếu đánh giá khả năng sản phẩm đáp ứng mục đích của người dùng/nghiệp vụ. Nhưng một buổi UAT chỉ đi theo checklist “bấm nút A, thấy chữ B” về bản chất chủ yếu kiểm tra **tuân thủ các tiêu chí đã viết**; nó chưa chắc chứng minh người dùng sẽ hiểu, tin tưởng hoặc có thể hoàn thành công việc trong đời thực.

Bằng chứng validation có thể đến từ:

- Phỏng vấn và quan sát trước khi xây sản phẩm để kiểm tra **nhu cầu**.
- Thử prototype để đánh giá **khả năng hiểu và tính khả dụng** của giải pháp.
- Thử tác vụ với người dùng phù hợp và kịch bản sát thực tế.
- Pilot giới hạn với giám sát rõ ràng để xem kết quả trong bối cảnh vận hành.
- Phân tích hành vi sử dụng, phản hồi hỗ trợ, kết quả nghiệp vụ và tác động sau phát hành.

Validation có thể bắt đầu **trước khi viết code**, được lặp lại trong phát triển và tiếp tục sau phát hành. Không phải đợi có bản production mới được đánh giá giá trị sử dụng.

### 2.4. Một thay đổi có thể cần cả hai nhóm bằng chứng

Ví dụ nhóm đổi nút “Lưu” thành “Đặt lịch”:

- **Bằng chứng verification:** nút có nhãn đúng theo thiết kế, keyboard có thể kích hoạt, hành động gọi đúng API, phản hồi được xử lý đúng.
- **Bằng chứng validation:** người dùng nhận ra đây là hành động cuối cùng để giữ khung giờ; họ không nhầm việc chọn khung giờ với việc đã xác nhận đặt lịch.

Cả hai đều cần nhưng nhằm bảo vệ **hai nhận định khác nhau**.

## 3. Bằng chứng là gì và một bằng chứng mạnh cần đáp ứng điều gì?

### 3.1. Từ nhận định đến bằng chứng và kết luận

Một báo cáo chất lượng nên đi theo cấu trúc:

**Nhận định cần chứng minh → Tiêu chí đánh giá → Cách thu thập → Kết quả quan sát → Giới hạn → Kết luận.**

Ví dụ:

| Thành phần | Nội dung minh họa |
| --- | --- |
| **Claim** | “Hệ thống không đặt trùng hai người vào một khung giờ chỉ có một chỗ.” |
| **Tiêu chí** | Trong điều kiện xác định, tối đa một lượt đặt lịch được xác nhận cho cùng bác sĩ và khung giờ có sức chứa 1 |
| **Cách thu thập** | Gửi hai request gần đồng thời, xác minh phản hồi và dữ liệu cuối trong hệ thống |
| **Kết quả quan sát giả định** | Một yêu cầu thành công; một bị từ chối đúng quy tắc; chỉ một lịch xác nhận được lưu |
| **Giới hạn** | Chạy trên staging, chưa kiểm tra lỗi phân vùng mạng hoặc tải cao kéo dài |
| **Kết luận phù hợp** | “Ca kiểm tra đồng thời này đạt trên build và cấu hình đã ghi nhận”; chưa thể kết luận mọi tình huống đều an toàn |

Một ảnh giao diện “Đặt lịch thành công” là bằng chứng **UI đã hiển thị thông báo**. Nếu nhận định cần chứng minh là **không có hai bản ghi trùng**, còn cần truy vấn trạng thái có thẩm quyền qua API/database/log phù hợp.

### 3.2. Năm thuộc tính giúp đánh giá chất lượng bằng chứng

| Thuộc tính | Câu hỏi kiểm tra | Dấu hiệu bằng chứng yếu |
| --- | --- | --- |
| **Liên quan (relevance)** | Dữ liệu có thực sự chứng minh nhận định cần đánh giá? | Chụp màn hình UI để khẳng định DB không có bản ghi trùng |
| **Đáng tin cậy (reliability)** | Phương pháp, phép đo và công cụ có đủ chính xác và ổn định? | Công cụ tải sai cấu hình, test oracle không được phê duyệt |
| **Đại diện (representativeness)** | Dữ liệu, người tham gia và môi trường có phù hợp phạm vi kết luận? | Dùng chỉ nhân viên nội bộ để khẳng định mọi khách hàng thao tác dễ |
| **Truy vết (traceability)** | Có biết yêu cầu nào, build nào, test nào, dữ liệu nào tạo kết quả? | Chỉ ghi “đã test OK” không có ngày, môi trường và điều kiện |
| **Kịp thời và tái lập (currency/reproducibility)** | Bằng chứng còn đúng với phiên bản hiện tại? Người khác có thể kiểm tra lại? | Lấy kết quả từ build cũ trước khi sửa logic quan trọng |

Chất lượng bằng chứng **không tăng tự động** vì có nhiều ảnh chụp, nhiều test case hoặc nhiều dòng log. Bằng chứng ít nhưng đúng câu hỏi, có nguồn rõ, có điều kiện kiểm tra được thường hữu ích hơn số lượng lớn các kết quả không gắn với rủi ro.

### 3.3. Phân biệt “đã thấy”, “suy ra” và “chưa biết”

Ví dụ khi test tình huống retry đặt lịch:

- **Đã quan sát:** Hai request được gửi, chỉ một bản ghi confirmed ở thời điểm kiểm tra.
- **Suy luận có căn cứ giới hạn:** Cơ chế hiện tại có vẻ ngăn đặt trùng trong tổ hợp thử nghiệm này.
- **Chưa biết:** Hệ thống có xử lý đúng khi nhận hàng nghìn request đồng thời, DB failover hoặc queue xử lý trễ hay không.

Đừng viết “đảm bảo không bao giờ trùng lịch” từ một lần chạy thử. Hãy nói rõ phạm vi, môi trường và rủi ro còn lại.

## 4. Xây dựng bằng chứng phù hợp kỹ thuật

### 4.1. Bắt đầu bằng cơ sở đánh giá đủ rõ

Xét tính năng đặt lịch minh họa:

| ID | Yêu cầu kỹ thuật/nghiệp vụ được chốt trong ví dụ | Oracle có thể quan sát |
| --- | --- | --- |
| **R1** | Một khung giờ có sức chứa 1 chỉ cho phép một lịch **Confirmed**; các yêu cầu cạnh tranh còn lại không được chiếm chỗ | Số bản ghi confirmed hợp lệ cho khung giờ tối đa 1 |
| **R2** | Gửi lại cùng yêu cầu với cùng **idempotency key** không tạo lịch bổ sung | Kết quả cuối chỉ có một lần đặt; response phù hợp hợp đồng API |
| **R3** | Với 100 người dùng ảo đồng thời trong bài đo 10 phút trên môi trường hiệu năng tham chiếu, **p95** thời gian phản hồi hành động đặt lịch phải không quá 2 giây; tỷ lệ lỗi phải được báo cáo riêng | Báo cáo tải kèm cấu hình, phân phối thời gian và tỷ lệ lỗi |
| **R4** | Người dùng chỉ nhìn thấy lịch đã xác nhận khi hệ thống ghi nhận thành công; trạng thái lỗi/chờ được thể hiện theo quy tắc đã duyệt | So khớp trạng thái UI, API và dữ liệu cuối |
| **R5** | Các trường và hành động trọng yếu trong form có tên truy cập và có thể thao tác bằng bàn phím theo tiêu chí tiếp cận đã duyệt | Kết quả kiểm tra keyboard, screen reader và rà soát mức đáp ứng tiêu chí cụ thể |

Các ngưỡng, số người dùng ảo và thời gian trong bảng chỉ là **mục tiêu giả định của bài tập**. Trong dự án thật, cần có căn cứ từ mục tiêu nghiệp vụ, yêu cầu phi chức năng, khả năng hệ thống và tiêu chí được đồng ý trước khi test.

Nếu yêu cầu viết “hệ thống phản hồi nhanh”, tester **chưa có oracle định lượng**. Cần hỏi: phản hồi nào, ở cấp API hay giao diện, trong điều kiện tải nào, theo percentile nào, và thời gian đo bắt đầu/kết thúc khi nào?

### 4.2. Chọn cấp độ và loại kiểm tra theo điểm cần chứng minh

| Claim kỹ thuật | Cấp độ / phương pháp phù hợp | Bằng chứng điển hình |
| --- | --- | --- |
| Bộ kiểm tra khung giờ có hiệu lực xử lý đúng ranh giới | Unit/component + giá trị biên | Kết quả assertion trên dữ liệu ngay trước, tại, sau ranh giới |
| Ghi nhận chỗ không cho đặt trùng khi đồng thời | Integration + kiểm thử cạnh tranh | Request/response, transaction log, trạng thái dữ liệu cuối |
| Gửi lại request không tạo lịch mới | Integration/API + state transition | Cùng key, trạng thái trước/sau, số bản ghi |
| Đường đi từ giao diện tới cơ sở dữ liệu nhất quán | System/end-to-end | Hành động người dùng, response, UI và dữ liệu |
| Đáp ứng tải và độ trễ đã định | Performance | Báo cáo p95, tải, tài nguyên, tỷ lệ lỗi, khoảng thời gian |
| Có thể dùng bàn phím và đọc nhãn | Accessibility testing, kiểm thử thủ công phối hợp công cụ | Ghi nhận luồng focus, tên truy cập, vấn đề cụ thể |
| Thiết kế dùng đúng trạng thái và điều kiện | Review tĩnh | Checklist, biên bản review và thay đổi được xác nhận |

**Unit test Pass** không chứng minh transaction của cơ sở dữ liệu xử lý đúng cạnh tranh. **System test Pass** trong tình huống bình thường cũng không thay thế kiểm tra tải hoặc lỗi mạng. Chọn cấp độ theo **nơi rủi ro có thể xuất hiện**.

### 4.3. Test case mẫu cho bằng chứng kỹ thuật

**TC-TECH-CONCURRENT-01 — Không đặt trùng khung giờ khi hai yêu cầu cạnh tranh**

- **Requirement:** R1. **Rủi ro:** hai người cùng nhận một khung giờ có một chỗ.
- **Môi trường:** staging/test tích hợp có DB và API đúng build cần đánh giá; bật cấu hình quản lý sức chứa như production dự kiến.
- **Tiền điều kiện:** khung giờ S của bác sĩ D còn đúng một chỗ; chưa có lịch Confirmed; hai tài khoản thử nghiệm độc lập có quyền đặt.
- **Dữ liệu:** người A và B cùng chọn D/S; mỗi ý định đặt lịch có ID riêng, không dùng chung idempotency key.
- **Bước 1:** Xác minh trạng thái ban đầu của S và số lịch Confirmed.
- **Bước 2:** Phát hai yêu cầu đặt lịch gần đồng thời bằng công cụ thử có thể điều phối thời điểm gửi.
- **Bước 3:** Đợi xử lý hoàn tất hoặc đạt timeout được định nghĩa; thu hai response và request ID.
- **Bước 4:** Đọc trạng thái cuối từ API/dữ liệu có thẩm quyền, kể cả tác vụ bất đồng bộ liên quan.
- **Expected:** nhiều nhất một lịch Confirmed cho D/S; bên còn lại nhận kết quả hợp lệ theo hợp đồng (ví dụ từ chối hết chỗ); không xuất hiện trạng thái đặt trùng; việc không có lịch nào thành công cũng cần phân tích theo yêu cầu.
- **Actual:** để trống khi thiết kế.
- **Evidence:** build, môi trường, thời điểm, request ID, response, bản ghi lịch cuối được ẩn danh.
- **Cleanup:** thu hồi/đóng các lịch thử theo cơ chế được phép; xác minh dữ liệu khởi tạo trở về trạng thái phù hợp.

Test này chỉ đưa ra bằng chứng trong **cấu hình cạnh tranh đã tạo**. Cần chạy thêm tình huống retry cùng idempotency key cho R2; đây là trường hợp khác với hai người dùng độc lập đặt cùng một chỗ.

### 4.4. Một ví dụ kiểm thử tự động để giữ oracle rõ ràng

Đoạn pytest dưới đây minh họa kiểm tra quy tắc **idempotency**. Tên API, fixture và kiểu dữ liệu chỉ có tính mô phỏng; muốn chạy cần thay bằng giao diện thật của dự án.

~~~python
def test_retry_booking_with_same_key_creates_one_booking(api, slot_factory):
    slot = slot_factory(capacity=1)
    idempotency_key = "demo-booking-retry-001"

    first = api.book(
        slot_id=slot.id,
        user_id="test-user-a",
        idempotency_key=idempotency_key,
    )
    retry = api.book(
        slot_id=slot.id,
        user_id="test-user-a",
        idempotency_key=idempotency_key,
    )
    confirmed = api.list_confirmed_bookings(slot_id=slot.id)

    assert first.booking_id == retry.booking_id
    assert len(confirmed) == 1
    assert confirmed[0].id == first.booking_id
~~~

Tùy **hợp đồng API**, lần retry có thể trả cùng phản hồi hoặc một trạng thái biểu thị yêu cầu đã được xử lý; nếu hợp đồng không yêu cầu cùng **booking_id** trong response, cần điều chỉnh assertion. Bằng chứng chính vẫn là **không tạo lịch bổ sung và dữ liệu cuối nhất quán**.

### 4.5. Đo hiệu năng đúng nghĩa là một phép đo có điều kiện

Giả sử báo cáo chạy 100 người dùng ảo trong 10 phút ghi **p95 = 1,6 giây**, nhưng 15% request thất bại do timeout. Không nên báo chung “R3 Pass” chỉ dựa vào p95 tính trên những request thành công. Nếu yêu cầu phải phản hồi thành công với tỷ lệ lỗi chấp nhận được, cần làm rõ cả **phân phối độ trễ** và **tỷ lệ lỗi**, cũng như tiêu chí đánh giá.

Khi lập bằng chứng hiệu năng, ghi:

- Tải áp dụng (concurrency, tốc độ yêu cầu, thời lượng, giai đoạn khởi động), kiểu luồng người dùng.
- Phiên bản build, môi trường, cấu hình DB/cache và dữ liệu có kích thước đại diện.
- Cách tính thời gian (từ gửi đến nhận phản hồi, bao gồm hay không bao gồm thời gian client).
- Số request, percentile (p50/p95/p99 theo mục tiêu), tỷ lệ lỗi, phân loại timeout.
- Tài nguyên và điểm nghẽn quan sát được.
- Giới hạn suy luận: bài đo trên staging khác production ở đâu.

Một kết quả “tốc độ tốt” từ môi trường quá nhỏ, ít dữ liệu hoặc không có dịch vụ phụ thuộc có thể **không đại diện** cho vận hành thực tế.

## 5. Xây dựng bằng chứng cho giá trị sử dụng

### 5.1. Đặc tả đúng chưa chắc giải quyết đúng công việc

Trong tình huống đặt lịch, mục tiêu của người dùng không phải “nhận HTTP 201” mà là:

- Tìm được bác sĩ, dịch vụ hoặc thời điểm phù hợp.
- Biết còn chỗ và hiểu điều kiện đặt lịch.
- Đặt xong mà không phải gọi điện xác nhận lại.
- Hiểu trạng thái **đã xác nhận / đang xử lý / không thành công**.
- Biết cách xem, đổi hoặc hủy lịch trong phạm vi được hỗ trợ.

Từ góc độ đơn vị vận hành, giá trị có thể liên quan đến giảm số cuộc gọi hỗ trợ, giảm lịch trùng, quản lý công suất và tăng khả năng người dùng đến đúng hẹn. **Không phải chỉ số nào tăng cũng có lợi**: tăng số lần bấm “Xác nhận” có thể là do nút khó hiểu, và tăng số lượt đặt mới có thể đi cùng tỷ lệ hủy hoặc đặt nhầm cao.

### 5.2. Chuyển nhu cầu thành giả thuyết và tiêu chí quan sát

Giả thuyết sử dụng minh họa:

> Người có nhu cầu đặt lịch lần đầu có thể chọn một khung giờ còn trống, hoàn tất đặt lịch và nhận biết trạng thái cuối mà không cần hướng dẫn trực tiếp.

Một bộ mục tiêu **giả định để thiết kế nghiên cứu** có thể gồm:

| ID | Nhận định giá trị cần đánh giá | Tín hiệu / tiêu chí minh họa | Cách thu thập |
| --- | --- | --- | --- |
| **V1** | Người dùng hoàn tất đặt lịch độc lập | Tỷ lệ hoàn thành tác vụ không cần trợ giúp; mục tiêu giả định ≥ 90% ở tập người dùng và bối cảnh được thống nhất | Usability task test có quan sát, ghi lỗi và mức trợ giúp |
| **V2** | Người dùng hiểu lúc nào lịch đã được xác nhận | Sau thao tác, người dùng mô tả đúng trạng thái và bước tiếp theo; có thể đặt trước mục tiêu ≥ 90% | Câu hỏi diễn giải không gợi đáp án; ghi nhận hành vi |
| **V3** | Người dùng có thể phục hồi khi khung giờ hết chỗ | Tìm được khung khác hoặc hiểu cách quay lại mà không mất dữ liệu ngoài dự kiến | Thử kịch bản lỗi, quan sát điểm bỏ cuộc |
| **V4** | Chức năng giảm nhu cầu gọi tổng đài chỉ để xác nhận | Tỷ lệ cuộc gọi xác nhận trên mỗi lịch đủ điều kiện thay đổi theo hướng mong muốn, xét các yếu tố nhiễu | Pilot/đối chiếu dữ liệu vận hành với thiết kế đo phù hợp |
| **V5** | Người dùng với nhu cầu tiếp cận khác nhau vẫn hoàn thành tác vụ | Quan sát người dùng sử dụng bàn phím, công nghệ hỗ trợ và điều kiện dùng thực tế; kết hợp tiêu chí tiếp cận kỹ thuật | Usability và accessibility evaluation |

Các mục tiêu % nêu trên **không phải chuẩn chung**. Phải xác định đối tượng, cỡ mẫu, phương pháp, bối cảnh, chi phí và mức độ rủi ro trước khi dùng chúng làm cổng quyết định phát hành.

### 5.3. Đo đúng “hoàn thành tác vụ” thay vì chỉ đếm nhấp chuột

Một phép đo tác vụ cần được định nghĩa rõ:

- **Tác vụ:** “Hãy đặt một lịch tư vấn vào buổi chiều thứ Sáu với bác sĩ phù hợp nhu cầu đã mô tả.”
- **Điểm bắt đầu:** người tham gia mở màn hình tìm lịch trong trạng thái chưa đăng nhập hoặc đã đăng nhập, theo thiết kế nghiên cứu.
- **Điểm kết thúc thành công:** có lịch hợp lệ đúng người/khung giờ, và người tham gia hiểu rằng lịch đã được xác nhận.
- **Điểm kết thúc thất bại:** dừng tác vụ, chọn sai lịch, tưởng đã đặt xong khi chưa xác nhận, hoặc cần trợ giúp vượt tiêu chí.
- **Chỉ số đi kèm:** thời gian hoàn thành, số lần quay lại, lỗi thao tác, lời nói và cảm nhận sau tác vụ.

Nếu chỉ đếm “người dùng bấm nút Đặt lịch”, nhóm có thể báo thành công trong khi nhiều người bấm nhầm hoặc vẫn không biết lịch đã được ghi.

### 5.4. Bằng chứng định tính và định lượng bổ sung cho nhau

| Loại | Ví dụ | Trả lời tốt | Hạn chế thường gặp |
| --- | --- | --- | --- |
| **Định tính** | Quan sát người dùng, phỏng vấn, ghi chép hành vi, lời giải thích | Vì sao người dùng nhầm, vướng ở bước nào, có kỳ vọng gì | Mẫu nhỏ, tác động người quan sát, khó khái quát tần suất |
| **Định lượng** | Tỷ lệ hoàn thành, thời gian tác vụ, điểm đánh giá, số ticket hỗ trợ | Bao nhiêu lần/tỷ lệ nào; xu hướng và mức độ thay đổi | Chỉ số có thể sai định nghĩa; tương quan chưa chứng minh nguyên nhân |
| **Kết hợp** | Đếm tỷ lệ bỏ dở rồi quan sát phỏng vấn tại bước đó | Vừa biết mức độ vừa hiểu cơ chế gây khó khăn | Tốn công thiết kế, chọn mẫu và tổng hợp |

**Một người dùng không hiểu giao diện** là tín hiệu đáng điều tra, đặc biệt nếu hậu quả nghiêm trọng; nhưng chưa đủ để kết luận “đa số người dùng sẽ thất bại”. Ngược lại, tỷ lệ hoàn thành cao không phủ nhận các vấn đề hiếm gặp nhưng rủi ro cao, ví dụ đặt nhầm ngày khám gây hậu quả đáng kể.

## 6. Thực hành đầy đủ: cùng một chức năng, hai chuỗi bằng chứng

Giả sử chức năng đặt lịch đã có các yêu cầu R1–R5 và giả thuyết sử dụng V1–V5. Ta xây dựng hai tuyến kiểm tra song hành:

~~~mermaid
flowchart TD
    N["Nhu cầu: đặt lịch đáng tin cậy, dễ hiểu"] --> S["Định nghĩa yêu cầu và tiêu chí"]
    S --> T["Verification: đặc tả, thiết kế, code, hệ thống"]
    S --> U["Validation: kịch bản và mục tiêu sử dụng"]
    T --> TE["Bằng chứng kỹ thuật: test, review, log, số đo"]
    U --> UE["Bằng chứng sử dụng: tác vụ, quan sát, pilot"]
    TE --> D["Quyết định về mức phù hợp và rủi ro còn lại"]
    UE --> D
    D --> F["Cập nhật yêu cầu / thiết kế / kế hoạch kiểm tra"]
    F --> S
~~~

### 6.1. Ma trận truy vết từ nhu cầu đến bằng chứng

| Nhu cầu / rủi ro | Yêu cầu/giả thuyết | Bằng chứng kỹ thuật phù hợp | Bằng chứng giá trị sử dụng phù hợp |
| --- | --- | --- | --- |
| Không bị đặt hai người vào một chỗ | R1, R2 | Test đồng thời, retry, constraint dữ liệu, log và trạng thái cuối | Người dùng hiểu tình huống hết chỗ và biết chọn lựa khác |
| Hoàn thành đặt lịch nhanh, ít vướng | R3, V1 | Độ trễ thực thi ở tải tham chiếu và tỷ lệ lỗi | Tỷ lệ hoàn thành tác vụ, thời gian tổng từ tìm đến xác nhận, quan sát khó khăn |
| Hiểu trạng thái lịch sau thao tác | R4, V2 | Đúng mapping API → UI; không hiển thị confirmed khi chưa thành công | Người tham gia nói đúng lịch đã được xác nhận hay còn chờ |
| Có thể tiếp tục khi khung giờ hết chỗ | R1, V3 | Trạng thái từ chối và cơ chế giữ dữ liệu theo yêu cầu | Kịch bản hết chỗ trong usability test, tỷ lệ phục hồi tác vụ |
| Tiếp cận được với nhiều cách thao tác | R5, V5 | Keyboard focus, tên truy cập, kiểm tra tiêu chí WCAG được lựa chọn | Quan sát người dùng công nghệ hỗ trợ hoàn thành công việc |

Một hàng có hai loại bằng chứng không có nghĩa mọi yêu cầu phải được đo cả hai cách. **Cần chọn bằng chứng tương ứng với claim** và trọng số rủi ro. Với quy tắc nội bộ không có tương tác trực tiếp, verification có thể chiếm phần lớn; với trải nghiệm mới, validation cần đầu tư phù hợp.

### 6.2. Kịch bản validation minh họa

**VAL-BOOK-01 — Người dùng lần đầu đặt được lịch và nhận biết kết quả**

- **Giả thuyết:** V1, V2; người mới có thể chọn lịch phù hợp và biết chắc kết quả mà không cần chỉ dẫn trực tiếp.
- **Người tham gia:** nhóm thử được tuyển theo đặc điểm người dùng mục tiêu; ghi tiêu chí tuyển, mức quen thuộc công nghệ và điều kiện tiếp cận cần hỗ trợ. Không dùng dữ liệu bệnh án thật.
- **Bối cảnh:** thiết bị và mạng gần với điều kiện sử dụng mục tiêu; tài khoản/dữ liệu lịch giả lập đủ thực tế; chưa hướng dẫn vị trí nút.
- **Nhiệm vụ đưa ra:** “Bạn cần đặt lịch tư vấn chiều thứ Sáu. Hãy dùng ứng dụng để tìm và đặt một khung giờ phù hợp. Khi hoàn thành, cho biết bạn đang có lịch chắc chắn hay còn chờ phản hồi.”
- **Điểm quan sát:** người tham gia hiểu màn hình tìm kiếm, chọn đúng khung, số lần phải quay lại, lỗi nhập liệu, thời gian, lời giải thích về trạng thái cuối.
- **Tiêu chí thành công đã định trước:** đúng bác sĩ/khung theo kịch bản, có lịch được xác nhận, người tham gia nhận biết đúng, không nhận trợ giúp vượt mức cho phép.
- **Dữ liệu ghi:** kết quả từng người, thời gian, điểm vướng, trích dẫn ngắn khi được phép, thông tin thiết bị và bối cảnh; mã người tham gia ẩn danh.
- **Lưu ý khi đánh giá:** người điều phối không vô tình chỉ đáp án hoặc thay đổi cách giúp giữa các lượt.

Ví dụ kết quả minh họa: **10/12 người tham gia** hoàn thành đúng tác vụ và nhận biết trạng thái lịch, tương đương khoảng **83,3%** trong mẫu này. Nếu mục tiêu đặt trước là 90%, buổi thử **chưa đạt mức quan sát mục tiêu trong mẫu**; đồng thời, 12 người là mẫu nhỏ và có thể không đại diện cho toàn bộ người dùng. Không được suy diễn rằng “83,3% người dùng ngoài đời sẽ thành công”, cũng không nên đưa ra kết luận thống kê rộng hơn khi chưa thiết kế nghiên cứu đủ mạnh.

Những ghi chú định tính có thể quan trọng hơn điểm số đơn lẻ: ví dụ cả hai người thất bại đều nhầm **“Giữ chỗ tạm”** thành **“Đã đặt thành công”**. Nhóm nên điều tra thiết kế trạng thái, ngôn ngữ thông báo và hành vi phục hồi, rồi đánh giá lại sau thay đổi.

### 6.3. Cùng một số liệu có thể cần hai cách diễn giải

Ví dụ máy đo API cho thấy **p95 = 1,4 giây** và đạt R3, nhưng người tham gia vẫn cần **4 phút** để hoàn thành toàn bộ quy trình. Hai phép đo không mâu thuẫn:

- p95 API đánh giá **một đoạn phản hồi kỹ thuật**.
- Thời gian tác vụ đánh giá **cả trải nghiệm**, gồm tìm đúng bác sĩ, đọc thông tin, lựa chọn, xác nhận, chờ và xử lý sai sót.

Một hệ thống có thể rất nhanh về mặt kỹ thuật nhưng dẫn dắt người dùng không tốt; cũng có thể có giao diện rõ ràng nhưng backend thiếu ổn định. Tối ưu một bên không tự bảo đảm bên kia.

## 7. Thiết kế bằng chứng validation đáng tin cậy

### 7.1. Chọn đúng người và bối cảnh

Một số câu hỏi trước khi tổ chức nghiên cứu:

1. Ai là người **thật sự thực hiện công việc**? Người lần đầu, người dùng thường xuyên, nhân viên đặt thay hay người cần công nghệ hỗ trợ?
2. Họ dùng thiết bị, mạng, ngôn ngữ và mức hiểu biết công nghệ nào?
3. Mục tiêu tác vụ có phản ánh nhu cầu thật hay chỉ là “tìm nút màu xanh”?
4. Người tham gia có được hướng dẫn trước khác với điều kiện thực tế không?
5. Môi trường có tạo áp lực hoặc hạn chế tương tự thực tế không?
6. Cách tuyển người tham gia có thiên lệch về nhân viên nội bộ hoặc người rành hệ thống không?

Phần mềm dùng trong hoàn cảnh nhạy cảm có thể yêu cầu **nghiên cứu với người phù hợp và các biện pháp bảo vệ riêng**. Không đưa người tham gia vào giao dịch thật hoặc dùng dữ liệu nhạy cảm khi chưa có cơ sở được phép.

### 7.2. Viết tiêu chí thành công trước khi quan sát

Nếu chỉ sau khi xem kết quả mới quyết định “thế nào là thành công”, đánh giá có thể thiên lệch. Trước buổi thử, nên ghi:

- Mục tiêu và câu hỏi nghiên cứu.
- Kịch bản, điều kiện bắt đầu, điều kiện kết thúc.
- Định nghĩa “hoàn thành độc lập”, “cần trợ giúp”, “thất bại”.
- Cách đo thời gian và xử lý ngoại lệ.
- Mục tiêu quan sát hoặc tiêu chí so sánh, nếu có.
- Những trường hợp phải tạm dừng thử nghiệm vì an toàn hoặc quyền riêng tư.

Đồng thời, nên **để chỗ cho phát hiện bất ngờ**. Validation không chỉ là chạy checklist định lượng; những nhận xét và cách xử lý ngoài dự kiến có thể chỉ ra nhu cầu mà đặc tả chưa đề cập.

### 7.3. Không nhầm tương quan và quan hệ nhân quả

Giả sử sau phát hành, tỷ lệ gọi tổng đài để xác nhận lịch giảm. Đây là **tín hiệu tích cực**, nhưng nguyên nhân có thể là:

- Tính năng mới giúp trạng thái rõ hơn.
- Lượng khách hoặc loại dịch vụ đã thay đổi.
- Tổng đài thay đổi giờ hoạt động.
- Chiến dịch truyền thông hoặc quy trình nhắc lịch thay đổi.

Muốn đánh giá **tác động do tính năng**, cần thiết kế so sánh phù hợp, ví dụ thử nghiệm có đối chứng khi có thể và được phép, hoặc phân tích trước/sau có kiểm soát yếu tố nhiễu. Một biểu đồ tăng/giảm đơn thuần không chứng minh tính năng là nguyên nhân.

### 7.4. Các cách số liệu dễ đánh lừa

| Chỉ số trông có vẻ tốt | Diễn giải dễ nhầm | Câu hỏi kiểm chứng bổ sung |
| --- | --- | --- |
| Nhiều người bấm “Xác nhận” | Chức năng dễ dùng | Có bao nhiêu lịch thành công và đúng ý định? Bao nhiêu lần bấm lại vì thiếu phản hồi? |
| Tỷ lệ hoàn thành tăng | Thiết kế mới tốt hơn | Người dùng, thiết bị, dữ liệu và độ khó tác vụ có tương đương? |
| Ít người phản ánh lỗi | Người dùng hài lòng | Họ có kênh phản hồi thuận tiện? Họ có bỏ cuộc mà không báo? |
| Thời gian tác vụ giảm | Trải nghiệm cải thiện | Có tăng tỷ lệ đặt nhầm hoặc bỏ qua thông tin cần thiết không? |
| Nhiều test Pass | Sản phẩm đáp ứng nhu cầu | Các test liên quan đúng nhu cầu và rủi ro quan trọng chưa? |

**Chất lượng sử dụng** không chỉ là “người dùng thích”. Cần xem hiệu quả đạt mục tiêu, công sức bỏ ra, sự an tâm, khả năng phục hồi sau lỗi và tác động nghiệp vụ theo bối cảnh.

## 8. Kết nối bằng chứng với rủi ro và mức bao phủ

### 8.1. Đã có bằng chứng gì, còn thiếu gì?

Một **evidence register** nhỏ giúp tránh kết luận quá mức:

| ID claim | Bằng chứng đã có (minh họa) | Điểm chưa được chứng minh | Rủi ro còn lại |
| --- | --- | --- | --- |
| R1 không đặt trùng | Test cạnh tranh 2 request trên staging Pass | Chưa thử tải lớn, retry trong lỗi mạng, phiên bản DB khác | Có thể còn lỗi cập nhật đồng thời ở điều kiện hiếm |
| R2 retry không tạo lịch mới | Unit/API test Pass trên build hiện tại | Chưa thử retry qua queue hoặc sau failover | Có thể tạo bản ghi trùng trong luồng phục hồi |
| R3 đáp ứng độ trễ | Báo cáo p95 Pass ở tải đã chốt | Tỷ lệ lỗi hoặc môi trường có thể chưa đại diện production | Trải nghiệm giảm khi tải thực tế khác |
| V1 hoàn thành độc lập | Usability test 10/12 người hoàn thành | Mẫu nhỏ, chưa có nhóm dùng công nghệ hỗ trợ | Người dùng thực tế có thể gặp khó khăn chưa thấy |
| V2 hiểu trạng thái | Phỏng vấn sau tác vụ cho thấy 2 người hiểu sai | Cách hiển thị trạng thái chưa được đánh giá lại | Người dùng có thể tưởng đã đặt xong khi chưa có lịch |

Bảng này cho thấy **mức bao phủ bằng chứng**, không phải một phần trăm “chất lượng sản phẩm”. R1 được thử đồng thời hai request không có nghĩa bao phủ mọi lịch trình, môi trường và loại lỗi liên quan.

### 8.2. Chọn bước tiếp theo theo mức độ rủi ro

Khi thời gian hạn chế, ưu tiên bằng **tác động nếu sai × khả năng xảy ra × khoảng trống bằng chứng**, kết hợp khả năng phát hiện và phục hồi. Đây là **khung suy nghĩ**, không phải phép nhân chính xác bắt buộc.

Ví dụ:

- R1/R2 có hậu quả là **đặt trùng**, ảnh hưởng trực tiếp đến lịch phục vụ → ưu tiên kiểm tra tình huống retry và cạnh tranh khó.
- V2 có nguy cơ người dùng **tưởng đặt thành công** rồi bỏ qua bước cần thiết → ưu tiên cải tiến trạng thái và thử lại cách người dùng hiểu thông báo.
- R3 đã có bằng chứng độ trễ tốt trong điều kiện đo nhưng chưa có tỷ lệ lỗi → bổ sung phân tích lỗi trước khi chốt.
- Một vấn đề nhỏ về màu sắc trong giao diện phụ, ít ảnh hưởng đến tác vụ, có thể được xếp thấp hơn, trừ khi liên quan khả năng tiếp cận hay yêu cầu bắt buộc.

Ưu tiên rủi ro **không có nghĩa bỏ qua yêu cầu tuân thủ, bảo mật hoặc an toàn** chỉ vì xác suất được đánh giá thấp.

## 9. Trường hợp bằng chứng verification và validation không đồng thuận

Một ma trận bốn tình huống giúp nhóm nhận ra loại công việc tiếp theo:

| | **Giá trị sử dụng có bằng chứng đạt** | **Giá trị sử dụng chưa đạt hoặc thiếu bằng chứng** |
| --- | --- | --- |
| **Kỹ thuật có bằng chứng đạt** | Có cơ sở tốt hơn để cân nhắc phát hành trong phạm vi đã đánh giá; vẫn phải xem rủi ro còn lại | Xem lại nhu cầu, thiết kế tương tác, quy trình nghiệp vụ; nghiên cứu và cải tiến |
| **Kỹ thuật chưa đạt hoặc thiếu bằng chứng** | Khắc phục lỗi/độ tin cậy và bổ sung kiểm chứng; trải nghiệm tốt không bù được nguy cơ kỹ thuật | Làm rõ lại mục tiêu, thiết kế, kiểm thử và kế hoạch phát hành; rủi ro cao hoặc chưa hiểu đủ |

Chữ **“đạt”** ở đây chỉ dùng khi tiêu chí đã định rõ, bằng chứng phù hợp và đủ cho quyết định cụ thể. “Thiếu bằng chứng” không đồng nghĩa “chắc chắn không đạt”, nhưng cũng không đủ cơ sở để tuyên bố đã đạt.

### 9.1. Ví dụ kỹ thuật đạt, sử dụng chưa đạt

- Bộ unit/integration/system test cho đặt lịch đều Pass trong phạm vi đã chạy.
- 10/12 người thử hoàn thành đúng; hai người không hiểu trạng thái cuối.
- Người thử thường xuyên quay lại màn hình trước để kiểm tra lịch có thật hay không.

**Hành động hợp lý:** giữ bằng chứng kỹ thuật, điều tra nguyên nhân về trạng thái/nhãn/luồng, cập nhật thiết kế và tiêu chí nghiệm thu, thử lại với người dùng mục tiêu. Không nên “sửa” bằng cách viết thêm unit test nếu vấn đề cốt lõi là người dùng không hiểu thông điệp.

### 9.2. Ví dụ sử dụng tốt, kỹ thuật chưa đạt

- 12/12 người thử hiểu và dùng luồng bình thường thuận lợi.
- Test cạnh tranh gửi hai yêu cầu vào cùng slot cho ra **hai lịch Confirmed**.

**Hành động hợp lý:** ghi defect nghiêm trọng, điều tra nguyên nhân transaction/lock/constraint, sửa và retest; đánh giá tác động đến khả năng phát hành. Điểm hài lòng cao **không làm mất rủi ro đặt trùng**.

## 10. Chuẩn hóa cách lưu bằng chứng và đọc báo cáo

### 10.1. Biên bản verification mẫu

| Trường | Dữ liệu minh họa |
| --- | --- |
| **Claim / Test ID** | R1 / TC-TECH-CONCURRENT-01 |
| **Build** | booking-demo, build được chốt cho lần chạy |
| **Environment** | staging-test, DB theo cấu hình kiểm thử |
| **Preconditions** | Slot S còn 1 chỗ; 2 tài khoản thử |
| **Input / actions** | Hai request độc lập gần đồng thời |
| **Expected** | Tối đa 1 lịch Confirmed |
| **Actual** | *Ví dụ giả lập:* 1 lịch Confirmed; request còn lại bị từ chối đúng quy tắc |
| **Result** | Pass trong lần chạy minh họa |
| **Evidence** | Timestamp, request ID, response, truy vấn trạng thái cuối |
| **Limitations** | Chưa chạy tải lớn/failover, môi trường khác |

**Actual trong bảng là ví dụ giả lập**, không phải kết quả thử hệ thống thật. Trong dự án, không tạo trạng thái Pass trước khi có lần chạy và bằng chứng tương ứng.

### 10.2. Biên bản validation mẫu

| Trường | Dữ liệu minh họa |
| --- | --- |
| **Claim / Study ID** | V1, V2 / VAL-BOOK-01 |
| **Participant criteria** | Người đặt lịch lần đầu, mô tả tiêu chí tuyển cụ thể |
| **Context** | Thiết bị, mạng, kịch bản và điều phối được ghi nhận |
| **Task** | Tìm lịch chiều thứ Sáu và nhận biết kết quả cuối |
| **Success definition** | Đặt đúng lịch, biết trạng thái, không nhận trợ giúp ngoài quy tắc |
| **Observed** | *Ví dụ giả lập:* 10/12 người hoàn thành đúng |
| **Qualitative finding** | Hai người tưởng màn hình “Đang xử lý” là “Đã xác nhận” |
| **Decision / next step** | Làm rõ thông điệp trạng thái; thử lại sau cải tiến |
| **Limitations** | Mẫu nhỏ, bối cảnh thử chưa phản ánh đủ các nhóm người dùng |

Trong báo cáo validation, ghi cả **kết quả định lượng lẫn sự kiện định tính đáng chú ý**. Không nên chỉ chọn lời khen hay bỏ qua người dùng gặp khó khăn.

### 10.3. Bằng chứng cần an toàn và có thể truy vết

- Đặt mã **requirement, test, study, build và run** rõ ràng.
- Lưu timestamp có múi giờ hoặc UTC, đặc biệt khi kiểm tra lịch hẹn.
- Giữ dữ liệu tối thiểu cần cho việc tái hiện; **không đưa hồ sơ sức khỏe, số điện thoại, token, mật khẩu hoặc bí mật thật** vào log chia sẻ.
- Áp dụng cơ chế ẩn danh/giảm nhận dạng đối với kết quả nghiên cứu, có sự đồng ý phù hợp khi ghi âm/ghi hình.
- Ghi thay đổi của **oracle**: nếu yêu cầu đổi, kết quả cũ phải được gắn với phiên bản yêu cầu tương ứng.
- Đảm bảo quyền truy cập bằng chứng theo vai trò, đồng thời có cơ chế lưu trữ/loại bỏ đúng quy định tổ chức.

Truy vết tốt giúp người đánh giá hiểu **điều gì đã được kiểm tra, khi nào, bằng cách nào và vì sao có thể tin vào kết luận**.

## 11. Quy trình kết hợp hai nhóm bằng chứng trong dự án

### 11.1. Khi bắt đầu: xác định mục đích và tiêu chí

1. **Khám phá nhu cầu:** ai dùng, họ muốn hoàn thành việc gì và điều gì gây khó khăn hiện tại?
2. **Xác lập outcome:** ví dụ giảm thao tác gọi điện xác nhận, giúp người dùng nhận biết lịch đặt thành công.
3. **Chuyển thành yêu cầu có thể xác minh:** trạng thái, lưu dữ liệu, xử lý lỗi, quyền truy cập, tải và thời gian phản hồi.
4. **Định nghĩa tiêu chí validation:** tác vụ, đối tượng, điều kiện quan sát, ngưỡng/tiêu chí thành công và cách đọc dữ liệu.
5. **Ghi rủi ro và giới hạn:** những điều gì quan trọng nhất nếu sai, và bằng chứng nào hiện chưa có?

### 11.2. Trong phát triển: kiểm tra sớm và thường xuyên

1. Review yêu cầu và thiết kế để giảm sai sót trước khi code.
2. Chạy unit/integration test cho quy tắc kỹ thuật quan trọng.
3. Thử prototype hoặc phiên bản sớm với người dùng có liên quan để phát hiện giả định về trải nghiệm.
4. Liên kết defect kỹ thuật với yêu cầu/rủi ro; liên kết vấn đề sử dụng với nhiệm vụ và quan sát.
5. Sau thay đổi, cập nhật cả test oracle lẫn kịch bản quan sát khi cần.

### 11.3. Trước và sau phát hành: ra quyết định có căn cứ

1. Đánh giá bộ test trên **build mục tiêu**, xác định Fail/Blocked/Not Run.
2. Tổng hợp kết quả validation: người tham gia nào, bối cảnh nào, tiêu chí nào, phát hiện nào.
3. Xem lại khoảng trống và rủi ro còn lại; ưu tiên các hậu quả có tác động lớn.
4. Trình bày quyết định chấp nhận, trì hoãn hoặc giới hạn phạm vi cho người có thẩm quyền.
5. Sau phát hành, theo dõi outcome và sự cố vận hành để kiểm tra lại các giả định; không xem release là kết thúc validation.

Không có một tỷ lệ Pass hay mức hài lòng cố định bảo đảm sản phẩm “đủ tốt” trong mọi bối cảnh. **Quyết định thuộc về nhóm có thẩm quyền**, dựa trên rủi ro và bằng chứng của sản phẩm cụ thể.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao chưa đúng | Cách xử lý |
| --- | --- | --- |
| “Verification là automated test; validation là manual test.” | Hai khái niệm phân theo mục đích đánh giá, không theo công cụ | Viết claim và tiêu chí trước, rồi mới chọn phương pháp |
| “100% test pass = người dùng sẽ thích sản phẩm.” | Test có thể đúng đặc tả nhưng đặc tả chưa giải quyết nhu cầu | Thử tác vụ và đo outcome trong bối cảnh mục tiêu |
| “Người dùng thích là code đúng.” | Người dùng không nhìn thấy mọi trạng thái DB, concurrency và lỗi hiếm | Duy trì kiểm chứng kỹ thuật theo rủi ro |
| “UAT ký tên là đủ bằng chứng validation.” | UAT có thể chỉ kiểm checklist, mẫu và bối cảnh thiếu đại diện | Xác định tác vụ, nhóm người dùng và mục tiêu sử dụng |
| “Chỉ cần hỏi người dùng có hài lòng không.” | Lời trả lời có thể khác hành vi thực tế và bị ảnh hưởng bối cảnh | Kết hợp quan sát tác vụ với câu hỏi và chỉ số |
| “p95 API nhanh nghĩa là toàn bộ hành trình nhanh.” | API chỉ là một phần của thời gian hoàn thành công việc | Đo luồng tổng thể và quan sát thao tác |
| “Tỷ lệ tăng sau release chứng minh tính năng là nguyên nhân.” | Có thể có yếu tố nhiễu và thay đổi nguồn người dùng | Thiết kế so sánh, ghi giả định và mức chắc chắn |
| “Không thấy lỗi thì bằng chứng đủ mạnh.” | Có thể chọn sai dữ liệu, trạng thái, môi trường hoặc oracle | Kiểm tra phạm vi, điều kiện kích hoạt, risk coverage |
| “Validation chỉ làm sau khi có sản phẩm.” | Nhu cầu, nguyên mẫu và giả thuyết có thể kiểm tra sớm | Bắt đầu từ discovery và duy trì sau phát hành |

## 13. Bài thực hành: tạo hai bộ bằng chứng cho cùng một mục tiêu

### 13.1. Đề bài

Một nhóm xây dựng chức năng **đổi lịch hẹn trực tuyến**. Người dùng phản ánh rằng đôi khi họ không biết đổi lịch đã thành công hay chưa. Hệ thống cũng có thể nhận hai yêu cầu đổi lịch gần đồng thời.

**Đặc tả bài tập được giả định là đã duyệt:**

- **S1:** Chỉ khung giờ còn chỗ mới được chọn để đổi lịch.
- **S2:** Một lịch hẹn chỉ có **một trạng thái cuối có hiệu lực** sau khi hoàn thành thao tác đổi; retry cùng ý định không tạo hai lịch cuối.
- **S3:** Khi đổi lịch thành công, UI hiển thị ngày giờ mới và trạng thái xác nhận; khi thất bại, UI không được hiển thị thông báo thành công.
- **S4:** Người dùng có thể quay lại xem lịch đã đổi từ màn hình danh sách.

**Nhu cầu:** người dùng muốn đổi lịch mà không cần gọi bộ phận hỗ trợ để hỏi trạng thái.

Hãy thực hiện:

1. Viết **hai claim verification** cho S2, S3 và nêu oracle.
2. Thiết kế **một test case kỹ thuật** gồm precondition, dữ liệu, thao tác, expected, nơi quan sát và dữ liệu cleanup.
3. Viết **hai claim validation** về khả năng tự đổi lịch và hiểu trạng thái sau thao tác.
4. Thiết kế **một kịch bản thử với người dùng** không gợi ý vị trí nút, có tiêu chí thành công và tiêu chí thất bại.
5. Lựa chọn hai số đo: một **kỹ thuật** và một **giá trị sử dụng**; giải thích vì sao chúng không thay thế nhau.
6. Giả sử test kỹ thuật Pass nhưng **3/8 người thử** hiểu sai trạng thái cuối. Viết kết luận có giới hạn và hành động tiếp theo.
7. Nêu **hai rủi ro chưa được phủ**, chẳng hạn mạng yếu, hỗ trợ công nghệ tiếp cận, concurrency hoặc trường hợp lịch đang bị khóa.
8. Ghi lại ai cần tham gia quyết định chấp nhận rủi ro trước phát hành.

### 13.2. Gợi ý đáp án để tự đối chiếu

| Bước | Ví dụ kết quả đạt yêu cầu |
| --- | --- |
| **Verification claim 1** | Khi hai yêu cầu đổi cùng lịch đến gần đồng thời, trạng thái cuối của lịch tuân theo quy tắc xung đột đã duyệt; không phát sinh hai lịch cuối có hiệu lực |
| **Verification claim 2** | Nếu backend từ chối đổi lịch, UI không báo thành công và vẫn phản ánh đúng lịch có hiệu lực |
| **Technical test** | Khởi tạo lịch A; gửi hai yêu cầu đổi tới hai khung khác nhau; xem response, lịch cuối và log; so với quy tắc xử lý cạnh tranh |
| **Validation claim 1** | Người dùng mục tiêu có thể tự chọn khung mới và hoàn tất đổi lịch không cần trợ giúp |
| **Validation claim 2** | Sau thao tác, người dùng giải thích đúng ngày giờ nào đã được xác nhận |
| **Usability task** | “Bạn bận vào ngày hẹn hiện tại; hãy dời sang chiều thứ Sáu rồi cho biết giờ hẹn hiện giờ của mình.” |
| **Hai số đo** | Technical: số lịch cuối có hiệu lực. Value: tỷ lệ người tham gia xác định đúng trạng thái/ngày giờ mới |
| **Kết luận với 3/8 hiểu sai** | Trong mẫu nhỏ, có dấu hiệu vấn đề truyền đạt trạng thái; không suy rộng tỷ lệ 37,5% cho toàn bộ người dùng; cần tìm nguyên nhân và thử lại sau cải tiến |

**Câu hỏi tự đánh giá:** Nếu bạn chỉ có ảnh chụp giao diện sau khi bấm nút, bạn đã chứng minh được hệ thống không ghi hai lịch vào DB chưa? **Chưa.** Nếu bạn chỉ có log DB chứng minh một bản ghi hợp lệ, bạn đã chứng minh người dùng biết mình cần đi khám lúc mấy giờ chưa? **Chưa.**

### 13.3. Mẫu ngắn có thể mang vào dự án

~~~text
Mục tiêu người dùng / nghiệp vụ:
Nhận định kỹ thuật cần chứng minh:
Cơ sở yêu cầu / phiên bản:
Bài kiểm tra, dữ liệu, trạng thái, môi trường:
Expected / Actual / Evidence:
Giới hạn của bằng chứng kỹ thuật:

Nhận định giá trị sử dụng cần chứng minh:
Đối tượng, bối cảnh, tác vụ:
Định nghĩa thành công và cách đo:
Quan sát / kết quả / phát hiện định tính:
Hạn chế mẫu, sai lệch và bối cảnh:

Rủi ro còn lại:
Việc cần làm và người phụ trách:
Quyết định / người có thẩm quyền:
~~~

## 14. Điều quan trọng nhất cần ghi nhớ

**Verification hỏi sản phẩm có phù hợp với những gì đã được xác định hay không. Validation hỏi những gì được xây dựng có giúp người dùng và nghiệp vụ đạt mục tiêu trong bối cảnh sử dụng hay không.** Hai mục tiêu liên quan chặt chẽ, nhưng không thể thay thế bằng chứng của nhau.

Quy trình thực hành có thể bắt đầu từ câu hỏi **“Mình đang muốn chứng minh điều gì?”**, rồi lần lượt:

**Định nghĩa claim → chọn tiêu chí và oracle → chọn phương pháp và người/môi trường phù hợp → thu kết quả quan sát → đánh giá chất lượng bằng chứng → nêu rõ giới hạn → quyết định theo rủi ro.**

Một báo cáo kiểm thử tốt không chỉ chứa dòng **Pass**. Nó cho biết **Pass cho nhận định nào, trong những điều kiện nào, với bằng chứng gì**, đồng thời chỉ ra sản phẩm **có mang lại giá trị sử dụng đã mong đợi hay chưa** và những điều còn phải xác minh.
