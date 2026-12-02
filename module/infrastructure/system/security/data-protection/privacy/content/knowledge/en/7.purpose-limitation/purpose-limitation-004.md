# Sử dụng lại dữ liệu ngoài mục đích ban đầu

> **Chương:** Giới hạn mục đích  
> **Phạm vi:** Đánh giá và quản lý việc tái sử dụng dữ liệu cá nhân cho một mục đích khác với mục đích đã xác định khi thu thập. Bài học áp dụng vào thiết kế tính năng, phân tích dữ liệu, chia sẻ liên dịch vụ, lưu giữ, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **giới hạn mục đích (purpose limitation)** và phân biệt xử lý phục vụ mục đích ban đầu với **sử dụng tiếp cho mục đích mới (secondary/further use)**.
2. Nhận diện hoạt động tái sử dụng dữ liệu trong analytics, tiếp thị, cá nhân hóa, phát triển mô hình, phòng chống gian lận, hỗ trợ khách hàng và chia sẻ với đối tác.
3. Thực hiện một quy trình đánh giá: mô tả mục đích mới, kiểm tra tính cần thiết, đánh giá quan hệ với mục đích ban đầu, xem xét căn cứ xử lý và nghĩa vụ pháp lý, tác động đến cá nhân cùng các biện pháp bảo vệ.
4. Thiết kế **Privacy by Design** để kiểm soát dữ liệu theo từng mục đích thay vì dùng quyền đọc cơ sở dữ liệu làm giấy phép sử dụng cho mọi trường hợp.
5. Xây dựng cơ chế minh bạch, quản lý lựa chọn/quyền, giảm dữ liệu, chia sẻ có giới hạn, lưu giữ và xóa dữ liệu khi có nhiều mục đích xử lý đồng thời.
6. Xác định tình huống cần đánh giá tác động quyền riêng tư (PIA/DPIA) và quyết định **triển khai, điều chỉnh hay dừng** một đề xuất tái sử dụng.

## 1. Vấn đề: “Dữ liệu đã có sẵn” không có nghĩa “được phép dùng cho mọi việc”

Giả sử nền tảng học trực tuyến thu thập email để tạo tài khoản, tiến độ để người học tiếp tục bài đang học và log đăng nhập để bảo vệ phiên. Sau vài tháng, một nhóm nội bộ đề xuất:

- Dùng email và lịch sử học để gửi quảng cáo các khóa học của đối tác.
- Dùng số lần đăng nhập để gán nhãn “nguy cơ bỏ học” cho mỗi người.
- Kết hợp lịch sử làm bài với dữ liệu hỗ trợ khách hàng để suy luận trạng thái tâm lý người học.
- Gửi bản ghi sự kiện đầy đủ sang một dịch vụ AI bên ngoài để huấn luyện mô hình.
- Giữ toàn bộ dữ liệu nhiều năm “vì tương lai có thể phân tích thêm”.

Các ý tưởng có thể mang giá trị kinh doanh, nhưng **mục đích mới** khác với lý do dữ liệu ban đầu được thu thập. Việc đội kỹ thuật có thể query bảng, hệ thống đã mã hóa hoặc người dùng đã tạo tài khoản **không tự tạo quyền xử lý dữ liệu theo bất kỳ mục đích mới nào**.

> **Nguyên tắc cốt lõi:** Khi thu thập dữ liệu cá nhân, tổ chức cần xác định mục đích cụ thể, rõ ràng và hợp lệ. Việc sử dụng tiếp phải được đánh giá theo mục đích đã xác định, căn cứ xử lý và các quy định áp dụng; không mặc định hợp lệ chỉ vì dữ liệu đã tồn tại.

Trong thực tế, một tập dữ liệu có thể phục vụ nhiều mục đích hợp lệ, kể cả mục đích mới được xác định sau này. Vấn đề không phải “cấm mọi sử dụng lại”, mà là **phải có lý do, điều kiện và giới hạn đủ rõ cho từng hoạt động xử lý**.

## 2. Ba khái niệm cần phân biệt

### 2.1. Mục đích ban đầu (original purpose)

Là mục đích đã được xác định khi bắt đầu thu thập hoặc xử lý dữ liệu, đi kèm bối cảnh, thông báo, căn cứ xử lý và các quyết định về dữ liệu cần thiết.

Ví dụ:

| Dữ liệu | Mục đích ban đầu được xác định | Nhu cầu tối thiểu |
| --- | --- | --- |
| Email | Đăng ký tài khoản và gửi thông tin dịch vụ thiết yếu | Địa chỉ email và trạng thái xác minh phù hợp |
| Tiến độ bài học | Cho phép tiếp tục học, hiển thị kết quả | ID học viên, ID bài, trạng thái hoàn thành |
| Lịch sử thanh toán | Ghi nhận giao dịch, hỗ trợ thanh toán và nghĩa vụ liên quan | Các trường cần cho giao dịch, đối soát, chứng từ |
| Log bảo mật | Phát hiện hành vi đăng nhập bất thường | Thời gian, loại sự kiện và tín hiệu an ninh cần thiết |

Không nên mô tả mục đích quá rộng như “cung cấp và cải thiện mọi dịch vụ hiện tại, tương lai và của đối tác”. Cách diễn đạt đó không cho thấy dữ liệu nào cần cho hoạt động nào và hạn chế khả năng người dùng hiểu hoặc kiểm soát.

### 2.2. Xử lý bổ trợ để thực hiện mục đích đã xác định

Không phải mọi bước xử lý mới về mặt kỹ thuật đều là một **mục đích mới**.

Ví dụ, `Learning Service` chuyển trạng thái hoàn thành bài học sang `Progress Service` để đồng bộ tiến độ giữa thiết bị có thể vẫn nằm trong mục đích “hiển thị và duy trì tiến độ học”. Việc sao lưu phục vụ khôi phục hệ thống cũng có thể là hoạt động kỹ thuật cần để bảo vệ dữ liệu trong phạm vi được quản lý.

Tuy vậy, “bổ trợ” không miễn kiểm tra dữ liệu tối thiểu, truy cập, minh bạch, vị trí xử lý, thời hạn lưu và bên nhận. Một dịch vụ kỹ thuật mới có thể thêm nhà xử lý hoặc bản sao, kéo theo yêu cầu đánh giá riêng.

### 2.3. Sử dụng tiếp cho mục đích khác (further processing / secondary use)

Là khi dữ liệu được xử lý để tạo kết quả **khác đáng kể** với mục đích đã xác định, ví dụ:

- Dữ liệu tiến độ học để vận hành khóa học → xếp hạng “mức độ đáng tin cậy” của cá nhân cho đối tác.
- Email để gửi thông tin tài khoản → phân phối quảng cáo cá nhân hóa của bên thứ ba.
- Log phòng chống tấn công → xây hồ sơ tiêu dùng chi tiết.
- Ticket hỗ trợ để giải quyết yêu cầu → dùng nội dung hội thoại làm tập dữ liệu huấn luyện cho một hệ thống khác.

Việc sử dụng mới có thể xảy ra **ngay trong cùng công ty**, **trên cùng database**, **bởi nhóm nhân viên có quyền hợp lệ về kỹ thuật**, hoặc khi tạo các tập dữ liệu dẫn xuất. Không cần xảy ra chia sẻ dữ liệu hoặc vi phạm an toàn thông tin mới được coi là sử dụng tiếp.

## 3. Vì sao giới hạn mục đích quan trọng?

Giới hạn mục đích giúp người dùng biết dữ liệu của mình được dùng như thế nào, đồng thời giới hạn khả năng giám sát và suy luận khi tổ chức tích lũy dữ liệu theo thời gian.

### 3.1. Ngăn “trượt mục đích” (function creep)

Ban đầu hệ thống ghi lịch sử truy cập để hỗ trợ người học, sau đó nhiều nhóm bắt đầu dùng cho quảng cáo, chấm điểm, theo dõi hiệu suất, định giá và nghiên cứu tùy tiện. Mỗi bước có vẻ nhỏ, nhưng tổng thể có thể khác xa điều người dùng được thông báo và kỳ vọng.

### 3.2. Giảm rủi ro ghép dữ liệu và suy luận bất lợi

Một bảng tiến độ riêng có thể ít nhạy cảm, nhưng khi ghép với lượt đăng nhập, vị trí, thời gian học và lịch sử thanh toán, hệ thống có thể suy luận về đời sống hoặc năng lực của cá nhân. **Dữ liệu dẫn xuất** vẫn có thể là dữ liệu cá nhân nếu liên hệ được với người đó.

### 3.3. Hạn chế lan truyền và lưu giữ không cần thiết

Khi mỗi nhóm dùng lại dữ liệu mà không đánh giá mục đích, dữ liệu dễ lan sang kho phân tích, notebook, bản xuất CSV, bản sao thử nghiệm, nhà cung cấp và pipeline AI. Những bản sao này khó kiểm soát, xóa hoặc giải trình.

### 3.4. Làm rõ trách nhiệm

Một nhóm sản phẩm có thể quyết định giá trị nghiệp vụ; kỹ sư xác định luồng và biện pháp kỹ thuật; nhóm privacy/legal đánh giá yêu cầu áp dụng; security kiểm soát an toàn. **Không bên nào tự một mình quyết định được toàn bộ** tính phù hợp của mục đích xử lý.

## 4. Một hoạt động sử dụng lại cần được đánh giá như thế nào?

Có thể tổ chức đánh giá theo bảy câu hỏi, trước khi triển khai code, mở quyền truy cập hoặc xuất tập dữ liệu.

### Bước 1 — Mô tả cụ thể mục đích mới

Tránh viết “tăng trưởng”, “tối ưu trải nghiệm” hoặc “ứng dụng AI” làm mục đích duy nhất. Hãy mô tả **quyết định hoặc hành động** dự kiến thực hiện.

**Chưa đủ:** “Sử dụng dữ liệu hành vi để cải thiện sản phẩm”.

**Rõ hơn:** “Tính tỷ lệ bỏ dở theo từng bước trong luồng đăng ký để xác định màn hình có lỗi trải nghiệm; báo cáo chỉ hiển thị nhóm đủ lớn”.

Nếu xây mô hình cá nhân, ghi rõ ai xem kết quả, kết quả có ảnh hưởng đến người dùng không, và dữ liệu nào được đưa vào.

### Bước 2 — Xác định mục đích và ngữ cảnh thu thập ban đầu

Tìm hồ sơ xử lý, thông báo đã áp dụng lúc thu thập, lựa chọn của cá nhân, loại dữ liệu, nguồn và bên nhận. Tránh chỉ căn cứ vào ghi chú của một nhóm sản phẩm: thực tế thông báo và điều kiện xử lý trước đây có thể khác.

### Bước 3 — Xem xét mối liên hệ giữa mục đích cũ và mới

Mục đích mới có phục vụ trực tiếp mục đích cũ hay tạo lợi ích/hoạt động khác? Người dùng ở bối cảnh ban đầu có thể hợp lý dự đoán hoạt động này không? Việc xử lý có thay đổi ai được sử dụng dữ liệu, cách kết hợp hoặc mức tác động không?

Sự tương đồng về **tên trường dữ liệu** không chứng minh hai mục đích tương thích. Cùng một email có thể dùng để xác minh tài khoản và để quảng cáo của đối tác, nhưng mục đích và kỳ vọng của cá nhân khác nhau.

### Bước 4 — Đánh giá căn cứ xử lý và quy định áp dụng

Không có một “mẫu câu trả lời” pháp lý cho mọi tổ chức. Nhóm phụ trách cần đánh giá:

- Căn cứ xử lý phù hợp cho hoạt động được đề xuất là gì?
- Quy định áp dụng có yêu cầu kiểm tra **tính tương thích của mục đích sử dụng tiếp** không? Tiêu chí và ngoại lệ cụ thể là gì?
- Có cần thông báo bổ sung, sự đồng ý hợp lệ hoặc cơ chế từ chối/phản đối không?
- Dữ liệu nhạy cảm, trẻ em, tự động ra quyết định, chuyển dữ liệu hoặc chia sẻ với bên ngoài có yêu cầu riêng không?

**Không mặc định rằng chỉ cần xin một sự đồng ý chung là có thể hợp pháp hóa mọi hoạt động**, cũng không mặc định mọi mục đích mới đều bắt buộc xin đồng ý. Khi luật áp dụng cho phép sử dụng tiếp trên cơ sở đánh giá tương thích, phải thực hiện đúng các bước và điều kiện liên quan. Nếu không có cơ sở phù hợp, phải đổi thiết kế hoặc không xử lý.

### Bước 5 — Kiểm tra tính cần thiết và phương án ít xâm phạm hơn

Đặt câu hỏi: mục tiêu có thể đạt bằng dữ liệu tổng hợp, dữ liệu giảm độ chi tiết, dữ liệu tổng hợp giả lập, mẫu thử không định danh, hoặc xử lý trong service hiện có mà không xuất bản ghi cá nhân không?

Ví dụ, để biết “có bao nhiêu người hoàn thành khóa A theo tháng”, màn hình thường không cần từng email hoặc lịch sử tương tác chi tiết. Tổng số và tỷ lệ có thể đủ; vẫn phải xem rủi ro tái nhận diện nếu nhóm rất nhỏ hoặc có nhiều bộ lọc chéo.

### Bước 6 — Đánh giá hệ quả và biện pháp bảo vệ

Xem xét hậu quả nếu xử lý đúng kế hoạch nhưng dẫn tới suy luận sai, phân loại bất công, giám sát quá mức hoặc chia sẻ ngoài kỳ vọng. Mã hóa và phân quyền giảm nguy cơ rò rỉ, nhưng **không giải quyết hết tác hại do chính mục đích hoặc quyết định xử lý gây ra**.

### Bước 7 — Ghi quyết định và điều kiện thực thi

Kết quả có thể là:

- **Chấp nhận có điều kiện:** mục đích có cơ sở phù hợp; thu hẹp trường, nhóm nhận, thời hạn giữ, cập nhật minh bạch và thiết lập giám sát.
- **Yêu cầu thay đổi thiết kế:** dùng dữ liệu tổng hợp, bỏ trường nhạy cảm, không gửi cho đối tác, hạn chế quyết định tự động.
- **Chưa triển khai:** còn thiếu căn cứ, đánh giá tác động hoặc cơ chế thực hiện quyền cần thiết.
- **Không thực hiện:** mục đích không phù hợp hoặc rủi ro không thể giảm đến mức chấp nhận được theo yêu cầu áp dụng.

Không nên coi đây là nút “Approve” vĩnh viễn; thay đổi mục đích, phạm vi dữ liệu, nhà cung cấp hoặc mô hình phải được đánh giá lại.

## 5. Đánh giá tính tương thích: bộ câu hỏi thực hành

Một số khuôn khổ pháp lý, chẳng hạn GDPR trong bối cảnh áp dụng, yêu cầu đánh giá sự tương thích khi sử dụng dữ liệu cho mục đích khác, có các điều kiện và ngoại lệ riêng. Bộ câu hỏi dưới đây là **công cụ phân tích**, không phải quy tắc pháp lý phổ quát hay kết luận tự động.

| Yếu tố cần xem xét | Câu hỏi thực tế | Ví dụ |
| --- | --- | --- |
| **Liên hệ giữa các mục đích** | Mục đích mới gần hay xa mục đích ban đầu? | Phân tích lỗi hoàn thành bài học gần với hỗ trợ học tập hơn là bán hồ sơ cho nhà quảng cáo. |
| **Bối cảnh thu thập và quan hệ với cá nhân** | Người dùng hiểu hoặc có lý do hợp lý để kỳ vọng hoạt động mới không? | Dữ liệu do học viên nhập để đăng ký chưa mặc nhiên được dự kiến chia sẻ cho bên tuyển dụng. |
| **Bản chất dữ liệu** | Dữ liệu có nhạy cảm, định danh cao hoặc tạo suy luận sâu không? | Hồ sơ sức khỏe hoặc kết quả suy luận về cá nhân có tác động cao hơn số đếm tổng hợp. |
| **Hậu quả đối với cá nhân** | Có rủi ro bị theo dõi, phân biệt, từ chối quyền lợi hoặc thiệt hại khác không? | Điểm “nguy cơ bỏ học” nếu đưa cho cố vấn khác với điểm dùng để tự động loại người học khỏi chương trình. |
| **Biện pháp bảo vệ** | Có tối thiểu hóa, giới hạn truy cập, giả danh hóa, tổng hợp, thời hạn, lựa chọn và giám sát phù hợp không? | Chỉ phát hành báo cáo theo nhóm và ngăn truy vấn làm lộ dữ liệu từng cá nhân. |

**Lưu ý về nghiên cứu hoặc thống kê:** một số pháp luật có quy định đặc thù cho mục đích lưu trữ vì lợi ích công, nghiên cứu khoa học/lịch sử hoặc thống kê với các bảo đảm thích hợp. Không nên suy từ chữ “research” hoặc “analytics” mà xem mọi xử lý là được miễn kiểm tra; phải xem mục đích thực tế, kết quả sử dụng và quy định áp dụng.

### Câu hỏi phản biện trước khi kết luận “tương thích”

1. Người dùng có ngạc nhiên hoặc bị ảnh hưởng bất lợi nếu biết dữ liệu được dùng theo cách này không?
2. Có đối tượng mới nhận dữ liệu hoặc có nhóm nhân viên mới xem được không?
3. Có sự thay đổi từ **báo cáo tổng hợp** sang **đánh giá từng cá nhân** không?
4. Có tạo kết quả suy luận mới mà dữ liệu gốc không thể hiện trực tiếp không?
5. Có kéo dài thời hạn giữ hoặc tăng số bản sao không?
6. Có thể đạt mục đích với ít dữ liệu hơn không?
7. Căn cứ pháp lý, thông báo và quyền của cá nhân có tiếp tục phù hợp không?

Nếu chưa trả lời được, chưa nên cho phép chạy pipeline dữ liệu mới chỉ vì chi phí triển khai thấp.

## 6. Ví dụ xuyên suốt: tái sử dụng tiến độ học tập

Nền tảng có thông tin `learner_id`, `course_id`, `completed_lessons`, `last_access_at` để lưu tiến độ theo tài khoản.

Nhóm sản phẩm đưa ra bốn đề xuất:

| Đề xuất | Quan hệ với mục đích ban đầu | Những điểm phải đánh giá |
| --- | --- | --- |
| **A. Gợi ý bài tiếp theo** dựa trên khóa đang học | Có thể gần với trải nghiệm học tập ban đầu | Phạm vi cá nhân hóa, dữ liệu cần thiết, minh bạch, lựa chọn phù hợp và retention. |
| **B. Thống kê tỷ lệ hoàn thành theo tháng** cho vận hành | Có thể phục vụ quản lý chất lượng dịch vụ | Tính cần thiết, mức tổng hợp, nhóm nhỏ, quyền xem và việc công bố. |
| **C. Gửi hồ sơ người học cho nhà quảng cáo khóa học của đối tác** | Khác đáng kể về bên nhận và mục đích | Cơ sở xử lý riêng, minh bạch, điều kiện chia sẻ, lựa chọn và khả năng ngừng sử dụng. |
| **D. Chấm điểm cá nhân để quyết định ai được ưu đãi hoặc bị hạn chế tiếp cận** | Có thể làm thay đổi đáng kể tác động đối với cá nhân | Đánh giá hậu quả, độ chính xác, công bằng, quyết định tự động và quyền theo luật áp dụng. |

Không thể kết luận mọi đề xuất A/B đều tự động hợp lệ hoặc mọi đề xuất C/D đều chắc chắn bị cấm: phải có thông tin về luật áp dụng, thông báo và bối cảnh thu thập, căn cứ xử lý, đối tượng được nhận và thiết kế thực tế.

### 6.1. Phân biệt mức dữ liệu cho từng đề xuất

| Mục đích | Dữ liệu cần cân nhắc | Dữ liệu nên tránh nếu không chứng minh cần thiết |
| --- | --- | --- |
| Gợi ý bài tiếp theo | Khóa đang học, tiến độ hiện tại, lựa chọn chủ đề | IP chi tiết, lịch sử thanh toán, email, toàn bộ log truy cập |
| Tỷ lệ hoàn thành theo tháng | Số hoàn tất, số người phù hợp điều kiện, kỳ báo cáo | Danh sách email và toàn bộ sự kiện gắn ID khi màn hình chỉ cần số liệu |
| Thông báo dịch vụ | Địa chỉ nhận, loại thông báo, nội dung cần thiết | Dữ liệu nhạy cảm và lịch sử hành vi dài hạn |
| Đánh giá xu hướng hỗ trợ học viên | Tín hiệu có mục đích cụ thể, được xác minh và có hạn giữ | Ghép mọi dữ liệu có sẵn để suy đoán vô giới hạn |

**Bài học:** mục đích mới phải làm thay đổi quyết định về **trường dữ liệu, người nhận, mức chi tiết và thời gian giữ**, thay vì chỉ thêm một query SQL lên kho dữ liệu hiện hữu.

## 7. Mục đích, căn cứ và minh bạch phải được quản lý riêng

Ba yếu tố có liên quan nhưng không đồng nhất:

- **Mục đích** trả lời “để làm gì?”.
- **Căn cứ xử lý** trả lời “dựa trên điều kiện pháp lý nào để xử lý?”.
- **Minh bạch** trả lời “cá nhân đã được thông tin đầy đủ và đúng thời điểm về hoạt động xử lý chưa?”.

Ví dụ “gửi hóa đơn”, “gửi quảng cáo” và “phân tích tỷ lệ mở email” đều có thể liên quan đến email, nhưng chúng là các hoạt động khác nhau. Một trường dữ liệu giống nhau không có nghĩa cùng căn cứ, cùng quyền hoặc cùng thời hạn giữ.

### 7.1. Khi xử lý dựa trên sự đồng ý

Nếu hoạt động mới phải dựa trên sự đồng ý theo luật áp dụng, giao diện cần mô tả đúng mục đích và tạo lựa chọn hợp lệ. Trong bối cảnh phù hợp, yêu cầu có thể gồm sự đồng ý cụ thể, có thông tin, được đưa ra tự nguyện, có hành động xác nhận rõ và có thể rút lại theo quy định.

Không coi việc đồng ý nhận **email dịch vụ thiết yếu** là đồng ý nhận **quảng cáo cá nhân hóa từ đối tác**. Nếu người dùng rút lại sự đồng ý cho tiếp thị, hệ thống phải dừng xử lý tương ứng trong phạm vi áp dụng và đồng bộ tới bên nhận liên quan; việc rút lại không mặc nhiên xóa mọi dữ liệu còn cần cho một mục đích độc lập, hợp lệ.

### 7.2. Khi hoạt động không dựa trên sự đồng ý

Một số xử lý có thể có căn cứ khác theo pháp luật áp dụng, chẳng hạn thực hiện nghĩa vụ pháp lý, thực hiện hợp đồng hoặc căn cứ khác được cho phép. Vẫn cần giới hạn mục đích, dữ liệu tối thiểu, thông báo phù hợp và thực hiện các quyền tương ứng.

**Không dùng “đã có consent” làm lối tắt cho mọi mục đích, cũng không dùng “hệ thống cần vận hành” để che giấu mục đích tiếp thị hoặc lập hồ sơ.**

### 7.3. Trình tự khi thay đổi mục đích

~~~mermaid
flowchart TD
  A["Đề xuất dùng dữ liệu<br/>cho mục đích khác"] --> B["Xác định mục đích mới,<br/>trường dữ liệu và bên nhận"]
  B --> C["Kiểm tra mục đích ban đầu,<br/>bối cảnh và thông báo"]
  C --> D["Đánh giá quy định áp dụng,<br/>tính tương thích và căn cứ xử lý"]
  D --> E{"Đáp ứng điều kiện<br/>xử lý hợp lệ?"}
  E -->|Chưa| F["Thu hẹp mục đích, đổi cách xử lý,<br/>bổ sung điều kiện hoặc dừng"]
  F --> B
  E -->|Có| G["Tối thiểu hóa, đánh giá rủi ro,<br/>quyền và thời hạn giữ"]
  G --> H["Cập nhật minh bạch/lựa chọn<br/>khi cần, kiểm soát kỹ thuật"]
  H --> I["Phê duyệt và giám sát<br/>mục đích khi vận hành"]
~~~

Sơ đồ là **quy trình quản trị**. Nó không tự kết luận điều gì được pháp luật cho phép; kết quả phải gắn với điều kiện xử lý của tổ chức và bối cảnh pháp lý cụ thể.

## 8. Privacy by Design: kiểm soát mục đích ngay trong kiến trúc

Bảo vệ dữ liệu chỉ bằng mã hóa và phân quyền truy cập bảng là chưa đủ. Một service có thể được cấp quyền đọc `learner_events` để phục vụ một nghiệp vụ, nhưng điều đó không có nghĩa mọi nhóm được phép dùng dữ liệu cho phân khúc quảng cáo hoặc đánh giá cá nhân.

### 8.1. Gắn mục đích vào hợp đồng dữ liệu

Một bản mô tả luồng giúp đội phát triển nhận diện lý do dữ liệu được đưa qua ranh giới dịch vụ.

~~~yaml
data_asset: learner_progress
data_subject: learner
owner: learning_product_team

original_processing:
  purpose_id: course_progress
  description: save_and_display_learning_progress
  approved_fields:
    - learner_ref
    - course_ref
    - completion_state
  processing_basis: see_approved_processing_record

proposed_further_processing:
  purpose_id: monthly_completion_analytics
  description: report_completion_rate_by_month
  requested_fields:
    - course_ref
    - completion_state
    - completion_month
  recipient: internal_analytics_service
  compatibility_review: required
  applicable_basis_review: required
  privacy_impact_review: assess_risk
  sharing_review: required_if_external_recipient
  retention_policy: set_after_approval

change_triggers:
  - new_data_field
  - new_recipient
  - new_model_or_inference
  - new_purpose
  - longer_retention
~~~

Các giá trị ở trên là **mẫu tài liệu minh họa**, không phải cấu hình được thi hành tự động. Phải có chính sách đã được duyệt, chủ sở hữu cụ thể và cơ chế thực thi tương ứng trong sản phẩm.

### 8.2. Tách luồng dữ liệu theo mục đích

Có thể dùng data pipeline tách biệt:

~~~mermaid
flowchart LR
  A["Learning Service<br/>dữ liệu tiến độ"] --> B["Lưu/hiển thị tiến độ<br/>mục đích vận hành"]
  A --> C["Cổng kiểm soát mục đích<br/>và trường dữ liệu"]
  C --> D["Biến đổi tối thiểu<br/>và tổng hợp phù hợp"]
  D --> E["Analytics nội bộ<br/>đã được đánh giá"]
  C -. "Đề xuất mới phải review" .-> F["Tiếp thị / AI / đối tác"]
  G["Cập nhật lựa chọn / quyền<br/>của cá nhân"] --> C
  H["Đánh giá Privacy + Security"] --> C
~~~

Thành phần kiểm soát không nhất thiết là một gateway vật lý; có thể là kết hợp policy, kiểm soát schema, phân quyền, quy trình phê duyệt và kiểm tra runtime. Điểm cần đạt là **không thể mở một luồng sử dụng lại chỉ bằng cách có quyền đọc dữ liệu thô**.

### 8.3. Biện pháp kỹ thuật và vận hành

| Vấn đề | Biện pháp khả thi | Giới hạn cần nhớ |
| --- | --- | --- |
| Nhiều nhóm có quyền đọc dữ liệu nguồn | Tách service identity và quyền theo mục đích, cấp trường tối thiểu | Quyền kỹ thuật không tự chứng minh căn cứ pháp lý. |
| Event chứa nguyên hồ sơ | Schema có allowlist trường, review consumer mới | Topic và dead-letter queue vẫn có thể giữ bản sao. |
| Dữ liệu bị dùng lại trong warehouse | Catalog gắn mục đích, quyền truy cập theo dataset, kiểm soát xuất | Analyst vẫn cần hiểu mục đích và điều kiện sử dụng. |
| Phát sinh dữ liệu suy luận | Ghi nguồn và lineage, người dùng kết quả, thời hạn, kiểm soát chất lượng | Điểm số hoặc nhãn cá nhân vẫn có thể là dữ liệu cá nhân. |
| Lựa chọn tiếp thị không đồng bộ | Quản lý trạng thái lựa chọn theo mục đích và đồng bộ tới hệ thống liên quan | Một cờ boolean chung cho mọi mục đích dễ gây nhầm. |
| Mục đích mới kéo dài thời gian giữ | Retention theo tập dữ liệu/mục đích, TTL, tác vụ xóa | Cần xử lý bản sao, backup và ngoại lệ giữ lại. |
| Thêm đối tác mới | Đánh giá bên nhận, hợp đồng, location, fields, quyền và xóa | Kết nối TLS không thay thế đánh giá quyền riêng tư. |

### 8.4. Ví dụ mã giả về kiểm tra mục đích

~~~text
function requestData(actor, subject, fields, purposeId):
    assertAuthenticated(actor)
    assertAuthorizedForSubject(actor, subject)

    approved = lookupApprovedPurpose(purposeId)
    if approved is missing or not active:
        return DENY("purpose not approved")

    if not approved.allows(actor, fields):
        return DENY("fields or actor outside approved scope")

    if not currentProcessingConditionsPermit(subject, purposeId):
        return DENY("conditions for processing not met")

    return readOnlyApprovedFields(subject, fields)
~~~

Đây chỉ là **mã giả để truyền đạt ý tưởng**. Không được hiểu rằng kiểm tra `purposeId` do client gửi là đủ: hệ thống phải gắn mục đích với workflow/identity đáng tin cậy, chống khai báo sai, kiểm tra quyền tại máy chủ, cập nhật điều kiện áp dụng và giám sát việc sử dụng dữ liệu sau khi cấp.

## 9. Sử dụng lại dữ liệu trong phân tích, nghiên cứu và AI

### 9.1. Analytics tổng hợp

Ví dụ dùng tiến độ học để tính tỷ lệ hoàn thành trung bình theo tháng. Tính tổng hợp có thể giảm rủi ro khi so với cung cấp bản ghi cá nhân, nhưng cần xem xét mục đích, căn cứ, bối cảnh và **khả năng nhận diện lại** trong nhóm nhỏ hoặc qua nhiều truy vấn. “Aggregated” không có nghĩa mọi hình thức sử dụng lại đều hợp lệ.

### 9.2. Huấn luyện và đánh giá mô hình

Khi dùng log hỗ trợ khách hàng hoặc lịch sử học để huấn luyện hệ thống AI, phải hỏi thêm:

- Mục đích huấn luyện có liên quan thế nào đến mục đích ban đầu?
- Nội dung dữ liệu có thông tin nhạy cảm hoặc thông tin bên thứ ba không?
- Dữ liệu có thể đi vào trọng số, embedding, vector index, prompt log, cache hoặc hệ thống nhà cung cấp không?
- Mô hình có thể ghi nhớ, tiết lộ hoặc suy luận thông tin về cá nhân không?
- Có cách dùng dữ liệu giả, dữ liệu được xử lý giảm nhận diện hoặc tập dữ liệu được tạo cho mục đích này không?
- Có cơ chế giới hạn lưu giữ, truy cập, xử lý quyền và đánh giá rủi ro đối với đầu ra không?
- Có hợp đồng và điều kiện phù hợp nếu chia sẻ với nhà cung cấp AI không?

**Việc một mô hình “chỉ học mẫu chung” không đủ để tự kết luận không còn dữ liệu cá nhân hoặc không cần đánh giá mục đích.** Phải xét dữ liệu đầu vào, kiến trúc, khả năng nhận diện và các kết quả có thể suy ra.

### 9.3. Dữ liệu nghiên cứu và dữ liệu kiểm thử

Dùng dữ liệu production để thử thuật toán mới có thể đưa dữ liệu cá nhân vào máy lập trình viên, notebook, dịch vụ thử nghiệm hoặc công cụ quan sát. Thử nghiệm cần bắt đầu từ mục tiêu, kiểm tra phương án dữ liệu giả hoặc dữ liệu tổng hợp phù hợp, rồi mới cân nhắc dữ liệu thật trong điều kiện được duyệt.

Nếu một mục đích nghiên cứu/thống kê được pháp luật cho phép áp dụng quy định riêng, tổ chức vẫn phải đáp ứng các bảo đảm và điều kiện của quy định đó. Không đặt tên thư mục `research` để né kiểm tra.

## 10. Chia sẻ dữ liệu cho bên khác là một điểm đánh giá quan trọng

Việc một bộ phận nội bộ truy cập dữ liệu cho mục đích mới đã cần xem xét. Khi gửi dữ liệu cho bên ngoài, phải đánh giá thêm **vai trò và quyền của bên nhận**, vị trí xử lý, nhà thầu phụ và khả năng thực hiện quyền của chủ thể dữ liệu.

Ví dụ, nhà cung cấp email gửi thông báo học có thể chỉ cần email và mẫu thông báo. Nếu nhóm marketing muốn đưa thêm lịch sử điểm số, tần suất học và dự đoán bỏ học cho nhà cung cấp đó, đây là **thay đổi mục đích, trường dữ liệu và phạm vi chia sẻ**, không chỉ là mở rộng payload API.

Trước khi bật luồng chia sẻ, cần xác minh:

1. **Mục đích thực tế** của bên nhận: gửi thay mặt tổ chức, phân tích theo hướng dẫn hay tự khai thác dữ liệu?
2. **Trường cần thiết**: có thể dùng ID tham chiếu, thống kê, kết quả đã tổng hợp hay chỉ số ít chi tiết hơn không?
3. **Điều kiện xử lý**: căn cứ, sự tương thích, minh bạch và lựa chọn của người dùng đã được xem xét chưa?
4. **Giới hạn hợp đồng**: bên nhận có được dùng cho mục đích riêng hoặc chuyển cho nhà thầu phụ không?
5. **Vị trí và chuyển dữ liệu**: nơi lưu/backup và các nghĩa vụ pháp lý liên quan đã rõ chưa?
6. **Thời hạn và quyền**: ai chịu trách nhiệm xóa/sửa/hạn chế và xác nhận kết quả?
7. **Kiểm soát bảo mật**: xác thực, mã hóa, quản lý khóa, phân quyền và giám sát đã phù hợp chưa?

Một cuộc gọi HTTPS có thể an toàn về truyền dẫn nhưng vẫn không phù hợp về purpose limitation nếu mục đích chia sẻ chưa được đánh giá.

## 11. Quản lý nhiều mục đích trên cùng một dữ liệu

Một email có thể được dùng hợp lệ cho đăng nhập, hóa đơn và thông tin tiếp thị trong những điều kiện khác nhau. Vì vậy hệ thống nên quản lý **mục đích xử lý** như một đối tượng riêng, thay vì gắn một trạng thái cho cả bản ghi.

### Ví dụ bảng quản lý mục đích (minh họa)

| Mục đích | Dữ liệu được dùng | Căn cứ/điều kiện | Bên nhận | Khi nào chấm dứt |
| --- | --- | --- | --- | --- |
| Tài khoản | Email, ID tài khoản | Theo hồ sơ xử lý đã duyệt | Account Service | Khi tài khoản kết thúc và hết điều kiện giữ phù hợp |
| Thông tin dịch vụ | Email, thông báo cần thiết | Theo hồ sơ xử lý đã duyệt | Notification Service / nhà xử lý | Khi thông báo hoàn tất và hết hạn giữ của luồng |
| Tiếp thị tùy chọn | Email, sở thích phù hợp | Theo điều kiện xử lý và lựa chọn đã duyệt | Marketing Service / đối tác phù hợp | Khi không còn căn cứ, hết mục đích hoặc cá nhân thực hiện quyền có hiệu lực |
| Báo cáo vận hành | Tiến độ tối thiểu hoặc chỉ số tổng hợp | Theo đánh giá mục đích/bối cảnh | Analytics Service | Theo chính sách giữ đã duyệt |

Không có “thời hạn mặc định 30 ngày” hay “mọi dữ liệu phải xóa ngay sau rút đồng ý” áp dụng cho mọi bối cảnh. Thời hạn và ngoại lệ phụ thuộc mục đích, nghĩa vụ pháp lý, loại dữ liệu và quy định áp dụng.

### 11.1. Ngừng một mục đích chưa chắc đồng nghĩa xóa toàn bộ bản ghi

Khi người dùng rút lại sự đồng ý tiếp thị (nếu xử lý dựa trên sự đồng ý), hệ thống cần dừng việc dùng email cho mục đích đó trong phạm vi áp dụng. Email có thể vẫn cần cho tài khoản hoặc thông báo bắt buộc trên một căn cứ độc lập. Trường hợp này cần **hạn chế sử dụng theo mục đích**.

Ngược lại, nếu dữ liệu chỉ được thu thập cho một mục đích đã kết thúc và không còn căn cứ giữ, cần có kế hoạch xóa/ẩn danh phù hợp. Không thể viện dẫn “có thể có mục đích mới trong tương lai” để giữ vô hạn.

### 11.2. Dữ liệu dẫn xuất cũng cần quản lý mục đích

Một điểm dự đoán được tạo từ lịch sử truy cập không tự thoát khỏi các yêu cầu về quyền riêng tư. Ghi lại nguồn, mục đích sinh, người xem kết quả, thời gian tồn tại và quy trình xử lý khi cá nhân thực hiện quyền; đánh giá tính phù hợp của việc dùng kết quả cho quyết định mới.

### 11.3. Bản sao và hệ thống lưu giữ phụ trợ

Theo dõi luồng sử dụng lại tới warehouse, log, object storage, event bus, retry/DLQ, cache, search index, dashboard, export CSV, backup và nhà cung cấp. Thay đổi mục đích thường đồng thời thay đổi **nơi tồn tại dữ liệu**, nên bản đồ dữ liệu và quy trình xóa phải được cập nhật.

## 12. Quyền của chủ thể dữ liệu khi có sử dụng lại

Các quyền cụ thể phụ thuộc luật và bối cảnh, có thể bao gồm được thông tin, truy cập, sửa, xóa, phản đối/hạn chế xử lý, rút lại sự đồng ý hoặc nhận/chuyển dữ liệu khi áp dụng. Một hệ thống có nhiều mục đích cần xác định **quyền tác động vào luồng xử lý nào**.

### Ví dụ: người học phản đối nhận gợi ý tiếp thị

Quy trình có thể gồm:

1. Tiếp nhận lựa chọn hoặc yêu cầu qua giao diện/kênh hỗ trợ.
2. Xác định người yêu cầu và mục đích mà lựa chọn áp dụng.
3. Cập nhật trạng thái kiểm soát mục đích trong nguồn đáng tin cậy.
4. Dừng job tiếp thị hoặc ngăn truy xuất dữ liệu cho mục đích đó.
5. Đồng bộ thay đổi với marketing platform, nhà xử lý hoặc hệ thống liên quan.
6. Xử lý bản sao và dữ liệu dẫn xuất theo căn cứ/ngoại lệ thích hợp.
7. Ghi bằng chứng tối thiểu, theo dõi tác vụ lỗi và phản hồi kết quả.

Việc cập nhật checkbox thành “Tắt” nhưng batch job vẫn gửi dữ liệu là **thực thi chưa hoàn tất**. Ngược lại, không nên xóa mất thông tin mà hệ thống còn nghĩa vụ giữ hợp lệ cho mục đích độc lập.

### Xử lý yêu cầu ở nhiều service

~~~mermaid
sequenceDiagram
  participant U as Người học
  participant P as Privacy/Preference Service
  participant A as Account Service
  participant M as Marketing Service
  participant W as Analytics/Derived Data
  participant V as External Processor
  U->>P: Thay đổi lựa chọn / yêu cầu
  P->>P: Xác minh, xác định quyền và mục đích
  P->>A: Cập nhật trạng thái liên quan
  P->>M: Ngừng sử dụng theo mục đích
  P->>W: Xử lý bản sao/dẫn xuất đủ điều kiện
  P->>V: Đồng bộ yêu cầu khi áp dụng
  A-->>P: Xác nhận
  M-->>P: Xác nhận
  W-->>P: Xác nhận/ngoại lệ
  V-->>P: Xác nhận/ngoại lệ
  P-->>U: Phản hồi kết quả
~~~

Sơ đồ minh họa thiết kế phối hợp, không khẳng định mọi yêu cầu đều được chấp thuận toàn phần. Kết quả xử lý phải phản ánh phạm vi quyền, ngoại lệ và thời hạn pháp lý thực tế.

## 13. Khi nào cần đánh giá tác động quyền riêng tư?

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** hỗ trợ xác định tác động đối với cá nhân, kiểm tra tính cần thiết/tương xứng và đánh giá biện pháp giảm rủi ro. Việc DPIA có bắt buộc hay không phụ thuộc quy định và tiêu chí áp dụng; đây cũng là công cụ quản trị hữu ích khi mục đích thay đổi đáng kể.

Cân nhắc đánh giá sớm nếu đề xuất tái sử dụng:

- Kết hợp nhiều nguồn dữ liệu vốn được thu thập cho các mục đích khác nhau.
- Theo dõi hành vi chi tiết, lập hồ sơ hoặc suy luận thuộc tính riêng tư.
- Phân loại cá nhân để ra quyết định có hậu quả đáng kể.
- Sử dụng dữ liệu nhạy cảm, dữ liệu trẻ em hoặc nhóm dễ bị tổn thương.
- Chia sẻ dữ liệu chi tiết cho nhà cung cấp hoặc chuyển vùng xử lý mới.
- Đưa dữ liệu cá nhân vào quá trình huấn luyện/đánh giá mô hình.
- Kéo dài thời hạn giữ hoặc thêm bản sao khó xóa.
- Làm giảm khả năng hiểu, phản đối hoặc kiểm soát của cá nhân.

### Bảng rủi ro mẫu

| Đề xuất | Rủi ro đối với cá nhân | Giảm thiểu có thể cân nhắc |
| --- | --- | --- |
| Dùng lịch sử học để xếp hạng năng lực phục vụ tuyển dụng | Đánh giá ngoài kỳ vọng, kết luận sai, ảnh hưởng cơ hội | Kiểm tra mục đích/căn cứ riêng; hạn phạm vi và bên nhận; đánh giá độ chính xác, hậu quả và quyền. |
| Ghép email, lượt xem và thanh toán cho quảng cáo đối tác | Theo dõi sâu, chia sẻ ngoài kỳ vọng, mất quyền kiểm soát | Không mở rộng nếu thiếu căn cứ; tách mục đích, dữ liệu tối thiểu, minh bạch và lựa chọn phù hợp. |
| Phân tích tổng hợp để cải thiện bài giảng | Nhận diện lại qua nhóm nhỏ hoặc nhiều bộ lọc | Ngưỡng nhóm, kiểm soát truy vấn, giảm chiều phân tích, hạn quyền và retention. |
| Huấn luyện AI từ ticket hỗ trợ | Lộ nội dung riêng tư, ghi nhớ dữ liệu, dùng sai mục đích | Xem xét mục đích/căn cứ, khử nhận diện phù hợp, thu hẹp tập dữ liệu, kiểm soát nhà cung cấp và đầu ra. |
| Kéo dài thời hạn giữ toàn bộ event | Tăng rủi ro lộ/đổi mục đích, khó thực hiện quyền | Quy tắc giữ theo mục đích, giới hạn bản sao, xóa/ẩn danh sau mốc đã duyệt. |

**Rủi ro còn lại phải được ghi nhận.** Không thể dùng kết quả “mã hóa đã bật” để kết luận một hoạt động lập hồ sơ cá nhân không tạo tác động privacy.

## 14. Sai lầm thường gặp và cách nhận diện

| Phát biểu dễ gây sai lệch | Vấn đề | Cách tiếp cận |
| --- | --- | --- |
| “Dữ liệu thuộc hệ thống của chúng ta nên muốn phân tích gì cũng được.” | Nhầm quyền vận hành với quyền xử lý theo mọi mục đích. | Xác định mục đích, căn cứ, tính cần thiết và giới hạn. |
| “Cùng một phòng ban, không cần review.” | Sử dụng lại có thể xảy ra hoàn toàn nội bộ. | Kiểm tra mục đích mới dù không đổi tổ chức nhận. |
| “Đã có đồng ý khi đăng ký.” | Một lựa chọn chung có thể không bao phủ mục đích mới. | Xem phạm vi, tính hợp lệ và cơ chế rút lại khi áp dụng. |
| “Mã hóa rồi nên đủ privacy.” | Mã hóa không quyết định dữ liệu có nên được dùng không. | Đánh giá tác động, minh bạch và giới hạn mục đích. |
| “Dữ liệu đã băm ID, không còn là cá nhân.” | Có thể nhận diện lại hoặc liên kết qua ID băm. | Đánh giá khả năng liên kết và tái nhận diện theo bối cảnh. |
| “Làm thống kê nên không cần xem mục đích.” | Thống kê vẫn có thể tiết lộ hoặc khai thác ngoài phạm vi phù hợp. | Đánh giá ngữ cảnh, rủi ro nhóm nhỏ và quy định áp dụng. |
| “Dùng thử một lần không cần xét.” | Bản thử có thể tạo bản copy hoặc gửi dữ liệu đến vendor. | Tối thiểu hóa và phê duyệt ngay cả ở môi trường thử nghiệm. |
| “Có mục đích phân tích tương lai nên giữ mãi.” | Mục đích mơ hồ và retention không có điểm kết thúc. | Xác định thời hạn/tiêu chí, xóa hoặc ẩn danh khi không còn căn cứ. |
| “Xóa ở database nguồn là đủ.” | Bản sao còn trong warehouse, event, log, cache, vendor và backup. | Map toàn bộ đích, điều phối xóa theo khả năng và ngoại lệ áp dụng. |

## 15. Checklist review đề xuất sử dụng lại dữ liệu

Dùng bảng kiểm dưới đây trước khi mở query, thêm consumer hoặc phê duyệt một mục đích phân tích mới.

### Mục đích và căn cứ

- [ ] Mục đích mới được mô tả cụ thể bằng kết quả và hành động dự kiến.
- [ ] Đã truy lại bối cảnh thu thập, thông báo, mục đích ban đầu và quyền/lựa chọn liên quan.
- [ ] Đã kiểm tra quan hệ giữa mục đích cũ và mới theo quy định áp dụng.
- [ ] Đã xác định căn cứ xử lý thích hợp, điều kiện bổ sung và yêu cầu minh bạch/lựa chọn nếu có.
- [ ] Đã đánh giá dữ liệu nhạy cảm, trẻ em, quyết định tự động hoặc ngoại lệ pháp lý liên quan khi áp dụng.

### Dữ liệu và hệ thống

- [ ] Mỗi trường được chứng minh cần thiết; đã cân nhắc tổng hợp, giảm độ chi tiết hoặc xử lý tại nguồn.
- [ ] Đã ghi nguồn, dữ liệu dẫn xuất, service, consumer, kho lưu, nhà cung cấp và các bản sao.
- [ ] Đã giới hạn quyền truy cập theo người dùng, vai trò, nhiệm vụ và mục đích.
- [ ] Đã kiểm tra payload API/event, log/trace, export và môi trường thử nghiệm.
- [ ] Đã có retention theo mục đích và quy trình xóa/ẩn danh hoặc hạn chế sử dụng phù hợp.
- [ ] Đã thiết kế cách đồng bộ lựa chọn và yêu cầu dữ liệu đến tất cả bên nhận liên quan.

### Đánh giá và vận hành

- [ ] Đã phân tích hậu quả với cá nhân và thực hiện PIA/DPIA khi cần.
- [ ] Đã đánh giá bên nhận, điều kiện hợp đồng, vị trí xử lý và khả năng chuyển dữ liệu nếu có.
- [ ] Quyết định có người chịu trách nhiệm, phạm vi, điều kiện và bằng chứng phù hợp.
- [ ] Có tín hiệu đánh giá lại khi thay đổi mục đích, tập trường, mô hình, bên nhận hoặc thời hạn giữ.
- [ ] Có cách phát hiện sử dụng ngoài mục đích đã phê duyệt và xử lý sai lệch.

## 16. Tình huống tự luyện

**Đề bài:** một nền tảng học trực tuyến thu thập các sự kiện `lesson_opened`, `lesson_completed` để hiển thị tiến độ và hỗ trợ kỹ thuật. Nhóm marketing đề xuất dùng toàn bộ event gắn `learner_id` để dự đoán học viên có khả năng mua khóa học nâng cao, rồi gửi danh sách cho công ty tiếp thị bên ngoài. Nhóm kỹ thuật cho biết event đã mã hóa, chỉ nhân viên được phân quyền mới truy cập và nhà cung cấp dùng HTTPS.

Hãy phân tích:

1. Mục đích ban đầu và mục đích mới khác nhau thế nào?
2. Security hiện có giải quyết được rủi ro nào, còn thiếu câu hỏi privacy nào?
3. Những dữ liệu nào có thể giảm hoặc thay thế nếu chỉ cần biết mức quan tâm tới khóa nâng cao?
4. Cần kiểm tra gì về căn cứ xử lý, tính tương thích, minh bạch và quyền của cá nhân?
5. Nếu đề xuất được xem xét tiếp, những node/edge/bản sao nào phải đưa vào data map?
6. Khi cá nhân yêu cầu ngừng sử dụng cho tiếp thị hoặc xóa dữ liệu đủ điều kiện, những hệ thống nào cần được xử lý?
7. Tình huống nào cho thấy nên đánh giá tác động trước khi triển khai?

### Gợi ý giải quyết

- **Khác mục đích:** dùng dữ liệu để lưu tiến độ/hỗ trợ là khác với phân khúc tiếp thị và chia sẻ danh sách người có khả năng mua hàng cho bên ngoài.
- **Security chỉ là một phần:** mã hóa và phân quyền giảm nguy cơ truy cập trái phép; không tự chứng minh mục đích mới hợp lệ hoặc người học được thông báo phù hợp.
- **Tối thiểu hóa:** cần đánh giá liệu chỉ số tổng hợp về nhu cầu khóa học hoặc lựa chọn sở thích tự nguyện có đủ hay không; tránh gửi toàn bộ lịch sử học.
- **Điều kiện xử lý:** phải xem mục đích ban đầu, quan hệ tương thích, căn cứ xử lý, thông báo, lựa chọn và quyền theo luật áp dụng. Không được mặc định “đã có dữ liệu thì dùng được”.
- **Data map:** ít nhất có Learning Service, event broker/topic, retry/DLQ, analytics/warehouse, model scoring, marketing platform, nhà cung cấp, log/trace, backup và bản xuất.
- **Quyền và lưu giữ:** cần quản lý mục đích tiếp thị tách biệt, đồng bộ yêu cầu hợp lệ đến nơi nhận, kiểm tra dữ liệu dẫn xuất, tác vụ lỗi và ngoại lệ lưu giữ.
- **Đánh giá tác động:** kết hợp dữ liệu hành vi, lập hồ sơ dự đoán và gửi cho bên ngoài là những tín hiệu cần xem xét rủi ro đối với cá nhân; việc DPIA có bắt buộc hay không phải xác định theo bối cảnh.

**Kết quả hợp lý có thể khác nhau** tùy pháp luật, thông báo, căn cứ, phạm vi xử lý và phương án thiết kế thực tế. Bài tập nhằm rèn cách đặt câu hỏi có hệ thống, không kết luận pháp lý khi thiếu thông tin.

## Ghi nhớ

**Sử dụng lại dữ liệu ngoài mục đích ban đầu là một quyết định xử lý mới cần được đánh giá, không chỉ là một thao tác đọc lại dữ liệu cũ.** Trước khi dùng dữ liệu cho phân tích, cá nhân hóa, tiếp thị, nghiên cứu, AI hoặc chia sẻ cho bên khác, hãy xác định mục đích cụ thể, quan hệ với mục đích ban đầu, căn cứ và điều kiện theo pháp luật áp dụng, mức dữ liệu cần thiết, tác động đến cá nhân và toàn bộ vòng đời của các bản sao. **Privacy by Design** biến các quyết định đó thành hợp đồng dữ liệu, quyền theo mục đích, thông báo minh bạch, thời hạn giữ và khả năng thực hiện quyền của chủ thể dữ liệu trong hệ thống phần mềm.
