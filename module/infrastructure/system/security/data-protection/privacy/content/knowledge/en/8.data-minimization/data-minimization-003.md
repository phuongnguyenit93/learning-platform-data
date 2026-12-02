# Bắt buộc và tùy chọn trong biểu mẫu

> **Chương:** Tối thiểu hóa dữ liệu  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Quyết định trường nào thật sự cần thu thập, trường nào nên để tùy chọn hoặc loại bỏ; trình bày lựa chọn minh bạch và thực thi đúng qua giao diện, API, lưu trữ và vòng đời dữ liệu cá nhân.

Một biểu mẫu đăng ký tài khoản yêu cầu họ tên, ngày sinh, giới tính, địa chỉ nhà, số điện thoại và email. Nhưng người dùng chỉ cần một tài khoản để đọc tài liệu học tập. Tại sao cần tất cả các trường đó trước khi họ được truy cập? Nếu giao diện đánh dấu mọi trường bằng dấu sao đỏ, người dùng có thể buộc phải cung cấp dữ liệu không cần cho chức năng đang sử dụng.

**Tối thiểu hóa dữ liệu (data minimization)** bắt đầu từ câu hỏi: *Để thực hiện mục đích cụ thể đã xác định, chúng ta thật sự cần thông tin gì, ở mức chi tiết nào và tại thời điểm nào?* Phân biệt đúng trường **bắt buộc** và **tùy chọn** là cách thực thi nguyên tắc này ngay ở điểm thu thập. Tuy nhiên, một dấu sao trên giao diện không tự chứng minh trường đó cần thiết; tương tự, gắn nhãn “tùy chọn” không làm việc thu thập tự động phù hợp về quyền riêng tư.

Bài học của mô-đun **SECURITY_DATA_PROTECTION_PRIVACY** kết nối thiết kế biểu mẫu với mục đích rõ ràng, giảm thu thập, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trường **bắt buộc**, **tùy chọn**, **bắt buộc có điều kiện** và trường **không nên thu thập**.
2. Giải thích vì sao tính cần thiết phải được đánh giá theo **mục đích và hành trình người dùng**, không theo thói quen kinh doanh hoặc khả năng lưu trữ.
3. Thiết kế giao diện thể hiện rõ trường bắt buộc, không ép người dùng điền trường tùy chọn và hạn chế các lựa chọn gây hiểu nhầm.
4. Triển khai kiểm tra hợp lệ nhất quán ở cả giao diện và máy chủ; kiểm soát trường dữ liệu được ghi, gửi cho nhà cung cấp, lưu trong log và bản sao.
5. Đánh giá trường tùy chọn liên quan đến mục đích phụ, sự đồng ý và quyền của cá nhân mà không đồng nhất các khái niệm này.
6. Lập ma trận trường – mục đích – điều kiện – thời hạn lưu và sử dụng nó trong review Privacy by Design, thay đổi sản phẩm và đánh giá tác động quyền riêng tư.

## 2. Bốn trạng thái của một trường biểu mẫu

### 2.1. Bắt buộc (required)

Một trường **bắt buộc** là trường người dùng cần cung cấp để hoàn thành **một thao tác hoặc dịch vụ cụ thể**, sau khi đã xác định rõ mục đích và lý do cần thiết, hoặc để đáp ứng một nghĩa vụ áp dụng trong quy trình phù hợp.

Ví dụ, khi giao hàng vật lý đến địa chỉ do khách chọn, thông tin địa chỉ giao thường cần thiết để thực hiện giao hàng. Nhưng điều đó không tự có nghĩa **địa chỉ nhà phải bắt buộc khi tạo tài khoản**: người dùng có thể chưa từng đặt hàng hoặc có thể chọn nhận tại điểm lấy hàng.

Việc một nhóm nghiệp vụ **muốn có dữ liệu để tiện phân tích, tiếp thị hoặc phục vụ một tính năng chưa được chọn** không đủ để biến trường đó thành bắt buộc.

### 2.2. Tùy chọn (optional)

Một trường **tùy chọn** là trường người dùng có thể để trống mà vẫn hoàn thành mục đích chính hoặc bước hiện tại. Dữ liệu có thể cải thiện trải nghiệm hoặc phục vụ nhu cầu thêm, nhưng tổ chức phải giải thích mục đích, kiểm soát cách xử lý và chỉ thu khi phù hợp.

Ví dụ: “Ghi chú cho người giao hàng” có thể giúp giao hàng thuận tiện hơn nhưng khách thường vẫn có thể đặt đơn khi bỏ trống. Nếu không có dữ liệu, hệ thống phải xử lý thành công theo quy trình mặc định, thay vì âm thầm chặn ở bước sau.

**Tùy chọn không có nghĩa không được bảo vệ.** Nếu người dùng nhập thông tin sức khỏe hoặc hướng dẫn riêng tư vào ghi chú, nội dung đó vẫn cần được xử lý với mục đích, bảo mật, hạn lưu và quyền phù hợp.

### 2.3. Bắt buộc có điều kiện (conditionally required)

Một trường có thể bắt buộc **chỉ khi người dùng chọn một nhánh cụ thể** hoặc khi một điều kiện nghiệp vụ được xác định rõ:

- Chọn **giao tận nơi** thì cần địa chỉ giao; chọn **nhận tại cửa hàng** thì không cần địa chỉ giao.
- Chọn **xuất hóa đơn cho tổ chức** thì có thể cần những trường xuất hóa đơn phù hợp quy trình và quy định áp dụng; không ép người mua cá nhân điền dữ liệu doanh nghiệp.
- Chọn **liên hệ qua điện thoại** thì cần số điện thoại; chọn email thì có thể dùng email thay thế, tùy trường hợp.

Không nên hiển thị một trường là “bắt buộc” rồi chỉ sau khi người dùng nhập dữ liệu mới tiết lộ rằng tính năng đó không cần trường ấy. Điều kiện phải được mô tả rõ và được kiểm tra giống nhau ở giao diện lẫn máy chủ.

### 2.4. Không thu thập (not collected)

Trạng thái thường bị bỏ quên là **không có trường dữ liệu**. Nếu không có mục đích rõ ràng, không chứng minh được tính cần thiết hoặc có phương án ít xâm lấn hơn mà vẫn đạt mục tiêu, nên bỏ trường khỏi biểu mẫu và không nhận/lưu trường đó qua API.

Ví dụ, một bản tin kỹ thuật chỉ gửi qua email thường không cần địa chỉ nhà, số giấy tờ hoặc vị trí chính xác. Để trường đó ở chế độ “tùy chọn” vẫn có thể khuyến khích thu thập một dữ liệu không có nhu cầu thực tế.

### 2.5. Bảng phân biệt nhanh

| Trạng thái | Khi nào dùng? | Người dùng có thể bỏ qua? | Cách kiểm soát |
| --- | --- | --- | --- |
| **Bắt buộc** | Cần cho mục đích/bước đã xác định hoặc nghĩa vụ áp dụng được kiểm chứng | Không, khi thực hiện đúng bước tương ứng | Giải thích lý do, xác thực đúng phạm vi, giảm tối đa dữ liệu |
| **Tùy chọn** | Thông tin bổ sung có mục đích hợp lệ, không cần để hoàn thành bước chính | Có, không bị phạt hoặc chặn quy trình vì bỏ trống | Nêu “không bắt buộc”, kiểm soát dữ liệu khi người dùng có nhập |
| **Bắt buộc có điều kiện** | Chỉ cần khi chọn một hành động/đường xử lý cụ thể | Có, nếu điều kiện không kích hoạt | Hiển thị linh hoạt; kiểm tra điều kiện tại máy chủ |
| **Không thu thập** | Không chứng minh được mục đích/nhu cầu phù hợp | Không hiển thị trường | Không nhận trong API, không lưu trong event/log |

## 3. “Bắt buộc” là quyết định về mục đích, không chỉ là thuộc tính giao diện

Thuộc tính required trong HTML chỉ nói với trình duyệt rằng một ô cần có giá trị trước khi gửi biểu mẫu trong một ngữ cảnh. Nó **không xác định tính hợp lý về quyền riêng tư** và **không bảo đảm máy chủ từ chối dữ liệu không cần thiết**.

Muốn gọi một trường là bắt buộc, hãy trả lời:

1. **Mục đích chính xác:** Trường dữ liệu phục vụ kết quả nào mà người dùng đang yêu cầu?
2. **Tính cần thiết:** Không có trường này, có thật sự không thể thực hiện mục đích tương ứng?
3. **Phương án thay thế:** Có thể chọn mức chi tiết thấp hơn, bỏ qua, nhập sau, dùng dữ liệu tổng hợp hoặc chọn cách xác minh khác không?
4. **Thời điểm:** Có phải cần dữ liệu ngay ở bước hiện tại, hay chỉ khi người dùng sử dụng chức năng cụ thể sau đó?
5. **Phạm vi:** Trường có cần cho tất cả người dùng hay chỉ một nhóm hoặc tình huống?
6. **Vai trò và nghĩa vụ:** Nếu viện dẫn nghĩa vụ pháp lý hoặc quy trình định danh, đã kiểm tra đúng phạm vi và quy định áp dụng chưa?
7. **Vòng đời:** Ai nhận dữ liệu, giữ bao lâu và sẽ xóa bằng cơ chế nào?

### 3.1. “Cần cho dịch vụ” khác “có ích cho doanh nghiệp”

Một nhóm kinh doanh có thể muốn thu ngày sinh để gửi quà sinh nhật hoặc phân nhóm tiếp thị. Đó có thể là một mục đích phụ cần xem xét, nhưng **không biến ngày sinh thành điều kiện để tạo tài khoản** khi chức năng tài khoản không phụ thuộc vào ngày sinh.

Một trường bắt buộc không nên được biện minh bằng lý do mơ hồ như “phòng khi cần”, “để dữ liệu đầy đủ”, “để CRM không bị trống” hoặc “đối tác yêu cầu sẵn”. Nếu đối tác cần trường bổ sung, cần xác định mục đích và nghĩa vụ thực tế của việc chia sẻ; có thể thương lượng thiết kế ít dữ liệu hơn.

### 3.2. Cần thiết theo bước, không theo toàn bộ ứng dụng

Ứng dụng bán hàng có nhiều bước:

- **Xem sản phẩm:** Có thể không cần đăng nhập hoặc địa chỉ người dùng.
- **Tạo tài khoản:** Có thể cần một phương thức đăng nhập phù hợp, không nhất thiết cần địa chỉ giao hàng.
- **Đặt hàng giao tận nơi:** Cần những trường giao hàng phù hợp.
- **Đặt hàng nhận tại cửa hàng:** Có thể không cần địa chỉ giao.
- **Yêu cầu xuất hóa đơn đặc thù:** Có thể phát sinh trường tương ứng với loại hóa đơn được yêu cầu.

Hãy đánh giá tính bắt buộc **tại bước phát sinh nhu cầu**, thay vì thu mọi trường trong một “hồ sơ đầy đủ” ngay lúc đăng ký.

### 3.3. Nghĩa vụ theo luật không đồng nghĩa thu mọi thứ

Một số hoạt động có thể thực sự đòi hỏi xác minh hoặc thông tin cụ thể theo quy định có hiệu lực. Khi đó cần kiểm tra **đúng đối tượng, điều kiện kích hoạt, dữ liệu tối thiểu, cách thông báo, thời hạn lưu và ngoại lệ**.

Không lấy một yêu cầu riêng của ngành hoặc một quốc gia áp dụng cho mọi dịch vụ. Tùy khung pháp luật và loại xử lý, việc thu thập dữ liệu vẫn phải có căn cứ, mục đích và kiểm soát phù hợp.

## 4. Ma trận trường dữ liệu – mục đích – trạng thái

Ví dụ minh họa cho một quy trình mua hàng có lựa chọn giao tận nơi hoặc nhận tại cửa hàng:

| Trường | Mục đích cụ thể | Trạng thái tham khảo | Thời điểm hỏi | Cách giảm thu thập |
| --- | --- | --- | --- | --- |
| Mã đơn hàng | Phân biệt và quản lý giao dịch | Hệ thống tự tạo | Khi tạo đơn | Không yêu cầu khách nhập |
| Tên người nhận | Giao đúng người được chỉ định | Bắt buộc khi giao tận nơi nếu quy trình cần | Khi chọn giao tận nơi | Không mặc định yêu cầu họ tên pháp lý nếu không cần |
| Địa chỉ giao | Giao hàng đến địa điểm được chọn | Bắt buộc có điều kiện | Sau khi chọn giao tận nơi | Không thu ở bước xem hàng hoặc nhận tại cửa hàng |
| Số điện thoại liên hệ | Liên hệ giải quyết giao hàng nếu thực sự cần | Tùy mô hình giao và kênh thay thế | Khi đặt giao | Cho chọn cách liên hệ phù hợp nếu nghiệp vụ cho phép |
| Email nhận biên nhận | Gửi chứng từ/tiếp nhận hỗ trợ theo quy trình | Tùy điều kiện giao dịch và quy định | Khi hoàn tất đơn | Dùng kênh đã có nếu phù hợp, tránh thu trùng |
| Ghi chú giao hàng | Bổ sung chỉ dẫn giao | Tùy chọn | Trong bước giao hàng | Giới hạn độ dài, không khuyến khích nhập dữ liệu nhạy cảm |
| Ngày sinh | Khuyến mãi sinh nhật | Không thu ở checkout cho mục đích giao hàng | Chỉ xem xét ở luồng riêng nếu có mục đích phù hợp | Có thể dùng tháng sinh thay vì ngày đầy đủ nếu đủ |
| Nhận ưu đãi qua email | Lựa chọn tham gia truyền thông tiếp thị | Tùy chọn, tách khỏi thao tác đặt hàng nếu áp dụng | Khi người dùng có thể chủ động lựa chọn | Không bật sẵn lựa chọn trong tình huống cần opt-in hợp lệ |
| Số giấy tờ tùy thân | Chỉ khi có nhu cầu và nghĩa vụ cụ thể | Không thu mặc định | Chỉ ở nhánh thực sự có căn cứ | Tránh lưu bản sao giấy tờ khi không cần |

**Lưu ý:** Ma trận là **minh họa việc tư duy theo mục đích**, không phải danh sách trường bắt buộc chung cho mọi cửa hàng. Yêu cầu nghiệp vụ, mô hình giao nhận, kênh thanh toán và quy định địa phương có thể tạo quyết định khác.

### 4.1. Mỗi trường cần một chủ sở hữu quyết định

Ma trận vận hành nên có thêm các cột: chủ nghiệp vụ, vai trò bên kiểm soát/bên xử lý, nhóm chủ thể, nơi lưu, bên nhận, thời hạn lưu, hành động xóa, ngày rà soát và bằng chứng chứng minh tính cần thiết.

Nếu không ai biết vì sao trường được thu, không nên giữ nguyên chỉ vì “biểu mẫu hiện tại đã có trường đó từ lâu”.

## 5. Cách thiết kế trải nghiệm biểu mẫu minh bạch

### 5.1. Nói rõ trường nào bắt buộc

Một giao diện dễ hiểu nên có:

- Chú thích ở đầu biểu mẫu, ví dụ “Các trường có dấu * là bắt buộc”.
- Nhãn trực tiếp cho từng ô, ví dụ “Email *” và “Ghi chú giao hàng (không bắt buộc)”.
- Giải thích ngắn ở nơi dữ liệu nhạy cảm hoặc không hiển nhiên: “Chúng tôi dùng số điện thoại để liên hệ nếu giao hàng gặp vấn đề”.
- Thông báo lỗi cụ thể, đặt gần trường và không chỉ dựa vào màu sắc.
- Cơ chế sử dụng biểu mẫu bằng bàn phím và công nghệ hỗ trợ; nhãn, mô tả, trạng thái lỗi có quan hệ rõ ràng.

Không nên dùng placeholder làm **nhãn duy nhất**, vì nội dung có thể biến mất khi người dùng bắt đầu nhập và gây khó khăn cho người dùng công nghệ hỗ trợ.

### 5.2. Trường tùy chọn phải thật sự có thể bỏ qua

Một trường được gọi là tùy chọn phải qua được các tình huống:

1. Người dùng để trống trường và bấm gửi: quy trình chính vẫn thành công nếu các trường cần thiết khác hợp lệ.
2. API nhận yêu cầu không có khóa của trường tùy chọn: không báo lỗi thiếu trường.
3. Các dịch vụ phía sau không yêu cầu dữ liệu tùy chọn để hoàn thành thao tác chính.
4. Người dùng đã nhập rồi xóa giá trị: hệ thống không âm thầm phục hồi hoặc tái điền từ nơi khác ngoài kỳ vọng.
5. Người dùng không chọn mục đích phụ: không làm giảm khả năng hoàn thành dịch vụ chính nếu mục đích đó thực sự độc lập và tùy chọn.

Ví dụ xấu: Giao diện đánh dấu “số điện thoại (tùy chọn)”, nhưng sau khi gửi, API trả về lỗi “phone is required”. Đây vừa là lỗi trải nghiệm, vừa làm che giấu quyết định thu thập dữ liệu.

### 5.3. Chỉ hiển thị khi cần

**Tiết lộ dần (progressive disclosure)** nghĩa là chỉ đưa ra những trường liên quan đến lựa chọn hoặc bước hiện tại. Ví dụ, nếu người dùng chọn “Nhận tại cửa hàng”, không cần hiển thị bộ trường địa chỉ giao hàng; nếu chuyển sang “Giao tận nơi”, bộ trường đó mới xuất hiện với giải thích phù hợp.

**Thu thập dần (progressive profiling)** có thể giúp giảm dữ liệu thu quá sớm, nhưng không phải cách hợp thức hóa việc hỏi mọi trường ở thời điểm muộn hơn. Mỗi lần yêu cầu bổ sung vẫn phải gắn với mục đích và tính cần thiết tại thời điểm đó.

### 5.4. Mặc định theo hướng ít dữ liệu hơn

Những quyết định đáng xem xét:

- Không tự bật lựa chọn tham gia mục đích xử lý tùy chọn khi điều kiện áp dụng yêu cầu người dùng chủ động đồng ý.
- Không tự động điền dữ liệu từ hồ sơ hoặc bên thứ ba nếu thiếu mục đích và cơ chế phù hợp.
- Không buộc khai địa chỉ chính xác nếu chỉ cần khu vực.
- Không yêu cầu tải ảnh giấy tờ khi có phương án xác minh ít xâm lấn hơn mà vẫn đáp ứng yêu cầu thực tế.
- Không hiển thị trường nhạy cảm chỉ để phục vụ một tính năng mà người dùng chưa chọn.

**Mặc định tối thiểu** phải được kiểm tra cả trong code và hệ thống thu thập tự động, không chỉ trên giao diện.

## 6. “Tùy chọn” không đồng nghĩa “sự đồng ý”

Một trường tùy chọn và một cơ chế xin **sự đồng ý (consent)** là hai khái niệm khác nhau:

- **Trường tùy chọn:** Người dùng có thể bỏ qua một thông tin mà không bị chặn bước chính.
- **Sự đồng ý:** Một cơ sở hoặc điều kiện xử lý trong những bối cảnh pháp luật cụ thể, cần đáp ứng các yêu cầu như nội dung đầy đủ, hành động phù hợp, phạm vi, khả năng chứng minh và quyền rút lại khi áp dụng.
- **Mục đích phụ:** Một hoạt động có thể độc lập với mục đích chính, ví dụ nhận email khuyến mãi hoặc quảng cáo cá nhân hóa.

Một ô “Ghi chú giao hàng (tùy chọn)” không phải là nút đồng ý cho phép dùng nội dung ghi chú để quảng cáo. Ngược lại, một checkbox đăng ký nhận tin có thể liên quan đến việc lựa chọn tham gia mục đích truyền thông, nhưng **đã đánh dấu checkbox** chưa đủ để kết luận mọi yêu cầu pháp lý được đáp ứng nếu cách thông báo, phạm vi và quy trình lưu chứng cứ không phù hợp.

### 6.1. Đừng gộp các mục đích không liên quan

Ví dụ cần tránh: “Để tạo tài khoản, hãy đánh dấu đồng ý nhận ưu đãi, cho phép chia sẻ hành vi với đối tác và nhận thông báo dịch vụ”.

Thiết kế tốt hơn là tách:

1. Thông tin bắt buộc để tạo và bảo vệ tài khoản.
2. Thông báo về việc xử lý cần thiết cho tài khoản.
3. Những lựa chọn riêng cho hoạt động phụ như đăng ký bản tin, nếu yêu cầu pháp lý hoặc cơ chế xử lý đòi hỏi.

Việc một hoạt động có thể dựa vào sự đồng ý, một căn cứ khác hoặc chịu những yêu cầu riêng phải được xác định **theo pháp luật có hiệu lực và hoạt động xử lý cụ thể**. Không có quy tắc chung rằng mọi dữ liệu tùy chọn đều cần sự đồng ý, hoặc dữ liệu bắt buộc không bao giờ cần sự đồng ý.

### 6.2. Quyền rút lại hoặc thay đổi lựa chọn

Trong trường hợp xử lý dựa trên sự đồng ý, việc rút lại theo quy định áp dụng phải có hiệu lực trong các hệ thống liên quan. Tùy chọn nhận bản tin không nên chỉ là cờ trên giao diện nếu hệ thống gửi email và nhà cung cấp vẫn tiếp tục hoạt động theo dữ liệu cũ.

Thiết kế cần làm rõ nơi lưu lựa chọn, các mục đích được điều khiển, cách đồng bộ, trách nhiệm bên nhận, chứng cứ phù hợp, giới hạn lưu giữ và cách giải quyết ngoại lệ theo quy định.

## 7. Minh bạch tại điểm thu thập

Người dùng cần hiểu **tại sao một trường được yêu cầu** và **nếu bỏ trống trường tùy chọn thì điều gì xảy ra**. Đối với thông tin cá nhân nhạy cảm hoặc mục đích ít hiển nhiên, thông báo theo ngữ cảnh ngay cạnh trường thường giúp giảm hiểu nhầm.

Ví dụ:

| Nhãn mơ hồ | Cách diễn đạt rõ hơn theo tình huống |
| --- | --- |
| “Số điện thoại *” | “Số điện thoại liên hệ khi giao hàng * – dùng khi người giao cần liên hệ về đơn này” |
| “Vị trí *” | “Khu vực cần tìm điểm nhận hàng – bạn có thể nhập thủ công thay vì cấp quyền vị trí” |
| “Ngày sinh” | “Tháng sinh (không bắt buộc) – chỉ dùng để gửi ưu đãi sinh nhật nếu bạn chọn tham gia” |
| “Thông tin bổ sung” | “Ghi chú cho người giao (không bắt buộc) – không nhập mật khẩu hoặc thông tin nhạy cảm” |

Đây là ví dụ cách viết, không phải câu chữ hợp pháp mặc định. Phải đối chiếu với xử lý thực tế, bên nhận, thời gian lưu, nguồn thu thập và nội dung thông báo mà pháp luật áp dụng yêu cầu. Đặc biệt, “chỉ dùng để…” phải đúng với hành vi của hệ thống; nếu dữ liệu còn được dùng cho mục đích khác, cần giải thích và đánh giá riêng.

## 8. Ví dụ HTML: giao hàng tận nơi và ghi chú tùy chọn

Ví dụ dưới đây minh họa nguyên tắc hiển thị nhãn, ràng buộc trường bắt buộc theo nhánh và tách lựa chọn nhận tin khỏi thao tác đặt hàng. Mã này là đoạn hướng dẫn giao diện, chưa bao gồm đầy đủ ứng dụng, cơ chế quản lý lựa chọn và hỗ trợ công nghệ trợ giúp.

~~~html
<form method="post" action="/checkout">
  <p>Các trường có dấu * là bắt buộc.</p>

  <fieldset>
    <legend>Phương thức nhận hàng *</legend>
    <label>
      <input type="radio" name="fulfillment" value="pickup" checked>
      Nhận tại cửa hàng
    </label>
    <label>
      <input type="radio" name="fulfillment" value="delivery">
      Giao tận nơi
    </label>
  </fieldset>

  <!-- Chỉ mở và đặt required khi chọn "Giao tận nơi".
       Đồng thời bỏ yêu cầu nhập và không gửi dữ liệu địa chỉ
       khi nhánh giao tận nơi không được chọn. -->
  <div id="delivery-fields" hidden>
    <label for="recipient-name">Tên người nhận *</label>
    <input id="recipient-name" name="recipientName" autocomplete="name">

    <label for="delivery-address">Địa chỉ giao hàng *</label>
    <textarea id="delivery-address" name="deliveryAddress"></textarea>

    <label for="delivery-note">Ghi chú giao (không bắt buộc)</label>
    <textarea id="delivery-note" name="deliveryNote"
              maxlength="300"></textarea>
  </div>

  <label>
    <input type="checkbox" name="newsletterOptIn" value="yes">
    Tôi muốn nhận bản tin ưu đãi qua email.
  </label>
  <button type="submit">Xác nhận đơn</button>
</form>
~~~

Điểm cần triển khai bổ sung:

- Logic giao diện phải làm hiện/ẩn đúng nhánh; cập nhật required, trạng thái focus và mô tả; bảo đảm người dùng bàn phím và công nghệ hỗ trợ vẫn thao tác được.
- Khi người dùng đổi từ giao tận nơi sang nhận tại cửa hàng, giao diện **không tự động gửi lại địa chỉ đã nhập**. Cần quyết định rõ cách xử lý trạng thái tạm của biểu mẫu.
- API phải **tự đánh giá điều kiện** mà không tin hoàn toàn vào required hoặc thuộc tính hidden ở phía trình duyệt.
- Checkbox bản tin chỉ là ví dụ về lựa chọn riêng; cần thông báo, cơ sở xử lý, cơ chế chứng minh và thực thi phù hợp nếu xử lý này được sử dụng.

## 9. Ví dụ TypeScript: xác thực phía máy chủ và loại bỏ dữ liệu dư

Trình duyệt có thể bị chỉnh sửa; ứng dụng mobile hoặc một client khác có thể gọi API trực tiếp. Vì vậy, máy chủ phải bảo đảm:

1. Trường bắt buộc có mặt **chỉ khi điều kiện kích hoạt**.
2. Trường tùy chọn **được phép vắng mặt** và không làm hỏng nghiệp vụ.
3. Những trường không được hỗ trợ hoặc không cần thiết **không bị ghi âm thầm** vào cơ sở dữ liệu.
4. Giá trị có độ dài/định dạng phù hợp; đầu vào bị từ chối không được ghi toàn bộ vào log.
5. Có biện pháp xác thực, phân quyền, giới hạn kích thước, chống lạm dụng và xử lý lỗi phù hợp ở các lớp khác của ứng dụng.

### 9.1. Parser minh họa

~~~ts
type Fulfillment = "pickup" | "delivery";

type CheckoutInput = {
  fulfillment: Fulfillment;
  recipientName?: string;
  deliveryAddress?: string;
  deliveryNote?: string;
  newsletterOptIn: boolean;
};

const allowedFields = new Set([
  "fulfillment",
  "recipientName",
  "deliveryAddress",
  "deliveryNote",
  "newsletterOptIn"
]);

function optionalText(value: unknown, maxLength: number):
  string | undefined | null {
  if (value === undefined || value === null || value === "") {
    return undefined; // Trường tùy chọn không cần có mặt.
  }
  if (typeof value !== "string") return null; // Sai kiểu.
  const normalized = value.trim();
  if (normalized.length > maxLength) return null;
  return normalized || undefined;
}

function parseCheckout(input: unknown): CheckoutInput | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return null;
  }
  const raw = input as Record<string, unknown>;
  if (Object.keys(raw).some(key => !allowedFields.has(key))) {
    return null; // Không nhận trường mới ngoài hợp đồng.
  }
  if (raw.fulfillment !== "pickup" &&
      raw.fulfillment !== "delivery") return null;

  const newsletterOptIn = raw.newsletterOptIn === true;
  if (raw.newsletterOptIn !== undefined &&
      typeof raw.newsletterOptIn !== "boolean") return null;

  if (raw.fulfillment === "pickup") {
    // Không chấp nhận trường giao hàng ở nhánh nhận tại cửa hàng.
    if (raw.recipientName !== undefined ||
        raw.deliveryAddress !== undefined ||
        raw.deliveryNote !== undefined) return null;
    return { fulfillment: "pickup", newsletterOptIn };
  }

  const recipientName = optionalText(raw.recipientName, 120);
  const deliveryAddress = optionalText(raw.deliveryAddress, 500);
  const deliveryNote = optionalText(raw.deliveryNote, 300);

  if (!recipientName || !deliveryAddress || deliveryNote === null) {
    return null; // Hai trường đầu bắt buộc chỉ khi giao tận nơi.
  }
  return {
    fulfillment: "delivery",
    recipientName,
    deliveryAddress,
    ...(deliveryNote === undefined ? {} : { deliveryNote }),
    newsletterOptIn
  };
}
~~~

Đây là **logic minh họa**, không phải một endpoint hoàn chỉnh. Ứng dụng sản xuất cần giới hạn tổng kích thước request, kiểm tra định dạng và ngữ cảnh địa chỉ thực tế, bảo vệ chống yêu cầu giả mạo, xác thực giao dịch, quản lý trạng thái đơn và xử lý thông tin về lựa chọn tiếp thị theo cơ sở pháp lý phù hợp. Nếu trường có thể chứa dữ liệu nhạy cảm hoặc người dùng khác, cần có quy tắc rõ cho mục đích, truy cập và hạn lưu.

### 9.2. Không để “tùy chọn” trở thành dữ liệu vô thời hạn

Giả sử khách nhập ghi chú: “Để hàng trước cửa, tôi đang điều trị bệnh nên không thể xuống”. Nội dung ghi chú có thể chứa thông tin sức khỏe được cung cấp ngoài dự kiến. Việc ghi chú là tùy chọn **không tạo quyền tự do dùng thông tin đó cho phân tích, quảng cáo hoặc lưu vô hạn**.

Có thể áp dụng giới hạn độ dài, thông báo không nhập thông tin nhạy cảm khi không cần, quyền truy cập chỉ cho người giao liên quan, thời hạn xóa sau mục đích giao hàng phù hợp và hạn chế đưa nội dung thô vào log, dashboard hoặc dữ liệu phân tích.

### 9.3. Ma trận kiểm thử tối thiểu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Nhận tại cửa hàng, không gửi trường giao tận nơi | Thành công nếu các điều kiện khác hợp lệ |
| Nhận tại cửa hàng, lén gửi thêm địa chỉ | Bị từ chối hoặc loại theo contract đã phê duyệt; không lưu âm thầm |
| Giao tận nơi, thiếu địa chỉ | Báo lỗi đúng trường, không chấp nhận đơn |
| Giao tận nơi, không có ghi chú | Thành công |
| Giao tận nơi, ghi chú vượt giới hạn | Báo lỗi rõ và không ghi payload thô vào log |
| Không chọn nhận bản tin | Đơn hàng vẫn hoàn thành; không kích hoạt luồng mục đích bản tin |
| Nhập trường lạ như birthDate | API không tự lưu trường ngoài danh sách được phép |
| Người dùng đổi nhánh giao hàng | UI và server thống nhất dữ liệu cần/không cần |

Khi kiểm thử, nên dùng dữ liệu giả lập và kiểm tra cả **request thực tế**, dữ liệu sau lưu, sự kiện phân tích và luồng gửi sang đối tác; không chỉ nhìn vào màn hình.

## 10. Khi trường tùy chọn phục vụ một mục đích khác

Một biểu mẫu có thể chứa thông tin cho nhiều mục đích:

- **Đặt lịch tư vấn:** Tên và kênh liên hệ cần thiết để xác nhận lịch.
- **Mô tả yêu cầu:** Thông tin người dùng chủ động bổ sung, có thể giúp tư vấn nhưng không nhất thiết phải khai đầy đủ ở bước đầu.
- **Đăng ký bản tin:** Hoạt động truyền thông có mục đích riêng.
- **Khảo sát sở thích:** Có thể phục vụ phân tích/cá nhân hóa, không phải điều kiện để đặt lịch.

Trước khi thêm trường tùy chọn để phục vụ mục đích phụ, hãy xác định mục đích, cơ sở xử lý, thông tin minh bạch, quyền lựa chọn khi áp dụng, bên nhận, thời hạn lưu và mức độ xâm lấn. **Việc cho phép bỏ trống chỉ giải quyết một phần quyền kiểm soát tại thời điểm nhập.**

### 10.1. Không gắn mục đích phụ với điều kiện dịch vụ chính nếu không có căn cứ

Ví dụ xấu: “Bạn phải cung cấp ngày sinh để nhận khuyến mãi mới được đăng ký tài khoản học tập”, trong khi học tập không cần ngày sinh và không có lý do phù hợp khác.

Cách thiết kế có thể cân nhắc là để người dùng tạo tài khoản với thông tin cần thiết, sau đó có một mục giải thích rõ và cho phép họ **chủ động lựa chọn** việc cung cấp tháng sinh cho chương trình sinh nhật, nếu việc xử lý này có căn cứ và phù hợp. Cũng có thể không hỏi dữ liệu đó nếu chương trình không thật sự cần.

### 10.2. Dữ liệu tùy chọn không làm mất nghĩa vụ kiểm soát bên nhận

Nếu một trường ghi chú được gửi tới nhà cung cấp giao hàng, biểu mẫu phải phản ánh đúng mục đích và tổ chức phải xác định liệu đối tác **cần và được nhận** nội dung đó hay không. Có thể cần giới hạn ghi chú chỉ liên quan giao hàng, loại bỏ khỏi hệ thống phân tích và đặt thời hạn lưu thích hợp.

Không đồng nhất “người dùng tự nguyện điền” với “được phép chuyển tiếp cho mọi đối tác”.

## 11. Vòng đời dữ liệu từ biểu mẫu đến xóa

Quyết định bắt buộc/tùy chọn chỉ có tác dụng thực tế khi toàn bộ luồng dữ liệu thực thi cùng một mục đích và phạm vi.

| Giai đoạn | Câu hỏi cần trả lời | Kiểm soát đề xuất |
| --- | --- | --- |
| **Thiết kế** | Vì sao phải thu từng trường và khi nào cần? | Bảng trường – mục đích – điều kiện; review tính cần thiết |
| **Hiển thị** | Người dùng có hiểu trường nào bắt buộc, có thể bỏ qua gì không? | Nhãn rõ, diễn giải theo ngữ cảnh, cấu hình mặc định hợp lý |
| **Nhập** | Có thu thập tự động ngoài trường hiển thị không? | Kiểm tra autocomplete, SDK, telemetry, sự kiện và trình duyệt |
| **Gửi** | Request có những trường nào? | Allowlist, giới hạn payload, TLS, xác thực và phân quyền |
| **Tiếp nhận** | API có thể chấp nhận dữ liệu thừa hoặc sai nhánh không? | Xác thực tại server theo mục đích/điều kiện |
| **Sử dụng** | Đội nào dùng trường đó cho công việc gì? | Phân quyền theo chức năng, truy vấn có giới hạn |
| **Chia sẻ** | Có gửi trường tùy chọn cho bên không cần không? | Contract theo bên nhận, giới hạn trường và điều kiện chia sẻ |
| **Lưu giữ** | Trường tùy chọn có cần giữ lâu như hồ sơ chính không? | Retention theo loại dữ liệu/mục đích, có hạn hết hiệu lực |
| **Xóa** | Có bản sao ở log, cache, queue, backup và đối tác không? | Cơ chế xóa và phối hợp theo quy định, kiểm chứng thực hiện |
| **Thay đổi** | Trường cũ có còn cần sau khi tính năng thay đổi không? | Rà soát định kỳ, dừng thu và xử lý dữ liệu tồn |

### 11.1. Thu thập ít làm giảm rủi ro ở mọi bước sau

Một trường dữ liệu không được thu từ đầu sẽ không cần được bảo vệ ở mọi kho dữ liệu, chia sẻ với đối tác, sao lưu, tìm kiếm khi có yêu cầu của cá nhân và điều tra nếu sự cố xảy ra. Đây là lợi ích vận hành quan trọng của tối thiểu hóa dữ liệu.

Nhưng nếu hệ thống đã từng thu trường đó, việc xóa trường khỏi giao diện **không có nghĩa bản sao cũ đã biến mất**. Phải phân tích dữ liệu tồn đọng, hạn lưu, nghĩa vụ phải giữ và các nguồn đồng bộ có thể tiếp tục đưa trường trở lại.

### 11.2. Yêu cầu của chủ thể dữ liệu

Tùy pháp luật áp dụng, cá nhân có thể có quyền được thông tin, truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối xử lý, rút lại sự đồng ý khi phù hợp và những quyền khác. Với dữ liệu thu qua biểu mẫu, nhóm vận hành cần biết:

- Trường dữ liệu được lưu ở đâu và gắn với mục đích nào?
- Ai có thể sửa, xóa, giới hạn việc sử dụng hoặc xuất dữ liệu khi nhận yêu cầu hợp lệ?
- Những bên nhận nào có dữ liệu đã gửi từ trường đó?
- Có nghĩa vụ lưu giữ một phần hồ sơ nhưng không còn nhu cầu dùng trường tùy chọn cho mục đích khác không?
- Log, bản sao lưu và các sự kiện cũ có thể tái tạo trường sau khi xóa không?

Không nên hứa xóa ngay trên mọi bản sao khi có ngoại lệ hoặc hạn chế kỹ thuật chưa được xử lý; cần mô tả phạm vi và tiến độ đúng thực tế, theo nghĩa vụ pháp lý.

## 12. Privacy by Design và đánh giá tác động khi thay đổi biểu mẫu

**Privacy by Design** yêu cầu xem xét quyền riêng tư trước khi thiết kế và khi thay đổi sản phẩm. Với biểu mẫu, cách vận dụng là có cơ chế buộc mọi trường mới phải trả lời được: **mục đích nào, có thật sự cần không, có thể để tùy chọn hoặc thu muộn hơn không, ai nhận và giữ trong bao lâu?**

### 12.1. Quy trình phê duyệt một trường mới

~~~mermaid
flowchart TD
    A[Đề xuất thêm trường biểu mẫu] --> B[Xác định mục đích và người chịu trách nhiệm]
    B --> C{Có mục đích cụ thể và phù hợp?}
    C -- Không --> X[Không thu thập]
    C -- Có --> D{Có thể đạt mục đích bằng ít dữ liệu hơn?}
    D -- Có --> E[Chọn mức dữ liệu tối thiểu hoặc phương án thay thế]
    D -- Không --> F[Xác minh tính cần thiết theo bước và đối tượng]
    E --> G[Quyết định bắt buộc, tùy chọn hay có điều kiện]
    F --> G
    G --> H[Đánh giá minh bạch, cơ sở xử lý và quyền]
    H --> I[Kiểm soát UI, API, bên nhận, lưu giữ và xóa]
    I --> J[Kiểm thử luồng thực tế, rà soát và phê duyệt]
~~~

Quy trình minh họa không thay thế các thủ tục pháp lý, đánh giá chuyên môn hoặc tiêu chí bắt buộc theo pháp luật áp dụng.

### 12.2. Những trường hợp đáng cân nhắc đánh giá sâu

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** trong bối cảnh pháp luật liên quan có thể cần được xem xét khi biểu mẫu mới thu:

- Dữ liệu sức khỏe, tài chính chi tiết, sinh trắc hoặc nhóm dữ liệu nhạy cảm.
- Thông tin của trẻ em hay người dễ bị tổn thương trong quy trình có rủi ro cao.
- Vị trí chính xác, lịch sử hành vi hoặc trường dẫn tới theo dõi liên tục.
- Dữ liệu để suy luận đặc điểm cá nhân hoặc hỗ trợ quyết định tự động ảnh hưởng đáng kể.
- Dữ liệu mới được liên kết từ nhiều nguồn hoặc gửi cho nhiều đối tác.

Đánh giá nên xem mục đích, tính cần thiết, phương án ít xâm lấn hơn, loại dữ liệu, người liên quan, bên nhận, rủi ro gây hại, kiểm soát và rủi ro còn lại. Điều kiện pháp lý phải lập PIA/DPIA phụ thuộc hệ thống pháp luật và hoạt động cụ thể; không dùng một danh sách tự động áp dụng cho mọi tình huống.

### 12.3. Mẫu cấu trúc YAML cho quyết định trường

~~~yaml
form_id: "checkout-fulfillment"
field_name: "deliveryAddress"
purpose: "Giao đơn tận nơi theo lựa chọn của khách"
status: "conditionally_required"
condition: "fulfillment == delivery"
data_category: "Thông tin địa chỉ liên hệ"
requested_at: "Bước chọn phương thức nhận hàng"
less_intrusive_alternative: "Không hỏi nếu nhận tại cửa hàng"
notice: "Giải thích mục đích tại bước giao hàng"
recipients:
  - "Đơn vị giao hàng được xác định theo đơn"
retention: "Theo lịch lưu giữ đã được phê duyệt"
deletion: "Theo quy trình xử lý đơn và yêu cầu hợp lệ"
owner: "Nhóm vận hành đơn hàng"
review_when:
  - "Thêm phương thức nhận hàng"
  - "Đổi nhà cung cấp vận chuyển"
  - "Thêm mục đích xử lý"
~~~

Đây là **mẫu học tập**, không phải cấu hình kỹ thuật hay mẫu pháp lý bắt buộc. Mọi giá trị cần được đối chiếu với hoạt động thật, vai trò của bên nhận và chính sách có hiệu lực.

## 13. Bốn tình huống thực hành

### Tình huống A — Đăng ký tài khoản học trực tuyến

Một hệ thống đào tạo yêu cầu email, mật khẩu, họ tên, ngày sinh, địa chỉ và số điện thoại khi tạo tài khoản. Chức năng cơ bản là học và theo dõi tiến độ. Đội sản phẩm muốn giữ tất cả trường vì “sau này có thể bán khóa học trực tiếp và gửi quà”.

**Cách phân tích:**

1. Xác định phương thức đăng nhập và dữ liệu cần thiết để tạo tài khoản/hỗ trợ xác thực.
2. Họ tên hiển thị có thể có phương án ít dữ liệu hơn như tên hiển thị tùy chọn, tùy thiết kế.
3. Ngày sinh, địa chỉ và điện thoại cần mục đích riêng, không biến thành bắt buộc chỉ vì kế hoạch tương lai.
4. Nếu có khóa học cần giao tài liệu vật lý, chỉ hỏi địa chỉ ở bước chọn giao hàng.
5. Kiểm tra API, SDK, log và hệ thống CRM có tiếp tục thu trường đã bỏ khỏi biểu mẫu không.

**Bài học:** Sự tiện lợi của tổ chức không đủ để làm tất cả thông tin thành bắt buộc ngay khi đăng ký.

### Tình huống B — Chọn nhận hàng tại cửa hàng

Khách chọn “Nhận tại cửa hàng” nhưng biểu mẫu vẫn yêu cầu địa chỉ nhà vì cùng một endpoint xử lý cả hai phương thức. Nhóm kỹ thuật đề nghị giữ yêu cầu để “schema thống nhất”.

**Cách phân tích:** Địa chỉ giao chỉ cần khi chọn giao tận nơi; schema có thể hỗ trợ trường tùy thuộc điều kiện, và máy chủ phải phân nhánh nghiệp vụ. Nếu cần kênh liên hệ để thông báo nhận hàng, hãy xác định cách liên hệ tối thiểu phù hợp.

**Giải pháp:** Thiết kế trường địa chỉ chỉ kích hoạt cho giao tận nơi, kiểm tra server theo lựa chọn, loại bỏ trường giao hàng khỏi payload khi nhận tại cửa hàng, cập nhật schema và kiểm thử hai nhánh.

**Bài học:** Thuận tiện lập trình không nên quyết định phạm vi dữ liệu cá nhân bắt buộc.

### Tình huống C — Khảo sát sức khỏe sau khi đặt lịch

Một ứng dụng đặt lịch chăm sóc sức khỏe đưa câu hỏi “Bạn có bệnh nền nào?” vào biểu mẫu đặt lịch và đánh dấu bắt buộc. Đội vận hành giải thích rằng một số dịch vụ đặc biệt mới cần thông tin này, nhưng mọi người đều phải trả lời.

**Cách phân tích:** Đây có thể là thông tin nhạy cảm với tác động đáng kể. Cần phân biệt bước đặt lịch chung và bước khai thông tin phục vụ dịch vụ cụ thể; xác định cơ sở và nghĩa vụ xử lý phù hợp, người được truy cập và thời hạn lưu.

**Giải pháp:** Loại yêu cầu chung nếu không cần; chỉ hỏi với quy trình thực sự cần theo mục đích và điều kiện áp dụng, thông báo rõ và bảo vệ phù hợp. Xem xét PIA/DPIA hoặc đánh giá chuyên môn nếu mức rủi ro yêu cầu.

**Bài học:** Dữ liệu nhạy cảm cần kiểm tra tính cần thiết theo đúng người, đúng thời điểm và đúng mục đích.

### Tình huống D — Trường tùy chọn vẫn được gửi sang quảng cáo

Một biểu mẫu có “Ngày sinh (không bắt buộc)” để gửi lời chúc, nhưng khi khách nhập thông tin này, SDK quảng cáo tự động nhận ngày sinh cùng email và mã thiết bị. Thông báo cạnh trường chỉ nói về lời chúc.

**Cách phân tích:** Trường có thể bỏ qua nhưng mục đích chia sẻ và dữ liệu gửi sang SDK khác với điều người dùng được thông tin. Hệ thống có thể tạo hồ sơ quảng cáo mà không được đánh giá đầy đủ.

**Giải pháp:** Tạm dừng luồng không phù hợp, xác minh dữ liệu đã gửi và mục đích xử lý ở bên nhận, giảm dữ liệu, kiểm tra thông báo/cơ sở/điều kiện chia sẻ, xây dựng data contract và giới hạn SDK. Rà soát dữ liệu tồn đọng theo nghĩa vụ liên quan.

**Bài học:** Tùy chọn ở giao diện phải đi cùng **kiểm soát mục đích và bên nhận ở phía hệ thống**.

## 14. Bảng kiểm dành cho thiết kế, kỹ thuật và nghiệp vụ

| Câu hỏi trước khi phát hành | Bằng chứng cần có |
| --- | --- |
| Đã xác định mục đích cụ thể của mỗi trường chưa? | Ma trận trường – mục đích – người chịu trách nhiệm |
| Trường bắt buộc có thật sự cần cho bước/nhóm người dùng đó không? | Giải thích tính cần thiết và phương án thay thế |
| Có trường nào nên bỏ hoàn toàn hoặc hỏi sau không? | Quyết định tối thiểu hóa và thời điểm thu thập |
| Trường tùy chọn có thật sự bỏ trống được không? | Test giao diện, API và quy trình phía sau |
| Các nhánh bắt buộc có điều kiện có cùng logic UI/server không? | Bộ test cho từng phương thức, trạng thái đổi nhánh |
| Nhãn, lỗi và hướng dẫn có rõ ràng, dễ tiếp cận không? | Review UX, kiểm thử bàn phím/công nghệ hỗ trợ |
| Việc thu dữ liệu có minh bạch theo mục đích và cơ sở xử lý không? | Nội dung thông báo và hồ sơ đánh giá phù hợp |
| Mục đích phụ hoặc lựa chọn truyền thông có tách khỏi bước chính không? | Luồng lựa chọn và kiểm thử từ chối |
| API có loại/từ chối trường ngoài hợp đồng không? | Test request thừa, thiếu, sai kiểu hoặc sai điều kiện |
| Log, SDK và analytics có thu thêm thông tin không hiển thị không? | Kiểm tra payload và cấu hình thực tế |
| Dữ liệu tùy chọn có được gửi đến bên chỉ cần dữ liệu chính không? | Data contract theo bên nhận và quyền |
| Có thời hạn lưu và quy trình xóa phù hợp cho từng loại trường không? | Lịch lưu, xử lý bản sao/backup/nhà cung cấp |
| Có khả năng hỗ trợ quyền của cá nhân với trường đã thu không? | Quy trình tra cứu, chỉnh sửa, xóa và kiểm chứng |
| Trường mới có làm phát sinh rủi ro cần PIA/DPIA không? | Hồ sơ sàng lọc rủi ro và quyết định rà soát |
| Có chủ sở hữu và mốc xem lại khi thay đổi biểu mẫu không? | Quy trình quản lý thay đổi và người phê duyệt |

## 15. Những nhầm lẫn phổ biến cần tránh

**“Đánh dấu dấu * là đủ để một trường trở thành bắt buộc.”** Không đúng. Dấu sao chỉ là tín hiệu giao diện, còn tính cần thiết phải dựa vào mục đích và điều kiện thực tế.

**“Tùy chọn thì có thể thu bất kỳ dữ liệu gì.”** Không. Một trường tùy chọn vẫn phải có mục đích, cơ sở xử lý phù hợp và giới hạn sử dụng, chia sẻ, lưu giữ.

**“Càng nhiều dữ liệu, trải nghiệm càng tốt.”** Không nhất thiết. Nhiều trường có thể làm tăng thời gian hoàn thành, lỗi nhập liệu và rủi ro quyền riêng tư; cần kiểm chứng lợi ích so với mức xâm lấn.

**“Chỉ cần bỏ required ở giao diện.”** Không đủ nếu API vẫn yêu cầu trường hoặc hệ thống tiếp tục thu dữ liệu bằng SDK, log và tích hợp.

**“Một trường bắt buộc cho một tính năng thì bắt buộc trong cả ứng dụng.”** Sai. Điều kiện có thể chỉ xuất hiện ở một nhánh hoặc thời điểm cụ thể.

**“Mọi trường tùy chọn đồng nghĩa người dùng đã đồng ý với mọi cách xử lý.”** Sai. Việc nhập dữ liệu và sự đồng ý hợp lệ cho những mục đích xử lý có thể là những vấn đề pháp lý khác nhau.

**“Trường tùy chọn không cần xóa vì người dùng tự nhập.”** Sai. Cần quản lý vòng đời và thực hiện các quyền phù hợp cho dữ liệu đã thu.

**“Dữ liệu không hiển thị trên biểu mẫu thì không được thu.”** Sai. SDK, cookie, telemetry, access log hoặc metadata có thể thu thông tin ở nền; phải kiểm tra luồng thực tế.

**“Chúng tôi sẽ dùng dữ liệu cho nghiên cứu sau này, nên cần thu trước.”** Không đủ. Cần xác định mục đích cụ thể, điều kiện xử lý và phạm vi; trong nhiều trường hợp có thể dùng dữ liệu tổng hợp hoặc đợi đến khi thật sự có nhu cầu.

## 16. Câu hỏi tự kiểm tra

1. Một biểu mẫu mua sách điện tử yêu cầu địa chỉ giao hàng. Trường đó có cần thiết cho sản phẩm chỉ tải xuống không? Nhánh nào nên thay đổi?
2. Một trường ghi chú được gọi là tùy chọn, nhưng API từ chối khi không gửi trường này. Cần sửa ở những lớp nào?
3. Người dùng chọn nhận hàng tại cửa hàng nhưng request vẫn gửi địa chỉ từng nhập từ trước. Đây là vấn đề UI, tối thiểu hóa, hay cả hai?
4. Nhóm tiếp thị muốn yêu cầu ngày sinh khi đăng ký học tập để gửi lời chúc. Hãy phân biệt mục đích chính, mục đích phụ và các lựa chọn thiết kế.
5. Một trường “Giới tính (tùy chọn)” được đưa vào biểu mẫu vì “để báo cáo đẹp hơn”. Cần hỏi những gì trước khi quyết định giữ trường?
6. Khi người dùng rút lựa chọn nhận bản tin, nhưng dữ liệu vẫn đi đến đối tác marketing, nhóm phải kiểm tra những thành phần nào?

**Gợi ý cách phân tích:** Với mỗi trường, đi theo chuỗi **mục đích → tính cần thiết → người dùng/điều kiện → thời điểm hỏi → trường tối thiểu → thông báo và lựa chọn → API và bên nhận → thời hạn lưu/xóa → kiểm thử bằng chứng**.

## Kết luận

Phân biệt **bắt buộc** và **tùy chọn** trong biểu mẫu là một quyết định về mục đích xử lý dữ liệu cá nhân, không chỉ là chi tiết thiết kế giao diện. Trường bắt buộc phải có lý do cần thiết trong đúng bước và đúng đối tượng; trường tùy chọn phải thật sự có thể bỏ qua; trường chỉ cần cho một nhánh phải được ràng buộc theo điều kiện; trường không có mục đích phù hợp nên không được thu thập.

Khi ma trận trường – mục đích được thực thi thống nhất trên giao diện, API, log, SDK, bên nhận, lưu giữ và xóa, tổ chức vừa giảm rủi ro bảo mật và quyền riêng tư, vừa giúp người dùng hiểu và kiểm soát dữ liệu của họ. Đây là cách áp dụng **Privacy by Design** trực tiếp từ điểm thu thập cho đến toàn bộ vòng đời dữ liệu cá nhân.
