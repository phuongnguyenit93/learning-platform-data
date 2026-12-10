# Thiết kế test từ use case, user story hoặc hành trình sử dụng

## Mục tiêu

Yêu cầu sản phẩm thường được mô tả dưới nhiều hình thức: use case mô tả cách một tác nhân đạt mục tiêu, user story nêu nhu cầu và giá trị của người dùng, còn hành trình sử dụng (user journey) cho thấy trải nghiệm qua nhiều giai đoạn và điểm chạm. Mỗi hình thức cung cấp một góc nhìn khác nhau. Người thiết kế kiểm thử cần chuyển chúng thành các tình huống có thể thực thi, dữ liệu cụ thể, kết quả mong đợi và liên kết truy vết về nguồn.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, thiết kế test từ kịch bản nghiệp vụ giúp xác định hành vi người dùng cần được bảo đảm, các nhánh thay thế và ngoại lệ, quy tắc quyết định, trạng thái trước/sau và tác động xuyên suốt các thành phần. Mục tiêu là tạo bộ test phản ánh mục tiêu nghiệp vụ và rủi ro thực tế, thay vì chỉ chuyển từng câu trong tài liệu thành một bước nhấp chuột.

Bài học này trình bày cách đọc use case, user story và user journey; phân biệt kịch bản nghiệp vụ với test case; phân rã luồng chính, luồng thay thế và ngoại lệ; chọn dữ liệu và oracle; xây dựng test case có truy vết; và kiểm tra những giới hạn khi nguồn yêu cầu thiếu hoặc chỉ mô tả trải nghiệm ở mức khái quát.

## 1. Ba nguồn mô tả nghiệp vụ và giá trị kiểm thử của chúng

Use case, user story và user journey có thể mô tả cùng một chức năng nhưng phục vụ mục đích khác nhau. Không nên dùng chúng thay thế hoàn toàn cho nhau.

| Nguồn | Trọng tâm | Thông tin thường có | Giá trị đối với thiết kế test |
|---|---|---|---|
| Use case | Tương tác giữa tác nhân và hệ thống để đạt mục tiêu | Tác nhân, điều kiện trước, kích hoạt, luồng chính, luồng thay thế, ngoại lệ, hậu điều kiện | Tạo test scenario theo từng luồng và điều kiện |
| User story | Nhu cầu và giá trị của một vai trò người dùng | Vai trò, nhu cầu, lợi ích, acceptance criteria | Xác định hành vi cần kiểm chứng và tiêu chí chấp nhận |
| User journey | Trải nghiệm qua các giai đoạn và điểm chạm | Giai đoạn, hành động, kênh, kỳ vọng, trở ngại, cảm nhận, cơ hội cải thiện | Phát hiện điểm đứt gãy xuyên kênh, vấn đề liên tục và tình huống thực tế |

Một use case có thể bao gồm nhiều user story; một user story có thể xuất hiện trong một hoặc nhiều hành trình; một hành trình có thể đi qua nhiều use case và hệ thống. Khi chuyển thành test, hãy giữ liên kết giữa các nguồn để tránh mất bối cảnh.

### 1.1. Use case: mục tiêu và các luồng tương tác

Use case mô tả cách một hoặc nhiều tác nhân tương tác với hệ thống để đạt mục tiêu. Một use case tốt thường có:

- **Tên và mục tiêu:** kết quả nghiệp vụ mà tác nhân muốn đạt.
- **Tác nhân chính:** người hoặc hệ thống khởi tạo tương tác.
- **Tác nhân phụ:** hệ thống hoặc dịch vụ hỗ trợ.
- **Kích hoạt:** sự kiện bắt đầu use case.
- **Tiền điều kiện:** điều phải đúng trước khi bắt đầu.
- **Đảm bảo tối thiểu:** điều hệ thống phải giữ ngay cả khi use case không hoàn tất.
- **Đảm bảo thành công:** trạng thái phải đạt khi use case hoàn tất thành công.
- **Luồng chính:** chuỗi tương tác dẫn đến mục tiêu.
- **Luồng thay thế:** cách xử lý hợp lệ khác với luồng chính.
- **Ngoại lệ:** tình huống lỗi hoặc điều kiện ngăn mục tiêu hoàn tất.

Đối với kiểm thử, luồng chính thường tạo test scenario thành công đầu tiên. Luồng thay thế và ngoại lệ cung cấp nguồn cho test âm tính, test điều kiện, test trạng thái và test tích hợp. Tiền điều kiện cùng đảm bảo tối thiểu giúp xác định dữ liệu phải giữ nguyên khi thao tác thất bại.

### 1.2. User story: nhu cầu và tiêu chí chấp nhận

User story thường được diễn đạt theo cấu trúc:

> Với vai trò [vai trò], tôi muốn [khả năng], để [giá trị đạt được].

Ví dụ:

> Với vai trò khách hàng, tôi muốn xem trạng thái đơn hàng để biết đơn đang được xử lý ở bước nào.

User story nêu giá trị nhưng chưa đủ để tạo test case chi tiết. Acceptance criteria phải làm rõ dữ liệu, điều kiện, quyền, trạng thái và kết quả. Có thể diễn đạt bằng Given–When–Then:

```gherkin
Scenario: Khách hàng xem trạng thái đơn thuộc quyền của mình
  Given khách hàng đã đăng nhập
  And đơn hàng thuộc tài khoản của khách hàng
  And đơn hàng đang ở trạng thái SHIPPED
  When khách hàng yêu cầu xem trạng thái đơn
  Then hệ thống hiển thị trạng thái SHIPPED
  And hiển thị thông tin vận chuyển được phép xem
```

Story không có acceptance criteria cụ thể thường chỉ đủ để thảo luận, chưa đủ để kết luận pass/fail. Người thiết kế kiểm thử cần chỉ ra các câu hỏi còn thiếu thay vì tự tạo ra quy tắc.

### 1.3. User journey: trải nghiệm qua nhiều giai đoạn

Hành trình sử dụng mô tả các giai đoạn người dùng trải qua để đạt một mục tiêu, có thể qua nhiều kênh và nhiều hệ thống. Ví dụ, hành trình mua hàng có thể gồm tìm sản phẩm, thêm vào giỏ, thanh toán, theo dõi giao hàng và nhận hàng.

Journey map có thể chứa cảm xúc, kỳ vọng, câu hỏi, điểm đau hoặc cơ hội cải thiện. Những thông tin này rất hữu ích để tìm rủi ro, nhưng không phải tất cả đều là expected result có thể kiểm thử. Cần chuyển nhận định như “khách hàng cảm thấy yên tâm” thành hành vi quan sát được nếu sản phẩm có yêu cầu cụ thể, chẳng hạn trạng thái giao hàng rõ ràng, thông báo được gửi theo cam kết hoặc mã theo dõi có thể truy cập.

Journey đặc biệt hữu ích để phát hiện vấn đề xuyên giai đoạn: dữ liệu bị mất khi đổi thiết bị, trạng thái giữa ứng dụng và email không nhất quán, khách hàng không thể tiếp tục sau khi phiên đăng nhập hết hạn hoặc một bước hỗ trợ thủ công không nhận được thông tin từ bước trước.

## 2. Đọc nguồn yêu cầu trước khi tạo test

Không chuyển trực tiếp mọi dòng trong use case hoặc journey thành test case. Trước hết, xác định phạm vi và mức độ rõ của nguồn.

### 2.1. Xác định ranh giới và mục tiêu nghiệp vụ

Hãy trả lời:

- Ai muốn đạt mục tiêu gì?
- Hệ thống nào nằm trong phạm vi kiểm thử?
- Tác nhân hoặc dependency nào tham gia?
- Điều kiện nào phải đúng trước khi bắt đầu?
- Thành công được xác định bằng trạng thái hoặc kết quả nào?
- Khi không thể hoàn tất, hệ thống phải giữ hoặc phục hồi điều gì?

Ranh giới rất quan trọng với hành trình nhiều kênh. Ví dụ, nếu test chỉ kiểm tra ứng dụng bán hàng, dịch vụ vận chuyển có thể là dependency. Nếu test kiểm tra toàn bộ trải nghiệm giao hàng, ứng dụng, dịch vụ vận chuyển và kênh thông báo có thể cùng thuộc phạm vi tích hợp.

### 2.2. Phân biệt sự kiện, hành động và kết quả

Một dòng trong kịch bản có thể mô tả sự kiện bên ngoài, hành động của người dùng hoặc phản hồi của hệ thống. Phân biệt chúng để xác định đúng điểm kích hoạt và oracle.

| Loại | Ví dụ | Câu hỏi kiểm thử |
|---|---|---|
| Sự kiện | Nhà cung cấp vận chuyển cập nhật kiện hàng đã giao | Hệ thống có nhận và xử lý sự kiện đúng không? |
| Hành động người dùng | Khách hàng yêu cầu hủy đơn | Quyền và điều kiện hủy được kiểm tra thế nào? |
| Xử lý hệ thống | Đơn chuyển sang trạng thái DELIVERED | Trạng thái và dữ liệu liên quan có đúng không? |
| Kết quả quan sát | Khách hàng thấy trạng thái đã giao | Thông tin hiển thị có khớp trạng thái được xác nhận không? |

### 2.3. Tìm quy tắc ẩn trong ngôn ngữ tự nhiên

Các từ như “chỉ khi”, “trừ khi”, “trước khi”, “sau khi”, “nếu”, “đồng thời”, “tối đa”, “ít nhất” và “trong vòng” thường biểu thị điều kiện hoặc giới hạn cần kiểm thử.

Ví dụ:

- “Chỉ chủ đơn mới được hủy” biểu thị quy tắc phân quyền.
- “Hủy trước khi đơn được bàn giao cho vận chuyển” biểu thị điều kiện phụ thuộc trạng thái.
- “Yêu cầu hoàn tiền được xử lý trong vòng N ngày” biểu thị giới hạn thời gian.
- “Nếu thanh toán đã được ghi nhận, không tạo giao dịch mới khi thử lại” biểu thị tính duy nhất hoặc idempotency.

Đưa các cụm này vào danh sách câu hỏi hoặc điều kiện trong bảng quyết định. Không bỏ qua chúng vì chúng nằm trong câu mô tả dài thay vì tiêu đề acceptance criteria.

### 2.4. Xác định điểm chưa rõ

Các câu như “xử lý nhanh”, “thông báo phù hợp”, “đơn hợp lệ” hoặc “người dùng có thể tiếp tục” chưa xác định đầy đủ điều kiện và kết quả. Hãy hỏi về:

- Giá trị, ngưỡng hoặc thời hạn chính xác.
- Vai trò, quyền và quan hệ sở hữu.
- Trạng thái hợp lệ và chuyển trạng thái được phép.
- Nội dung hoặc mã kết quả cần quan sát.
- Điều gì xảy ra khi dependency chậm hoặc không phản hồi.
- Dữ liệu nào phải giữ nguyên khi hành động bị từ chối.

Ghi câu hỏi, người có thẩm quyền xác nhận và test case bị ảnh hưởng. Nếu chưa có câu trả lời, đánh dấu test condition chờ làm rõ hoặc bị chặn theo quy trình dự án.

## 3. Phân rã use case thành test scenario

Một use case thường có nhiều luồng. Mỗi luồng cần được xem xét như một nguồn tạo test scenario, nhưng không nhất thiết mỗi bước tương tác là một test case độc lập.

### 3.1. Luồng chính (main success flow)

Luồng chính mô tả đường đi thông thường dẫn đến mục tiêu thành công. Dùng nó để tạo ít nhất một scenario xác minh:

- Tiền điều kiện được đáp ứng.
- Tác nhân thực hiện hành động đúng.
- Hệ thống phản hồi theo quy tắc.
- Trạng thái và dữ liệu đạt hậu điều kiện thành công.
- Các tác động phụ bắt buộc được tạo đúng.

Đừng chỉ xác minh thông báo thành công. Nếu use case cam kết tạo đơn, giữ chỗ hoặc ghi nhận thanh toán, cần kiểm tra trạng thái nghiệp vụ tương ứng.

### 3.2. Luồng thay thế (alternative flow)

Luồng thay thế là cách hoàn tất hoặc tiếp tục use case trong điều kiện khác với luồng chính. Ví dụ:

- Người dùng chọn phương thức thanh toán khác.
- Người dùng lưu giỏ hàng để tiếp tục sau.
- Hệ thống áp dụng một lựa chọn giao hàng khác.
- Khách hàng cập nhật địa chỉ trước khi xác nhận.

Luồng thay thế có thể vẫn thành công. Không xếp tất cả nhánh không đi theo đường chính thành lỗi. Xác định mục tiêu cuối có đạt hay không và trạng thái nào được mong đợi.

### 3.3. Luồng ngoại lệ (exception flow)

Luồng ngoại lệ mô tả điều kiện làm hành động bị từ chối hoặc không thể hoàn tất, ví dụ:

- Dữ liệu không hợp lệ hoặc thiếu trường bắt buộc.
- Người dùng không có quyền.
- Tài nguyên không còn khả dụng.
- Dependency trả lỗi hoặc timeout.
- Phiên đăng nhập hết hạn.
- Trạng thái đối tượng không cho phép thao tác.

Với mỗi ngoại lệ, xác định điểm phát hiện, phản hồi, trạng thái sau xử lý, tác động phụ và cách người dùng có thể tiếp tục hoặc khôi phục.

### 3.4. Phân rã theo điểm mở rộng và điều kiện lặp

Một số use case có bước tùy chọn, lặp lại hoặc được gọi từ use case khác. Ví dụ, người dùng có thể thêm nhiều sản phẩm vào giỏ trước khi thanh toán. Cần xác định giới hạn lặp, điều kiện dừng và ảnh hưởng của từng lần lặp.

Không tạo test case cho từng lần lặp nếu hành vi không đổi. Thay vào đó, chọn dữ liệu đại diện, giới hạn lặp và trường hợp làm thay đổi quyết định như giỏ rỗng, giỏ có một mặt hàng hoặc vượt giới hạn số mặt hàng.

### 3.5. Ma trận phân rã luồng

| Nhóm luồng | Câu hỏi | Test scenario thường cần |
|---|---|---|
| Chính | Mục tiêu đạt được thế nào? | Luồng thành công với hậu điều kiện đầy đủ |
| Thay thế | Có cách hợp lệ khác để đạt mục tiêu không? | Mỗi lựa chọn làm thay đổi kết quả hoặc tương tác |
| Ngoại lệ | Điều gì ngăn thao tác? | Từ chối, lỗi dependency, dữ liệu sai, quyền hoặc trạng thái |
| Biên | Điều kiện đổi kết quả tại đâu? | Ngay dưới, tại và ngay trên ngưỡng |
| Lặp/đồng thời | Điều gì xảy ra khi lặp hoặc nhiều tác nhân cùng thao tác? | Giới hạn lặp, yêu cầu trùng, tranh chấp tài nguyên |
| Khôi phục | Người dùng hoặc hệ thống tiếp tục thế nào? | Thử lại, hủy, hoàn tác hoặc tiếp tục sau gián đoạn |

## 4. Chuyển user story và acceptance criteria thành test

User story thường ngắn, vì vậy cần khai thác acceptance criteria và trao đổi với chủ sở hữu sản phẩm để làm rõ hành vi.

### 4.1. Xác định vai trò và giá trị

Vai trò giúp xác định quyền và dữ liệu mà người dùng được phép truy cập. Giá trị giúp xác định kết quả nghiệp vụ quan trọng. Ví dụ, story “khách hàng muốn xem trạng thái đơn để biết đơn đang ở đâu” hàm ý:

- Khách hàng cần được nhận diện.
- Chỉ đơn thuộc phạm vi quyền mới được xem.
- Trạng thái phải được cập nhật theo nguồn có thẩm quyền.
- Thông tin vận chuyển cần được hiển thị theo chính sách.
- Đơn không tồn tại hoặc không thuộc quyền cần được xử lý an toàn.

Không coi tất cả các hàm ý là quy tắc đã được phê duyệt. Dùng chúng làm câu hỏi phân tích và xác nhận với nguồn yêu cầu.

### 4.2. Chuyển acceptance criteria thành điều kiện kiểm thử

Ví dụ acceptance criteria:

> Khách hàng đã đăng nhập có thể xem trạng thái đơn hàng của chính mình. Nếu đơn không thuộc khách hàng, hệ thống từ chối truy cập.

Có thể phân rã thành:

| ID | Điều kiện | Hành động | Kết quả mong đợi |
|---|---|---|---|
| AC-ORDER-01 | Đã đăng nhập; đơn thuộc người dùng | Yêu cầu xem đơn | Trả trạng thái và thông tin được phép |
| AC-ORDER-02 | Đã đăng nhập; đơn thuộc người khác | Yêu cầu xem đơn | Từ chối theo chính sách; không lộ dữ liệu đơn |
| AC-ORDER-03 | Chưa đăng nhập | Yêu cầu xem đơn | Yêu cầu xác thực theo hợp đồng |
| AC-ORDER-04 | Đơn không tồn tại | Yêu cầu xem đơn | Phản hồi theo quy tắc không tìm thấy và không tiết lộ dữ liệu khác |

AC-ORDER-02 đến AC-ORDER-04 là các điều kiện cần được xác nhận nếu story gốc chưa mô tả chi tiết. Bảng cho thấy các tình huống nên được làm rõ, không tự biến giả định thành yêu cầu.

### 4.3. Dùng Given–When–Then để làm rõ từng scenario

```gherkin
Feature: Xem trạng thái đơn hàng

  Scenario: Chủ đơn xem được trạng thái vận chuyển
    Given khách hàng đã đăng nhập
    And đơn hàng ORD-100 thuộc tài khoản hiện tại
    And trạng thái đơn là SHIPPED
    When khách hàng yêu cầu xem ORD-100
    Then hệ thống trả trạng thái SHIPPED
    And chỉ hiển thị thông tin vận chuyển được phép

  Scenario: Người dùng không xem được đơn của tài khoản khác
    Given khách hàng A đã đăng nhập
    And ORD-200 thuộc tài khoản khách hàng B
    When khách hàng A yêu cầu xem ORD-200
    Then hệ thống từ chối theo chính sách truy cập
    And không tiết lộ nội dung hoặc thông tin vận chuyển của ORD-200
```

Scenario thứ hai kiểm tra hành vi bảo vệ dữ liệu. Mã lỗi và nội dung phản hồi cụ thể cần theo chính sách bảo mật và hợp đồng API đang áp dụng.

## 5. Chuyển user journey thành phạm vi kiểm thử

Journey map cung cấp góc nhìn xuyên suốt, nhưng không phải mọi điểm chạm đều là test case. Cần xác định điểm chạm nào tương ứng với một cam kết sản phẩm có thể kiểm chứng và mối liên hệ giữa các giai đoạn.

### 5.1. Đọc journey theo giai đoạn và điểm chạm

Với hành trình mua hàng, có thể có các giai đoạn:

1. Tìm hiểu sản phẩm.
2. Chọn sản phẩm và thêm vào giỏ.
3. Cung cấp thông tin giao hàng.
4. Thanh toán.
5. Theo dõi đơn.
6. Nhận hàng hoặc yêu cầu hỗ trợ.

Ở mỗi giai đoạn, ghi nhận:

- Mục tiêu của người dùng.
- Kênh và điểm chạm được sử dụng.
- Dữ liệu được tạo hoặc truyền sang giai đoạn tiếp theo.
- Kỳ vọng của người dùng.
- Trở ngại hoặc điểm đau.
- Hệ thống và dependency tham gia.
- Rủi ro nếu thông tin hoặc trạng thái không được duy trì.

### 5.2. Chuyển điểm đau thành câu hỏi kiểm thử

| Điểm đau trong journey | Câu hỏi kiểm thử có thể hình thành |
|---|---|
| Giỏ hàng biến mất khi đăng nhập trên thiết bị khác | Quy tắc đồng bộ giỏ giữa phiên và thiết bị là gì? Mặt hàng trùng được hợp nhất thế nào? |
| Khách hàng không biết thanh toán đã hoàn tất chưa | Trạng thái chờ, thành công và chưa xác định được hiển thị ra sao? |
| Trạng thái giao hàng cập nhật chậm | Nguồn trạng thái nào có thẩm quyền và giới hạn cập nhật được cam kết là bao nhiêu? |
| Khách hàng phải nhập lại thông tin | Dữ liệu nào được lưu, thời hạn lưu và điều kiện khôi phục là gì? |
| Hỗ trợ không tìm thấy đơn khách hàng đang nói đến | Mã tham chiếu nào liên kết yêu cầu hỗ trợ với đơn và quyền truy cập ra sao? |

Điểm đau là tín hiệu để điều tra, không phải expected result. Hãy chuyển nó thành yêu cầu hoặc tiêu chí quan sát được trước khi chốt test.

### 5.3. Kiểm tra tính liên tục giữa các giai đoạn

Một hành trình có thể thành công ở từng màn hình riêng lẻ nhưng thất bại khi chuyển giai đoạn. Ví dụ, thanh toán thành công nhưng đơn không được tạo; đơn đã tạo nhưng email xác nhận thiếu mã; trạng thái giao hàng được cập nhật nhưng trang theo dõi vẫn hiển thị trạng thái cũ.

Thiết kế test xuyên hành trình nên kiểm tra các liên kết quan trọng:

- Mã định danh được duy trì qua các hệ thống.
- Dữ liệu người dùng không bị mất hoặc thay đổi sai.
- Trạng thái chuyển tiếp theo đúng trình tự nghiệp vụ.
- Sự kiện và thông báo chỉ được phát khi điều kiện đạt.
- Người dùng có thể tiếp tục sau khi đổi kênh hoặc gián đoạn, nếu sản phẩm cam kết điều đó.

### 5.4. Không biến cảm xúc thành assertion tùy tiện

Journey map có thể ghi “khách hàng bối rối”, “cảm thấy an tâm” hoặc “không tin tưởng”. Những mô tả này phản ánh nghiên cứu trải nghiệm và cần được giữ như bối cảnh. Để kiểm thử phần mềm, cần tìm tín hiệu quan sát được: thông báo có rõ không, trạng thái có nhất quán không, có thể hoàn tất tác vụ không, thông tin cần thiết có xuất hiện đúng lúc không.

Nếu yêu cầu liên quan đến mức độ hài lòng hoặc khả năng sử dụng, cần phương pháp đánh giá phù hợp như usability testing hoặc khảo sát có tiêu chí; không dùng một assertion kỹ thuật để tuyên bố người dùng đã hài lòng.

## 6. Quy trình chuyển kịch bản nghiệp vụ thành test case

### Bước 1: Chọn nguồn và xác định phiên bản

Ghi loại nguồn (use case, story hay journey), ID, phiên bản, trạng thái phê duyệt và phạm vi sản phẩm. Nếu có nhiều nguồn mô tả cùng hành vi, xác định mối quan hệ và nguồn có thẩm quyền khi chúng mâu thuẫn.

### Bước 2: Xác định mục tiêu và tác nhân

Ghi mục tiêu nghiệp vụ, tác nhân chính/phụ, quyền, kênh và đối tượng dữ liệu. Xác định SUT và dependency cho từng bài kiểm thử.

### Bước 3: Phân rã các luồng và nhánh

Tách luồng chính, luồng thay thế, ngoại lệ, điều kiện biên, trạng thái, thử lại và tương tác với dependency. Với user journey, đánh dấu các điểm chuyển giai đoạn và nơi dữ liệu/trạng thái được bàn giao.

### Bước 4: Xác định điều kiện và dữ liệu

Chuyển điều kiện thành giá trị có thể tạo được: vai trò, trạng thái, số tiền, số lượng, thời điểm, mã đối tượng, cấu hình và phản hồi dependency. Dùng phân lớp tương đương, giá trị biên hoặc bảng quyết định khi phù hợp.

### Bước 5: Xác định oracle và expected result

Mỗi scenario phải có căn cứ để xác định đúng/sai: acceptance criteria, quy tắc nghiệp vụ, hợp đồng, trạng thái hoặc bất biến. Nêu cả kết quả phải xảy ra và tác động không được xảy ra.

### Bước 6: Chọn mức kiểm thử

Chọn unit, component, API, integration, UI hoặc end-to-end theo câu hỏi cần xác minh. Một hành vi nghiệp vụ có thể được kiểm tra ở nhiều tầng với mục tiêu khác nhau; tránh lặp lại toàn bộ logic ở tầng giao diện nếu tầng thấp hơn đã kiểm tra đầy đủ.

### Bước 7: Gắn truy vết và mức ưu tiên

Liên kết test case với source ID, nhánh, rule ID và rủi ro. Ưu tiên luồng có tác động lớn, dữ liệu nhạy cảm, quyền truy cập, giao dịch và điểm tích hợp quan trọng.

### Bước 8: Rà soát khoảng trống

Đối chiếu nguồn với danh sách test: luồng nào chưa có test, điều kiện nào chưa có giá trị đại diện, ngoại lệ nào chưa có oracle, điểm chạm nào chưa có bằng chứng và giả định nào chưa được xác nhận.

## 7. Ví dụ xuyên suốt: đặt và theo dõi đơn hàng

Giả sử use case được phê duyệt có tên “Đặt hàng và theo dõi giao hàng”. Mục tiêu là để khách hàng tạo đơn từ giỏ hàng hợp lệ, thanh toán theo phương thức được hỗ trợ và xem được trạng thái xử lý.

Các quy tắc minh họa:

- Khách hàng phải có phiên hợp lệ để xác nhận đơn.
- Giỏ hàng phải có ít nhất một mặt hàng còn khả dụng.
- Giá và phí được tính theo quy tắc tại thời điểm xác nhận.
- Đơn chỉ được tạo khi điều kiện thanh toán theo phương thức đã chọn đạt.
- Một yêu cầu xác nhận gửi lại theo cùng mã yêu cầu không tạo đơn trùng nếu hợp đồng idempotency quy định như vậy.
- Trạng thái giao hàng được cập nhật từ nguồn vận chuyển đã tích hợp.

Đây là bộ quy tắc giả định để minh họa. Hệ thống thực tế có thể cho phép đặt hàng chưa thanh toán, thanh toán khi nhận hàng hoặc giữ đơn trong trạng thái chờ; cần dùng đúng quy tắc sản phẩm.

### 7.1. Tóm tắt use case

| Thành phần | Mô tả |
|---|---|
| Use Case ID | UC-ORDER-01 |
| Tên | Đặt hàng và theo dõi giao hàng |
| Tác nhân chính | Khách hàng |
| Tác nhân phụ | Dịch vụ thanh toán, dịch vụ vận chuyển, dịch vụ thông báo |
| Kích hoạt | Khách hàng yêu cầu xác nhận giỏ hàng |
| Tiền điều kiện | Phiên hợp lệ; giỏ hàng có dữ liệu; địa chỉ giao hàng được cung cấp |
| Đảm bảo thành công | Đơn được tạo với mã duy nhất và trạng thái ban đầu đúng |
| Đảm bảo tối thiểu | Khi không thể xác nhận, không tạo đơn hoặc giao dịch trùng ngoài quy tắc |

### 7.2. Luồng chính

1. Khách hàng xem lại giỏ hàng.
2. Hệ thống kiểm tra mặt hàng và số lượng khả dụng.
3. Khách hàng xác nhận địa chỉ và phương thức giao hàng.
4. Hệ thống tính tổng tiền và phí theo quy tắc.
5. Khách hàng chọn phương thức thanh toán.
6. Hệ thống gửi yêu cầu thanh toán hoặc xử lý theo phương thức đã chọn.
7. Khi điều kiện thanh toán đạt, hệ thống tạo đơn và trả mã đơn.
8. Hệ thống phát yêu cầu thông báo xác nhận theo hợp đồng.
9. Khách hàng mở chi tiết đơn và xem trạng thái hiện tại.

### 7.3. Luồng thay thế và ngoại lệ

| ID | Tình huống | Hành vi cần xác minh |
|---|---|---|
| ALT-01 | Khách hàng thay đổi địa chỉ trước khi xác nhận | Phí và phạm vi giao hàng được tính lại theo địa chỉ mới |
| ALT-02 | Khách hàng chọn phương thức thanh toán khác | Hệ thống áp dụng đúng hợp đồng của phương thức đã chọn |
| EX-01 | Một mặt hàng không còn đủ số lượng | Không xác nhận đơn với số lượng vượt khả dụng; thông tin giỏ được xử lý theo quy tắc |
| EX-02 | Thanh toán bị từ chối | Không ghi nhận đơn đã thanh toán; trạng thái và khả năng thử lại theo quy tắc |
| EX-03 | Thanh toán timeout, chưa rõ kết quả | Hệ thống không kết luận sai; tra cứu hoặc đối soát theo hợp đồng |
| EX-04 | Yêu cầu xác nhận bị gửi lặp | Không tạo đơn hoặc giao dịch trùng nếu khóa idempotency áp dụng |
| EX-05 | Người dùng xem đơn không thuộc quyền | Từ chối truy cập và không tiết lộ dữ liệu đơn |
| EX-06 | Dịch vụ vận chuyển chưa có cập nhật mới | Hiển thị trạng thái và thời điểm cập nhật theo quy tắc, không tự suy diễn trạng thái mới |

### 7.4. Ma trận từ luồng đến test scenario

| Scenario ID | Nguồn | Luồng / nhánh | Dữ liệu chính | Kết quả mong đợi |
|---|---|---|---|---|
| TS-ORDER-01 | UC-ORDER-01 | Main flow | Giỏ hợp lệ; thanh toán thành công | Tạo đơn duy nhất, trả mã đơn và trạng thái đúng |
| TS-ORDER-02 | UC-ORDER-01 | ALT-01 | Địa chỉ mới thuộc vùng có mức phí khác | Tính lại phí và tổng tiền trước xác nhận |
| TS-ORDER-03 | UC-ORDER-01 | EX-01 | Số lượng yêu cầu lớn hơn khả dụng | Từ chối hoặc yêu cầu cập nhật giỏ theo quy tắc; không giữ vượt tồn |
| TS-ORDER-04 | UC-ORDER-01 | EX-02 | Nhà cung cấp từ chối thanh toán | Phản ánh từ chối; không đánh dấu đơn đã thanh toán |
| TS-ORDER-05 | UC-ORDER-01 | EX-03 | Timeout sau khi gửi yêu cầu thanh toán | Trạng thái chưa xác định được xử lý theo cơ chế tra cứu/đối soát |
| TS-ORDER-06 | UC-ORDER-01 | EX-04 | Gửi lại cùng mã yêu cầu | Không phát sinh tác động trùng theo hợp đồng |
| TS-ORDER-07 | AC-ORDER-SEC-01 | EX-05 | Người dùng A yêu cầu đơn của B | Từ chối và không tiết lộ dữ liệu |
| TS-ORDER-08 | UC-ORDER-01 | EX-06 | Chưa nhận sự kiện vận chuyển mới | Hiển thị trạng thái cuối đã xác nhận và thời điểm cập nhật |

### 7.5. Một test case chi tiết

**TC-ORDER-05 — Xử lý timeout khi kết quả thanh toán chưa xác định**

- **Mục tiêu:** Xác minh hệ thống không kết luận sai trạng thái khi không nhận được phản hồi thanh toán đúng hạn.
- **Liên kết:** UC-ORDER-01 / EX-03 và hợp đồng thanh toán đang áp dụng.
- **Tiền điều kiện:** Giỏ hàng hợp lệ; phiên khách hàng còn hiệu lực; môi trường tích hợp có thể mô phỏng tình huống nhà cung cấp đã nhận yêu cầu nhưng phản hồi bị mất.
- **Dữ liệu:** Đơn có tổng tiền theo dữ liệu fixture; mã yêu cầu thanh toán duy nhất; khóa idempotency theo hợp đồng.
- **Hành động:** Gửi yêu cầu thanh toán và làm cho phản hồi không đến trong thời hạn chờ.
- **Kết quả kỳ vọng:** Hệ thống ghi nhận trạng thái chờ hoặc chưa xác định theo hợp đồng; giao diện không thông báo thanh toán thành công hoặc thất bại nếu chưa có căn cứ; mã yêu cầu được giữ để tra cứu.
- **Assertion:** Không tạo giao dịch thanh toán thứ hai khi xử lý lại cùng khóa; trạng thái đơn không bị đánh dấu `PAID` khi chưa có xác nhận; dữ liệu giỏ và đơn không bị nhân đôi.
- **Bằng chứng:** Mã tương quan, mã yêu cầu, trạng thái giao dịch, số bản ghi nghiệp vụ và phản hồi người dùng.
- **Ghi chú:** Nếu hợp đồng quy định một trạng thái hoặc quy trình tra cứu khác, expected result phải được điều chỉnh theo hợp đồng đó.

Ví dụ này không chỉ kiểm tra một thông báo timeout. Nó kiểm tra tính đúng đắn của hành vi xuyên qua thanh toán, trạng thái đơn, yêu cầu thử lại và khả năng truy vết.

## 8. Chọn dữ liệu cho kịch bản nghiệp vụ

Kịch bản mô tả hành vi; test data làm cho điều kiện của kịch bản có thể tái lập. Dữ liệu phải đủ để tạo đúng trạng thái và không vô tình kích hoạt một quy tắc không thuộc mục tiêu.

### 8.1. Xác định dữ liệu theo vai trò và trạng thái

Với mỗi scenario, ghi rõ:

- Tài khoản và vai trò của tác nhân.
- Quan hệ sở hữu hoặc phạm vi truy cập.
- Đối tượng nghiệp vụ và trạng thái ban đầu.
- Giá trị số, ngày giờ, cấu hình hoặc mã định danh.
- Dữ liệu của dependency hoặc phản hồi mô phỏng.
- Các đối tượng liên quan cần tồn tại hoặc không được tồn tại.

Ví dụ, test truy cập đơn của người khác cần hai tài khoản riêng và một đơn thuộc tài khoản thứ hai. Nếu chỉ dùng một tài khoản và một đơn, test không thể chứng minh quy tắc phân quyền.

### 8.2. Giữ dữ liệu ngoài mục tiêu ở trạng thái hợp lệ

Khi kiểm tra một nhánh, các trường không thuộc mục tiêu nên được đặt ở giá trị hợp lệ và ổn định. Ví dụ, khi kiểm tra thanh toán bị từ chối, giỏ hàng, địa chỉ và quyền người dùng cần hợp lệ để hệ thống đi đến bước thanh toán.

Nếu nhiều điều kiện cùng sai là mục tiêu kiểm thử, ghi rõ chúng trong scenario và dùng bảng quyết định để xác định kết quả ưu tiên. Không vô tình tạo nhiều lỗi cùng lúc rồi không biết nhánh nào đang được kiểm tra.

### 8.3. Dùng dữ liệu có thể tái lập và an toàn

Ưu tiên fixture, dữ liệu giả lập hoặc dữ liệu đã được khử nhận dạng. Ghi mã dữ liệu và cách tạo trạng thái để người khác có thể chạy lại. Không đưa mật khẩu, token, thông tin thanh toán thật hoặc dữ liệu cá nhân không cần thiết vào tài liệu test và bằng chứng.

### 8.4. Xem xét thời gian và tính đồng thời

Kịch bản có thời hạn hoặc sự kiện bên ngoài cần cố định thời gian và múi giờ. Với thao tác đồng thời, ghi số tác nhân, trạng thái ban đầu, cách đồng bộ thời điểm gửi và bất biến cần giữ. Không dùng thời gian thực không kiểm soát nếu có thể dùng đồng hồ giả hoặc môi trường mô phỏng.

## 9. Chọn tầng kiểm thử theo mục tiêu kịch bản

Một kịch bản nghiệp vụ không nhất thiết phải chạy ở tầng giao diện. Chọn tầng kiểm thử theo điều cần chứng minh.

| Tầng | Khi phù hợp | Ví dụ |
|---|---|---|
| Unit | Quy tắc hoặc phép tính thuần, ít phụ thuộc | Tính phí giao hàng theo vùng |
| Component | Hành vi của một thành phần với dependency được kiểm soát | Xác nhận đơn khi tồn kho đủ |
| API | Hợp đồng, quyền và kết quả qua giao diện dịch vụ | Người dùng chỉ xem được đơn thuộc quyền |
| Integration | Dữ liệu và trạng thái qua nhiều thành phần | Đối soát kết quả thanh toán và cập nhật đơn |
| UI | Trình bày, tương tác và khả năng sử dụng | Hiển thị trạng thái chờ thanh toán rõ ràng |
| End-to-end | Hành trình xuyên hệ thống có giá trị cao | Từ giỏ hàng đến đơn đã xác nhận và theo dõi |

Nên kiểm tra quy tắc ở tầng gần logic nhất có thể, rồi dùng một số kịch bản tích hợp hoặc end-to-end để xác minh các thành phần phối hợp đúng. Nếu mọi nhánh đều chỉ chạy qua giao diện, test có thể chậm, khó chẩn đoán và phụ thuộc môi trường nhiều hơn cần thiết.

### 9.1. Khi nào cần end-to-end?

End-to-end phù hợp khi giá trị nghiệp vụ phụ thuộc nhiều thành phần và không thể suy ra chỉ từ kiểm thử từng thành phần riêng. Ví dụ, một đơn chỉ được xem là hoàn tất khi thanh toán được xác nhận, đơn được lưu, sự kiện được phát và khách hàng có thể xem trạng thái.

Chỉ chọn các hành trình có giá trị cao và ổn định để chạy thường xuyên. Các biến thể logic chi tiết có thể được kiểm tra ở unit, component hoặc API, sau đó chọn một số đường đi đại diện để xác minh xuyên hệ thống.

### 9.2. Tách hành vi sản phẩm khỏi thao tác tự động hóa

Kịch bản nên mô tả “khách hàng xác nhận đơn”. Bộ tự động hóa có thể thực hiện bằng trình duyệt, API hoặc fixture. Khi selector hoặc bố cục giao diện thay đổi, lớp thực thi được cập nhật; ý nghĩa nghiệp vụ của scenario vẫn giữ nguyên.

Nếu yêu cầu chính là khả năng sử dụng của giao diện, hãy tạo scenario UI cụ thể với điểm chạm và kỳ vọng hiển thị. Giữ chúng liên kết với hành vi nghiệp vụ liên quan.

## 10. Truy vết từ nguồn nghiệp vụ đến kết quả kiểm thử

Truy vết giúp xác định test case nào chứng minh yêu cầu, và yêu cầu nào chưa có bằng chứng. Với kịch bản nghiệp vụ, có thể dùng chuỗi liên kết:

`User Journey / User Story / Use Case → Requirement / Acceptance Criteria → Scenario / Flow → Test Case → Assertion → Evidence`

### 10.1. Ma trận truy vết mẫu

| Nguồn | ID | Nhánh hoặc mục tiêu | Test case | Bằng chứng |
|---|---|---|---|---|
| Use case | UC-ORDER-01 | Luồng đặt hàng thành công | TC-ORDER-01 | Mã đơn, trạng thái, dữ liệu đơn |
| Use case | UC-ORDER-01 | ALT-01 đổi địa chỉ | TC-ORDER-02 | Địa chỉ và phí sau tính lại |
| Use case | UC-ORDER-01 | EX-02 thanh toán từ chối | TC-ORDER-04 | Phản hồi thanh toán và trạng thái đơn |
| Use case | UC-ORDER-01 | EX-03 timeout | TC-ORDER-05 | Mã tương quan và trạng thái giao dịch |
| User story | US-ORDER-STATUS-01 | Xem trạng thái đơn thuộc quyền | TC-ORDER-07 | Phản hồi và dữ liệu được phép |
| User journey | JRN-ORDER-01 | Theo dõi sau khi đặt | TC-ORDER-08 | Trạng thái và thời điểm cập nhật |

Các mã là ví dụ minh họa. Trong dự án thực tế, thay bằng ID và phiên bản nguồn được quản lý chính thức.

### 10.2. Phát hiện khoảng trống bằng truy vết

Rà soát theo hai chiều:

- **Nguồn đến test:** mỗi luồng, acceptance criterion và điểm chạm có rủi ro đã có test hoặc quyết định loại trừ chưa?
- **Test đến nguồn:** mỗi test case có nguồn hoặc rủi ro giải thích vì sao cần tồn tại không?

Nếu một test không có nguồn, nó có thể đang kiểm tra chi tiết không thuộc yêu cầu hoặc cần được gắn với một rủi ro đã nhận diện. Nếu một yêu cầu không có test, nhóm cần bổ sung test, ghi nhận giới hạn hoặc làm rõ lý do không kiểm thử.

### 10.3. Theo dõi thay đổi

Khi user story đổi acceptance criteria hoặc use case thêm nhánh, tìm các test case liên kết với ID nguồn và scenario. Cập nhật dữ liệu, expected result và assertion tương ứng. Không chỉ sửa mô tả test mà quên cập nhật fixture hoặc tự động hóa.

## 11. Ưu tiên kịch bản theo rủi ro

Không phải mọi nhánh trong một hành trình có mức độ quan trọng ngang nhau. Ưu tiên dựa trên hậu quả khi lỗi, khả năng xảy ra, phạm vi ảnh hưởng và khả năng phát hiện hoặc phục hồi.

Các kịch bản thường cần xem xét ưu tiên cao:

- Quyền truy cập và ranh giới dữ liệu giữa người dùng.
- Tính toán tiền, giao dịch, hoàn tiền và chống xử lý trùng.
- Tạo, hủy hoặc thay đổi trạng thái đối tượng quan trọng.
- Bàn giao dữ liệu giữa các hệ thống hoặc kênh.
- Timeout và kết quả chưa xác định từ dependency.
- Các nhánh vừa thay đổi hoặc có lịch sử lỗi.
- Tình huống làm người dùng không thể hoàn tất mục tiêu cốt lõi.

Một nhánh ít gặp vẫn có thể ưu tiên cao nếu hậu quả nghiêm trọng. Ngược lại, một điểm chạm xuất hiện thường xuyên nhưng chỉ gây bất tiện nhỏ có thể được kiểm thử ở mức phù hợp.

### 11.1. Ma trận ưu tiên mẫu

| Kịch bản | Tác động nếu lỗi | Khả năng | Ưu tiên tham khảo | Lý do |
|---|---|---|---|---|
| Xem đơn của người khác | Nghiêm trọng | Thấp đến trung bình | Rất cao | Rò rỉ dữ liệu và vi phạm quyền |
| Thanh toán tạo giao dịch trùng | Nghiêm trọng | Trung bình | Rất cao | Có thể gây thu tiền lặp |
| Phí giao hàng tính sai | Cao | Trung bình | Cao | Sai số tiền khách phải trả |
| Trạng thái theo dõi cập nhật chậm | Trung bình | Trung bình | Trung bình | Ảnh hưởng thông tin và trải nghiệm |
| Biểu tượng phụ hiển thị sai | Thấp | Trung bình | Thấp | Không làm thay đổi mục tiêu nghiệp vụ chính |

Mức trong bảng chỉ là ví dụ. Nhóm cần chấm theo bối cảnh, chính sách và dữ liệu lỗi thực tế. Ghi nhận những nhánh chưa kiểm thử và rủi ro còn lại.

## 12. Giới hạn và sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chuyển mọi bước use case thành một test case riêng | Bộ test bị vụn, lặp setup và khó thấy mục tiêu | Nhóm bước theo hành vi và kết quả nghiệp vụ |
| Chỉ kiểm tra luồng chính | Bỏ sót nhánh thay thế, từ chối và ngoại lệ | Lập danh sách luồng trước khi thiết kế test |
| Coi user story là đặc tả đầy đủ | Expected result dựa trên suy đoán | Dùng acceptance criteria và xác nhận điểm chưa rõ |
| Coi mọi điểm đau trong journey là lỗi phần mềm | Tạo test không có tiêu chí pass/fail | Chuyển điểm đau thành yêu cầu quan sát được hoặc ghi nhận là giả thuyết trải nghiệm |
| Chỉ kiểm tra từng màn hình riêng | Bỏ sót lỗi mất dữ liệu và sai trạng thái giữa các giai đoạn | Thêm test tích hợp và một số hành trình end-to-end |
| Gộp nhiều mục tiêu độc lập | Khó chẩn đoán và báo cáo | Tách theo mục tiêu hành vi, giữ assertion liên quan cùng nhau |
| Bỏ qua tiền điều kiện và hậu điều kiện | Test không tái lập hoặc kết luận thiếu | Ghi trạng thái ban đầu, kết quả cuối và đảm bảo tối thiểu |
| Dùng dữ liệu không cô lập được nhánh | Không rõ nguyên nhân hệ thống xử lý | Giữ các điều kiện ngoài mục tiêu ở trạng thái hợp lệ |
| Không xác định nguồn có thẩm quyền | Test và sản phẩm có thể theo hai cách hiểu khác nhau | Ghi ID, phiên bản và xử lý mâu thuẫn |
| Chỉ chạy end-to-end | Test chậm, khó ổn định và khó tìm nguyên nhân | Phân bổ test theo tầng phù hợp |
| Không truy vết journey hoặc story | Khó biết phần trải nghiệm nào chưa có bằng chứng | Dùng ma trận hai chiều từ nguồn đến test |

## 13. Checklist trước khi chốt bộ test từ kịch bản nghiệp vụ

- [ ] Nguồn use case, user story hoặc journey có ID, phiên bản và phạm vi rõ.
- [ ] Mục tiêu người dùng, tác nhân và ranh giới SUT đã được xác định.
- [ ] Tiền điều kiện, kích hoạt và hậu điều kiện được ghi rõ.
- [ ] Luồng chính, luồng thay thế và ngoại lệ quan trọng đã được phân rã.
- [ ] Điều kiện, trạng thái và quy tắc ẩn trong mô tả đã được nhận diện.
- [ ] Các điểm đau trong journey đã được chuyển thành yêu cầu có thể quan sát hoặc được giữ là câu hỏi cần xác nhận.
- [ ] Dữ liệu đủ để tái tạo từng nhánh và cô lập nguyên nhân.
- [ ] Expected result có oracle và bao gồm trạng thái cùng tác động phụ cần thiết.
- [ ] Kịch bản xuyên giai đoạn kiểm tra dữ liệu, mã định danh và trạng thái được bàn giao đúng.
- [ ] Tầng kiểm thử phù hợp với mục tiêu; end-to-end chỉ bao phủ những hành trình có giá trị.
- [ ] Test case và assertion truy vết đến nguồn và nhánh tương ứng.
- [ ] Kịch bản rủi ro cao được ưu tiên; khoảng trống và rủi ro còn lại được ghi nhận.
- [ ] Các giả định, mâu thuẫn và câu hỏi chưa giải quyết có người chịu trách nhiệm.

Thiết kế test từ kịch bản nghiệp vụ có chất lượng khi mỗi test case chứng minh được một hành vi có ý nghĩa, có dữ liệu để tái lập và có oracle để kết luận. Use case giúp tìm luồng và ngoại lệ, user story làm rõ vai trò cùng giá trị cần đạt, còn user journey cho thấy các điểm bàn giao và trải nghiệm xuyên kênh. Kết hợp ba góc nhìn này với phân lớp, bảng quyết định, mô hình trạng thái và ưu tiên theo rủi ro giúp bộ test phản ánh đầy đủ hơn cách người dùng thực sự đạt mục tiêu.
