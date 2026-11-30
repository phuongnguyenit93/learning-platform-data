# Xử lý để thực hiện hợp đồng

> **Chương:** Cơ sở xử lý  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Hiểu khi nào việc xử lý dữ liệu cá nhân thực sự cần để thực hiện hợp đồng với chủ thể dữ liệu hoặc thực hiện bước tiền hợp đồng theo yêu cầu của họ; phân biệt với các mục đích phụ, kiểm chứng tính cần thiết và thiết kế luồng dữ liệu phù hợp từ thu thập đến xóa.

Một khách hàng đặt mua một chiếc áo giao tận nhà. Cửa hàng cần biết sản phẩm, địa chỉ giao và một cách liên hệ phù hợp để thực hiện giao dịch. Nhưng liệu cửa hàng có thể bắt khách cung cấp ngày sinh, toàn bộ lịch sử vị trí và cho phép quảng cáo theo hành vi với lý do “những hoạt động này đã được ghi trong điều khoản mua hàng” hay không? **Không thể kết luận như vậy chỉ từ việc có một hợp đồng**.

Trong những khung pháp luật công nhận **sự cần thiết để thực hiện hợp đồng** là cơ sở xử lý dữ liệu cá nhân, phép thử quan trọng không phải là *doanh nghiệp có đề cập hoạt động trong hợp đồng hay không*, mà là *hoạt động xử lý cụ thể đó có thật sự cần để thực hiện một mục tiêu hợp đồng với cá nhân hay không*. Dữ liệu có thể được thu thập cho giao hàng, nhưng sử dụng lại để xây hồ sơ quảng cáo là một mục đích khác cần được đánh giá riêng.

Bài học thuộc mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, kết nối cơ sở xử lý với việc xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, kiểm soát chia sẻ, thời hạn lưu và xóa, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

> **Lưu ý pháp lý:** Cơ sở “thực hiện hợp đồng” được trình bày ở đây theo cách phân tích phổ biến, trong đó có ví dụ từ **Điều 6(1)(b) GDPR của Liên minh châu Âu**. Các quốc gia có thể quy định cơ sở, điều kiện, ngoại lệ, loại dữ liệu đặc biệt và thủ tục khác nhau. Đặc biệt, không mặc định rằng quy định của GDPR đương nhiên áp dụng tại Việt Nam hoặc rằng mọi quan hệ hợp đồng đều được xử lý theo cùng một cơ sở. Khi áp dụng thực tế, phải đối chiếu văn bản có hiệu lực, bối cảnh xử lý và ý kiến của đầu mối pháp lý/quyền riêng tư phù hợp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa của cơ sở xử lý **cần thiết cho việc thực hiện hợp đồng**, phân biệt nó với quyền tự do đưa bất kỳ điều khoản nào vào hợp đồng.
2. Phân biệt **thực hiện hợp đồng** với **thực hiện bước tiền hợp đồng theo yêu cầu của chủ thể dữ liệu** trong khung pháp luật có cơ chế tương ứng.
3. Áp dụng phép thử **tính cần thiết khách quan** đối với từng mục đích, loại dữ liệu, nhóm người và thao tác xử lý.
4. Nhận diện các hoạt động có thể nằm ngoài cơ sở hợp đồng, chẳng hạn quảng cáo hành vi, khai thác dữ liệu cho sản phẩm khác hoặc giữ dữ liệu vô thời hạn.
5. Phân biệt cơ sở hợp đồng với **sự đồng ý**, **nghĩa vụ pháp lý**, **lợi ích hợp pháp** và các cơ sở khác theo hệ thống pháp luật cụ thể.
6. Lập được ma trận **mục đích – cơ sở xử lý – trường dữ liệu – bên nhận – hạn lưu – quyền của cá nhân** và chuyển nó thành kiểm soát kỹ thuật.
7. Xử lý các tình huống thay đổi hợp đồng, chấm dứt dịch vụ, chuyển dữ liệu cho processor và yêu cầu của chủ thể dữ liệu mà không suy diễn về quyền hoặc nghĩa vụ pháp lý.

## 2. Cơ sở hợp đồng là gì?

### 2.1. Hai nhánh trong ví dụ GDPR

Trong phạm vi GDPR, Điều 6(1)(b) đề cập đến xử lý **cần thiết để thực hiện hợp đồng mà chủ thể dữ liệu là một bên**, hoặc **cần thiết để thực hiện các bước theo yêu cầu của chủ thể dữ liệu trước khi giao kết hợp đồng**. Đây là hai nhánh cần được xem xét tách biệt:

| Nhánh | Câu hỏi trung tâm | Ví dụ minh họa |
| --- | --- | --- |
| **Thực hiện hợp đồng** | Xử lý này có cần để thực hiện cam kết cụ thể trong hợp đồng với chính người liên quan không? | Dùng địa chỉ được cung cấp để giao sản phẩm đến nơi khách đã chọn |
| **Tiền hợp đồng theo yêu cầu** | Cá nhân có yêu cầu thực hiện bước chuẩn bị cụ thể trước khi ký kết và xử lý có cần cho bước đó không? | Người dùng đề nghị báo giá dịch vụ theo thông số do họ cung cấp |

Việc **doanh nghiệp chủ động gửi quảng cáo cho người chưa yêu cầu** không tự trở thành bước tiền hợp đồng. Cũng không nên suy rằng bất kỳ thông tin nào thu trước lúc ký hợp đồng đều có thể dùng cơ sở tiền hợp đồng; cần xem chính xác **yêu cầu của cá nhân** và **sự cần thiết của dữ liệu cho bước được yêu cầu**.

### 2.2. Mục đích và cơ sở xử lý là hai quyết định khác nhau

**Mục đích** trả lời *“Tại sao xử lý dữ liệu?”*. **Cơ sở xử lý** trả lời *“Điều kiện pháp lý nào cho phép thực hiện hoạt động đó?”*. Một cơ sở xử lý phải được đánh giá **cho hoạt động/mục đích đã xác định**, chứ không gắn vĩnh viễn cho một cá nhân hoặc toàn bộ cơ sở dữ liệu.

Ví dụ, hồ sơ khách hàng có thể được dùng cho:

- Xác nhận và giao đơn: có thể xem xét cơ sở hợp đồng nếu đáp ứng các điều kiện áp dụng.
- Lưu chứng từ theo một nghĩa vụ luật định: có thể liên quan đến **nghĩa vụ pháp lý** thay vì cơ sở hợp đồng, nếu khung pháp luật có cơ sở tương ứng.
- Gửi ưu đãi mới: cần đánh giá mục đích tiếp thị và điều kiện xử lý riêng.
- Điều tra gian lận: cần xác định hoạt động, tính cần thiết và cơ sở xử lý phù hợp; không mặc định mọi xử lý an ninh đều là thực hiện hợp đồng.

Không có nguyên tắc rằng “một khi khách đã ký hợp đồng, mọi dữ liệu của khách đều có cơ sở hợp đồng”.

### 2.3. Hợp đồng dịch vụ với người dùng khác hợp đồng với nhà cung cấp

Một cửa hàng có thể ký hợp đồng với đơn vị vận chuyển, nền tảng SaaS hoặc nhà cung cấp cloud. **Hợp đồng giữa hai tổ chức không tự biến toàn bộ việc xử lý dữ liệu khách hàng thành xử lý cần thiết theo hợp đồng với chủ thể dữ liệu**.

Để xác định cơ sở hợp đồng theo cấu trúc như Điều 6(1)(b) GDPR, cần xem **người có dữ liệu có là một bên của hợp đồng được viện dẫn hay không** (hoặc đã yêu cầu bước tiền hợp đồng trong nhánh tương ứng), đồng thời xem hoạt động xử lý có thực sự cần cho việc thực hiện hay không. Quan hệ với nhà cung cấp còn đòi hỏi xác định vai trò controller/processor, chỉ dẫn xử lý, điều kiện chia sẻ, biện pháp bảo vệ và nghĩa vụ khác.

## 3. Tính cần thiết phải được đánh giá một cách khách quan

### 3.1. “Có ích” không đồng nghĩa “cần thiết”

Một thao tác có thể giúp tăng doanh thu, giảm chi phí hoặc tạo thêm tiện ích nhưng chưa chắc cần để thực hiện hợp đồng đã cam kết. Ví dụ, thu vị trí liên tục của người dùng có thể giúp cửa hàng hiểu hành vi di chuyển; điều đó không chứng minh theo dõi liên tục là cần để giao một đơn hàng.

Tính cần thiết nên dựa trên **bản chất thực sự của dịch vụ/hợp đồng**, mục tiêu cụ thể và các phương án có thể đạt mục tiêu với ít dữ liệu hơn. Việc đơn phương ghi một hoạt động vào điều khoản sử dụng **không tự tạo ra tính cần thiết khách quan**.

### 3.2. Phép thử sáu câu hỏi

Đối với **từng hoạt động xử lý cụ thể**, hãy trả lời:

1. **Hợp đồng và chủ thể:** Hợp đồng nào đang được xem xét? Người liên quan có là một bên của hợp đồng theo điều kiện pháp luật áp dụng không?
2. **Cam kết cốt lõi:** Dịch vụ hoặc kết quả cụ thể nào đã được thỏa thuận? Điều gì người dùng yêu cầu và có thể kỳ vọng một cách hợp lý?
3. **Hoạt động xử lý:** Thu, đọc, đối chiếu, lưu, truyền hay phân tích dữ liệu nào? Cho mục đích gì?
4. **Tính cần thiết:** Nếu không thực hiện xử lý này, tổ chức có thực sự không thể hoàn thành cam kết hoặc bước tiền hợp đồng được yêu cầu không?
5. **Phương án ít dữ liệu hơn:** Có thể dùng dữ liệu tổng hợp, trường ít chi tiết hơn, phương thức thay thế hoặc chỉ xử lý khi tính năng được chọn không?
6. **Điều kiện còn lại:** Dù thỏa phép thử cần thiết, có đáp ứng nghĩa vụ minh bạch, giới hạn mục đích, bảo mật, hạn lưu, quyền của cá nhân và các yêu cầu riêng cho dữ liệu nhạy cảm/chuyển dữ liệu không?

Kết quả có thể là **có cơ sở để tiếp tục xem xét**, **không phù hợp với cơ sở hợp đồng**, hoặc **chưa đủ bằng chứng**. Không nên tự động gán “cần thiết” khi người phụ trách chưa giải thích được câu 4 và 5.

### 3.3. Thử phản chứng: nếu bỏ dữ liệu này thì sao?

Hãy đặt những giả định thực tế:

- Nếu bỏ **ngày sinh** khỏi biểu mẫu mua áo, cửa hàng vẫn giao đúng áo không?
- Nếu không cấp quyền **vị trí liên tục**, ứng dụng có thể cho người dùng nhập điểm đón thủ công hoặc cung cấp điểm đón trong lúc đặt chuyến không?
- Nếu bỏ **mã quảng cáo bền vững**, dịch vụ vẫn đăng nhập và cung cấp nội dung đã mua không?
- Nếu chỉ chuyển **mã tham chiếu đơn** thay vì toàn bộ hồ sơ khách hàng cho đối tác, có vẫn nhận được trạng thái giao hàng không?

Phương án thay thế không phải lúc nào cũng khả thi hoặc tương đương. Cần có bằng chứng nghiệp vụ và kỹ thuật. Nhưng **không kiểm tra phương án ít xâm lấn** thường dẫn đến việc gắn nhãn bắt buộc cho dữ liệu chỉ vì hệ thống hiện tại được thiết kế theo cách đó.

### 3.4. Hợp đồng có nhiều tính năng

Một nền tảng có thể cung cấp tài khoản, kho lưu trữ, gợi ý nội dung và bản tin. Không phải mọi tính năng đều cần cùng dữ liệu. Cần phân biệt **dịch vụ cốt lõi mà người dùng thực sự giao kết** với các chức năng độc lập, bổ sung hoặc được bật tùy chọn.

Nếu người dùng không chọn một tính năng phụ, tổ chức nên đánh giá liệu có thể **không thu và không xử lý** những trường chỉ phục vụ tính năng đó. Việc gộp các tính năng vào một điều khoản dài không tự chứng minh sự cần thiết của một hoạt động theo cơ sở hợp đồng.

## 4. Khi thực hiện hợp đồng thực sự cần dữ liệu cá nhân

### 4.1. Giao dịch mua sản phẩm vật lý

Khách đặt mua một sản phẩm và chọn **giao tận nơi**. Để hoàn thành giao dịch, hệ thống có thể cần:

- Mã đơn, mặt hàng, số lượng và trạng thái thanh toán cần thiết.
- Tên hoặc thông tin nhận hàng phù hợp với phương thức giao.
- Địa chỉ giao và một kênh liên hệ khi quy trình giao cần thiết.
- Những trạng thái vận chuyển để khách và cửa hàng theo dõi hoàn tất đơn.

Tuy nhiên, **không phải mọi trường luôn bắt buộc**. Nếu khách chọn nhận tại cửa hàng, địa chỉ giao có thể không cần. Nếu có phương thức liên hệ thay thế an toàn và khả thi, không nhất thiết mọi người phải cung cấp cả email lẫn số điện thoại. Cần đánh giá theo sản phẩm, địa điểm và cách thực hiện giao dịch thực tế.

### 4.2. Dịch vụ tài khoản và quyền truy cập

Đối với một dịch vụ yêu cầu tài khoản, xử lý thông tin đăng nhập và trạng thái phiên có thể cần để thực hiện chức năng đăng nhập/quản lý truy cập. Nhưng điều này không tự biện minh cho việc thu:

- Ngày sinh đầy đủ chỉ để phân nhóm tiếp thị.
- Quyền truy cập danh bạ hoặc ảnh cá nhân không liên quan tính năng.
- Dấu vết duyệt web liên tục để xây hồ sơ quảng cáo.
- Định danh thiết bị bền vững vượt mức cần cho mục đích đăng nhập.

Nhiều hệ thống có thể giảm thu thập qua tên hiển thị, phương thức xác thực phù hợp và quyền truy cập theo yêu cầu thay vì đòi hỏi hồ sơ cá nhân toàn diện ngay lúc đăng ký.

### 4.3. Dịch vụ nội dung số

Một người mua quyền truy cập khóa học hoặc nội dung số. Dữ liệu cần thiết có thể liên quan đến việc xác thực quyền truy cập, lưu tiến độ khi tính năng đó thuộc dịch vụ được cam kết và thực hiện giao dịch. **Lập hồ sơ quảng cáo theo mọi thao tác xem nội dung** lại cần xem xét riêng; không mặc định đây là điều kiện cần để cấp quyền truy cập nội dung đã mua.

Với những dịch vụ có chức năng cá nhân hóa là thành phần thật sự của dịch vụ, việc đánh giá cần cụ thể hơn: **cá nhân hóa ở mức nào, trường nào thật sự cần và có phương án ít xâm lấn hơn không**. Không thể kết luận chỉ dựa trên nhãn “dịch vụ cá nhân hóa”.

## 5. Nhánh tiền hợp đồng theo yêu cầu của cá nhân

Trong khung có cơ chế như GDPR Điều 6(1)(b), một số hoạt động có thể cần thiết **trước khi hợp đồng được ký**, nếu được thực hiện **theo yêu cầu của chính người liên quan**.

### 5.1. Ví dụ phù hợp để phân tích

- Cá nhân yêu cầu báo giá theo các thông số họ cung cấp.
- Người dùng yêu cầu kiểm tra điều kiện kỹ thuật để biết dịch vụ có thể lắp đặt tại địa điểm họ chọn không.
- Khách yêu cầu tổ chức chuẩn bị một phương án cung cấp dịch vụ cụ thể trước khi quyết định ký.

Trong mỗi ví dụ, phải tiếp tục kiểm tra **những trường nào thực sự cần cho bước được yêu cầu**. Nếu chỉ cần mã bưu chính để báo giá, yêu cầu địa chỉ chi tiết, ngày sinh và lịch sử mua sắm có thể không tương xứng.

### 5.2. Những hoạt động không tự thành tiền hợp đồng

- Tổ chức tự mua một danh sách khách hàng tiềm năng rồi gửi thư mời chào hàng.
- Người dùng chỉ mở trang web, trong khi hệ thống tự lập hồ sơ quảng cáo.
- Doanh nghiệp phân tích hành vi dài hạn để dự đoán ai có thể muốn mua sản phẩm.
- Tổ chức tạo tệp tiếp thị từ những người từng yêu cầu báo giá nhưng đã kết thúc nhu cầu.

Những hoạt động này có thể cần được đánh giá theo **mục đích và cơ sở khác nếu được pháp luật cho phép**; việc người đó *có thể trở thành khách hàng trong tương lai* không tự đáp ứng điều kiện “bước tiền hợp đồng theo yêu cầu”.

### 5.3. Hết giai đoạn báo giá thì dữ liệu đi đâu?

Nếu người đề nghị báo giá không ký hợp đồng, cần xác định dữ liệu còn phục vụ mục đích hợp lệ nào không, thời hạn lưu phù hợp và điều kiện sử dụng tiếp. Không nên tự động chuyển toàn bộ thông tin sang chiến dịch tiếp thị không giới hạn hoặc giữ vô thời hạn chỉ vì đã có một cuộc trao đổi tiền hợp đồng.

## 6. Phân biệt cơ sở hợp đồng với những cơ sở xử lý khác

**Không phải mọi hệ thống pháp luật đều định nghĩa các cơ sở giống nhau.** Bảng dưới sử dụng một số khái niệm thường được thảo luận trong GDPR và các khung tương tự để giúp nhận diện câu hỏi, không phải hướng dẫn chọn cơ sở pháp lý tự động cho mọi quốc gia.

| Cơ sở/điều kiện được xem xét | Câu hỏi nổi bật | Không nên nhầm thành |
| --- | --- | --- |
| **Cần thiết để thực hiện hợp đồng** | Có cần cho hợp đồng với chính chủ thể dữ liệu hoặc bước tiền hợp đồng họ yêu cầu không? | “Đã ghi trong điều khoản”, “khách đã mua hàng” |
| **Sự đồng ý** | Hoạt động có dựa trên sự đồng ý đáp ứng điều kiện pháp luật và có cách rút lại phù hợp không? | Chỉ cần người dùng nhập dữ liệu hoặc đồng ý điều khoản chung |
| **Nghĩa vụ pháp lý** | Có quy định bắt buộc bên chịu trách nhiệm phải xử lý nhóm dữ liệu này không? | Điều khoản hợp đồng do doanh nghiệp tự soạn |
| **Lợi ích hợp pháp** (nếu luật cho phép) | Có lợi ích cụ thể, sự cần thiết và phép cân bằng quyền/lợi ích theo tiêu chí áp dụng không? | Mọi lợi ích thương mại đều đủ điều kiện |
| **Bảo vệ lợi ích sống còn** (nếu luật quy định) | Có hoàn cảnh và điều kiện khẩn cấp phù hợp nhằm bảo vệ lợi ích sống còn không? | Mọi tiện ích liên quan sức khỏe hay an ninh |
| **Nhiệm vụ công/quyền lực công** (nếu luật quy định) | Có nhiệm vụ hoặc thẩm quyền được giao theo điều kiện pháp luật không? | Doanh nghiệp tự gọi hoạt động là “phục vụ cộng đồng” |

### 6.1. Không coi “hợp đồng” là sự đồng ý

**Đồng ý điều khoản dịch vụ** và **sự đồng ý làm cơ sở xử lý dữ liệu cá nhân** không phải lúc nào cũng đồng nhất. Một người có thể giao kết hợp đồng mua hàng nhưng không đồng ý nhận quảng cáo cá nhân hóa nếu đó là mục đích riêng chịu điều kiện về sự đồng ý.

Ngược lại, nếu xử lý thực sự dựa vào cơ sở hợp đồng theo khung pháp luật cho phép, không nên mô tả sai rằng mọi xử lý đều phụ thuộc vào một checkbox đồng ý có thể rút lại bất kỳ lúc nào, trong khi giao dịch đang cần được thực hiện. **Điều kiện chấp thuận, quyền từ chối hoặc rút lại và hệ quả đối với dịch vụ phải được trình bày chính xác theo cơ sở áp dụng.**

### 6.2. “Theo nghĩa vụ hợp đồng” khác “theo nghĩa vụ pháp lý”

Hợp đồng có thể cam kết xuất hóa đơn, trong khi pháp luật có thể độc lập yêu cầu lưu giữ một số chứng từ giao dịch. Cần phân tích **vì sao giữ từng loại dữ liệu**: để hoàn thành giao dịch, để thực hiện nghĩa vụ luật định hay vì mục đích khác. Không gom mọi hoạt động lưu chứng từ vào cơ sở hợp đồng chỉ vì chứng từ phát sinh từ hợp đồng.

### 6.3. Không chọn lại cơ sở một cách cơ hội sau khi đã xử lý

Cơ sở xử lý nên được xác định phù hợp **trước khi** triển khai hoạt động, được phản ánh trong thông báo và hồ sơ quản trị. Không nên chuyển sang nhãn “thực hiện hợp đồng” chỉ để tiếp tục một hoạt động đã dựa trên sự đồng ý mà người dùng vừa rút lại, nếu hoạt động không thực sự đáp ứng tiêu chí hợp đồng.

Khi mục đích, hoàn cảnh hoặc quy định thay đổi, cần đánh giá lại có căn cứ và cập nhật thông tin/kiểm soát theo nghĩa vụ áp dụng, thay vì sửa một ô trong bảng để hợp thức hóa trạng thái kỹ thuật sẵn có.

## 7. Tình huống nào khó hoặc không phù hợp với cơ sở hợp đồng?

| Hoạt động đề xuất | Vì sao cần cảnh giác? | Cách tiếp cận phù hợp |
| --- | --- | --- |
| **Theo dõi hành vi để quảng cáo cá nhân hóa** khi người dùng chỉ mua sản phẩm | Không tự cần để hoàn tất giao dịch | Tách mục đích; đánh giá cơ sở, thông báo, lựa chọn, bên nhận và rủi ro riêng |
| **Bán dữ liệu giao dịch cho đối tác khác** | Thường là mục đích và bên nhận độc lập | Không dùng việc có giao dịch làm lý do tự động; xem phạm vi chia sẻ và điều kiện pháp lý |
| **Thu danh bạ điện thoại khi đăng ký tài khoản học tập** | Có thể không liên quan đến cung cấp nội dung học | Bỏ quyền truy cập không cần; chỉ xem xét nếu người dùng chọn tính năng phù hợp |
| **Đòi vị trí liên tục để giao một đơn đã xác định** | Mức độ theo dõi có thể vượt nhu cầu giao hàng | Xem có thể dùng địa chỉ giao hoặc cập nhật có giới hạn không |
| **Giữ log chi tiết vô thời hạn vì “hợp đồng chưa kết thúc”** | Hạn lưu không tự kéo dài theo tuổi thọ tài khoản | Xác định mục đích log, sự cần thiết, quyền và thời hạn riêng |
| **Huấn luyện mô hình AI bằng toàn bộ hội thoại hỗ trợ** | Mục đích mới, dữ liệu có thể chứa thông tin nhạy cảm | Đánh giá cơ sở, nguồn, biện pháp giảm dữ liệu, bên nhận, tác động và quyền |
| **Chia sẻ hồ sơ cho processor** theo hợp đồng SaaS | Hợp đồng với nhà cung cấp không tự chứng minh dữ liệu thừa là cần cho hợp đồng với khách | Đánh giá đúng dữ liệu cần cho dịch vụ, vai trò, chỉ dẫn và giới hạn xử lý |

Không kết luận rằng các hoạt động ở bảng *luôn bị cấm* theo mọi luật. Điểm cần nhớ là **không được suy ra cơ sở hợp đồng chỉ từ tính tiện lợi, lợi ích kinh doanh hoặc sự hiện diện của một điều khoản**.

## 8. Lập bản đồ mục đích – cơ sở – dữ liệu theo từng hành trình

Ví dụ tham khảo cho nền tảng thương mại điện tử:

| Hoạt động | Mục đích cụ thể | Dữ liệu có thể cần | Cơ sở cần xem xét và lưu ý |
| --- | --- | --- | --- |
| Người dùng tạo tài khoản | Xác thực và quản lý quyền truy cập | Định danh đăng nhập, phương thức xác thực, trạng thái phiên | Có thể xem xét hợp đồng nếu đáp ứng điều kiện về dịch vụ và chủ thể; không tự đòi mọi thông tin hồ sơ |
| Khách đặt giao hàng tận nơi | Tạo và hoàn tất đơn | Mã đơn, mặt hàng, địa chỉ và liên hệ cần thiết | Có thể xem xét cơ sở hợp đồng cho phần thực sự cần giao đơn |
| Khách chọn nhận tại cửa hàng | Chuẩn bị hàng để khách đến nhận | Mã đơn, thông tin nhận hàng phù hợp | Địa chỉ giao tận nhà có thể không cần trong nhánh này |
| Người dùng đề nghị báo giá trước ký | Chuẩn bị báo giá theo yêu cầu | Thông số dịch vụ và cách trả báo giá cần thiết | Có thể xem xét nhánh tiền hợp đồng theo yêu cầu, trong khung có quy định tương ứng |
| Lưu chứng từ theo yêu cầu luật định | Đáp ứng nghĩa vụ chứng từ | Trường chứng từ mà pháp luật yêu cầu | Phải xem nghĩa vụ pháp lý áp dụng, không mặc định là hợp đồng |
| Gửi ưu đãi quảng cáo | Tiếp thị và xây dựng quan hệ với khách | Thông tin liên hệ hoặc tín hiệu phân nhóm được xác định | Là mục đích riêng; không tự đáp ứng cơ sở hợp đồng |
| Đo số lượt hoàn tất thanh toán | Đánh giá hiệu năng luồng mua | Có thể chỉ cần số đếm tổng hợp | Ưu tiên tối thiểu hóa; nếu có xử lý dữ liệu cá nhân, xác định mục đích và cơ sở phù hợp |
| Phát hiện dấu hiệu gian lận | Bảo vệ giao dịch và hệ thống | Tín hiệu cụ thể, giới hạn theo rủi ro | Cần đánh giá cơ sở, sự cần thiết và biện pháp bảo vệ trong khung áp dụng |

Một **tập dữ liệu có thể hỗ trợ nhiều hoạt động**, nhưng không nên gán duy nhất nhãn “cơ sở: hợp đồng” cho toàn bộ bảng khách hàng. Mỗi mục đích và luồng xử lý cần được xác định riêng, kể cả khi cùng dùng email hoặc user ID.

### 8.1. Một bảng dữ liệu, nhiều căn cứ và thời hạn lưu

Giả sử đơn hàng có email, số tiền, địa chỉ, trạng thái giao và ghi chú cho người giao. Sau khi giao hàng xong:

- Một số trường có thể còn phục vụ hỗ trợ giao dịch trong khoảng thời gian phù hợp.
- Một số chứng từ có thể phải được giữ theo nghĩa vụ luật định.
- Ghi chú giao hàng có thể không còn cần cho mục đích giao sau khi hoàn tất.
- Mọi lựa chọn tiếp thị phải được quản lý theo mục đích và điều kiện riêng.

Điều này dẫn đến thiết kế **retention theo loại dữ liệu và mục đích**, thay vì một thời hạn chung vô hạn cho “toàn bộ hồ sơ khách”.

## 9. Gắn hợp đồng với quyền riêng tư tại thời điểm thiết kế

### 9.1. Bắt đầu từ cam kết với người dùng

Trước khi viết biểu mẫu, nhóm sản phẩm nên mô tả:

1. Chức năng hoặc kết quả cốt lõi người dùng được hưởng.
2. Những bước bắt buộc để thực hiện chức năng đó.
3. Dữ liệu cần tại mỗi bước và lý do phải xử lý.
4. Những tính năng phụ hoặc mục đích mới có thể tách rời.
5. Các nhà cung cấp cần tham gia, nhiệm vụ và trường dữ liệu được nhận.
6. Điểm kết thúc mục đích, lịch lưu giữ và cơ chế thực hiện quyền.

Không nên chỉ lấy **tên trường hiện có trong database** làm đầu vào cho quyết định cần thiết; kiến trúc cũ có thể thu nhiều hơn nhu cầu thật.

### 9.2. Sơ đồ quyết định cơ sở hợp đồng

~~~mermaid
flowchart TD
    A[Đề xuất xử lý dữ liệu cá nhân] --> B[Mô tả mục đích cụ thể và dữ liệu]
    B --> C{Có hợp đồng với chính chủ thể hoặc bước tiền hợp đồng họ yêu cầu?}
    C -- Không --> X[Không viện dẫn cơ sở hợp đồng; đánh giá cơ sở khác]
    C -- Có --> D[Đối chiếu cam kết và hành trình thực tế]
    D --> E{Xử lý khách quan cần để thực hiện mục đích đó?}
    E -- Không --> X
    E -- Chưa rõ --> Y[Thu thập bằng chứng hoặc thiết kế ít xâm lấn hơn]
    E -- Có --> F[Giới hạn trường, độ chi tiết, thời điểm và người nhận]
    F --> G[Kiểm tra minh bạch, luật áp dụng, dữ liệu đặc biệt và quyền]
    G --> H{Các điều kiện liên quan đã được đáp ứng?}
    H -- Không --> Z[Dừng hoặc điều chỉnh hoạt động]
    H -- Có --> I[Ghi hồ sơ, phê duyệt, triển khai và kiểm thử]
    I --> J[Rà soát khi thay mục đích, dịch vụ hoặc bên nhận]
~~~

Sơ đồ là **công cụ sàng lọc** chứ không phải phán quyết pháp lý tự động. Một hoạt động có thể thuộc trường hợp ngoại lệ hoặc chịu nghĩa vụ bổ sung theo luật, quy định ngành và loại dữ liệu.

### 9.3. Privacy by Design cho cơ sở hợp đồng

Một số lựa chọn thiết kế thường hữu ích:

- **Hỏi đúng lúc:** Chỉ yêu cầu địa chỉ khi khách chọn giao tận nhà, không bắt điền ngay lúc tạo tài khoản.
- **Giảm độ chi tiết:** Nếu báo giá chỉ cần khu vực hoặc mã bưu chính, không thu địa chỉ chính xác.
- **Đưa quyền lựa chọn phù hợp:** Cho người dùng chọn nhánh nhận tại cửa hàng, liên lạc qua kênh khác hoặc bỏ qua dữ liệu phụ nếu khả thi.
- **Không trộn mục đích:** Tách dữ liệu giao dịch với luồng marketing và phân tích hành vi theo điều kiện xử lý tương ứng.
- **Thiết kế ít chia sẻ:** Gửi cho processor/đối tác đúng trường cần thiết, không gửi nguyên hồ sơ.
- **Quản lý thời hạn:** Dữ liệu phục vụ giao hàng, log và chứng từ có quy tắc lưu/xóa khác nhau.
- **Có bằng chứng:** Ma trận mục đích và kết quả kiểm thử chứng minh hệ thống thực sự thực hiện những gì đã mô tả.

## 10. Minh bạch không biến mất khi dùng cơ sở hợp đồng

**Không phải xin sự đồng ý cho mọi xử lý** không đồng nghĩa **không phải thông báo**. Người liên quan vẫn cần được cung cấp thông tin theo nghĩa vụ pháp luật áp dụng, chẳng hạn:

- Bên chịu trách nhiệm cho hoạt động xử lý và kênh liên hệ.
- Mục đích cụ thể và cơ sở xử lý tương ứng.
- Những nhóm dữ liệu được thu, nguồn và bên nhận liên quan khi cần.
- Thời hạn lưu hoặc tiêu chí xác định thời hạn.
- Những quyền, giới hạn và cách thực hiện quyền.
- Hệ quả thực tế nếu không cung cấp trường cần cho một dịch vụ theo yêu cầu thông tin áp dụng.
- Những thông tin bổ sung về chuyển dữ liệu, xử lý tự động hoặc nhóm dữ liệu đặc biệt khi pháp luật yêu cầu.

### 10.1. Ví dụ thông báo theo ngữ cảnh

Thay vì chỉ ghi “Chúng tôi dùng dữ liệu của bạn để vận hành dịch vụ”, giao diện checkout có thể giải thích:

> **Địa chỉ giao hàng:** Chỉ yêu cầu khi bạn chọn giao tận nơi. Chúng tôi sử dụng địa chỉ để gửi đơn và chia sẻ những trường cần thiết với đơn vị vận chuyển. Thời hạn giữ và các quyền liên quan được mô tả trong thông báo quyền riêng tư.

Câu chữ phải được đối chiếu với hành vi thực tế: nếu địa chỉ còn được sử dụng cho phân tích khu vực hoặc quảng cáo, cần xác định và thông tin về những mục đích khác theo điều kiện áp dụng, chứ không để một câu “chỉ dùng để giao hàng” sai thực tế.

### 10.2. Điều khoản bắt buộc và thông báo quyền riêng tư

Hợp đồng dịch vụ định nghĩa các cam kết thương mại và quyền/nghĩa vụ của các bên. Thông báo quyền riêng tư giải thích hoạt động xử lý dữ liệu. Hai tài liệu có liên quan nhưng **không thay thế nhau**.

Đưa câu “bằng việc dùng dịch vụ, bạn đồng ý mọi hình thức xử lý” vào hợp đồng không tự chứng minh cơ sở xử lý phù hợp cho các hoạt động độc lập, nhất là khi hoạt động đó không cần thiết để thực hiện dịch vụ mà người dùng yêu cầu.

## 11. Chia sẻ cho processor, đối tác và nhà cung cấp

### 11.1. Giao việc kỹ thuật không làm mục đích biến đổi

Một cửa hàng có thể thuê đơn vị vận chuyển, nhà cung cấp thanh toán, cloud hoặc hệ thống hỗ trợ khách hàng. Khi đánh giá từng luồng, cần phân biệt:

- **Bên kiểm soát (controller):** Chủ thể quyết định mục đích và phương tiện thiết yếu trong hoạt động cụ thể, theo định nghĩa pháp luật liên quan.
- **Bên xử lý (processor):** Chủ thể xử lý thay mặt và theo chỉ dẫn phù hợp, khi quan hệ này thực sự tồn tại.
- **Bên nhận có mục đích độc lập:** Có thể cần đánh giá tư cách controller và điều kiện chia sẻ/tiếp tục xử lý riêng.

Sử dụng bên ngoài không tự làm cho việc gửi **tất cả trường dữ liệu** trở nên cần thiết. Một đối tác vận chuyển cần giao đơn không nhất thiết được nhận ngày sinh, điểm thưởng, lịch sử xem sản phẩm hoặc thông tin đăng nhập của khách.

### 11.2. Các câu hỏi trước khi chuyển dữ liệu

| Câu hỏi | Bằng chứng nên có |
| --- | --- |
| Bên nhận giúp thực hiện cam kết nào với cá nhân? | Mục đích rõ ràng, chức năng cần nhà cung cấp |
| Các trường nào cần và trường nào có thể bỏ? | Data contract và quyết định tối thiểu hóa |
| Bên nhận xử lý theo chỉ dẫn hay có mục đích độc lập? | Phân tích vai trò thực tế và thỏa thuận liên quan |
| Dữ liệu được lưu/truy cập ở đâu? | Bản đồ hệ thống, khu vực xử lý, nhà thầu phụ nếu có |
| Bên nhận có được dùng cho quảng cáo, huấn luyện mô hình hoặc phân tích chung không? | Giới hạn mục đích, cấu hình, điều khoản và kiểm thử |
| Có bảo mật, phân quyền, thời hạn lưu và xóa phù hợp không? | Đánh giá nhà cung cấp, biện pháp kỹ thuật, quy trình kết thúc |
| Có phối hợp thực hiện yêu cầu của chủ thể dữ liệu không? | Đầu mối, API/quy trình tra cứu, xóa, xuất và xác nhận |

Trong trường hợp luồng chuyển dữ liệu qua biên giới hoặc dữ liệu nhạy cảm, có thể cần đánh giá pháp lý bổ sung theo luật áp dụng. Không mặc định một hợp đồng với processor đã giải quyết hết nghĩa vụ.

## 12. Lưu giữ, xóa và kết thúc hợp đồng

### 12.1. Khi dịch vụ hoàn tất

Việc thực hiện hợp đồng có thời điểm và phạm vi cụ thể. Khi một đơn hàng đã hoàn tất, cần xem từng loại dữ liệu:

- Có còn cần để giải quyết vấn đề phát sinh trong thời gian phù hợp không?
- Có phải giữ một phần chứng từ theo nghĩa vụ pháp lý độc lập không?
- Dữ liệu ghi chú giao hàng, token phiên hoặc dữ liệu tạm có còn cần không?
- Nhà cung cấp có bản sao và cơ chế xử lý phù hợp không?

**Cơ sở hợp đồng không phải giấy phép lưu mọi dữ liệu mãi mãi.** Thời gian lưu cần được xác định theo mục đích còn hiệu lực, nghĩa vụ áp dụng và mức dữ liệu thực sự cần.

### 12.2. Khi hợp đồng bị hủy hoặc chấm dứt trước hạn

Nếu khách hủy đơn trước khi giao, xử lý địa chỉ giao trong một số luồng có thể không còn cần. Nhưng có thể còn những xử lý liên quan hoàn tiền, xử lý tranh chấp hoặc nghĩa vụ chứng từ. Mỗi hoạt động cần được đánh giá theo mục đích/cơ sở phù hợp; không tự áp dụng một kết luận “hủy là xóa mọi thứ” hoặc “hủy vẫn giữ mọi thứ”.

Nếu người dùng xóa tài khoản, cần có quy trình phân biệt hồ sơ cần xóa, hồ sơ phải giữ theo điều kiện áp dụng, dữ liệu ở nhà cung cấp và những hệ thống có nguy cơ phục hồi lại dữ liệu cũ qua hàng đợi hoặc bản sao lưu.

### 12.3. Một bản ghi có nhiều mục đích lưu giữ

Có thể cần tách:

| Loại dữ liệu | Mục đích có thể liên quan | Quy tắc thiết kế |
| --- | --- | --- |
| Địa chỉ cho đơn đang giao | Thực hiện giao hàng | Hạn chế truy cập, chỉ chuyển cho bên cần, xác định điểm kết thúc |
| Dữ liệu thanh toán cần cho giao dịch | Thanh toán/đối soát theo quan hệ thực tế | Giữ đúng trường cần, không chứa bí mật thanh toán thô khi không cần |
| Chứng từ có nghĩa vụ lưu theo luật | Nghĩa vụ pháp lý độc lập | Có lịch lưu và giới hạn sử dụng phù hợp |
| Dữ liệu phân tích hành vi | Mục đích đo lường/phân tích riêng | Giảm dữ liệu và xem xét cơ sở khác nếu không cần cho hợp đồng |
| Log truy cập | Vận hành và an ninh | Hạn lưu riêng, phân quyền, không ghi token và payload nhạy cảm |

Thiết kế nên hỗ trợ **hạn lưu theo mục đích**, tránh gắn một cờ \`contract_active=true\` để giữ toàn bộ dữ liệu liên quan một người không giới hạn.

## 13. Quyền của chủ thể dữ liệu khi xử lý dựa trên hợp đồng

Các quyền cụ thể phụ thuộc vào luật áp dụng, cơ sở xử lý và ngoại lệ. Tùy hệ thống pháp luật, chúng có thể bao gồm được thông tin, truy cập, đính chính, xóa, hạn chế xử lý, phản đối trong những điều kiện phù hợp, khả năng chuyển dữ liệu, rút lại sự đồng ý đối với xử lý dựa vào sự đồng ý, và các quyền khác.

### 13.1. Quyền rút lại sự đồng ý không đồng nghĩa quyền hủy mọi xử lý hợp đồng

Nếu một hoạt động thật sự dựa vào cơ sở hợp đồng trong khung pháp luật tương ứng, không nên giải thích rằng người dùng có thể **rút lại sự đồng ý của hoạt động đó** như thể nó được đặt trên sự đồng ý. Nhưng điều đó không làm mất các quyền khác mà pháp luật có thể trao cho họ.

Ngược lại, nếu khách có lựa chọn tham gia quảng cáo dựa vào sự đồng ý hợp lệ, việc rút lựa chọn quảng cáo không nên tự ngăn hoàn tất đơn đang được xử lý trên cơ sở khác, trừ trường hợp pháp luật hoặc thiết kế dịch vụ có điều kiện phù hợp được xác định rõ.

### 13.2. Xóa dữ liệu không phải lúc nào cũng tuyệt đối

Khi nhận yêu cầu xóa, controller cần:

1. Xác minh người yêu cầu ở mức phù hợp, không thu thêm giấy tờ quá mức cần thiết.
2. Xác định những mục đích và cơ sở đang áp dụng đối với các tập dữ liệu liên quan.
3. Xem quyền xóa và những ngoại lệ/nghĩa vụ lưu giữ có áp dụng không.
4. Xử lý dữ liệu chính, bản sao, dữ liệu dẫn xuất và nhà cung cấp theo nghĩa vụ.
5. Phản hồi đúng phạm vi đã thực hiện, lý do giữ lại nếu phù hợp và cách tiếp tục yêu cầu.

Một yêu cầu xóa không tự xóa được nghĩa vụ lưu chứng từ hợp lệ, và nghĩa vụ giữ chứng từ cũng **không cho phép sử dụng chứng từ ấy cho mọi mục đích khác**.

### 13.3. Thiết kế để hỗ trợ yêu cầu

Nên lưu metadata đủ để biết dữ liệu nào đang phục vụ mục đích nào, hệ thống/bên nhận nào giữ bản sao, thời hạn bao lâu và ai chịu trách nhiệm. Nhưng hồ sơ xử lý yêu cầu quyền của cá nhân cũng cần giới hạn truy cập, nội dung và thời hạn lưu.

## 14. Mẫu quản trị và ví dụ kỹ thuật

### 14.1. YAML: ghi hồ sơ hoạt động xử lý

Mẫu dưới minh họa cách lưu bằng chứng phân tích mục đích hợp đồng, **không phải mẫu pháp lý bắt buộc**:

~~~yaml
activity_id: "order-home-delivery"
service: "Bán hàng và giao tận nơi"
purpose: "Giao đơn đã được khách đặt"
proposed_legal_basis: "contract_necessity"
basis_assessment:
  contract_with_data_subject: "Cần kiểm chứng theo quan hệ thực tế"
  specific_commitment: "Giao đơn đến địa chỉ khách chọn"
  objective_necessity: "Thông tin địa chỉ cần khi chọn giao tận nơi"
  less_intrusive_alternatives:
    - "Không thu địa chỉ khi khách chọn nhận tại cửa hàng"
    - "Không thu vị trí liên tục"
data_fields:
  required_if_home_delivery:
    - "recipientName"
    - "deliveryAddress"
  conditional_or_contextual:
    - "contactChannel"
  not_required_for_this_purpose:
    - "birthDate"
    - "advertisingId"
    - "browsingHistory"
recipients:
  - "Đối tác vận chuyển, giới hạn theo trường cần thiết"
retention: "Theo lịch lưu giữ và nghĩa vụ được phê duyệt"
data_subject_rights: "Quy trình hỗ trợ khách hàng"
owner: "Nhóm vận hành đơn hàng"
review_triggers:
  - "Thay mô hình giao nhận"
  - "Thêm trường hoặc bên nhận"
  - "Thay mục đích hoặc thời hạn lưu"
  - "Chấm dứt dịch vụ hoặc có yêu cầu quyền dữ liệu"
~~~

Điểm quan trọng là **bằng chứng về tính cần thiết**, phương án thay thế, trách nhiệm và thời hạn; riêng giá trị chuỗi \`contract_necessity\` không chứng minh xử lý đã phù hợp luật.

### 14.2. TypeScript: chỉ nhận trường cần cho từng nhánh giao hàng

Giả sử hệ thống có hai phương thức: **giao tận nhà** và **nhận tại cửa hàng**. Việc gửi địa chỉ là cần có điều kiện, không phải bắt buộc với mọi đơn.

~~~ts
type Fulfillment = "delivery" | "pickup";
type RequestInput = {
  fulfillment: Fulfillment;
  recipientName?: string;
  deliveryAddress?: string;
  contactChannel?: string;
};

const allowedKeys = new Set([
  "fulfillment",
  "recipientName",
  "deliveryAddress",
  "contactChannel"
]);

function requiredText(value: unknown, max: number): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return normalized.length > 0 && normalized.length <= max
    ? normalized
    : null;
}

function optionalText(value: unknown, max: number):
  string | undefined | null {
  if (value === undefined || value === null || value === "") {
    return undefined;
  }
  return requiredText(value, max);
}

function parseFulfillment(input: unknown): RequestInput | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return null;
  }
  const raw = input as Record<string, unknown>;
  if (Object.keys(raw).some(k => !allowedKeys.has(k))) return null;
  if (raw.fulfillment !== "delivery" && raw.fulfillment !== "pickup") {
    return null;
  }

  const contactChannel = optionalText(raw.contactChannel, 120);
  if (contactChannel === null) return null;

  if (raw.fulfillment === "pickup") {
    // Địa chỉ giao không thuộc nhánh nhận tại cửa hàng.
    if (raw.deliveryAddress !== undefined ||
        raw.recipientName !== undefined) return null;
    return {
      fulfillment: "pickup",
      ...(contactChannel ? { contactChannel } : {})
    };
  }

  const recipientName = requiredText(raw.recipientName, 120);
  const deliveryAddress = requiredText(raw.deliveryAddress, 500);
  if (!recipientName || !deliveryAddress) return null;
  return {
    fulfillment: "delivery",
    recipientName,
    deliveryAddress,
    ...(contactChannel ? { contactChannel } : {})
  };
}

// Đây chỉ là kiểm tra dữ liệu và phạm vi trường.
// Endpoint thật còn cần xác thực người gọi, phân quyền đơn,
// chống lạm dụng, giới hạn request, lưu/xóa phù hợp
// và kiểm soát dữ liệu trong log, queue, SDK và đối tác.
~~~

Đoạn mã **không tự xác định cơ sở pháp lý** và không đại diện cho một quy trình giao hàng hoàn chỉnh. Nó minh họa cách một quyết định về tính cần thiết phải được thực thi ở server, kể cả khi client tự ý gửi trường ngoài giao diện.

### 14.3. Kiểm thử để chứng minh thiết kế

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Khách chọn giao tận nhà và gửi đúng thông tin cần thiết | Request hợp lệ; chỉ lưu/chia sẻ những trường đã phê duyệt |
| Khách chọn nhận tại cửa hàng, không gửi địa chỉ | Hoàn thành quy trình nếu các điều kiện khác hợp lệ |
| Client gửi ngày sinh hoặc advertising ID vào API đơn | Không tự động nhận/lưu trường ngoài hợp đồng dữ liệu |
| Khách không tham gia chương trình quảng cáo | Vẫn thực hiện đơn hàng; không kích hoạt luồng marketing tùy chọn |
| Đơn bị hủy | Kiểm tra từng dữ liệu và mục đích cần tiếp tục/không cần tiếp tục |
| Đối tác vận chuyển nhận payload | Không chứa lịch sử mua, dữ liệu quảng cáo hoặc bí mật xác thực |
| Hệ thống gặp lỗi xác thực đầu vào | Log không ghi toàn bộ địa chỉ, token và dữ liệu cá nhân thô |
| Người dùng gửi yêu cầu quyền dữ liệu | Tìm được bản sao, đối tác và căn cứ lưu của từng loại dữ liệu liên quan |

Khi kiểm tra, dùng dữ liệu giả lập và xem **payload thực tế** của API, SDK, log, hàng đợi, webhook và bên nhận; một màn hình không hiển thị trường không chứng minh trường đã biến mất khỏi hệ thống.

## 15. Thay đổi dịch vụ, mục đích hoặc hợp đồng

### 15.1. Khi thêm một tính năng mới

Ví dụ một nền tảng học tập ban đầu chỉ cung cấp khóa học và theo dõi tiến độ. Sau đó tổ chức muốn:

- Gửi gợi ý nội dung cá nhân hóa bằng lịch sử xem bài.
- Tạo hồ sơ năng lực để giới thiệu cho nhà tuyển dụng.
- Cho bên thứ ba dùng dữ liệu học tập để huấn luyện sản phẩm AI.

Đây là các quyết định cần phân tích **mục đích, trường dữ liệu, người nhận, quyền và cơ sở xử lý** riêng. Không thể suy từ việc người học có hợp đồng sử dụng khóa học rằng mọi tính năng mới đều cần để thực hiện hợp đồng cũ.

### 15.2. Khi sửa điều khoản sử dụng

Một công ty có thể sửa hợp đồng, nhưng việc thêm câu “được dùng dữ liệu để phục vụ mọi phân tích và quảng cáo” không làm mất yêu cầu **tính cần thiết khách quan** nếu đang viện dẫn cơ sở hợp đồng theo khung tương ứng.

Cần xem thay đổi có thực sự làm biến đổi chức năng/cam kết hay chỉ nhằm đưa một hoạt động độc lập vào văn bản. Nếu là mục đích mới, phải xác định cơ sở, thông báo, quyền và điều kiện xử lý phù hợp trước khi triển khai.

### 15.3. Khi người dùng chọn nhánh dịch vụ khác

Một trường dữ liệu có thể cần cho **giao tận nơi** nhưng không cần cho **nhận tại cửa hàng**. Nếu người dùng chuyển nhánh, ứng dụng nên dừng đòi hỏi hoặc truyền dữ liệu không còn cần, đồng thời xử lý thông tin đã nhập tạm theo thiết kế phù hợp.

Tính cần thiết là quan hệ giữa **mục đích cụ thể và hoạt động xử lý**, không phải nhãn vĩnh viễn gắn với một trường trong toàn ứng dụng.

## 16. Rủi ro quyền riêng tư và đánh giá tác động

Kể cả khi có cơ sở xử lý phù hợp, tổ chức vẫn phải đánh giá những rủi ro phát sinh từ thiết kế và vận hành:

- **Thu quá mức:** Hỏi dữ liệu nhạy cảm hoặc định danh dài hạn không cần cho nhiệm vụ hợp đồng.
- **Liên kết ngoài kỳ vọng:** Ghép lịch sử của nhiều dịch vụ để lập hồ sơ.
- **Chia sẻ ngoài mục đích:** Gửi thông tin giao dịch cho đối tác tiếp thị hoặc nhà cung cấp dùng vào mục đích riêng.
- **Suy luận nhạy cảm:** Kết hợp dữ liệu hợp đồng để đoán sức khỏe, tài chính hoặc hành vi riêng tư.
- **Lưu giữ quá lâu:** Để dữ liệu trong log, cache, bản sao và kho phân tích sau khi mục đích kết thúc.
- **Thiếu khả năng thực hiện quyền:** Không tìm được dữ liệu đã chuyển hoặc không tách được các cơ sở xử lý.
- **Quyết định sai do dữ liệu:** Dùng thông tin kém chính xác để tự động từ chối dịch vụ hoặc áp điều kiện bất lợi.

**Privacy Impact Assessment (PIA)** hoặc, trong những khuôn khổ tương ứng, **Data Protection Impact Assessment (DPIA)** có thể cần xem xét đối với hoạt động rủi ro cao như xử lý thông tin nhạy cảm, theo dõi diện rộng, liên kết dữ liệu hoặc quyết định tự động có tác động đáng kể. Điều kiện bắt buộc, nội dung và thủ tục thay đổi theo luật áp dụng.

Một hồ sơ đánh giá hữu ích cần ghi: mục đích và cơ sở xử lý dự kiến; mô tả hợp đồng và tiêu chí cần thiết; dữ liệu, nguồn, người liên quan, bên nhận; phương án ít xâm lấn; rủi ro và giảm thiểu; rủi ro còn lại; chủ sở hữu; quyết định phê duyệt và thời điểm rà soát.

## 17. Năm tình huống thực hành

### Tình huống A — Mua hàng trực tuyến, giao tận nhà và quảng cáo

Một cửa hàng ghi trong điều khoản mua hàng rằng khách phải cung cấp địa chỉ, số điện thoại, ngày sinh và đồng ý theo dõi hành vi để “đảm bảo trải nghiệm mua sắm”. Nếu khách không chọn quảng cáo cá nhân hóa, hệ thống không cho thanh toán.

**Phân tích:** Địa chỉ và thông tin liên hệ phù hợp có thể cần cho phương thức giao đã chọn. Ngày sinh và theo dõi hành vi nhằm quảng cáo không tự cần để giao áo. Việc đưa các trường vào điều khoản không chứng minh được tính cần thiết.

**Hướng xử lý:** Tách quy trình giao dịch và mục đích tiếp thị; xác định những trường bắt buộc thực tế; cân nhắc các lựa chọn nhận hàng khác; đánh giá điều kiện xử lý, thông báo và lựa chọn tiếp thị theo luật áp dụng; kiểm thử để không kích hoạt SDK quảng cáo ngoài phạm vi đã xác định.

**Bài học:** Cơ sở hợp đồng không phải cách biến hoạt động quảng cáo thành điều kiện kỹ thuật của thanh toán.

### Tình huống B — Báo giá theo yêu cầu trước khi ký

Một cá nhân yêu cầu báo giá lắp đặt dịch vụ tại khu vực mình ở. Công ty muốn thu số giấy tờ, ngày sinh, số người trong gia đình và vị trí chính xác để tạo hồ sơ khách tiềm năng lâu dài.

**Phân tích:** Nhánh tiền hợp đồng trong khung phù hợp chỉ bao quát bước **được cá nhân yêu cầu** và dữ liệu **cần cho bước đó**. Nếu báo giá sơ bộ chỉ phụ thuộc khu vực và thông số dịch vụ, các dữ liệu khác có thể không cần.

**Hướng xử lý:** Phân tích thông số để lập báo giá; chỉ hỏi mức địa chỉ cần thiết cho kiểm tra kỹ thuật; giới hạn thời hạn giữ hồ sơ báo giá chưa chốt; không tự đưa vào chiến dịch marketing; xem xét riêng bước xác minh nếu và khi thật sự cần.

**Bài học:** Trước khi giao kết hợp đồng, tính cần thiết càng cần gắn với **yêu cầu cụ thể của người liên quan**.

### Tình huống C — Ứng dụng giao đồ ăn đòi quyền vị trí liên tục

Ứng dụng giao đồ ăn bắt người dùng cấp quyền vị trí ở chế độ nền mọi lúc, kể cả sau khi đơn hoàn tất. Nhóm kỹ thuật giải thích rằng việc này “cần để giao hàng”.

**Phân tích:** Giao một đơn có thể cần biết địa chỉ hoặc điểm nhận. Việc liên tục theo dõi sau khi giao là một hoạt động khác về thời gian và mức độ xâm lấn. Cần chứng minh vì sao phương án nhập địa chỉ thủ công hoặc cấp quyền theo phiên không đủ, nếu thật sự tồn tại yêu cầu đặc biệt.

**Hướng xử lý:** Thiết kế quyền vị trí gắn với tính năng và thời điểm cần; cho nhập thủ công nếu khả thi; tắt thu khi không cần; kiểm tra SDK và retention. Đánh giá riêng những mục đích phân tích hành vi hoặc quảng cáo dựa trên vị trí.

**Bài học:** Một trường dữ liệu có thể cần **trong một khoảng thời gian rất hẹp** nhưng không cần theo dõi không giới hạn.

### Tình huống D — Nhà cung cấp SaaS muốn dùng dữ liệu cho AI

Một cửa hàng dùng SaaS để xử lý thông tin đơn. Nhà cung cấp đề nghị dùng lịch sử mua, tin nhắn hỗ trợ và thông tin khách hàng để huấn luyện mô hình chung cho nhiều khách hàng, rồi viện dẫn hợp đồng SaaS đã ký với cửa hàng.

**Phân tích:** Hợp đồng giữa SaaS và cửa hàng không tự xác lập cơ sở hợp đồng với từng cá nhân. Huấn luyện mô hình chung có thể là mục đích độc lập với việc xử lý đơn theo chỉ dẫn; cần đánh giá vai trò, dữ liệu, căn cứ, minh bạch, quyền, chia sẻ và rủi ro.

**Hướng xử lý:** Rà soát điều khoản và hành vi sử dụng dữ liệu; không cho phép tự động dùng lại chỉ vì dịch vụ có quyền truy cập kỹ thuật; cân nhắc phương án dữ liệu tổng hợp/giả lập, giới hạn bên nhận và thực hiện đánh giá tác động khi phù hợp.

**Bài học:** Hợp đồng với processor không phải giấy phép xử lý dữ liệu cá nhân cho mục đích riêng của nhà cung cấp.

### Tình huống E — Hủy hợp đồng và yêu cầu xóa

Khách hủy dịch vụ và yêu cầu xóa thông tin. Nhóm kỹ thuật muốn xóa mọi bản ghi ngay lập tức; bộ phận kế toán muốn giữ toàn bộ hồ sơ và lịch sử hành vi vì “trước đây có hợp đồng”.

**Phân tích:** Hai cách cực đoan đều cần xem lại. Có thể còn hồ sơ liên quan hoàn tiền, tranh chấp hoặc nghĩa vụ luật định; nhưng điều đó không tự biện minh giữ các dấu vết không còn cần. Quyền xóa và những ngoại lệ phải được xem xét theo luật áp dụng.

**Hướng xử lý:** Phân loại theo mục đích/cơ sở và thời hạn lưu; xử lý phần không còn cần hoặc thuộc yêu cầu xóa hợp lệ; giới hạn sử dụng dữ liệu phải giữ; phối hợp nhà cung cấp và bản sao; phản hồi phạm vi xử lý thực tế cho cá nhân.

**Bài học:** Khi hợp đồng chấm dứt, tổ chức cần rà soát **từng hoạt động và nghĩa vụ**, không giữ hoặc xóa mù quáng toàn bộ hồ sơ.

## 18. Bảng kiểm dành cho sản phẩm, pháp lý, kỹ thuật và vận hành

| Câu hỏi cần xác minh | Bằng chứng mong đợi |
| --- | --- |
| Đã xác định đúng **hợp đồng và cá nhân** liên quan chưa? | Bản mô tả quan hệ, hành trình và chủ thể dữ liệu |
| Mục đích có cụ thể và gắn với cam kết thực tế không? | Danh mục mục đích, bản mô tả chức năng và hợp đồng |
| Nếu là tiền hợp đồng, cá nhân có **yêu cầu bước đó** không? | Luồng yêu cầu và phạm vi dữ liệu cần cho việc phản hồi |
| Có phân tích **tính cần thiết khách quan** chưa? | Kết quả phép thử, phương án ít xâm lấn hơn |
| Có tách các mục đích quảng cáo, analytics, AI, nghĩa vụ luật định không? | Ma trận mục đích – cơ sở và biên bản rà soát |
| Đã chọn cơ sở xử lý theo luật áp dụng **trước khi xử lý** chưa? | Hồ sơ đánh giá và người chịu trách nhiệm |
| Những trường bắt buộc có cần với **từng nhánh dịch vụ** không? | Ma trận trường, API schema và kiểm thử UI/server |
| Thông báo có phản ánh đúng dữ liệu, mục đích và bên nhận không? | Nội dung thông báo và kết quả kiểm tra lưu lượng |
| Có dùng SDK, log hoặc công cụ khác thu nhiều hơn mức cần không? | Kiểm thử request thực tế, telemetry và nhật ký |
| Dữ liệu gửi cho processor/đối tác có được giới hạn đúng mục đích không? | Hợp đồng, data contract và quyền truy cập |
| Có hạn lưu/xóa riêng cho giao hàng, chứng từ, log và phân tích không? | Retention schedule và kết quả kiểm thử xóa |
| Có hỗ trợ quyền của chủ thể dữ liệu theo từng mục đích/cơ sở không? | Quy trình yêu cầu, tra cứu bản sao và bằng chứng |
| Có kiểm tra lại khi thay điều khoản, tính năng, đối tác không? | Phiếu thay đổi và phê duyệt |
| Hoạt động có rủi ro cao cần PIA/DPIA hay đánh giá chuyên môn không? | Hồ sơ sàng lọc rủi ro và kết luận có căn cứ |
| Ai chịu trách nhiệm duy trì hồ sơ cơ sở xử lý? | Owner, lịch rà soát và quy trình quản trị |

## 19. Những nhầm lẫn thường gặp

**“Có hợp đồng thì muốn xử lý dữ liệu gì cũng được.”** Sai. Cần đánh giá hoạt động cụ thể có thực sự cần cho việc thực hiện hợp đồng và đáp ứng các điều kiện khác không.

**“Thêm một điều khoản vào hợp đồng sẽ biến quảng cáo thành cần thiết.”** Không. Việc mô tả một hoạt động trong điều khoản không thay thế phép thử khách quan về sự cần thiết.

**“Mọi dữ liệu thu lúc đăng ký đều có cơ sở hợp đồng.”** Không. Cần xem những trường nào thực sự cần cho chức năng được yêu cầu, ở thời điểm nào.

**“Nếu không có hợp đồng đã ký thì không thể có cơ sở này trong mọi trường hợp.”** Không đúng trong khung có nhánh tiền hợp đồng theo yêu cầu của chủ thể dữ liệu, nhưng phải đáp ứng điều kiện tương ứng.

**“Mọi liên hệ chào hàng trước khi ký đều là tiền hợp đồng.”** Không đúng. Tính chủ động của tổ chức khác với bước được cá nhân thực sự yêu cầu.

**“Hợp đồng với nhà cung cấp đủ để dùng cơ sở hợp đồng đối với dữ liệu khách hàng.”** Không tự động. Phải phân biệt quan hệ với chủ thể dữ liệu, vai trò các bên và mục đích xử lý.

**“Dữ liệu cần khi giao hàng thì cần mãi về sau.”** Không. Mục đích và thời hạn lưu phải được xét theo từng loại dữ liệu, nghĩa vụ và giai đoạn.

**“Đã có cơ sở hợp đồng thì không cần thông báo hay bảo mật.”** Sai. Minh bạch, giảm thu thập, quyền, chia sẻ, bảo vệ và xóa vẫn là những yêu cầu riêng.

**“Rút lại đồng ý tiếp thị có nghĩa hủy luôn giao dịch đang thực hiện.”** Không thể mặc định như vậy. Cần phân biệt các mục đích và cơ sở xử lý, cùng điều kiện của từng quyền theo luật áp dụng.

**“Chỉ cần mã hóa thông tin là đủ.”** Mã hóa bảo vệ một khía cạnh an ninh, không chứng minh một hoạt động cần thiết cho hợp đồng.

**“Một bản ghi chỉ được có một cơ sở xử lý cho mọi trường và mọi mục đích.”** Không nhất thiết. Phải phân tích từng hoạt động và nghĩa vụ, tránh trộn lẫn hồ sơ giao dịch với quảng cáo hoặc lưu chứng từ.

## 20. Câu hỏi tự kiểm tra

1. Một ứng dụng bán sách điện tử yêu cầu địa chỉ giao hàng vật lý khi khách tải sách. Hãy áp dụng phép thử cần thiết để xem có thể viện dẫn cơ sở hợp đồng cho trường đó không.
2. Người dùng chủ động xin báo giá lắp đặt, nhưng hệ thống yêu cầu ngày sinh và quyền truy cập danh bạ. Điều gì cần chứng minh trước khi thu?
3. Một SaaS có hợp đồng với doanh nghiệp A và muốn dùng dữ liệu khách của A để huấn luyện mô hình chung. Vì sao hợp đồng với A chưa đủ kết luận cơ sở hợp đồng đối với các cá nhân?
4. Khách từ chối quảng cáo cá nhân hóa nhưng vẫn muốn giao đơn đã mua. Cần tách những luồng xử lý nào?
5. Một doanh nghiệp giữ dữ liệu thanh toán và log thao tác nhiều năm sau khi khách hủy dịch vụ. Nên phân loại theo những mục đích và điều kiện nào?
6. Có thể kết luận “cần thiết cho hợp đồng” chỉ vì trường dữ liệu được đánh dấu \`required\` trong biểu mẫu không? Bằng chứng nào quan trọng hơn?
7. Khi hệ thống chuyển từ giao tận nhà sang nhận tại cửa hàng, điều gì thay đổi trong ma trận dữ liệu, phép thử cần thiết và API?

**Gợi ý phân tích:** Với mỗi tình huống, đi theo chuỗi **quan hệ với chủ thể → cam kết hoặc yêu cầu tiền hợp đồng → mục đích → hoạt động và trường dữ liệu → tính cần thiết khách quan → phương án ít dữ liệu hơn → cơ sở/điều kiện pháp lý → thông báo, chia sẻ, lưu giữ, quyền và kiểm chứng**.

## Kết luận

**Xử lý để thực hiện hợp đồng** là một cơ sở pháp lý có điều kiện trong những khung pháp luật công nhận nó; không phải quyền xử lý mọi dữ liệu vì người dùng đã đăng ký hoặc chấp nhận điều khoản. Hạt nhân của việc đánh giá là **mối liên hệ thực chất giữa cam kết với cá nhân, mục đích xử lý và tính cần thiết khách quan của từng hoạt động**. Với bước tiền hợp đồng, còn cần xem bước đó có được người liên quan yêu cầu và có cần thiết để thực hiện yêu cầu hay không.

Thực hành tốt không dừng ở việc gắn nhãn “cơ sở: hợp đồng” trong hồ sơ. Tổ chức cần **thu ít dữ liệu nhất để đáp ứng mục đích, minh bạch, tách mục đích phụ, kiểm soát processor và bên nhận, giới hạn thời gian lưu, xử lý yêu cầu của chủ thể dữ liệu và đánh giá tác động khi thích hợp**. Khi những quyết định này được đưa vào biểu mẫu, API, data contract, quyền truy cập, kiểm thử và quy trình thay đổi, **Privacy by Design** giúp bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân.
