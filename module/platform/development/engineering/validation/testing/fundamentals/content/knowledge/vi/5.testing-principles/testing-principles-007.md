# Sản phẩm ít lỗi nhưng không đáp ứng nhu cầu vẫn chưa đạt mục tiêu

> **Nguyên tắc kiểm thử** — Trong module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này làm rõ một nguyên tắc cốt lõi của kiểm thử phần mềm: *không tìm thấy nhiều khiếm khuyết chưa có nghĩa sản phẩm sẽ hữu ích hoặc thành công*. Người kiểm thử cần kết nối kết quả kỹ thuật với nhu cầu của người dùng, mục tiêu nghiệp vụ và rủi ro trong bối cảnh sử dụng thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu và giải thích nguyên tắc **“ngộ nhận không có lỗi”** (*absence-of-errors fallacy*) bằng ví dụ gần gũi.
2. Phân biệt **ít lỗi được phát hiện**, **đáp ứng đặc tả**, **phù hợp nhu cầu** và **đạt kết quả mong muốn**.
3. Giải thích tại sao một bộ test có nhiều trường hợp đạt vẫn có thể bỏ sót vấn đề lớn của sản phẩm.
4. Kết hợp **verification (xác minh)** và **validation (thẩm định tính phù hợp)** trong quá trình làm sản phẩm.
5. Đề xuất cách kiểm tra một luồng nghiệp vụ gắn với người dùng thực, điều kiện sử dụng, dữ liệu và rủi ro.
6. Báo cáo đúng bản chất sự việc: lỗi thực thi, thiếu sót của yêu cầu, vấn đề trải nghiệm hay giả thuyết chưa được xác nhận.

## 1. Tình huống mở đầu: chức năng hoạt động đúng, khách vẫn không mua được hàng

Giả sử một doanh nghiệp phát triển ứng dụng đặt hàng tạp hóa cho một khu vực dân cư. Tài liệu yêu cầu phiên bản đầu tiên quy định:

- Người mua đăng ký tài khoản và đăng nhập trước khi đặt hàng.
- Thanh toán trực tuyến bằng thẻ là phương thức duy nhất.
- Người mua chọn hàng, xác nhận địa chỉ và thanh toán để tạo đơn.

Nhóm phát triển hoàn thành tính năng; nhóm kiểm thử chạy toàn bộ test case đã thiết kế theo tài liệu. Các trường hợp kiểm tra thanh toán bằng thẻ, tính tổng tiền, tạo đơn, gửi thông báo đều **Pass**. Không có lỗi nghiêm trọng nào còn mở trong phạm vi đã thử.

Khi đưa ứng dụng cho một nhóm khách hàng mục tiêu trải nghiệm, nhóm phát hiện một trở ngại: **nhiều người muốn thanh toán khi nhận hàng, hoặc không sẵn sàng dùng thẻ trực tuyến**. Họ có thể tìm được sản phẩm, xem đúng giá và đến được màn hình thanh toán, nhưng không có cách mua phù hợp với hoàn cảnh của họ. Những khách hàng này rời ứng dụng trước khi đặt đơn.

Hãy đặt ba câu hỏi riêng:

1. **Hệ thống có thực hiện đúng tài liệu đã viết không?** Trong các trường hợp được kiểm tra, có thể là có.
2. **Tài liệu đã phản ánh đúng nhu cầu của khách hàng mục tiêu chưa?** Chưa chắc. Có thể phạm vi yêu cầu đã bỏ sót một nhu cầu quan trọng.
3. **Sản phẩm đã đạt mục đích giúp khách mua hàng thuận tiện chưa?** Với nhóm người dùng vừa quan sát, câu trả lời có dấu hiệu là chưa.

Điểm mấu chốt: **test case đạt không tự động chứng minh rằng chúng ta đang xây dựng đúng sản phẩm**. Nếu nội dung cần thiết không có trong đặc tả, các bài test chỉ bám đặc tả có thể hoàn toàn không hỏi tới nội dung đó.

*Lưu ý:* Đây là tình huống **giả định để học**. Chưa thể kết luận mọi khách hàng đều cần thanh toán khi nhận hàng, cũng chưa thể khẳng định thêm phương thức này chắc chắn làm sản phẩm thành công. Cần thu thập bằng chứng về nhóm người dùng, nhu cầu, chi phí và rủi ro trước khi quyết định giải pháp.

## 2. Nguyên tắc “ngộ nhận không có lỗi” nói gì?

Trong các **nguyên tắc kiểm thử phần mềm**, nguyên tắc thường được gọi là **absence-of-errors fallacy** có thể diễn đạt:

> Phần mềm tìm thấy ít hoặc không có lỗi qua quá trình kiểm thử vẫn có thể không đem lại giá trị nếu không đáp ứng nhu cầu, kỳ vọng hoặc mục tiêu sử dụng của người dùng và bên liên quan.

Cụm “không có lỗi” trong tên nguyên tắc mô tả **một ngộ nhận**: nghĩ rằng “vì không thấy bug nên sản phẩm đã tốt”. Bản thân kiểm thử hữu hạn **không thể chứng minh chắc chắn sản phẩm hoàn toàn không còn khiếm khuyết**. Vì vậy, cách nói chính xác hơn là “không phát hiện lỗi trong những điều kiện đã thử”.

### 2.1. Bốn nhận định có ý nghĩa khác nhau

| Nhận định | Có thể kết luận điều gì? | Chưa thể kết luận điều gì? |
| --- | --- | --- |
| **“Không phát hiện lỗi nghiêm trọng.”** | Chưa quan sát thấy failure nghiêm trọng trong phạm vi kiểm thử đã thực hiện. | Sản phẩm không còn lỗi, phạm vi đã đầy đủ, người dùng hài lòng. |
| **“Tất cả test case đã chạy đều Pass.”** | Đầu ra phù hợp với kết quả mong đợi của những test case đó trên môi trường và dữ liệu tương ứng. | Test case phản ánh đúng mọi nhu cầu và rủi ro thực tế. |
| **“Sản phẩm đáp ứng đặc tả.”** | Có bằng chứng các yêu cầu được mô tả đã được thực hiện theo tiêu chí nhất định. | Bản thân đặc tả đầy đủ, đúng và còn phù hợp với bối cảnh. |
| **“Sản phẩm đáp ứng nhu cầu mục tiêu.”** | Có bằng chứng người dùng/bên liên quan đạt được mục đích quan trọng trong bối cảnh đã khảo sát. | Sản phẩm không có lỗi kỹ thuật hoặc chắc chắn thành công về kinh doanh lâu dài. |

Một đội dự án trưởng thành cần đánh giá **đồng thời nhiều loại bằng chứng**. Kết quả kiểm thử kỹ thuật là quan trọng nhưng chỉ là một phần của câu chuyện chất lượng.

### 2.2. Nguyên tắc này không phủ nhận tầm quan trọng của việc tìm lỗi

Không được diễn giải nguyên tắc thành “bug không quan trọng, chỉ cần sản phẩm hợp ý người dùng”. Lỗi tính tiền, mất dữ liệu, rò rỉ thông tin hoặc lỗi an toàn có thể khiến sản phẩm không chấp nhận được dù tính năng hấp dẫn.

Có **hai rủi ro độc lập cần xử lý**:

- **Làm sai điều đã cần làm:** sản phẩm có tính năng được yêu cầu nhưng thực hiện sai; kiểm thử chức năng, tích hợp, hiệu năng và bảo mật giúp phát hiện các failure này.
- **Làm rất đúng điều không giải quyết vấn đề:** sản phẩm tuân thủ một đặc tả thiếu hoặc lệch nhu cầu; cần xác nhận vấn đề, mục tiêu, cách sử dụng và tiêu chí thành công.

Nhiệm vụ của kiểm thử là giúp nhóm nhìn thấy cả hai rủi ro, bằng phương pháp phù hợp với từng câu hỏi.

### 2.3. Phân biệt với nguyên tắc “kiểm thử chỉ cho thấy sự hiện diện của lỗi”

Hai nguyên tắc dễ bị lẫn:

| Nguyên tắc | Câu hỏi trọng tâm | Ý nghĩa |
| --- | --- | --- |
| **Kiểm thử cho thấy sự hiện diện, không chứng minh sự vắng mặt của lỗi** | “Không tìm thấy bug thì có thể khẳng định chương trình không còn bug không?” | Không. Những phép kiểm thử hữu hạn chỉ cho bằng chứng trong điều kiện đã xem xét. |
| **Ngộ nhận không có lỗi (*absence-of-errors fallacy*)** | “Nếu chương trình ít lỗi, có chắc chương trình hữu ích và đáp ứng nhu cầu không?” | Không. Sản phẩm có thể thực hiện đúng các chức năng đã xây nhưng lại thiếu giá trị đối với người dùng. |

Một nguyên tắc nói về **giới hạn của bằng chứng tìm lỗi**; nguyên tắc còn lại nói về **giới hạn của việc dùng ít lỗi làm thước đo thành công**. Chúng bổ sung cho nhau.

## 3. Verification và validation: làm đúng đặc tả chưa đủ

Hai hoạt động này giúp kết nối chất lượng kỹ thuật và giá trị sử dụng.

**Verification — xác minh:** đánh giá xem một sản phẩm công việc hoặc hệ thống có đáp ứng **những yêu cầu, điều kiện và đặc tả đã xác định** hay không.

**Validation — thẩm định tính phù hợp:** đánh giá xem sản phẩm có đáp ứng **nhu cầu và mục đích sử dụng dự kiến** trong bối cảnh thực tế hay không.

Cách nhớ ngắn:

- *Verification:* **Chúng ta xây sản phẩm đúng theo những gì đã quy định chưa?**
- *Validation:* **Những gì chúng ta xây có thật sự là thứ cần dùng không?**

| Góc nhìn | Với ứng dụng đặt hàng tạp hóa | Bằng chứng phù hợp |
| --- | --- | --- |
| **Verification** | Chọn sản phẩm và thanh toán bằng thẻ có tạo đơn đúng số tiền không? | Test case chức năng, test tích hợp, kết quả API, kiểm thử giao diện theo tiêu chí chấp nhận. |
| **Validation** | Khách hàng mục tiêu có thể hoàn thành việc đặt hàng theo điều kiện thực tế của họ không? | Quan sát người dùng hoàn thành nhiệm vụ, phản hồi từ khách mục tiêu, dữ liệu bỏ dở luồng, thử nghiệm quy trình mua hàng thực tế. |
| **Quyết định sản phẩm** | Có nên bổ sung thanh toán khi nhận hàng, thay đổi luồng hay điều chỉnh phân khúc phục vụ không? | Kết hợp giá trị cho khách, khả năng vận hành, chi phí, rủi ro và bằng chứng từ các nhóm liên quan. |

**Điểm cần hiểu kỹ:** validation không đồng nghĩa với “người dùng bảo là thích” hoặc “có vài lượt dùng thử thành công”. Một ý kiến lẻ có thể không đại diện cho nhóm mục tiêu. Cần kết hợp bằng chứng định tính, định lượng và điều kiện vận hành, đồng thời nêu rõ những điều chưa biết.

Verification và validation **không nhất thiết diễn ra theo thứ tự cứng nhắc**. Nhóm có thể kiểm chứng yêu cầu, thử bản mẫu với người dùng, điều chỉnh thiết kế, kiểm thử mã và xác nhận lại luồng sử dụng trong suốt vòng đời phát triển.

## 4. Vì sao sản phẩm ít bug vẫn có thể thất bại?

### 4.1. Giải đúng một vấn đề không quan trọng

Nhóm làm một bảng điều khiển nhiều biểu đồ vì tài liệu yêu cầu như vậy. Từng biểu đồ hiển thị chính xác, giao diện mượt, nhưng người quản lý thực sự cần **cảnh báo sớm khi đơn hàng sắp trễ** để hành động. Nếu không có cảnh báo, bảng điều khiển đẹp vẫn không hỗ trợ quyết định kịp thời.

Ở đây, “các biểu đồ hoạt động đúng” là một kết quả kỹ thuật; “người quản lý hành động sớm được” là **mục tiêu sử dụng**.

### 4.2. Bỏ sót nhu cầu hoặc luồng nghiệp vụ trọng yếu

Ví dụ chỉ thử thanh toán bằng thẻ vì đặc tả chỉ có thẻ, trong khi một nhóm khách mục tiêu cần hình thức khác. Một nhu cầu quan trọng **không có trong yêu cầu** sẽ không tự nhiên xuất hiện trong danh sách test nếu nhóm không chủ động xem xét bối cảnh.

### 4.3. Hiểu sai người dùng và hoàn cảnh sử dụng

Sản phẩm chạy tốt trên máy tính văn phòng, đường truyền ổn định và người thao tác quen công nghệ; nhưng nhóm mục tiêu sử dụng điện thoại cũ, mạng không ổn định hoặc cần trợ năng. Các nút bấm không hỏng, nhưng luồng có thể quá nặng, khó đọc hoặc không vận hành được ở điều kiện thật.

**Môi trường kiểm thử đại diện** có ý nghĩa khác với môi trường chạy test “đủ ổn định”: môi trường cần đủ kiểm soát để tái hiện lỗi, đồng thời phải xem xét những điều kiện thực tế có khả năng tác động lớn.

### 4.4. Đặc tả đúng lúc đầu nhưng nhu cầu đã thay đổi

Quy định, hành vi khách hàng, quy trình nghiệp vụ hay tích hợp bên ngoài có thể đổi. Phần mềm vẫn Pass các bài test cũ vì bộ test đang kiểm tra yêu cầu **đã lỗi thời**. Cần thường xuyên xem lại căn cứ và tiêu chí chấp nhận, nhất là khi sản phẩm hoặc bối cảnh đổi đáng kể.

### 4.5. Chức năng chạy đúng nhưng khó hoặc không an toàn khi dùng

Một màn hình đăng ký yêu cầu quá nhiều bước, hệ thống phản hồi quá chậm hoặc thông báo lỗi khó hiểu có thể khiến người dùng từ bỏ, dù logic xác thực đầu vào chính xác. Các vấn đề **khả dụng, hiệu năng, khả năng truy cập, độ tin cậy và bảo mật** đều ảnh hưởng giá trị sử dụng.

Không nên xem những thuộc tính này là phần “trang trí” sau khi kiểm thử chức năng đã xong. Trong nhiều sản phẩm, chúng chính là điều kiện để người dùng hoàn thành mục tiêu.

### 4.6. Thành công kỹ thuật không đồng nghĩa thành công tổ chức

Có thể người dùng hoàn thành thao tác nhưng chi phí xử lý thủ công quá cao, đội vận hành không có khả năng đáp ứng hoặc mô hình kinh doanh không bền vững. Validation vì vậy còn cần cân nhắc những bên liên quan ngoài người dùng cuối, chẳng hạn nhân viên hỗ trợ, vận hành, pháp lý và bên chịu trách nhiệm về tính an toàn.

## 5. Phân tích xuyên suốt ví dụ đặt hàng tạp hóa

Hãy tiếp tục với ứng dụng ở đầu bài và phân tách **sự kiện đã quan sát**, **cách diễn giải** và **quyết định cần kiểm chứng**.

### 5.1. Bộ test ban đầu có thể rất tốt trong phạm vi của nó

Giả sử nhóm đã viết các test case sau:

| Mã | Điều kiện kiểm thử theo đặc tả hiện hành | Kết quả mong đợi | Kết quả minh họa |
| --- | --- | --- | --- |
| TC-CART-01 | Thêm hàng còn tồn kho vào giỏ | Giỏ hiển thị đúng sản phẩm và số lượng | Pass |
| TC-PRICE-02 | Cập nhật số lượng hàng | Tổng tiền được tính đúng theo quy tắc đã công bố | Pass |
| TC-CARD-03 | Thanh toán bằng thẻ hợp lệ, cổng thanh toán phản hồi thành công | Đơn hàng được tạo một lần với trạng thái phù hợp | Pass |
| TC-CARD-04 | Thẻ bị từ chối | Không tạo đơn đã thanh toán; thông báo rõ kết quả | Pass |
| TC-ORDER-05 | Đơn đã đặt thành công | Người mua nhận được xác nhận theo yêu cầu | Pass |

Trong bối cảnh và dữ liệu đã kiểm tra, các kết quả này **có giá trị**. Chúng giúp tin cậy hơn vào các hành vi cụ thể.

Nhưng bảng không hề trả lời câu hỏi: **“Một khách hàng mục tiêu không dùng thẻ có hoàn thành đặt hàng được không?”** Bộ test có thể không thiếu trường hợp *theo đặc tả*, song đặc tả chưa bao quát nhu cầu đã quan sát.

### 5.2. Tìm bằng chứng trước khi kết luận nguyên nhân

Một cuộc trao đổi có ích với sản phẩm và người dùng nên kiểm tra:

- **Ai** đang không hoàn thành đơn: khách mới, khách quay lại, khu vực nào, loại thiết bị nào?
- **Họ muốn làm gì:** đặt ngay để trả tiền khi nhận, hay chỉ cần một phương thức thanh toán khác dễ dùng?
- **Điểm dừng thực tế ở đâu:** bắt buộc đăng nhập, chọn thẻ, xác thực ngân hàng, phí giao hàng, thời gian tải hay điều gì khác?
- **Có bằng chứng nào:** quan sát phiên dùng thử, dữ liệu sự kiện, phản hồi hỗ trợ, ghi nhận phỏng vấn, thử nghiệm trên thiết bị thực?
- **Điều kiện ràng buộc nào:** chi phí xử lý tiền mặt, nguy cơ đơn ảo, quản lý đối soát, phạm vi giao hàng, yêu cầu tuân thủ?

Ví dụ, một khách nói “Tôi không muốn trả bằng thẻ” là bằng chứng về **trở ngại của khách đó**, chưa đủ để kết luận tỷ lệ lớn khách bỏ đơn vì thiếu thanh toán khi nhận. Cần kiểm tra thêm mức phổ biến và hệ quả kinh doanh. Cũng không nên dùng số lượng phản hồi thu được như tỷ lệ đại diện nếu phương pháp lấy mẫu không phù hợp.

### 5.3. Phân biệt vấn đề được xác nhận với giải pháp đề xuất

Giả sử nhóm quan sát nhiều người trong **đúng phân khúc mục tiêu** dừng lại vì không có lựa chọn thanh toán phù hợp. Khi đó:

- **Vấn đề:** người dùng không hoàn thành được một công việc quan trọng theo hoàn cảnh của họ.
- **Giả thuyết nguyên nhân:** hạn chế ở bước thanh toán là yếu tố đáng kể khiến họ bỏ đơn.
- **Giải pháp ứng viên:** thêm thanh toán khi nhận hàng; hỗ trợ ví điện tử; cho phép đặt trước và trả tại cửa hàng; hoặc điều chỉnh quy trình phục vụ.
- **Bằng chứng cần bổ sung:** mức sử dụng, chi phí và rủi ro từng giải pháp, khả năng vận hành, tác động đến tỷ lệ hoàn thành đơn.

Một nguyên tắc thiết kế sản phẩm quan trọng là **không nhảy từ một quan sát sang một giải pháp bắt buộc** khi chưa hiểu đủ bối cảnh.

### 5.4. Khi nhu cầu được xác nhận, chuyển thành yêu cầu kiểm chứng được

Giả sử chủ sản phẩm và các bên liên quan quyết định hỗ trợ **thanh toán khi nhận hàng** cho những khu vực đủ điều kiện. Lúc này có thể bổ sung yêu cầu minh họa:

> Khách hàng có địa chỉ giao thuộc khu vực được hỗ trợ có thể chọn “Thanh toán khi nhận hàng”; đơn được tạo ở trạng thái “Chờ thu tiền” và **không ghi nhận là đã thanh toán** tại thời điểm đặt.

**Điều kiện chấp nhận cần được thống nhất** có thể gồm:

1. Phương thức thanh toán khi nhận hiển thị ở khu vực được phép và không hiển thị ở khu vực bị giới hạn.
2. Đặt đơn bằng phương thức này tạo **đúng một đơn hàng**.
3. Trạng thái thu tiền đúng với thực tế, tránh ghi nhận đã thu tiền khi chưa thu.
4. Người mua thấy rõ hình thức thanh toán và tổng số tiền phải trả khi nhận.
5. Hủy đơn, thay đổi đơn và thu tiền được xử lý theo các quy tắc đã xác nhận với vận hành.

Có thể mô tả một test case dạng BDD/Gherkin sau khi yêu cầu đã được duyệt:

~~~gherkin
Feature: Dat hang va thanh toan khi nhan

  Scenario: Khach tai khu vuc du dieu kien dat hang thanh cong
    Given khach co gio hang hop le tri gia 250000 VND
    And dia chi giao hang nam trong khu vuc duoc ho tro COD
    When khach chon "Thanh toan khi nhan hang"
    And khach xac nhan dat hang
    Then he thong tao dung mot don hang
    And don hang co trang thai "Cho thu tien"
    And khach nhin thay so tien can tra khi nhan
~~~

Đây là **kịch bản minh họa**, không phải kết quả chạy test thật. Việc ghi một Scenario chưa chứng minh tính năng đúng; cần triển khai kiểm tra, chuẩn bị dữ liệu, thực thi trên phiên bản cụ thể và so sánh kết quả.

### 5.5. Vẫn phải xác minh cả rủi ro kỹ thuật

Sau khi chọn được giải pháp phù hợp, nhóm cần kiểm thử kỹ phần triển khai:

- **Chức năng:** đơn hàng, tổng tiền, trạng thái thanh toán, xác nhận.
- **Tích hợp:** hệ thống giao hàng, quản lý đơn, kế toán/đối soát, thông báo.
- **Tình huống biên:** khu vực không hỗ trợ, giá trị đơn vượt giới hạn, đơn bị hủy hoặc thay đổi.
- **Bảo mật và toàn vẹn dữ liệu:** không giả mạo phương thức, không đổi trạng thái “đã thu tiền” chỉ bằng yêu cầu trái phép.
- **Độ tin cậy:** mất mạng hoặc nhấn nút nhiều lần không tạo các đơn trùng ngoài ý muốn.
- **Khả dụng:** người mua hiểu rõ khi nào thanh toán và thao tác hoàn thành được trên thiết bị mục tiêu.

Nếu chọn đúng nhu cầu nhưng triển khai sai, sản phẩm vẫn có thể thất bại. **Validation và verification phải đi cùng nhau.**

## 6. Từ nhu cầu thật đến bằng chứng kiểm thử

Một chuỗi làm việc hữu ích:

~~~mermaid
flowchart TD
    A["Bối cảnh và mục tiêu của người dùng"] --> B["Thu thập bằng chứng<br/>quan sát / phỏng vấn / dữ liệu"]
    B --> C["Xác định vấn đề và rủi ro ưu tiên"]
    C --> D["Thống nhất yêu cầu và tiêu chí chấp nhận"]
    D --> E["Thiết kế test case và thử nghiệm sử dụng"]
    E --> F["Thực thi, quan sát, so sánh bằng chứng"]
    F --> G{"Đáp ứng yêu cầu<br/>và nhu cầu chính?"}
    G -- "Chưa" --> H["Điều tra: sửa lỗi, làm rõ yêu cầu<br/>hoặc đổi giải pháp"]
    H --> C
    G -- "Có, trong phạm vi đã xét" --> I["Đánh giá rủi ro còn lại<br/>và quyết định phát hành"]
    I --> J["Theo dõi thực tế và học tiếp"]
    J --> B
~~~

Sơ đồ biểu diễn **vòng học hỏi có phản hồi**, không phải khẳng định mọi nhóm phải đi đúng một quy trình tuyến tính. Có thể lặp sớm, chia nhỏ, thực hiện song song nhiều bước.

### 6.1. Bắt đầu từ công việc người dùng cần hoàn thành

Đừng chỉ hỏi “Nút thanh toán hoạt động không?”. Hãy hỏi:

> “Một người muốn đặt được hàng tạp hóa để nhận tại nhà trong điều kiện của họ phải vượt qua những bước nào, và điều gì có thể ngăn họ hoàn thành?”

Câu hỏi này dẫn tới những luồng nghiệp vụ:

- Tìm hàng và biết hàng có sẵn hay không.
- Hiểu tổng giá, phí giao và thời gian dự kiến.
- Cung cấp địa chỉ đủ để giao.
- Chọn phương thức thanh toán phù hợp và an toàn.
- Nhận xác nhận, theo dõi và xử lý tình huống bất thường.

Một tính năng có thể hoàn thành từng bước riêng lẻ mà **luồng đầu cuối** vẫn thất bại. Vì vậy phải có phép thử theo hành trình người dùng, ngoài test từng thành phần.

### 6.2. Phân biệt ba loại tiêu chí

| Loại tiêu chí | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tiêu chí chức năng** | Tính năng có cho ra kết quả cụ thể đã yêu cầu không? | Thanh toán thành công tạo đúng một đơn với tổng tiền chính xác. |
| **Tiêu chí trải nghiệm/mức độ phù hợp** | Người dùng mục tiêu có thể hoàn thành tác vụ trong bối cảnh mục tiêu không? | Khách thuộc nhóm nghiên cứu tìm được phương thức trả tiền và hoàn thành đặt hàng không cần hướng dẫn trực tiếp. |
| **Chỉ số kết quả** | Giải pháp có tạo ra kết quả mong muốn cho người dùng và tổ chức không? | Tỷ lệ đơn được hoàn tất, tỷ lệ bỏ dở tại thanh toán, phản ánh hỗ trợ về phương thức trả tiền. |

Các loại tiêu chí có thể bổ sung cho nhau nhưng không thay thế nhau.

**Ví dụ đặt ngưỡng minh họa:** “Trong một phiên thử nghiệm có kế hoạch, ít nhất 8/10 người được mời từ nhóm mục tiêu hoàn thành đơn bằng cách phù hợp mà không được người quan sát chỉ đường.” Đây chỉ là **ngưỡng thử nghiệm được giả định**, không phải chuẩn phổ quát. Mẫu 10 người không đủ để khẳng định chính xác tỷ lệ thành công của toàn bộ khách hàng; nhóm phải chọn tiêu chí và phương pháp theo mức rủi ro và mục đích nghiên cứu.

### 6.3. Tạo liên kết từ nhu cầu đến phép thử

Một bảng truy vết nhỏ giúp phát hiện “lỗ hổng” giữa sản phẩm và kiểm thử:

| Nhu cầu hoặc mục tiêu | Yêu cầu cần xác nhận | Điều kiện kiểm thử | Bằng chứng về giá trị |
| --- | --- | --- | --- |
| Mua được hàng với hình thức trả tiền phù hợp | Các phương thức áp dụng theo khu vực, điều kiện và chính sách | Thanh toán thành công/thất bại, điều kiện áp dụng, trạng thái đơn | Người dùng mục tiêu hoàn thành việc đặt hàng trong tình huống thực tế |
| Không bị tính sai tiền | Tổng tiền, phí giao, giảm giá và thu tiền chính xác | Giá trị biên, kết hợp mã giảm giá, đổi số lượng, hủy/hoàn | Phản ánh sai giá giảm; đơn hàng có thể đối soát |
| Biết khi nào nhận hàng | Hiển thị và cập nhật thời gian dự kiến đúng quy tắc | Thay đổi địa chỉ, lịch giao, đơn trễ | Người dùng hiểu tình trạng đơn và có thể chủ động sắp xếp |
| Dùng được trên điện thoại mục tiêu | Yêu cầu về khả dụng, mạng và khả năng truy cập được thống nhất | Thiết bị phổ biến, màn hình nhỏ, kết nối chập chờn | Quan sát mức hoàn thành tác vụ và trở ngại ở từng bước |

Bảng cho thấy đôi khi phải **làm rõ yêu cầu mới có thể kiểm thử được**, thay vì cố viết expected result từ những suy đoán riêng của người kiểm thử.

## 7. “Không có bug” có thể che giấu vấn đề ở đâu trong dữ liệu?

### 7.1. Tỷ lệ Pass cao không chứng minh bộ test chọn đúng vấn đề

Giả sử chạy **200/200 test case đều Pass**. Ta biết:

- Có 200 lần đánh giá phù hợp với kết quả mong đợi trong điều kiện đã chạy.
- Chưa biết các test case có đại diện cho **đầy đủ các công việc quan trọng** của người dùng không.
- Chưa biết môi trường, dữ liệu, điều kiện biên và nhóm người dùng có đại diện cho bối cảnh sử dụng không.
- Chưa biết yêu cầu ban đầu có đúng với nhu cầu không.

Vì vậy, câu hỏi tốt hơn là: **“200 test này bao phủ những rủi ro nào, và rủi ro quan trọng nào chưa được kiểm tra?”**

### 7.2. Độ bao phủ mã hoặc yêu cầu cũng có giới hạn

**Code coverage** cho biết bao nhiêu phần cấu trúc mã được các phép test đi qua theo chỉ số đã chọn (dòng, nhánh, v.v.). Nó không trực tiếp đánh giá nhu cầu người dùng hoặc chất lượng kết quả mong đợi. Một nhánh được thực thi chưa chắc đã được kiểm tra đúng.

**Requirements coverage** cho biết yêu cầu nào có liên kết với điều kiện/test đã định nghĩa và có thể được thực thi đến mức nào. Nếu một nhu cầu quan trọng **không được ghi thành yêu cầu**, chỉ số bao phủ yêu cầu vẫn có thể cao.

**Risk coverage** xem liệu các rủi ro đã nhận diện có những phép kiểm tra và bằng chứng phù hợp không. Nó phụ thuộc chất lượng nhận diện rủi ro; rủi ro chưa từng được phát hiện có thể vẫn bị bỏ sót.

Không có một chỉ số bao phủ duy nhất chứng minh “sản phẩm đáp ứng mọi nhu cầu”.

### 7.3. Nên xem nhóm chỉ số nào?

| Nhóm bằng chứng | Ví dụ | Giới hạn khi diễn giải |
| --- | --- | --- |
| **Sức khỏe kiểm thử** | Tỷ lệ Pass/Fail/Blocked, defect còn mở, regression, mức độ nghiêm trọng | Phụ thuộc phạm vi và chất lượng test; ít defect không nhất thiết là tốt. |
| **Bao phủ có ý nghĩa** | Luồng nghiệp vụ trọng yếu, phân khúc người dùng, rủi ro, thiết bị, yêu cầu quan trọng | Vẫn có thể thiếu nhu cầu hoặc điều kiện chưa được nhận diện. |
| **Khả năng hoàn thành tác vụ** | Tỷ lệ hoàn thành, thời gian, số lần cần trợ giúp, trở ngại khi dùng | Cần mẫu và bối cảnh đại diện; ảnh hưởng bởi nhiệm vụ được chọn. |
| **Kết quả vận hành/nghiệp vụ** | Đơn được hoàn tất, phản hồi khách, chi phí hỗ trợ, tỷ lệ xử lý sai | Nhiều yếu tố ngoài phần mềm có thể tác động; không suy nguyên nhân từ tương quan đơn giản. |
| **Rủi ro bảo vệ người dùng** | Sự cố dữ liệu, lỗi thanh toán, bảo mật, khả năng truy cập | Các sự cố ít xảy ra có thể có tác động lớn; “chưa xảy ra” không chứng minh an toàn. |

Nếu tỷ lệ hoàn thành đơn giảm sau phát hành, việc thiếu thanh toán khi nhận là **một giả thuyết**, không phải nguyên nhân đã được chứng minh. Cần xem các yếu tố khác: thay đổi giá, hết hàng, quảng cáo đưa sai phân khúc, sự cố thanh toán, phiên bản thiết bị hay tình trạng giao hàng.

## 8. Ưu tiên kiểm thử theo rủi ro và giá trị sử dụng

Kiểm thử toàn bộ tổ hợp người dùng, dữ liệu, thiết bị và tình huống thường không khả thi. Cần ưu tiên cả **rủi ro triển khai sai** và **rủi ro không giải quyết nhu cầu**.

Hai chiều định tính thường được cân nhắc là **khả năng xảy ra** và **mức độ tác động**, nhưng đánh giá còn phải dựa trên ngữ cảnh, mức độ không chắc chắn và sự chấp nhận rủi ro của tổ chức.

| Tình huống | Rủi ro kỹ thuật | Rủi ro về nhu cầu | Cách ưu tiên |
| --- | --- | --- | --- |
| Thanh toán trừ tiền hai lần | Rất nghiêm trọng | Người dùng mất tin tưởng, có thể chịu thiệt hại | Ưu tiên rất cao cho test retry, tích hợp, tính nhất quán giao dịch và xử lý sự cố. |
| Chỉ cho thanh toán bằng thẻ ở nhóm người cần cách trả khác | Có thể hoàn toàn đúng theo đặc tả | Người dùng không hoàn tất công việc cốt lõi | Ưu tiên xác nhận nhu cầu và thử luồng mua với nhóm mục tiêu, sau đó quyết định yêu cầu. |
| Khách dùng điện thoại cấu hình thấp không tải được trang trong điều kiện mạng thường gặp | Có thể bộc lộ vấn đề hiệu năng | Người dùng không tiếp cận được dịch vụ | Ưu tiên đo và kiểm thử trên thiết bị/kết nối đại diện, xác nhận yêu cầu phi chức năng. |
| Biểu tượng phụ lệch một vài pixel | Thường thấp | Thường thấp, tùy vị trí và nhóm người dùng | Ghi nhận và xếp ưu tiên theo tác động thực tế; tránh kết luận trước khi hiểu bối cảnh. |

Một “bug” ít gặp nhưng có thể gây lộ dữ liệu thường quan trọng hơn nhiều lỗi trình bày nhỏ. Tương tự, một **thiếu sót nhu cầu cốt lõi** có thể quan trọng hơn hàng chục test case kỹ thuật đạt.

### Câu hỏi nên đặt khi chuẩn bị test plan

1. **Ai là người dùng và bên liên quan quan trọng?** Nhóm nào có nguy cơ bị bỏ qua?
2. **Những công việc nào bắt buộc phải làm được?** Điều gì sẽ khiến sản phẩm “không dùng được” dù mã không hỏng?
3. **Hành vi nào gây hậu quả lớn nếu sai?** Thanh toán, quyền truy cập, mất dữ liệu, tính toán nghiệp vụ?
4. **Thiết bị, dữ liệu và môi trường nào đại diện cho rủi ro?** Mạng, trình duyệt, vùng địa lý, loại tài khoản, nhu cầu trợ năng?
5. **Yêu cầu nào còn giả định?** Cần hỏi ai, thu bằng chứng gì và khi nào mới thống nhất expected result?
6. **Điều gì chưa được kiểm chứng khi quyết định phát hành?** Cần mô tả trung thực khoảng trống bằng chứng.

Đây là những câu hỏi cùng tồn tại với kế hoạch test unit, integration, system, acceptance; không phải một cấp độ kiểm thử riêng mang tên “test giá trị”.

## 9. Kết hợp kiểm thử tĩnh, động, thủ công và tự động

Mỗi cách làm đóng góp một phần vào nguyên tắc này.

| Phương pháp | Có thể giúp nhận ra vấn đề gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| **Review yêu cầu / thiết kế (tĩnh)** | Quy tắc thiếu, tác nhân bị bỏ qua, điều kiện chấp nhận mơ hồ, luồng sử dụng không được mô tả | Bản review có thể vẫn thiếu tiếng nói người dùng thực tế. |
| **Unit / integration tests** | Logic sai, giao tiếp dịch vụ sai, dữ liệu không nhất quán | Thường không tự cho biết tính năng có đáp ứng nhu cầu thị trường hay không. |
| **System / end-to-end testing** | Luồng nghiệp vụ không chạy thông suốt, tính năng tương tác sai | Nếu các luồng được chọn từ yêu cầu thiếu thì vẫn bỏ sót hành trình quan trọng. |
| **Exploratory testing (kiểm thử khám phá)** | Trở ngại và hành vi bất ngờ khi người kiểm thử đồng thời học, thiết kế và thực thi | Kết quả phụ thuộc kỹ năng, phạm vi khám phá và bằng chứng được ghi nhận. |
| **Usability testing / thử nghiệm với người dùng** | Người dùng có hiểu và hoàn thành việc thật không; bước nào gây bối rối | Mẫu người thử, nhiệm vụ và điều kiện có thể làm sai lệch kết luận. |
| **Kiểm thử tự động** | Chạy lặp lại nhanh các phép kiểm tra có tiêu chí rõ, hữu ích cho hồi quy | Máy sẽ tiếp tục báo Pass cho một giả định sai nếu expected result hoặc test basis sai. |

**Ví dụ quan trọng:** Một script tự động xác nhận “hệ thống chỉ hiển thị thanh toán bằng thẻ” có thể chạy đúng hàng nghìn lần. Script đó không trả lời được việc khách hàng mục tiêu có cần phương thức khác không. Khi nhu cầu thay đổi, phải cập nhật **yêu cầu, test basis và expected result**, không chỉ sửa script.

Ngược lại, nghiên cứu người dùng phát hiện nhu cầu thật cũng **không thay thế** kiểm thử logic tính tiền, bảo mật hay xử lý ngoại lệ. Cần chọn phương pháp phù hợp với loại bằng chứng muốn có.

## 10. Phân loại và báo cáo vấn đề cho đúng bản chất

Một tác dụng thực tế của nguyên tắc là giúp tránh việc mọi vấn đề đều bị gọi chung là “bug của lập trình viên”.

### 10.1. Ba loại phát hiện thường gặp

| Phát hiện | Mô tả | Cách xử lý hợp lý |
| --- | --- | --- |
| **Failure / defect có thể tái hiện** | Đặc tả yêu cầu tổng tiền 250.000 đồng; trên môi trường xác định hệ thống lại tính 270.000 đồng. | Báo lỗi với bước tái hiện, expected/actual, phiên bản, dữ liệu, bằng chứng; điều tra và sửa. |
| **Khoảng trống hoặc xung đột yêu cầu** | Một nhóm khách cần phương thức trả tiền phù hợp nhưng tài liệu không đề cập; chưa có quyết định phạm vi. | Nêu vấn đề, người bị ảnh hưởng, bằng chứng; chuyển để làm rõ, ưu tiên và cập nhật yêu cầu. |
| **Giả thuyết về sản phẩm** | “Thiếu thanh toán khi nhận có thể là nguyên nhân chính khiến khách bỏ đơn.” | Xác định dữ liệu cần thu và cách kiểm chứng; chưa gán giả thuyết thành nguyên nhân chắc chắn. |

Khi một yêu cầu đã được xác nhận là bắt buộc nhưng tài liệu đặc tả bỏ sót, nhóm có thể coi đó là **defect trong yêu cầu** theo quy ước quản lý chất lượng. Nó **không tự động là bug trong đoạn mã** đã triển khai đúng tài liệu cũ.

### 10.2. Mẫu ghi nhận khoảng trống nhu cầu

> **Tiêu đề:** Khách thuộc phân khúc mục tiêu chưa hoàn thành đặt hàng do không có phương thức thanh toán phù hợp.  
> **Bối cảnh:** Phiên thử nghiệm luồng mua hàng trên thiết bị và khu vực cụ thể; ghi rõ số người tham gia, cách tuyển chọn, ngày và bản ứng dụng.  
> **Quan sát:** Một số người dừng tại bước chọn thanh toán; ghi lại hành vi và phát biểu thực tế của họ.  
> **Yêu cầu hiện hành:** Chỉ cho thanh toán bằng thẻ.  
> **Khoảng trống cần xác nhận:** Nhu cầu có thuộc phạm vi mục tiêu sản phẩm không; phương thức nào khả thi; tác động đến vận hành và rủi ro là gì?  
> **Đề xuất bước tiếp:** Bên phụ trách sản phẩm kiểm chứng mức phổ biến, làm rõ lựa chọn giải pháp và tiêu chí chấp nhận; kỹ thuật/QA hỗ trợ đánh giá ảnh hưởng.  
> **Trạng thái:** Đang xác minh nhu cầu, chưa quy kết nguyên nhân kỹ thuật.

Báo cáo tốt tách biệt **sự kiện**, **cách diễn giải**, **giả thuyết** và **hành động cần quyết định**. Điều đó giúp nhóm xử lý đúng vấn đề, tránh sửa mã khi yêu cầu chưa rõ hoặc “đóng bug” trong khi người dùng vẫn không hoàn thành tác vụ.

## 11. Quy trình thực hành trước, trong và sau khi phát triển

### Trước khi lập trình

- Xác định mục đích chính của sản phẩm và những người sẽ dùng hoặc chịu tác động.
- Quan sát/phỏng vấn hoặc nghiên cứu dữ liệu để hiểu **công việc cần hoàn thành**; ghi riêng giả định chưa được kiểm chứng.
- Xem xét yêu cầu với các bên liên quan: có thiếu luồng cốt lõi, điều kiện ngoại lệ, người dùng đặc thù hoặc quy tắc nghiệp vụ nào không?
- Phác thảo luồng người dùng và thử bản mẫu đơn giản khi có rủi ro xây sai hướng.
- Chuyển nhu cầu quan trọng đã thống nhất thành tiêu chí chấp nhận có thể kiểm tra được.

### Trong khi phát triển

- Viết test case cho hành vi đúng/sai, điều kiện biên, dữ liệu không hợp lệ và các đường đi có rủi ro.
- Kiểm tra từ cấp thành phần đến tích hợp, hệ thống và chấp nhận tùy kiến trúc và mức rủi ro.
- Kết hợp review tài liệu, kiểm thử động và quan sát người dùng ở những thời điểm phù hợp.
- Bám sát phiên bản, dữ liệu, cấu hình và môi trường; đặc biệt chú ý sự khác biệt với môi trường sử dụng dự kiến.
- Khi phát hiện nhu cầu mới, trao đổi để cập nhật căn cứ kiểm thử và kế hoạch, không tự suy diễn expected result.

### Trước khi phát hành

Cần có hai nhóm câu trả lời:

**Bằng chứng về việc làm đúng:**

- Các phép kiểm tra quan trọng đã chạy trên phiên bản dự kiến phát hành?
- Những failure nghiêm trọng nào còn tồn tại và đã được đánh giá?
- Tính toán, phân quyền, dữ liệu, tích hợp, độ tin cậy và bảo mật có được xem xét theo rủi ro?
- Có đủ bằng chứng về hồi quy sau thay đổi gần đây?

**Bằng chứng về việc làm đúng thứ cần làm:**

- Những công việc cốt lõi đã được người dùng mục tiêu hoàn thành trong bối cảnh đại diện?
- Tính năng có đáp ứng chính sách, quy trình và giới hạn vận hành thực tế?
- Những giả định sản phẩm lớn nào chưa được xác nhận?
- Rủi ro nếu nhóm người dùng quan trọng không dùng được là gì; ai chấp nhận rủi ro đó?

Không bắt buộc mọi sản phẩm phải dùng cùng một mức độ kiểm tra, nhưng quyết định phát hành phải phản ánh **rủi ro còn lại**, thay vì chỉ nhìn vào màu xanh của bảng test.

### Sau khi phát hành

- Theo dõi sự cố, yêu cầu hỗ trợ, hành trình người dùng, tỷ lệ hoàn thành tác vụ và tín hiệu vận hành.
- Phân tích chỗ người dùng bỏ dở theo phân khúc, thiết bị và điều kiện; tránh kết luận nguyên nhân chỉ từ một chỉ số tổng.
- Dùng bằng chứng để cập nhật mục tiêu, yêu cầu, kiểm thử hồi quy và kế hoạch thay đổi.
- Tôn trọng quyền riêng tư khi thu thập dữ liệu; không cần ghi dữ liệu cá nhân nhạy cảm để đo một bước trong luồng nếu có cách ít xâm phạm hơn.

Sản phẩm có thể phù hợp với nhu cầu hôm nay nhưng không phù hợp mãi mãi. **Validation liên tục** là cách phát hiện khoảng cách mới khi hoàn cảnh thay đổi.

## 12. Bài thực hành tình huống

### Đề bài: cổng đăng ký ca làm cho nhân viên

Một doanh nghiệp triển khai cổng web để nhân viên đăng ký ca làm. Đặc tả yêu cầu đăng nhập bằng tài khoản công ty, chọn ca còn trống, xác nhận và nhận email. Đội kỹ thuật kiểm thử các trường hợp trong đặc tả, đều đạt. Tuy nhiên, khi cho nhóm nhân viên làm việc tại cửa hàng thử, một số người không thể hoàn thành vì **họ thường chỉ có điện thoại cá nhân và không thể truy cập tài khoản công ty bên ngoài mạng nội bộ**.

Giả định này chỉ phục vụ bài tập; không mặc định mọi doanh nghiệp có cách cấp quyền như vậy.

**Nhiệm vụ:**

1. Nêu điều gì đã được verification và điều gì cần thêm validation.
2. Trường hợp này đã đủ bằng chứng để kết luận có bug trong mã đăng nhập chưa? Vì sao?
3. Đề xuất ba câu hỏi cần làm rõ với quản lý ca, đội nhận diện/tài khoản và nhân viên.
4. Viết hai điều kiện kiểm thử mới sau khi đã thống nhất cách sử dụng trên thiết bị cá nhân.
5. Đề xuất cách ghi nhận rủi ro khi nhóm chưa thể sửa ngay.

### Gợi ý đáp án và phân tích

**1. Verification / validation**

Các kiểm thử đã đạt cho thấy bằng chứng rằng chức năng đăng nhập, chọn ca, lưu đăng ký và gửi email **tuân theo đặc tả trong môi trường đã kiểm tra**. Validation cần xác nhận nhân viên thực tế có thể **đăng ký ca đúng lúc, trên thiết bị và kết nối họ được phép sử dụng**. Nếu không thể, tác vụ cốt lõi chưa đạt mục tiêu sử dụng cho nhóm nhân viên đó.

**2. Chưa đủ để kết luận mã bị lỗi**

Có thể hệ thống đăng nhập hoạt động đúng theo cơ chế chỉ truy cập từ mạng nội bộ. Vấn đề có thể nằm ở **yêu cầu triển khai, quyền truy cập, môi trường, quy trình hoặc lựa chọn giải pháp**. Cần làm rõ chính sách bảo mật và mục đích thực tế trước khi nói đến nguyên nhân và cách sửa. Nếu chính sách đã yêu cầu cho phép truy cập từ một mạng và chức năng thất bại ngoài mong đợi, khi đó có cơ sở điều tra failure kỹ thuật tương ứng.

**3. Câu hỏi làm rõ**

- Người lao động được phép đăng ký ca tại đâu, vào thời điểm nào và bằng thiết bị nào? Có người không được cấp máy hay tài khoản công ty?
- Yêu cầu bảo mật và quản lý danh tính cho thiết bị cá nhân là gì? Có cơ chế xác thực được phép và đủ an toàn không?
- Nếu người lao động không vào được cổng web thì hiện tại họ đăng ký ca theo cách nào, và hậu quả của việc không đăng ký đúng hạn là gì?

**4. Điều kiện kiểm thử đề xuất — sau khi yêu cầu được phê duyệt**

- Một nhân viên thuộc nhóm được phép sử dụng thiết bị cá nhân **đăng nhập bằng cơ chế đã phê duyệt**, đăng ký ca hợp lệ và nhận được xác nhận trên môi trường đại diện.
- Một tài khoản **không có quyền** đăng ký ca của cửa hàng hoặc bộ phận khác bị từ chối, không làm thay đổi dữ liệu đăng ký và nhận thông báo thích hợp.

Không giả định rằng phải mở truy cập công khai hoặc bỏ qua kiểm soát mạng. **Khả dụng và an toàn đều là điều kiện cần**.

**5. Đánh giá rủi ro**

Ghi rõ số lượng/nhóm nhân viên bị ảnh hưởng (nếu có bằng chứng), thời điểm đăng ký ca, các tác vụ không hoàn thành, giải pháp hỗ trợ tạm thời đã được duyệt, người chịu trách nhiệm và thời hạn xem xét. Nếu ảnh hưởng trực tiếp đến phân ca, nhóm quản lý cần biết để quyết định giải pháp hoặc trì hoãn phát hành cho phạm vi liên quan.

## 13. Tự kiểm tra nhanh

**Câu 1.** Một sản phẩm có 100% test case Pass. Có thể kết luận sản phẩm đáp ứng mọi nhu cầu không?

**Đáp án:** Không. Test Pass chỉ cung cấp bằng chứng cho các điều kiện, kết quả mong đợi và môi trường được kiểm tra. Có thể thiếu nhu cầu trong đặc tả hoặc thiếu phạm vi/đối tượng kiểm thử.

**Câu 2.** “Ngộ nhận không có lỗi” và “kiểm thử không chứng minh sự vắng mặt của lỗi” có phải cùng một ý không?

**Đáp án:** Không. Ý thứ nhất cảnh báo rằng ít lỗi không bảo đảm **giá trị sử dụng**; ý thứ hai nêu giới hạn của kiểm thử khi khẳng định **không còn khiếm khuyết**.

**Câu 3.** Một người dùng không thể thanh toán vì không có phương thức cần thiết, nhưng đặc tả chưa yêu cầu phương thức đó. Có nên ghi bug “hàm thanh toán sai” không?

**Đáp án:** Chưa có căn cứ. Hãy ghi nhận khoảng trống nhu cầu và bằng chứng quan sát, làm rõ phạm vi và yêu cầu trước. Khi yêu cầu đã được xác nhận và hành vi thực tế sai, có thể ghi failure/defect cụ thể.

**Câu 4.** Đội thử nghiệm thấy năm người không đặt được hàng và đều nhắc đến phương thức thanh toán. Đủ kết luận việc thiếu một phương thức là nguyên nhân chính của toàn bộ người dùng bỏ đơn chưa?

**Đáp án:** Chưa. Cần biết năm người được tuyển như thế nào, họ đại diện cho phân khúc nào, có những nguyên nhân khác và số liệu bổ sung gì. Đây là tín hiệu tốt để điều tra, chưa phải bằng chứng quan hệ nhân quả cho toàn bộ sản phẩm.

**Câu 5.** Tại sao vẫn phải chạy test hồi quy sau khi bổ sung tính năng được người dùng mong đợi?

**Đáp án:** Một thay đổi đáp ứng nhu cầu có thể làm sai các chức năng cũ, ví dụ tổng tiền, trạng thái đơn, báo cáo kế toán hoặc phân quyền. Phù hợp nhu cầu và đúng kỹ thuật phải được duy trì đồng thời.

## 14. Tổng kết

**Sản phẩm ít lỗi nhưng không đáp ứng nhu cầu vẫn chưa đạt mục tiêu** là lời nhắc rằng **chất lượng không thể đo bằng số bug hoặc tỷ lệ Pass đơn lẻ**:

- Ít failure được quan sát không chứng minh rằng hệ thống không còn defect.
- Đáp ứng đặc tả không chứng minh đặc tả phản ánh đầy đủ nhu cầu và bối cảnh sử dụng.
- Verification giúp làm đúng những gì đã quy định; validation giúp xem những điều đó có đúng với mục đích sử dụng thật không.
- Cần theo dõi cả **bằng chứng kỹ thuật** lẫn **khả năng hoàn thành tác vụ, nhu cầu người dùng và kết quả nghiệp vụ**, đồng thời hiểu giới hạn của mỗi loại dữ liệu.
- Từ khoảng trống nhu cầu, hãy **xác nhận vấn đề trước**, quyết định giải pháp, cập nhật yêu cầu và thiết kế test case có expected result rõ ràng. Đừng quy mọi bất cập thành bug mã nguồn.
- Lựa chọn kiểm thử dựa trên **rủi ro và giá trị sử dụng**, chuẩn bị dữ liệu/môi trường đại diện, báo cáo rõ điều đã thử, điều còn thiếu và mức độ không chắc chắn.

Nguyên tắc này làm nền cho các kỹ năng của **VALIDATION_TESTING_FUNDAMENTALS**: thiết kế test case, chuẩn bị dữ liệu và môi trường, phối hợp kiểm thử thủ công và tự động, phân tích error/defect/failure, kiểm chứng ở nhiều cấp độ, ghi nhận vấn đề và đánh giá mức bao phủ theo rủi ro. Trước khi tuyên bố một sản phẩm “đã được kiểm thử tốt”, hãy hỏi thêm một câu: **“Chúng ta đã có bằng chứng rằng nó giúp đúng người dùng làm được điều họ thực sự cần chưa?”**
