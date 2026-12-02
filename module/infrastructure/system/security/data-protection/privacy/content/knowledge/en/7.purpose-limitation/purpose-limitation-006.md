# Ngăn function creep trong sản phẩm

Một ứng dụng học trực tuyến ban đầu lưu tiến độ để người học tiếp tục bài đang dở. Vài tháng sau, nhóm sản phẩm muốn dùng lịch sử tương tác để gợi ý khóa học; nhóm nhân sự muốn dùng dữ liệu đó để xếp hạng hiệu suất; một đối tác đề xuất nhận toàn bộ sự kiện để phát triển dịch vụ khác. **Dữ liệu có thể vẫn là cùng một tập bản ghi, nhưng mục đích và tác động đã thay đổi rõ rệt.**

Hiện tượng một chức năng, hệ thống hoặc tập dữ liệu dần được dùng vượt khỏi mục đích và phạm vi ban đầu thường được gọi là **function creep**. Đó là một rủi ro trọng tâm của nguyên tắc **giới hạn mục đích**: dữ liệu cá nhân được xử lý cho những mục đích xác định, có căn cứ và được quản lý phù hợp, thay vì trở thành nguồn tài nguyên có thể dùng tùy ý mỗi khi xuất hiện một ý tưởng mới.

Bài học thuộc chương **Giới hạn mục đích** của module **SECURITY_DATA_PROTECTION_PRIVACY**, giúp thiết kế sản phẩm có trách nhiệm trong toàn bộ vòng đời dữ liệu cá nhân: từ xác định mục đích, thu thập tối thiểu, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu đến *Privacy by Design*, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích function creep, phân biệt với thay đổi tính năng thông thường và hiện tượng mở rộng mục đích (*purpose creep*).
2. Nhận diện dấu hiệu một tính năng, tập dữ liệu hoặc quyền truy cập đang vượt ranh giới xử lý đã xác định.
3. Viết mô tả mục đích đủ cụ thể để đối chiếu yêu cầu sản phẩm, dữ liệu đầu vào, người nhận, đầu ra và thời hạn lưu giữ.
4. Đánh giá một đề xuất sử dụng dữ liệu mới theo tính cần thiết, kỳ vọng người dùng, căn cứ xử lý, rủi ro và tác động.
5. Đưa các kiểm soát vào quy trình discovery, thiết kế, phát hành, vận hành, tích hợp đối tác và phát triển tính năng AI.
6. Thiết kế phương án thay thế ít dữ liệu hơn và lập hồ sơ quyết định để tránh mở rộng mục đích âm thầm.

## 2. Function creep xảy ra như thế nào?

### 2.1. Khái niệm cốt lõi

**Function creep** là quá trình một chức năng hoặc hệ thống dần được mở rộng cách sử dụng, phạm vi can thiệp hoặc khả năng khai thác, có thể vượt ngoài mục đích, kỳ vọng hoặc các giới hạn đã được đặt ra khi xây dựng ban đầu. Trong quyền riêng tư, function creep thường gắn với việc dữ liệu được **thu thêm, liên kết thêm, giữ lâu hơn, phân tích sâu hơn hoặc dùng để đưa ra những quyết định mới về cá nhân**.

Ví dụ:

- Hệ thống điểm danh được thiết kế để ghi nhận có mặt, rồi dần trở thành công cụ theo dõi vị trí chi tiết và hành vi làm việc.
- Ảnh hồ sơ dùng để nhận diện tài khoản, sau đó được đưa vào hệ thống phân tích cảm xúc mà chưa có đánh giá mục đích tương ứng.
- Nhật ký lỗi dùng để chẩn đoán sự cố, về sau được dùng để phân loại từng khách hàng theo mức độ rủi ro kinh doanh.
- Công cụ chống gian lận thu tín hiệu thiết bị cho mục đích bảo vệ giao dịch, rồi dùng cùng tín hiệu để theo dõi người dùng trên nhiều sản phẩm.

Điểm đáng chú ý là từng bước mở rộng có thể được mô tả là “nhỏ” hoặc “tiện lợi”, nhưng tổng hợp nhiều bước có thể tạo ra hệ thống xử lý dữ liệu khác hẳn ban đầu.

### 2.2. Function creep và purpose creep khác nhau ra sao?

Hai thuật ngữ có liên hệ gần và đôi khi được dùng chồng lấn. Có thể phân biệt để phân tích kỹ hơn:

| Khái niệm | Trọng tâm | Ví dụ |
| --- | --- | --- |
| **Function creep** | Chức năng hoặc năng lực của sản phẩm dần mở rộng so với phạm vi, kỳ vọng ban đầu. | Tính năng điểm danh trở thành công cụ chấm điểm năng suất. |
| **Purpose creep** | Dữ liệu đã thu cho một mục đích dần được sử dụng cho mục đích khác mà chưa được xem xét phù hợp. | Lịch sử đăng nhập phục vụ xác thực được dùng để nhắm quảng cáo cá nhân. |
| **Scope creep** trong quản lý dự án | Phạm vi công việc hoặc yêu cầu phát triển tăng ngoài kế hoạch. | Dự án thêm màn hình mới sau khi chốt yêu cầu; chưa chắc liên quan dữ liệu cá nhân. |

Function creep có thể dẫn tới purpose creep, nhưng một tính năng mới **không mặc nhiên** là vi phạm quyền riêng tư. Vấn đề nằm ở cách thay đổi được đánh giá, thông báo, giới hạn và thực hiện theo các nghĩa vụ áp dụng.

### 2.3. Ranh giới khó thấy vì dữ liệu không thay đổi tên

Một nhóm có thể nghĩ: “Chúng ta chỉ đọc lại bảng hiện có, không thu thêm dữ liệu nên không có vấn đề”. Nhưng rủi ro vẫn có thể xuất hiện nếu:

1. **Mục đích thay đổi:** từ vận hành dịch vụ sang đánh giá hành vi hoặc ra quyết định.
2. **Người nhận thay đổi:** từ người dùng sang người quản lý, nhà quảng cáo hoặc đối tác.
3. **Độ chi tiết thay đổi:** từ báo cáo tổng hợp sang hồ sơ cá nhân.
4. **Dữ liệu được liên kết:** ghép nhật ký học tập với hồ sơ nhân sự hoặc nguồn bên ngoài.
5. **Thời hạn thay đổi:** giữ vô thời hạn để chờ cơ hội phân tích trong tương lai.
6. **Tác động thay đổi:** từ hỗ trợ học tập sang ảnh hưởng đến đánh giá, phúc lợi hoặc cơ hội nghề nghiệp.

Từ góc nhìn chủ thể dữ liệu, **ai biết điều gì về mình và dùng để làm gì** có thể quan trọng hơn việc tổ chức có thêm cột mới trong cơ sở dữ liệu hay không.

## 3. Ba tín hiệu cảnh báo: bất ngờ, vượt mức cần thiết, thiếu người chịu trách nhiệm

### 3.1. Người dùng có thể bất ngờ trước cách sử dụng mới

Một người học có thể dự đoán rằng tiến độ được dùng để đánh dấu bài hoàn thành. Họ có thể không dự đoán dữ liệu đó được kết hợp với lịch truy cập để xếp hạng nhân viên. **Kỳ vọng hợp lý trong bối cảnh** là tín hiệu quan trọng khi đánh giá rủi ro, dù không tự thay thế việc xác định căn cứ và nghĩa vụ pháp lý.

Thử đặt câu hỏi: “Nếu giải thích cách dùng mới bằng hai câu rõ ràng cho người bị ảnh hưởng, họ có nhận ra sự liên quan đến mục đích ban đầu không? Điều gì khiến họ ngạc nhiên hoặc lo ngại?”

### 3.2. Dữ liệu đang được dùng nhiều hơn mức mục đích yêu cầu

Tính năng chỉ cần biết bài học đã hoàn thành có thể không cần mọi lần nhấp chuột, vị trí địa lý hoặc lịch sử tìm kiếm. Việc tích trữ các sự kiện “để tối ưu về sau” khiến những mục đích mới dễ được thêm mà không qua bước đánh giá.

Tối thiểu hóa dữ liệu là **kiểm soát dự phòng cho function creep**: những dữ liệu không được thu hoặc không còn giữ sẽ không trở thành nguyên liệu sẵn có cho cách dùng ngoài phạm vi.

### 3.3. Không ai nhận trách nhiệm cho mục đích phát sinh

Trong một tổ chức lớn, nhóm thu dữ liệu, nhóm phân tích, nhà cung cấp AI và nhóm sản phẩm khác nhau có thể cùng sử dụng một tập dữ liệu. Nếu mọi bên chỉ kiểm tra “có quyền đọc bảng không”, hoạt động xử lý mới có thể không có chủ sở hữu nghiệp vụ, căn cứ, thông báo hoặc thời hạn phù hợp.

Một đề xuất sử dụng dữ liệu phải có **người chịu trách nhiệm quyết định mục đích**, người kiểm tra tác động và người thực hiện giới hạn kỹ thuật.

## 4. Xác lập “hợp đồng mục đích” ngay từ đầu

Để phát hiện mở rộng mục đích, trước tiên phải biết **ranh giới đã được xác định là gì**. Một mô tả mơ hồ như “cải thiện dịch vụ” hoặc “phân tích người dùng” thường không đủ cụ thể để làm tiêu chí kiểm soát.

### 4.1. Mẫu mô tả mục đích có thể kiểm chứng

Mỗi hoạt động xử lý nên trả lời được:

| Thành phần | Câu hỏi phải làm rõ | Ví dụ: tiếp tục bài học đang dở |
| --- | --- | --- |
| Mục đích | Tác vụ nào đang phục vụ lợi ích nào? | Lưu tiến độ để người học tiếp tục đúng vị trí đã dừng. |
| Chủ thể dữ liệu | Ai bị ảnh hưởng? | Người học đang đăng nhập. |
| Dữ liệu cần | Trường nào thực sự cần thiết? | Mã người học, mã bài, vị trí hoặc trạng thái học. |
| Căn cứ xử lý | Hoạt động dựa trên căn cứ phù hợp nào? | Phải được xác định theo mô hình dịch vụ và pháp luật áp dụng. |
| Người có quyền xem | Ai cần dữ liệu để hoàn thành tác vụ? | Người học, dịch vụ lưu tiến độ; nhân viên hỗ trợ khi có lý do phù hợp. |
| Người nhận ngoài tổ chức | Có chuyển cho nhà cung cấp nào không? | Chỉ các bên cần thiết cho vận hành, theo điều kiện được xác định. |
| Đầu ra | Hệ thống tạo kết quả gì? | Vị trí bài học để tiếp tục. |
| Thời hạn | Giữ dữ liệu đến khi nào? | Theo tiêu chí lưu giữ được duyệt cho nhu cầu học và nghĩa vụ liên quan. |
| Ngoài phạm vi | Chưa cho phép dùng vào việc gì? | Chấm điểm năng suất hoặc quảng cáo cá nhân nếu chưa có đánh giá riêng. |
| Sự kiện đánh giá lại | Khi nào phải mở kiểm tra mới? | Thêm phân tích hành vi, báo cáo nhân sự hoặc nhà cung cấp mới. |

Một mục đích cụ thể có thể có nhiều bước kỹ thuật hỗ trợ nhưng phải giữ được quan hệ rõ giữa **hoạt động xử lý** và **kết quả đã nêu**.

### 4.2. Đặt tên đúng cho mục đích phụ

Giả sử nền tảng muốn thêm tính năng gợi ý bài học. Đừng mặc định coi việc này là bước nhỏ của “lưu tiến độ”. Hãy ghi thành một hoạt động cần đánh giá:

- Mục đích: gợi ý nội dung tiếp theo phù hợp với tiến độ.
- Dữ liệu ứng viên: chủ đề đã học, trạng thái hoàn thành; xem có cần tương tác chi tiết không.
- Đầu ra: danh sách bài gợi ý cho người học, không phải điểm đánh giá nhân sự.
- Người xem: người học và các bộ phận thực sự cần trong phạm vi đã xác định.
- Căn cứ, minh bạch, quyền, thời hạn và rủi ro: đánh giá theo bối cảnh.

Nếu đề xuất đi tiếp tới “xuất điểm rủi ro bỏ học cho quản lý trực tiếp”, đó là một thay đổi khác đáng được xem xét riêng.

### 4.3. Ghi ranh giới dưới dạng dữ liệu quản trị

Ví dụ mô tả mục đích trong một **sổ đăng ký hoạt động xử lý** (*purpose registry*):

~~~yaml
purpose_id: learning_resume_v1
purpose_name: Tiep_tuc_bai_hoc_dang_do
description: Luu vi_tri_hoc_de_nguoi_hoc_tiep_tuc
data_subjects:
  - learners
data_fields:
  - learner_id
  - lesson_id
  - progress_state
authorized_uses:
  - restore_learning_position
out_of_scope_examples:
  - employee_performance_ranking
  - third_party_ad_targeting
recipients:
  - authorized_learning_services
retention_rule: defined_by_approved_policy
change_triggers:
  - new_inference
  - new_recipient
  - new_business_purpose
  - expanded_retention
owner: learning_product_owner
review_state: illustrative_only
~~~

Đây là mẫu minh họa, **không phải cấu hình tuân thủ có thể dùng nguyên trạng**. Trường căn cứ xử lý, thời hạn và bên nhận thật phải được hoàn thiện theo thực tế và quy định áp dụng; tên trạng thái trong mẫu không có giá trị phê duyệt.

## 5. Đánh giá một đề xuất sử dụng mới

Khi xuất hiện ý tưởng dùng lại dữ liệu, nên lập bản so sánh **hoạt động hiện tại** và **hoạt động đề xuất**. Tránh quyết định chỉ dựa vào việc dữ liệu đã có sẵn hay chi phí phát triển thấp.

### 5.1. Bảy câu hỏi đánh giá

1. **Mục đích mới là gì?** Có thể mô tả thành kết quả cụ thể và xác định người hưởng lợi, người chịu tác động không?
2. **Liên quan mục đích ban đầu đến mức nào?** Cách dùng mới có nằm trong phạm vi được xác định hay cần được xem xét như mục đích khác?
3. **Căn cứ xử lý có phù hợp không?** Hoạt động có đáp ứng điều kiện pháp lý, hạn chế, nghĩa vụ thông báo và quyền của cá nhân theo quy định áp dụng không?
4. **Dữ liệu nào thực sự cần?** Có thể đạt kết quả bằng dữ liệu tổng hợp, ít trường hơn, ít chi tiết hơn hoặc không cần dữ liệu cá nhân không?
5. **Bối cảnh và kỳ vọng của người có dữ liệu là gì?** Họ đã được thông tin về việc xử lý nào, trong mối quan hệ nào và có vị thế ra sao?
6. **Hệ quả tiềm tàng là gì?** Có thể tạo phân loại sai, lộ thông tin, theo dõi, kỳ thị hoặc quyết định ảnh hưởng đáng kể đến con người không?
7. **Có biện pháp và người chịu trách nhiệm không?** Ai được xem, chuyển cho ai, giữ bao lâu, làm sao thực hiện quyền và chứng minh kết quả?

Các hệ thống pháp luật có thể sử dụng tiêu chí **tính tương thích của mục đích xử lý tiếp theo** với mục đích ban đầu, nhưng cách đánh giá, ngoại lệ và nghĩa vụ cụ thể khác nhau. Không thể dùng một checklist chung để tự động kết luận “được phép” hoặc “không được phép” trong mọi trường hợp.

### 5.2. Ma trận quyết định theo mức thay đổi

| Đề xuất | So với mục đích ban đầu | Hướng xử lý |
| --- | --- | --- |
| Sửa lỗi để tiến độ lưu chính xác hơn | Vẫn trực tiếp phục vụ chức năng đã xác định. | Kiểm tra dữ liệu cần, log, quyền và việc thay đổi kỹ thuật. |
| Hiển thị cho người học biểu đồ tiến bộ của chính họ | Có liên quan, có thể phát sinh xử lý và đầu ra mới. | Làm rõ dữ liệu cần, kỳ vọng, minh bạch và phạm vi sử dụng. |
| Gợi ý khóa học dựa trên lịch sử hoàn thành | Phân tích và cá nhân hóa thêm. | Đánh giá riêng mục đích, căn cứ, đầu ra, rủi ro và lựa chọn phù hợp. |
| Gửi hồ sơ học tập cho đối tác quảng cáo | Mục đích và bên nhận thay đổi lớn. | Không triển khai nếu chưa xác định và đáp ứng đầy đủ điều kiện áp dụng. |
| Dùng lịch sử học làm đầu vào chấm điểm nhân viên | Tác động đối với cá nhân thay đổi đáng kể. | Đánh giá tăng cường, cân nhắc phương án khác; kiểm tra vai trò, tính cần thiết và điều kiện pháp lý. |

### 5.3. Không đồng nhất sự đồng ý với quyền xử lý vô hạn

Khi cần sự đồng ý, nội dung phải phù hợp điều kiện áp dụng và mục đích cụ thể. Sự đồng ý cho việc gửi thông báo khóa học không tự động bao trùm mọi hoạt động phân tích hoặc chia sẻ tiếp theo.

Ngược lại, **không phải mọi hoạt động xử lý đều dựa trên sự đồng ý**. Tùy trường hợp có thể có căn cứ hợp lệ khác. Điều quan trọng là xác định căn cứ phù hợp với từng hoạt động, kiểm tra điều kiện và thực hiện đầy đủ nghĩa vụ còn lại. Không nên dùng hộp kiểm “đồng ý với mọi mục đích hiện tại và tương lai” để bỏ qua thiết kế ranh giới.

## 6. Các con đường function creep thường gặp trong sản phẩm

| Con đường mở rộng | Bước đầu hợp lý | Bước phát sinh rủi ro | Điểm kiểm soát |
| --- | --- | --- | --- |
| **Product analytics** | Đếm số lần tính năng lỗi để cải thiện chất lượng. | Gắn mọi sự kiện với tài khoản và dùng để theo dõi hành vi riêng lẻ không cần thiết. | Danh mục sự kiện theo mục đích; mức chi tiết và hạn lưu. |
| **Chức năng gợi ý** | Gợi ý bài kế tiếp từ chủ đề đã hoàn thành. | Tạo hồ sơ sở thích lâu dài và dùng cho mục đích tiếp thị khác. | Xác định mục đích mới, dữ liệu suy luận và cách thực hiện quyền. |
| **Báo cáo nội bộ** | Báo cáo tỷ lệ hoàn thành khóa ở mức nhóm. | Công bố thứ hạng và lịch sử truy cập từng nhân viên. | Phân quyền, giới hạn độ chi tiết, rà soát tác động. |
| **Chống gian lận** | Phát hiện đăng nhập bất thường. | Dùng dấu vết thiết bị theo dõi người qua nhiều dịch vụ khác. | Ràng buộc mục đích và khả năng liên kết giữa hệ thống. |
| **Tích hợp đối tác** | Gửi email giao dịch cần thiết. | Cho nhà cung cấp dùng danh sách người nhận để xây dựng hồ sơ riêng. | Kiểm soát bên nhận, hợp đồng, điều kiện dùng tiếp, thời hạn. |
| **Dữ liệu thử nghiệm** | Tái hiện một lỗi kỹ thuật. | Sao chép dữ liệu thật vào kho test rồi tái dùng cho dự án khác. | Dữ liệu giả, quy trình ngoại lệ, xóa bản sao. |
| **AI và mô hình suy luận** | Tóm tắt yêu cầu hỗ trợ. | Dùng mọi cuộc hội thoại để huấn luyện hoặc chấm điểm khách hàng. | Tách mục đích, kiểm soát đầu vào, đầu ra và điều kiện nhà cung cấp. |
| **Thời hạn lưu giữ** | Lưu log trong kỳ cần chẩn đoán. | Giữ log vô thời hạn để “có thể phân tích sau”. | Lịch lưu giữ theo mục đích và kiểm tra hết hạn. |

Không thể xác định mọi trường hợp chỉ bằng tên tính năng. Cần xem dữ liệu thực tế, mục đích và tác động đối với con người.

## 7. Privacy by Design: xây hàng rào kỹ thuật quanh mục đích

Kiểm soát bằng tài liệu rất cần thiết, nhưng nếu dữ liệu được sao chép tự do và mọi nhóm đều có quyền truy cập, ranh giới mục đích sẽ khó thực thi. *Privacy by Design* đưa yêu cầu giới hạn mục đích vào thiết kế sản phẩm và kiến trúc dữ liệu.

### 7.1. Giảm thu thập ngay tại nguồn

- Chỉ instrument những sự kiện có mục đích xác định; tránh thu “mọi click” nếu không cần.
- Phân biệt dữ liệu phục vụ vận hành, bảo mật, phân tích và tiếp thị.
- Giới hạn trường nội dung tự do, dữ liệu vị trí và định danh thiết bị khi không có nhu cầu tương ứng.
- Tránh bật mặc định những luồng thu thập phụ thuộc vào điều kiện hoặc lựa chọn mà chưa được đánh giá.
- Xem xét tính cần thiết của dữ liệu dẫn xuất, không chỉ dữ liệu người dùng nhập.

Ví dụ: muốn biết bài học nào có tỷ lệ bỏ dở cao có thể chỉ cần thống kê theo bài và giai đoạn, không nhất thiết lưu chuỗi tương tác nhận diện từng người trong nhiều năm.

### 7.2. Gắn metadata mục đích và chủ sở hữu

Một pipeline dữ liệu nên có mô tả **nguồn, mục đích, nhóm chủ thể, mức độ nhận diện, người phụ trách, thời hạn, bên nhận và điều kiện tái sử dụng**. Khi tạo bảng dẫn xuất hoặc mô hình mới, cần kế thừa hoặc đánh giá lại ràng buộc từ nguồn.

Trong thực tế, trường dữ liệu không tự hiểu “được dùng vào mục đích nào”. Vì vậy, metadata phải đi cùng quy trình cấp quyền, rà soát truy vấn, kiểm tra luồng xuất và giám sát thay đổi.

### 7.3. Phân quyền theo công việc và phạm vi sử dụng

Quyền “đọc được bảng” không đồng nghĩa “được dùng cho bất kỳ mục đích nào”. Có thể triển khai:

- Tách kho vận hành khỏi kho phân tích ở mức phù hợp.
- Dùng view hoặc API chỉ trả trường cần cho từng mục đích.
- Giảm dữ liệu định danh ở báo cáo; hạn chế drill-down tới từng người.
- Cấp quyền theo vai trò, lý do nghiệp vụ và thời hạn khi phù hợp.
- Kiểm soát quyền export hàng loạt và kết nối với hệ thống ngoài.
- Ghi nhận truy cập và xem xét các cách dùng khác mục đích đã duyệt.

Phân quyền kỹ thuật hỗ trợ thực thi quyết định; vẫn cần người chịu trách nhiệm đối chiếu mục đích, căn cứ và nghĩa vụ.

### 7.4. Giảm khả năng liên kết và nhận diện lại

Khi mục tiêu là phân tích xu hướng, có thể cân nhắc dữ liệu tổng hợp, giới hạn thuộc tính hiếm, giảm độ chính xác thời gian hoặc tách khóa định danh. Giả danh hóa giúp giảm rủi ro nhưng **dữ liệu vẫn có thể là dữ liệu cá nhân** khi liên kết lại được. Một báo cáo theo nhóm cũng có thể tiết lộ cá nhân nếu nhóm chỉ gồm một người.

Ẩn danh hóa phải được đánh giá trong bối cảnh nguồn bổ trợ, bên nhận và công nghệ liên quan; không thể kết luận chỉ vì đã xóa tên hay băm mã tài khoản.

### 7.5. Ràng buộc việc dùng tiếp trong API và pipeline

Ví dụ luồng kiểm soát ở mức khái niệm:

~~~mermaid
flowchart LR
    A["Đề xuất sử dụng dữ liệu"] --> B["Xác định mục đích mới và chủ sở hữu"]
    B --> C{"Có nằm trong phạm vi đã được đánh giá?"}
    C -- "Chưa rõ / Không" --> D["Đánh giá căn cứ, minh bạch, cần thiết và tác động"]
    D --> E{"Đã đủ điều kiện áp dụng?"}
    E -- "Chưa" --> F["Điều chỉnh thiết kế hoặc chưa triển khai"]
    E -- "Có" --> G["Phê duyệt và cập nhật danh mục mục đích"]
    C -- "Có" --> H["Kiểm tra dữ liệu, quyền và thời hạn cụ thể"]
    G --> H
    H --> I["Áp dụng giới hạn trong API / pipeline / báo cáo"]
    I --> J["Giám sát, rà soát và đánh giá lại khi thay đổi"]
~~~

Sơ đồ mô tả **quy trình ra quyết định**; các bước đánh giá chuyên môn và thẩm quyền phê duyệt phải dựa trên hoạt động thực tế và quy định áp dụng. Không có một công tắc phần mềm nào có thể tự thay thế toàn bộ việc đánh giá quyền riêng tư.

## 8. Đưa kiểm soát function creep vào vòng đời phát triển sản phẩm

### 8.1. Product discovery: kiểm tra trước khi chốt yêu cầu

Khi nhóm đề xuất tính năng mới, cần một mục **“Ảnh hưởng đến mục đích xử lý dữ liệu”** trong yêu cầu sản phẩm:

1. Tính năng giải quyết nhu cầu nào và cho ai?
2. Có dùng dữ liệu đang thu cho mục đích khác không?
3. Có tạo hồ sơ, nhãn, điểm số hay suy luận mới về cá nhân không?
4. Có thêm người nhận, tích hợp hoặc quyền truy cập không?
5. Có cần dữ liệu cấp cá nhân hay có thể dùng dữ liệu tổng hợp?
6. Có thay đổi thông báo, lựa chọn, thời hạn hoặc cách xử lý yêu cầu chủ thể không?
7. Có dấu hiệu phải đánh giá tác động quyền riêng tư hoặc chuyển bộ phận chuyên trách không?

Các câu hỏi này nên được xem xét **trước khi quyết định dùng lại dữ liệu**, vì thay thiết kế khi còn ở giai đoạn yêu cầu dễ hơn sau khi đã kết nối nhiều hệ thống.

### 8.2. Thiết kế: biến giới hạn thành yêu cầu kỹ thuật

Thiết kế nên chỉ rõ:

- Trường và sự kiện được thu, nguồn dữ liệu, tần suất và độ chi tiết.
- Đường đi dữ liệu đến database, kho phân tích, log, API, mô hình và đối tác.
- Ai có quyền truy cập dữ liệu chi tiết, tổng hợp hoặc dữ liệu suy luận.
- Trường hợp nào cần người dùng được thông tin hoặc thực hiện lựa chọn theo quy định.
- Thời hạn hoặc tiêu chí lưu giữ và cơ chế xử lý xóa cho từng tập dữ liệu.
- Điểm kiểm tra khi mục đích, bản ghi hoặc bên nhận thay đổi.

Tài liệu kiến trúc cần mô tả **luồng thực tế**, kể cả bản sao và nhật ký. Một thiết kế tuyên bố “chỉ xử lý thống kê” nhưng lại gửi mọi sự kiện gắn ID người dùng sang bên thứ ba chưa đáp ứng được mô tả đó.

### 8.3. Trước khi phát hành: kiểm tra bản triển khai

| Điểm kiểm tra | Cách xác minh |
| --- | --- |
| Phạm vi sự kiện thu thập | So sánh payload/API và cấu hình telemetry với danh mục trường đã duyệt. |
| Quyền truy cập | Thử vai trò người dùng, nhân viên vận hành, quản trị viên và truy xuất qua API. |
| Tính năng suy luận | Kiểm tra dữ liệu đầu vào, đầu ra, ai nhận điểm số hoặc nhãn dự đoán. |
| Minh bạch | Xem thông tin người dùng nhận được trước hoặc tại thời điểm liên quan. |
| Bên nhận và tích hợp | Kiểm tra endpoint, trường gửi, địa điểm xử lý và điều kiện dùng tiếp. |
| Thời hạn và xóa | Xác minh cấu hình hết hạn, đường xóa và trường hợp khôi phục bản sao. |
| Đánh giá tác động | Xác nhận các điều kiện/biện pháp cần thiết đã được xử lý theo quy trình. |

Một tính năng chưa đủ điều kiện không nên được âm thầm bật qua cờ tính năng (*feature flag*) sau khi phát hành. Cờ tính năng vẫn là **một cơ chế kích hoạt hoạt động xử lý**, cần chịu kiểm soát tương ứng.

### 8.4. Khi vận hành: nhận biết sự lệch dần

Rà soát định kỳ những thay đổi có thể không đi qua quy trình phát hành lớn: bảng dashboard mới, truy vấn ad hoc, nhóm nhận dữ liệu mới, thời hạn giữ tăng, chức năng export, tích hợp thử nghiệm hoặc kịch bản AI dùng lại dữ liệu.

Các chỉ số vận hành có thể gồm số mục đích đang hoạt động, luồng chưa có chủ sở hữu, thay đổi ngoài danh mục, quyền truy cập dư thừa, dữ liệu quá hạn và những yêu cầu sử dụng mới còn chờ đánh giá.

## 9. Chốt phạm vi chia sẻ và bên nhận

Một đối tác được thuê gửi email giao dịch không tự động được dùng danh sách email để tạo dịch vụ quảng cáo của mình. Tương tự, việc một nhóm nội bộ có quyền xem dữ liệu để hỗ trợ khách hàng không có nghĩa nhóm đó được chuyển dữ liệu cho một dự án khác.

Trước một luồng chia sẻ hoặc chuyển giao mới, hãy xác định:

1. Bên nhận là ai và vai trò thực tế của họ trong việc quyết định mục đích, phương tiện và thực hiện xử lý?
2. Dữ liệu họ cần ở mức trường, chi tiết và thời gian nào?
3. Mục đích nhận dữ liệu có tương thích và đáp ứng điều kiện xử lý áp dụng không?
4. Có nhà cung cấp phụ, chuyển dữ liệu qua khu vực pháp lý khác hoặc khả năng dùng tiếp cho mục đích riêng không?
5. Có thể chỉ gửi kết quả tổng hợp, dữ liệu giảm chi tiết hoặc dùng API có giới hạn không?
6. Ai xác minh việc giữ, trả lại, xóa hoặc xử lý bản sao khi hợp tác kết thúc?

Hợp đồng, cấu hình kỹ thuật, đánh giá nhà cung cấp và kiểm tra luồng truyền cần phản ánh cùng một phạm vi. **Một điều khoản hợp đồng chung không đủ nếu pipeline thực tế chuyển nhiều dữ liệu hơn mức cần thiết.**

## 10. Function creep trong tính năng AI và phân tích nâng cao

Sự phát triển của AI làm việc tái sử dụng dữ liệu trở nên dễ dàng: hội thoại hỗ trợ có thể biến thành bộ dữ liệu huấn luyện, nhật ký hành vi thành đặc trưng mô hình và báo cáo tổng hợp thành điểm dự báo cho từng tài khoản.

### 10.1. Những nơi mục đích có thể thay đổi

| Thành phần | Mục đích ban đầu | Khả năng mở rộng cần đánh giá |
| --- | --- | --- |
| Hội thoại hỗ trợ | Trả lời và giải quyết yêu cầu. | Huấn luyện hoặc đánh giá mô hình trên nội dung người thật. |
| Lịch sử học tập | Hiển thị tiến độ, xác nhận hoàn thành. | Chấm điểm khả năng nghỉ việc hoặc ưu tiên cơ hội nghề nghiệp. |
| Log an ninh | Phát hiện sự kiện bất thường. | Tạo hồ sơ hành vi liên sản phẩm. |
| Văn bản tải lên | Phân tích tài liệu theo yêu cầu cụ thể. | Lưu nội dung lâu dài vào kho tìm kiếm dùng chung cho các mục đích khác. |
| Embedding/đặc trưng | Hỗ trợ tìm kiếm hoặc gợi ý trong tính năng đã xác định. | Tái sử dụng để suy luận về những đặc điểm mới của cá nhân. |
| Phản hồi mô hình | Hiển thị kết quả cho người dùng. | Lưu kết quả suy luận vào hồ sơ cá nhân và chia sẻ cho nhóm khác. |

**Embedding**, mã định danh giả và đầu ra suy luận vẫn có thể liên quan đến người có thể xác định. Không nên tự coi các dạng biểu diễn kỹ thuật là phi cá nhân.

### 10.2. Kiểm soát trước khi dùng lại dữ liệu cho AI

- Xác định riêng mục đích **suy luận khi người dùng yêu cầu**, **đánh giá chất lượng**, **lưu nhật ký**, **huấn luyện/cải tiến mô hình** và **cung cấp kết quả cho bên khác**.
- Kiểm tra nguồn và loại dữ liệu đầu vào, đặc biệt là thông tin người thứ ba trong file, ảnh hoặc hội thoại.
- Đánh giá điều kiện nhà cung cấp: ai được truy cập, có dùng dữ liệu cho mục đích riêng không, thời hạn giữ và khả năng xóa.
- Giảm định danh và nội dung nhạy cảm nếu không cần cho tác vụ.
- Xác định ai được xem điểm dự báo, nhãn phân loại và quyết định được hỗ trợ bởi mô hình.
- Đánh giá chất lượng, sai lệch, khả năng giải thích và tác động của việc đưa kết quả suy luận vào quyết định.
- Ghi nhận các thay đổi về nguồn dữ liệu, mục đích, bên nhận hoặc khả năng của mô hình; đánh giá lại khi cần.

Một lời hứa “chúng tôi chỉ dùng dữ liệu để cải thiện AI” là quá rộng nếu không rõ cải thiện tính năng nào, bằng dữ liệu nào, trong phạm vi và điều kiện nào.

## 11. Minh bạch và quyền của chủ thể dữ liệu

Người có dữ liệu cần hiểu các hoạt động xử lý quan trọng theo mức và cách thức mà quy định áp dụng yêu cầu. Khi mục đích thay đổi, tổ chức phải xem xét có cần thông báo hoặc đáp ứng điều kiện bổ sung **trước khi** thực hiện cách dùng mới hay không.

Thông báo nên giúp trả lời những câu hỏi thiết yếu:

- Thông tin nào được dùng và nhằm mục đích cụ thể gì?
- Kết quả xử lý ảnh hưởng thế nào đến trải nghiệm hoặc quyết định liên quan đến cá nhân?
- Ai có thể nhận dữ liệu và dữ liệu được giữ trong bao lâu hoặc theo tiêu chí nào?
- Có lựa chọn và quyền nào áp dụng, kênh liên hệ ở đâu?
- Khi mục đích thay đổi, thông tin nào đã được cập nhật?

Theo pháp luật áp dụng, cá nhân có thể có các quyền như được biết, truy cập, chỉnh sửa, yêu cầu xóa, hạn chế, phản đối một số hoạt động, rút lại sự đồng ý hoặc các quyền khác. Những quyền này có điều kiện và ngoại lệ tương ứng; tổ chức cần quy trình tiếp nhận, xác minh, rà soát trên các hệ thống liên quan, phản hồi đúng thời hạn và lưu bằng chứng phù hợp.

Không nên dùng văn bản chính sách rất dài nhưng mơ hồ làm phương tiện hợp thức hóa mọi hoạt động sử dụng dữ liệu trong tương lai. **Minh bạch có ý nghĩa khi người đọc có thể hiểu những cách dùng thực tế.**

## 12. Thời hạn lưu giữ và việc xóa như hàng rào chống mở rộng

Dữ liệu càng được giữ lâu, khả năng xuất hiện mục đích mới ngoài dự tính ban đầu càng lớn. Quy tắc lưu giữ là cách giảm tích lũy dữ liệu có thể bị tái sử dụng tùy tiện.

### Điểm kiểm soát

| Tình huống | Kiểm soát đề xuất |
| --- | --- |
| Tập dữ liệu chỉ phục vụ giao dịch đang mở | Xác định sự kiện kết thúc và quy tắc giữ lại phù hợp. |
| Log chẩn đoán đã hết nhu cầu | Xóa, giảm chi tiết hoặc xử lý theo lịch đã duyệt. |
| Nhóm phân tích muốn giữ dữ liệu lâu hơn | Yêu cầu mô tả mục đích, căn cứ, tác động và tiêu chí lưu giữ mới. |
| Dữ liệu đã chuyển cho nhà cung cấp | Phân công trách nhiệm kết thúc, xóa hoặc trả lại dữ liệu; kiểm soát bản sao phụ. |
| Người dùng yêu cầu xóa | Xem xét quyền và ngoại lệ hợp lệ, xử lý các hệ thống liên quan. |
| Dữ liệu đã đưa vào kho phân tích, cache, backup | Có kế hoạch hết hạn, khôi phục và ngăn tái xuất hiện dữ liệu phải xóa. |

Không có một số ngày giữ dữ liệu chung phù hợp mọi hoạt động. Thời hạn và ngoại lệ cần dựa trên mục đích, nghĩa vụ và quy định cụ thể. **Không được tự động gia hạn chỉ vì tập dữ liệu có thể hữu ích vào một ngày nào đó.**

## 13. Tình huống xuyên suốt: tiến độ học tập trở thành điểm đánh giá nhân sự

### Bối cảnh

Một doanh nghiệp có nền tảng học tập nội bộ. Ban đầu nền tảng dùng:

- **Mã người học và mã bài:** xác định bài đang học.
- **Trạng thái hoàn thành:** giúp người học tiếp tục và xác nhận đã hoàn thành.
- **Thời gian hoàn thành khi cần:** ghi nhận chứng cứ theo yêu cầu đào tạo.

Sau một thời gian, nhóm sản phẩm đưa ra ba đề xuất:

**Đề xuất A:** tạo gợi ý bài học dựa trên các chủ đề người học đã hoàn thành.

**Đề xuất B:** tính “chỉ số tận tâm” từ thời điểm đăng nhập, số lần tua video và lịch sử làm bài rồi chia sẻ cho quản lý.

**Đề xuất C:** chuyển toàn bộ sự kiện học tập cho nhà cung cấp phân tích để phát triển sản phẩm dùng chung cho nhiều khách hàng.

### 13.1. Đánh giá thay đổi

| Tiêu chí | A — Gợi ý nội dung | B — Chỉ số tận tâm | C — Xuất dữ liệu cho đối tác |
| --- | --- | --- | --- |
| Quan hệ với mục đích ban đầu | Có liên hệ với trải nghiệm học, nhưng là cách dùng cần đánh giá. | Chuyển sang đánh giá hành vi và con người; tác động khác đáng kể. | Mục đích và bên nhận mới, phạm vi sử dụng chưa rõ. |
| Dữ liệu tối thiểu | Có thể chỉ cần chủ đề, trạng thái hoàn thành. | Dự kiến thu/khai thác nhiều tín hiệu hơn; cần chứng minh sự cần thiết và độ tin cậy. | Xuất toàn bộ thường vượt nhu cầu của một tác vụ cụ thể. |
| Người bị ảnh hưởng | Người học nhận gợi ý. | Người học có thể chịu ảnh hưởng đến đánh giá nghề nghiệp. | Người học có dữ liệu được chuyển ra ngoài tổ chức. |
| Minh bạch và căn cứ | Cần đối chiếu mục đích và điều kiện áp dụng. | Cần đánh giá tăng cường, xem xét kỳ vọng và tính tương xứng. | Cần xác định vai trò, mục đích, điều kiện pháp lý và hợp đồng. |
| Phương án ít rủi ro | Gợi ý dựa trên chủ đề và thành tích đã chọn, không theo dõi mọi tương tác. | Tập trung kết quả học cụ thể thay vì điểm suy luận mơ hồ về phẩm chất. | Chia sẻ kết quả thống kê phù hợp hoặc API giới hạn dữ liệu nếu đáp ứng nhu cầu. |
| Quyết định sơ bộ | **Cần đánh giá trước khi mở rộng.** | **Chưa triển khai khi thiếu đánh giá và điều kiện cần thiết.** | **Chưa chuyển dữ liệu khi mục đích và bảo vệ chưa rõ.** |

Đây là ví dụ phân tích rủi ro theo dữ kiện giả định, **không phải kết luận pháp lý** cho mọi nền tảng đào tạo.

### 13.2. Vì sao chỉ số B đặc biệt đáng lưu ý?

Thời gian xem video hoặc số lần đăng nhập không nhất thiết phản ánh động lực hay năng lực. Một người có thể học ngoại tuyến, gặp lỗi kết nối hoặc đã biết nội dung. Chuyển một tín hiệu kỹ thuật thành kết luận về phẩm chất con người vừa làm thay đổi mục đích xử lý, vừa tạo nguy cơ kết luận sai.

Nếu dùng kết quả để quyết định về nhân sự, còn phải xem xét ảnh hưởng, quyền và khả năng phản hồi của người liên quan. **Không thể cho rằng một điểm số hợp lệ chỉ vì nó được máy tính tạo ra.**

### 13.3. Điều chỉnh thiết kế theo nguyên tắc tối thiểu

Thay vì ghi mọi thao tác chuột để phục vụ cả ba đề xuất, nhóm có thể thử gợi ý từ những thuộc tính ít hơn:

~~~json
{
  "learner_id": "L-TEST-007",
  "completed_topic_ids": ["privacy-basics", "data-lifecycle"],
  "requested_feature": "next_lesson_recommendation"
}
~~~

Mã trong ví dụ là mã giả lập. Trong hệ thống thật, mã người học vẫn có thể liên hệ đến một người, nên bản ghi vẫn phải được quản lý phù hợp nếu có khả năng nhận diện.

Kết quả thử nghiệm tốt hơn không tự động cho phép thay đổi mục đích. Nhóm vẫn cần xác định căn cứ, minh bạch, phạm vi quyền, thời hạn và tác động của tính năng được đề xuất.

## 14. Khi nào phải đánh giá tác động quyền riêng tư?

Đánh giá tác động giúp tổ chức nhìn thấy **tác động đối với cá nhân**, thay vì chỉ ước tính lợi ích kinh doanh hoặc độ khó kỹ thuật. Việc có bắt buộc đánh giá hay không, tiêu chí và hình thức hồ sơ phụ thuộc pháp luật, chính sách và tính chất hoạt động.

Các dấu hiệu nên đưa vào bước sàng lọc rủi ro gồm:

- Mục đích mới khác đáng kể so với mục đích đã thông báo.
- Thu dữ liệu có mức độ nhạy cảm cao, có người dễ bị tổn thương hoặc thu ở quy mô lớn.
- Theo dõi hành vi liên tục hoặc kết hợp dữ liệu từ nhiều bối cảnh.
- Tạo hồ sơ, chấm điểm hay hỗ trợ quyết định có ảnh hưởng đáng kể đến cá nhân.
- Mở rộng bên nhận, điều kiện chuyển dữ liệu hoặc khả năng dùng tiếp của nhà cung cấp.
- Tăng thời hạn lưu, độ chi tiết hoặc số lượng người có quyền xem.
- Khó giải thích hoạt động cho người bị ảnh hưởng hoặc khó thực hiện quyền của họ.

Một đánh giá phù hợp nên ghi mục đích, phạm vi cần thiết, người chịu tác động, nguồn dữ liệu, luồng xử lý, khả năng gây hại, phương án thay thế, biện pháp giảm thiểu, rủi ro còn lại và trách nhiệm ra quyết định. Rủi ro chưa được giải quyết cần được xử lý theo quy trình chuyên trách, không chỉ đánh dấu “đã xem xét”.

## 15. Nếu đã phát hiện function creep thì xử lý thế nào?

Một báo cáo ad hoc có thể đã lưu ngoài dự kiến, pipeline có thể đã gửi dữ liệu cho nhà cung cấp mới, hoặc một công cụ AI có thể đã nhận lịch sử hội thoại chưa được rà soát. Khi phát hiện, cần **giới hạn tác động và xác định phạm vi xử lý thực tế**, không chỉ sửa tên mục đích trong tài liệu.

### Quy trình xử lý

1. **Nhận diện và ghi lại sự việc:** tính năng hoặc hoạt động nào dùng dữ liệu khác phạm vi; nguồn, bên nhận và thời điểm bắt đầu?
2. **Ngăn lan rộng khi cần:** giới hạn truy cập, tạm dừng luồng hoặc cách dùng mới theo quy trình có thẩm quyền trong khi đánh giá.
3. **Đánh giá dữ liệu và tác động:** nhóm chủ thể, loại dữ liệu, dữ liệu suy luận, thời hạn, nơi sao chép và ảnh hưởng có thể xảy ra.
4. **Kiểm tra điều kiện xử lý:** mục đích, căn cứ, minh bạch, sự cần thiết, nghĩa vụ với đối tác và quyền của cá nhân.
5. **Chọn hành động khắc phục:** giảm hoặc ngừng xử lý, sửa luồng, thu hồi quyền, xóa dữ liệu vượt phạm vi theo quy định, bổ sung thông tin hoặc thủ tục khi cần.
6. **Xem xét nghĩa vụ sự cố:** nếu có lộ lọt, truy cập hoặc chuyển giao không được phép, áp dụng quy trình ứng phó sự cố và các nghĩa vụ liên quan.
7. **Ngăn tái diễn:** cập nhật danh mục mục đích, quy trình phê duyệt, tự động kiểm tra payload, quyền export và quản lý thay đổi.

Không tự ý xóa bằng chứng đang phải được bảo quản hợp pháp; quyết định giữ, xóa hoặc hạn chế xử lý cần có căn cứ và người chịu trách nhiệm.

## 16. Trách nhiệm và bằng chứng để kiểm soát lâu dài

| Vai trò | Đóng góp vào việc ngăn function creep | Bằng chứng điển hình |
| --- | --- | --- |
| **Chủ sản phẩm/nghiệp vụ** | Định nghĩa mục đích, phạm vi tính năng và lý do thay đổi. | Yêu cầu sản phẩm, mô tả mục đích, quyết định phạm vi. |
| **Kỹ sư phần mềm/dữ liệu** | Áp dụng giới hạn ở event, API, pipeline, truy cập, thời hạn và xóa. | Schema, cấu hình, kiểm tra payload, tài liệu data flow. |
| **Nhóm phân tích/AI** | Nêu nguồn dữ liệu, đầu ra suy luận, người nhận, độ tin cậy và tác động. | Mô tả mô hình/phân tích, bảng đặc trưng, hồ sơ đánh giá. |
| **Bộ phận quyền riêng tư/pháp lý** | Tư vấn căn cứ, mục đích, minh bạch, quyền và đánh giá tác động khi cần. | Nhận xét, yêu cầu khắc phục, hồ sơ đánh giá. |
| **Bảo mật** | Hạn chế truy cập, chia sẻ và phát hiện luồng chưa được kiểm soát. | Rà soát quyền, log kiểm soát và hồ sơ sự cố. |
| **Quản lý nhà cung cấp** | Đánh giá vai trò bên nhận, điều kiện dùng tiếp và kết thúc xử lý. | Danh mục đối tác, hợp đồng, kết quả kiểm tra. |
| **Vận hành/hỗ trợ** | Nhận diện yêu cầu phát sinh và tiếp nhận phản hồi từ người có dữ liệu. | Ticket, quy trình xử lý quyền, hồ sơ khắc phục. |

Cơ cấu thực tế có thể khác. Điều cốt lõi là mỗi mục đích xử lý có chủ sở hữu và thay đổi lớn có người chịu trách nhiệm quyết định.

### 16.1. Mẫu phiếu đánh giá thay đổi mục đích

~~~text
Mục đích hiện tại:
Mục đích đề xuất:
Tính năng/nhóm đưa ra yêu cầu:
Lợi ích và người bị ảnh hưởng:
Nguồn dữ liệu và trường cần thiết:
Dữ liệu mới tạo hoặc suy luận:
Quan hệ với mục đích hiện tại:
Căn cứ xử lý và điều kiện áp dụng:
Thông báo/lựa chọn/quyền cần xem xét:
Người nhận, tích hợp và nơi xử lý:
Thời hạn, bản sao và cơ chế xóa:
Rủi ro và phương án ít dữ liệu hơn:
Kết quả sàng lọc đánh giá tác động:
Biện pháp kỹ thuật và người thực hiện:
Người phê duyệt theo quy trình:
Kết quả: Chấp nhận / Sửa thiết kế / Chưa triển khai
Điều kiện đánh giá lại:
~~~

Phiếu không tự tạo quyền xử lý. Tác dụng của nó là buộc đề xuất mới có **mục đích, tiêu chí, người chịu trách nhiệm và bằng chứng**, thay vì lặng lẽ nối thêm một pipeline.

## 17. Chỉ số vận hành và dấu hiệu cần rà soát

Có thể theo dõi tùy bối cảnh:

- Tỷ lệ hoạt động xử lý có mô tả mục đích, chủ sở hữu và dữ liệu sử dụng rõ ràng.
- Số sự kiện telemetry mới chưa được gắn với mục đích đã xét.
- Số bảng, mô hình, báo cáo hoặc API dùng dữ liệu cá nhân cho mục đích mới chưa có quyết định.
- Số bên nhận dữ liệu mới, quyền export hoặc luồng liên hệ thống xuất hiện ngoài danh mục.
- Số tập dữ liệu quá hạn lưu hoặc không có tiêu chí hết hạn.
- Tỷ lệ yêu cầu thay đổi mục đích đã đánh giá phương án ít dữ liệu hơn.
- Mức hoàn thành biện pháp giảm rủi ro được xác định trong đánh giá tác động.
- Kết quả kiểm tra thực tế giữa chính sách công bố, mục đích đăng ký và payload được gửi.

Các chỉ số là công cụ phát hiện. **Việc có nhiều phiếu được duyệt không chứng minh hệ thống an toàn** nếu luồng dữ liệu thực tế chưa được kiểm tra.

## 18. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu phù hợp |
| --- | --- |
| “Dữ liệu đã thu hợp lệ thì có thể dùng cho mọi tính năng tương lai.” | Mục đích sử dụng tiếp vẫn cần được đánh giá, bao gồm căn cứ, phạm vi, minh bạch và quyền áp dụng. |
| “Không thêm cột mới nên không có rủi ro.” | Thay đổi bên nhận, suy luận, thời hạn hoặc tác động có thể làm tăng rủi ro dù dùng cột cũ. |
| “Mọi thay đổi sản phẩm đều là function creep xấu.” | Thay đổi có thể hợp lý nếu được xác định, đánh giá và triển khai theo điều kiện phù hợp. |
| “Tính năng chỉ chạy nội bộ nên không cần xem xét quyền riêng tư.” | Sử dụng nội bộ vẫn có thể ảnh hưởng tới cá nhân và vượt mục đích. |
| “Có quyền truy cập kỹ thuật nghĩa là được dùng cho mục đích mới.” | Quyền kỹ thuật không thay thế căn cứ và giới hạn mục đích xử lý. |
| “Cứ bổ sung câu chung vào chính sách là đủ.” | Minh bạch phải phù hợp cách dùng thực tế; các nghĩa vụ và điều kiện khác vẫn cần đáp ứng. |
| “Người dùng đã đồng ý một lần là đủ mãi mãi.” | Cần đánh giá nội dung, phạm vi và hiệu lực của căn cứ xử lý theo hoạt động cụ thể. |
| “Giả danh hóa làm dữ liệu thành phi cá nhân.” | Nếu còn khả năng liên kết, dữ liệu thường vẫn là dữ liệu cá nhân. |
| “AI chỉ học quy luật nên đầu vào không còn vấn đề quyền riêng tư.” | Đầu vào, đặc trưng, mô hình và đầu ra có thể liên quan đến cá nhân; mục đích dùng tiếp cần xem xét. |
| “Cứ giữ dữ liệu càng lâu càng tốt vì tương lai có thể hữu ích.” | Thời hạn cần có mục đích và căn cứ; giữ không giới hạn làm tăng nguy cơ mở rộng mục đích. |

## 19. Bài tập tự kiểm tra

**Câu 1.** Ứng dụng thu thời gian đăng nhập để phát hiện truy cập bất thường. Nhóm kinh doanh muốn dùng cùng log để phân loại mức quan tâm mua hàng của từng khách. Đây có phải dấu hiệu function creep không?

**Gợi ý:** Có. Dữ liệu từ mục đích an ninh được đề xuất dùng sang phân loại hành vi kinh doanh; cần đánh giá riêng mục đích, căn cứ, sự cần thiết, kỳ vọng và tác động.

**Câu 2.** Vì sao mô tả “dùng dữ liệu để phát triển sản phẩm” chưa đủ để kiểm soát mở rộng mục đích?

**Gợi ý:** Quá rộng để biết tính năng nào, dữ liệu nào, người nhận nào và tác động nào nằm trong phạm vi; cần một mô tả cụ thể có thể kiểm chứng.

**Câu 3.** Nền tảng lưu trạng thái hoàn thành khóa. Có thể dùng ngay trạng thái đó để xếp hạng công khai từng nhân viên vì dữ liệu đã tồn tại không?

**Gợi ý:** Không thể suy ra như vậy. Cách dùng, người nhận và tác động thay đổi; phải xem xét điều kiện xử lý, tính cần thiết, minh bạch và phương án ít rủi ro hơn.

**Câu 4.** Một nhóm phân tích muốn dự đoán tỷ lệ bỏ học toàn hệ thống. Vì sao nên xem xét báo cáo tổng hợp thay vì xuất lịch sử chi tiết từng người?

**Gợi ý:** Nếu mục đích chỉ cần xu hướng chung, dữ liệu tổng hợp phù hợp có thể giảm lộ diện cá nhân, số người truy cập dữ liệu chi tiết và khả năng tái sử dụng ngoài mục đích.

**Câu 5.** Tại sao việc tăng thời hạn lưu giữ cũng có thể tạo điều kiện cho function creep?

**Gợi ý:** Dữ liệu giữ lâu hơn làm tăng cơ hội hình thành mục đích mới ngoài dự tính, kết hợp dữ liệu và mở rộng người nhận; thời hạn cần được đánh giá và có căn cứ.

**Câu 6.** Cờ tính năng mới kích hoạt gửi dữ liệu người học sang dịch vụ ngoài nhưng chưa phát hành giao diện mới. Có cần kiểm tra quyền riêng tư trước khi bật cờ không?

**Gợi ý:** Có. Việc kích hoạt đã làm thay đổi xử lý và bên nhận dữ liệu; quyết định không phụ thuộc có giao diện mới hay không.

**Câu 7.** Nhóm AI muốn sử dụng hội thoại hỗ trợ để huấn luyện mô hình. Cần phân biệt những mục đích nào?

**Gợi ý:** Xử lý hội thoại để giải quyết yêu cầu, lưu trữ vận hành, đánh giá chất lượng, huấn luyện/cải tiến mô hình, chia sẻ cho nhà cung cấp và dùng đầu ra suy luận là những hoạt động có thể có điều kiện khác nhau.

## 20. Checklist chống function creep cho một thay đổi sản phẩm

Trước khi triển khai một tính năng hoặc cách dùng dữ liệu mới, kiểm tra:

- [ ] Đã mô tả mục đích mới đủ cụ thể và nêu lợi ích, người bị ảnh hưởng.
- [ ] Đã so sánh với mục đích hiện tại và chỉ ra điểm khác về dữ liệu, đầu ra, người nhận, tác động.
- [ ] Đã đánh giá căn cứ xử lý và điều kiện pháp lý áp dụng.
- [ ] Đã rà soát kỳ vọng người dùng, thông báo và cơ chế lựa chọn khi cần.
- [ ] Đã chứng minh từng trường và mức chi tiết dữ liệu cần cho mục đích.
- [ ] Đã đánh giá phương án dùng ít dữ liệu, dữ liệu tổng hợp hoặc thiết kế khác.
- [ ] Đã rà soát các nhãn suy luận, điểm dự đoán và quyết định tác động đến cá nhân.
- [ ] Đã xác định quyền truy cập, luồng xuất và điều kiện bên nhận mới.
- [ ] Đã xác định thời hạn hoặc tiêu chí lưu giữ và cơ chế xóa/bản sao.
- [ ] Đã xem xét khả năng thực hiện quyền của chủ thể dữ liệu.
- [ ] Đã sàng lọc rủi ro và thực hiện đánh giá tác động khi cần.
- [ ] Đã cập nhật danh mục mục đích, bản đồ dữ liệu và người chịu trách nhiệm.
- [ ] Đã kiểm tra payload, pipeline, báo cáo và cờ tính năng thực tế.
- [ ] Đã xác định điều kiện phải đánh giá lại và bằng chứng kiểm chứng sau phát hành.

Checklist giúp nhóm nhận diện thiếu sót và phân công xử lý; nó **không thay thế đánh giá chuyên môn hoặc là chứng nhận tuân thủ pháp luật**.

## 21. Kết luận

Function creep không nhất thiết bắt đầu bằng một quyết định lớn. Nó thường hình thành từ những thay đổi nhỏ: thêm sự kiện, giữ dữ liệu lâu hơn, mở một quyền truy cập, tích hợp một nhà cung cấp hoặc tái sử dụng kết quả phân tích. Khi các bước này không được đánh giá lại, sản phẩm có thể dần xử lý dữ liệu ngoài mục đích ban đầu và ngoài kỳ vọng của người có dữ liệu.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, cách ngăn function creep là **xác định rõ mục đích, thu thập tối thiểu, thiết kế ranh giới kỹ thuật, minh bạch, quản lý quyền chủ thể, kiểm soát chia sẻ, thời hạn lưu và xóa, đồng thời đánh giá tác động trước thay đổi đáng kể**.

**Mỗi khi có ý tưởng dùng lại dữ liệu, hãy hỏi: “Mục đích mới có thực sự nằm trong phạm vi đã được đánh giá, dữ liệu nào là cần thiết, ai bị ảnh hưởng và chúng ta có thể chứng minh quyết định này ra sao?”**
