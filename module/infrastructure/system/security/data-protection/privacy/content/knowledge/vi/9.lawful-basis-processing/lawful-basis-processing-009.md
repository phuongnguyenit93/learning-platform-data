# Ghi nhận cơ sở xử lý cùng với mục đích

Một nền tảng học tập có thể xử lý cùng một địa chỉ email để tạo tài khoản, gửi thông báo về khóa học, trả lời yêu cầu hỗ trợ hoặc giới thiệu sản phẩm mới. **Dữ liệu giống nhau không có nghĩa các hoạt động xử lý có cùng mục đích và cùng cơ sở pháp lý.** Nếu chỉ ghi một dòng “có email, đã đồng ý”, tổ chức rất khó giải thích tại sao mỗi hoạt động được thực hiện, cần dữ liệu gì, người học đã được thông báo thế nào và điều gì phải thay đổi khi mục đích mở rộng.

Bài học thuộc chương **Cơ sở xử lý** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là cách **ghi nhận cơ sở xử lý (lawful basis/legal basis) cùng với mục đích** thành một hồ sơ có thể kiểm tra, cập nhật và sử dụng trong thiết kế sản phẩm. Việc này kết nối với bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu: xác định mục đích, tối thiểu hóa dữ liệu, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, *Privacy by Design*, chia sẻ, lưu giữ, xóa và đánh giá tác động.

> **Lưu ý phạm vi:** Các căn cứ xử lý, điều kiện sử dụng, ngoại lệ và nghĩa vụ chứng minh khác nhau theo hệ thống pháp luật, loại dữ liệu, chủ thể, hoạt động và vai trò tổ chức. Bài này dạy **phương pháp quản trị và ghi nhận**; ví dụ pháp lý chỉ mang tính minh họa, không thay cho việc xác định quy định hiện hành áp dụng cho hệ thống thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mục đích xử lý** với **cơ sở xử lý**, hiểu vì sao cần ghi cả hai cho từng hoạt động.
2. Nhận diện những thông tin bắt buộc về ngữ cảnh: chủ thể dữ liệu, loại dữ liệu, vai trò tổ chức, nguồn, bên nhận và các điều kiện pháp lý liên quan.
3. Xây dựng một **sổ đăng ký hoạt động xử lý** có liên kết giữa mục đích, căn cứ, lý do lựa chọn và bằng chứng.
4. Tránh dùng “đã có sự đồng ý” như một nhãn chung cho mọi xử lý; hiểu trách nhiệm quản lý sự đồng ý khi căn cứ này được sử dụng.
5. Xác định các sự kiện phải đánh giá lại khi thêm trường dữ liệu, mục đích mới, bên nhận mới hoặc thay đổi quyền, thời hạn lưu giữ.
6. Áp dụng cách ghi nhận vào tình huống nền tảng học tập có nhiều mục đích xử lý cùng dữ liệu người học.

## 2. Hai câu hỏi không thể thay thế cho nhau

### 2.1. Mục đích: “Xử lý dữ liệu để làm gì?”

**Mục đích xử lý** mô tả kết quả cụ thể tổ chức cần đạt được từ việc xử lý dữ liệu cá nhân.

Ví dụ tương đối cụ thể:

- Xác thực tài khoản để cho phép người học truy cập khóa đã đăng ký.
- Lưu vị trí đang học để người học tiếp tục bài học bị gián đoạn.
- Gửi thông báo xác nhận khi khóa học được hoàn thành.
- Giải quyết phiếu yêu cầu hỗ trợ kỹ thuật do người học tạo.
- Phát hiện hành vi đăng nhập bất thường để bảo vệ tài khoản.

Các câu như “nâng cao trải nghiệm”, “phát triển kinh doanh” hoặc “tối ưu dữ liệu” thường quá rộng để đánh giá sự cần thiết của từng trường hoặc giới hạn cách dùng. Một mục đích đủ rõ giúp trả lời: **đầu ra là gì, cho ai, từ loại dữ liệu nào và trong ngữ cảnh nào?**

### 2.2. Cơ sở xử lý: “Dựa vào căn cứ nào để thực hiện?”

**Cơ sở xử lý** là căn cứ được pháp luật áp dụng cho phép hoặc công nhận đối với một hoạt động xử lý cụ thể, với những điều kiện cần đáp ứng. Cơ sở không được xác định chỉ vì hoạt động có ích, vì hệ thống đã thu được dữ liệu, hoặc vì nhân viên có quyền truy cập dữ liệu.

Ví dụ, một hệ thống có thể được phép xử lý một số thông tin để thực hiện dịch vụ người dùng yêu cầu theo căn cứ phù hợp trong một khung pháp lý, nhưng hoạt động tiếp thị ngoài phạm vi dịch vụ cần được **đánh giá riêng**. Không tự suy ra “đã có tài khoản thì mọi hoạt động tiếp thị đều được phép”.

### 2.3. Bảng phân biệt

| Thành phần | Mục đích xử lý | Cơ sở xử lý |
| --- | --- | --- |
| Câu hỏi | Vì sao và để đạt kết quả gì? | Dựa vào căn cứ nào, với điều kiện gì? |
| Ví dụ cách mô tả | “Lưu trạng thái hoàn thành để người học xem chứng nhận.” | “Căn cứ đã được xác định, có phân tích điều kiện theo luật áp dụng.” |
| Đầu vào để đánh giá | Nhu cầu nghiệp vụ, phạm vi, dữ liệu tối thiểu, tác động. | Quy định, vai trò, loại dữ liệu, hoàn cảnh, lựa chọn của cá nhân và điều kiện của căn cứ. |
| Bằng chứng | Tài liệu yêu cầu, luồng dữ liệu, mô tả chức năng. | Nhận xét pháp lý, kết quả đánh giá, hồ sơ thông báo/sự đồng ý khi áp dụng. |
| Khi phải xem lại | Thay kết quả, cách dùng, bên nhận, mức chi tiết hoặc đối tượng. | Khi mục đích/ngữ cảnh/căn cứ hoặc điều kiện áp dụng thay đổi. |

**Nguyên tắc:** Chỉ ghi “mục đích: quản lý học tập” mà thiếu căn cứ là chưa đủ. Chỉ ghi “căn cứ: sự đồng ý” mà không nêu rõ đồng ý cho **hoạt động nào** cũng chưa đủ.

## 3. Không có một căn cứ pháp lý chung cho mọi hệ thống

### 3.1. Các nhóm căn cứ thường được nhắc tới

Một số khung pháp lý, chẳng hạn **GDPR của Liên minh châu Âu**, quy định các nhóm cơ sở xử lý dữ liệu cá nhân như sự đồng ý, sự cần thiết để thực hiện hợp đồng, tuân thủ nghĩa vụ pháp lý, bảo vệ lợi ích sống còn, thực hiện nhiệm vụ vì lợi ích công hoặc quyền hạn công, và lợi ích hợp pháp khi đáp ứng các điều kiện liên quan.

Danh sách này **không phải danh sách tự động áp dụng tại Việt Nam hoặc mọi quốc gia**. Một hệ thống chịu nhiều khung pháp lý có thể phải lập phân tích khác nhau cho cùng một luồng dữ liệu. Có quy định riêng cho dữ liệu nhạy cảm, trẻ em, dữ liệu lao động, dịch vụ cụ thể, việc chuyển dữ liệu hoặc một hoạt động xử lý đặc thù.

Để học cách ghi nhận, có thể phân biệt các **loại tình huống thường cần xác minh**:

| Tình huống | Câu hỏi cần phân tích, không phải kết luận mặc định |
| --- | --- |
| Cá nhân tự lựa chọn cho một mục đích | Sự đồng ý có phải căn cứ phù hợp không? Điều kiện tự nguyện, cụ thể, được thông tin và rút lại được áp dụng thế nào? |
| Cung cấp dịch vụ theo yêu cầu/hợp đồng | Dữ liệu cụ thể có thật sự cần thiết để thực hiện phần dịch vụ hoặc nghĩa vụ tương ứng không? |
| Thực hiện nghĩa vụ theo luật | Quy định nào đặt ra nghĩa vụ, chủ thể nào phải thực hiện, cần giữ những loại dữ liệu nào? |
| Bảo vệ tính mạng/lợi ích sống còn | Hoàn cảnh nào thỏa điều kiện chặt chẽ của căn cứ này theo luật áp dụng? |
| Thực hiện nhiệm vụ công | Tổ chức có đúng vai trò và thẩm quyền theo luật không? |
| Bảo vệ lợi ích hợp pháp | Khung pháp lý có cho phép áp dụng không? Đã đánh giá sự cần thiết, lợi ích của bên liên quan và quyền cá nhân chưa? |

**Không chọn căn cứ theo mức độ thuận tiện cho sản phẩm.** Căn cứ phải phù hợp hoạt động và điều kiện thực tế; nếu chưa rõ, ghi trạng thái **chưa xác định**, chuyển đầu mối chuyên trách và chưa triển khai hoạt động cần căn cứ đó.

### 3.2. Không phải sự đồng ý lúc nào cũng đúng

Một ứng dụng không nên thiết kế hộp kiểm cho mọi thao tác chỉ để “có sự đồng ý”. Trong một số bối cảnh, xử lý thật sự cần thiết để cung cấp dịch vụ hoặc thực hiện nghĩa vụ có thể có căn cứ khác theo luật áp dụng. Nếu tổ chức dựa vào sự đồng ý, họ còn phải đáp ứng các yêu cầu của căn cứ này, trong đó có việc làm rõ phạm vi và xử lý rút lại khi pháp luật yêu cầu.

Ngược lại, không thể viện dẫn một căn cứ khác chỉ để bỏ qua sự từ chối hoặc rút lại sự đồng ý của cá nhân. Khi đánh giá thay đổi căn cứ, cần kiểm tra **tính hợp lệ thực chất**, nghĩa vụ thông báo, kỳ vọng và quyền của người có dữ liệu; không sửa nhãn trong database để hợp thức hóa hoạt động đã diễn ra.

### 3.3. Dữ liệu có mức độ nhạy cảm cao có thể có điều kiện bổ sung

Một căn cứ xử lý dữ liệu cá nhân ở mức chung chưa chắc đáp ứng mọi điều kiện đối với dữ liệu sức khỏe, sinh trắc học hoặc nhóm dữ liệu mà pháp luật áp dụng bảo vệ tăng cường. Tương tự, dữ liệu trẻ em, người phụ thuộc, dữ liệu quan hệ lao động hoặc dữ liệu từ người thứ ba có thể cần những phân tích riêng.

Vì vậy, bản ghi về căn cứ nên có trường **“điều kiện bổ sung/ngoại lệ cần xét”** và đường dẫn đến bằng chứng, thay vì một nhãn đơn lẻ mang ý nghĩa “đã xong mọi nghĩa vụ”.

## 4. Đơn vị ghi nhận: từng hoạt động xử lý gắn với mục đích

Một tài khoản người học có thể có nhiều mục đích xử lý:

| Hoạt động xử lý | Mục đích cụ thể | Vì sao cần một bản ghi riêng? |
| --- | --- | --- |
| Tạo/đăng nhập tài khoản | Cấp quyền vào dịch vụ và xác thực người dùng. | Bản chất xử lý khác tiếp thị. |
| Lưu tiến độ | Tiếp tục bài học dở và ghi nhận trạng thái. | Trường và thời hạn có thể khác hồ sơ tài khoản. |
| Gửi thông báo hệ thống | Thông tin giao dịch hoặc trạng thái khóa học. | Cần tách thông báo thiết yếu với nội dung quảng bá. |
| Gợi ý bài học | Cá nhân hóa gợi ý nội dung. | Có thể tạo hồ sơ hành vi hoặc dữ liệu suy luận mới. |
| Gửi bản tin tiếp thị | Giới thiệu khóa học mới hoặc chương trình khác. | Mục đích, cách lựa chọn và bên nhận có thể khác. |
| Theo dõi đăng nhập bất thường | Phát hiện rủi ro tài khoản. | Có thể cần tín hiệu kỹ thuật, quyền và thời hạn riêng. |
| Báo cáo cho quản lý | Tổng hợp hiệu quả đào tạo ở mức phù hợp. | Dễ thay đổi người nhận và tác động đến nhân viên. |

Không nhất thiết tạo một bản ghi cho **mỗi câu lệnh SQL** hay **mỗi endpoint** nếu chúng cùng phục vụ một hoạt động có mục đích, ngữ cảnh và điều kiện thống nhất. Nhưng không nên gộp các mục đích khác nhau thành một nhãn chung để tránh đánh giá.

### 4.1. Quan hệ nhiều-nhiều cần được làm rõ

- **Một trường dữ liệu** như email có thể được sử dụng cho nhiều mục đích.
- **Một mục đích** có thể cần nhiều hoạt động và nhiều trường dữ liệu.
- **Một hoạt động** có thể phải đáp ứng nhiều nghĩa vụ khác nhau.
- **Một hệ thống** có thể chịu nhiều khung pháp lý hoặc vai trò khác nhau tùy đối tượng và ngữ cảnh.

Do đó, nên tạo **mã hoạt động xử lý** và **mã mục đích** ổn định, sau đó gắn căn cứ đã được xem xét theo ngữ cảnh áp dụng. Mô hình không nên ép tất cả trường của một tài khoản dùng cùng một căn cứ xử lý.

## 5. Những trường cần ghi trong một sổ đăng ký

Một *purpose & lawful-basis register* là bảng hoặc cấu trúc hồ sơ cho phép người có trách nhiệm tìm lại lý do, quyết định và bằng chứng của hoạt động xử lý.

### 5.1. Cấu trúc tối thiểu đề xuất

| Nhóm | Trường đề xuất | Ý nghĩa |
| --- | --- | --- |
| Định danh | `activity_id`, `purpose_id`, phiên bản | Giữ tham chiếu ổn định khi tích hợp và thay đổi. |
| Chủ sở hữu | Nhóm nghiệp vụ, người phê duyệt, đầu mối quyền riêng tư | Ai định nghĩa mục đích và ai chịu trách nhiệm quyết định. |
| Mục đích | Mô tả, đầu ra, giới hạn ngoài phạm vi | Cho phép so sánh yêu cầu mới với phạm vi đã xét. |
| Chủ thể | Nhóm người có dữ liệu, nguồn thu trực tiếp/gián tiếp | Biết ai bị ảnh hưởng, kể cả người không có tài khoản. |
| Dữ liệu | Loại dữ liệu, sự cần thiết, mức nhạy cảm | Cơ sở tối thiểu hóa và xác định điều kiện bổ sung. |
| Phạm vi pháp lý | Quốc gia/khung áp dụng, vai trò thực tế các bên | Tránh dùng một nhãn căn cứ cho mọi nơi. |
| Cơ sở xử lý | Loại căn cứ, quy định tham chiếu, lý do chọn | Giải thích căn cứ theo hoạt động cụ thể. |
| Điều kiện | Điều kiện cụ thể, đánh giá bổ sung | Ví dụ điều kiện của sự đồng ý hoặc các hạn chế riêng. |
| Bằng chứng | Mã hồ sơ, đường dẫn đến quyết định, ngày hiệu lực | Kiểm chứng nội dung đã được xem xét. |
| Minh bạch | Thông báo áp dụng và phiên bản | Đối chiếu điều tổ chức thực sự làm với điều đã thông tin. |
| Quyền chủ thể | Các quyền và cách đáp ứng phù hợp với hoạt động | Hỗ trợ tiếp nhận/yêu cầu hợp lệ. |
| Bên nhận | Nhóm nội bộ, đối tác, công cụ xử lý phụ | Theo dõi chia sẻ và trách nhiệm phối hợp. |
| Vòng đời | Quy tắc lưu giữ, xóa/ẩn danh, ngoại lệ | Tránh giữ không giới hạn hoặc bỏ sót bản sao. |
| Rủi ro | Kết quả sàng lọc, đánh giá tác động khi cần | Gắn biện pháp giảm thiểu với hoạt động. |
| Thay đổi | Ngày rà soát, điều kiện kích hoạt rà soát lại, lịch sử | Không dùng một quyết định cũ cho mục đích mới. |

**Không cần lưu bản sao dữ liệu cá nhân của người thật vào sổ đăng ký** để chứng minh việc đánh giá. Thường chỉ cần loại dữ liệu, nguồn, mã hồ sơ và tham chiếu đến hệ thống lưu bằng chứng được kiểm soát.

### 5.2. Mẫu YAML minh họa

~~~yaml
activity_id: learning-progress-v1
purpose_id: resume-learning
purpose_description: >-
  Lưu vị trí đang học để người học tiếp tục từ điểm đã dừng.
processing_role: to_be_determined_for_actual_service
jurisdiction_scope: confirm_applicable_requirements
data_subjects:
  - enrolled_learners
data_categories:
  - account_reference
  - lesson_id
  - progress_state
necessity_rationale:
  account_reference: link_progress_to_authenticated_learner
  lesson_id: identify_lesson
  progress_state: restore_position
lawful_basis:
  status: pending_contextual_legal_review
  candidate: not_assigned
  legal_reference: to_be_verified
  justification: to_be_documented
  conditions: []
  evidence_ref: null
transparency:
  notice_ref: pending
  notice_version: pending
recipients:
  - authorized_learning_platform_services
retention:
  rule_ref: to_be_defined
  deletion_path_ref: pending
rights_handling:
  procedure_ref: pending
privacy_risk:
  screening_ref: pending
owner: learning_product_owner
review:
  status: draft_not_approved
  triggers:
    - new_business_purpose
    - new_data_category
    - new_recipient
    - changed_retention
    - new_inference_or_automated_decision
~~~

Mẫu trên **chưa phải hồ sơ hợp lệ để triển khai** vì các trường pháp lý và quy trình đang để *pending*. Đây là chủ ý: không tự bịa một căn cứ hay trích dẫn điều luật khi chưa biết dịch vụ, chủ thể, vai trò và khung pháp luật áp dụng.

### 5.3. Mẫu JSON cho hệ thống quản trị

~~~json
{
  "activity_id": "course-announcement-v2",
  "purpose_id": "notify-course-completion",
  "purpose_description": "Gửi thông báo hoàn thành khóa đến tài khoản người học",
  "data_fields": ["account_reference", "delivery_address", "course_label"],
  "basis": {
    "status": "requires_review",
    "code": null,
    "legal_reference": null,
    "reason": null,
    "evidence_id": null
  },
  "notice": {
    "version": null,
    "reference": null
  },
  "retention_rule_id": null,
  "owner": "learning_product",
  "change_reason": "new_transactional_notification_flow"
}
~~~

Trong một hệ thống thật, có thể bổ sung *effective date*, người phê duyệt, trạng thái đã duyệt và giới hạn truy cập theo quyền. Không dùng giá trị `requires_review` để chạy hoạt động như thể đã có đủ căn cứ.

## 6. Ghi lý do lựa chọn, không chỉ ghi nhãn

Một trường `lawful_basis: consent` không đủ giải thích sự đồng ý liên quan đến điều gì, được đưa ra khi nào, bằng cách nào và có phù hợp với điều kiện áp dụng không. Tương tự, `lawful_basis: contract` không chứng minh rằng **mọi dữ liệu tổ chức muốn xử lý đều cần thiết** để cung cấp dịch vụ.

### 6.1. Năm ý cần có trong phần lập luận

1. **Hoạt động và mục đích:** xác định dữ liệu được dùng để tạo kết quả cụ thể nào.
2. **Ngữ cảnh và vai trò:** người có dữ liệu, mối quan hệ với tổ chức, nguồn thu và vai trò của các bên.
3. **Căn cứ dự kiến và điều kiện:** khung luật nào áp dụng, căn cứ nào phù hợp và tiêu chí nào cần đáp ứng.
4. **Sự cần thiết và giới hạn:** tại sao từng nhóm dữ liệu cần cho mục đích; phương án nào giảm dữ liệu hơn.
5. **Bằng chứng và quyết định:** tài liệu pháp lý, thông báo, đánh giá, người phê duyệt, thời điểm và điều kiện rà soát lại.

### 6.2. Mẫu lời giải thích chưa tốt và tốt hơn

**Chưa tốt:**

> Cơ sở: người dùng đã đồng ý điều khoản. Mục đích: cung cấp và cải thiện dịch vụ.

**Tốt hơn về mặt cấu trúc (chưa phải kết luận pháp lý):**

> Hoạt động: lưu tiến độ học của tài khoản đang đăng nhập. Mục đích: giúp người học tiếp tục vị trí đang dở. Dữ liệu dự kiến: mã tài khoản, mã bài và trạng thái. Căn cứ xử lý: cần được đánh giá theo khung pháp luật áp dụng; hồ sơ lựa chọn phải giải thích vì sao hoạt động đáp ứng điều kiện của căn cứ. Hoạt động tiếp thị hoặc đánh giá nhân sự nằm ngoài phạm vi mô tả này.

Cấu trúc thứ hai cho phép người đánh giá xác định câu hỏi pháp lý cụ thể, phát hiện dữ liệu thừa và ngăn việc dùng lại ngoài phạm vi.

## 7. Khi sử dụng sự đồng ý: phải ghi gì?

Nếu hoạt động dựa vào **sự đồng ý**, không nên chỉ lưu giá trị boolean `consent=true` ở cấp tài khoản rồi sử dụng cho mọi mục đích.

Tùy pháp luật áp dụng, hồ sơ sự đồng ý có thể cần thể hiện:

- **Chủ thể và phạm vi:** ai đưa ra lựa chọn, cho mục đích nào, dữ liệu hoặc loại xử lý nào.
- **Thông tin đã cung cấp:** nội dung thông báo và phiên bản điều khoản tại thời điểm lựa chọn.
- **Hành động thể hiện lựa chọn:** thao tác và điều kiện để xác định ý chí thực sự.
- **Thời điểm và nguồn:** ngày, kênh và hệ thống tiếp nhận lựa chọn.
- **Tính tự nguyện/khả năng lựa chọn:** bối cảnh có gây áp lực, gộp mục đích hay gây hiểu nhầm không.
- **Rút lại hoặc thay đổi:** cách tiếp nhận, thời điểm có hiệu lực và các hệ thống cần ngừng xử lý khi áp dụng.
- **Điều kiện đặc thù:** nhóm tuổi, đại diện hợp lệ hoặc điều kiện bổ sung theo luật áp dụng.

### 7.1. Ví dụ mô hình sự lựa chọn theo mục đích

~~~json
{
  "subject_reference": "DEMO-LEARNER-001",
  "purpose_id": "optional-course-marketing",
  "notice_version": "marketing-notice-v3",
  "choice": "opt_in",
  "recorded_at": "2026-11-30T09:00:00+07:00",
  "source": "account-preferences",
  "withdrawn_at": null
}
~~~

Đây chỉ là **bản ghi giả lập để học cấu trúc**. Trường `choice` hoặc dấu thời gian tự nó không chứng minh đã đáp ứng đủ điều kiện về sự đồng ý. Nếu người dùng rút lại theo quy trình áp dụng, cần cập nhật trạng thái, dừng các luồng tương ứng và phối hợp các bên nhận khi cần.

### 7.2. Hai lỗi đặc biệt nguy hiểm

**Gộp nhiều mục đích:** một lựa chọn “Tôi đồng ý nhận thông tin, phân tích hành vi và chia sẻ cho đối tác” có thể không đáp ứng yêu cầu cụ thể/tự nguyện trong bối cảnh áp dụng. Cần đánh giá khả năng phân tách các mục đích khác nhau.

**Âm thầm đổi căn cứ sau khi rút lại:** khi người dùng không muốn tiếp tục nhận tiếp thị, tổ chức không nên tự đổi nhãn sang “lợi ích hợp pháp” để tiếp tục cùng một hoạt động mà không có phân tích và điều kiện phù hợp. Một căn cứ phải được xác định dựa trên nội dung và hoàn cảnh thực tế, không phải để vô hiệu hóa lựa chọn của cá nhân.

## 8. Khi không dựa vào sự đồng ý: vẫn cần bằng chứng

Bản ghi xử lý nên nêu **căn cứ được xác định**, lý do đáp ứng điều kiện và nguồn chứng minh phù hợp với trường hợp cụ thể.

| Tình huống cần xác minh | Ví dụ bằng chứng hoặc câu hỏi |
| --- | --- |
| Thực hiện hợp đồng/dịch vụ | Hợp đồng hoặc mô tả dịch vụ nào? Vì sao trường dữ liệu là cần thiết để thực hiện phần nghĩa vụ đó? |
| Nghĩa vụ pháp lý | Quy định cụ thể nào yêu cầu xử lý? Ai là chủ thể có nghĩa vụ? Phạm vi và thời hạn thế nào? |
| Bảo vệ lợi ích sống còn | Sự kiện và điều kiện đặc biệt nào khiến căn cứ này có thể áp dụng? |
| Thực hiện nhiệm vụ công | Quy định giao nhiệm vụ hoặc quyền hạn nào? Cơ quan/tổ chức có vai trò phù hợp không? |
| Lợi ích hợp pháp nơi được phép | Lợi ích cụ thể nào, xử lý có cần thiết không, tác động tới cá nhân được cân nhắc như thế nào? |
| Cơ sở/ngoại lệ theo quy định khác | Điều khoản, phạm vi áp dụng và điều kiện bảo vệ bổ sung là gì? |

Một nhãn “nghĩa vụ pháp lý” mà không chỉ ra nghĩa vụ nào là chưa đủ để phục vụ kiểm tra. Một nhãn “lợi ích hợp pháp” nếu pháp luật áp dụng không công nhận hoặc điều kiện không thỏa cũng không thể tạo ra quyền xử lý.

**Không suy diễn từ việc cơ sở dữ liệu đang tồn tại.** “Đã có bảng đó” là thông tin kỹ thuật, không phải căn cứ pháp lý.

## 9. Liên kết mục đích, căn cứ và dòng chảy dữ liệu

Ghi căn cứ trong bảng quản trị nhưng để pipeline thực tế không chịu ràng buộc sẽ tạo khoảng cách giữa chính sách và vận hành.

~~~mermaid
flowchart TD
    A["Yêu cầu tính năng hoặc hoạt động xử lý"] --> B["Định nghĩa mục đích cụ thể"]
    B --> C["Xác định chủ thể, nguồn và dữ liệu tối thiểu"]
    C --> D["Đánh giá căn cứ theo khung pháp lý áp dụng"]
    D --> E{"Đã đáp ứng điều kiện cần thiết?"}
    E -- "Chưa / chưa rõ" --> F["Điều chỉnh hoặc chưa triển khai; chuyển đánh giá"]
    E -- "Có" --> G["Ghi mục đích + căn cứ + bằng chứng + người duyệt"]
    G --> H["Đối chiếu thông báo, quyền, bên nhận và lưu giữ"]
    H --> I["Thực thi trên API, pipeline và phân quyền"]
    I --> J["Giám sát mục đích thực tế và thay đổi"]
    J --> K{"Đổi dữ liệu, mục đích, bên nhận, thời hạn?"}
    K -- "Có" --> B
    K -- "Không" --> J
~~~

Sơ đồ thể hiện chu trình quản trị. Các bước pháp lý cụ thể và thẩm quyền phê duyệt phải tuân thủ quy định, chính sách thực tế. **Một mục đích chỉ được “duyệt” trên giấy không thay thế việc kiểm tra request, log, kho lưu và tích hợp thực tế.**

### 9.1. Liên kết với danh mục dữ liệu

Có thể tổ chức thông tin thành ba phần:

- **Purpose registry:** danh mục mục đích, chủ sở hữu, phạm vi và căn cứ đã đánh giá.
- **Data inventory/map:** bảng, trường, log, tệp, luồng chuyển, bên nhận và thời hạn.
- **Evidence references:** thông báo, tài liệu đánh giá, kết quả phê duyệt, thông tin về lựa chọn và hồ sơ đánh giá tác động.

Các phần có thể nằm trong một công cụ hoặc nhiều hệ thống, miễn là có **mã tham chiếu ổn định** và người chịu trách nhiệm duy trì. Tránh tạo các bản sao nhạy cảm trong hồ sơ quản trị nếu chỉ cần tham chiếu.

### 9.2. Liên kết với ứng dụng và API

Ví dụ, endpoint cập nhật tiến độ chỉ nhận trường cần thiết; middleware xác định tài khoản từ phiên đã xác thực; quy tắc quyền kiểm tra người dùng có thể thay đổi tiến độ nào. Bản đồ dữ liệu liên kết endpoint đến hoạt động `learning-progress-v1`. Nếu đội sản phẩm muốn đưa sự kiện chi tiết sang công cụ phân tích, đó là thay đổi cần đối chiếu mục đích và căn cứ **trước khi mở luồng**.

Mã mục đích giúp kiểm tra thiết kế, nhưng **không phải biện pháp bảo vệ tự động**: quyền thực tế, cấu hình pipeline và thông tin gửi ra ngoài phải được xác minh.

## 10. Thay đổi mục đích: không sửa nhãn để hợp thức hóa việc dùng lại

Một sản phẩm thường trải qua nhiều thay đổi: thêm báo cáo, AI, tích hợp đối tác hoặc chức năng xuất dữ liệu. Khi mục đích, phạm vi hoặc điều kiện thay đổi đáng kể, cần tạo đánh giá mới hoặc phiên bản mới thay vì sửa lịch sử để làm như hoạt động mới luôn nằm trong căn cứ ban đầu.

### 10.1. Sự kiện kích hoạt đánh giá lại

| Sự kiện | Câu hỏi cần xem |
| --- | --- |
| Thêm tính năng gợi ý | Đây có phải mục đích xử lý mới? Có dữ liệu suy luận mới không? |
| Dùng log an ninh để phân tích marketing | Mục đích ban đầu và mục đích mới liên quan thế nào? Căn cứ dùng tiếp có phù hợp không? |
| Gửi dữ liệu cho nhà cung cấp AI | Bên nhận là ai, có mục đích riêng hay sử dụng để huấn luyện không? |
| Xây báo cáo cho quản lý | Người nhận, mức chi tiết, tác động đến nhân viên có thay đổi không? |
| Tăng thời hạn lưu từ một đợt hỗ trợ sang vô thời hạn | Mục đích và điều kiện giữ dữ liệu mới là gì? |
| Thu dữ liệu nhạy cảm hoặc dữ liệu trẻ em | Có điều kiện bổ sung và nghĩa vụ đặc thù không? |
| Chuyển hoạt động sang quốc gia/đối tượng mới | Có thay đổi khung pháp lý, quyền và hạn chế chuyển dữ liệu không? |
| Thay đổi cách tiếp nhận/rút lại sự đồng ý | Hồ sơ chứng minh, các luồng xử lý và quyền chủ thể đã được cập nhật chưa? |

### 10.2. Phiếu so sánh trước và sau

~~~text
Mã hoạt động hiện tại:
Mục đích hiện tại:
Cơ sở xử lý và điều kiện đã ghi:
Dữ liệu, chủ thể và người nhận hiện tại:

Đề xuất thay đổi:
Mục đích mới hoặc mở rộng:
Trường dữ liệu và dữ liệu suy luận phát sinh:
Người nhận, nơi xử lý và thời hạn mới:
Tác động đối với cá nhân:
Phương án ít dữ liệu hơn:
Căn cứ/điều kiện phải đánh giá lại:
Thông báo và quyền cần xem xét:
Kết quả sàng lọc đánh giá tác động:
Người chịu trách nhiệm và người phê duyệt:
Kết quả: sửa thiết kế / chưa triển khai / cho phép theo điều kiện
Thời điểm rà soát tiếp theo:
~~~

Việc có phiếu đầy đủ **không tự tạo ra căn cứ hợp lệ**. Hồ sơ phải dẫn tới quyết định có thực chất, có giới hạn và có cách kiểm chứng sau khi triển khai.

## 11. Minh bạch và quyền của chủ thể dựa trên hồ sơ mục đích

Khi tổ chức biết từng mục đích, họ có thể giải thích rõ hơn cho người có dữ liệu:

- Thông tin nào được sử dụng, để làm việc gì và theo căn cứ/điều kiện phù hợp nào.
- Ai xử lý, bên nhận nào tham gia và dữ liệu được giữ bao lâu hoặc theo tiêu chí nào.
- Có lựa chọn nào áp dụng, cách liên hệ và các quyền được thực hiện trong hoàn cảnh nào.
- Nếu mục đích thay đổi, điều gì cần được thông báo hoặc đánh giá bổ sung.

**Không nên coi một thông báo dài, chung chung là bằng chứng đủ cho mọi hoạt động**. Hồ sơ phải đối chiếu được mục đích ghi trong sản phẩm với thông tin thực tế cá nhân nhận được.

### 11.1. Yêu cầu rút lại sự đồng ý

Khi hoạt động thực sự dựa trên sự đồng ý và người có dữ liệu rút lại theo quy định áp dụng, tổ chức cần xác định **những luồng nào đang dùng căn cứ đó**. Nếu có một mục đích tách biệt và căn cứ hợp lệ khác, cần phân tích rạch ròi để không tùy tiện dừng hoặc tiếp tục sai phạm vi.

Ví dụ, việc dừng nhận bản tin marketing không nhất thiết đồng nghĩa phải xóa toàn bộ bản ghi cần thiết cho một giao dịch hoặc nghĩa vụ giữ lại hợp pháp. Ngược lại, không thể tiếp tục gửi marketing chỉ vì email vẫn nằm trong hồ sơ tài khoản phục vụ dịch vụ.

### 11.2. Yêu cầu truy cập, sửa hoặc xóa

Sổ mục đích giúp định vị:

1. Loại dữ liệu nào đang có và ở những hệ thống nào.
2. Hoạt động xử lý nào sử dụng dữ liệu đó và dựa vào căn cứ đã xác định nào.
3. Dữ liệu đã chuyển cho bên nhận nào.
4. Phần nào có thể phải chỉnh sửa, xóa, hạn chế hoặc giữ lại theo điều kiện/ngoại lệ áp dụng.
5. Ai chịu trách nhiệm phối hợp và phản hồi đúng thời hạn.

Phải cân nhắc quyền, ngoại lệ, danh tính người yêu cầu và quyền riêng tư của người khác. Không tự động trả toàn bộ tệp có dữ liệu nhiều người khi một cá nhân yêu cầu truy cập.

## 12. Bên nhận và nhà cung cấp: ghi cơ sở theo đúng vai trò

Một nhà cung cấp hạ tầng có thể xử lý dữ liệu theo chỉ dẫn; một đối tác khác có thể tự xác định mục đích xử lý riêng. **Vai trò thực tế** ảnh hưởng tới trách nhiệm, thỏa thuận và yêu cầu áp dụng, chứ không chỉ tên gọi trong hợp đồng.

Trước khi chuyển dữ liệu, cần hỏi:

1. Hoạt động chia sẻ phục vụ mục đích đã ghi hay mục đích mới?
2. Bên nhận thực hiện phần xử lý nào, và có sử dụng dữ liệu vì mục đích riêng không?
3. Cơ sở xử lý và điều kiện chia sẻ theo luật áp dụng đã được xác định chưa?
4. Có thể gửi ít dữ liệu hơn hoặc chỉ gửi báo cáo tổng hợp đã kiểm tra rủi ro nhận diện không?
5. Dữ liệu đi đến đâu, ai có quyền truy cập, có nhà cung cấp phụ không?
6. Cách phối hợp yêu cầu chủ thể, lưu giữ, xóa và kết thúc hợp tác là gì?

**Hợp đồng với nhà cung cấp không tự làm mọi mục đích sử dụng dữ liệu trở nên hợp pháp.** Cần đối chiếu giữa mục đích, căn cứ, điều kiện chia sẻ và luồng dữ liệu thực tế.

## 13. Thời hạn lưu giữ gắn với mục đích và căn cứ

Một bản ghi về căn cứ không nên tách khỏi quyết định **giữ dữ liệu đến khi nào**. Hai mục đích dùng cùng email có thể có thời hạn và cách xử lý hết hạn khác nhau, tùy nhu cầu và quy định.

| Mục đích minh họa | Câu hỏi lưu giữ |
| --- | --- |
| Xác thực tài khoản | Giữ thông tin nào trong khi dịch vụ còn hiệu lực và sau khi đóng tài khoản? |
| Hoàn thành khóa học | Có nghĩa vụ lưu chứng cứ hoàn thành hoặc thời hạn theo chính sách đã duyệt không? |
| Gửi thông báo marketing tùy chọn | Khi người dùng thay đổi lựa chọn, các danh sách gửi và bên nhận được cập nhật ra sao? |
| An ninh và điều tra sự cố | Thời hạn cần cho phát hiện/điều tra và nghĩa vụ áp dụng là gì? |
| Báo cáo học tập tổng hợp | Có còn cần giữ bản ghi nhận diện cấp cá nhân sau khi tạo báo cáo không? |

Không xác lập một số ngày lưu giữ mặc định cho mọi tình huống. Cần ghi **quy tắc, sự kiện bắt đầu, ngoại lệ, người quyết định và cơ chế xóa/ẩn danh**.

Quá trình xóa có thể phải xét database, cache, nhật ký, bản sao lưu, kho phân tích, tệp xuất và nhà cung cấp. Trường hợp nghĩa vụ giữ lại còn hiệu lực, tổ chức cần ghi lý do và kiểm soát sử dụng trong phạm vi cho phép; không xóa bằng mọi giá hoặc giữ vô hạn chỉ vì dữ liệu có thể hữu ích về sau.

## 14. Đánh giá tác động quyền riêng tư khi rủi ro tăng

Ghi mục đích và căn cứ là điều kiện quan trọng để thực hiện *Privacy Impact Assessment* khi cần, nhưng **không thay thế đánh giá tác động**.

Một số tín hiệu cần sàng lọc:

- Theo dõi hành vi ở quy mô lớn hoặc kết hợp dữ liệu từ nhiều bối cảnh.
- Dữ liệu nhạy cảm, trẻ em hoặc người có vị thế dễ bị tổn thương.
- Chấm điểm, phân loại hoặc ra quyết định ảnh hưởng đáng kể đến cá nhân.
- Thay đổi mục đích ngoài kỳ vọng hợp lý của người có dữ liệu.
- Chia sẻ rộng, chuyển dữ liệu sang môi trường hoặc bên nhận mới.
- Kéo dài thời hạn hoặc tăng độ chi tiết tạo khả năng tái nhận diện.
- Khó cung cấp minh bạch, khó thực hiện quyền hoặc khó ngừng xử lý.

Đánh giá nên xem **sự cần thiết, tính tương xứng, rủi ro đối với cá nhân, biện pháp giảm thiểu và rủi ro còn lại**. Việc bắt buộc đánh giá, hình thức và người phê duyệt phải được xác định theo quy định/chính sách áp dụng.

## 15. Case study: ghi cơ sở xử lý cho nền tảng học tập

### 15.1. Bối cảnh

Một tổ chức vận hành nền tảng khóa học cho nhân viên và khách hàng. Sản phẩm có đăng nhập, lưu tiến độ, gửi xác nhận hoàn thành, gửi bản tin khóa học, báo cáo theo phòng ban và phát hiện truy cập bất thường.

Nhóm sản phẩm đề xuất lưu một trường duy nhất ở bảng người dùng:

~~~json
{
  "user_id": "DEMO-481",
  "agreed_to_terms": true,
  "processing_allowed": true
}
~~~

**Vấn đề:** hai giá trị boolean không nói được mục đích nào đang xử lý, quyền nào có thể thực hiện, căn cứ áp dụng trong quan hệ lao động hay quan hệ khách hàng, hoặc một mục đích đã được thông báo hay chưa.

### 15.2. Tách thành từng hoạt động để đánh giá

| Hoạt động | Mục đích cụ thể | Dữ liệu ứng viên | Vấn đề căn cứ/điều kiện phải làm rõ |
| --- | --- | --- | --- |
| Đăng nhập | Xác thực và cấp quyền truy cập. | Mã tài khoản, dữ liệu xác thực cần thiết. | Vai trò dịch vụ, căn cứ phù hợp, nghĩa vụ bảo vệ và lưu giữ. |
| Tiếp tục học | Lưu vị trí hoặc trạng thái học. | Mã tài khoản, mã bài, tiến độ. | Quan hệ với dịch vụ được cung cấp, sự cần thiết, thông báo. |
| Thông báo hoàn thành | Thông báo một sự kiện giao dịch học tập. | Địa chỉ nhận, mã khóa, trạng thái. | Phân biệt thông báo nghiệp vụ với marketing; điều kiện tương ứng. |
| Bản tin khóa học mới | Gửi nội dung quảng bá tùy chọn. | Địa chỉ nhận, lựa chọn liên quan. | Căn cứ và quản lý lựa chọn, khả năng từ chối/rút lại khi áp dụng. |
| Báo cáo phòng ban | Đánh giá tiến độ đào tạo ở mức cần thiết. | Nhóm, tỷ lệ hoàn thành; có thể không cần dữ liệu cấp cá nhân. | Người nhận, độ chi tiết, quan hệ lao động, nguy cơ nhóm nhỏ. |
| An ninh tài khoản | Phát hiện đăng nhập bất thường. | Thời điểm, tín hiệu kỹ thuật phù hợp. | Mục đích an ninh riêng, sự cần thiết, bảo vệ log và thời hạn. |

**Không điền một căn cứ cụ thể vào bảng** chỉ vì tên hoạt động nghe quen thuộc. Căn cứ phải được xác định sau khi biết khung luật, chủ thể, vai trò, điều kiện của dịch vụ, thiết kế và việc xử lý thực tế.

### 15.3. Lập hồ sơ cho hai hoạt động

**Hoạt động A — Tiếp tục bài học**

- Mục đích: người học quay lại vị trí đã dừng.
- Dữ liệu đề xuất: mã tài khoản, mã bài, vị trí hoặc trạng thái.
- Ngoài phạm vi: dùng để lập điểm đánh giá năng suất cá nhân nếu chưa có đánh giá riêng.
- Căn cứ: được người phụ trách xác định và ghi lý do theo quy định áp dụng.
- Thông báo: mô tả lưu tiến độ và các thông tin cần thiết khác.
- Thời hạn: theo quy tắc được duyệt cho mục đích học.
- Thay đổi kích hoạt rà soát: thêm theo dõi từng lần nhấp chuột, gợi ý AI hoặc người nhận khác.

**Hoạt động B — Bản tin quảng bá**

- Mục đích: giới thiệu khóa mới, khác thông báo xác nhận hoàn thành.
- Dữ liệu ứng viên: địa chỉ nhận và lựa chọn liên quan; không cần toàn bộ lịch sử học nếu nội dung không cá nhân hóa.
- Căn cứ: đánh giá riêng; nếu dùng sự đồng ý thì áp dụng các điều kiện chứng minh và quản lý lựa chọn theo luật.
- Quy trình: người dùng có kênh thay đổi lựa chọn; các danh sách gửi và nhà cung cấp phải nhận trạng thái phù hợp.
- Thời hạn: gắn với mục đích và yêu cầu xử lý khi lựa chọn thay đổi.
- Ngoài phạm vi: bán danh sách email hoặc dùng cho mục đích đối tác khác chưa được đánh giá.

### 15.4. Tình huống thay đổi: từ tỷ lệ phòng ban sang xếp hạng nhân viên

Nhóm nhân sự đang nhận báo cáo **tỷ lệ hoàn thành theo phòng ban**. Sau đó họ yêu cầu **bảng xếp hạng từng nhân viên theo thời điểm đăng nhập và thời gian xem video**.

Cần xem lại toàn bộ mối liên kết: mục đích, dữ liệu, người bị ảnh hưởng, mức chi tiết, căn cứ, nghĩa vụ minh bạch, tác động việc làm, người nhận, thời hạn và đánh giá tác động khi cần. Không thể coi hoạt động mới là “vẫn mục đích đào tạo” mà bỏ qua thay đổi đáng kể.

Một phương án ít dữ liệu hơn có thể là báo cáo tỷ lệ hoàn thành ở mức nhóm phù hợp, tránh dữ liệu chi tiết hoặc nhóm nhỏ có thể tiết lộ cá nhân. Nhưng **ngay cả báo cáo tổng hợp** cũng phải được đánh giá khả năng nhận diện, mục đích và điều kiện chia sẻ.

### 15.5. Bản đồ quan hệ hồ sơ

~~~mermaid
flowchart LR
    U["Dữ liệu người học: email, ID, tiến độ"] --> P1["Mục đích: xác thực"]
    U --> P2["Mục đích: tiếp tục bài"]
    U --> P3["Mục đích: bản tin marketing"]
    U --> P4["Mục đích: báo cáo"]
    P1 --> B1["Hồ sơ căn cứ + điều kiện 1"]
    P2 --> B2["Hồ sơ căn cứ + điều kiện 2"]
    P3 --> B3["Hồ sơ căn cứ + điều kiện 3"]
    P4 --> B4["Hồ sơ căn cứ + điều kiện 4"]
    B1 --> E["Thông báo, bằng chứng, quyền, hạn lưu"]
    B2 --> E
    B3 --> E
    B4 --> E
~~~

Sơ đồ chỉ mô tả cách tách hồ sơ. Một dữ liệu có thể được xử lý cho nhiều mục đích, nhưng các hoạt động đó phải có phân tích và ranh giới phù hợp; **không tự sao chép cùng một nhãn căn cứ** cho mọi mũi tên.

## 16. Tổ chức trách nhiệm và quy trình phê duyệt

| Nhóm vai trò | Trách nhiệm điển hình | Bằng chứng để kiểm tra |
| --- | --- | --- |
| Chủ sản phẩm/nghiệp vụ | Mô tả mục đích, đầu ra, dữ liệu cần thiết và lý do thay đổi. | Yêu cầu nghiệp vụ, mô tả mục đích, quyết định phạm vi. |
| Phụ trách quyền riêng tư/pháp lý | Đánh giá căn cứ, điều kiện, thông báo, quyền và vấn đề luật áp dụng. | Hồ sơ nhận xét, kết quả đánh giá, điều kiện phê duyệt. |
| Kỹ sư phần mềm/dữ liệu | Kết nối activity ID với API, schema, pipeline, quyền và vòng đời. | Bản đồ luồng, cấu hình, kiểm tra request, log và lưu giữ. |
| Bảo mật | Kiểm soát truy cập, bảo vệ bí mật, phân quyền và sự cố. | Kết quả rà soát quyền, biện pháp bảo vệ và hồ sơ sự cố. |
| Nhóm vận hành/chăm sóc | Thực hiện thông báo, lựa chọn và yêu cầu của chủ thể khi áp dụng. | Quy trình, ticket và kết quả xử lý. |
| Quản lý nhà cung cấp | Rà soát bên nhận, vai trò, mục đích và điều kiện chuyển dữ liệu. | Hợp đồng, danh mục bên nhận, xác nhận kết thúc xử lý. |
| Người có thẩm quyền phê duyệt | Quyết định theo phân cấp tổ chức sau khi điều kiện được đánh giá. | Phiên bản, ngày phê duyệt, giới hạn và điều kiện rà soát lại. |

**Không giao toàn bộ công việc cho một người điền biểu mẫu.** Chủ nghiệp vụ cần nêu mục đích thực, kỹ thuật cần xác nhận luồng dữ liệu thật, còn chuyên trách cần đánh giá điều kiện căn cứ. Phân công cụ thể phụ thuộc cấu trúc từng tổ chức.

### 16.1. Trạng thái quản trị nên có ý nghĩa thực

Có thể dùng một chu trình:

- **Draft:** mô tả mục đích đang được soạn.
- **Under review:** đang đánh giá căn cứ và các điều kiện.
- **Approved with conditions:** đã hoàn thành quy trình tương ứng, kèm điều kiện phải thực thi.
- **Active:** hoạt động đang xử lý trong phạm vi đã được xác định.
- **Suspended:** hoạt động bị tạm ngừng khi chưa đáp ứng điều kiện hoặc có vấn đề phải khắc phục.
- **Retired:** mục đích không còn hoạt động; xử lý dữ liệu còn lưu theo nghĩa vụ và quy tắc hết hạn.

Trạng thái là ví dụ quản trị, **không có giá trị pháp lý tự thân**. Không chuyển từ Draft sang Active chỉ vì một tài khoản quản trị đã nhập chữ “consent”.

## 17. Điểm kiểm tra trong vòng đời phát triển sản phẩm

### 17.1. Trước khi xây tính năng

- Mục đích có đủ cụ thể để kiểm chứng không?
- Căn cứ và điều kiện theo luật áp dụng đã được đánh giá chưa?
- Những trường dữ liệu nào thực sự cần, có phương án ít dữ liệu hơn không?
- Người được nhắc đến nhưng không trực tiếp dùng dịch vụ có bị ảnh hưởng không?
- Có cần thông báo, lựa chọn hoặc đánh giá tác động trước khi xử lý không?

### 17.2. Trước khi phát hành

- Hồ sơ mục đích và căn cứ có trạng thái được phép triển khai theo quy trình không?
- API và SDK thực sự thu những trường nào, so với danh mục?
- Log, cache, queue, kho phân tích có tạo bản sao hoặc mục đích phụ không?
- Bên nhận, nhà cung cấp và nơi xử lý có khớp hồ sơ không?
- Quyền, minh bạch, lưu giữ và xóa đã được triển khai chưa?

### 17.3. Khi vận hành và thay đổi

- Tính năng, event hoặc báo cáo nào mới xuất hiện?
- Có sử dụng dữ liệu nguồn để huấn luyện AI hoặc suy luận về con người không?
- Người dùng thay đổi lựa chọn hoặc thực hiện quyền thì những luồng nào phải cập nhật?
- Có mở rộng sang quốc gia, đối tượng người dùng hoặc nhóm dữ liệu khác không?
- Có bản ghi cũ được dùng tiếp dù mục đích đã kết thúc không?

### 17.4. Khi kết thúc xử lý

- Căn cứ hoặc mục đích còn hiệu lực không?
- Dữ liệu nào vẫn cần giữ do nghĩa vụ hoặc ngoại lệ hợp lệ?
- Các hệ thống chính, bản sao, log, môi trường test và nhà cung cấp được xử lý ra sao?
- Có bằng chứng hoàn tất và ngày đóng hoạt động không?

## 18. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| “Có tên trong database là đủ căn cứ để xử lý.” | Sự tồn tại của dữ liệu không chứng minh tính hợp pháp của mục đích mới. | Xác định riêng từng hoạt động, mục đích, căn cứ và điều kiện. |
| “Một checkbox chung bao trùm mọi mục đích.” | Khó chứng minh phạm vi và điều kiện lựa chọn. | Đánh giá tách mục đích và hồ sơ lựa chọn phù hợp. |
| “Cứ dùng sự đồng ý vì dễ giải thích.” | Có thể không phù hợp hoàn cảnh hoặc không bảo đảm các điều kiện áp dụng. | Xác định căn cứ thật theo bối cảnh và luật hiện hành. |
| “Nếu rút lại thì đổi nhãn căn cứ để tiếp tục.” | Việc đổi nhãn không tạo ra cơ sở hợp lệ. | Đánh giá căn cứ trước xử lý; xử lý rút lại đúng phạm vi và nghĩa vụ. |
| “Chỉ cần ghi mục đích, không cần bằng chứng.” | Không thể chứng minh các điều kiện đã được xét. | Lưu lập luận, tham chiếu, người chịu trách nhiệm và phiên bản. |
| “Một tài khoản chỉ có một cơ sở xử lý.” | Các hoạt động khác nhau có thể có mục đích và điều kiện khác nhau. | Liên kết căn cứ với activity/purpose ID, không chỉ user ID. |
| “Căn cứ hợp lệ nghĩa là được thu mọi thông tin.” | Tính cần thiết, giảm thu, minh bạch, an ninh và các nghĩa vụ vẫn tồn tại. | Gắn đánh giá dữ liệu tối thiểu và vòng đời với hồ sơ. |
| “Đối tác ký hợp đồng là có thể dùng dữ liệu tùy ý.” | Mục đích, vai trò, căn cứ và điều kiện bên nhận vẫn phải được xem xét. | Ghi rõ luồng chia sẻ và giới hạn dùng tiếp. |
| “Sổ đăng ký đã duyệt nên hệ thống không cần kiểm tra.” | Pipeline và API thực tế có thể vượt phạm vi đã ghi. | Đối chiếu payload, quyền, báo cáo và luồng thực thi. |
| “Quyết định năm trước áp dụng mãi mãi.” | Mục đích, pháp luật, công nghệ và người nhận thay đổi. | Đặt trigger, phiên bản và chu kỳ rà soát phù hợp. |

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Nền tảng lưu email để tạo tài khoản. Nhóm marketing muốn dùng ngay email đó để gửi bản tin. Vì sao phải có bước đánh giá riêng?

**Gợi ý:** Tạo tài khoản và gửi marketing là các mục đích khác nhau; cần xác định căn cứ và điều kiện cho hoạt động tiếp thị, minh bạch, lựa chọn/quyền và bên nhận nếu có.

**Câu 2.** Vì sao giá trị `processing_allowed=true` không đủ làm hồ sơ cơ sở xử lý?

**Gợi ý:** Không biết hoạt động nào, mục đích, căn cứ, khung luật, người đưa ra lựa chọn, điều kiện, thông báo, bằng chứng và thời hạn.

**Câu 3.** Nếu hệ thống dùng cùng một mã người học để đăng nhập và để lưu tiến độ, có cần ghi hai hoạt động không?

**Gợi ý:** Nên phân biệt mục đích và hoạt động tương ứng nếu chúng có phạm vi, điều kiện, dữ liệu hoặc hệ quả khác nhau; không đồng nhất căn cứ chỉ vì dùng chung mã.

**Câu 4.** Tại sao không thể tự dùng danh sách sáu căn cứ của GDPR làm danh sách áp dụng mặc định cho một dịch vụ bất kỳ?

**Gợi ý:** Hệ thống pháp luật, vai trò, chủ thể, loại dữ liệu và quy định đặc thù có thể khác; cần xác định luật áp dụng và điều kiện thực tế.

**Câu 5.** Một người dùng rút lại sự đồng ý nhận bản tin. Hồ sơ mục đích giúp xử lý điều gì?

**Gợi ý:** Xác định luồng marketing nào dựa vào sự đồng ý đó, nơi lưu lựa chọn, các bên nhận và tác vụ cần dừng/cập nhật; không mặc nhiên xóa mọi dữ liệu của mục đích độc lập khác có căn cứ hợp lệ.

**Câu 6.** Nhóm sản phẩm đổi từ báo cáo tỷ lệ hoàn thành chung sang chấm điểm từng nhân viên. Điều gì cần được đánh giá lại?

**Gợi ý:** Mục đích, tác động đến cá nhân, căn cứ, dữ liệu mới, người nhận, độ tin cậy, minh bạch, hạn lưu và đánh giá tác động khi cần.

**Câu 7.** Khi ghi “cơ sở: tuân thủ nghĩa vụ pháp lý”, cần thêm thông tin gì?

**Gợi ý:** Nghĩa vụ/quy định cụ thể, đối tượng có nghĩa vụ, phạm vi dữ liệu cần thiết, thời hạn và bằng chứng đánh giá.

**Câu 8.** Một đối tác xử lý dữ liệu theo chỉ dẫn của tổ chức. Vì sao vẫn phải ghi luồng chia sẻ trong hồ sơ mục đích?

**Gợi ý:** Để xác định vai trò, mục đích, phạm vi dữ liệu, trách nhiệm, điều kiện chia sẻ, quyền chủ thể, giữ/xóa và khả năng kiểm tra thực tế.

## 20. Checklist hoàn thiện một bản ghi mục đích và cơ sở xử lý

- [ ] Hoạt động và mục đích được mô tả cụ thể, có người chịu trách nhiệm.
- [ ] Chủ thể dữ liệu, nguồn thu, vai trò tổ chức và khung pháp lý áp dụng được xác định.
- [ ] Các loại dữ liệu và lý do cần thiết của từng nhóm đã được ghi.
- [ ] Cơ sở xử lý được xác định theo đúng bối cảnh, không dùng nhãn mặc định.
- [ ] Có lập luận, điều kiện áp dụng và tham chiếu bằng chứng phù hợp.
- [ ] Nếu dựa vào sự đồng ý, có cơ chế chứng minh và quản lý lựa chọn/rút lại theo quy định.
- [ ] Những điều kiện bổ sung cho loại dữ liệu hoặc nhóm chủ thể đặc thù đã được kiểm tra.
- [ ] Thông báo minh bạch tương ứng với cách xử lý thực tế và được ghi phiên bản.
- [ ] Quyền của chủ thể và quy trình đáp ứng được xác định.
- [ ] Bên nhận, nhà cung cấp, luồng chuyển và giới hạn dùng tiếp được ghi nhận.
- [ ] Thời hạn/tiêu chí lưu giữ và cách xóa hoặc ẩn danh được xác định.
- [ ] Có sàng lọc rủi ro và đánh giá tác động khi cần.
- [ ] API, pipeline, log, báo cáo và tích hợp đã được đối chiếu với mục đích đã ghi.
- [ ] Có trạng thái phê duyệt thực, lịch sử phiên bản, sự kiện phải đánh giá lại.
- [ ] Nếu chưa đủ điều kiện, có trạng thái chưa triển khai và người xử lý vấn đề.

Checklist giúp phát hiện khoảng trống; **nó không phải bản xác nhận tuân thủ pháp luật** khi chưa có đánh giá phù hợp theo luật hiện hành.

## 21. Kết luận

**Mục đích cho biết dữ liệu được xử lý để làm gì; cơ sở xử lý giải thích vì sao hoạt động cụ thể đó được phép thực hiện theo điều kiện của pháp luật áp dụng.** Cả hai cần được ghi nhận cùng nhau, kèm dữ liệu cần thiết, chủ thể liên quan, vai trò, căn cứ tham chiếu, thông báo, bên nhận, quyền cá nhân, thời hạn, bằng chứng và người chịu trách nhiệm.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, sổ đăng ký mục đích và cơ sở xử lý là điểm kết nối giữa quyết định nghiệp vụ, thiết kế *Privacy by Design*, minh bạch, quản lý chia sẻ, lưu giữ, xóa, thực hiện quyền và đánh giá tác động. Một hồ sơ tốt giúp phát hiện việc mở rộng mục đích sớm và kiểm chứng rằng hệ thống xử lý đúng những gì tổ chức đã xác định.

**Trước mỗi hoạt động dùng dữ liệu cá nhân, hãy hỏi: “Mục đích cụ thể là gì, cơ sở xử lý nào thực sự phù hợp, bằng chứng nào chứng minh điều kiện, và ai chịu trách nhiệm nếu mục đích thay đổi?”**
