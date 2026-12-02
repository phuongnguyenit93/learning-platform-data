# Mục đích, loại dữ liệu và thời hạn lưu giữ

**Chương:** Thông báo quyền riêng tư  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — học bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một học viên đọc thông báo của nền tảng học trực tuyến: “Chúng tôi thu thập thông tin người dùng nhằm cung cấp, nâng cấp và phát triển dịch vụ; thông tin được lưu trong thời gian cần thiết”. Những câu này nghe hợp lý, nhưng học viên vẫn không biết **thông tin nào** được dùng để **làm việc gì**, **được giữ đến lúc nào**, và liệu kết quả học tập có bị chia sẻ cho nhà tuyển dụng hay không. Nhóm kỹ thuật cũng khó từ thông báo ấy quyết định trường nào được phép xuất và khi nào phải xóa.

Một **thông báo quyền riêng tư (privacy notice)** hữu ích phải tạo được mối liên hệ rõ ràng giữa **mục đích xử lý**, **loại dữ liệu cá nhân** và **thời hạn hoặc tiêu chí lưu giữ**. Đây không phải ba đoạn văn độc lập: **mục đích** giúp giải thích **vì sao cần dữ liệu**; **loại dữ liệu** cho biết **điều gì thực sự bị xử lý**; **thời hạn lưu** cho biết **khi nào nhu cầu hoặc căn cứ giữ phù hợp kết thúc**. Các yếu tố này còn phải nhất quán với hệ thống, bên nhận, quyền của cá nhân và quy tắc xóa dữ liệu.

> **Lưu ý pháp lý:** Thành phần thông báo, thời điểm cung cấp, căn cứ, quyền, ngoại lệ và thời hạn giữ phụ thuộc pháp luật áp dụng, quan hệ giữa các tổ chức và từng loại dữ liệu. Trong một số chế độ như GDPR, việc nêu thời hạn lưu hoặc tiêu chí xác định thời hạn là một nội dung minh bạch quan trọng; không thể suy ra cùng một danh mục hoặc con số thời hạn áp dụng tại mọi quốc gia. Bài học là phương pháp thiết kế và đánh giá, không phải mẫu pháp lý có thể công bố ngay mà không kiểm tra.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **thông báo quyền riêng tư**, **mục đích xử lý**, **loại dữ liệu**, **thời hạn lưu giữ** và những tài liệu/quy trình liên quan.
2. Viết một mô tả mục đích **cụ thể, dễ hiểu**, đủ để người dùng biết dữ liệu được sử dụng cho hoạt động nào.
3. Trình bày **nhóm dữ liệu cá nhân và nguồn phát sinh**, bao gồm dữ liệu quan sát, dữ liệu suy luận, dữ liệu bên thứ ba và log kỹ thuật.
4. Diễn đạt **thời hạn lưu hoặc tiêu chí xác định thời hạn** theo loại dữ liệu và mục đích, tránh hứa xóa ngay hoặc giữ vô hạn không có lý do.
5. Xây dựng bảng liên kết **mục đích × dữ liệu × lưu giữ**, gắn với bên nhận, căn cứ, quyền và hành động vòng đời.
6. Dùng bảng này để kiểm tra thay đổi sản phẩm, luồng dữ liệu, yêu cầu của cá nhân và tính minh bạch trong toàn hệ thống.

## 2. Thông báo quyền riêng tư là gì — và không phải là gì?

**Thông báo quyền riêng tư** là cách tổ chức giải thích cho cá nhân **ai xử lý dữ liệu của họ, dữ liệu gì, vì mục đích nào, bằng cách nào trong phạm vi đáng kể, trong bao lâu và họ có quyền/lựa chọn gì** theo quy định áp dụng. Nó có thể được trình bày tại màn hình đăng ký, điểm thu thập dữ liệu, cài đặt ứng dụng, biểu mẫu nhân sự hoặc một trang tài liệu dễ tiếp cận.

Thông báo **khác** với những khái niệm sau:

| Khái niệm | Chức năng chính | Vì sao không thay thế được thông báo? |
|---|---|---|
| **Điều khoản sử dụng** | Quy định quan hệ sử dụng sản phẩm hoặc dịch vụ. | Chấp nhận điều khoản không đồng nghĩa cá nhân đã được thông tin đầy đủ về mọi hoạt động dữ liệu, càng không tự tạo sự đồng ý hợp lệ. |
| **Cơ sở xử lý** | Trả lời vì sao một hoạt động được phép theo chế độ pháp luật áp dụng. | Có căn cứ không miễn nghĩa vụ giải thích dữ liệu, mục đích, bên nhận, lưu giữ và quyền. |
| **Sự đồng ý** | Một lựa chọn/căn cứ có thể được sử dụng với điều kiện hiệu lực riêng. | Nhấn “Đồng ý” không biến một mô tả mơ hồ thành minh bạch hoặc hợp pháp. |
| **Chính sách bảo mật nội bộ** | Hướng dẫn nhân viên thực thi bảo vệ dữ liệu, phân quyền và xử lý sự cố. | Tài liệu nội bộ không tự cho cá nhân biết điều gì đang xảy ra với dữ liệu của họ. |
| **Hồ sơ hoạt động xử lý / danh mục dữ liệu** | Giúp tổ chức quản trị hoạt động, luồng, trách nhiệm và bằng chứng. | Thường quá kỹ thuật để công bố trực tiếp, nhưng phải là nguồn đối chiếu cho thông báo. |
| **Lịch lưu giữ (retention schedule)** | Đặt quy tắc thời hạn, mốc tính và hành động khi đến hạn. | Thông báo cần diễn đạt dễ hiểu các quy tắc phù hợp, không chỉ trỏ tới một mã chính sách người dùng không tiếp cận được. |

Một thông báo tốt **không phải một tấm khiên pháp lý**. Nếu ứng dụng thực sự thu dữ liệu khác những gì thông báo nêu, các câu chữ dù chuẩn cũng không sửa được hành vi xử lý. Privacy by Design yêu cầu **tài liệu và hành vi hệ thống nhất quán**.

## 3. Ba thành phần phải được đọc cùng nhau

Hãy xem ba câu minh họa:

- **Mục đích:** “Lưu tiến độ bài học để bạn tiếp tục khóa học khi đăng nhập lại”.
- **Loại dữ liệu:** “Mã tài khoản, mã khóa, bài học gần nhất và trạng thái hoàn thành”.
- **Thời hạn/tiêu chí:** “Giữ theo vòng đời sử dụng khóa học và lịch lưu giữ đã được xác định cho hồ sơ tiến độ; khi điều kiện xóa được đáp ứng, dữ liệu sẽ được xử lý theo quy trình tương ứng”.

Đây là một khung thông tin có liên kết, nhưng **chưa phải bản công bố hoàn chỉnh** nếu thời hạn cụ thể/tiêu chí vẫn chưa được xác định rõ trong thực tế. Tổ chức cần hoàn thiện tiêu chí sao cho người đọc có thể hiểu **điều gì quyết định thời điểm hết hạn** và những ngoại lệ có thể áp dụng.

### Nếu thiếu một thành phần, sẽ xảy ra gì?

| Thiếu thông tin | Hậu quả đối với cá nhân | Hậu quả đối với thiết kế |
|---|---|---|
| **Không rõ mục đích** | Không biết tại sao thông tin bị dùng, khó nhận ra cách dùng mới. | Không thể kiểm tra có thu thập hoặc chia sẻ quá mức không. |
| **Không rõ loại dữ liệu** | Không biết hệ thống có thu log, cookie, vị trí, thông tin suy luận hoặc dữ liệu từ đối tác không. | Kiểm thử API và kiểm kê dữ liệu khó phát hiện chênh lệch so với lời công bố. |
| **Không rõ thời hạn lưu** | Không biết dữ liệu sẽ tồn tại sau khi đóng tài khoản hoặc hoàn tất giao dịch bao lâu. | Thiếu trigger xóa, trách nhiệm xử lý bản sao và kiểm soát dữ liệu tồn dư. |

**Nguyên tắc:** ghi theo **hoạt động xử lý**, không phải viết một đoạn “chúng tôi thu tên, email, IP, cookie, kết quả học, dữ liệu thanh toán và lưu theo nhu cầu” rồi để người đọc tự đoán dữ liệu nào dùng cho mục đích nào.

## 4. Mô tả mục đích: phải cụ thể đến mức nào?

Mục đích là câu trả lời cho **“để đạt kết quả gì?”**, không phải tên công nghệ hoặc mục tiêu kinh doanh quá rộng.

| Mô tả mơ hồ | Vấn đề | Cách diễn đạt có thể kiểm tra |
|---|---|---|
| “Nâng cao trải nghiệm người dùng”. | Không biết tính năng, dữ liệu, đầu ra. | “Lưu bài học gần nhất để bạn tiếp tục khi quay lại tài khoản”. |
| “Phân tích hành vi người dùng”. | Có thể bao gồm theo dõi rộng khắp, hồ sơ hóa hoặc quảng cáo. | “Ghi nhận lỗi khi nộp bài, phiên bản ứng dụng và thời điểm để phát hiện, sửa lỗi tính năng nộp bài”. |
| “Hỗ trợ hoạt động kinh doanh”. | Không giới hạn được cách dùng tiếp theo. | “Lưu thông tin đơn hàng để xử lý mua khóa và hỗ trợ yêu cầu hoàn tiền”. |
| “Liên hệ khi cần”. | Không rõ nội dung, kênh, tần suất. | “Gửi email về thay đổi bảo mật quan trọng của tài khoản”. |
| “Cá nhân hóa dịch vụ”. | Không rõ có dùng hồ sơ suy luận hay chia sẻ cho ai. | “Dùng khóa đã hoàn thành và chủ đề học yêu thích để xếp hạng gợi ý khóa tiếp theo trong ứng dụng”. |
| “Nghiên cứu và AI”. | Không phân biệt thử nghiệm kỹ thuật và đánh giá cá nhân. | “Đánh giá chất lượng bộ gợi ý khóa trên dữ liệu được giới hạn trong phạm vi cụ thể…”, rồi hoàn thiện thông tin đầu ra và rủi ro. |

**Mô tả mục đích không phải căn cứ xử lý.** Một câu rõ ràng chưa tự tạo quyền xử lý. Tổ chức còn phải đánh giá căn cứ, tính cần thiết, minh bạch, quyền, điều kiện chuyên biệt và trách nhiệm của các bên theo luật áp dụng.

### Tách mục đích khi có ranh giới đáng kể

Một trường email có thể được dùng để:

1. Đăng nhập và đặt lại mật khẩu.
2. Gửi chứng từ liên quan đến giao dịch.
3. Thông báo sự kiện an toàn có liên quan đến tài khoản.
4. Gửi bản tin giới thiệu khóa học tùy chọn.

Nếu gộp tất cả thành “liên lạc với người dùng”, cá nhân khó phân biệt thông tin dịch vụ với quảng cáo, và hệ thống khó xử lý việc rút đồng ý hay thay đổi lựa chọn tiếp thị. Tuy nhiên, cũng **không cần một mục đích cho mỗi lệnh SQL**. Nên tách các hoạt động khi **mục đích, bên nhận, điều kiện, hệ quả hoặc thời hạn** khác nhau một cách có ý nghĩa.

## 5. Phân loại dữ liệu sao cho cá nhân hiểu được

Thông báo cần đủ cụ thể để người đọc biết **những loại thông tin thực tế được xử lý**, không đòi họ hiểu tên cột database hay mã event nội bộ.

| Nhóm dữ liệu | Ví dụ dễ hiểu | Nguồn phát sinh cần xem |
|---|---|---|
| **Định danh và liên hệ** | Tên, địa chỉ email, số điện thoại, mã tài khoản. | Người dùng cung cấp, quản trị viên doanh nghiệp cấp hoặc đối tác chuyển đến. |
| **Thông tin hồ sơ và quyền truy cập** | Vai trò người học, khóa được phân công, đơn vị/tổ chức liên kết. | Người dùng, quản trị viên tổ chức, hệ thống quyền. |
| **Giao dịch và thanh toán** | Mã đơn, sản phẩm mua, trạng thái thanh toán, thông tin hóa đơn cần thiết. | Người dùng, hệ thống bán hàng, nhà cung cấp thanh toán. |
| **Hoạt động học tập** | Khóa học, tiến độ, bài đã mở, kết quả kiểm tra và chứng nhận. | Hệ thống học và hành động của học viên. |
| **Dữ liệu hỗ trợ** | Nội dung yêu cầu, tệp gửi kèm, thông tin xử lý ticket. | Người gửi yêu cầu, nhân viên hỗ trợ và hệ thống liên quan. |
| **Dữ liệu kỹ thuật và an toàn** | Địa chỉ IP, loại trình duyệt, log đăng nhập, mã phiên, lỗi ứng dụng. | Thiết bị, website, ứng dụng, dịch vụ bảo mật. |
| **Tùy chọn và tiếp thị** | Lựa chọn nhận tin, loại khóa quan tâm, lịch sử đăng ký/hủy đăng ký. | Người dùng, nền tảng email và hệ thống quản lý lựa chọn. |
| **Dữ liệu suy luận** | Khóa được gợi ý, nhãn nguy cơ bỏ học, điểm dự đoán. | Mô hình thống kê/AI từ dữ liệu khác. |
| **Dữ liệu có thể nhạy cảm** | Những trường thuộc diện bảo vệ đặc biệt theo quy định áp dụng. | Tùy chức năng; cần xem điều kiện và bảo vệ riêng nếu thực sự xử lý. |
| **Dữ liệu của người thứ ba** | Tên đồng nghiệp trong ticket, thông tin người được mời học. | Có thể do người khác tải lên hoặc cung cấp thay. |

**Đừng coi mã định danh, cookie hoặc IP là “không phải dữ liệu cá nhân” chỉ vì không chứa tên.** Khả năng liên kết trực tiếp hoặc gián tiếp với một người có thể khiến chúng thuộc phạm vi dữ liệu cá nhân. Tương tự, dữ liệu đã băm, mã giả hoặc tổng hợp ở nhóm quá nhỏ vẫn cần đánh giá khả năng tái nhận diện.

### Mức chi tiết của thông báo

**Quá chung:** “Chúng tôi thu thập dữ liệu kỹ thuật”.  
**Rõ hơn:** “Khi bạn truy cập, chúng tôi có thể ghi địa chỉ IP, thời điểm truy cập, loại trình duyệt và mã lỗi để bảo vệ tài khoản và chẩn đoán sự cố”.

**Quá chung:** “Chúng tôi xử lý dữ liệu học tập”.  
**Rõ hơn:** “Chúng tôi ghi khóa học được phân công, bài đã hoàn thành, điểm kiểm tra và thời điểm hoàn thành để hiển thị tiến độ và cấp chứng nhận theo chương trình”.

Mẫu viết rõ hơn vẫn phải **đúng với thu thập thực tế**; không liệt kê nhóm dữ liệu theo kiểu “có thể bao gồm mọi thứ” để phòng mọi hoạt động tương lai.

## 6. Nguồn dữ liệu và cách thu thập cũng ảnh hưởng thông báo

Hai học viên có cùng địa chỉ email trong hệ thống nhưng cách email đi vào hệ thống có thể khác:

- **Người học tự cung cấp:** trực tiếp điền biểu mẫu tài khoản.
- **Khách hàng doanh nghiệp cung cấp:** quản trị viên nhân sự tải danh sách email để cấp tài khoản đào tạo.
- **Hệ thống tự quan sát:** tạo log IP, thời điểm đăng nhập và hoạt động ứng dụng.
- **Đối tác chuyển đến:** nền tảng xác thực, thanh toán hoặc hệ thống được tích hợp cung cấp trường dữ liệu trong phạm vi hợp lệ.
- **Hệ thống suy luận:** một mô hình tạo nhóm quan tâm hoặc điểm rủi ro trên cơ sở dữ liệu đầu vào.

Thông báo có thể cần giải thích nguồn và loại thông tin khác nhau theo **thu thập trực tiếp/gián tiếp** và quy định áp dụng. Với dữ liệu do một tổ chức khác cung cấp, cần làm rõ **bên nào chịu trách nhiệm thông tin cho cá nhân, khi nào và bằng phương thức gì**; không nên suy ra “khách hàng doanh nghiệp đã tải lên” nghĩa là nền tảng không cần xem nghĩa vụ minh bạch.

### Từ dữ liệu gốc đến dữ liệu dẫn xuất

Giả sử LearnHub lưu lịch sử học để học viên tiếp tục bài. Sau đó nhóm phân tích tạo nhãn “khả năng bỏ học cao”. Nhãn này là **dữ liệu suy luận mới có thể liên quan đến cá nhân** và phục vụ mục đích khác với chỉ hiển thị tiến độ. Thông báo cần được rà soát về mục đích, loại dữ liệu được tạo, người nhận và hệ quả nếu hoạt động có ảnh hưởng đáng kể, không chỉ mô tả các trường người học trực tiếp nhập.

## 7. Thời hạn lưu giữ: con số hay tiêu chí?

Thời hạn lưu giữ không luôn là “X ngày sau khi thu”. Có trường hợp thời gian được xác định bằng **một con số cụ thể**, có trường hợp bằng **tiêu chí hoặc mốc sự kiện**, và có thể có ngoại lệ hợp lệ. Điều quan trọng là người đọc hiểu **điều gì quyết định dữ liệu được giữ trong bao lâu**.

| Kiểu mô tả | Ví dụ cách viết | Điều phải bảo đảm |
|---|---|---|
| **Thời hạn cố định** | “Log chẩn đoán được giữ tối đa [thời hạn theo chính sách đã phê duyệt] từ lúc ghi nhận”. | Phải có thời hạn thật, phương pháp xóa và phạm vi áp dụng. |
| **Theo sự kiện bắt đầu/kết thúc** | “Giữ dữ liệu tiến độ trong thời gian khóa học còn thuộc tài khoản và [khoảng thời gian] sau sự kiện kết thúc được xác định”. | Làm rõ sự kiện nào, cách tính và ngoại lệ. |
| **Theo vòng đời quan hệ dịch vụ** | “Giữ hồ sơ tài khoản trong thời gian tài khoản hoạt động, sau đó xử lý theo lịch lưu giữ áp dụng cho từng nhóm dữ liệu”. | Không để “sau đó” thành một thời gian vô hạn chưa chốt. |
| **Theo nghĩa vụ pháp lý phù hợp** | “Một số chứng từ giao dịch được giữ theo nghĩa vụ lưu hồ sơ áp dụng trong [phạm vi và thời hạn cụ thể/tiêu chí được xác nhận]”. | Xác định nghĩa vụ thực tế; tránh viện dẫn mơ hồ mọi luật. |
| **Theo ngoại lệ có giới hạn** | “Trong trường hợp phát sinh tranh chấp cần lưu chứng cứ hợp lệ, phạm vi dữ liệu liên quan có thể được giữ thêm trong thời gian ngoại lệ còn hiệu lực”. | Có người quyết định, căn cứ, phạm vi và kỳ rà soát ngoại lệ. |

**Không nên viết duy nhất:** “Lưu trong thời gian cần thiết cho mục đích kinh doanh hoặc theo quyết định của chúng tôi”. Câu này hầu như không cho cá nhân hiểu thời gian hay tiêu chí. Nếu không thể công bố một con số chung vì tùy nhóm dữ liệu, hãy mô tả **tiêu chí cụ thể theo nhóm**, các mốc và ngoại lệ có thể áp dụng.

### Tại sao không tự điền một con số “chuẩn”?

Hồ sơ thanh toán, hồ sơ tuyển dụng, log an toàn, chứng nhận đào tạo và dữ liệu tiếp thị có thể chịu những mục đích và nghĩa vụ khác nhau. Không có cơ sở để tự khẳng định mọi dữ liệu phải lưu “30 ngày”, “12 tháng” hay “7 năm”. Thời hạn được công bố phải lấy từ **lịch lưu giữ và đánh giá pháp lý/nghiệp vụ đã phê duyệt**, rồi khớp với cấu hình kỹ thuật. Các con số trong ví dụ đào tạo, nếu có, phải được ghi rõ là **giả định**, không phải yêu cầu pháp luật.

## 8. Mốc bắt đầu, tiêu chí kết thúc và ngoại lệ lưu giữ

Một quy tắc tốt có thể trả lời:

1. **Dữ liệu nào?** Ví dụ ticket hỗ trợ, log đăng nhập, tiến độ học, chứng từ giao dịch.
2. **Giữ vì mục đích gì?** Cung cấp khóa học, chứng minh giao dịch, an toàn thông tin hay mục đích được xác định khác.
3. **Bắt đầu tính từ khi nào?** Lúc tạo bản ghi, đóng ticket, hoàn tất khóa, kết thúc hợp đồng hoặc mốc đã phê duyệt.
4. **Kết thúc khi nào?** Theo số ngày/tháng/năm đã quyết định hoặc tiêu chí rõ ràng.
5. **Có lý do giữ thêm hợp lệ không?** Ví dụ nghĩa vụ hồ sơ hoặc tình huống tranh chấp cụ thể; không phải mọi bản ghi đều được giữ do một ngoại lệ hẹp.
6. **Khi hết hạn phải làm gì?** Xóa, hủy, ẩn danh phù hợp hoặc thực hiện cách xử lý khác theo luật và chính sách.
7. **Ai thực thi, ai xác nhận?** Data Owner, đội vận hành, nhà cung cấp và đầu mối quyền riêng tư nếu cần.

### Tránh “retention = từ ngày tạo bản ghi” cho mọi hoạt động

Ví dụ, hệ thống lưu **ticket hỗ trợ** có thể chốt thời hạn tính từ **ngày đóng ticket**, không phải ngày người dùng gửi yêu cầu; hồ sơ **đào tạo** có thể có mốc hoàn tất chương trình; log **sự cố** có thể có quy tắc riêng khi đang điều tra. Nếu thông báo nói “giữ X tháng sau khi kết thúc” thì hệ thống phải xác định được **kết thúc sự kiện gì**, không để đội kỹ thuật tự hiểu mỗi nơi một cách.

### Ngoại lệ cần đúng phạm vi

Một yêu cầu giữ lại chứng từ cho tranh chấp không phải lý do tự động giữ cả lịch sử duyệt bài hoặc quảng cáo. Cần giới hạn **bản ghi liên quan, căn cứ, thời điểm rà soát và quyền truy cập**. Khi ngoại lệ không còn áp dụng, phải đánh giá việc xóa theo quy tắc gốc hoặc quyết định hợp lệ mới.

## 9. Ma trận mẫu: mục đích × dữ liệu × thời hạn

Giả định **LearnHub** là nền tảng học trực tuyến phục vụ người dùng cá nhân (B2C), khách hàng doanh nghiệp (B2B) và nhân viên hỗ trợ. Bảng dưới minh họa **cấu trúc thông báo** và logic quản trị. Các ô **[cần phê duyệt]** là những việc phải hoàn thành trước khi công bố; đây **không phải thông báo hoặc lịch lưu giữ được phê duyệt**.

| Mục đích | Loại dữ liệu có liên quan | Tiêu chí/thời hạn lưu cần công bố sau phê duyệt | Ranh giới và lưu ý |
|---|---|---|---|
| **Tạo và duy trì tài khoản** | Email/mã tài khoản, thông tin xác thực và phiên đăng nhập. | Theo thời gian tài khoản hoạt động và quy tắc xử lý sau đóng tài khoản **[cần phê duyệt]**. | Không gộp tiếp thị vào mục đích đăng nhập. |
| **Ghi tiến độ và cấp chứng nhận** | Mã khóa, bài hoàn thành, điểm/kết quả, chứng nhận. | Theo chương trình học và chính sách hồ sơ tiến độ/chứng nhận **[cần phê duyệt]**. | Phân biệt khóa B2C và khóa do B2B phân công. |
| **Xử lý mua khóa và hoàn tiền** | Mã đơn, dịch vụ mua, trạng thái thanh toán, dữ liệu chứng từ cần thiết. | Theo nghĩa vụ và nhu cầu giao dịch hợp lệ, với thời hạn cụ thể **[cần phê duyệt]**. | Không tự giữ toàn bộ hồ sơ người học vì nghĩa vụ chứng từ. |
| **Gửi thông báo dịch vụ** | Email/thiết bị đích, loại thông báo, trạng thái gửi cần thiết. | Theo vòng đời của thông báo và quy tắc log gửi **[cần phê duyệt]**. | Tách thông báo dịch vụ khỏi bản tin quảng cáo. |
| **Gửi bản tin tùy chọn** | Email, lựa chọn nhận tin, sự kiện đăng ký/rút lựa chọn. | Theo thời gian mục đích còn phù hợp và quy tắc bằng chứng lựa chọn **[cần phê duyệt]**. | Đáp ứng lựa chọn và kênh dừng gửi theo điều kiện xử lý. |
| **Hỗ trợ người dùng** | Ticket, liên hệ, nội dung phản ánh, tệp đính kèm nếu có. | Tính theo mốc đóng ticket và mục đích hỗ trợ hoặc nghĩa vụ liên quan **[cần phê duyệt]**. | Ticket có thể chứa dữ liệu người thứ ba; giảm và che dữ liệu không cần. |
| **Bảo vệ tài khoản, điều tra sự cố** | IP, log đăng nhập, thời điểm, mã lỗi, thao tác quản trị cần thiết. | Theo chính sách log an toàn và ngoại lệ điều tra hợp lệ **[cần phê duyệt]**. | Log cũng có thể là dữ liệu cá nhân; hạn chế truy cập. |
| **Phân tích hiệu năng sản phẩm** | Mã lỗi, phiên bản ứng dụng, dữ liệu sự kiện tối thiểu. | Theo mục đích chẩn đoán và lịch xóa dữ liệu phân tích **[cần phê duyệt]**. | Kiểm tra SDK, cookie, khả năng định danh và bên nhận. |
| **Cá nhân hóa/gợi ý khóa nếu triển khai** | Khóa đã hoàn thành, sở thích, đầu ra suy luận. | Theo mục đích gợi ý và thời hạn của dữ liệu đầu vào/đầu ra **[cần phê duyệt]**. | Mục đích và rủi ro mới; không mặc định dùng toàn bộ lịch sử. |
| **Quản lý nhân viên nội bộ** | Tài khoản công việc, log truy cập; hồ sơ HR khi liên quan. | Theo từng nhóm dữ liệu HR/IT và nghĩa vụ áp dụng **[cần phê duyệt]**. | Không gộp log an toàn với đánh giá hiệu suất mà thiếu đánh giá mục đích riêng. |

### Đọc một dòng ma trận như thế nào?

Với dòng **Hỗ trợ người dùng**:

- **Mục đích:** tiếp nhận và giải quyết yêu cầu hỗ trợ.
- **Dữ liệu:** liên hệ, nội dung ticket, log liên quan; không tự thu toàn bộ hồ sơ học viên nếu không cần.
- **Lưu giữ:** phải xác định mốc đóng ticket, thời hạn/căn cứ giữ sau đó và cách xử lý tệp đính kèm.
- **Bên nhận:** dịch vụ ticket/nhân viên hỗ trợ có quyền theo nhiệm vụ.
- **Hành động kết thúc:** xóa hoặc xử lý theo chính sách đã phê duyệt, có kiểm soát đối với bản sao ở nhà cung cấp.

Đó là cách liên kết ba nội dung vào một **quyết định thực thi được**, thay vì chỉ liệt kê rời rạc trong thông báo.

## 10. Viết bằng ngôn ngữ dễ hiểu, có nhiều lớp thông tin

Thông báo đủ nội dung chưa chắc đã dễ đọc. Người dùng thường cần một câu trả lời ngắn đúng lúc, và khả năng xem chi tiết khi muốn.

### Cấu trúc nhiều lớp (layered privacy notice)

**Lớp 1 — tại điểm thu thập:** nêu mục đích trực tiếp, nhóm dữ liệu và điểm quan trọng về lựa chọn hoặc thời hạn khi thích hợp.

**Lớp 2 — bảng minh bạch theo hoạt động:** giải thích mục đích, dữ liệu, nguồn, bên nhận, thời hạn/tiêu chí và quyền/lựa chọn tương ứng.

**Lớp 3 — thông báo đầy đủ:** bao gồm danh tính và liên hệ bên liên quan, căn cứ xử lý, thông tin chuyển dữ liệu, quyền, cơ chế khiếu nại hay nội dung khác theo quy định áp dụng.

Một lớp ngắn **không được mâu thuẫn** với thông tin ở lớp dài. Cũng không nên giấu chi tiết quan trọng quá sâu để người dùng không thể biết trước khi quyết định.

### Ví dụ tại màn hình lưu tiến độ

> Chúng tôi lưu bài học gần nhất và tiến độ hoàn thành để bạn tiếp tục khóa học khi quay lại tài khoản. Xem [Thông tin về dữ liệu và thời gian lưu] để biết loại dữ liệu, thời hạn hoặc tiêu chí lưu, bên nhận và quyền của bạn.

Chỉ dùng mẫu nếu chức năng thực tế đúng như mô tả và liên kết dẫn đến **thông tin đã được hoàn thiện**. Một nút “Xem chi tiết” không thể cứu một thông báo dài thiếu thời hạn hoặc dữ liệu đang xử lý.

### Ví dụ tại biểu mẫu hỗ trợ

> Chúng tôi dùng địa chỉ liên hệ, nội dung yêu cầu và thông tin kỹ thuật bạn gửi để xử lý sự cố. Vui lòng không gửi thông tin nhạy cảm không cần thiết. Hồ sơ hỗ trợ được giữ theo [thời hạn và mốc đã được phê duyệt, trình bày rõ tại đây] và có thể được xử lý bởi đơn vị cung cấp công cụ hỗ trợ theo điều kiện áp dụng.

Mẫu minh họa phải được **điền thông tin thực**, không công bố nguyên văn dấu ngoặc vuông. Cần cân nhắc nếu ticket có dữ liệu người khác, dữ liệu nhạy cảm hoặc nghĩa vụ lưu riêng.

## 11. Ví dụ một bảng thông báo dễ hiểu với các mục đã chốt

Một cấu trúc có thể đưa vào trang quyền riêng tư khi doanh nghiệp đã xác định nội dung thực tế:

| Chúng tôi làm gì? | Chúng tôi dùng thông tin nào? | Giữ trong bao lâu? |
|---|---|---|
| **Giúp bạn tiếp tục bài đang học.** | Mã tài khoản, khóa và bài học gần nhất, trạng thái hoàn thành. | Trong thời gian [khoảng/tiêu chí đã được phê duyệt], tính từ [mốc], sau đó xử lý theo [quy tắc đã xác định]. |
| **Xử lý đơn hàng và hoàn tiền.** | Thông tin đơn hàng, dịch vụ đã mua, chứng từ và trạng thái thanh toán cần thiết. | Theo [nghĩa vụ/tiêu chí và thời hạn thực tế], có thể khác thời hạn của tài khoản học. |
| **Giải quyết yêu cầu hỗ trợ.** | Thông tin liên hệ, nội dung ticket và dữ liệu chẩn đoán cần thiết. | [Khoảng thời gian] sau [mốc đóng ticket] trừ trường hợp có lý do lưu hợp lệ được nêu rõ. |

Các chỗ đặt trong **ngoặc vuông** là dữ liệu bắt buộc phải xác định trong quy trình triển khai. Bảng này chỉ là **mẫu biên tập**, không dùng làm privacy notice xuất bản khi vẫn còn placeholder.

### Khi không thể nêu một ngày xóa cố định

Có thể công bố **tiêu chí đủ rõ** thay vì một ngày cụ thể, ví dụ “trong thời gian tài khoản đang hoạt động và [khoảng thời gian xác định] sau khi đóng, trừ các thông tin giao dịch phải lưu theo nghĩa vụ liên quan”. Tuy nhiên, nếu câu vẫn chỉ là “giữ miễn là cần”, người đọc chưa có cơ sở biết *cần do điều kiện nào*.

## 12. Quy tắc lưu giữ trong hệ thống: dữ liệu gốc, bản sao và backup

Thông báo có thể trình bày ở cấp nhóm dữ liệu nhưng quy trình vận hành phải đủ khả năng thực hiện tại **các nơi dữ liệu tồn tại**.

~~~mermaid
flowchart TD
    A["Mục đích và loại dữ liệu trong privacy notice"] --> B["Retention rule được phê duyệt"]
    B --> C["Hệ thống chính"]
    B --> D["Kho phân tích / dữ liệu dẫn xuất"]
    B --> E["Cache, search index, file xuất"]
    B --> F["Đối tác / nhà cung cấp"]
    B --> G["Backup và quy trình khôi phục"]
    C --> H["Thực thi và đối soát kết quả"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I{"Đủ bằng chứng trong phạm vi?"}
    I -->|"Có"| J["Xác nhận trạng thái theo đúng phạm vi"]
    I -->|"Chưa"| K["Theo dõi lỗi, ngoại lệ và bản sao còn chờ"]
~~~

### Những khác biệt cần diễn đạt chính xác

- **Xóa khỏi giao diện:** người dùng không còn thấy dữ liệu nhưng dữ liệu có thể vẫn tồn tại ở backend.
- **Ẩn hoặc vô hiệu hóa tài khoản:** kiểm soát khả năng truy cập, chưa chắc xóa dữ liệu gốc.
- **Xóa logic (soft delete):** đánh dấu bản ghi không còn hoạt động, nhưng nội dung có thể vẫn lưu trong cơ sở dữ liệu.
- **Xóa dữ liệu có thể định danh:** xử lý bản ghi theo phương thức phù hợp; cần xác định phạm vi các bản sao và bằng chứng.
- **Ẩn danh:** cần đánh giá khả năng tái nhận diện; giả danh hoặc bỏ tên không tự tạo ra ẩn danh thực sự.
- **Backup:** thường có chu kỳ hết hạn riêng và có nguy cơ tái xuất hiện dữ liệu sau khi khôi phục; cần quy trình bảo vệ, giới hạn sử dụng và tái áp quyết định xóa nếu phù hợp.

Đừng viết “chúng tôi xóa ngay mọi thông tin khi bạn đóng tài khoản” nếu doanh nghiệp chưa xử lý được dữ liệu trong hóa đơn, log hợp lệ, kho BI, nhà cung cấp hoặc backup. Ngược lại, không nên dùng thực tế có backup để tuyên bố được phép giữ mọi dữ liệu vô thời hạn.

## 13. Mẫu metadata để kết nối thông báo với lịch lưu

Một hồ sơ nội bộ có thể giúp đội Privacy, Legal, Product và Engineering thống nhất nội dung công bố. Đây là **mẫu minh họa**, không phải một thời hạn hoặc cơ sở xử lý đã được xác nhận.

~~~yaml
notice_activity_id: PN-LEARN-02
notice_version: draft_1
subject_group: registered_learners
purpose:
  name: resume_learning
  public_description: >
    Luu bai hoc gan nhat va tien do hoan thanh de nguoi hoc
    tiep tuc khoa dang tham gia khi dang nhap lai.
data_categories:
  - learner_reference
  - course_reference
  - last_lesson_reference
  - completion_status
data_sources:
  - learner_actions_in_application
  - learning_service
recipients:
  - authorized_learning_services
lawful_basis_review: verify_for_applicable_regime
retention:
  policy_ref: APPROVED_LEARNING_PROGRESS_RETENTION
  trigger: to_be_defined_from_approved_policy
  duration_or_criteria: to_be_confirmed
  exceptions: assess_only_where_lawfully_applicable
  action_at_expiry: approved_delete_or_other_permitted_action
  technical_owner: learning_platform_team
rights_workflow_ref: PRIVACY_REQUESTS
publication_status: DRAFT_NOT_FOR_PUBLICATION
review_trigger:
  - purpose_change
  - new_data_category
  - new_recipient
  - retention_change
~~~

Thông tin trong hồ sơ **không được công bố khi còn trạng thái nháp**. Trước khi dùng, cần hoàn thiện mô tả công khai, căn cứ và điều kiện áp dụng, thời hạn/tiêu chí, bên nhận và quy trình quyền của chủ thể. Mã tham chiếu học viên cũng có thể là dữ liệu cá nhân nếu truy ra được người cụ thể.

### Vì sao cần phiên bản?

Giả sử tháng 1 nền tảng chỉ lưu trạng thái bài gần nhất, đến tháng 5 bổ sung điểm suy luận “khả năng bỏ học” gửi quản lý doanh nghiệp. Nếu thông báo không có phiên bản và mã mục đích, đội kiểm toán không biết người dùng từng được thông tin điều gì trước khi công cụ mới hoạt động. Phiên bản cần gắn với **nội dung thật đã công bố**, thời điểm có hiệu lực, phạm vi người dùng và thay đổi được phê duyệt.

## 14. Gắn thông báo với cơ sở xử lý và bên nhận mà không làm loãng trọng tâm

Ba nội dung trong tên bài **không đứng một mình**. Người đọc thường cần biết thêm **tổ chức nào xử lý, vì sao được phép, ai nhận dữ liệu và họ có thể làm gì**.

| Câu hỏi | Ví dụ cần giải thích | Lưu ý |
|---|---|---|
| **Ai quyết định mục đích?** | Nền tảng LearnHub, khách hàng doanh nghiệp hoặc các bên khác tùy hoạt động. | Vai trò controller/processor không thể suy ra chỉ từ tên hợp đồng. |
| **Căn cứ xử lý là gì?** | Căn cứ phù hợp được xác định theo chế độ pháp luật áp dụng. | Đồng ý chỉ là một cơ chế có thể có, không mặc định cho tất cả dữ liệu. |
| **Ai nhận dữ liệu?** | Nhân viên hỗ trợ được phân quyền, nhà cung cấp email/ticket, quản trị viên B2B trong phạm vi được xác định. | Không phải đối tác nào cũng được dùng dữ liệu cho mục đích riêng. |
| **Có chuyển dữ liệu ra ngoài nơi xử lý ban đầu không?** | Dịch vụ đám mây hoặc bên xử lý ở nơi khác nếu có. | Cần xác định yêu cầu chuyển dữ liệu và công bố phù hợp nếu luật áp dụng. |
| **Quyền của cá nhân?** | Được thông tin, truy cập, chỉnh sửa, xóa, phản đối, rút đồng ý hoặc các quyền tương ứng theo luật. | Điều kiện, ngoại lệ và thời hạn xử lý có thể khác nhau. |

**Ví dụ B2B:** doanh nghiệp A phân công nhân viên học khóa bảo mật. Dữ liệu tiến độ của nhân viên có thể được xử lý trong chương trình A, nhưng khóa cá nhân do nhân viên tự mua không tự trở thành dữ liệu được phép xuất cho quản trị viên A. Thông báo và hệ thống phải cùng phân biệt **mục đích, nhóm dữ liệu, bên nhận và phạm vi liên kết danh tính**.

## 15. Quyền của chủ thể và lời hứa về thời gian lưu

Một thông báo giải thích thời hạn không có nghĩa người dùng mất mọi quyền trước thời hạn đó. Tùy luật áp dụng, người dùng có thể yêu cầu truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối một số hoạt động và rút đồng ý cho mục đích tương ứng.

### Minh họa những yêu cầu khác nhau

| Yêu cầu | Cách dùng bảng mục đích–dữ liệu–lưu giữ | Điều không nên làm |
|---|---|---|
| **“Cho tôi xem dữ liệu của mình.”** | Tra hoạt động, loại dữ liệu, nguồn và hệ thống giữ để xác định phạm vi yêu cầu. | Chỉ xuất bảng tài khoản, bỏ sót ticket và dữ liệu suy luận khi thuộc phạm vi. |
| **“Thông tin liên hệ sai.”** | Xác định nguồn dữ liệu và các bản sao đang dùng cho mục đích liên lạc. | Chỉ sửa màn hình nhưng để nhà cung cấp gửi thư còn địa chỉ cũ. |
| **“Tôi không muốn nhận quảng cáo nữa.”** | Tìm mục đích tiếp thị, trạng thái lựa chọn và các bên nhận. | Xóa nhầm hồ sơ giao dịch thuộc mục đích khác có căn cứ giữ phù hợp. |
| **“Tôi muốn xóa dữ liệu.”** | Xem từng dòng về mục đích, thời hạn, ngoại lệ và hệ thống liên quan. | Hứa xóa mọi dữ liệu ngay trước khi kiểm tra nghĩa vụ giữ hợp lệ. |
| **“Vì sao vẫn còn hóa đơn sau khi đóng tài khoản?”** | Giải thích nhóm dữ liệu và tiêu chí lưu chứng từ đã được xác định. | Dùng câu “theo chính sách nội bộ” để né giải thích căn cứ và thời hạn thực tế. |

Một số dữ liệu có thể được giữ tiếp theo **căn cứ hoặc nghĩa vụ độc lập thực sự**. Việc giữ lại đó cần có phạm vi, mục đích, thời hạn và biện pháp hạn chế; không nên biến ngoại lệ thành lý do chung để không xóa các bản ghi không liên quan.

## 16. Thông báo đúng thời điểm và cách xử lý thu thập gián tiếp

Một trang thông báo hoàn chỉnh nhưng không được người dùng tìm thấy ở thời điểm thích hợp có thể không đạt mục tiêu minh bạch.

~~~mermaid
flowchart TD
    A["Đề xuất thu thập/xử lý dữ liệu"] --> B["Xác định mục đích, loại dữ liệu, nguồn"]
    B --> C["Xác định căn cứ, người nhận và lưu giữ"]
    C --> D["Viết thông báo rõ ràng, đúng bối cảnh"]
    D --> E["Cung cấp ở thời điểm theo yêu cầu áp dụng"]
    E --> F["Triển khai và kiểm thử hành vi thực tế"]
    F --> G{"Thay đổi mục đích, dữ liệu, thời hạn, bên nhận?"}
    G -->|"Có"| H["Đánh giá lại và cập nhật thông báo/quy trình"]
    H --> C
    G -->|"Không"| I["Duy trì rà soát định kỳ và xử lý quyền"]
~~~

**Thu thập trực tiếp:** thường có điểm tương tác rõ như biểu mẫu tài khoản, ticket, màn hình chọn nhận tin. Nên cung cấp thông tin tại nơi người dùng chuẩn bị gửi dữ liệu và liên kết đến phần chi tiết.

**Thu thập gián tiếp:** có thể đến từ khách hàng doanh nghiệp, đối tác xác thực, người mời học hoặc mô hình suy luận. Phải kiểm tra bên nào có trách nhiệm cung cấp thông tin, khi nào, liệu có ngoại lệ và các điều kiện cụ thể theo luật áp dụng. Không được mặc định “người dùng không trực tiếp nhập nên không cần thông báo”.

**Thay đổi đáng kể:** khi thêm dữ liệu GPS, tạo điểm dự đoán hoặc chia sẻ cho đối tác có mục đích mới, cần đánh giá liệu thông báo cũ còn đúng và điều kiện thông báo/lựa chọn trước khi xử lý được đáp ứng hay không. **Cập nhật âm thầm văn bản sau khi đã xử lý không tự hợp thức hóa cách dùng trước đó**.

## 17. Áp dụng Privacy by Design cho ba thành phần của thông báo

Một thông báo không nên được viết chỉ sau khi tính năng đã chạy. Từ lúc thiết kế, nhóm Product và Engineering có thể đặt các điều kiện:

| Điểm thiết kế | Câu hỏi | Kiểm soát đề xuất |
|---|---|---|
| **Biểu mẫu** | Trường nào bắt buộc, vì sao? | Thu tối thiểu, giải thích ngay tại trường quan trọng, tránh trường mặc định không cần. |
| **API response** | Có trả dữ liệu không thuộc mục đích màn hình? | DTO/view theo quyền và mục đích; kiểm tra payload thực tế. |
| **Event và SDK** | Có thu clickstream, IP, cookie hay mã thiết bị mà thông báo chưa đề cập? | Data contract, kiểm tra tracker và nguồn dữ liệu. |
| **Warehouse và AI** | Có tạo dữ liệu dẫn xuất hoặc hồ sơ hành vi mới? | Hồ sơ mục đích riêng, rà soát tính cần thiết, đầu ra và người nhận. |
| **Đối tác** | Có chuyển dữ liệu/thêm nhà thầu phụ hoặc dùng cho mục đích độc lập? | Rà soát vai trò, hợp đồng, thông báo và kiểm soát việc chia sẻ. |
| **Retention job** | Có xác định thời hạn, trigger và hành động khi đến hạn? | Lịch lưu giữ liên kết với bảng dữ liệu và hệ thống downstream. |
| **DSAR/quyền cá nhân** | Có tìm được dữ liệu và bản sao thuộc từng mục đích không? | Data inventory, lineage, workflow xóa và đối soát. |

### Quy tắc kiểm tra trước phát hành

Một tính năng có thể bị chặn khi:

- Chưa xác định **mục đích cụ thể** của một nhóm dữ liệu mới.
- API/event chứa trường dữ liệu chưa được đánh giá **cần thiết và minh bạch**.
- Chưa có **thời hạn/tiêu chí lưu** hoặc Owner chịu trách nhiệm xác định.
- Thông báo nói không chia sẻ dữ liệu nhưng luồng mới gửi sang nhà cung cấp.
- Chính sách hứa xóa dữ liệu nhưng không có đường thực thi hoặc xử lý ngoại lệ.

Đây là các điểm dừng có thể được tích hợp vào review thiết kế, pull request schema, kiểm thử và phê duyệt nhà cung cấp, tùy mức rủi ro.

## 18. Tình huống thực hành: cải thiện thông báo của LearnHub

**Hiện trạng:** LearnHub công bố:

> “Chúng tôi có thể thu thập mọi thông tin liên quan tới bạn để vận hành và phát triển dịch vụ. Dữ liệu được lưu cho đến khi không còn cần thiết và có thể được chia sẻ với đối tác.”

Trên thực tế, hệ thống có:

- Tài khoản và hồ sơ thanh toán.
- Tiến độ và điểm học viên.
- Nhật ký truy cập, dữ liệu lỗi và SDK phân tích.
- Tệp hỗ trợ do người dùng tải lên, đôi khi có thông tin người khác.
- Bản sao tiến độ trong BI và hệ thống báo cáo khách hàng doanh nghiệp.
- Một tính năng AI dự kiến dự đoán nguy cơ bỏ học.

### Bước 1 — Phân rã thành hoạt động

Thay vì một mô tả “vận hành và phát triển”, chia thành các nhóm: đăng nhập; ghi tiến độ; xử lý giao dịch; hỗ trợ; an toàn thông tin; phân tích hiệu năng; báo cáo đào tạo B2B; gợi ý/dự đoán nếu triển khai.

### Bước 2 — Ánh xạ dữ liệu, nguồn và bên nhận

Với từng nhóm, liệt kê trường thực sự cần, nguồn và nơi nhận. Ví dụ báo cáo B2B có thể chỉ bao gồm học viên thuộc chương trình doanh nghiệp được ủy quyền; không tự đưa lịch sử khóa tự mua của cùng người vào báo cáo. Dữ liệu AI suy luận phải được liệt kê như **đầu ra**, không chỉ thông tin học viên trực tiếp nhập.

### Bước 3 — Hoàn thiện lịch lưu giữ

Owner của mỗi hoạt động phải xác định **quy tắc đã phê duyệt**: mốc bắt đầu, thời hạn/tiêu chí, căn cứ ngoại lệ, các bản sao và hành động khi hết hạn. Không thể công bố lời hứa xóa “sau khi đóng tài khoản” khi vẫn thiếu phương án với BI hoặc tệp hỗ trợ.

### Bước 4 — Viết lại theo câu hỏi người dùng

| Người dùng hỏi | Trả lời cần có trong thông báo |
|---|---|
| “Vì sao cần email?” | Đăng nhập và liên lạc dịch vụ; mục đích tiếp thị nếu có phải được mô tả riêng. |
| “Doanh nghiệp của tôi xem được gì?” | Nhóm dữ liệu báo cáo, mục đích, phạm vi chương trình, vai trò và người nhận được xác định. |
| “Ứng dụng thu dữ liệu kỹ thuật gì?” | Các loại sự kiện/log/định danh liên quan, mục đích an toàn hoặc phân tích và bên nhận. |
| “Dữ liệu điểm học được giữ bao lâu?” | Thời hạn hoặc tiêu chí đã phê duyệt gắn với chương trình, các ngoại lệ và cách xử lý khi hết hạn. |
| “Đóng tài khoản rồi thì dữ liệu đâu?” | Phân biệt xóa tài khoản, dữ liệu giao dịch có nghĩa vụ giữ, bản sao và thời hạn xử lý phù hợp. |
| “AI có đánh giá tôi không?” | Mục đích suy luận, dữ liệu đầu vào/đầu ra, người nhận, tác động và quyền/lựa chọn tương ứng nếu tính năng được triển khai. |

### Bước 5 — Kiểm thử bằng hệ thống thực

- Kiểm tra request/response và event để xác nhận trường dữ liệu.
- Xem quyền của quản trị viên B2B, nhân viên hỗ trợ và bên nhận.
- So sánh retention schedule với job dọn dữ liệu, TTL cache và đối tác.
- Kiểm tra tình huống người dùng yêu cầu truy cập, sửa, rút đồng ý hoặc xóa.
- Đối chiếu thông báo được hiển thị tại điểm thu thập và phiên bản công bố.

**Kết quả mong muốn:** bất kỳ mô tả nào trong thông báo đều có **Owner và bằng chứng vận hành** tương ứng; bất kỳ hoạt động xử lý thực tế nào cũng có dòng mô tả minh bạch phù hợp.

## 19. Những sai sót phổ biến

1. **“Dùng dữ liệu để cải thiện dịch vụ”.** Quá rộng để hiểu mục đích và kiểm tra cách dùng mới.
2. **“Có thể thu mọi loại thông tin”.** Không giúp cá nhân biết dữ liệu thực sự được xử lý.
3. **“Giữ đến khi không cần thiết”.** Thiếu thời hạn hoặc tiêu chí đủ rõ, nhất là khi không xác định mốc kết thúc.
4. **Một thời hạn cho mọi dữ liệu.** Bỏ qua khác biệt giữa log, chứng từ, tiến độ, ticket và hồ sơ nhân sự.
5. **Chỉ mô tả dữ liệu người dùng nhập.** Bỏ sót IP, cookie, log, dữ liệu từ B2B và dữ liệu suy luận.
6. **Đánh đồng xóa trên UI với xóa hoàn toàn.** Bỏ qua BI, cache, file xuất, nhà cung cấp và backup.
7. **Nêu “đối tác” mà không rõ mục đích của bên nhận.** Có thể che giấu cách dùng độc lập hoặc luồng chuyển dữ liệu đáng kể.
8. **Hứa xóa ngay dù còn nghĩa vụ giữ hợp lệ.** Tạo lời công bố không đúng thực tế.
9. **Viện dẫn nghĩa vụ lưu để giữ mọi dữ liệu.** Một ngoại lệ hẹp không mặc nhiên áp dụng cho toàn bộ hồ sơ.
10. **Mặc định dữ liệu không tên là ẩn danh.** Mã tài khoản hoặc thống kê nhóm nhỏ vẫn có thể liên quan tới cá nhân.
11. **Cập nhật văn bản nhưng không kiểm tra SDK/API.** Hệ thống vẫn gửi dữ liệu ngoài phạm vi đã công bố.
12. **Chỉ có thông báo dài, không có thông tin tại điểm thu thập.** Người dùng khó hiểu đúng lúc cần quyết định.
13. **Không quản lý phiên bản.** Không biết thông tin nào có hiệu lực khi dữ liệu được thu hoặc mục đích thay đổi.
14. **Đưa thông tin nhạy cảm vào ví dụ công khai.** Mẫu tài liệu nên dùng dữ liệu giả định, tránh làm lộ hồ sơ thực.
15. **Đánh đồng thông báo với xin đồng ý.** Truyền đạt thông tin không tự tạo căn cứ hay quyền dùng lại dữ liệu.

## 20. Bài tập tự kiểm và lời giải

**Câu 1.** Thông báo ghi “chúng tôi xử lý dữ liệu để cải thiện trải nghiệm”. Người học cần thêm thông tin gì?

**Gợi ý trả lời:** Hoạt động/tính năng cụ thể, loại dữ liệu, nguồn, kết quả, bên nhận, thời hạn hoặc tiêu chí lưu, căn cứ và quyền/lựa chọn phù hợp. Không thể đánh giá minh bạch chỉ bằng một mục tiêu kinh doanh chung.

**Câu 2.** Trang web không yêu cầu tên, nhưng thu mã cookie, IP và lịch sử truy cập. Có nên liệt kê trong thông báo không?

**Gợi ý trả lời:** Có thể là dữ liệu cá nhân nếu liên kết được với người; phải kiểm kê và đánh giá theo luật áp dụng. Không nên bỏ qua chỉ vì dữ liệu tự thu hoặc không chứa họ tên.

**Câu 3.** Có được viết “chúng tôi xóa mọi dữ liệu ngay khi bạn đóng tài khoản” nếu vẫn có chứng từ giao dịch phải giữ hợp lệ?

**Gợi ý trả lời:** Không nên. Cần diễn đạt chính xác các nhóm dữ liệu được xóa, ngoại lệ có căn cứ, mục đích và thời hạn/tiêu chí giữ của những bản ghi liên quan, cùng cách thực hiện yêu cầu.

**Câu 4.** Privacy notice có thể không nêu một ngày xóa cố định cho từng người không?

**Gợi ý trả lời:** Có thể, nếu chế độ pháp luật cho phép nêu **tiêu chí xác định thời hạn** và tiêu chí đủ cụ thể, có thể hiểu và thực thi. Câu “đến khi cần” không tự đủ rõ. Phải xem luật áp dụng và nội dung được yêu cầu thực tế.

**Câu 5.** LearnHub có tính năng mới suy luận “nguy cơ bỏ học” và chia sẻ cho khách hàng B2B. Nhân viên Product nói thông báo đã có từ “phân tích”, vậy không cần sửa.

**Gợi ý trả lời:** Chưa có cơ sở kết luận. Cần đánh giá mục đích, dữ liệu suy luận, bên nhận, hệ quả, căn cứ, thông báo, quyền và mức rủi ro mới; cập nhật văn bản và quy trình trước khi triển khai theo điều kiện áp dụng.

**Câu 6.** Xóa dữ liệu trong database chính đã xong, nhưng BI và nhà cung cấp chưa xác nhận. Có được trả lời “đã xóa hoàn toàn” không?

**Gợi ý trả lời:** Không nên khi chưa có bằng chứng cho phạm vi đó. Cần theo dõi desired/observed state từng hệ thống, xử lý lỗi hoặc ngoại lệ và phản hồi chính xác theo nghĩa vụ áp dụng.

## 21. Checklist trước khi công bố hoặc cập nhật thông báo

- [ ] Đã xác định **đúng người/nhóm chủ thể, ngữ cảnh B2B/B2C/nhân viên/đối tác** và bên chịu trách nhiệm?
- [ ] Mỗi hoạt động có **mục đích cụ thể, dễ hiểu** thay cho câu “cải thiện và phát triển” chung chung?
- [ ] Có thể chỉ rõ **loại dữ liệu** cho từng mục đích, gồm dữ liệu tự cung cấp, tự động thu, từ bên khác và dữ liệu suy luận?
- [ ] Đã kiểm tra **trường dữ liệu, độ chi tiết và số lượng** có thật sự cần thiết?
- [ ] Có **thời hạn lưu hoặc tiêu chí đủ cụ thể**, mốc tính, ngoại lệ và đầu mối quản lý cho từng nhóm dữ liệu?
- [ ] Những quy tắc đó đã được phê duyệt và phản ánh trong **retention schedule, TTL, job xóa, bản sao và nhà cung cấp**?
- [ ] Đã phân biệt **xóa, vô hiệu hóa, lưu trữ, ẩn danh, soft delete và backup** khi lời công bố có liên quan?
- [ ] Đã xem xét **căn cứ xử lý, bên nhận, phạm vi chia sẻ/chuyển dữ liệu**, cùng quyền/lựa chọn của cá nhân theo quy định?
- [ ] Có thông tin **nhiều lớp và tại điểm thu thập**, dễ đọc và không mâu thuẫn giữa các phiên bản?
- [ ] Có giải thích đối với **dữ liệu B2B do tổ chức khác cung cấp** và trách nhiệm thông tin cho người học?
- [ ] Nếu dùng **AI, cookie, SDK hoặc hồ sơ suy luận**, đã xem tác động, minh bạch và nhu cầu PIA/DPIA khi phù hợp?
- [ ] Có **chủ sở hữu (Owner)** cho từng dòng, phiên bản, ngày có hiệu lực và quy trình cập nhật khi đổi mục đích, trường, bên nhận hoặc thời hạn?
- [ ] Đã kiểm tra **API, log, dashboard, BI và dữ liệu tại đối tác** so với câu chữ thay vì chỉ duyệt văn bản?
- [ ] Đã thử tình huống **truy cập, chỉnh sửa, rút đồng ý, xóa và ngoại lệ lưu** để bảo đảm lời công bố có thể được thực thi?
- [ ] Không còn **placeholder, thời hạn phỏng đoán hoặc tuyên bố không đúng thực tế** trong tài liệu chuẩn bị công bố?

**Ghi nhớ:** Người dùng không cần đọc sơ đồ hệ thống để hiểu chuyện gì xảy ra với dữ liệu của họ. Một thông báo quyền riêng tư có chất lượng phải nối được **mục đích đủ cụ thể**, **những loại dữ liệu thực tế được xử lý** và **thời hạn hoặc tiêu chí lưu giữ có thể hiểu, thực thi và kiểm chứng**. Khi ba phần này thống nhất với hoạt động sản phẩm, luồng chia sẻ, lưu giữ, xóa dữ liệu và thực hiện quyền của chủ thể, thông báo mới trở thành một phần hữu ích của **Privacy by Design**, thay vì chỉ là trang văn bản mang tính hình thức.
