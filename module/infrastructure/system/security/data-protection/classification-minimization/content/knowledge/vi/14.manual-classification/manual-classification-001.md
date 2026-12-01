# Manual label

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **manual label (gán nhãn thủ công)** trong phân loại dữ liệu, hiểu vì sao việc người có thẩm quyền đánh giá và xác nhận nhãn vẫn cần thiết dù hệ thống đã có công cụ tự động phát hiện dữ liệu nhạy cảm.
- Phân biệt **nhãn phân loại bảo mật**, **loại dữ liệu (data category)**, **trạng thái rà soát**, **mục đích xử lý**, **quyền truy cập** và **trường dữ liệu dùng để huấn luyện mô hình**; tránh hiểu nhầm chúng là cùng một khái niệm.
- Xác định tiêu chí gán nhãn ở cấp **trường, bản ghi, bảng, tài liệu, tệp, dataset, luồng và bản sao**, có tính đến khả năng kết hợp, mức độ nhạy cảm, tác động, người nhận và môi trường.
- Thực hiện quy trình gán nhãn thủ công: tiếp nhận yêu cầu, kiểm kê, xác minh nội dung, đề xuất nhãn, giải thích, phê duyệt, lưu bằng chứng, áp dụng kiểm soát và rà soát khi thay đổi.
- Thiết kế metadata cho nhãn thủ công, bao gồm `asset_id`, `classification`, `label_source`, `owner`, `policy_version`, `review_status`, thời gian, phạm vi và lịch sử thay đổi.
- Phân tích trường hợp công cụ tự động phát hiện sai, dữ liệu có nhiều mức nhạy cảm, tranh chấp giữa các nhóm và yêu cầu hạ/gỡ nhãn.
- Liên kết nhãn thủ công với **data minimization, masking, giới hạn chia sẻ, retention, xóa dữ liệu và bảo vệ log, backup, export, dữ liệu kiểm thử** trong toàn bộ vòng đời.

## 1. Manual label là gì?

**Manual label** trong bài này là **nhãn phân loại dữ liệu được con người chủ động chọn, xác nhận hoặc điều chỉnh dựa trên chính sách đã ban hành và bằng chứng về dữ liệu thực tế**. Hoạt động này còn được gọi là *manual data classification* hoặc *human-reviewed labeling* khi nói về quy trình phân loại.

Ví dụ, một Data Owner được giao phân loại bảng `orders.shipping_details`. Người đó cùng nhóm kỹ thuật xem schema, mục đích giao hàng, cách dùng dữ liệu và các luồng chia sẻ, rồi gắn nhãn `RESTRICTED` cho tập thông tin người nhận theo chính sách nội bộ. Quyết định có thể ghi lý do “chứa thông tin liên hệ và địa chỉ có thể nhận diện người nhận; được chia sẻ trong phạm vi giao hàng được phê duyệt”.

Điều quan trọng không chỉ là **nhãn nào** được chọn mà còn là **ai chọn, áp dụng cho đối tượng nào, căn cứ chính sách gì, được xác minh đến đâu và khi nào cần đánh giá lại**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, manual label giúp tổ chức chuyển kiến thức nghiệp vụ thành quyết định phân loại có trách nhiệm. Đây là bước nối **data inventory, data map, purpose statement** với các biện pháp **masking, thu thập tối thiểu, quyền, retention, xóa dữ liệu và bảo vệ bản sao**.

> **Nguyên tắc:** Nhãn thủ công không phải một sticker tùy thích. Nó là **quyết định quản trị có phạm vi, tiêu chí, người chịu trách nhiệm và bằng chứng**, cần được chuyển thành kiểm soát thực tế.

### 1.1. Không nhầm với gán nhãn cho học máy

Từ *manual labeling* đôi khi chỉ việc con người gán nhãn cho dữ liệu huấn luyện machine learning, chẳng hạn `positive`/`negative` hoặc `cat`/`dog`. Trong bài này, **manual label là nhãn phân loại và xử lý dữ liệu nhằm phục vụ bảo vệ thông tin**.

Một dataset dùng huấn luyện mô hình có thể đồng thời có:

- **Nhãn nghiệp vụ/ML:** `fraud_example = true` nhằm xây dựng tập huấn luyện.
- **Nhãn loại dữ liệu:** `personal_data`, `transaction_data` hoặc `behavioral_data`.
- **Nhãn phân loại bảo mật:** `CONFIDENTIAL` hoặc `RESTRICTED` theo chính sách nội bộ.
- **Trạng thái đánh giá:** `PENDING_REVIEW`, `VERIFIED` hoặc `NEEDS_REASSESSMENT`.

Bốn nhãn/thuộc tính này trả lời những câu hỏi khác nhau, không nên lưu đè lên một trường duy nhất có tên `label` mà không định nghĩa rõ ý nghĩa.

### 1.2. Manual label không tự thực thi chính sách

Gắn `RESTRICTED` trên tài liệu **không tự động** mã hóa tài liệu, từ chối lệnh export, hạn chế quyền đọc, xóa bản sao hay ngăn ứng dụng log payload. Để tạo hiệu quả bảo vệ, phải có quy tắc gắn nhãn với hệ thống quyền và vòng đời, kèm kiểm tra rằng hệ thống thực sự áp dụng.

Ngược lại, một hệ thống không hiển thị badge trong UI vẫn có thể áp quyền và lưu metadata phân loại đúng. **Nhãn, khả năng hiển thị nhãn và thực thi chính sách là ba phần riêng biệt**.

## 2. Khi nào nên sử dụng gán nhãn thủ công?

Gán nhãn thủ công đặc biệt có giá trị khi **nội dung và bối cảnh không thể suy ra đáng tin chỉ từ schema hay mẫu ký tự**.

| Tình huống | Vì sao cần con người đánh giá? | Ví dụ |
|---|---|---|
| Tài liệu phi cấu trúc | Nội dung không theo schema cố định | PDF hợp đồng, ghi chú hỗ trợ, email |
| Bảng có trường tên chung | Tên trường không nói đủ ý nghĩa | `notes`, `payload`, `metadata`, `value` |
| Bộ dữ liệu kết hợp | Hai tập ít nhạy cảm riêng lẻ có thể cho phép nhận diện khi ghép | Lịch sử truy cập + địa điểm + ID |
| Dữ liệu theo ngữ cảnh nghiệp vụ | Mức tác động phụ thuộc chức năng và người nhận | Bảng điều phối đơn hàng, hệ thống chống gian lận |
| Dữ liệu suy luận | Giá trị có thể ảnh hưởng quyết định về người cụ thể | Điểm hành vi gắn tài khoản |
| Bên thứ ba hoặc export mới | Mục đích, quyền và điều kiện chia sẻ thay đổi | File CSV gửi nhà vận chuyển |
| Công cụ phát hiện mâu thuẫn | Regex/DLP có false positive và false negative | Chuỗi số có thể là điện thoại hoặc mã sản phẩm |
| Hạ/gỡ nhãn | Cần xác nhận rủi ro thực sự đã giảm | Dataset sau tổng hợp/ẩn danh hóa |
| Trường hợp ngoại lệ | Có nhu cầu xử lý khác quy tắc mặc định | Log điều tra giữ theo chính sách riêng |

Gán nhãn thủ công **không đồng nghĩa xem mọi bản ghi nhạy cảm bằng mắt**. Nhiều quyết định có thể dựa trên schema, bản mô tả nghiệp vụ, API contract, mapping, policy và mẫu dữ liệu được phép truy cập, thay vì mở bản ghi khách hàng thật.

### 2.1. Khi nào không nên làm hoàn toàn thủ công?

Nếu tổ chức có hàng nghìn bảng, hàng triệu file và nhiều event pipeline thay đổi liên tục, việc yêu cầu một người gắn nhãn từng bản ghi sẽ khó duy trì, gây sai sót và tốn thời gian. Nên kết hợp:

- Công cụ discovery và đề xuất nhãn.
- Quy tắc mặc định theo loại tài sản hoặc nguồn dữ liệu.
- Workflow phê duyệt và kiểm chứng dựa trên mức rủi ro.
- Trigger kiểm tra khi schema, nơi nhận hoặc mục đích thay đổi.
- Rà soát ngoại lệ, nhãn mâu thuẫn hoặc tài sản có rủi ro cao.

**Con người chịu trách nhiệm quyết định không có nghĩa mọi thao tác đều phải bằng tay.** Mức tự động hóa nên phụ thuộc phạm vi, rủi ro và chất lượng bằng chứng.

## 3. Phân biệt những trường thông tin dễ bị nhầm

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Data category** | Thông tin thuộc loại nào? | `personal_data`, `location_data`, `business_secret` |
| **Classification level** | Cần mức bảo vệ nào? | `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| **Manual label source** | Ai/nguồn nào đưa ra quyết định? | `manual_owner_review` |
| **Label status** | Nhãn đã được phê duyệt/kiểm chứng đến đâu? | `PROPOSED`, `APPROVED`, `STALE` |
| **Purpose statement** | Vì sao dữ liệu được xử lý? | Giao hàng cho đơn đang mở |
| **Legal/processing review** | Những điều kiện xử lý, nghĩa vụ nào áp dụng? | Tham chiếu hồ sơ đánh giá cần thiết |
| **Access policy** | Ai được thực hiện hành động nào? | Chỉ nhân viên phụ trách đơn xem địa chỉ |
| **Retention rule** | Giữ tới khi nào, theo sự kiện nào? | Chính sách vòng đời đơn hàng đã phê duyệt |
| **Masking rule** | Ở đâu cần che dữ liệu? | UI hỗ trợ che một phần điện thoại |
| **Deletion path** | Hết mục đích hoặc yêu cầu hợp lệ thì xử lý đâu? | Database, cache, export, đối tác, backup |

**Một mức nhãn không tự xác định căn cứ pháp lý, thời hạn giữ hoặc quyền của chủ thể dữ liệu.** Đây là các quyết định liên quan nhưng cần được quản trị riêng theo luật và chính sách áp dụng.

### 3.1. Taxonomy mẫu

Giả sử tổ chức có hệ mức nội bộ:

| Nhãn ví dụ | Ý nghĩa minh họa | Quy tắc xử lý có thể đặt ra |
|---|---|---|
| `PUBLIC` | Được phê duyệt công bố trong phạm vi xác định | Xác nhận không lộ dữ liệu/metadata hạn chế trước công bố |
| `INTERNAL` | Chỉ phục vụ công việc nội bộ; tác động dự kiến thấp hơn | Truy cập nhân sự theo nhu cầu, không mặc nhiên chia sẻ ra ngoài |
| `CONFIDENTIAL` | Tiết lộ/sửa sai gây tác động đáng kể | Giới hạn quyền, mã hóa và kiểm soát export phù hợp |
| `RESTRICTED` | Tác động nghiêm trọng hoặc nghĩa vụ bảo vệ tăng cường | Quyền chặt, phê duyệt chia sẻ, giám sát và kiểm soát đặc biệt theo policy |

Đây **không phải các mức bắt buộc của một pháp luật cụ thể**. Tổ chức phải xác định tên, định nghĩa, tiêu chí nâng/hạ và kiểm soát của chính mình. Không tự áp dụng luật “mọi số điện thoại phải là RESTRICTED” hay “mọi log đều INTERNAL” cho mọi hệ thống.

### 3.2. Nhãn phải mô tả quyết định có thể kiểm tra

Một nhãn thủ công chất lượng nên cho phép trả lời:

- Tại sao dữ liệu thuộc mức này?
- Có bao nhiêu trường/đối tượng/tài sản trong phạm vi?
- Có nguy cơ khi **tiết lộ, sửa sai hoặc mất khả dụng** không?
- Người nào xác nhận; có bằng chứng nào?
- Nhãn có còn phù hợp sau khi tạo bản xuất hoặc kết hợp với dữ liệu khác không?
- Nếu các nhóm bất đồng, ai giải quyết và quy trình ở đâu?

Ghi một dòng “Nhạy cảm vì người đánh giá cảm thấy vậy” là không đủ để các đội sau này hiểu và áp dụng nhất quán.

## 4. Phạm vi gán nhãn: đơn vị nào được phân loại?

### 4.1. Các cấp đối tượng

| Cấp | Ví dụ | Điểm cần chú ý |
|---|---|---|
| **Field/column** | `recipient_phone` trong bảng đơn | Có thể chỉ một vài trường nhạy cảm hơn phần còn lại |
| **Record/row** | Hồ sơ có bối cảnh đặc biệt | Nhãn theo hàng cần lý do và cơ chế tránh lộ trạng thái riêng tư |
| **Table/dataset** | `orders.shipping_details` | Bảo vệ tập dữ liệu dựa trên trường nhạy cảm và khả năng kết hợp |
| **File/document** | Biên nhận PDF, ghi chú hỗ trợ, file CSV | Nội dung có thể biến đổi, bản copy dễ mất metadata |
| **Object/container** | Bucket chứa bản xuất, index log | Nhiều đối tượng khác mức; cần phân tách hoặc bảo vệ đủ |
| **Message/event** | `ShippingRequested`, `PaymentFailed` | Event có payload, header, retry và DLQ |
| **Data flow** | Order API → Shipping Service → Carrier | Phải xét ranh giới tin cậy, bên nhận, bộ trường và mục đích |
| **Backup/snapshot** | Snapshot dữ liệu giao dịch | Nội dung có thể còn nhạy cảm dù nguồn đã cập nhật/xóa |
| **Derived/aggregate** | Báo cáo tổng số đơn theo vùng | Cần đánh giá lại, không tự kế thừa hoặc hạ mức |

**Mức áp dụng của nhãn cần được ghi rõ.** Nếu nhãn `RESTRICTED` gắn cho `recipient_phone` nhưng mọi người hiểu nó áp dụng cho toàn bộ bảng, có thể phát sinh quyết định export hoặc quyền không thống nhất. Ngược lại, một nhãn ở cấp dataset không đủ để cho phép truy cập mọi field nhạy cảm trong dataset.

### 4.2. Khi dữ liệu bị kết hợp

Một bảng chứa `timestamp` và một bảng khác chứa `location_area` có thể không trực tiếp định danh người. Nhưng nếu kết hợp với `device_id` hoặc bảng ánh xạ tài khoản, chuỗi hành vi có thể liên kết đến cá nhân. **Phân loại dataset sau join phải xét tập kết hợp**, không chỉ sao chép nhãn của trường “thấp nhất”.

Đối với dữ liệu tổng hợp, giảm độ chi tiết có thể làm giảm rủi ro, nhưng không tự tạo ẩn danh hóa. Nhóm rất nhỏ, dữ liệu hiếm hoặc nhiều chiều có thể cho phép suy ngược cá nhân; người đánh giá cần xác minh bối cảnh trước khi đề xuất hạ nhãn.

### 4.3. Một asset có nhiều nhãn thuộc các trục khác nhau

Một tài liệu có thể cùng lúc có:

- `data_category: personal_data`.
- `classification: RESTRICTED`.
- `purpose_id: P-CUSTOMER-SUPPORT`.
- `retention_rule: support-case-lifecycle`.
- `label_state: VERIFIED`.

Điều này không phải “gắn nhiều mức classification mâu thuẫn”. Các giá trị thuộc **những trường ngữ nghĩa khác nhau**. Nếu hệ thống hỗ trợ nhiều nhãn ở cùng một trục, phải quy định precedence, cách diễn giải và cách giải quyết xung đột.

## 5. Tiêu chí để chọn manual label

Không nên hỏi đơn giản “Dữ liệu có PII không?” rồi tự động chọn mức. Cần kết hợp **loại thông tin, hoàn cảnh, tác động, các nghĩa vụ và khả năng lan truyền**.

### 5.1. Đánh giá tính bí mật

- Dữ liệu có thể nhận diện cá nhân trực tiếp/gián tiếp không?
- Có bí mật xác thực, cấu hình hệ thống, thông tin tài chính, dữ liệu riêng tư hoặc bí mật kinh doanh không?
- Người không có quyền có thể suy ra điều gì khi kết hợp với nguồn khác?
- Mức tác động đối với người dùng, đối tác hoặc tổ chức nếu bị đọc ngoài phạm vi là gì?

### 5.2. Đánh giá tính toàn vẹn

- Nếu giá trị bị sửa, tác động đến thanh toán, giao hàng, cấp quyền hoặc quyết định kinh doanh nào?
- Dataset có là căn cứ audit hoặc xử lý sự cố cần tránh bị sửa/xóa trái phép không?
- Việc sửa đổi âm thầm có dẫn tới gian lận, đối soát sai hoặc quyết định sai về một cá nhân không?

Một security audit log có thể cần bảo vệ rất cao về **tính toàn vẹn**, dù không chứa tên hoặc số điện thoại. Không coi classification chỉ là mức bí mật.

### 5.3. Đánh giá tính sẵn sàng

- Dữ liệu mất bao lâu thì ảnh hưởng quy trình trọng yếu?
- Có hệ thống dự phòng, backup và phương án khôi phục không?
- Có nghĩa vụ lưu trữ hoặc bảo đảm tính sẵn sàng theo hợp đồng/chính sách không?

Nhu cầu availability có thể tạo yêu cầu backup, nhưng **không hợp thức hóa sao chép vô hạn**. Cần kiểm soát số bản, nơi lưu, quyền và thời hạn theo mục đích.

### 5.4. Đánh giá ngữ cảnh xử lý

| Câu hỏi | Ví dụ | Tác động tới quyết định |
|---|---|---|
| **Mục đích** | Giao đơn đang xử lý hay quảng cáo? | Cùng trường điện thoại nhưng giới hạn người nhận khác |
| **Người dùng dữ liệu** | Nhân viên hỗ trợ, nhà vận chuyển, analyst? | Phải xét nhu cầu từng vai trò |
| **Độ chi tiết** | Vùng giao hàng hay địa chỉ chính xác? | Độ chính xác có thể làm tăng rủi ro |
| **Độ liên kết** | Mã khách hàng có bảng ánh xạ tới cá nhân? | Giá trị giả danh vẫn có thể là dữ liệu cá nhân |
| **Quy mô** | Một đơn hay bản xuất hàng loạt? | Phạm vi tác động và chi phí điều tra khác |
| **Nơi lưu** | Production DB hay CSV tải về staging? | Bản copy có quyền và retention khác |
| **Thời gian tồn tại** | Dữ liệu trong phiên ngắn hay lưu nhiều năm? | Tăng số bản tồn đọng và khả năng phơi lộ |
| **Nguồn phát hiện** | Regex, DLP, owner, audit? | Cần phân biệt bằng chứng với đề xuất |

**Nhãn là đầu vào thiết kế kiểm soát**, không phải phép đo tự động duy nhất của mọi rủi ro. Một mức phân loại thấp không thay thế quyền truy cập và giới hạn mục đích.

## 6. Quy trình gán nhãn thủ công từ đầu đến cuối

### Bước 1 — Tạo yêu cầu và xác định phạm vi

Xác định `asset_id`, owner, nguồn dữ liệu và đơn vị phân loại. Mô tả rõ đây là bảng, field, tài liệu, một bản export hay một luồng. Nếu tài sản chưa có trong inventory, cần tạo hoặc cập nhật record theo quy trình quản trị của tổ chức.

Ví dụ: “Đánh giá bảng `orders.shipping_details` và payload `ShippingRequested` cho mục đích giao hàng, gồm bản sao ở queue và đối tác vận chuyển”.

Không bắt đầu từ việc tải toàn bộ production dump sang máy cá nhân để tìm dữ liệu cần phân loại.

### Bước 2 — Thu thập thông tin đủ tin cậy

Sử dụng sơ đồ nghiệp vụ, schema, API contract, danh sách data categories, mô tả purpose, policy, data map, các nguồn phát hiện tự động và thông tin từ owner. Ưu tiên metadata trước khi tiếp cận dữ liệu thô.

Nếu cần xem mẫu nội dung, chỉ thực hiện trong **môi trường và quyền được phê duyệt**, chọn số lượng cần thiết, tránh lưu bản sao mẫu tại ticket hoặc tài liệu công cộng.

### Bước 3 — Đánh giá dữ liệu và tác động

Liệt kê loại dữ liệu thực sự có thể hiện diện, khả năng nhận diện, hậu quả khi lộ/sửa/mất, phạm vi người nhận, thời hạn và bối cảnh kết hợp. Phân biệt trường có tên gợi ý với **nội dung thực sự**; một trường `notes` có thể chứa thông tin riêng tư mà schema không nói trước.

Ghi các câu hỏi chưa trả lời ở trạng thái `NEEDS_REVIEW`; không tự bịa dữ liệu để kết luận.

### Bước 4 — Đối chiếu taxonomy và đề xuất nhãn

Chọn mức theo **tiêu chí chính sách**, không theo cảm giác. Mỗi đề xuất cần gắn với phạm vi asset và mô tả ngắn gọn về lý do. Nếu có nhiều mức khả thi, ghi điều kiện khiến quyết định khác đi.

Ví dụ: bảng dữ liệu giao hàng cần bảo vệ thông tin cá nhân và phạm vi chia sẻ. Nhãn `RESTRICTED` là một quyết định **minh họa** khi chính sách nội bộ quy định mức cao cho tập thông tin liên hệ/địa chỉ; không phải kết luận bắt buộc cho mọi tổ chức.

### Bước 5 — Review và phê duyệt theo trách nhiệm

Tổ chức phân công Data Owner hoặc người có thẩm quyền phê duyệt nhãn, kết hợp Engineering, Security, Governance, Privacy/Legal khi cần. Những tài sản rủi ro cao hoặc việc hạ mức có thể cần **review độc lập** trước khi áp dụng.

Nếu người đề xuất cũng là người phê duyệt trong nhóm nhỏ, phải có quyết định rõ về cơ chế kiểm tra bù trừ; không gắn nhãn `VERIFIED` khi chỉ mới tự nhập vào catalog.

### Bước 6 — Ghi metadata, version và bằng chứng

Lưu `label`, `scope`, `policy_version`, `label_source=manual`, `reviewer`, `decision_ref`, `verified_at`, `state` và trigger rà soát. Không lưu nội dung nhạy cảm thô trong mục giải thích.

### Bước 7 — Liên kết nhãn với hệ thống thực thi

Cập nhật nơi cần mang nhãn: catalog, database metadata, policy engine, export service, data pipeline, UI hoặc object storage; kiểm tra nhóm chịu trách nhiệm áp dụng **quyền, masking, chia sẻ, log, retention và xóa** tương ứng.

**Đây là bước quan trọng:** Một quyết định thủ công đúng nhưng không tới được các consumer có thể không làm thay đổi cách dữ liệu được sử dụng.

### Bước 8 — Kiểm chứng và duy trì

Kiểm tra nhãn có đúng ở nơi được phép, không bị mất qua export/transform và không bị người không có quyền tự sửa. Gắn trigger review khi thêm field, đổi mục đích, thêm đối tác, thêm bảng join, bản copy, thay retention hoặc phát hiện nội dung bất thường.

```mermaid
flowchart TD
    R[Yêu cầu phân loại] --> S[Xác định asset và phạm vi]
    S --> E[Thu thập metadata và bằng chứng]
    E --> A[Đánh giá loại dữ liệu và tác động]
    A --> P[Đề xuất manual label]
    P --> D{Review đạt?}
    D -->|Chưa| E
    D -->|Đạt| V[Phê duyệt và lưu version]
    V --> C[Ánh xạ sang kiểm soát và bản sao]
    C --> T[Kiểm thử quyền, export, lifecycle]
    T --> M[Theo dõi thay đổi và sai lệch]
    M -->|Trigger đánh giá lại| S
```

Quy trình là **mô hình minh họa**, không phải yêu cầu phải có đúng tám bước trong mọi tổ chức. Điều quan trọng là có quyết định, người chịu trách nhiệm và khả năng truy vết.

## 7. Ai đề xuất, ai phê duyệt và ai triển khai?

Có thể phân công theo ma trận đơn giản:

| Hoạt động | Đầu mối chịu trách nhiệm kết quả | Người tham gia |
|---|---|---|
| Xác nhận mục đích và nhu cầu dữ liệu | Business/Data Owner | Product, Privacy/Legal khi cần |
| Xác định trường và bản sao thực tế | Technical Custodian/Engineering | Data Governance, SRE |
| Đề xuất loại dữ liệu và nhãn | Data Steward hoặc người phân loại được giao | Owner, Security |
| Phê duyệt manual label | Người có thẩm quyền theo classification policy | Data Owner, Security/Privacy tùy rủi ro |
| Áp quyền, masking và hạn chế export | Engineering/Security theo phân công | System owner, SRE |
| Cấu hình log, backup, retention, deletion | Technical/SRE Owner theo chính sách | Business Owner, Governance |
| Kiểm tra tính đầy đủ/đúng nhãn | Data Governance/Security hoặc reviewer độc lập | Technical Owner |
| Xử lý tranh chấp và hạ nhãn | Cấp có quyền quyết định đã xác định | Những nhóm liên quan |

**Không đồng nhất vai trò quản trị nội bộ với tư cách pháp lý** như controller/processor. Trách nhiệm theo pháp luật phải được xác định cho từng hoạt động và quan hệ bên tham gia, không chỉ dựa trên chức danh.

### 7.1. Tách người đề xuất và người phê duyệt khi cần

Đối với dữ liệu nhạy cảm, người quản trị muốn mở rộng quyền export có thể không nên **đồng thời là người duy nhất quyết định hạ nhãn** để đạt mục tiêu ấy. Review độc lập hoặc nguyên tắc bốn mắt giúp kiểm soát xung đột lợi ích.

Tuy nhiên, không phải mọi nhãn nội bộ đều cần cùng số lớp phê duyệt. Mức review nên tỷ lệ với rủi ro, giới hạn tài sản và chính sách tổ chức.

### 7.2. Quyền sửa nhãn là quyền nhạy cảm

Các quyền nên tách biệt nếu nền tảng hỗ trợ:

- `propose_label`: đề xuất thay đổi.
- `approve_label`: phê duyệt thay đổi.
- `read_label_metadata`: xem trạng thái và thông tin gắn nhãn.
- `read_underlying_data`: xem nội dung dữ liệu thật.
- `export_data`: xuất dữ liệu theo phạm vi.
- `override_policy`: thực hiện ngoại lệ có kiểm soát.

Một nhân viên có quyền đọc dữ liệu **không mặc nhiên được phép sửa nhãn**. Người có quyền xem metadata cũng không nhất thiết được đọc mọi hồ sơ khách hàng.

## 8. Metadata chuẩn cho manual label

Một record tối thiểu nên chứa **nhãn, đối tượng, người và lý do**. Với hệ thống nhiều tài sản, thêm phiên bản và liên kết để duy trì sau khi sao chép.

### 8.1. Ví dụ YAML

```yaml
classification_record_id: CLASS-ORDERS-SHIPPING-001
asset_id: orders.shipping_details
asset_type: database_table
environment: production
scope: dataset

data_categories:
  - personal_data
  - contact_information
  - delivery_address

classification:
  label: RESTRICTED
  label_source: manual_owner_review
  policy_reference: classification-policy-v1
  decision_ref: REVIEW-2026-11-001
  state: APPROVED
  effective_at: "2026-11-30"
  reviewed_at: "2026-11-30"

business_owner: logistics-operations
technical_owner: order-platform
proposed_by_role: data-steward
approved_by_role: authorized-data-owner
rationale_summary: >-
  Tap du lieu phuc vu giao hang co thong tin lien he va dia chi
  gan voi nguoi nhan; can han che truy cap va chia se theo muc dich.

purpose_ids:
  - P-SHIPMENT-FULFILLMENT
related_assets:
  - shipping.dispatch_event
  - shipping.partner_request
  - orders.shipping_backup

control_references:
  access: fulfillment-access-policy
  masking: recipient-contact-masking-policy
  export: shipping-export-policy
  logging: shipping-log-minimization
  retention: shipping-retention-policy
  deletion: shipping-deletion-workflow

review_triggers:
  - new_sensitive_field
  - new_data_recipient
  - purpose_change
  - schema_or_join_change
  - retention_change
  - new_copy_or_export
```

Các ID và nhãn ở trên **hoàn toàn giả định**; YAML là một **hồ sơ mô tả**, không phải cấu hình tự cấp quyền hoặc kết luận pháp lý. Giá trị `APPROVED` trong ví dụ chỉ có ý nghĩa nếu có **quy trình và bằng chứng phê duyệt thực sự**.

### 8.2. Lý do gắn nhãn phải ngắn nhưng kiểm chứng được

**Lý do tốt:** “Dataset chứa thông tin liên hệ và địa chỉ của người nhận đơn; có khả năng nhận diện; phạm vi sử dụng là giao hàng; người nhận bao gồm đối tác được phê duyệt.”

**Lý do kém:** “Dữ liệu quan trọng”; “Có PII”; “Tôi nghĩ nên dùng nhãn cao”; “Công cụ quét nói vậy”.

Lý do nên dùng **mô tả loại và bối cảnh**, không đưa số điện thoại, tên người thật, mã truy cập, nội dung y tế hay bí mật kinh doanh vào comment. Bản thân metadata cũng cần phân quyền và retention thích hợp.

### 8.3. Trạng thái của quyết định

| Trạng thái minh họa | Ý nghĩa | Cần làm |
|---|---|---|
| `UNLABELED` | Chưa có quyết định | Không tự coi là `PUBLIC`; mở review |
| `PROPOSED` | Đã có đề xuất nhãn | Chờ người có thẩm quyền đánh giá |
| `NEEDS_REVIEW` | Thiếu bằng chứng hoặc có nội dung khó phân loại | Xác minh trong phạm vi cho phép |
| `APPROVED` | Đã phê duyệt quyết định | Ánh xạ sang policy và kiểm tra áp dụng |
| `VERIFIED` | Đã kiểm tra trong phạm vi, phiên bản và môi trường ghi nhận | Theo dõi drift và thay đổi |
| `STALE` | Nhãn có khả năng không còn phù hợp | Rà soát lại trước thao tác rủi ro cao |
| `CONFLICT` | Các nguồn đưa ra nhãn khác nhau | Không hạ mức mặc định; xử lý tranh chấp |
| `RETIRED` | Asset/phiên bản không còn hoạt động | Xử lý vòng đời và lưu lịch sử cần thiết |

`APPROVED` và `VERIFIED` không đồng nghĩa. Nhãn có thể đã được phê duyệt trong catalog nhưng hệ thống export còn chưa tích hợp chính sách. Cần thể hiện trung thực trạng thái kỹ thuật.

## 9. Cách gán nhãn thủ công ở các bề mặt khác nhau

### 9.1. Data catalog và database

Người đánh giá gắn nhãn ở catalog với `asset_id` ổn định, scope rõ và policy version. Nếu nền tảng hỗ trợ metadata cấp field, nên ghi các trường có đặc tính khác nhau thay vì chỉ gắn một mức chung cho database.

Cần kiểm tra schema khi thêm cột. Một cột `notes` có nội dung tự do hoặc `device_id` liên kết được với user có thể tạo thay đổi rủi ro mà tên trường không cho thấy ngay.

### 9.2. File PDF, tài liệu và bảng tính

Manual label có thể được gắn bằng:

- Metadata tài liệu.
- Thuộc tính do hệ thống quản lý tài liệu lưu.
- Banner/header/footer hoặc watermark dễ đọc.
- Bản ghi sidecar liên kết `file_id` với policy.
- Quyền tải/chia sẻ trên kho lưu.

**Watermark không tự chặn copy, screenshot hoặc chuyển định dạng**, và metadata có thể mất sau khi tải file. Phải bảo vệ bằng chính sách quyền và quản trị bản sao.

### 9.3. Ứng dụng và API

UI có thể hiển thị nhãn như “Thông tin người nhận – Hạn chế chia sẻ”, nhưng người gọi vẫn phải được xác thực và phân quyền theo công việc. Không coi field `classification: PUBLIC` do client gửi là nhãn đáng tin.

Hệ thống ra quyết định cần lấy nhãn từ metadata được quản lý hoặc nguồn đáng tin, xét thêm **danh tính, vai trò, đối tượng dữ liệu, mục đích và điều kiện chia sẻ**.

### 9.4. Log và sự kiện

Một log `INFO` có thể chứa dữ liệu cá nhân, còn log `ERROR` đôi khi chỉ có mã lỗi. **Log severity không phải classification label**. Nếu log chứa raw payload hoặc token, cần sửa nơi phát log; không dùng nhãn cao để hợp thức hóa việc ghi secret không cần thiết.

Với message broker, nhãn có thể được mang theo envelope hoặc quản lý qua schema registry. Tuy nhiên, queue/DLQ, retry và các consumer có thể bỏ header; cần test lan truyền nhãn và fallback khi metadata thiếu.

## 10. Manual label và hệ thống tự động phát hiện nhạy cảm

Công cụ DLP, regex, schema discovery hoặc bộ phân loại tự động có thể gợi ý nhãn cho trường `email`, `phone` hay `address`, nhưng có cả **false positive** và **false negative**.

### 10.1. Các tình huống dễ xảy ra sai lệch

| Tín hiệu tự động | Kết luận vội vàng | Con người cần xác minh |
|---|---|---|
| Chuỗi 10 chữ số | “Chắc chắn số điện thoại cá nhân” | Có thể là mã nội bộ, dữ liệu giả hoặc số điện thoại thật |
| Trường tên `session_id` | “Chỉ metadata kỹ thuật” | Có liên kết tới tài khoản hoặc hành vi theo người không? |
| Hash email | “Đã ẩn danh, an toàn công bố” | Có thể đối chiếu và liên kết lại hay không? |
| File không có từ “confidential” | “Không nhạy cảm” | Nội dung có bí mật, dữ liệu cá nhân hoặc thông tin kinh doanh không? |
| Một bảng không chứa tên | “Không có personal data” | Có mã định danh gián tiếp, bảng join và behavioral history không? |
| Báo cáo aggregate | “Chắc chắn PUBLIC” | Có nhóm rất nhỏ hoặc khả năng suy ngược không? |
| Log `DEBUG` | “Mọi log DEBUG đều RESTRICTED” | Nhãn phụ thuộc nội dung, quyền, tác động chứ không chỉ level |

### 10.2. Human-in-the-loop hoạt động ra sao?

```mermaid
flowchart LR
    D[Discovery / DLP] --> P[Đề xuất nhãn và bằng chứng]
    P --> R{Người đánh giá}
    R -->|Chấp nhận| A[Phê duyệt nhãn]
    R -->|Điều chỉnh| C[Ghi lý do và tiêu chí]
    R -->|Không đủ thông tin| N[NEEDS_REVIEW]
    C --> A
    A --> M[(Classification Registry)]
    M --> E[Policy / Access / Export]
    N --> V[Thu thập metadata bổ sung]
    V --> R
```

Việc máy gợi ý nhãn không tự cho phép xử lý dữ liệu ngoài phạm vi. Khi có tranh chấp, **người chịu trách nhiệm phê duyệt phải được xác định rõ**. Các trường hợp nhạy cảm không nên tự động hạ nhãn dựa trên điểm confidence của bộ phân loại.

### 10.3. Nâng chất lượng bằng dữ liệu đánh giá tối thiểu

Khi đánh giá độ chính xác của discovery, có thể sử dụng số lượng finding, nhóm dữ liệu, loại sai và metadata mẫu đã biến đổi. Tránh thu gom toàn bộ record nhạy cảm vào bộ dữ liệu kiểm thử nhãn mới. Nếu cần ví dụ, dùng **synthetic fixtures** hoặc mẫu được xử lý và kiểm soát phù hợp.

## 11. Nhãn theo dữ liệu qua sao chép, biến đổi và chia sẻ

Một quyết định thủ công có thể đúng tại nguồn nhưng bị mất khi người dùng tải CSV, gửi email, nhân bản bảng, ghi cache hoặc chuyển sang đối tác.

### 11.1. Luồng minh họa

```mermaid
flowchart LR
    O[(Order DB có nhãn)] --> A[Shipping API]
    A --> Q[(Queue / DLQ)]
    Q --> S[Shipping Service]
    S --> P[Carrier Partner]
    O --> X[Export Job]
    X --> F[(CSV / Object Storage)]
    O --> B[(Backup)]
    O --> T[Staging/Test theo chính sách]
    A --> L[(Log / Trace)]
    O --> G[Aggregation]
    G --> R[(Báo cáo tổng hợp)]
```

Mỗi nhánh tạo ra câu hỏi:

- Nhãn, loại dữ liệu và mục đích của **payload thực tế** có được nhận diện không?
- Nhãn ở nguồn được kế thừa, ánh xạ hay cần đánh giá lại sau transform?
- Người nhận có hệ taxonomy khác hoặc chỉ nhận quy tắc xử lý không?
- Nếu nhãn không đi cùng file hoặc message, có registry mapping và policy ở đích không?
- Bản copy có **quyền, retention và quy trình xóa** riêng chưa?
- Nếu báo cáo đã tổng hợp, có còn khả năng suy ngược cá nhân không?

### 11.2. Kế thừa và tái phân loại

Một nguyên tắc thường dùng là bảo vệ container theo mức phù hợp với nội dung nhạy cảm nhất có thể chứa; nhưng **không được coi “lấy nhãn cao nhất” là thuật toán đủ cho mọi dữ liệu**. Tập kết hợp đôi khi tạo rủi ro mới cao hơn từng nguồn, còn tập đã thực sự giảm độ chi tiết có thể cần đánh giá lại.

Việc **hạ nhãn** sau masking hoặc pseudonymization phải dựa trên khả năng liên kết và dữ liệu gốc còn tồn tại ở đâu. Mã hóa hoặc che một phần giá trị không tự làm dữ liệu không còn là personal data.

### 11.3. Khi nhãn bị thiếu hoặc sai

Có thể đặt quy tắc fallback:

1. Không mặc định `UNLABELED = PUBLIC`.
2. Đưa asset vào hàng đợi review với owner và thời hạn.
3. Đối với thao tác rủi ro cao như public export hoặc share ra bên ngoài, chặn hoặc yêu cầu phê duyệt theo chính sách.
4. Giữ bằng chứng về nơi mất metadata: ETL, API serialization, object copy, file download hoặc restore.
5. Cập nhật mapping và test để không lặp lại.

Chọn cách fallback cần tính tới khả năng vận hành và mức rủi ro; không tự thiết kế một cơ chế làm dịch vụ ngừng hoạt động toàn bộ nếu chưa có quyết định phù hợp.

## 12. Từ nhãn đến biện pháp bảo vệ vòng đời

Manual label có giá trị khi người thực hiện biết **quyết định xử lý nào cần thay đổi**.

| Hoạt động | Nhãn giúp gì? | Cần thêm kiểm soát nào? |
|---|---|---|
| **Thu thập** | Nhận diện trường có nguy cơ cao | Purpose statement, đánh giá sự cần thiết, biểu mẫu/API tối thiểu |
| **Sử dụng** | Hướng dẫn mức bảo vệ ở từng trường/tập | Authorization theo role/đối tượng/mục đích |
| **Hiển thị** | Xác định trường cần che mặc định | Masking tại API/UI và quyền xem đầy đủ |
| **Chia sẻ** | Cảnh báo/tạo điều kiện kiểm tra xuất | Giới hạn field, nơi nhận, phê duyệt và điều kiện xử lý |
| **Logging** | Giúp tìm nguồn không được ghi raw payload | Allowlist log, redaction tại nguồn, kiểm thử đường lỗi |
| **Analytics** | Xác định raw data cần hạn quyền | Projection, tổng hợp, giảm độ chi tiết, tránh profiling ngoài mục đích |
| **Retention** | Chỉ ra tài sản cần quy tắc vòng đời và ưu tiên review | Retention theo mục đích/nghĩa vụ, job hết hạn có kiểm chứng |
| **Xóa dữ liệu** | Tìm nơi chứa dữ liệu liên quan | Inventory, lineage, deletion workflow, xử lý ngoại lệ |
| **Backup** | Xác định mức bảo vệ đối với snapshot | Mã hóa, quyền restore, lịch hết hạn, tái áp dụng xóa |
| **Test/staging** | Cảnh báo khi sao chép production data | Synthetic data, biến đổi có kiểm chứng, ngoại lệ và thời hạn |

**Một nhãn không tự cho ra số ngày retention.** Dữ liệu có thể cần giữ theo mục đích và nghĩa vụ áp dụng; nếu không cần thì nên giảm thời gian tồn tại. Việc muốn giảm rủi ro không đồng nghĩa xóa bừa dữ liệu đang cần cho khôi phục hoặc nghĩa vụ hợp lệ.

### 12.1. Masking không phải lý do tự hạ nhãn

Nếu UI hiển thị `090****567`, cơ sở dữ liệu, event, log hoặc file export vẫn có thể giữ số đầy đủ. Khi gán nhãn cho **tài sản nguồn**, phải xét nội dung gốc; khi gán cho **bản dẫn xuất**, phải đánh giá liệu còn cách liên kết lại hay không.

### 12.2. Không kéo dài vòng đời chỉ vì muốn lưu bằng chứng

Một hồ sơ gắn nhãn thủ công nên lưu lý do và quyết định bằng metadata, không sao chép toàn bộ dữ liệu khách hàng thật để chứng minh nhãn. Bản thân record phê duyệt cần quyền và retention riêng.

### 12.3. Xóa tại nguồn không đồng nghĩa xóa mọi bản sao

Dữ liệu có thể còn trong cache, index, queue, export, backup hoặc bên thứ ba. Một quyết định classification có thể hỗ trợ tìm các nơi cần xử lý, nhưng xóa phải dùng **deletion workflow** và căn cứ phù hợp cho từng nơi; backup bất biến có thể cần cơ chế vòng đời và xử lý sau restore thay vì xóa một bản ghi ngay.

## 13. Quản lý hạ nhãn, gỡ nhãn và tranh chấp

### 13.1. Vì sao hạ nhãn cần cẩn trọng?

Hạ từ `RESTRICTED` xuống `INTERNAL` có thể khiến hệ thống mở quyền đọc, cho phép export hoặc làm thay đổi cách lưu trữ. Vì vậy, **reclassification** có thể là thay đổi bảo mật đáng kể chứ không chỉ sửa một ô metadata.

Những lý do đề nghị hạ nhãn như “chi phí lưu trữ cao”, “team muốn truy cập dễ hơn” hoặc “đã hash dữ liệu” không đủ nếu chưa xác minh nội dung và tác động.

### 13.2. Mẫu quy trình quyết định

1. Ghi asset, nhãn hiện tại, nhãn đề xuất, lý do và người yêu cầu.
2. Xác minh dữ liệu hiện tại, biến đổi đã thực hiện, khả năng nhận diện và các bản sao.
3. Đánh giá bối cảnh mới: mục đích, người nhận, rủi ro kết hợp, nghĩa vụ áp dụng.
4. Xin review/phê duyệt từ người có thẩm quyền theo mức thay đổi.
5. Kiểm tra ảnh hưởng tới quyền, masking, export, retention và bên thứ ba.
6. Lưu lịch sử: old label, new label, scope, policy version, người phê duyệt và ngày hiệu lực.
7. Cập nhật nơi nhận và kiểm thử policy sau thay đổi.
8. Theo dõi những bản sao cũ còn nhãn hoặc quyền khác với quyết định mới.

**Không nên sửa trực tiếp nhãn cũ rồi mất lịch sử.** Khi cần giải trình hoặc phục hồi một phiên bản, tổ chức phải biết nhãn nào đã áp dụng vào thời điểm đó.

### 13.3. Xử lý bất đồng giữa các nhóm

Ví dụ, Data Scientist cho rằng dataset là `INTERNAL` vì đã thay tên bằng mã; Security đề xuất `RESTRICTED` vì mã có thể join với bảng tài khoản. Cách giải quyết là đối chiếu **bảng mapping, quyền join, độ ổn định ID, mức chi tiết và phương tiện tái nhận diện hợp lý**, thay vì chọn theo cấp bậc người phát biểu.

Trong khi đánh giá chưa xong, cần mức bảo vệ tạm thời được phê duyệt; không tự dùng nhãn thấp để tiện truy cập.

## 14. Kiểm chứng chất lượng manual label

Manual label có thể sai dù được một người có kinh nghiệm chọn, đặc biệt khi asset thay đổi mà không có review. Chất lượng nên được theo dõi có hệ thống.

### 14.1. Những loại lỗi cần phát hiện

| Lỗi | Dấu hiệu | Biện pháp |
|---|---|---|
| **Chưa được gắn nhãn** | Asset mới không có owner/label | Discovery, kiểm kê và hàng đợi review |
| **Gắn thấp hơn thực tế** | Dataset chứa dữ liệu nhạy cảm nhưng nhãn chưa phản ánh | Đánh giá lại dựa trên content, join và nơi nhận |
| **Gắn quá cao không có lý do** | Mọi thứ đều “RESTRICTED” nhưng không có tiêu chí | Rà soát taxonomy và ghi lý do nhất quán |
| **Sai scope** | Nhãn field bị áp nhầm cho file khác | Ghi rõ đơn vị áp dụng và mapping |
| **Nhãn lỗi thời** | Schema/consumer thay đổi sau ngày review | Trigger đánh giá lại, đối chiếu version |
| **Nhãn mất khi export** | CSV hoặc object mới không có mapping | Kiểm thử propagation và fallback |
| **Trạng thái chưa trung thực** | `VERIFIED` dù chưa kiểm tra production | Tách approved/verified và ghi phạm vi bằng chứng |
| **Quyền không khớp nhãn** | Có badge nhưng endpoint mở quá rộng | Test authorization và kiểm soát export phía server |

### 14.2. Những phép kiểm thử thiết thực

- Chọn một asset, đối chiếu nhãn với schema và data map hiện tại.
- Thêm một trường nhạy cảm giả lập trong staging: workflow có yêu cầu review không?
- Gửi một bản export: nhãn và quyền có được bảo vệ tại nơi nhận không?
- Kiểm tra người không có quyền có thể tự đổi nhãn qua API không?
- Kiểm tra một event đi qua queue, retry và DLQ: metadata có mất không?
- Kiểm tra dashboard tổng hợp: có thể drill-down sang dữ liệu nguồn mà thiếu quyền không?
- Kiểm tra log lỗi: có ghi nguyên dữ liệu mà asset đã được gắn nhãn hạn chế không?
- Kiểm tra backup restore: những quy tắc quyền/vòng đời cần thiết có được tái áp dụng không?
- Rà soát hồ sơ phê duyệt: có người, ngày, policy, phạm vi và lý do đủ kiểm chứng không?

### 14.3. Chỉ số theo dõi

Có thể dùng:

- Tỷ lệ asset trong phạm vi đã được gắn nhãn và có owner.
- Tỷ lệ nhãn được review trong chu kỳ theo mức rủi ro.
- Tỷ lệ asset có nhãn nhưng thiếu liên kết tới data map hoặc policy.
- Số nhãn `STALE`, `CONFLICT`, `NEEDS_REVIEW` chưa giải quyết.
- Số trường hợp export/pipeline mất metadata nhãn.
- Tỷ lệ kiểm thử quyền, masking hoặc log đáp ứng control liên quan.
- Tỷ lệ yêu cầu hạ nhãn có hồ sơ phê duyệt và kiểm chứng sau thay đổi.

**Coverage cao không đồng nghĩa nhãn đúng.** Cần lấy mẫu kiểm chứng chất lượng, đánh giá loại sai và phạm vi hệ thống đã bao phủ. Không thúc đẩy “100% completed” bằng cách gắn cùng một nhãn cho mọi tài sản mà không xem xét nội dung.

## 15. Ví dụ xuyên suốt: phân loại thủ công dữ liệu giao hàng

Một ứng dụng bán hàng có hệ thống:

- `orders.shipping_details`: mã vận đơn, người nhận, điện thoại, địa chỉ, trạng thái.
- `shipping.dispatch_event`: event giao hàng đưa vào queue.
- `shipping.export_csv`: file xuất cho đối tác vận chuyển.
- `ops.shipping_metrics`: báo cáo số đơn theo tuần và khu vực.
- `logs.shipping_error`: log xử lý lỗi có request reference.
- `backup.orders_snapshot`: bản sao phục vụ khôi phục.

### 15.1. Bảng quyết định minh họa

| Asset | Nội dung và ngữ cảnh | Đề xuất phân loại để review | Ghi chú áp dụng |
|---|---|---|---|
| `orders.shipping_details` | Định danh người nhận, liên hệ, địa chỉ | `RESTRICTED` theo taxonomy mẫu | Bảo vệ cấp field, quyền theo đơn và mục đích |
| `shipping.dispatch_event` | Có thể mang tập trường giao hàng tối thiểu | Cần đối chiếu payload, thường không thấp hơn mức phù hợp với dữ liệu chứa | Kiểm tra event schema và DLQ |
| `shipping.export_csv` | Bản copy chứa nhiều đơn gửi bên nhận | Đánh giá toàn file và quyền export; mức có thể cao | Gắn mapping file–nhãn–người nhận–retention |
| `ops.shipping_metrics` | Số đơn tổng hợp theo tuần và vùng | Đánh giá lại, có thể khác raw source nếu giảm rủi ro đủ | Kiểm tra nhóm nhỏ, khả năng suy ngược |
| `logs.shipping_error` | Mã lỗi và request reference, đôi khi exception message | Phụ thuộc nội dung thực tế và khả năng liên kết | Không ghi raw request; sửa nguồn nếu có dữ liệu thừa |
| `backup.orders_snapshot` | Có thể chứa cả dữ liệu gốc | Bảo vệ theo nội dung snapshot và chính sách backup | Quyền restore, retention, xử lý dữ liệu đã xóa sau restore |

Đây là **phân tích đề xuất cho bài học**, không phải nhãn cuối cùng của một hệ thống đang hoạt động. Việc phê duyệt phải dựa vào chính sách, mục đích và bằng chứng thực tế.

### 15.2. Một quyết định bị tranh chấp

Nhóm phân tích muốn hạ `ops.shipping_metrics` xuống `PUBLIC` để công bố dashboard. Trước khi phê duyệt, Data Owner cần kiểm tra:

- Báo cáo chỉ có số lượng đơn hay kèm `customer_id`, địa chỉ hoặc mã vùng rất chi tiết?
- Có nhóm nào chỉ có một đơn làm lộ thông tin không?
- Có thể nối báo cáo với thông tin công khai khác để suy ra một người không?
- Quyền drill-down hoặc export có quay trở lại dữ liệu gốc không?
- Công bố có phù hợp mục đích và các nghĩa vụ áp dụng không?

Nếu thiếu dữ liệu để kết luận, giữ trạng thái `NEEDS_REVIEW` và dùng giới hạn truy cập tạm thời theo chính sách, không công bố chỉ vì dashboard có số liệu tổng hợp.

### 15.3. Gắn nhãn không đủ để giảm dữ liệu

Ngay cả khi `shipping.export_csv` được gắn `RESTRICTED`, file vẫn có thể chứa ngày sinh hoặc sở thích marketing không cần để giao hàng. Data minimization yêu cầu **loại trường dư khỏi contract xuất**, không chỉ đổi nhãn.

Tương tự, log đã phân loại không nên giữ số điện thoại và địa chỉ nguyên văn nếu mục đích điều tra có thể đạt bằng request reference, mã lỗi và thời điểm.

## 16. Bài thực hành: gán manual label cho một bộ dữ liệu mới

**Tình huống:** Nhóm sản phẩm triển khai chức năng gửi biên nhận PDF sau khi khách hoàn tất đơn hàng. Dữ liệu đi qua Order DB, Receipt Service, object storage, email provider, log, queue retry, backup và staging. Một số PDF chứa tên người mua, email và chi tiết giao dịch; có tài liệu khác là mẫu biên nhận giả dùng cho QA.

### 16.1. Nhiệm vụ

1. Liệt kê **ít nhất sáu asset** cần phân loại, phân biệt file biên nhận thật, template, log, archive và bản sao test.
2. Xác định **data category**, khả năng nhận diện và tác động với mỗi asset; không chỉ dựa vào tên file `receipt.pdf`.
3. Viết **purpose statement** ngắn cho việc tạo, gửi và cho phép tải lại biên nhận.
4. Đề xuất nhãn theo taxonomy minh họa `PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`RESTRICTED` và **ghi lý do**. Phân biệt nhãn đề xuất với đã phê duyệt.
5. Xác định ai có quyền **đề xuất, phê duyệt, sửa, xem metadata và đọc nội dung**, và vì sao các quyền không nên tự động trùng nhau.
6. Đề xuất metadata record cho một PDF đã xuất, gồm `file_id`, source asset, nhãn, policy version, owner, người nhận, retention và review state.
7. Mô tả cách nhãn theo PDF qua object storage, email provider, export và backup, cũng như fallback nếu metadata nhãn bị mất.
8. Trình bày ba thay đổi có thể kích hoạt review lại: thêm trường, thêm đối tác, sử dụng cho phân tích khác, đổi retention, đưa production data vào staging.
9. Nêu **năm bằng chứng kiểm tra** cho quyền tải, mapping nhãn, masking/log, retention và data test.
10. Giải thích vì sao việc đánh dấu `RESTRICTED` không thay thế giảm trường trong PDF hoặc yêu cầu xóa/hết hạn theo chính sách.

### 16.2. Lời giải minh họa

**Purpose statement:** “Sử dụng email nhận biên nhận và nội dung giao dịch cần thiết để lập, gửi và cho phép người mua truy xuất biên nhận của đơn đã hoàn tất theo phạm vi được phê duyệt.”

| Asset | Đề xuất cần review | Lý do và kiểm soát |
|---|---|---|
| Biên nhận PDF thật | `CONFIDENTIAL` hoặc `RESTRICTED` theo tác động/chính sách | Chứa thông tin giao dịch gắn cá nhân; quyền tải theo đơn và giới hạn thời gian |
| Biên nhận PDF synthetic | Đánh giá riêng, có thể thấp hơn nếu thực sự không liên kết người thật | QA cần dữ liệu giả không chứa thông tin production |
| `receipt_email_event` | Phân loại theo bộ trường thực nhận | Tránh gửi toàn bộ customer object hoặc token |
| Email provider copy | Bảo vệ theo dữ liệu gửi và yêu cầu bên nhận | Xác định mục đích, trách nhiệm, retention và đường xử lý yêu cầu |
| Object storage | Bảo vệ theo PDF thực tế, không chỉ tên bucket | ACL, link tải và object lifecycle |
| Log gửi biên nhận | Phân loại theo request reference và nội dung thực | Không log raw PDF, email hoặc token khi không cần |
| Backup | Bảo vệ theo snapshot, chính sách riêng | Quyền restore và xử lý dữ liệu hết hạn sau khôi phục |

**Giải thích cần có:** Một file PDF giả tạo từ nội dung synthetic có thể không cần nhãn bằng PDF thật, nhưng phải kiểm tra xem ảnh, email và số điện thoại có thuộc người thật hoặc còn liên kết không. Hạ nhãn dựa trên việc đổi tên file là sai.

**Năm bằng chứng mẫu:** quyết định owner phê duyệt; mapping file ID–label–policy; test người khác đơn không tải được PDF; test log không có raw PDF/token trong đường lỗi; lifecycle report và xác minh môi trường staging dùng dữ liệu giả lập.

### 16.3. Tiêu chí tự chấm

Bài làm tốt phải giải thích được **đơn vị phân loại**, **lý do chọn mức**, **người có trách nhiệm**, **trạng thái phê duyệt**, **dòng dữ liệu và bản sao**, đồng thời nêu **biện pháp thực thi và bằng chứng**. Không tự gán điều kiện pháp lý hoặc số ngày retention cố định khi chưa có chính sách áp dụng.

## 17. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| “Manual label là người dùng chọn màu theo ý thích.” | Không nhất quán, khó giải trình | Có taxonomy, tiêu chí, scope và người phê duyệt |
| “Có nhãn là có quyền truy cập phù hợp.” | API/export vẫn mở quá rộng | Tách nhãn, quyền và kiểm chứng server-side |
| “PII luôn tương đương RESTRICTED.” | Bỏ qua bối cảnh, mức tác động và policy | Đánh giá nhãn theo tiêu chí được phê duyệt |
| “Không có tên là không có personal data.” | Bỏ sót ID gián tiếp, khả năng join, behavioral history | Kiểm tra khả năng liên kết với cá nhân |
| “Đã masking hoặc hash nên có thể tự hạ nhãn.” | Dữ liệu gốc và bảng mapping có thể còn | Đánh giá lại thực chất, có phê duyệt và kiểm tra bản sao |
| “DLP đề xuất thì cứ chấp nhận.” | False positive/negative, nhãn sai | Human review theo rủi ro và bằng chứng |
| “Manual label không cần ghi lý do.” | Người kế tiếp không biết vì sao chọn mức | Lưu `decision_ref`, policy và rationale tối thiểu |
| “Chỉ cần gắn nhãn ở bảng gốc.” | Log, export, queue, backup hoặc đối tác mất nhãn | Data map, propagation/mapping và fallback |
| “Người xem dữ liệu có thể tự hạ nhãn.” | Quyền và nơi nhận có thể mở rộng không kiểm soát | Tách quyền đề xuất/phê duyệt/sửa và audit |
| “Dataset tổng hợp luôn PUBLIC.” | Nhóm nhỏ có thể suy ra người | Kiểm tra rủi ro suy luận và bối cảnh công bố |
| “Nhãn đúng một lần là dùng mãi.” | Schema, mục đích, bên nhận và policy thay đổi | Trigger rà soát, version và xử lý `STALE` |
| “Gắn nhãn để giữ dữ liệu lâu hơn.” | Tăng bản sao không phục vụ mục đích | Retention theo nghĩa vụ/mục đích và minimization |
| “Đã xóa database thì bản sao cũng hết.” | Export, cache, backup và vendor vẫn lưu | Deletion workflow và xác minh theo từng nơi |

## 18. Checklist gán nhãn thủ công có kiểm soát

- [ ] Đã xác định rõ scope: field, record, dataset, file, event hay data flow.
- [ ] Có `asset_id`, owner và mục đích xử lý đã được mô tả.
- [ ] Đã dùng taxonomy và tiêu chí nhãn đang có hiệu lực.
- [ ] Đã xem nội dung, khả năng định danh gián tiếp, tập kết hợp và tác động CIA.
- [ ] Đã xét dữ liệu cá nhân, dữ liệu kinh doanh, secret và thông tin nhạy cảm từ bối cảnh.
- [ ] Không đưa dữ liệu thật không cần thiết vào hồ sơ review hoặc ticket.
- [ ] Nhãn đề xuất có lý do, nguồn và trạng thái rõ; không đánh dấu `VERIFIED` khi chưa kiểm tra.
- [ ] Người đề xuất, người phê duyệt và người triển khai quyền được phân công rõ.
- [ ] Có version, thời điểm, policy reference và lịch sử thay đổi.
- [ ] Có quy trình riêng khi gỡ/hạ nhãn hoặc giải quyết hai đề xuất mâu thuẫn.
- [ ] Các API, export, event, cache, log, backup, staging và bên thứ ba có mapping và mức bảo vệ phù hợp.
- [ ] Gắn nhãn không thay thế tối thiểu hóa dữ liệu, masking, phân quyền và đánh giá điều kiện xử lý.
- [ ] Có retention rule, deletion path, owner và kết quả kiểm chứng theo từng nơi.
- [ ] Đã kiểm tra nhãn bị mất khi sao chép/biến đổi; có fallback không mặc định `PUBLIC`.
- [ ] Có trigger đánh giá lại khi thêm field, mục đích, consumer, bên nhận hoặc thay đổi chính sách.
- [ ] Có bằng chứng thực thi: quyền, log redaction, export, lifecycle và review tài sản quan trọng.

**Ghi nhớ:** **Manual label là quyết định phân loại có con người chịu trách nhiệm**, không phải một biểu tượng trang trí hay kết luận tự động về tính hợp pháp của xử lý dữ liệu. Nhãn có giá trị khi **đúng nội dung và ngữ cảnh, có căn cứ, có phạm vi và lịch sử rõ ràng, được truyền tới đúng nơi xử lý** và dẫn tới các biện pháp thật sự về **thu thập tối thiểu, hạn chế chia sẻ, masking, retention, xóa và bảo vệ log, backup, export, dữ liệu kiểm thử** trong toàn bộ vòng đời.
