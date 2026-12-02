# Internal: mức phân loại dữ liệu dùng trong nội bộ

## 1. Internal là mức phân loại gì?

Trong chương **Phân loại mức độ**, **Internal** thường được dùng để chỉ **dữ liệu dành cho hoạt động nội bộ của tổ chức, chưa được phê duyệt công bố rộng rãi và cần giới hạn người tiếp cận**. Dữ liệu ở mức này có thể gây bất tiện, ảnh hưởng vận hành, uy tín hoặc tạo cơ hội cho hành vi không mong muốn nếu bị chia sẻ sai đối tượng, dù mức ảnh hưởng thường thấp hơn các nhóm nhạy cảm hơn trong cùng chính sách.

Ví dụ: bản hướng dẫn quy trình làm việc thông thường chưa công bố, kế hoạch đào tạo nội bộ, tài liệu hướng dẫn sử dụng một công cụ nội bộ không chứa thông tin nhạy cảm, hoặc thông báo vận hành chỉ gửi cho nhân sự liên quan. Những nội dung này có thể không phải bí mật kinh doanh quan trọng, nhưng **không vì vậy mà được tự ý đưa lên website công khai**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nhãn Internal là một đầu vào để thiết kế chính sách bảo vệ dữ liệu: **kiểm kê tài sản, xác định owner, mục đích sử dụng, giới hạn thu thập/chia sẻ, áp dụng masking khi cần, retention, xóa và quản lý log, bản sao, dữ liệu kiểm thử**. Nhãn không tự động tạo ra kiểm soát; tổ chức phải chuyển nó thành yêu cầu có thể thực hiện và kiểm tra.

> **Phạm vi thuật ngữ:** Không tồn tại một định nghĩa kỹ thuật hoặc pháp lý toàn cầu duy nhất cho cấp Internal. Đây là **mức minh họa trong mô hình phân loại nội bộ**. Tên nhãn, ranh giới, mức ảnh hưởng và chính sách cụ thể phải theo quy định được tổ chức phê duyệt.

### Kết quả học tập

Sau bài này, người học có thể:

- Giải thích vì sao một tài sản được gắn nhãn Internal và khi nào cần đánh giá mức cao hơn.
- Phân biệt Internal với Public, Confidential và Restricted trong một hệ thống nhãn minh họa.
- Thiết kế control cơ bản về truy cập, chia sẻ, sao chép, log, lưu giữ và xóa cho dữ liệu Internal.
- Áp dụng nguyên tắc tối thiểu hóa ngay cả khi dữ liệu không thuộc mức nhạy cảm cao nhất.
- Xây tiêu chí kiểm tra, quy trình chuyển mức phân loại và xử lý ngoại lệ.

## 2. Internal nằm ở đâu trong hệ thống phân loại?

Giả sử tổ chức sử dụng bốn mức **Public → Internal → Confidential → Restricted** theo mức độ bảo vệ tính bí mật tăng dần. Đây là một ví dụ để so sánh, không phải thang bắt buộc.

| Mức minh họa | Đặc điểm về phạm vi chia sẻ | Ví dụ có điều kiện |
| --- | --- | --- |
| **Public** | Đã được phê duyệt để công bố cho công chúng. | Mô tả sản phẩm và tài liệu hỗ trợ đã duyệt xuất bản. |
| **Internal** | Chỉ phục vụ công việc bên trong hoặc các bên được cấp phép rõ ràng. | Tài liệu đào tạo nghiệp vụ thường ngày, quy trình phối hợp nhóm. |
| **Confidential** | Cần hạn chế chặt theo nhu cầu công việc do tác động đáng kể nếu bị lộ. | Hồ sơ khách hàng gắn định danh, chiến lược chưa công bố có giá trị nhạy cảm. |
| **Restricted** | Phạm vi truy cập đặc biệt hẹp, hậu quả có thể rất nghiêm trọng nếu lộ hoặc sử dụng sai. | Khóa bí mật đang hoạt động, token có đặc quyền, tập dữ liệu tác động cao. |

**Ranh giới phụ thuộc nội dung thực tế.** Một tài liệu mang tên “hướng dẫn nội bộ” nhưng chứa mật khẩu, token, sơ đồ lỗ hổng chưa khắc phục hoặc chi tiết định danh nhạy cảm không được mặc nhiên xếp Internal. Một danh sách liên hệ nhân viên có thể chứa dữ liệu cá nhân và cần đánh giá theo chính sách dữ liệu cá nhân, phạm vi truy cập và bối cảnh sử dụng. Một kế hoạch sản phẩm chưa công bố có thể thuộc Confidential nếu việc tiết lộ gây thiệt hại lớn.

Ngược lại, tài liệu đã được rà soát và phê duyệt công bố có thể được **chuyển sang Public theo quy trình**, thay vì tiếp tục coi mọi nội dung do nhân viên tạo ra là Internal. Việc hạ mức phải có đánh giá và quyết định phù hợp.

### Internal không đồng nghĩa với ba điều sau

1. **Không đồng nghĩa “bất kỳ nhân viên nào cũng được đọc”.** Phải xét nhu cầu công việc, nhóm người dùng và phạm vi đối tượng; một tài liệu có nhãn Internal vẫn có thể chỉ dành cho một bộ phận.
2. **Không đồng nghĩa “an toàn vì nằm trong mạng nội bộ”.** Danh tính, quyền truy cập và người nhận mới quyết định ai có thể sử dụng, kể cả khi dữ liệu nằm trên cloud hoặc hệ thống truy cập từ xa.
3. **Không đồng nghĩa “không phải dữ liệu cá nhân”.** Có thể tồn tại dữ liệu cá nhân trong tài sản Internal; khi đó phải áp dụng các kiểm soát và yêu cầu pháp lý liên quan, kể cả khi nhãn tổng thể cần được nâng lên.

## 3. Tiêu chí xem xét khi gắn nhãn Internal

Khi phân loại một tài sản, data owner nên xác định **mục đích, nội dung, tác động, người nhận và khả năng kết hợp thông tin**, sau đó đối chiếu bộ quy tắc chính thức của tổ chức.

| Tiêu chí | Câu hỏi đánh giá | Dấu hiệu phù hợp với Internal |
| --- | --- | --- |
| **Mục đích** | Tài liệu được tạo để làm gì? | Điều phối công việc thường ngày hoặc hướng dẫn nội bộ. |
| **Khả năng công bố** | Tổ chức đã phê duyệt đưa ra công chúng chưa? | Chưa công bố; chỉ dùng trong phạm vi công việc. |
| **Ảnh hưởng nếu lộ** | Nếu người ngoài đọc được, hậu quả dự kiến là gì? | Có bất lợi hoặc ảnh hưởng vận hành nhưng không đạt ngưỡng nhạy cảm cao hơn theo chính sách. |
| **Loại dữ liệu** | Có định danh cá nhân, thông tin tài chính, bí mật kỹ thuật hoặc bí mật thương mại đáng kể không? | Không chứa các trường/tổ hợp cần phân loại cao hơn. |
| **Người nhận** | Ai cần tài liệu để hoàn thành nhiệm vụ? | Nhân viên và bên hợp tác được phép trong phạm vi được duyệt. |
| **Khả năng liên kết** | Ghép với nguồn khác có thể làm lộ thông tin nhạy cảm hơn không? | Rủi ro liên kết đã được đánh giá ở mức phù hợp. |
| **Tính toàn vẹn** | Sửa sai nội dung có gây hậu quả đáng kể không? | Có biện pháp kiểm soát sửa và xuất bản phù hợp; không dùng nhãn bí mật để thay việc bảo vệ toàn vẹn. |

**Không dùng một tiêu chí riêng lẻ để quyết định.** Tên file, nơi lưu hoặc người tạo chỉ là manh mối, không phải bằng chứng về mức nhạy cảm. Một tài liệu trên trang wiki nội bộ có thể chứa secret bị dán nhầm; một báo cáo được tạo bởi đội tài chính có thể chỉ gồm số liệu công khai đã được duyệt.

### Ví dụ đánh giá bốn tài sản

| Tài sản giả định | Đánh giá ban đầu | Quyết định và lý do |
| --- | --- | --- |
| Quy trình đặt lịch họp nhóm không chứa dữ liệu nhạy cảm. | Dùng cho hoạt động nội bộ; chưa công bố. | **Internal** có thể phù hợp, kiểm soát quyền xem và sửa theo nhóm. |
| Hướng dẫn triển khai có kèm token thật. | Có bí mật cho phép truy cập hệ thống. | **Không để ở Internal**; tách secret sang nơi quản lý chuyên dụng, đánh giá tài liệu còn lại sau khi loại secret. |
| Danh sách nhân sự kèm số điện thoại cá nhân và thông tin riêng tư. | Có dữ liệu cá nhân và khả năng gây ảnh hưởng nếu lộ. | Cần **đánh giá chính sách dữ liệu cá nhân**, quyền theo nhu cầu và mức nhãn phù hợp; không mặc định Internal. |
| Tài liệu sản phẩm đã được duyệt để khách hàng tải về. | Mục đích là công bố rộng rãi. | Có thể là **Public**, đồng thời vẫn cần kiểm soát người được sửa nội dung. |

## 4. Từ nhãn Internal tới chính sách xử lý

Nhãn Internal tạo ra **yêu cầu giới hạn phạm vi người nhận** và cung cấp cơ sở để chọn control tương xứng. Tuy nhiên, mỗi use case phải làm rõ người dùng, mục đích và dữ liệu thật sự cần.

~~~mermaid
flowchart TD
    A["Kiểm kê tài sản dữ liệu"] --> B["Owner xác định mục đích và tác động"]
    B --> C{"Đủ tiêu chí Internal?"}
    C -- "Không: nhạy cảm hơn" --> D["Đánh giá Confidential/Restricted"]
    C -- "Không: đã công bố" --> E["Đánh giá Public"]
    C -- "Có" --> F["Gắn nhãn Internal và lý do"]
    F --> G["Xác định người nhận, trường, bản ghi cần thiết"]
    G --> H["Triển khai quyền, chia sẻ, log và retention"]
    H --> I["Kiểm tra và lưu bằng chứng"]
    I --> J{"Nội dung/mục đích/người nhận thay đổi?"}
    J -- "Có" --> B
    J -- "Không" --> K["Rà soát định kỳ"]
    K --> J
~~~

**Bước 1 — Kiểm kê:** nhận diện asset và các bản sao: tài liệu, database, object storage, message, file xuất, cache, log, backup, môi trường test.

**Bước 2 — Phân loại:** owner đánh giá tác động nếu lộ, sửa hoặc không truy cập được, rà soát nội dung nhạy cảm và xác định nhãn theo chính sách.

**Bước 3 — Định nghĩa mục đích:** giải thích ai cần dữ liệu, dùng trong công việc nào, cần trường/bản ghi nào và có cần chia sẻ cho bên thứ ba không.

**Bước 4 — Chọn control:** chuyển quyết định thành điều kiện truy cập, kênh truyền, quản lý xuất dữ liệu, log, bản sao, retention và xóa theo nhu cầu.

**Bước 5 — Kiểm chứng:** dùng kiểm tra phân quyền, cấu hình nền tảng và mẫu dữ liệu thử để xác minh người không được cấp quyền không thể đọc hoặc xuất tài liệu.

**Bước 6 — Rà soát:** đánh giá lại nếu tài liệu bổ sung thông tin nhạy cảm, được chấp thuận công bố, chuyển sang đối tác mới hoặc đổi mục đích.

## 5. Những control thường phù hợp với Internal

### 5.1. Xác thực và quyền truy cập theo công việc

Dữ liệu Internal thường yêu cầu người dùng có danh tính được xác thực và quyền phù hợp. Với wiki hoặc kho tài liệu, có thể áp dụng nhóm quyền như “nhân viên thuộc bộ phận vận hành”. Với API, cần kiểm tra tài khoản/dịch vụ có được phép thực hiện hành động và truy cập đối tượng cụ thể.

**Không lấy việc người dùng thuộc tổ chức làm điều kiện duy nhất nếu nội dung chỉ phục vụ một nhóm.** Một nhân viên hỗ trợ không đương nhiên có quyền đọc toàn bộ tài liệu thao tác quản trị sản xuất. Sử dụng nguyên tắc quyền tối thiểu và rà soát khi nhân sự chuyển nhóm hoặc rời tổ chức.

### 5.2. Kiểm soát chia sẻ và xuất dữ liệu

Theo chính sách Internal, việc chia sẻ ra ngoài cần được đánh giá và cho phép rõ ràng. Đối tác có thể cần một phần hướng dẫn để phối hợp dịch vụ; khi đó owner cần xác nhận **đoạn nội dung nào cần chia sẻ**, mục đích, bên nhận, kênh gửi và điều kiện sử dụng tiếp.

Hạn chế việc chuyển cả thư mục hay xuất toàn bộ bảng khi người nhận chỉ cần một tài liệu hoặc báo cáo. Với nền tảng cộng tác, cần kiểm tra liên kết “mọi người có đường dẫn”, khách mời, quyền tải và khả năng lập bản sao.

### 5.3. Bảo vệ khi truyền và lưu

Sử dụng kết nối truyền an toàn và cơ chế bảo vệ lưu trữ phù hợp với rủi ro, môi trường và chính sách chung. Mã hóa là một phần của bảo vệ, **không thay thế phân quyền hoặc kiểm soát chia sẻ**. Một file Internal được mã hóa khi lưu vẫn có thể lộ nếu người dùng có quyền tải nó và gửi nhầm ra ngoài.

Tính toàn vẹn cần được xử lý độc lập: quyền sửa hạn chế, lưu lịch sử thay đổi, duyệt phiên bản hoặc cơ chế khôi phục có thể quan trọng với tài liệu vận hành dù mức nhạy cảm không cao.

### 5.4. Gắn nhãn và hướng dẫn sử dụng

Metadata hoặc banner “Internal” có thể giúp người dùng nhận biết phạm vi được phép. Với một file xuất, nhãn có thể nằm trong metadata, tên thuộc tính quản trị hoặc phần đầu tài liệu theo quy ước tổ chức.

Tuy nhiên, **nhãn không ngăn hành động**. Cần kết hợp với quyền truy cập, quy tắc chia sẻ của nền tảng và quy trình phê duyệt. Không nên coi việc thêm chữ “Internal” là đã bảo vệ xong nội dung.

### 5.5. Ghi log, giám sát và phản ứng sự cố

Ghi lại những sự kiện cần thiết để xác định truy cập, thay đổi hoặc xuất dữ liệu theo mức rủi ro. Log nên bao gồm metadata phù hợp như loại sự kiện, thời điểm, mã tài sản hoặc kết quả, thay vì tự động sao chép toàn bộ nội dung tài liệu hay request/response.

Nếu tài liệu Internal vô tình chứa dữ liệu nhạy cảm hơn, log có thể làm phát tán thông tin đó. Cần thực hiện lọc dữ liệu trước khi ghi, phân quyền đọc log và xác định retention. Những sự cố chia sẻ trái phép nên kích hoạt đánh giá phạm vi ảnh hưởng và khả năng cần tái phân loại.

### 5.6. Backup, môi trường thử nghiệm và dữ liệu dẫn xuất

Dữ liệu Internal có thể xuất hiện trong backup, bản sao phục hồi, staging, bộ dữ liệu huấn luyện nội bộ hoặc file xuất phục vụ thử nghiệm. Các bản sao này **không tự trở thành Public** vì chỉ dùng để kiểm thử hoặc không thuộc cơ sở dữ liệu chính.

Ưu tiên tạo dữ liệu nhân tạo phù hợp thay vì sao chép lượng lớn dữ liệu thật không cần thiết. Nếu cần dùng tài liệu hoặc dữ liệu Internal ở môi trường test, giới hạn quyền, thời gian giữ và phạm vi xử lý; kiểm tra dữ liệu có lẫn thông tin Confidential/Restricted trước khi sao chép.

### 5.7. Retention và xóa

Nhãn Internal **không xác định sẵn thời hạn lưu**, cũng không có nghĩa phải giữ vô thời hạn. Owner cần xác nhận mục đích, thời điểm kết thúc, yêu cầu nghiệp vụ và nghĩa vụ lưu trữ có liên quan.

Chính sách retention nên đề cập bản gốc, bản xuất, cache, search index, log và bản sao lưu theo cách có thể triển khai. Với backup không thể xóa từng bản ghi ngay, phải có quy trình chu kỳ giữ và xử lý dữ liệu khi phục hồi. Job xóa cần ghi bằng chứng và có cơ chế quản lý lỗi hoặc ngoại lệ giữ hợp lệ.

## 6. Internal và nguyên tắc data minimization

**Data minimization (tối thiểu hóa dữ liệu)** không chỉ áp dụng cho dữ liệu ở mức Confidential hoặc Restricted. Dữ liệu Internal nếu bị thu thập, nhân bản và lưu vượt nhu cầu vẫn tăng số nơi phải bảo vệ và nguy cơ sử dụng sai mục đích.

| Chiều giới hạn | Câu hỏi | Ví dụ với dữ liệu Internal |
| --- | --- | --- |
| **Trường thông tin** | Có cần lưu tất cả trường được thu thập không? | Báo cáo vận hành chỉ giữ trạng thái và nhóm lỗi, bỏ phần ghi chú tự do không cần. |
| **Số bản ghi** | Có cần toàn bộ tập dữ liệu không? | Dashboard nhóm chỉ tải lịch làm việc của nhóm được phép. |
| **Độ chi tiết** | Có thể dùng số liệu tổng hợp thay dữ liệu từng trường hợp không? | Báo cáo đào tạo chỉ cần số lượng người hoàn thành theo đơn vị. |
| **Người nhận** | Ai thật sự cần dùng? | Chỉ các nhóm phối hợp trong quy trình, không mặc định toàn công ty. |
| **Bản sao** | Có cần xuất file, chuyển qua chat hoặc đồng bộ nhiều kho không? | Chia sẻ liên kết có giới hạn thay cho gửi nhiều bản Excel. |
| **Thời gian** | Có cần giữ dữ liệu sau khi công việc kết thúc không? | Dữ liệu tạm phục vụ một đợt rà soát được xử lý theo lịch đã duyệt. |

Một tài liệu Internal có thể được phép dùng cho đào tạo; điều đó không tự cho phép sao chép nội dung vào nhiều công cụ bên ngoài. Trước khi tích hợp công cụ, kiểm tra điều kiện sử dụng, bên nhận, dữ liệu cần thiết và quyền chia sẻ.

## 7. Ví dụ xuyên suốt: tài liệu vận hành và báo cáo nội bộ

Giả sử doanh nghiệp có cổng tài liệu phục vụ nhân viên:

- **Tài liệu A:** hướng dẫn tiếp nhận và phân loại yêu cầu hỗ trợ thông thường, không chứa dữ liệu khách hàng.
- **Tài liệu B:** hướng dẫn xử lý sự cố có kèm khóa truy cập thử nghiệm vẫn còn hiệu lực.
- **Báo cáo C:** thống kê số yêu cầu hỗ trợ theo bộ phận, không chứa thông tin định danh.
- **Tệp D:** bản xuất yêu cầu hỗ trợ kèm tên, số điện thoại, nội dung phản ánh của khách hàng.

Việc mọi tệp cùng nằm trên cổng tài liệu **không có nghĩa chúng có cùng mức phân loại**.

| Tài sản | Nhận định | Quyết định xử lý minh họa |
| --- | --- | --- |
| **A** | Phục vụ công việc nội bộ; chưa phê duyệt công bố. | Internal có thể phù hợp; giới hạn đọc cho nhóm cần và quyền sửa cho người biên soạn. |
| **B** | Chứa bí mật kỹ thuật còn hiệu lực. | Không để nguyên ở Internal; loại và thu hồi/luân chuyển secret khi cần, đánh giá lại nội dung và quyền. |
| **C** | Đã tổng hợp, có thể ít nhạy cảm hơn dữ liệu nguồn. | Đánh giá khả năng suy ra thông tin từ nhóm nhỏ và chính sách trước khi gắn Internal hoặc công bố. |
| **D** | Chứa thông tin cá nhân và nội dung phản ánh có thể nhạy cảm. | Đánh giá mức bảo vệ cao hơn, quyền theo nhu cầu, giới hạn xuất, masking và retention riêng. |

### Policy minh họa cho tài liệu A

~~~yaml
# Ví dụ mô tả yêu cầu quản trị; không tự thực thi kiểm soát.
asset_id: support.standard_workflow_guide
asset_type: document
classification: internal
classification_rationale: routine_operational_document_not_approved_public
business_owner: support_operations
purpose: guide_authorized_support_staff
allowed_readers:
  - authorized_support_staff
  - approved_training_staff
allowed_editors:
  - designated_document_maintainers
external_sharing:
  default: deny
  exception: documented_owner_approval_and_review
logging:
  allowed_fields:
    - document_reference
    - action
    - outcome
  prohibited_content: full_document_body
retention:
  reference: approved_operational_document_schedule
copies:
  - document_repository
  - controlled_backup
review_triggers:
  - newly_added_sensitive_content
  - external_publication_request
  - process_owner_change
~~~

Đây là metadata **mô tả chủ đích**. Để policy có hiệu lực, cổng tài liệu cần kiểm tra quyền đọc/sửa, giới hạn liên kết chia sẻ, chỉ ghi dữ liệu log cho phép và áp dụng lịch xử lý bản sao. Các mục “owner approval” hoặc “deny” chỉ có ý nghĩa nếu có người chịu trách nhiệm và hệ thống/quy trình cưỡng chế rõ ràng.

### Luồng sử dụng tài liệu A

~~~mermaid
flowchart LR
    O["Data owner xác định mục đích"] --> C["Catalog gắn nhãn Internal"]
    C --> R[("Kho tài liệu")]
    U["Nhân sự đã xác thực"] --> P["Kiểm tra quyền và nhu cầu"]
    P --> R
    R --> V["Hiển thị nội dung phù hợp"]
    P -. "Metadata truy cập" .-> L[("Log có kiểm soát")]
    R -. "Sao lưu theo lịch" .-> B[("Backup")]
    V --> X{"Yêu cầu chia sẻ ra ngoài?"}
    X -- "Có" --> A["Owner và bên liên quan đánh giá phạm vi"]
    X -- "Không" --> I["Sử dụng nội bộ theo quyền"]
~~~

**Đừng chỉ kiểm tra kho tài liệu chính.** Cũng phải xem file xuất, bản sao được tải về, công cụ tìm kiếm, tính năng preview, log và backup có vô tình tạo đường công bố nội dung hay không.

## 8. Ví dụ kỹ thuật: API trả tài liệu Internal

Giả sử API hỗ trợ tra cứu tài liệu quy trình. Một quyết định phân quyền ở mức khái niệm:

~~~text
function canReadInternalDocument(actor, document, requestedPurpose):
    if not actor.isAuthenticated:
        return DENY
    if document.classification != INTERNAL:
        return evaluatePolicyForActualClassification(actor, document)
    if requestedPurpose not in document.allowedPurposes:
        return DENY
    if not accessPolicy.allows(actor, "read", document):
        return DENY
    return ALLOW
~~~

Đoạn trên là **mã giả**, không đại diện cho một thư viện hay cấu hình chạy được. Nó minh họa ba việc: xác thực danh tính, xét mục đích và kiểm tra quyền với đúng đối tượng. Đặc biệt, nếu tài liệu thực tế đã được chuyển lên Confidential hoặc Restricted, hệ thống phải áp dụng chính sách tương ứng, không tiếp tục dùng quyền dành cho Internal.

Ở tầng API, có thể chỉ trả metadata cần cho danh sách:

~~~json
{
  "document_reference": "SUPPORT-GUIDE-004",
  "title": "Quy trình xử lý yêu cầu thông thường",
  "classification": "internal",
  "last_reviewed": "2026-11-01"
}
~~~

API liệt kê tài liệu không nhất thiết phải gửi toàn văn. Khi người dùng mở chi tiết, hệ thống mới kiểm tra quyền và trả nội dung cần dùng. Ngay cả metadata như tên tài liệu cũng có thể nhạy cảm trong một số ngữ cảnh; phải đánh giá trước khi cho phép tìm kiếm công khai.

## 9. Gắn nhãn, chuyển mức và ngoại lệ chia sẻ

### Khi nào cần nâng mức?

Nếu tài liệu Internal được bổ sung danh sách khách hàng, bí mật kỹ thuật, thông tin nhạy cảm về đối tác hoặc dữ liệu có tác động cao, owner phải **đánh giá lại trước khi tiếp tục phân phối**. Có thể cần chuyển tài liệu sang Confidential/Restricted hoặc tách phần nhạy cảm sang tài sản riêng với quyền chặt hơn.

Việc thay nhãn ở catalog cần kéo theo kiểm tra quyền đã cấp, bản sao được tạo trước đó, quyền xem offline, công cụ tìm kiếm và bản xuất. **Chỉ đổi metadata mà không sửa control không khắc phục được tình trạng truy cập quá rộng.**

### Khi nào có thể hạ xuống Public?

Khi nội dung đã được rà soát, loại thông tin không được công bố và được người có thẩm quyền phê duyệt. Cần xem cả thông tin có thể suy ra từ chi tiết kỹ thuật, tên nội bộ hoặc phụ lục. Phê duyệt công bố một **phiên bản** không đồng nghĩa mọi phiên bản tương lai được tự động công khai.

### Ngoại lệ chia sẻ cho bên ngoài

Một nhà cung cấp được mời cộng tác có thể được truy cập đúng phần tài liệu Internal cần cho hợp đồng. Quy trình ngoại lệ nên xác định **lý do, người yêu cầu, owner phê duyệt, bên nhận, phạm vi dữ liệu, thời hạn, điều kiện chia sẻ tiếp và cách thu hồi**. Khi nội dung vượt khả năng đánh giá của owner, chuyển đến nhóm bảo mật/pháp chế hoặc cấp có thẩm quyền tương ứng.

Hạn chế chia sẻ nội bộ **không đồng nghĩa cấm mọi bên thứ ba tuyệt đối**; phạm vi được phép tùy chính sách và thỏa thuận. Tuy nhiên, không nên mặc định một tài khoản khách được cấp trong hệ thống cộng tác có cùng quyền với nhân viên chính thức.

## 10. Kiểm tra control cho dữ liệu Internal

| Yêu cầu | Kiểm thử hoặc bằng chứng thực tế | Kỳ vọng |
| --- | --- | --- |
| Người không xác thực không đọc được tài liệu Internal. | Gọi API hoặc mở liên kết từ phiên không đăng nhập. | Bị từ chối trước khi nội dung được trả. |
| Người đã đăng nhập nhưng không thuộc nhóm được duyệt không có quyền đọc. | Thử tài khoản từ đơn vị không có nhu cầu công việc. | Bị từ chối hoặc chỉ thấy metadata được phép. |
| Quyền sửa tách khỏi quyền đọc. | Tài khoản chỉ có quyền đọc thử cập nhật nội dung. | Không sửa được; hành vi được ghi nhận phù hợp. |
| Chia sẻ ra ngoài phải qua điều kiện được duyệt. | Thử tạo liên kết công khai hoặc thêm khách mời. | Bị chặn mặc định hoặc yêu cầu phê duyệt đúng chính sách. |
| Log không sao chép toàn bộ tài liệu. | Truy cập với tài liệu thử chứa chuỗi đánh dấu. | Chuỗi nội dung không xuất hiện trong log/tracing ngoài trường hợp được phép. |
| Dữ liệu Internal trong backup/test có bảo vệ. | Kiểm tra nguồn seed, quyền vào bản sao và chu kỳ lưu. | Không có bản sao vượt quyền hoặc giữ không rõ thời hạn. |
| Tài liệu có nội dung nhạy cảm hơn được xem lại. | Chèn dữ liệu giả mô phỏng secret và thực hiện luồng rà soát. | Có cơ chế phát hiện hoặc báo cáo, ngăn xuất bản cho đến khi xử lý theo quy trình. |
| Dữ liệu hết hạn được xử lý. | Xem kết quả job retention, ngoại lệ và kiểm tra phục hồi. | Có bằng chứng xử lý theo lịch và cơ chế quản lý lỗi. |

**Không chỉ đếm số tài liệu được gắn nhãn Internal.** Chất lượng kiểm soát thể hiện qua việc người không đúng quyền bị chặn, bản xuất được giới hạn, log không nhân bản nội dung và dữ liệu không còn cần thiết được xử lý đúng chính sách.

### Chỉ số có thể theo dõi

- Tỷ lệ tài sản Internal có owner, mục đích và nhóm người dùng hợp lệ.
- Tỷ lệ liên kết chia sẻ công khai hoặc quyền khách mời chưa được rà soát.
- Số tài liệu Internal bị phát hiện chứa secret hoặc thông tin phải phân loại cao hơn.
- Tỷ lệ tài sản có lịch retention và kết quả xử lý khi hết hạn.
- Số bản xuất, backup hoặc môi trường kiểm thử chưa xác định rõ người chịu trách nhiệm.

Các chỉ số giúp định hướng rà soát, **không tự chứng minh tổ chức đã đáp ứng mọi nghĩa vụ pháp lý hoặc yêu cầu bảo mật**.

## 11. Lỗi phổ biến khi xử lý mức Internal

| Nhầm lẫn | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Internal = ai trong công ty cũng được xem. | Quyền vượt nhu cầu và khó giám sát sử dụng. | Phân quyền theo vai trò, đối tượng và mục đích. |
| Tài liệu nằm trong intranet thì đã được bảo vệ. | Liên kết và tài khoản bị chia sẻ vẫn có thể làm lộ dữ liệu. | Kiểm tra xác thực, quyền, đường export và đối tượng nhận. |
| Internal = không chứa dữ liệu cá nhân. | Bỏ sót yêu cầu bảo vệ thông tin cá nhân. | Đánh giá nội dung theo trường và tổ hợp, tăng mức bảo vệ khi cần. |
| Không cần retention vì tác động thấp. | Bản sao tích lũy nhiều năm, tăng rủi ro và chi phí. | Lịch giữ/xóa theo mục đích và nghĩa vụ áp dụng. |
| Gắn nhãn là đủ để kiểm soát chia sẻ. | Người dùng vẫn có thể tạo liên kết công khai. | Cấu hình quyền thực tế, giới hạn liên kết và quy trình phê duyệt. |
| Dữ liệu test luôn được xem là an toàn. | Sao chép tài liệu chứa secret hoặc dữ liệu nhạy cảm vào staging. | Giảm dữ liệu thử, ưu tiên dữ liệu giả, rà soát nguồn thực tế. |
| Có thể đổi Public/Internal bằng cách đổi tên file. | Nội dung và bản sao không được rà soát, control không đổi. | Phê duyệt chuyển mức, cập nhật quyền và kiểm tra đường truyền. |
| Chỉ xét bí mật mà bỏ qua toàn vẹn. | Tài liệu vận hành có thể bị sửa sai gây lỗi quy trình. | Phân quyền sửa, ghi lịch sử thay đổi và phục hồi khi cần. |

## 12. Bài tập tình huống: thư mục cộng tác của đội vận hành

**Bối cảnh.** Nhóm vận hành có thư mục dùng chung gồm:

1. Hướng dẫn tiếp nhận yêu cầu hỗ trợ thường ngày, chưa công bố.
2. Bảng lịch đào tạo có tên nhân viên và ghi chú tự do.
3. Script triển khai kèm token truy cập môi trường sản xuất.
4. Báo cáo tổng số ticket theo nhóm, không chứa thông tin khách hàng.
5. File CSV ghi đầy đủ nội dung yêu cầu, email và số điện thoại khách hàng.

Nhóm muốn gắn Internal cho cả thư mục, cho phép tất cả nhân sự có đường dẫn xem, tự động sao chép sang cloud test và không đặt lịch xóa.

**Yêu cầu thực hành:**

1. Xác định tài sản nào **có thể** phù hợp với Internal và tài sản nào cần đánh giá khác; giải thích bằng nội dung và tác động, không chỉ tên file.
2. Đề xuất nhóm người được đọc, được sửa và điều kiện chia sẻ cho một tài liệu Internal.
3. Nêu hai rủi ro phát sinh từ việc sao chép toàn bộ thư mục sang môi trường test và cách giảm dữ liệu.
4. Viết ít nhất ba phép kiểm tra để xác minh control về liên kết công khai, log và phân quyền theo nhóm.
5. Mô tả quy trình khi tài liệu đã gắn Internal bị phát hiện chứa token còn hiệu lực.

### Hướng giải tham khảo

Tài liệu hướng dẫn thông thường có thể là **Internal** nếu không có thông tin nhạy cảm hơn. Báo cáo tổng hợp cần kiểm tra khả năng suy ra cá nhân và quyết định phù hợp mục đích chia sẻ, có thể thuộc Internal hoặc Public sau phê duyệt. Lịch đào tạo có dữ liệu cá nhân và ghi chú tự do cần đánh giá nội dung thật, giới hạn người xem. Script có token cần xử lý secret, giới hạn mạnh hơn và thu hồi/luân chuyển token theo đánh giá của đội phụ trách. CSV có dữ liệu khách hàng phải được phân loại theo mức nhạy cảm và yêu cầu bảo vệ áp dụng, không mặc nhiên dùng Internal.

Với tài liệu Internal, ưu tiên nhóm được xác thực có nhu cầu công việc; người sửa được chỉ định; không bật liên kết công khai mặc định. Bản sao test nên chỉ dùng dữ liệu nhân tạo hoặc phần nội dung được phép và cần thiết, sau khi kiểm tra không chứa dữ liệu nhạy cảm hơn. Retention phải theo lịch và owner, có thể khác nhau giữa tài liệu vận hành, log, bản xuất và backup.

Kiểm tra bằng tài khoản ngoài nhóm và phiên chưa đăng nhập, thử tạo liên kết công khai, dùng chuỗi đánh dấu giả trong tài liệu để kiểm tra log. Khi phát hiện token thật, cần báo đầu mối có thẩm quyền, hạn chế truy cập tài liệu, xử lý thu hồi hoặc luân chuyển secret, xác định phạm vi bản sao và rà soát lại nhãn cùng policy.

## 13. Checklist trước khi xác nhận Internal

1. **Nội dung đã được xem xét chưa?** Có secret, dữ liệu cá nhân, tài liệu chiến lược hoặc tổ hợp nhạy cảm không?
2. **Mục đích nội bộ có cụ thể không?** Ai cần dùng tài sản để thực hiện công việc nào?
3. **Owner đã được xác nhận chưa?** Ai chịu trách nhiệm phân loại và quyết định chia sẻ trong thẩm quyền?
4. **Nhãn và lý do có lưu trong inventory không?** Có thời điểm rà soát và điều kiện đổi nhãn không?
5. **Quyền đọc/sửa/xuất đã được giới hạn chưa?** Có thử tài khoản không đúng quyền không?
6. **Bên ngoài có thể nhận tài liệu trong trường hợp nào?** Có phê duyệt, giới hạn nội dung và thời hạn hợp lý không?
7. **Có thu thập hoặc nhân bản quá nhiều dữ liệu không?** Có thể bỏ trường, giảm bản ghi hoặc dùng dữ liệu giả không?
8. **Log, cache, backup và test có được bao quát không?** Có chứa bản sao không cần thiết hay dữ liệu nhạy cảm hơn không?
9. **Retention và xóa dựa trên mục đích và nghĩa vụ nào?** Có bằng chứng xử lý và ngoại lệ được kiểm soát không?
10. **Có cơ chế tái phân loại không?** Khi công bố tài liệu, phát hiện secret, thêm trường mới hoặc đổi đối tác, ai quyết định và cập nhật control?

**Internal là nhãn phục vụ quyết định bảo vệ thông tin dành cho hoạt động nội bộ.** Tính hữu ích của nhãn nằm ở việc xác định đúng nội dung, người nhận, mục đích và rủi ro, sau đó thực thi quyền truy cập, giới hạn chia sẻ, giảm dữ liệu thừa, bảo vệ bản sao và xử lý vòng đời phù hợp. Khi được gắn với owner và bằng chứng kiểm chứng, mức Internal giúp tổ chức duy trì các quy tắc xử lý nhất quán và phát hiện sớm tài sản cần được nâng mức hoặc công bố theo phê duyệt.
