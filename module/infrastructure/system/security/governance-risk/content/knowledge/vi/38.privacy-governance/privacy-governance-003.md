# Data controller và processor

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích vai trò của data controller và data processor trong quản trị dữ liệu cá nhân.
- Phân biệt bên quyết định mục đích, phương tiện xử lý với bên thực hiện xử lý theo chỉ dẫn.
- Xác định vai trò của các bên dựa trên hoạt động thực tế, quyền quyết định và trách nhiệm trong từng hoạt động xử lý.
- Nhận diện trường hợp có nhiều bên kiểm soát, đồng kiểm soát, bên xử lý và nhà thầu phụ.
- Chuyển vai trò pháp lý thành trách nhiệm, điều khoản hợp đồng, kiểm soát và bằng chứng.
- Quản lý rủi ro khi lựa chọn, giám sát và chấm dứt quan hệ với bên xử lý dữ liệu.

## 1. Vì sao cần phân biệt data controller và data processor?

Tổ chức thường thu thập, lưu trữ, sử dụng, chia sẻ hoặc xóa dữ liệu cá nhân để cung cấp sản phẩm và dịch vụ. Một phần hoạt động được thực hiện bởi chính tổ chức; phần khác được giao cho nhà cung cấp nền tảng, dịch vụ lưu trữ, trung tâm hỗ trợ, đơn vị phân tích hoặc đối tác công nghệ. Khi nhiều bên cùng tham gia, cần xác định ai quyết định dữ liệu được xử lý vì mục đích gì, ai quyết định các phương tiện quan trọng và ai thực hiện thao tác theo chỉ dẫn.

**Data controller** (bên kiểm soát dữ liệu cá nhân) thường là chủ thể quyết định mục đích và những phương tiện thiết yếu của hoạt động xử lý dữ liệu cá nhân. **Data processor** (bên xử lý dữ liệu cá nhân) thường là chủ thể xử lý dữ liệu thay mặt controller theo chỉ dẫn được ủy quyền. Cách phân biệt này được sử dụng trong nhiều khuôn khổ bảo vệ dữ liệu, nhưng thuật ngữ, tiêu chí và nghĩa vụ cụ thể phụ thuộc vào pháp luật áp dụng.

Phân biệt đúng vai trò giúp tổ chức xác định trách nhiệm pháp lý và vận hành, thiết kế hợp đồng, lựa chọn nhà cung cấp, đánh giá tác động, kiểm soát truy cập, xử lý yêu cầu của chủ thể dữ liệu và ứng phó sự cố. Nếu tổ chức gọi một nhà cung cấp là processor nhưng trên thực tế nhà cung cấp tự quyết định mục đích sử dụng dữ liệu, cách phân loại trên giấy có thể không phản ánh đúng hoạt động.

Ví dụ, một doanh nghiệp quyết định thu thập tên, địa chỉ và lịch sử mua hàng để giao sản phẩm, chăm sóc khách hàng và quản lý bảo hành. Doanh nghiệp lựa chọn mục đích, loại dữ liệu và thời gian lưu giữ. Doanh nghiệp thuê một nhà cung cấp nền tảng để lưu trữ và truy xuất dữ liệu theo chỉ dẫn. Trong hoạt động này, doanh nghiệp thường giữ vai trò controller, còn nhà cung cấp thường là processor. Tuy nhiên, nếu nhà cung cấp sử dụng dữ liệu khách hàng cho mục đích riêng mà họ tự quyết định, hoạt động đó cần được đánh giá riêng về vai trò và căn cứ xử lý.

## 2. Data controller là gì?

Controller là chủ thể chịu trách nhiệm quyết định lý do và mục tiêu của hoạt động xử lý dữ liệu cá nhân, cùng những phương tiện thiết yếu để đạt mục tiêu đó. Controller thường quyết định dữ liệu nào cần thu thập, dữ liệu được dùng để làm gì, nhóm chủ thể dữ liệu nào liên quan, ai được nhận dữ liệu và khi nào dữ liệu cần được xóa hoặc lưu giữ theo nghĩa vụ.

Ví dụ về quyết định thường thuộc controller:

- Xác định mục đích thu thập dữ liệu khách hàng để cung cấp dịch vụ, xử lý thanh toán hoặc thực hiện bảo hành.
- Quyết định nhóm dữ liệu cần thiết và nhóm chủ thể dữ liệu liên quan.
- Xác định cơ sở hoặc điều kiện hợp pháp cho hoạt động xử lý theo pháp luật áp dụng.
- Quyết định nhóm bên nhận dữ liệu và mục đích chia sẻ.
- Xác định thời hạn lưu giữ dựa trên mục đích, nghĩa vụ pháp lý và nhu cầu nghiệp vụ.
- Thiết lập quy trình tiếp nhận và xử lý yêu cầu của chủ thể dữ liệu.
- Quyết định có cần thực hiện đánh giá tác động hoặc thông báo theo quy định hay không.

Controller có thể thuê bên khác thực hiện thao tác kỹ thuật nhưng việc thuê ngoài không tự động chuyển toàn bộ trách nhiệm quản trị sang processor. Controller vẫn cần xác định mục đích, lựa chọn processor phù hợp, đưa ra chỉ dẫn hợp lệ, giám sát việc thực hiện và xử lý trách nhiệm thuộc về mình.

Controller không nhất thiết phải tự vận hành máy chủ hoặc trực tiếp nhìn thấy mọi bản ghi dữ liệu. Một tổ chức có thể dùng dịch vụ đám mây, nền tảng SaaS và trung tâm hỗ trợ ở bên ngoài mà vẫn là controller nếu tổ chức quyết định mục đích và các phương tiện thiết yếu của hoạt động xử lý.

## 3. Data processor là gì?

Processor là chủ thể xử lý dữ liệu cá nhân thay mặt controller theo chỉ dẫn và phạm vi được ủy quyền. Processor có thể thực hiện lưu trữ, truyền, sao lưu, phân tích theo yêu cầu, hỗ trợ khách hàng, gửi thông báo hoặc vận hành hạ tầng. Processor thường có quyền lựa chọn một số phương tiện kỹ thuật và tổ chức để thực hiện dịch vụ, nhưng không được tự ý thay đổi mục đích xử lý hoặc vượt quá chỉ dẫn hợp lệ.

Ví dụ về hoạt động của processor:

- Lưu trữ dữ liệu khách hàng trên nền tảng đám mây theo cấu hình và thời hạn do controller xác định.
- Gửi email giao dịch theo danh sách và nội dung do controller cung cấp.
- Vận hành hệ thống tính lương theo quy tắc và dữ liệu của doanh nghiệp.
- Hỗ trợ xử lý yêu cầu khách hàng bằng cách truy cập hồ sơ theo phạm vi được cấp.
- Sao lưu và khôi phục dữ liệu theo yêu cầu dịch vụ.
- Xử lý dữ liệu theo thuật toán được controller phê duyệt và chỉ cho mục đích đã thống nhất.

Processor có thể quyết định phương tiện không thiết yếu như cách tổ chức nhóm hỗ trợ, công cụ giám sát nội bộ hoặc cấu hình kỹ thuật chi tiết, nếu hợp đồng và pháp luật cho phép. Tuy nhiên, khi processor tự quyết định một mục đích mới, ví dụ sử dụng dữ liệu để quảng cáo cho chính mình, huấn luyện sản phẩm riêng hoặc bán dữ liệu, hoạt động đó có thể vượt khỏi vai trò xử lý thay mặt và làm phát sinh trách nhiệm khác.

Processor thường cần bảo đảm nhân sự được ủy quyền và chịu nghĩa vụ bảo mật, triển khai biện pháp an toàn phù hợp, hỗ trợ controller thực hiện nghĩa vụ, thông báo sự cố, kiểm soát nhà thầu phụ và xử lý dữ liệu khi kết thúc dịch vụ theo hợp đồng và pháp luật áp dụng.

## 4. Phân biệt controller và processor

| Tiêu chí | Data controller | Data processor |
|---|---|---|
| Vai trò chính | Quyết định mục đích và phương tiện thiết yếu của xử lý | Xử lý thay mặt controller theo chỉ dẫn |
| Mục đích xử lý | Xác định mục đích hoặc quyết định vì sao cần xử lý | Không tự đặt mục đích riêng cho hoạt động được giao |
| Loại dữ liệu | Xác định loại dữ liệu cần thiết cho mục đích | Xử lý loại dữ liệu trong phạm vi được ủy quyền |
| Chủ thể dữ liệu | Xác định nhóm người có dữ liệu được xử lý | Tiếp cận dữ liệu của nhóm đó để cung cấp dịch vụ |
| Thời hạn lưu giữ | Xác định yêu cầu lưu giữ theo mục đích và nghĩa vụ | Thực hiện thời hạn và chỉ dẫn xóa/hoàn trả đã thống nhất |
| Bên nhận dữ liệu | Quyết định việc chia sẻ và mục đích chia sẻ | Chỉ chia sẻ theo chỉ dẫn hoặc căn cứ được phép |
| Quyền của chủ thể dữ liệu | Chịu trách nhiệm tổ chức quy trình đáp ứng yêu cầu theo vai trò và luật áp dụng | Hỗ trợ controller khi nhận yêu cầu liên quan đến dữ liệu đang xử lý |
| Nhà thầu phụ | Quyết định hoặc phê duyệt việc sử dụng processor theo cơ chế áp dụng | Chỉ sử dụng subprocessor theo điều kiện được phép và chịu trách nhiệm theo thỏa thuận |
| Giám sát | Lựa chọn, đánh giá và giám sát processor | Cung cấp thông tin, bằng chứng và hỗ trợ kiểm tra |
| Sự cố dữ liệu | Đánh giá nghĩa vụ, quyết định thông báo và điều phối trách nhiệm của controller | Thông báo kịp thời cho controller và hỗ trợ điều tra, khắc phục |
| Trách nhiệm | Chịu trách nhiệm về các quyết định thuộc phạm vi kiểm soát của mình | Chịu trách nhiệm về nghĩa vụ áp dụng cho processor và cam kết hợp đồng |

Không nên phân loại vai trò chỉ dựa vào tên gọi trong hợp đồng hoặc sơ đồ tổ chức. Cần xem ai thực sự quyết định mục đích, ai có quyền quyết định phương tiện thiết yếu, dữ liệu được dùng ra sao và các bên thực hiện những hoạt động nào.

## 5. Mục đích và phương tiện xử lý

Phân biệt controller và processor phụ thuộc nhiều vào việc xác định ai quyết định mục đích và phương tiện xử lý. Cần hiểu hai khái niệm này theo hoạt động thực tế.

### 5.1. Mục đích xử lý

Mục đích xử lý trả lời câu hỏi: dữ liệu được xử lý để làm gì? Ví dụ:

- Tạo và quản lý tài khoản người dùng.
- Thực hiện hợp đồng mua bán hoặc cung cấp dịch vụ.
- Xử lý thanh toán và đối soát.
- Gửi thông báo về đơn hàng hoặc thay đổi dịch vụ.
- Phát hiện gian lận và bảo vệ hệ thống.
- Đáp ứng nghĩa vụ lưu trữ hoặc báo cáo theo pháp luật.

Một tổ chức có thể có nhiều mục đích khác nhau đối với cùng một tập dữ liệu. Mỗi mục đích cần được xác định và đánh giá riêng về tính cần thiết, cơ sở xử lý, phạm vi dữ liệu, thời hạn và người nhận.

### 5.2. Phương tiện thiết yếu

Phương tiện thiết yếu thường liên quan đến các quyết định quan trọng như loại dữ liệu, nhóm chủ thể, bên nhận, thời hạn lưu giữ và cách thức sử dụng có ảnh hưởng đáng kể đến quyền của cá nhân. Người quyết định những yếu tố này có thể là controller hoặc đồng controller tùy bối cảnh và luật áp dụng.

### 5.3. Phương tiện kỹ thuật không thiết yếu

Processor có thể được phép lựa chọn chi tiết kỹ thuật để thực hiện dịch vụ, ví dụ loại máy chủ, cách phân vùng lưu trữ, cơ chế sao lưu hoặc công cụ giám sát, miễn là đáp ứng chỉ dẫn, tiêu chuẩn bảo mật và giới hạn hợp đồng. Việc processor lựa chọn chi tiết kỹ thuật không tự động khiến họ trở thành controller.

Ranh giới giữa phương tiện thiết yếu và không thiết yếu có thể khác nhau theo pháp luật và bối cảnh. Khi quyết định của nhà cung cấp ảnh hưởng đến mục đích, phạm vi, nhóm dữ liệu hoặc quyền của cá nhân, cần đánh giá lại vai trò thay vì mặc định đó chỉ là lựa chọn kỹ thuật.

## 6. Xác định vai trò theo hoạt động thực tế

Một tổ chức có thể là controller trong một hoạt động, processor trong hoạt động khác và có thể đồng kiểm soát cùng một bên trong hoạt động thứ ba. Vai trò không nhất thiết cố định cho toàn bộ hợp đồng hoặc toàn bộ tổ chức.

### 6.1. Câu hỏi để xác định vai trò

Khi phân tích một hoạt động xử lý, hãy hỏi:

1. Ai quyết định dữ liệu được xử lý vì mục đích gì?
2. Ai xác định nhóm chủ thể dữ liệu và loại dữ liệu cần thu thập?
3. Ai quyết định dữ liệu được chia sẻ với ai và để làm gì?
4. Ai xác định thời hạn lưu giữ hoặc tiêu chí xóa?
5. Bên cung cấp dịch vụ có thể dùng dữ liệu cho mục đích riêng không?
6. Bên nào đưa ra chỉ dẫn và bên nào thực hiện chỉ dẫn?
7. Ai có trách nhiệm tiếp nhận và phản hồi yêu cầu của chủ thể dữ liệu?
8. Ai quyết định cách xử lý khi mục đích hoặc phạm vi thay đổi?
9. Các bên có cùng quyết định một mục đích hoặc phương tiện thiết yếu không?
10. Thực tế vận hành có khớp với cách phân vai trong hợp đồng không?

### 6.2. Ví dụ về một bên có nhiều vai trò

Một công ty công nghệ cung cấp dịch vụ quản lý nhân sự cho doanh nghiệp. Khi công ty công nghệ lưu trữ hồ sơ nhân viên của khách hàng theo chỉ dẫn, công ty có thể là processor. Nhưng công ty công nghệ cũng thu thập thông tin liên hệ của người đại diện khách hàng để quản lý hợp đồng và thanh toán dịch vụ của chính mình. Với hoạt động quản lý quan hệ thương mại đó, công ty có thể tự quyết định mục đích và đóng vai trò controller.

Do đó, không nên ghi một nhãn vai trò duy nhất cho toàn bộ mối quan hệ nếu có nhiều hoạt động xử lý khác nhau. Nên lập bản đồ theo từng mục đích hoặc hoạt động xử lý và xác định vai trò tương ứng.

## 7. Joint controllers và các bên thứ ba

### 7.1. Đồng kiểm soát (joint controllers)

Trong một số trường hợp, hai hoặc nhiều bên cùng quyết định mục đích và phương tiện thiết yếu của một hoạt động xử lý. Khi đó, tùy khuôn khổ pháp luật áp dụng, các bên có thể được xem là đồng kiểm soát. Việc cùng sử dụng một nhà cung cấp hoặc cùng nhận lợi ích từ dữ liệu không tự động làm phát sinh đồng kiểm soát; cần có sự tham gia thực chất vào quyết định xử lý.

Ví dụ, hai doanh nghiệp cùng thiết kế chương trình khách hàng thân thiết, cùng quyết định dữ liệu nào được thu thập, mục đích phân tích, nhóm đối tượng nhận ưu đãi và cách chia sẻ hồ sơ giữa hai bên. Hoạt động đó có thể cần đánh giá khả năng đồng kiểm soát theo luật áp dụng.

Khi có đồng kiểm soát, các bên cần xác định bằng văn bản cách phân chia trách nhiệm, đặc biệt về cung cấp thông tin minh bạch, xử lý yêu cầu của chủ thể dữ liệu, bảo mật, thông báo sự cố và đầu mối liên hệ. Thỏa thuận phân chia trách nhiệm nội bộ không nhất thiết loại bỏ quyền của cá nhân hoặc trách nhiệm pháp lý mà luật quy định.

### 7.2. Bên thứ ba (third party)

Bên thứ ba là một chủ thể khác tham gia hoặc nhận dữ liệu trong hoạt động xử lý nhưng không nhất thiết là controller, processor hay đồng controller trong cùng quan hệ. Cách định nghĩa chính thức phụ thuộc vào pháp luật áp dụng. Ví dụ, một tổ chức có thể nhận dữ liệu theo mục đích riêng và trở thành controller độc lập đối với hoạt động xử lý tiếp theo.

Không nên cho rằng mọi bên nhận dữ liệu đều là processor. Một đối tác nhận dữ liệu để tự cung cấp dịch vụ riêng có thể tự quyết định mục đích và trách nhiệm của mình. Trước khi chia sẻ, cần xác định vai trò, căn cứ chia sẻ, mục đích, phạm vi dữ liệu, trách nhiệm bảo vệ và cơ chế thông báo cho chủ thể dữ liệu.

### 7.3. Subprocessor (bên xử lý phụ)

Processor có thể thuê một nhà cung cấp khác để thực hiện một phần dịch vụ, ví dụ dùng trung tâm dữ liệu, dịch vụ gửi email hoặc nhà thầu hỗ trợ. Nhà cung cấp phụ này thường được gọi là subprocessor nếu xử lý dữ liệu thay mặt processor trong chuỗi dịch vụ.

Việc sử dụng subprocessor cần tuân thủ điều kiện của controller, hợp đồng và pháp luật áp dụng. Processor cần bảo đảm subprocessor chịu các nghĩa vụ bảo vệ dữ liệu phù hợp và duy trì trách nhiệm theo thỏa thuận chính. Controller cần có cơ chế biết, đánh giá và phản đối hoặc chấp thuận thay đổi theo điều khoản đã thống nhất.

## 8. Trách nhiệm quản trị của controller

Controller cần quản trị toàn bộ hoạt động xử lý thuộc phạm vi mình quyết định. Các trách nhiệm cụ thể tùy luật áp dụng, nhưng về mặt quản trị thường bao gồm:

- Xác định mục đích xử lý rõ ràng, hợp pháp và cần thiết.
- Xác định cơ sở hoặc điều kiện xử lý theo pháp luật.
- Chỉ thu thập dữ liệu phù hợp và giới hạn trong phạm vi cần thiết.
- Cung cấp thông tin minh bạch cho chủ thể dữ liệu theo yêu cầu áp dụng.
- Xác định thời hạn lưu giữ và tiêu chí xóa hoặc ẩn danh.
- Bảo đảm quyền truy cập và chia sẻ dữ liệu được kiểm soát.
- Lựa chọn processor có năng lực và biện pháp bảo vệ phù hợp.
- Ký thỏa thuận xử lý dữ liệu và đưa chỉ dẫn rõ ràng.
- Theo dõi việc thực hiện nghĩa vụ của processor và subprocessor.
- Đánh giá tác động và quản lý rủi ro khi pháp luật yêu cầu hoặc khi mức rủi ro đòi hỏi.
- Thiết lập quy trình tiếp nhận yêu cầu của chủ thể dữ liệu.
- Điều phối ứng phó sự cố và thực hiện nghĩa vụ thông báo thuộc trách nhiệm của mình.
- Duy trì hồ sơ, bằng chứng và khả năng giải trình.

Controller không thể chuyển toàn bộ trách nhiệm bằng một điều khoản ghi rằng processor “chịu mọi trách nhiệm về dữ liệu”. Hợp đồng có thể phân bổ công việc và trách nhiệm giữa các bên, nhưng không tự động loại bỏ nghĩa vụ pháp lý mà controller phải thực hiện.

## 9. Trách nhiệm quản trị của processor

Processor cần thực hiện dịch vụ đúng phạm vi, bảo vệ dữ liệu và hỗ trợ controller. Các nghĩa vụ cụ thể tùy luật và hợp đồng, nhưng một mô hình quản trị phù hợp thường gồm:

- Chỉ xử lý dữ liệu theo chỉ dẫn hợp lệ và phạm vi được ủy quyền.
- Bảo đảm người được phép tiếp cận dữ liệu chịu nghĩa vụ bảo mật.
- Áp dụng biện pháp kỹ thuật và tổ chức phù hợp với rủi ro.
- Hỗ trợ controller đáp ứng yêu cầu của chủ thể dữ liệu khi có thể.
- Hỗ trợ đánh giá tác động, rà soát và cung cấp thông tin cần thiết.
- Thông báo cho controller khi phát hiện sự cố hoặc vi phạm dữ liệu theo thời hạn đã thống nhất và luật áp dụng.
- Không sử dụng subprocessor nếu chưa đáp ứng điều kiện chấp thuận hoặc thông báo đã thỏa thuận.
- Lưu hồ sơ xử lý và cung cấp bằng chứng trong phạm vi cần thiết.
- Hỗ trợ kiểm toán hoặc đánh giá theo điều khoản hợp đồng.
- Hoàn trả, xóa hoặc xử lý dữ liệu khi kết thúc dịch vụ theo chỉ dẫn và nghĩa vụ lưu giữ áp dụng.
- Thông báo khi nhận được chỉ dẫn có vẻ vi phạm pháp luật, theo cơ chế phù hợp.

Processor cần có cơ chế quản lý chỉ dẫn để tránh xử lý dựa trên yêu cầu không rõ nguồn hoặc không đúng thẩm quyền. Khi controller yêu cầu thay đổi mục đích hoặc mở rộng dữ liệu, processor nên xác minh chỉ dẫn, đánh giá tác động và cập nhật hợp đồng trước khi triển khai.

## 10. Thỏa thuận xử lý dữ liệu (Data Processing Agreement)

Khi controller thuê processor xử lý dữ liệu, các bên thường cần thỏa thuận xử lý dữ liệu (Data Processing Agreement - DPA) hoặc điều khoản tương đương trong hợp đồng. DPA làm rõ phạm vi, chỉ dẫn, trách nhiệm và cơ chế giám sát. DPA không thay thế hợp đồng dịch vụ hoặc nghĩa vụ pháp luật, mà bổ sung nội dung chuyên biệt về xử lý dữ liệu.

### 10.1. Nội dung cần có

| Thành phần | Nội dung cần xác định |
|---|---|
| Các bên và vai trò | Controller, processor và đầu mối chịu trách nhiệm |
| Đối tượng xử lý | Loại dịch vụ hoặc hoạt động xử lý được thuê |
| Thời hạn | Thời gian xử lý và điều kiện kết thúc |
| Mục đích | Mục đích mà processor được phép xử lý dữ liệu |
| Loại dữ liệu | Nhóm dữ liệu cá nhân được xử lý |
| Nhóm chủ thể dữ liệu | Khách hàng, nhân viên, người dùng hoặc nhóm khác |
| Chỉ dẫn | Cách ban hành, thay đổi, xác minh và lưu trữ chỉ dẫn của controller |
| Bảo mật | Nghĩa vụ bảo mật của nhân sự và kiểm soát truy cập |
| An toàn xử lý | Biện pháp kỹ thuật, tổ chức và cơ chế kiểm tra |
| Subprocessor | Điều kiện sử dụng, thông báo, chấp thuận và trách nhiệm |
| Quyền của cá nhân | Hỗ trợ tiếp nhận và xử lý yêu cầu |
| Sự cố dữ liệu | Thời hạn, nội dung, đầu mối và hỗ trợ ứng phó |
| Đánh giá và kiểm toán | Báo cáo, quyền kiểm tra, phạm vi và xử lý phát hiện |
| Chuyển dữ liệu | Địa điểm, bên nhận, cơ chế và điều kiện chuyển dữ liệu |
| Kết thúc dịch vụ | Hoàn trả, xóa dữ liệu, bản sao lưu và xác nhận |
| Trách nhiệm và phối hợp | Phân bổ công việc, chi phí, thông báo và xử lý tranh chấp |

### 10.2. Chỉ dẫn xử lý

Chỉ dẫn cần đủ cụ thể để processor hiểu dữ liệu nào được xử lý, cho mục đích gì, bằng thao tác nào, trong thời hạn nào và ai có quyền yêu cầu thay đổi. Chỉ dẫn có thể nằm trong hợp đồng, phụ lục, cấu hình dịch vụ hoặc văn bản được phê duyệt, nhưng cần có khả năng truy xuất và xác minh.

Nếu chỉ dẫn thay đổi qua email hoặc hệ thống yêu cầu, tổ chức cần bảo đảm người gửi có thẩm quyền và nội dung được lưu lại. Chỉ dẫn mơ hồ như “sử dụng dữ liệu để cải thiện dịch vụ” cần được làm rõ về loại dữ liệu, mục đích, phạm vi, thời hạn và quyền truy cập.

### 10.3. Hợp đồng không thay thế giám sát

DPA là nền tảng phân định trách nhiệm nhưng không tự chứng minh processor tuân thủ. Controller vẫn cần thẩm định trước khi ký, đánh giá định kỳ, theo dõi sự cố, xem xét báo cáo assurance, kiểm tra subprocessor và xác minh việc xóa dữ liệu khi kết thúc.

## 11. Lựa chọn và giám sát processor

Việc lựa chọn processor là một quyết định quản trị rủi ro. Giá thành hoặc tính năng sản phẩm không đủ để đánh giá một nhà cung cấp có phù hợp với dữ liệu và dịch vụ được giao hay không.

### 11.1. Thẩm định trước khi lựa chọn

Controller nên đánh giá:

- Năng lực kỹ thuật và tổ chức để bảo vệ dữ liệu.
- Kinh nghiệm xử lý loại dữ liệu và quy mô tương tự.
- Quản lý danh tính, quyền đặc quyền và xác thực.
- Mã hóa, quản lý khóa, sao lưu và phục hồi.
- Giám sát, ghi nhật ký và ứng phó sự cố.
- Quản lý lỗ hổng, thay đổi và phát triển phần mềm.
- Địa điểm xử lý và cơ chế chuyển dữ liệu.
- Danh sách subprocessor và chuỗi phụ thuộc.
- Khả năng cung cấp bằng chứng, báo cáo và hỗ trợ kiểm toán.
- Kế hoạch liên tục kinh doanh, thoát dịch vụ và hoàn trả dữ liệu.
- Lịch sử sự cố, phát hiện và hành động khắc phục.

### 11.2. Giám sát trong thời gian cung cấp dịch vụ

Giám sát cần dựa trên mức độ nhạy cảm của dữ liệu, quy mô xử lý, khả năng ảnh hưởng và mức độ phụ thuộc. Có thể kết hợp:

- Rà soát báo cáo assurance hoặc chứng nhận.
- Theo dõi SLA và chỉ số dịch vụ.
- Xem xét báo cáo sự cố và hành động khắc phục.
- Đánh giá thay đổi subprocessor, địa điểm hoặc dịch vụ.
- Kiểm tra việc thực hiện chỉ dẫn và giới hạn mục đích.
- Rà soát quyền truy cập và tài khoản hỗ trợ.
- Thực hiện kiểm tra hoặc kiểm toán theo hợp đồng.
- Kiểm thử khả năng hoàn trả, xóa và chuyển dữ liệu.

### 11.3. Đánh giá lại khi có thay đổi

Đánh giá lại khi nhà cung cấp thay đổi kiến trúc, địa điểm, subprocessor, mục đích sử dụng, loại dữ liệu, quyền hỗ trợ hoặc cơ chế bảo mật. Sự cố nghiêm trọng, báo cáo kiểm toán có phát hiện lớn hoặc thay đổi pháp luật cũng có thể kích hoạt đánh giá lại.

Không nên chỉ đánh giá processor một lần trước khi ký rồi xem kết quả đó có hiệu lực vô thời hạn. Rủi ro của quan hệ xử lý dữ liệu thay đổi theo dịch vụ, công nghệ, nhân sự và chuỗi cung ứng.

## 12. Quyền của chủ thể dữ liệu và phối hợp giữa các bên

Chủ thể dữ liệu có thể có các quyền theo pháp luật áp dụng, ví dụ quyền được thông tin, truy cập, sửa, xóa, hạn chế hoặc phản đối một số hoạt động xử lý. Danh mục và điều kiện thực hiện quyền không giống nhau ở mọi khuôn khổ pháp lý.

Controller thường chịu trách nhiệm tổ chức quy trình tiếp nhận, xác minh và phản hồi yêu cầu. Processor cần hỗ trợ controller khi dữ liệu nằm trong hệ thống do processor vận hành hoặc khi cần truy xuất, sửa, xuất hoặc xóa dữ liệu.

Quy trình phối hợp nên quy định:

- Kênh tiếp nhận và đầu mối chịu trách nhiệm.
- Cách xác minh danh tính người yêu cầu.
- Cách chuyển yêu cầu đến đúng controller.
- Thời hạn processor phải tìm kiếm hoặc cung cấp dữ liệu.
- Cách sửa, xuất, hạn chế hoặc xóa dữ liệu trong hệ thống.
- Cách xử lý bản sao lưu, nhật ký và dữ liệu ở subprocessor.
- Cách ghi nhận kết quả và bằng chứng phản hồi.

Processor không nên tự ý trả lời một yêu cầu về quyền của cá nhân theo quyết định riêng nếu hợp đồng yêu cầu chuyển đến controller, trừ khi pháp luật hoặc tình huống cụ thể yêu cầu khác. Đồng thời, processor cần có quy trình chuyển tiếp kịp thời để controller không bỏ lỡ thời hạn pháp lý.

## 13. Sự cố dữ liệu và phối hợp ứng phó

Sự cố liên quan đến dữ liệu cá nhân có thể xảy ra ở controller, processor hoặc subprocessor. Một sự cố tại nhà cung cấp có thể ảnh hưởng đến dữ liệu của nhiều khách hàng; một sự cố tại controller cũng có thể liên quan đến hệ thống do processor vận hành.

### 13.1. Trách nhiệm phối hợp

Processor cần thông báo cho controller theo thời hạn hợp đồng và yêu cầu pháp luật áp dụng, cung cấp thông tin sẵn có, bảo toàn bằng chứng và hỗ trợ điều tra. Controller đánh giá phạm vi, loại dữ liệu, nhóm chủ thể, hậu quả, nghĩa vụ thông báo và hành động giảm thiểu thuộc trách nhiệm của mình.

### 13.2. Nội dung thông báo ban đầu

Thông báo ban đầu nên cung cấp thông tin đã biết, chẳng hạn:

- Thời điểm phát hiện và thời điểm sự cố có thể bắt đầu.
- Hệ thống, dịch vụ và loại dữ liệu liên quan.
- Nhóm chủ thể dữ liệu có thể bị ảnh hưởng.
- Bản chất sự cố và dấu hiệu truy cập, mất, thay đổi hoặc gián đoạn.
- Biện pháp ngăn chặn và khắc phục đã thực hiện.
- Đầu mối điều phối và lịch cập nhật tiếp theo.
- Thông tin còn thiếu và kế hoạch xác minh.

Không nên trì hoãn thông báo theo hợp đồng chỉ vì điều tra chưa hoàn tất nếu điều khoản yêu cầu thông báo ban đầu sớm. Cần gửi thông tin đã xác nhận, nêu rõ phần chưa biết và cập nhật theo tiến độ.

### 13.3. Quy trình cần được kiểm thử

Các bên nên kiểm thử danh sách liên hệ, thời hạn, kênh dự phòng, quy trình bảo toàn nhật ký, quyền truy cập điều tra và cơ chế ra quyết định. Nếu processor chỉ có thể liên hệ controller trong giờ hành chính trong khi dịch vụ hoạt động liên tục, đây là khoảng trống cần được xử lý trước khi xảy ra sự cố.

## 14. Chuyển dữ liệu và địa điểm xử lý

Dữ liệu cá nhân có thể được lưu trữ hoặc truy cập từ nhiều quốc gia, vùng lãnh thổ hoặc môi trường đám mây. Việc chuyển dữ liệu xuyên biên giới hoặc cho phép truy cập từ xa có thể chịu yêu cầu pháp lý, hợp đồng và chính sách riêng.

Controller cần xác định:

- Dữ liệu được lưu ở đâu và có thể được truy cập từ đâu.
- Processor và subprocessor nào tham gia xử lý.
- Dữ liệu có được chuyển tiếp đến bên khác không.
- Cơ chế pháp lý hoặc điều kiện áp dụng cho việc chuyển dữ liệu.
- Biện pháp bảo vệ trong quá trình truyền, lưu trữ và truy cập.
- Cách thông báo và phê duyệt khi địa điểm thay đổi.
- Bằng chứng cần lưu để chứng minh việc đánh giá và kiểm soát.

Processor cần minh bạch về địa điểm và chuỗi xử lý trong phạm vi hợp đồng, thông báo thay đổi theo cơ chế đã thống nhất và không tự ý chuyển dữ liệu ngoài phạm vi được phép.

Không nên giả định rằng mã hóa hoặc điều khoản bảo mật tự động giải quyết mọi yêu cầu chuyển dữ liệu. Nghĩa vụ cụ thể phụ thuộc pháp luật của các khu vực liên quan, loại dữ liệu, vai trò của các bên và điều kiện chuyển.

## 15. Kết thúc quan hệ xử lý dữ liệu

Khi dịch vụ kết thúc, controller cần bảo đảm dữ liệu được hoàn trả, chuyển sang nhà cung cấp khác hoặc xóa theo chỉ dẫn và nghĩa vụ lưu giữ áp dụng. Việc đóng tài khoản dịch vụ hoặc chấm dứt hợp đồng không tự động chứng minh dữ liệu đã bị xóa khỏi mọi bản sao.

Kế hoạch kết thúc nên bao gồm:

- Xác định dữ liệu, bản sao, nhật ký và cấu hình thuộc phạm vi bàn giao.
- Chọn định dạng và phương thức chuyển giao có thể sử dụng.
- Xác minh tính đầy đủ và toàn vẹn của dữ liệu được hoàn trả.
- Thu hồi tài khoản, khóa, kết nối và quyền truy cập của processor.
- Xác định thời hạn xóa dữ liệu chính, bản sao lưu và dữ liệu ở subprocessor.
- Xử lý dữ liệu phải lưu giữ theo nghĩa vụ pháp lý hoặc tranh chấp hợp lệ.
- Nhận xác nhận hoàn trả hoặc xóa theo điều khoản.
- Duy trì hỗ trợ chuyển đổi trong thời gian cần thiết.
- Lưu bằng chứng và cập nhật risk register, danh mục nhà cung cấp.

Processor cần thực hiện chỉ dẫn kết thúc theo hợp đồng, bảo đảm subprocessor thực hiện nghĩa vụ tương ứng và cung cấp bằng chứng trong phạm vi được yêu cầu. Nếu dữ liệu phải được giữ lại vì nghĩa vụ pháp lý, cần xác định phạm vi, thời hạn, mục đích và quyền truy cập trong thời gian lưu giữ đó.

## 16. Ví dụ thực tế: doanh nghiệp thuê nền tảng chăm sóc khách hàng

Một doanh nghiệp bán lẻ cung cấp dịch vụ chăm sóc khách hàng qua điện thoại, email và ứng dụng. Doanh nghiệp thu thập tên, số điện thoại, địa chỉ giao hàng, lịch sử đơn hàng và nội dung trao đổi để xử lý yêu cầu, giao hàng và bảo hành. Doanh nghiệp thuê một nhà cung cấp SaaS lưu trữ hồ sơ, định tuyến yêu cầu và hỗ trợ tìm kiếm dữ liệu.

### 16.1. Xác định vai trò

Doanh nghiệp quyết định mục đích sử dụng dữ liệu, loại dữ liệu, nhóm khách hàng, thời hạn lưu giữ và nhóm nhân viên được truy cập. Doanh nghiệp thường là controller đối với hoạt động quản lý khách hàng.

Nhà cung cấp SaaS lưu trữ và xử lý hồ sơ theo cấu hình, chỉ dẫn và phạm vi dịch vụ. Với hoạt động này, nhà cung cấp thường là processor. Nhà cung cấp có thể chọn chi tiết kỹ thuật như cách phân vùng lưu trữ hoặc công cụ giám sát, miễn là đáp ứng hợp đồng và không tự ý thay đổi mục đích.

Nếu nhà cung cấp muốn sử dụng nội dung trao đổi để phát triển sản phẩm hoặc huấn luyện mô hình của chính họ, cần đánh giá riêng mục đích, vai trò, căn cứ và quyền của chủ thể dữ liệu. Không thể mặc định hoạt động này nằm trong chỉ dẫn xử lý ban đầu.

### 16.2. Kiểm soát và điều khoản cần thiết

| Chủ đề | Trách nhiệm controller | Trách nhiệm processor |
|---|---|---|
| Mục đích và dữ liệu | Xác định mục đích, loại dữ liệu và giới hạn cần thiết | Chỉ xử lý trong phạm vi được giao |
| Quyền truy cập | Phê duyệt nhóm người dùng và vai trò nghiệp vụ | Bảo vệ tài khoản vận hành, giới hạn nhân sự hỗ trợ |
| Bảo mật | Xác định yêu cầu và giám sát đáp ứng | Triển khai mã hóa, nhật ký và kiểm soát kỹ thuật đã cam kết |
| Yêu cầu của khách hàng | Tiếp nhận, xác minh và quyết định phản hồi | Hỗ trợ tìm kiếm, xuất, sửa hoặc xóa dữ liệu |
| Sự cố | Đánh giá nghĩa vụ và quyết định thông báo | Thông báo kịp thời, bảo toàn bằng chứng và hỗ trợ điều tra |
| Subprocessor | Xem xét và chấp thuận theo cơ chế hợp đồng | Công khai thay đổi, ràng buộc nghĩa vụ và giám sát bên phụ |
| Kết thúc dịch vụ | Chỉ dẫn bàn giao hoặc xóa dữ liệu | Hoàn trả, xóa và cung cấp xác nhận theo thỏa thuận |

### 16.3. Tình huống phát sinh

Nhà cung cấp thông báo một subprocessor mới sẽ hỗ trợ phân tích chất lượng cuộc gọi. Controller cần xác định subprocessor có tiếp cận nội dung cuộc gọi hay dữ liệu nhận dạng không, mục đích xử lý là gì, dữ liệu được lưu ở đâu, ai có quyền truy cập và điều khoản có yêu cầu chấp thuận trước hay không.

Nếu subprocessor cần sử dụng bản ghi cuộc gọi cho mục đích riêng, các bên phải đánh giá lại vai trò và căn cứ xử lý. Nếu subprocessor chỉ phân tích theo chỉ dẫn của processor để cung cấp dịch vụ cho controller, cần cập nhật đánh giá chuỗi xử lý, hợp đồng và bằng chứng kiểm soát.

Ví dụ cho thấy vai trò được xác định theo từng hoạt động, không chỉ theo tên công ty. Một nhà cung cấp có thể là processor đối với dữ liệu khách hàng trong hệ thống SaaS, nhưng là controller đối với dữ liệu liên hệ và thanh toán của chính khách hàng doanh nghiệp.

## 17. Hồ sơ và bằng chứng quản trị vai trò

Để chứng minh việc phân vai và giám sát, tổ chức cần duy trì hồ sơ có thể truy xuất.

| Hồ sơ | Nội dung |
|---|---|
| Bản đồ hoạt động xử lý | Mục đích, dữ liệu, chủ thể dữ liệu, bên tham gia và luồng dữ liệu |
| Đánh giá vai trò | Căn cứ xác định controller, processor, đồng controller hoặc bên thứ ba |
| Hợp đồng và DPA | Chỉ dẫn, phạm vi, nghĩa vụ, subprocessor, sự cố, kiểm toán và kết thúc |
| Đánh giá nhà cung cấp | Năng lực, kiểm soát, chứng nhận, rủi ro và quyết định lựa chọn |
| Danh mục subprocessor | Tên, dịch vụ, dữ liệu, địa điểm, trạng thái phê duyệt và ngày rà soát |
| Bằng chứng chỉ dẫn | Yêu cầu xử lý, phê duyệt, thay đổi và lịch sử trao đổi |
| Hồ sơ sự cố | Thời điểm thông báo, phạm vi, bằng chứng, hành động và cập nhật |
| Hồ sơ quyền cá nhân | Yêu cầu nhận được, chuyển tiếp, phản hồi và kết quả |
| Báo cáo giám sát | SLA, kiểm toán, đánh giá định kỳ, phát hiện và khắc phục |
| Hồ sơ kết thúc | Bàn giao, thu hồi quyền, xác nhận xóa và nghĩa vụ còn lại |

Hồ sơ cần được bảo vệ theo mức độ nhạy cảm. Không nên đưa dữ liệu cá nhân thực tế vào bảng theo dõi nếu chỉ cần mã tham chiếu. Quyền truy cập, thời hạn lưu giữ và lịch sử thay đổi của hồ sơ cần được kiểm soát.

## 18. Những sai lầm thường gặp

- **Tin vào nhãn hợp đồng:** gọi một bên là processor dù bên đó thực tế tự quyết định mục đích xử lý.
- **Cho rằng thuê ngoài chuyển hết trách nhiệm:** controller không còn theo dõi hoặc giải trình về hoạt động xử lý.
- **Gộp mọi hoạt động vào một vai trò:** không phân biệt hoạt động nhà cung cấp xử lý thay mặt với hoạt động họ thực hiện cho mục đích riêng.
- **Nhầm phương tiện kỹ thuật với mục đích:** cho rằng processor lựa chọn công cụ kỹ thuật thì tự động trở thành controller, hoặc bỏ qua khi họ quyết định mục đích mới.
- **DPA quá chung:** không nêu loại dữ liệu, chỉ dẫn, thời hạn, sự cố, subprocessor và cách kết thúc.
- **Không kiểm soát chỉ dẫn:** chấp nhận yêu cầu thay đổi từ người không có thẩm quyền hoặc không lưu lịch sử.
- **Bỏ qua subprocessor:** không biết dữ liệu được chuyển cho ai và ở đâu.
- **Dựa hoàn toàn vào chứng nhận:** không kiểm tra phạm vi, ngoại lệ, kỳ báo cáo và trách nhiệm phía khách hàng.
- **Không có quy trình phối hợp quyền cá nhân:** processor không biết cách chuyển yêu cầu, controller không nhận được thông tin đúng hạn.
- **Thông báo sự cố chậm:** hợp đồng không có đầu mối, thời hạn hoặc kênh liên lạc dự phòng.
- **Không quản lý dữ liệu khi kết thúc:** bỏ sót bản sao lưu, tài khoản, dữ liệu ở subprocessor hoặc nghĩa vụ lưu giữ.
- **Coi một công ty chỉ có một vai trò:** không đánh giá vai trò theo từng hoạt động xử lý cụ thể.

## 19. Bài tập tự kiểm tra

**Tình huống:** Một ngân hàng thuê nhà cung cấp nền tảng phân tích hành vi để phát hiện giao dịch bất thường. Ngân hàng xác định mục đích chống gian lận, loại dữ liệu giao dịch được cung cấp và ngưỡng cảnh báo cần sử dụng. Nhà cung cấp vận hành nền tảng, lựa chọn hạ tầng và mô hình kỹ thuật. Trong hợp đồng, nhà cung cấp đề xuất giữ lại dữ liệu đầu vào trong thời hạn dài hơn để “cải thiện mô hình”, đồng thời muốn chia sẻ dữ liệu đã loại bỏ một số trường nhận dạng với công ty liên kết.

Hãy thực hiện các yêu cầu sau:

1. Xác định vai trò của ngân hàng và nhà cung cấp đối với hoạt động phát hiện gian lận ban đầu.
2. Phân biệt phương tiện kỹ thuật mà nhà cung cấp có thể lựa chọn với quyết định về mục đích xử lý.
3. Phân tích đề xuất giữ dữ liệu lâu hơn và sử dụng dữ liệu để cải thiện mô hình.
4. Xác định thông tin cần làm rõ về dữ liệu đã loại bỏ trường nhận dạng và việc chia sẻ với công ty liên kết.
5. Đề xuất điều khoản DPA, kiểm soát và bằng chứng cần có trước khi chấp thuận thay đổi.
6. Nêu cách đánh giá lại vai trò nếu nhà cung cấp tự quyết định sử dụng dữ liệu cho mục đích riêng.

Một phương án tốt cần xác định ngân hàng thường là controller đối với mục đích chống gian lận mà ngân hàng quyết định; nhà cung cấp thường là processor khi vận hành nền tảng theo chỉ dẫn. Việc giữ dữ liệu lâu hơn hoặc sử dụng để cải thiện mô hình có thể làm thay đổi mục đích, thời hạn và vai trò, nên cần làm rõ dữ liệu, khả năng tái nhận dạng, mục đích, bên nhận, căn cứ xử lý và yêu cầu pháp luật. Không nên xem việc loại bỏ một số trường nhận dạng là bằng chứng đủ để kết luận dữ liệu đã ẩn danh. Mọi thay đổi cần được đánh giá, phê duyệt, ghi nhận và phản ánh trong hợp đồng trước khi triển khai.

## Kết luận

Data controller và data processor được phân biệt chủ yếu dựa trên việc ai quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý, và ai thực hiện xử lý thay mặt theo chỉ dẫn. Một tổ chức có thể giữ các vai trò khác nhau trong những hoạt động khác nhau; vì vậy cần đánh giá theo luồng dữ liệu và quyết định thực tế, không chỉ dựa vào nhãn hợp đồng. Controller cần xác định mục đích, lựa chọn và giám sát processor, bảo đảm nghĩa vụ thuộc trách nhiệm của mình được thực hiện. Processor cần tuân thủ chỉ dẫn, bảo vệ dữ liệu, kiểm soát subprocessor, hỗ trợ quyền cá nhân và phối hợp ứng phó sự cố. DPA, hồ sơ vai trò, bằng chứng giám sát và kế hoạch kết thúc giúp biến việc phân vai thành cơ chế quản trị có thể kiểm chứng.
