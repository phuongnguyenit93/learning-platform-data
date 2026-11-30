# Thiết kế thời hạn và cơ chế xóa

Một nền tảng học tập cho phép người học đóng tài khoản. Giao diện báo **“Tài khoản đã được xóa”**, nhưng bản ghi tiến độ vẫn tồn tại trong kho phân tích, ảnh đính kèm còn ở object storage, tin nhắn đang chờ trong queue và bản sao lưu tháng trước có thể đưa hồ sơ trở lại khi khôi phục hệ thống. Mặt khác, một số chứng cứ hoàn thành khóa học có thể cần được giữ theo nghĩa vụ đã xác định, nhưng không nên vì thế mà giữ vô hạn mọi dữ liệu hành vi của người học.

Vấn đề này cho thấy **thời hạn lưu giữ và cơ chế xóa phải được thiết kế từ đầu**, không phải thêm một nút “Delete” khi sản phẩm sắp phát hành. Đây là tinh thần của **Privacy by Design**: đặt giới hạn vào kiến trúc, mô hình dữ liệu, quy trình vận hành và trải nghiệm người dùng để thông tin cá nhân không bị lưu lâu hơn mức có căn cứ.

Bài học thuộc chương **Privacy by Design** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung liên kết thiết kế thời hạn và xóa với toàn bộ vòng đời dữ liệu: xác định mục đích, thu thập tối thiểu, thông báo minh bạch, cơ sở xử lý, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Giới hạn pháp lý:** Không có một thời hạn chung áp dụng cho mọi dữ liệu, dịch vụ, quốc gia hoặc hoàn cảnh. Thời hạn bắt buộc, quyền yêu cầu xóa, ngoại lệ, nghĩa vụ bảo quản chứng cứ và cách đáp ứng yêu cầu khác nhau theo pháp luật áp dụng. Các mốc thời gian, cấu hình và mã dưới đây **chỉ là ví dụ kỹ thuật**; chúng phải được thay bằng quyết định nghiệp vụ và pháp lý phù hợp trước khi dùng thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **giới hạn lưu giữ** (*storage limitation*) và lý do phải đặt thời hạn ngay khi thiết kế mục đích xử lý.
2. Phân biệt thời hạn chính sách, mốc hết hạn trên từng bản ghi, tác vụ xóa, thời điểm xóa được xác minh và khoảng tồn tại của bản sao lưu.
3. Chọn **sự kiện khởi tính hạn** phù hợp với từng loại dữ liệu thay vì đặt một TTL cho cả hệ thống.
4. Lập bản đồ những nơi dữ liệu tồn tại: database, file, search index, cache, queue, log, phân tích, mô hình AI, backup và nhà cung cấp.
5. Thiết kế các trạng thái vòng đời và một quy trình xóa có khả năng xử lý lỗi, chạy lại, kiểm chứng, đồng bộ và ngoại lệ hợp lệ.
6. Phân biệt xóa, ẩn danh hóa, giả danh hóa, lưu trữ hạn chế và vô hiệu hóa tài khoản.
7. Đưa cơ chế hết hạn và xóa vào API, data pipeline, kiểm thử, vận hành và quy trình thực hiện quyền chủ thể dữ liệu.

## 2. “Không giữ lâu hơn cần thiết” nghĩa là gì?

### 2.1. Liên hệ giữa mục đích và thời hạn

Dữ liệu được thu để thực hiện một mục đích xác định. Khi mục đích hoàn tất hoặc không còn cơ sở giữ lại, tổ chức cần xử lý dữ liệu theo quy tắc đã được đánh giá: **xóa, ẩn danh hóa phù hợp, hạn chế sử dụng hoặc tiếp tục giữ một phần vì nghĩa vụ/ngoại lệ có căn cứ**.

Không thể chọn thời hạn bằng câu “giữ mãi để tiện phân tích” hoặc “mọi bản ghi xóa sau 30 ngày” mà không xem từng mục đích.

Ví dụ trong nền tảng học tập:

| Dữ liệu | Mục đích minh họa | Sự kiện có thể liên quan đến hết hạn | Điều cần quyết định |
| --- | --- | --- | --- |
| Trạng thái bài đang học | Giúp người học tiếp tục từ vị trí dở. | Đóng tài khoản, kết thúc quan hệ hoặc mốc chính sách phù hợp. | Có còn cần giữ theo mục đích khác hợp lệ không? |
| Nhật ký lỗi | Chẩn đoán và khắc phục sự cố. | Ngày ghi log hoặc thời điểm vụ việc kết thúc. | Có nghĩa vụ điều tra/bảo quản riêng không? |
| Hồ sơ hỗ trợ | Trả lời yêu cầu của người dùng. | Ticket được giải quyết và hết kỳ cần lưu. | Có nội dung nhạy cảm hoặc tệp đính kèm cần xử lý sớm hơn không? |
| Bản tin tùy chọn | Gửi nội dung tiếp thị theo điều kiện áp dụng. | Thay đổi lựa chọn, hết mục đích hoặc kỳ lưu giữ đã xác định. | Có cần dấu ngăn gửi tiếp theo căn cứ phù hợp không? |
| Chứng cứ hoàn thành khóa | Xác nhận một hoạt động đào tạo. | Kết thúc thời hạn theo nghĩa vụ/chính sách tương ứng. | Có phần nào cần giữ dù tài khoản đã đóng không? |
| Dữ liệu xác minh người yêu cầu | Xác minh yêu cầu quyền chủ thể. | Xác minh xong và hết thời hạn có căn cứ của hồ sơ. | Có thể giữ kết quả thay vì bản sao giấy tờ không? |

Bảng chỉ nêu **sự kiện ứng viên**, không đưa ra kết luận pháp lý về thời hạn thực tế.

### 2.2. Bốn khái niệm cần tách bạch

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Retention policy** | Quy tắc giải thích loại dữ liệu nào được giữ vì mục đích nào, đến lúc nào, với căn cứ/ngoại lệ nào. |
| **Retention trigger** | Sự kiện dùng để khởi tính hoặc cập nhật thời hạn, như tạo bản ghi, kết thúc khóa học, đóng hồ sơ. |
| **Expiration time** | Mốc bản ghi hết thời hạn sử dụng/lưu theo quy tắc áp dụng, có thể lưu thành `expires_at`. |
| **Verified disposal** | Hoạt động xóa/ẩn danh/hạn chế đã được thực hiện và kiểm chứng trong phạm vi cần xử lý. |

Bản ghi có `expires_at` **không có nghĩa nó đã bị xóa**. Ngược lại, một job xóa chạy thành công ở database chính chưa chắc mọi bản sao liên quan đã được xử lý.

### 2.3. Không nhầm thời gian tồn tại của tài khoản với mọi dữ liệu

Đóng tài khoản có thể là sự kiện quan trọng, nhưng mỗi loại dữ liệu có mục đích và nghĩa vụ riêng. Một số dữ liệu có thể phải xóa sớm hơn khi mục đích kết thúc, trong khi một phần chứng cứ giao dịch có thể được giữ hạn chế theo quy định.

**Một nút “Xóa tài khoản” không đủ mô tả toàn bộ quyết định lưu giữ.** Cần tách loại dữ liệu, mục đích, phạm vi quyền và ngoại lệ.

## 3. Bắt đầu từ sổ đăng ký thời hạn theo mục đích

Thiết kế kỹ thuật có hiệu quả khi mỗi tập dữ liệu có **chủ sở hữu và quy tắc được phê duyệt**, không chỉ có một biến `retentionDays` nằm trong code.

### 3.1. Những trường cần có

| Nhóm | Thông tin ghi nhận | Câu hỏi kiểm tra |
| --- | --- | --- |
| Mục đích | Mã mục đích, mô tả, bên chịu trách nhiệm. | Tại sao cần dữ liệu? |
| Dữ liệu | Danh mục, mức độ nhận diện/nhạy cảm, nguồn. | Đang giữ thông tin gì của ai? |
| Căn cứ | Căn cứ xử lý và nghĩa vụ lưu giữ đã được xác định theo luật áp dụng. | Vì sao được xử lý/giữ đến thời điểm đó? |
| Trigger | Sự kiện bắt đầu hoặc kết thúc kỳ lưu. | Tính từ lúc tạo, lúc kết thúc giao dịch hay lúc đóng tài khoản? |
| Thời hạn/tiêu chí | Khoảng thời gian hoặc quy tắc cụ thể đã được đánh giá. | Khi nào hết hạn và cách tính ra sao? |
| Điều kiện ngoại lệ | Giữ lại có thời hạn, tranh chấp, nghĩa vụ hợp pháp khi áp dụng. | Ai cho phép, giới hạn mục đích ra sao? |
| Vị trí | Database, log, cache, file, backup, bên nhận. | Dữ liệu đang có ở đâu? |
| Hành động khi hết hạn | Xóa, ẩn danh hóa được kiểm chứng, giữ hạn chế hoặc cách xử lý phù hợp. | Điều gì thực sự xảy ra? |
| Kiểm chứng | Công cụ, bằng chứng, tiêu chí hoàn thành. | Làm sao biết đã xử lý đúng? |
| Rà soát | Chủ sở hữu, ngày duyệt, version và sự kiện phải xem lại. | Quy tắc còn đúng khi sản phẩm thay đổi không? |

### 3.2. Mẫu policy YAML

~~~yaml
retention_policy_id: learning-progress-retention-v1
purpose_id: resume-learning
owner: learning-product-owner
data_subjects:
  - learners
data_categories:
  - learner_reference
  - lesson_reference
  - progress_state
legal_basis_ref: pending_contextual_review
retention:
  start_event: policy_defined_lifecycle_event
  duration: pending_approved_rule
  time_zone: defined_by_actual_requirement
  expiry_behavior: schedule_disposal
disposal:
  method: delete_or_other_approved_outcome
  systems:
    - primary_learning_database
    - progress_cache
    - learning_analytics_if_in_scope
    - relevant_backups_on_restore
exceptions:
  legal_hold_policy_ref: pending
  maximum_review_interval: pending
verification:
  evidence_policy_ref: pending
  owner: platform-data-team
status: illustrative_not_approved
~~~

Đây **không phải policy sẵn sàng triển khai**: các giá trị `pending` phải được xác định từ luật, nghiệp vụ và hệ thống thực tế. Không tự thay `pending_approved_rule` bằng một số ngày cho cả module.

### 3.3. Không nhân đôi vô kiểm soát một quy tắc

Nếu cùng policy tồn tại riêng trong file cấu hình dịch vụ, database, dashboard và hợp đồng với nhà cung cấp, các bản sao có thể lệch nhau. Nên có **nguồn quy tắc được quản lý**, phiên bản, chủ sở hữu và cơ chế triển khai/đối chiếu.

Tuy nhiên, không đặt kỳ vọng một bảng registry tự khiến mọi hệ thống tuân thủ. Phải kiểm tra **TTL, batch job, API, quyền truy cập, cache, log, backup và bên nhận** trên thực tế.

## 4. Xác định mốc khởi tính hạn

### 4.1. Các kiểu sự kiện thường gặp

- **`created_at`:** khi dữ liệu được tạo/thu. Có thể phù hợp với một số log hoặc dữ liệu tạm.
- **`last_meaningful_activity_at`:** hoạt động có ý nghĩa theo mục đích đã xác định. Không phải mọi request kỹ thuật đều nên kéo dài thời hạn.
- **`completed_at`:** khi giao dịch, bài học hoặc yêu cầu hỗ trợ kết thúc.
- **`contract_ended_at`:** khi quan hệ cung cấp dịch vụ chấm dứt.
- **`account_closed_at`:** khi đóng tài khoản, có thể kích hoạt nhiều quy tắc khác nhau.
- **`consent_withdrawn_at` hoặc sự kiện phản đối hợp lệ:** khi cần dừng một hoạt động phụ thuộc căn cứ/lựa chọn đó, cùng quyết định xử lý dữ liệu liên quan.
- **`legal_obligation_end_at`:** khi thời hạn giữ theo nghĩa vụ đã xác định kết thúc.
- **Sự kiện kết thúc ngoại lệ:** khi mục đích giữ hạn chế được giải quyết hoặc không còn áp dụng.

Không dùng tất cả những mốc trên cho một bản ghi nếu không có quy tắc rõ để lựa chọn.

### 4.2. Cẩn thận với “last activity”

Một hệ thống có thể ghi `last_activity_at` mỗi khi SDK gửi heartbeat hoặc tác vụ nền tự chạy. Nếu thời hạn được tính lại từ trường này, dữ liệu có thể **không bao giờ hết hạn**, dù người dùng đã ngừng sử dụng dịch vụ từ lâu.

Cần định nghĩa **hoạt động có ý nghĩa cho mục đích** như người dùng thực sự đăng nhập hoặc có giao dịch mới theo điều kiện đã duyệt; không để các sự kiện kỹ thuật không liên quan vô tình gia hạn lưu giữ.

### 4.3. Một bản ghi phục vụ nhiều mục đích

Ví dụ email dùng cho tài khoản và bản tin marketing. Khi người dùng ngừng marketing, có thể phải dừng xử lý email cho mục đích đó, nhưng email vẫn có thể cần cho tài khoản trong điều kiện phù hợp.

Không nên chỉ chọn `expires_at = MAX(all_purpose_expiry)` rồi tiếp tục dùng bản ghi cho **mọi** mục đích đến hạn cuối cùng. Thay vào đó:

1. Ghi **mục đích và quyền sử dụng** riêng.
2. Khi một mục đích kết thúc, **ngừng việc sử dụng** cho mục đích đó.
3. Chỉ giữ phần dữ liệu thật sự cần cho mục đích độc lập còn căn cứ.
4. Khi không còn lý do giữ, thực hiện hành động xử lý hết hạn phù hợp.
5. Với bản sao phục vụ riêng mục đích đã kết thúc, đánh giá xóa/hạn chế theo quy định.

**Lưu dữ liệu vì mục đích A không tự cho phép tiếp tục sử dụng nó cho B.**

### 4.4. Mốc thời gian và múi giờ

Các câu hỏi kỹ thuật cần giải quyết:

- Quy định yêu cầu **ngày, tháng lịch, năm hoặc giờ** tính từ sự kiện nào?
- Nếu dùng “một tháng”, có được phép quy đổi cứng thành 30 ngày không? Thông thường cần xác định đúng quy tắc áp dụng.
- Mốc khởi đầu lấy từ nguồn tin cậy nào, có chống sửa hoặc phát lại sự kiện không?
- Khi lệch múi giờ, giờ mùa hè hoặc thay đổi đồng hồ máy chủ, cách xác định hết hạn có nhất quán không?
- Dữ liệu được nhập trễ hoặc đồng bộ offline thì lấy thời điểm nào?
- Hành động xóa theo lịch chạy định kỳ phải bảo đảm thời hạn tối đa ra sao?

Có thể lưu timestamp chuẩn trong hệ thống, nhưng **một timestamp không thay thế cách diễn giải pháp lý về thời hạn**. Hãy xác định bộ quy tắc và kiểm thử những trường hợp biên.

## 5. Vòng đời dữ liệu: thu, sử dụng, lưu, hết hạn và xử lý

Một mô hình vòng đời có thể gồm:

~~~mermaid
flowchart TD
    A["Xác định mục đích và quy tắc giữ dữ liệu"] --> B["Thu dữ liệu tối thiểu"]
    B --> C["Gắn metadata nguồn, mục đích, thời điểm"]
    C --> D["Sử dụng có kiểm soát"]
    D --> E{"Còn mục đích và căn cứ giữ?"}
    E -- "Có" --> F["Giới hạn truy cập và rà soát định kỳ"]
    F --> E
    E -- "Không / đã hết hạn" --> G["Tạo quyết định xử lý hết hạn"]
    G --> H{"Có ngoại lệ giữ hợp lệ?"}
    H -- "Có" --> I["Giữ hạn chế, ghi căn cứ và lịch rà soát"]
    I --> H
    H -- "Không" --> J["Xóa hoặc ẩn danh theo phương án được duyệt"]
    J --> K["Kiểm chứng từng hệ thống và bên nhận"]
    K --> L["Ghi bằng chứng tối thiểu; đóng workflow"]
~~~

Sơ đồ giúp tổ chức công việc; sự kiện kết thúc mục đích, ngoại lệ và hành động phải phù hợp luật và thực tế. Không mặc định rằng việc giữ theo ngoại lệ có thể kéo dài vô hạn.

### 5.1. Các trạng thái nên tách

| Trạng thái | Ý nghĩa | Kiểm soát |
| --- | --- | --- |
| `active` | Dữ liệu đang phục vụ một hoặc nhiều mục đích còn hiệu lực. | Hạn chế dùng theo mục đích, phân quyền. |
| `expiry_scheduled` | Hạn xử lý đã xác định, chưa tới. | Giám sát job và thay đổi trigger. |
| `expired_pending_disposal` | Đã tới hạn, cần thực hiện xóa/ẩn danh/hạn chế. | Không tiếp tục dùng sai mục đích; ưu tiên xử lý. |
| `restricted_retention` | Giữ vì nghĩa vụ hoặc ngoại lệ hợp lệ, không còn dùng rộng. | Ghi lý do, quyền, thời hạn và người rà soát. |
| `disposal_in_progress` | Các hệ thống đang thực thi. | Theo dõi từng tác vụ và lỗi. |
| `disposal_verified` | Kết quả được xác minh trong phạm vi được duyệt. | Bằng chứng và quản lý bản sao còn tồn theo chính sách. |
| `exception_review_required` | Không thể quyết định/hoàn thành vì điều kiện chưa rõ. | Chuyển người có thẩm quyền, không tự bỏ qua. |

Một cờ `deleted=true` không đủ để diễn tả toàn bộ vòng đời và cũng **không chứng minh dữ liệu vật lý hay các bản sao đã được xử lý**.

## 6. Phân biệt các cách xử lý dữ liệu hết hạn

| Phương án | Ý nghĩa thực tế | Điểm cần lưu ý |
| --- | --- | --- |
| **Xóa logic/soft delete** | Ẩn hoặc đánh dấu không hoạt động trong ứng dụng. | Dữ liệu vẫn tồn tại; cần chính sách xử lý tiếp theo. |
| **Xóa vật lý** | Loại bản ghi hoặc đối tượng khỏi hệ thống theo khả năng kỹ thuật. | Có thể còn replica, snapshot, log hoặc backup. |
| **Ẩn danh hóa** | Biến dữ liệu thành dạng không còn nhận diện được trong bối cảnh đánh giá phù hợp. | Cần kiểm tra khả năng nhận diện lại; không chỉ bỏ tên. |
| **Giả danh hóa** | Thay định danh trực tiếp bằng mã hoặc phương thức liên kết khác. | Thường vẫn là dữ liệu cá nhân nếu có thể liên kết trở lại. |
| **Lưu trữ hạn chế** | Dữ liệu còn giữ vì mục đích/nghĩa vụ hợp lệ nhưng bị giới hạn sử dụng. | Không đồng nghĩa đã xóa; cần thời hạn và quyền riêng. |
| **Xóa khóa mã hóa/crypto-erasure** | Làm dữ liệu mã hóa không còn truy cập được thông qua hủy khóa phù hợp. | Chỉ hiệu quả nếu mô hình khóa, bản sao và khả năng khôi phục đáp ứng điều kiện. |
| **Aggregation/tổng hợp** | Tạo số liệu ở mức nhóm. | Nhóm nhỏ hoặc nguồn liên kết có thể vẫn tiết lộ cá nhân. |

Không được coi **soft delete là “xóa hoàn toàn”** khi dữ liệu còn có thể truy vấn bởi admin. Cũng không được dùng thuật ngữ “đã ẩn danh” khi hệ thống còn giữ khóa liên kết tới người cụ thể.

### 6.1. Khi nào xóa, khi nào ẩn danh?

Giả sử nhóm sản phẩm muốn biết số lượng khóa học đã hoàn thành theo tháng. Có thể chỉ cần giữ **số lượng tổng hợp ở mức không còn nhận diện phù hợp** thay vì giữ từng lịch sử học sau khi mục đích cá nhân kết thúc.

Nhưng phương án tổng hợp cũng cần xem kích thước nhóm, thuộc tính hiếm, thời gian và nguồn đối chiếu. Nếu còn khả năng nhận diện trong bối cảnh thực tế, dữ liệu vẫn cần quản trị như dữ liệu cá nhân.

### 6.2. Đừng dùng việc mã hóa để biện minh giữ vô hạn

Mã hóa khi lưu và khi truyền là biện pháp bảo mật quan trọng, nhưng **không tự giới hạn mục đích hoặc thời hạn**. Dữ liệu được mã hóa vẫn có thể là dữ liệu cá nhân; thời hạn và cơ chế hết hạn vẫn cần được xác định.

## 7. Bản đồ toàn bộ nơi dữ liệu có thể tồn tại

Một API DELETE chỉ ảnh hưởng một điểm lưu. *Privacy by Design* yêu cầu nhìn **đường đi và bản sao**.

| Nơi xử lý | Dữ liệu có thể tồn tại | Cơ chế cần cân nhắc |
| --- | --- | --- |
| Database nghiệp vụ | Hồ sơ, tiến độ, quan hệ, chứng nhận. | Xóa theo entity/mục đích, ràng buộc khóa, audit an toàn. |
| Object storage | Ảnh, video, bài tập, chứng cứ, file xuất. | Xóa đối tượng và phiên bản nếu phù hợp; kiểm tra link và CDN. |
| Cache và session | Hồ sơ đọc nhanh, token, dữ liệu tạm. | TTL phù hợp, invalidation, tránh tái nạp bản ghi đã hết hạn. |
| Search index | Nội dung, metadata, vector, định danh. | Xóa khỏi index và các bản sao/shard có liên quan. |
| Data warehouse/lake | Sự kiện, bảng dẫn xuất, snapshot phân tích. | Truy vết nguồn, xóa bản ghi liên quan, xem materialized view. |
| Queue/retry/dead-letter | Payload và tác vụ chưa chạy hoặc lỗi. | Giới hạn payload, TTL, xử lý job cũ sau quyết định xóa. |
| Log/trace/APM | IP, ID, URL, body, debug payload. | Thu tối thiểu từ đầu, hạn lưu riêng, che dữ liệu nhạy cảm. |
| Backup/snapshot | Bản sao theo thời điểm. | Vòng đời sao lưu, bảo vệ quyền, cơ chế tránh tái hiện khi restore. |
| Môi trường dev/test | Production copy hoặc dữ liệu lỗi. | Ưu tiên dữ liệu giả, quản lý ngoại lệ, xóa bản sao theo quy tắc. |
| Công cụ AI/vector store | Input, embedding, nhãn suy luận, lịch sử prompt. | Đánh giá mục đích/nguồn/bên nhận, khả năng xóa hay hạn chế phù hợp. |
| Nhà cung cấp bên ngoài | Email, phân tích, hỗ trợ, hạ tầng. | Điều kiện hợp đồng và xác nhận xử lý theo vai trò/nghĩa vụ. |
| Bản xuất thủ công | CSV, bảng tính, file đính kèm ticket. | Hạn chế export, truy vết, kênh quản lý và thời hạn cho bản sao. |

**Không phải mọi nơi đều có thao tác xóa tức thì giống nhau**, nhưng mỗi nơi cần có **kế hoạch xử lý hết hạn được đánh giá**, thay vì bị bỏ quên.

### 7.1. Bảng dữ liệu dẫn xuất không phải ngoài phạm vi

Bảng `course_recommendation_features` có thể chứa nhãn sở thích tạo từ lịch sử học tập. Khi mục đích lưu hồ sơ cá nhân kết thúc, cần đánh giá các **dữ liệu suy luận và kết quả dẫn xuất** liên quan, không chỉ bảng đầu vào.

Truy vết dữ liệu (*data lineage*) giúp xác định các luồng sử dụng và khả năng tạo lại dữ liệu đã xóa từ những bản sao nguồn còn tồn.

### 7.2. Bản sao không chính thức rất dễ bị quên

Nhân viên có thể xuất CSV để phân tích hoặc tải bản ghi lên công cụ AI hỗ trợ lập testcase. Nếu không kiểm soát các bản sao này, đội vận hành có thể **không biết dữ liệu đã đi đâu** khi tới hạn xóa. Vì vậy, thiết kế thời hạn cần kết hợp kiểm soát export, phân quyền, danh mục bên nhận, hướng dẫn môi trường thử nghiệm và quy trình kết thúc xử lý.

## 8. Kiến trúc cơ chế xóa đáng tin cậy

Không nên thiết kế xóa như một lệnh đồng bộ duy nhất giả định mọi hệ thống sẽ phản hồi ngay. Trong môi trường phân tán, việc xử lý có thể cần một **workflow được điều phối**, có kiểm soát lỗi, chạy lại và xác minh.

~~~mermaid
flowchart TD
    A["Trigger: hết hạn / kết thúc mục đích / yêu cầu quyền"] --> B["Tra policy, phạm vi và căn cứ"]
    B --> C{"Có ngoại lệ giữ hợp lệ?"}
    C -- "Có" --> D["Đánh dấu giữ hạn chế, ghi lý do và lịch xét lại"]
    C -- "Không" --> E["Tạo disposal case và mốc kiểm soát"]
    E --> F["Chặn tái tạo hoặc xử lý cho mục đích kết thúc"]
    F --> G["Giao tác vụ theo hệ thống"]
    G --> H["DB / object / search / cache"]
    G --> I["Warehouse / queue / log"]
    G --> J["Bên nhận / vendor"]
    H --> K["Thu kết quả và kiểm chứng"]
    I --> K
    J --> K
    K --> L{"Đủ bằng chứng theo phạm vi?"}
    L -- "Chưa" --> M["Retry, khắc phục hoặc chuyển chuyên trách"]
    M --> G
    L -- "Có" --> N["Ghi receipt tối thiểu và đóng workflow"]
    D --> O["Rà soát ngoại lệ khi hết điều kiện"]
    O --> B
~~~

Sơ đồ mô tả kiến trúc tham khảo, **không phải quy trình pháp lý bắt buộc**. Các ngoại lệ, thời hạn và người có thẩm quyền phải được xác định theo ngữ cảnh thực tế.

### 8.1. Tách quyết định xóa và tác vụ xóa

- **Decision:** mục đích nào kết thúc, dữ liệu nào cần xử lý, phần nào được giữ có hạn chế, dựa vào căn cứ nào.
- **Execution task:** hệ thống nào làm gì, với tham chiếu đối tượng nào, theo deadline nào.
- **Verification:** kết quả thực tế và ngoại lệ đã được kiểm chứng tới đâu.
- **Communication:** nếu có yêu cầu quyền, cá nhân được thông tin gì và vào lúc nào.

Không coi một phản hồi `HTTP 202 Accepted` của API là bằng chứng dữ liệu đã bị xóa; nó có thể chỉ xác nhận tác vụ được đưa vào hàng đợi.

### 8.2. Idempotency: chạy lại không gây hỏng

Một job xóa có thể lỗi mạng sau khi database đã xóa thành công. Hệ thống chạy lại phải không tạo bản ghi mới, không khôi phục dữ liệu cũ và không coi “không tìm thấy đối tượng” là lỗi cần lưu vô hạn.

Thiết kế idempotent nên dùng mã tác vụ, phiên bản quyết định và cơ chế xác nhận trạng thái. **Không cần lưu lại nội dung dữ liệu đã xóa** chỉ để chống chạy trùng.

### 8.3. Quản lý thứ tự giữa xóa và đồng bộ

Giả sử hệ thống nhận sự kiện:

~~~text
10:00  account_closed (version 5)
10:02  progress_deleted (version 5)
10:04  old_progress_update_replayed (version 3)
~~~

Nếu worker cũ vẫn ghi `progress_update` vào database, dữ liệu có thể tái xuất hiện. Cần cơ chế kiểm soát phiên bản/trạng thái đáng tin cậy, đánh dấu chặn tái tạo khi phù hợp và kiểm tra quyền xử lý tại thời điểm thực thi.

Không chỉ dựa vào timestamp do client tự gửi; đồng hồ thiết bị và thứ tự mạng có thể không đáng tin cậy.

### 8.4. Không để ngoại lệ “không còn bản ghi” thành lỗi vô hạn

Khi tác vụ xóa tìm thấy đối tượng đã bị xóa từ trước, có thể coi đó là kết quả đạt mục tiêu theo ngữ nghĩa idempotent **nếu đã kiểm chứng phạm vi và không còn dữ liệu dẫn xuất phải xử lý**. Không tự đánh dấu thành công mọi khi API trả 404 mà chưa xác định hệ thống nào là nguồn dữ liệu liên quan.

## 9. Thiết kế ở từng loại lưu trữ

### 9.1. Cơ sở dữ liệu quan hệ

Các câu hỏi cần trả lời:

- Khóa chính/khóa ngoại có cho phép xóa đúng phạm vi không?
- `ON DELETE CASCADE` có xóa cả dữ liệu cần giữ theo căn cứ khác không?
- Có trigger, change-data-capture (CDC) hoặc replica lưu thêm bản sao không?
- Một thao tác soft delete có cần job xóa vật lý tiếp theo không?
- Có materialized view, bảng audit hoặc bảng suy luận còn liên kết cá nhân không?
- Có thể làm việc theo batch để tránh khóa bảng và quá tải không?

Ví dụ lược đồ metadata đơn giản:

~~~sql
-- Ví dụ minh họa, không phải migration sản xuất.
CREATE TABLE learning_progress (
    learner_id       VARCHAR(64) NOT NULL,
    lesson_id        VARCHAR(64) NOT NULL,
    progress_percent INTEGER NOT NULL,
    updated_at       TIMESTAMP NOT NULL,
    expires_at       TIMESTAMP NULL,
    retention_rule_id VARCHAR(128) NOT NULL,
    PRIMARY KEY (learner_id, lesson_id)
);
~~~

Bảng có `expires_at` chỉ hỗ trợ truy vấn bản ghi tới hạn; vẫn phải có **quy trình xử lý ngoại lệ, kiểm soát dùng tiếp, xóa dẫn xuất và xác minh**. Không lưu một hạn sai vì giả định toàn bộ tiến độ hết hạn cùng lúc.

### 9.2. Object storage và versioning

Trong kho tệp có bật phiên bản, thao tác xóa có thể chỉ tạo **delete marker** hoặc ẩn phiên bản hiện hành, trong khi các phiên bản cũ vẫn tồn tại. Cần xác định chính sách phiên bản, vòng đời tệp, bucket replication, CDN và đường truy cập ngoài dự kiến.

Không hứa “tệp đã biến mất khỏi mọi nơi” nếu chưa kiểm tra các bản sao và các giới hạn kỹ thuật/căn cứ giữ lại thực tế.

### 9.3. Cache, CDN và session

TTL của cache hỗ trợ giảm thời gian tồn tại nhưng không tự đồng nghĩa với thời hạn xử lý dữ liệu ở hệ thống nguồn. Cần tránh cache sống quá lâu sau một quyết định xóa/hạn chế hợp lệ và tránh endpoint tạo lại dữ liệu đã hết hạn từ nguồn cũ.

### 9.4. Queue, retry và dead-letter queue

Một hàng đợi có thể chứa nguyên JSON người dùng, kể cả token hoặc hồ sơ cá nhân. Giảm payload từ đầu, ưu tiên tham chiếu tác vụ, đặt TTL khi phù hợp và kiểm soát job lỗi. Khi một mục đích bị dừng, worker cần kiểm tra trạng thái hiện tại trước khi thực thi, không chỉ tin trạng thái lúc enqueue.

### 9.5. Log và dữ liệu quan sát

Nếu đội phát triển ghi nguyên request body vào log, mỗi thao tác của người dùng có thể tạo ra bản sao không được dự kiến. Nên **ngăn thu thập thừa ngay từ nguồn**: log mã lỗi, route, thời gian, correlation ID phù hợp thay vì tên, email, nội dung bài tập hoặc token.

Trong những trường hợp log thực sự cần cho an ninh/điều tra, xác định **mục đích, trường cần thiết, quyền xem và thời hạn riêng**. Không tự xóa bằng chứng phải bảo quản hợp pháp, nhưng cũng không mặc định giữ mọi log vô thời hạn.

### 9.6. Warehouse và dữ liệu phân tích

Data lake có thể có bảng nguồn, staging, bản tạm, partition, dataset cho mô hình và dashboard được xuất ra. Cần theo dõi **nguồn, biến đổi, mã định danh, khả năng liên kết, dữ liệu suy luận và phụ thuộc**.

Nếu một nguồn bị xóa vì kết thúc mục đích, job phân tích không nên âm thầm tái nhập bản sao từ kho khác cho cùng mục đích đã kết thúc.

## 10. Backup và khôi phục: tránh làm sống lại dữ liệu

### 10.1. Backup không giống database hoạt động

Một số cơ chế sao lưu không hỗ trợ xóa riêng từng bản ghi mà vẫn giữ tính toàn vẹn bản sao hoặc khả năng phục hồi. Điều này cần được đánh giá trong thiết kế:

- Backup có lịch hết hạn riêng phù hợp và hạn chế truy cập.
- Dữ liệu trong backup không được sử dụng cho mục đích vận hành thường ngày.
- Quy trình restore phải **tái áp dụng các quyết định xóa/hạn chế phát sinh sau thời điểm backup** trước khi đưa hệ thống trở lại phục vụ, khi cần.
- Kiểm soát bản backup được sao chép sang môi trường thử nghiệm.
- Ghi nhận ai khôi phục, điều gì được kiểm tra và phần nào còn rủi ro.
- Không gọi “đã xóa khỏi mọi bản sao” khi bản backup còn dữ liệu có khả năng phục hồi.

### 10.2. Tombstone hoặc danh sách quyết định xóa

Trong một số kiến trúc, cần lưu thông tin tối thiểu kiểu **“đối tượng hoặc dữ liệu theo mục đích này không được tái tạo”** để xử lý đồng bộ trễ hoặc restore. Có thể dùng tombstone hoặc nhật ký quyết định có kiểm soát.

Nhưng **tombstone cũng có thể là dữ liệu cá nhân** nếu liên kết được đến một người. Nó phải có căn cứ, mục đích, mức thông tin tối thiểu, phân quyền và thời hạn riêng; không phải kho ID được giữ mãi và dùng lại cho marketing.

### 10.3. Kiểm thử diễn tập restore

Đừng chỉ kiểm tra “backup khôi phục thành công”. Hãy kiểm tra:

1. Có phục hồi bản ghi đã hết hạn hoặc bị xóa không?
2. Các quyết định xóa sau mốc backup có được nạp lại và áp dụng trước khi mở quyền truy cập không?
3. Cache, queue và search index có tái tạo từ snapshot cũ không?
4. Nhà cung cấp hoặc pipeline CDC có gửi lại dữ liệu cũ không?
5. Có bằng chứng khắc phục và giới hạn rủi ro chưa xử lý không?

## 11. Nhà cung cấp và luồng chia sẻ dữ liệu

Một tổ chức có thể không trực tiếp kiểm soát toàn bộ hạ tầng. Điều đó không làm các yêu cầu quản trị thời hạn biến mất; cần xác định **vai trò và trách nhiệm theo từng quan hệ xử lý**.

Trước khi ký tích hợp hoặc gửi dữ liệu, hãy hỏi:

1. Nhà cung cấp nhận những trường nào và phục vụ mục đích gì?
2. Họ có dùng dữ liệu vì mục đích riêng hoặc cho bên phụ không?
3. Cơ chế và thời hạn xóa/trả dữ liệu sau khi kết thúc dịch vụ là gì?
4. Họ có queue, log, backup, dữ liệu huấn luyện hoặc hệ thống phụ nào chứa dữ liệu không?
5. Có API hoặc quy trình yêu cầu xử lý từng đối tượng theo quyền hợp lệ không?
6. Bằng chứng nào đủ để tổ chức biết việc xóa đã thực hiện trong phạm vi cần?
7. Điều kiện chuyển dữ liệu sang khu vực pháp lý khác và nghĩa vụ liên quan là gì?
8. Nếu bên nhận không thể xóa ngay, tổ chức xử lý ngoại lệ và thông tin cho người liên quan thế nào?

**Một điều khoản “nhà cung cấp sẽ xóa dữ liệu khi kết thúc hợp đồng” không thay thế việc kiểm tra khả năng thực thi và các bản sao thực tế**.

### 11.1. Mô hình trạng thái tác vụ nhà cung cấp

| Trạng thái | Ý nghĩa |
| --- | --- |
| `request_queued` | Chưa gửi hoặc đang chờ gửi yêu cầu. |
| `request_sent` | Yêu cầu được gửi nhưng chưa xác nhận. |
| `acknowledged` | Bên nhận xác nhận đã tiếp nhận. |
| `processing` | Bên nhận đang xử lý. |
| `completed_reported` | Bên nhận báo hoàn thành trong phạm vi nêu. |
| `verified` | Bằng chứng xác minh phù hợp đã có. |
| `failed_or_exception` | Lỗi hoặc phần cần giải quyết thêm. |

Không gộp `request_sent` với `verified`. Việc một hệ thống trả kết quả thành công trên API còn phải được hiểu đúng theo ngữ nghĩa của API.

## 12. Yêu cầu xóa của chủ thể dữ liệu và thời hạn đã định

Một yêu cầu xóa hợp lệ có thể đến **trước ngày hết hạn theo lịch**. Ngược lại, dữ liệu có thể tự hết hạn mà không cần người dùng gửi yêu cầu. Hai cơ chế liên hệ nhưng không thay thế nhau.

### 12.1. Hai nguồn kích hoạt

| Nguồn | Sự kiện khởi tạo | Điều cần đánh giá |
| --- | --- | --- |
| **Policy-driven expiration** | Mục đích kết thúc hoặc tới mốc giữ đã định. | Quy tắc, ngoại lệ, tập dữ liệu/luồng cần xử lý. |
| **Rights-driven erasure request** | Chủ thể gửi yêu cầu xóa theo quyền áp dụng. | Xác minh tương xứng, phạm vi quyền, ngoại lệ, thời hạn phản hồi và quyết định. |

Không tự giả định mọi yêu cầu xóa đều được đáp ứng toàn phần; có thể có nghĩa vụ giữ một phần dữ liệu hợp lệ. Nhưng cũng không dùng lý do “policy chưa tới hạn” để từ chối xem xét một quyền xóa mà pháp luật cho phép.

### 12.2. Workflow quyền phải liên kết disposal workflow

Khi có quyết định xóa một phạm vi dữ liệu, hồ sơ quyền có thể tạo **disposal case** liên kết với:

- Mã chủ thể hoặc tập bản ghi.
- Loại dữ liệu và mục đích được xét.
- Hệ thống và bên nhận cần xử lý.
- Ngoại lệ đã được xác định.
- Thời hạn pháp lý và các hạn tác vụ nội bộ.
- Bằng chứng thực thi và kết quả kiểm chứng.
- Nội dung phản hồi đúng với những gì đã làm.

Không đóng yêu cầu quyền chỉ vì nút xóa trên UI đổi trạng thái.

### 12.3. Rút lại sự đồng ý và phản đối

Rút lại sự đồng ý hoặc phản đối hợp lệ có thể yêu cầu **ngừng một mục đích xử lý**, nhưng không tự động có nghĩa mọi dữ liệu của cá nhân phải được xóa. Tổ chức cần phân biệt các mục đích còn căn cứ độc lập và dữ liệu đã được chuyển tới luồng bị dừng.

Ví dụ: người học không muốn nhận marketing, nhưng email vẫn có thể cần cho xác thực tài khoản; một trạng thái không liên hệ tối thiểu có thể cần được quản trị riêng để tránh gửi lại theo căn cứ áp dụng. Không được tận dụng dữ liệu giữ lại đó để tiếp tục marketing theo cách khác.

## 13. Ngoại lệ giữ lại và legal hold

### 13.1. Ngoại lệ không phải nút “bỏ qua xóa” vô hạn

Trong một số trường hợp, tổ chức có thể phải giữ dữ liệu để đáp ứng nghĩa vụ pháp lý, giải quyết tranh chấp hoặc những mục đích có căn cứ khác. **Phạm vi được giữ phải được xác định rõ và hạn chế đúng hoạt động**.

Hồ sơ ngoại lệ nên ghi:

- Tập dữ liệu hoặc loại bản ghi liên quan.
- Căn cứ và sự kiện khởi phát.
- Mục đích giữ và những mục đích **không còn được phép sử dụng**.
- Người có thẩm quyền phê duyệt.
- Phạm vi quyền truy cập và biện pháp bảo vệ.
- Sự kiện kết thúc hoặc lịch rà soát lại.
- Cách xử lý dữ liệu khi ngoại lệ kết thúc.
- Bằng chứng và giới hạn thông tin người được liên hệ nhận được khi cần.

### 13.2. Giữ hạn chế phải thực sự hạn chế

Nếu dữ liệu được giữ làm chứng cứ nhưng vẫn xuất hiện trong hệ thống gợi ý, email marketing hoặc báo cáo người dùng, thì trạng thái “legal hold” có thể chỉ là nhãn mà không có kiểm soát thực chất.

Có thể cần chuyển dữ liệu sang vùng truy cập hẹp, chặn xử lý ngoài mục đích hoặc tách trường chứng cứ tối thiểu khỏi hồ sơ sử dụng thường ngày. Cách chọn phụ thuộc luật, nghiệp vụ và kiến trúc.

### 13.3. Khi ngoại lệ hết hiệu lực

Việc hết một vụ tranh chấp hoặc hết nghĩa vụ giữ có thể kích hoạt **đánh giá lại và xóa** nếu không còn mục đích/căn cứ khác. Không để hồ sơ giữ hạn chế trôi vào trạng thái “không bao giờ kiểm tra lại”.

## 14. Privacy by Default: giảm rủi ro trước cả khi cần xóa

Một cơ chế xóa tốt không bù đắp được việc thu quá nhiều dữ liệu không cần thiết.

### 14.1. Chỉ thu những gì tính năng cần

Nếu chỉ muốn lưu vị trí bài đang học, API có thể chỉ cần mã bài và trạng thái, còn tài khoản được xác định từ phiên đã xác thực. Không nên gửi thêm ngày sinh, vị trí GPS hoặc lịch sử từng click chỉ vì frontend đang giữ sẵn những trường đó.

### 14.2. Giảm độ chi tiết và tần suất

Muốn đo lỗi phát video có thể cần mã lỗi, loại thiết bị và thời điểm ở mức phù hợp, không nhất thiết cần bản ghi chi tiết mọi thao tác của từng người. Dữ liệu ít hơn sẽ **ít cần phải xóa và bảo vệ hơn**.

### 14.3. Tránh sao chép dữ liệu không cần thiết

Không đưa nguyên request body vào log, job queue hay công cụ AI nếu chỉ cần mã tác vụ. Không xuất dữ liệu production sang môi trường dev/test khi có thể dùng dữ liệu giả hoặc bản giảm nhận diện phù hợp.

### 14.4. Đặt mặc định an toàn

- Dữ liệu tạm nên có TTL tương xứng, không mặc định vô hạn.
- Quyền truy cập mới không tự bao gồm dữ liệu cũ ngoài mục đích.
- Tệp tải lên cần hạn kích thước, danh mục và thời hạn phù hợp.
- Tính năng phân tích/AI mới không tự kế thừa mọi nguồn dữ liệu đang có.
- Mỗi nơi lưu phải có chủ sở hữu và quy tắc xử lý hết hạn.

## 15. Mẫu dữ liệu quản trị cho workflow xóa

### 15.1. Hồ sơ quyết định

~~~json
{
  "disposal_case_id": "DISP-DEMO-006",
  "trigger": {
    "type": "policy_expiry",
    "source_ref": "learning-progress-retention-v1"
  },
  "subject_ref": "TEST-LEARNER-092",
  "purpose_ids": ["resume-learning"],
  "data_categories": ["learning-progress"],
  "assessment": {
    "status": "approved_for_disposal",
    "legal_basis_review_ref": "DEMO-REVIEW-12",
    "exceptions": []
  },
  "created_at": "2026-11-30T09:00:00+07:00",
  "overall_status": "in_progress",
  "example_only": true
}
~~~

Dữ liệu là giả lập; một hồ sơ thật phải bảo đảm **quyết định đã được xem xét hợp lệ**, còn việc lưu tham chiếu người học và lịch sử xóa cần có mục đích, quyền và thời hạn tương ứng.

### 15.2. Tác vụ theo hệ thống

~~~json
{
  "task_id": "DISP-DEMO-006-DB",
  "disposal_case_id": "DISP-DEMO-006",
  "target_system": "learning-primary-db",
  "operation": "remove_expired_learning_progress",
  "object_ref": "SECURE-LOOKUP-REFERENCE",
  "idempotency_key": "DISP-DEMO-006:learning-primary-db:v1",
  "status": "queued",
  "attempts": 0,
  "result_ref": null,
  "verified_at": null
}
~~~

Không đặt email, tên, nội dung bài tập hoặc ảnh giấy tờ vào hàng đợi điều phối nếu **chỉ cần một tham chiếu an toàn**. Mã idempotency và tham chiếu cũng có thể liên kết đến cá nhân, cần kiểm soát phù hợp.

### 15.3. Receipt tối thiểu sau xử lý

~~~yaml
disposal_receipt_id: DISP-RECEIPT-DEMO-006
disposal_case_id: DISP-DEMO-006
completed_at: "2026-12-01T10:00:00+07:00"
verified_scope:
  - learning-primary-db
  - progress-cache
  - approved-analytics-derivatives
remaining_exceptions: []
backup_handling_ref: controlled-backup-expiry-and-restore-policy
verification_method: approved_checks_without_retaining_deleted_values
owner: data-operations
status: example_only
~~~

Receipt cho biết **phạm vi đã kiểm chứng**, không chứng minh mọi bản sao trên thế giới đã biến mất. Phải phản ánh đúng các hệ thống được xét và những phần còn tồn theo quy tắc phù hợp.

## 16. Tự động hóa cơ chế hết hạn

### 16.1. Nên tự động hóa phần nào?

- Phát hiện bản ghi đã tới hạn theo quy tắc đã được duyệt.
- Tạo tác vụ xử lý và chặn những luồng dùng tiếp không được phép.
- Giao việc theo danh mục hệ thống và người phụ trách.
- Nhắc trước hạn, phân loại quá hạn và leo thang.
- Chạy tác vụ xóa/hạn chế đã được xác định đúng phạm vi.
- Thu trạng thái, kiểm tra lỗi, retry và xác minh.
- Phát hiện dữ liệu đã hết hạn bị tái tạo từ đồng bộ/restore.
- Tạo số liệu tổng hợp về tồn đọng và hiệu quả vận hành.

**Không tự dùng AI hoặc một cron job để quyết định ngoại lệ pháp lý** khi dữ liệu có tranh chấp, nghĩa vụ giữ hoặc yêu cầu quyền chưa được đánh giá.

### 16.2. Pseudocode xác định bản ghi cần xử lý

~~~typescript
type RetentionState =
  | "active"
  | "expired"
  | "restricted"
  | "review_required";

function assessRetention(input: {
  nowMs: number;
  expiresAtMs: number | null;
  holdApproved: boolean;
  policyResolved: boolean;
}): RetentionState {
  // expiresAtMs phải được tính từ quy tắc đã được đánh giá.
  if (!input.policyResolved || input.expiresAtMs === null) {
    return "review_required";
  }
  if (input.holdApproved) return "restricted";
  if (input.nowMs >= input.expiresAtMs) return "expired";
  return "active";
}
~~~

Hàm minh họa chỉ **phân loại theo thông tin đã được xác định**. Hệ thống thật phải kiểm tra phạm vi ngoại lệ, ngày hết hiệu lực, quyền xử lý và loại dữ liệu. Đặc biệt, `holdApproved` không được tự coi là quyền giữ mọi dữ liệu vô hạn.

### 16.3. Tác vụ cần trạng thái rõ ràng

| Trạng thái | Ý nghĩa |
| --- | --- |
| `scheduled` | Đã nhận diện dữ liệu cần xử lý vào thời điểm phù hợp. |
| `queued` | Tác vụ đang chờ worker. |
| `executing` | Worker đang xử lý. |
| `processed_reported` | Hệ thống báo đã thực hiện trong phạm vi nêu. |
| `verified` | Kết quả đã được kiểm tra phù hợp. |
| `retryable_failure` | Lỗi tạm thời, cần retry có giới hạn và cảnh báo. |
| `non_retryable_failure` | Cần người xử lý, không lặp vô hạn. |
| `exception_review` | Phát sinh ngoại lệ hoặc phạm vi chưa rõ. |

Không dùng một trạng thái `success` duy nhất nếu mục tiêu là kiểm chứng cả database, queue, cache, dữ liệu dẫn xuất và bên nhận.

## 17. Kiểm thử cơ chế xóa trước khi phát hành

### 17.1. Kiểm thử chức năng và trường hợp biên

| Test case | Điều cần chứng minh |
| --- | --- |
| Bản ghi chưa hết hạn | Không bị xóa sai khi còn mục đích và căn cứ giữ. |
| Bản ghi đúng lúc hết hạn | Được đưa vào luồng xử lý theo quy tắc, không dùng sai mục đích. |
| Mốc tính từ sự kiện kết thúc | Không bị gia hạn vô tình bởi heartbeat hoặc job nền. |
| Một dữ liệu phục vụ hai mục đích | Ngừng đúng mục đích đã kết thúc, giữ phần có căn cứ độc lập phù hợp. |
| Legal hold hợp lệ | Giữ đúng phạm vi, bị hạn chế sử dụng, có trigger rà soát. |
| Hết ngoại lệ giữ | Được đánh giá lại và xử lý khi không còn căn cứ. |
| Database xóa thành công nhưng cache còn | Không tiếp tục hiển thị hoặc tái tạo dữ liệu trái phạm vi. |
| Queue có sự kiện cũ | Worker không ghi lại bản ghi đã được xóa theo quyết định hợp lệ. |
| Retry cùng một tác vụ | Không gây lỗi không cần thiết hoặc tái tạo dữ liệu. |
| Object storage versioning | Không chỉ tạo delete marker mà bỏ quên phiên bản thuộc phạm vi xử lý. |
| Data warehouse có bản dẫn xuất | Theo lineage và xử lý bảng, chỉ số, dữ liệu suy luận liên quan. |
| Nhà cung cấp báo HTTP 202 | Không coi là đã xóa trước khi có kết quả/kiểm chứng phù hợp. |
| Khôi phục backup cũ | Các quyết định xóa/hạn chế được tái áp dụng trước khi mở phục vụ khi cần. |
| Yêu cầu xóa hợp lệ đến trước TTL | Không từ chối tự động chỉ vì policy chưa tới hạn. |
| Tính toán hạn qua múi giờ/ngày nghỉ | Theo đúng cách tính của quy tắc được duyệt. |
| Job thất bại nhiều lần | Có cảnh báo, chủ sở hữu, cách khắc phục và không mất lịch sử. |

### 17.2. Kiểm thử bằng dữ liệu giả trước

Ưu tiên dữ liệu giả với những quan hệ và tình huống đủ đại diện: tài khoản có nhiều mục đích, file nhiều phiên bản, job retry, đối tác phản hồi chậm, bản sao backup và dữ liệu tổng hợp nhóm nhỏ. Không dùng hồ sơ cá nhân thật chỉ để dễ dựng testcase khi chưa có căn cứ và biện pháp phù hợp.

### 17.3. Chỉ test “không tìm thấy” là chưa đủ

Một truy vấn ứng dụng trả về rỗng có thể do soft delete hoặc quyền lọc. Kiểm thử phải đối chiếu **nguồn lưu, dữ liệu dẫn xuất và những điểm liên quan** trong phạm vi có thể kiểm chứng, không chỉ giao diện.

## 18. Giám sát, KPI và cảnh báo

### 18.1. Những chỉ số đáng quan tâm

- **Tỷ lệ tập dữ liệu có policy giữ và người chịu trách nhiệm.**
- **Tỷ lệ nguồn/bên nhận đã có cơ chế xóa hoặc xử lý hết hạn.**
- **Số bản ghi quá hạn còn tồn theo policy được xác định.**
- **Độ trễ từ `expires_at` đến lúc xử lý và lúc kiểm chứng.**
- **Tỷ lệ job xóa lỗi, retry, bị chặn hoặc phải xem ngoại lệ.**
- **Số ngoại lệ giữ hạn chế quá kỳ rà soát.**
- **Tỷ lệ bên nhận phản hồi và xác minh xử lý đúng phạm vi.**
- **Số trường hợp dữ liệu xuất hiện lại sau đồng bộ/restore.**
- **Tỷ lệ yêu cầu quyền có kết quả thực thi được kiểm chứng trong phạm vi.**
- **Số luồng dữ liệu chưa gắn được mục đích hoặc thời hạn.**

Đừng chỉ đo “số dòng đã xóa”. Xóa nhanh nhưng sai phạm vi có thể làm mất dữ liệu cần giữ hợp pháp; ngược lại, xóa khỏi một bảng nhưng để lại bản sao có thể làm báo cáo trông tốt mà rủi ro vẫn còn.

### 18.2. Các bảng theo dõi vận hành

| Nhóm | Hành động |
| --- | --- |
| Hết hạn, đang chờ xóa | Phân công và chạy theo chính sách. |
| Xóa báo thành công, chưa kiểm chứng | Kiểm tra các nguồn liên quan. |
| Quá hạn xử lý | Leo thang và xử lý nguyên nhân. |
| Chờ nhà cung cấp | Nhắc và yêu cầu kết quả rõ phạm vi. |
| Ngoại lệ cần rà soát | Kiểm tra căn cứ, ngày kết thúc và quyền sử dụng. |
| Data lineage thiếu | Hoàn thiện inventory/map, không tự tuyên bố đã xóa mọi nơi. |
| Bản ghi tái xuất hiện | Chặn luồng nguồn, kiểm tra restore/replay. |

### 18.3. Cảnh báo phải tối thiểu hóa dữ liệu

Một cảnh báo nội bộ có thể chứa mã tác vụ, hệ thống, nhóm dữ liệu, thời điểm, trạng thái và liên kết an toàn. **Không đưa nguyên email, giấy tờ, bài tập hoặc bản ghi nhạy cảm vào kênh chat rộng** chỉ để nhắc job xóa chậm.

## 19. Phân công trách nhiệm

| Vai trò | Trách nhiệm điển hình | Bằng chứng |
| --- | --- | --- |
| Chủ sản phẩm/nghiệp vụ | Định nghĩa mục đích và sự kiện kết thúc nhu cầu. | Hồ sơ mục đích, yêu cầu tính năng, lý do giữ. |
| Quyền riêng tư/pháp lý | Đánh giá luật áp dụng, thời hạn, quyền xóa và ngoại lệ. | Quyết định, căn cứ, điều kiện rà soát. |
| Quản trị dữ liệu | Duy trì inventory, lineage và retention registry. | Danh mục nguồn, bảng dẫn xuất, mối liên kết. |
| Kỹ sư backend/data | Gắn policy với bản ghi, triển khai job, trạng thái và API. | Cấu hình, mã, kiểm thử, chứng cứ chạy job. |
| Bảo mật | Phân quyền vùng giữ, mã hóa, log và bảo vệ workflow. | Rà soát quyền, kết quả kiểm soát. |
| Vận hành/SRE | Theo dõi job, lỗi, backup, restore và cảnh báo. | Dashboard, biên bản xử lý lỗi, diễn tập restore. |
| Quản lý nhà cung cấp | Xác định trách nhiệm và bằng chứng xóa ở bên nhận. | Điều khoản/hồ sơ đối tác, xác nhận xử lý. |
| Nhóm xử lý quyền chủ thể | Liên kết yêu cầu xóa với quyết định và phản hồi. | Hồ sơ yêu cầu, thời hạn, kết quả thực thi. |
| QA/kiểm toán nội bộ | Kiểm tra tình huống biên và đối chiếu thực tế. | Test case, kết quả kiểm chứng, phát hiện khắc phục. |

Cơ cấu tổ chức có thể khác, nhưng **không nên để job tự chạy nhiều năm mà không ai biết policy, mục đích và hệ thống nào nó đang áp dụng**.

## 20. Tình huống xuyên suốt: đóng tài khoản học tập

### 20.1. Bối cảnh

Nền tảng có một người học giả lập, mã `TEST-LEARNER-092`. Người này:

- Có tài khoản đăng nhập.
- Đã hoàn thành một số khóa học.
- Có tiến độ ở bài đang dở.
- Đã gửi ticket hỗ trợ có ảnh chụp lỗi.
- Từng nhận bản tin khóa học.
- Có sự kiện học trong kho phân tích và một số bản sao backup.

Người học yêu cầu **đóng tài khoản và xóa dữ liệu cá nhân trong phạm vi quyền áp dụng**. Hệ thống hiện tại chỉ đặt `account.active=false`.

### 20.2. Vì sao trạng thái “inactive” chưa đủ?

Bản ghi tài khoản, tiến độ, file, dữ liệu suy luận, danh sách gửi tin và log có thể vẫn tồn tại và tiếp tục được sử dụng. Ngay cả khi người học không đăng nhập được, dữ liệu trong hệ thống vẫn có thể liên hệ đến họ.

**Khóa tài khoản là hành động chức năng; xử lý xóa cần một quyết định riêng về dữ liệu, mục đích, ngoại lệ và bản sao.**

### 20.3. Ma trận đánh giá theo loại dữ liệu

| Dữ liệu | Mục đích trước đây | Hướng đánh giá tại thời điểm đóng |
| --- | --- | --- |
| Hồ sơ đăng nhập | Cho phép truy cập tài khoản. | Có còn cần giữ phần nào do nghĩa vụ hoặc lý do phù hợp không? |
| Vị trí bài đang học | Tiếp tục bài dở. | Mục đích có thể đã kết thúc; đối chiếu policy và quyền. |
| Chứng cứ hoàn thành | Xác nhận khóa đã học. | Có nghĩa vụ/căn cứ giữ một phần trong thời hạn xác định không? |
| Tệp ảnh hỗ trợ | Chẩn đoán lỗi. | Ticket đã kết thúc, ảnh còn cần không, có dữ liệu người thứ ba không? |
| Email marketing | Gửi quảng bá. | Xử lý quyền/lựa chọn, bên nhận và trạng thái tránh liên hệ lại khi có căn cứ. |
| Analytics | Đánh giá tính năng hoặc gợi ý. | Có dữ liệu cấp cá nhân/dẫn xuất nào còn nằm trong phạm vi xóa/hạn chế? |
| Log an ninh | Bảo vệ và điều tra sự cố. | Thời hạn/căn cứ riêng, giới hạn truy cập, ngoại lệ cần xét. |
| Backup | Khôi phục dịch vụ. | Vòng đời backup và cơ chế tránh hồi sinh dữ liệu. |

Không thể điền “xóa” hoặc “giữ” cho mọi dòng khi chưa biết **quy định, hồ sơ mục đích và dữ liệu thực tế**.

### 20.4. Thiết kế workflow

1. **Tiếp nhận quyền:** ghi mốc nhận, loại yêu cầu và phạm vi; xác minh tương xứng.
2. **Đối chiếu chính sách:** xác định căn cứ, mục đích, thời hạn và ngoại lệ cho từng loại dữ liệu.
3. **Ngừng luồng không còn căn cứ:** chặn các tác vụ gửi tin, phân tích hoặc đồng bộ bị ảnh hưởng theo quyết định.
4. **Lập disposal case:** danh mục đối tượng cần xóa/ẩn danh, hệ thống và bên nhận.
5. **Thực thi theo hệ thống:** database, file, index, cache, warehouse, queue và đối tác trong phạm vi.
6. **Kiểm tra backup/restore:** ghi phương án xử lý, không để trạng thái cũ quay lại sau khôi phục.
7. **Kiểm chứng:** xác nhận kết quả từng nguồn; ghi trường hợp chưa thể xử lý và lý do.
8. **Phản hồi:** thông báo đúng hoạt động đã hoàn thành, dữ liệu còn giữ hợp lệ và kênh liên hệ theo nghĩa vụ.
9. **Giám sát:** theo dõi ngoại lệ, hạn backup và tác vụ còn lại đến khi kết thúc phù hợp.

### 20.5. Tình huống lỗi: một worker làm dữ liệu quay lại

Sau khi tiến độ bị xóa, worker đồng bộ offline gửi `lesson_progress_updated` được tạo từ trước khi đóng tài khoản. Backend xử lý sự kiện như dữ liệu mới và ghi lại tiến độ.

**Giải pháp thiết kế:** kiểm tra trạng thái/mục đích còn hiệu lực và phiên bản quyết định tại thời điểm xử lý, không để event cũ tạo lại dữ liệu đã bị xử lý theo quyết định có hiệu lực. Thiết kế phải tính tới **retry, replay, worker chạy muộn và sự kiện không có thứ tự**.

### 20.6. Tình huống lỗi: bản sao lưu được khôi phục

Một sự cố hạ tầng khiến hệ thống restore dữ liệu từ bản sao trước khi tài khoản được đóng. Nếu không áp dụng lại quyết định xử lý, tài khoản và lịch sử học có thể xuất hiện trở lại.

**Giải pháp thiết kế:** có nguồn quyết định xóa/hạn chế được quản lý an toàn, có quy trình restore kiểm tra và áp dụng lại các quyết định cần thiết trước khi mở truy cập. Diễn tập restore phải bao gồm testcase quyền riêng tư, không chỉ khả năng khôi phục dịch vụ.

### 20.7. Kết quả cần báo cho người học

Không nên chỉ viết “Chúng tôi đã xóa mọi thứ” nếu còn một số bản ghi phải giữ theo nghĩa vụ hoặc backup đang trong vòng đời được kiểm soát. Phản hồi phù hợp cần nêu **phạm vi đã xử lý**, thông tin về phần tiếp tục giữ/hạn chế theo điều kiện áp dụng và kênh thực hiện quyền hoặc đặt câu hỏi.

## 21. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “Mọi dữ liệu giữ 30 ngày” mà không đánh giá. | Có thể xóa quá sớm hoặc giữ quá lâu so với mục đích/nghĩa vụ. | Quy tắc theo mục đích, loại dữ liệu và luật áp dụng. |
| “Đã có nút Delete là đủ.” | Chỉ xóa một nguồn hoặc soft delete. | Thiết kế workflow đa hệ thống và kiểm chứng. |
| “Bản ghi ẩn là đã xóa.” | Dữ liệu vẫn đọc được ở hệ thống khác hoặc bởi admin. | Phân biệt soft delete, xóa vật lý và xử lý bản sao. |
| “Dữ liệu đã băm ID nên không còn cá nhân.” | Có thể liên kết lại bằng khóa hoặc dữ liệu bổ trợ. | Đánh giá ẩn danh hóa thật sự; quản trị giả danh hóa. |
| “Có mã hóa thì giữ bao lâu cũng được.” | Bảo mật không thay thế giới hạn lưu giữ. | Gắn TTL và xử lý hết hạn theo policy. |
| “Dùng trường last_activity tự động gia hạn.” | Heartbeat có thể làm bản ghi không bao giờ hết hạn. | Định nghĩa sự kiện có ý nghĩa. |
| “Xóa bảng chính là xong.” | Log, index, warehouse, queue và backup còn dữ liệu. | Data mapping, lineage, tác vụ theo nguồn. |
| “Xóa trên object storage luôn xóa mọi phiên bản.” | Versioning/replica có thể còn bản cũ. | Kiểm tra phiên bản, lifecycle và bản sao. |
| “HTTP 202 nghĩa là xóa xong.” | Tác vụ có thể mới vào hàng đợi. | Theo dõi trạng thái và kiểm chứng. |
| “Nhà cung cấp chịu trách nhiệm toàn bộ.” | Tổ chức có thể không quản lý được nghĩa vụ và phản hồi. | Xác định vai trò, điều kiện và bằng chứng phối hợp. |
| “Xóa ngay mọi dữ liệu khi có yêu cầu.” | Có thể xóa chứng cứ phải giữ hợp pháp hoặc bỏ qua ngoại lệ. | Đánh giá quyền và căn cứ theo loại dữ liệu. |
| “Legal hold là giữ mãi.” | Ngoại lệ không có hạn kiểm tra và dữ liệu bị dùng sai. | Giữ hạn chế, có chủ sở hữu, kỳ rà soát và điểm kết thúc. |
| “Backup phục hồi là xong.” | Khôi phục dữ liệu đã xóa hoặc trạng thái cũ. | Quy trình tái áp dụng quyết định sau restore. |
| “Tài liệu nói đã ẩn danh nên không cần xem công nghệ.” | Có thể vẫn nhận diện hoặc tái nhận diện. | Kiểm tra kỹ thuật và bối cảnh trước kết luận. |
| “Càng nhiều dòng xóa càng tốt.” | Có thể xóa nhầm dữ liệu cần giữ, không đo bản sao sót. | KPI theo kết quả đúng phạm vi và mức kiểm chứng. |

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một chính sách “xóa tất cả sau 30 ngày” không đủ?

**Gợi ý:** Mỗi dữ liệu/mục đích có nhu cầu và nghĩa vụ khác nhau. Cần xác định trigger, hạn/tiêu chí, ngoại lệ và nơi lưu thực tế.

**Câu 2.** Có thể coi `deleted=true` là đã xóa hoàn toàn không?

**Gợi ý:** Không mặc nhiên. Soft delete có thể chỉ ẩn bản ghi trong UI; cần xem dữ liệu vật lý, bản sao, hệ thống phụ và phạm vi quyết định.

**Câu 3.** Nếu người dùng ngừng nhận marketing nhưng vẫn giữ tài khoản, nên xử lý email như thế nào?

**Gợi ý:** Tách mục đích marketing và tài khoản; dừng/giới hạn cách dùng bị ảnh hưởng theo điều kiện áp dụng, không tự xóa hoặc tiếp tục mọi mục đích.

**Câu 4.** Tại sao không nên dùng heartbeat SDK làm mốc gia hạn giữ hồ sơ?

**Gợi ý:** Sự kiện tự động có thể tiếp tục dù người dùng không còn dùng tính năng, khiến dữ liệu không hết hạn.

**Câu 5.** Một API xóa trả HTTP 202. Điều đó có chứng minh đã xóa không?

**Gợi ý:** Không. Có thể chỉ báo tác vụ đã được chấp nhận; cần theo dõi thực thi và kiểm chứng theo phạm vi.

**Câu 6.** Dữ liệu đã xóa từ database nhưng còn trong search index và bảng phân tích. Nguyên nhân thiết kế là gì?

**Gợi ý:** Thiếu bản đồ dữ liệu/lineage và điều phối xử lý tại các nguồn dẫn xuất; phải kiểm chứng toàn tuyến.

**Câu 7.** Giả danh hóa có phải ẩn danh hóa không?

**Gợi ý:** Không. Nếu còn khả năng liên kết về cá nhân, dữ liệu vẫn cần bảo vệ như dữ liệu cá nhân theo bối cảnh.

**Câu 8.** Khi khôi phục backup cũ, làm sao ngăn bản ghi đã xóa xuất hiện lại?

**Gợi ý:** Giữ nguồn quyết định có kiểm soát, tái áp dụng quyết định sau restore khi cần, kiểm tra cache/queue/index và diễn tập.

**Câu 9.** Vì sao legal hold cần người chịu trách nhiệm và thời điểm rà soát?

**Gợi ý:** Ngoại lệ giữ dữ liệu không nên biến thành giữ vô hạn hoặc dùng dữ liệu cho mục đích khác; khi hết căn cứ phải xem xét xử lý.

**Câu 10.** Vì sao cần giảm thu thập dữ liệu dù hệ thống đã có job xóa?

**Gợi ý:** Dữ liệu không thu sẽ không tạo bản sao, rủi ro truy cập hay nghĩa vụ xóa sau này; tối thiểu hóa là kiểm soát từ nguồn.

**Câu 11.** Số dòng xóa mỗi ngày có đủ đo chất lượng privacy không?

**Gợi ý:** Không. Cần biết dữ liệu được xử lý đúng phạm vi, đúng hạn, không lỗi, không tái xuất hiện và không xóa nhầm.

**Câu 12.** Một dữ liệu đã được dùng để huấn luyện mô hình AI. Có thể hứa luôn xóa hoàn toàn ảnh hưởng của dữ liệu từ mô hình không?

**Gợi ý:** Không nên hứa khi chưa xác định kỹ thuật, phạm vi, nhà cung cấp và nghĩa vụ. Cần đánh giá khả năng xử lý input, bản dẫn xuất, embedding, mô hình và biện pháp phù hợp.

## 23. Checklist thiết kế thời hạn và cơ chế xóa

Trước khi phát hành hoặc thay đổi hệ thống xử lý dữ liệu cá nhân, xác nhận:

- [ ] Đã xác định mục đích, loại dữ liệu, nguồn và chủ thể liên quan.
- [ ] Đã đánh giá căn cứ xử lý, nghĩa vụ giữ, quyền xóa và ngoại lệ theo pháp luật áp dụng.
- [ ] Mỗi nhóm dữ liệu có quy tắc lưu giữ đủ cụ thể, có chủ sở hữu và phiên bản.
- [ ] Đã xác định sự kiện khởi tính hạn, khoảng thời gian hoặc tiêu chí được duyệt.
- [ ] Không để heartbeat hoặc truy cập nền kéo dài hạn một cách không có căn cứ.
- [ ] Có cách tính thời gian, múi giờ và xử lý tình huống biên phù hợp.
- [ ] Quy tắc với dữ liệu phục vụ nhiều mục đích có thể ngừng từng mục đích riêng.
- [ ] Dữ liệu tạm, cache, session và log có thời hạn phù hợp, không mặc định vô hạn.
- [ ] Đã phân biệt soft delete, xóa vật lý, giả danh hóa, ẩn danh hóa và lưu giữ hạn chế.
- [ ] Đã lập danh mục database, file, object version, CDN, index, cache, queue, log, warehouse, backup, dev/test, AI và bản xuất liên quan.
- [ ] Đã lập data lineage cho dữ liệu dẫn xuất và nhãn suy luận khi cần.
- [ ] Có disposal workflow tách quyết định, tác vụ, kiểm chứng và phản hồi.
- [ ] Tác vụ xóa có thể chạy lại an toàn, báo lỗi và không tự tái tạo bản ghi.
- [ ] Có kiểm soát event cũ, worker chạy trễ, CDC, replay và khôi phục.
- [ ] Backup có vòng đời và quy trình khôi phục không làm sống lại dữ liệu phải xử lý.
- [ ] Nhà cung cấp/bên nhận có phạm vi xử lý, cách yêu cầu và bằng chứng phù hợp.
- [ ] Legal hold/ngoại lệ có căn cứ, phạm vi, giới hạn truy cập, người duyệt và lịch rà soát.
- [ ] Yêu cầu quyền xóa có thời hạn phản hồi và quyết định đúng điều kiện áp dụng.
- [ ] Có kiểm thử dữ liệu giả cho trường hợp nhiều mục đích, queue, backup và ngoại lệ.
- [ ] Có dashboard quá hạn, tác vụ lỗi, dữ liệu tái xuất hiện và kết quả kiểm chứng.
- [ ] Hồ sơ xóa/receipt chỉ giữ thông tin cần để giải trình, được phân quyền và có thời hạn.
- [ ] Nội dung thông báo quyền riêng tư phản ánh đúng thời hạn và cơ chế xử lý thực tế.
- [ ] Mọi thay đổi mục đích, nhà cung cấp, lưu trữ, AI hoặc loại dữ liệu có trigger rà soát policy.
- [ ] Trường hợp chưa đủ căn cứ hoặc chưa rõ phạm vi được chuyển chuyên trách, không tự chạy xóa/giữ vô hạn.

Checklist giúp phối hợp thiết kế và vận hành, **không thay thế đánh giá pháp lý hoặc chứng minh một hệ thống thật đã đáp ứng toàn bộ nghĩa vụ**.

## 24. Kết luận

**Thiết kế thời hạn và cơ chế xóa là đưa giới hạn lưu giữ vào hoạt động thật của sản phẩm: biết tại sao dữ liệu được giữ, mốc nào làm nó hết hạn, ở những đâu nó tồn tại và làm sao xử lý đúng phạm vi khi mục đích kết thúc hoặc quyền xóa được thực hiện.** Một API DELETE hoặc một trường `expires_at` không thể tự giải quyết bản sao, dữ liệu dẫn xuất, nhà cung cấp, ngoại lệ và khôi phục.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, Privacy by Design gắn quản trị thời hạn với **giới hạn mục đích, giảm thu thập, thông báo minh bạch, căn cứ xử lý, quyền của chủ thể, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động**. Tổ chức cần kiểm chứng kết quả kỹ thuật, không chỉ công bố chính sách, và bảo đảm ngoại lệ giữ dữ liệu luôn có căn cứ, phạm vi và người chịu trách nhiệm.

**Trước khi lưu thêm một trường dữ liệu cá nhân, hãy hỏi: “Mục đích nào thật sự cần nó, sự kiện nào khiến nó phải hết hạn, bao nhiêu bản sao sẽ được tạo và ai có thể chứng minh dữ liệu đã được xử lý đúng khi đến lúc?”**
