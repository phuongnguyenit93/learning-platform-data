# Phân loại cho dữ liệu phi cấu trúc

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện các nguồn **dữ liệu phi cấu trúc** và lý giải vì sao chỉ nhìn tên file hoặc nơi lưu trữ là chưa đủ để đánh giá độ nhạy cảm.
- Thiết kế quy trình kiểm kê, trích xuất, phát hiện và **gắn nhãn phân loại** cho tài liệu, email, hình ảnh, âm thanh, hội thoại và log.
- Kết hợp nội dung, ngữ cảnh nghiệp vụ, mục đích xử lý và mức độ tin cậy của bộ phát hiện khi ra quyết định.
- Chuyển nhãn thành biện pháp bảo vệ: phân quyền, masking, giới hạn chia sẻ, retention, xóa dữ liệu, bảo vệ bản sao và dữ liệu kiểm thử.
- Kiểm tra chất lượng phân loại, xử lý trường hợp không đọc được nội dung và quản lý sự thay đổi trong vòng đời dữ liệu.

Bài học thuộc phạm vi **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: phân loại là cơ sở để thu thập đúng mức cần thiết, giới hạn mục đích sử dụng và bảo vệ dữ liệu ở mọi bản sao hoặc hệ thống tiếp nhận.

## 1. Dữ liệu phi cấu trúc là gì và vì sao khó phân loại?

Dữ liệu phi cấu trúc là thông tin không được tổ chức sẵn thành những cột và kiểu dữ liệu ổn định để hệ thống có thể kiểm tra trực tiếp như một bảng quan hệ. Nội dung có thể nằm trong đoạn văn tự do, file đính kèm, ảnh chụp, bản ghi âm hoặc nhiều lớp của một tài liệu. Một file có metadata có cấu trúc **không có nghĩa** phần nội dung bên trong cũng đã được phân loại.

Ví dụ, một email có các trường `from`, `to` và `subject`, nhưng thông tin nhạy cảm có thể xuất hiện trong thân thư, chuỗi thư được trích dẫn, hình ảnh nhúng hoặc file PDF đính kèm. Tương tự, file PDF có thể chứa cả văn bản chọn được, trang scan cần OCR, ghi chú hoặc metadata tác giả.

| Nguồn dữ liệu | Thông tin nhạy cảm có thể ẩn ở đâu? | Điểm cần chú ý khi phân loại |
| --- | --- | --- |
| Email, chat, ticket hỗ trợ | Nội dung tự do, lịch sử trích dẫn, chữ ký, file đính kèm, đường dẫn chia sẻ | Phải xem cả chuỗi hội thoại và tài liệu liên quan |
| DOCX, PDF, slide, spreadsheet đính kèm | Văn bản, bảng, ảnh, bình luận, thay đổi được theo dõi, thuộc tính tài liệu | Trích xuất nhiều lớp; không chỉ đọc đoạn văn hiển thị |
| Ảnh, screenshot, bản scan | Chữ trong ảnh, giấy tờ tùy thân, khuôn mặt, mã QR, metadata vị trí | OCR và kiểm tra metadata; công cụ nhận diện ảnh có thể bỏ sót |
| Ghi âm, video | Lời nói, phụ đề, thông tin xuất hiện trên khung hình, giọng nói | Có thể cần ASR (nhận dạng giọng nói) và phân tích hình ảnh phù hợp mục đích |
| Log, trace, dump lỗi | Token, cookie, địa chỉ, tham số URL, nội dung request, stack trace | Dữ liệu nhạy cảm có thể lọt vào hệ thống quan sát hoặc lưu trữ dài hạn |
| Tập văn bản phục vụ tìm kiếm/AI | Document chunk, bản tóm tắt, chỉ mục, embedding, kết quả truy xuất | Dữ liệu dẫn xuất có thể vẫn phản ánh nội dung hoặc quyền truy cập của nguồn |

**Phân loại dữ liệu** là việc xác định mức độ bảo vệ cần thiết dựa trên nội dung, bối cảnh và tác động khi bị lộ, thay đổi hoặc dùng sai mục đích. **Tối thiểu hóa dữ liệu** là chỉ thu thập, xử lý, lưu giữ và chia sẻ lượng dữ liệu cần thiết cho mục đích đã xác định. Hai hoạt động liên kết chặt chẽ: nhãn phân loại cho biết dữ liệu cần được bảo vệ thế nào; đánh giá mục đích cho biết dữ liệu có nên tồn tại ở một bước xử lý hay không.

## 2. Thiết kế mức phân loại và phạm vi áp dụng

Một tổ chức có thể dùng bốn mức sau làm **ví dụ chính sách nội bộ**. Tên và số mức cần được điều chỉnh theo rủi ro, yêu cầu hợp đồng và nghĩa vụ pháp lý thực tế.

| Nhãn ví dụ | Đặc điểm | Ví dụ dữ liệu phi cấu trúc | Kiểm soát điển hình |
| --- | --- | --- | --- |
| `PUBLIC` — Công khai | Đã được phê duyệt công bố rộng rãi | Tài liệu quảng bá đã xuất bản, thông báo công khai | Kiểm tra phiên bản được phép công bố, tính toàn vẹn |
| `INTERNAL` — Nội bộ | Phục vụ hoạt động nội bộ, lộ lọt gây ảnh hưởng thấp hoặc vừa | Hướng dẫn vận hành chung, trao đổi công việc không nhạy cảm | Xác thực, quyền đọc theo nhân sự hoặc nhóm |
| `CONFIDENTIAL` — Mật | Thông tin kinh doanh, đối tác hoặc cá nhân cần giới hạn theo nhiệm vụ | Hợp đồng chưa công bố, thông tin khách hàng trong hồ sơ hỗ trợ | Quyền theo vai trò và mục đích, mã hóa, hạn chế chia sẻ, theo dõi truy cập |
| `RESTRICTED` — Hạn chế nghiêm ngặt | Dữ liệu có hậu quả cao nếu bị lộ hoặc lạm dụng | Bản scan giấy tờ định danh, khóa bí mật, bộ hồ sơ cá nhân đặc biệt nhạy cảm | Chỉ người được phép và có nhu cầu, masking/redaction, kiểm soát xuất dữ liệu, phê duyệt ngoại lệ |

Không suy ra độ nhạy cảm chỉ từ **định dạng**: cùng là `.pdf`, một tờ giới thiệu sản phẩm có thể là `PUBLIC`, còn một bản scan giấy tờ định danh có thể là `RESTRICTED`. Cũng không tự động coi mọi dữ liệu cá nhân là cùng một mức; rủi ro phụ thuộc loại thông tin, khả năng liên kết định danh, quy mô, đối tượng liên quan, bối cảnh và quy định áp dụng.

Phân biệt hai lớp thông tin:

- **Loại dữ liệu phát hiện được:** số định danh, thông tin liên hệ, tài khoản, dữ liệu tài chính, dữ liệu sức khỏe, bí mật truy cập, thông tin kinh doanh hoặc nội dung được hợp đồng bảo vệ.
- **Nhãn bảo vệ cuối cùng:** kết quả đánh giá loại dữ liệu cùng ngữ cảnh, mục đích, tác động và các chính sách liên quan.

Một tài liệu có thể chứa nhiều đoạn với độ nhạy cảm khác nhau. Khi hệ thống chỉ hỗ trợ **một nhãn cho toàn file**, thông thường dùng mức bảo vệ cao nhất trong nội dung có liên quan; nếu có phân quyền ở mức đoạn hoặc trường, vẫn phải bảo vệ các bản sao, tóm tắt và phần trích xuất theo nhãn phù hợp. Khi tài liệu được phép công khai sau biên tập, cần tạo **bản đã loại bỏ thông tin nhạy cảm**, rà soát độc lập và cấp nhãn mới cho chính bản đó; không tự hạ nhãn của bản gốc.

## 3. Quy trình phân loại đầu cuối

```mermaid
flowchart TD
    A["Kiểm kê nguồn và chủ sở hữu"] --> B["Thu thập tối thiểu, lưu provenance"]
    B --> C["Trích xuất văn bản / OCR / ASR / metadata"]
    C --> D{"Trích xuất đủ tin cậy?"}
    D -- "Không" --> E["Cách ly hoặc hạn chế truy cập, chuyển kiểm tra"]
    D -- "Có" --> F["Phát hiện dấu hiệu nhạy cảm"]
    F --> G["Đối chiếu ngữ cảnh, mục đích và chính sách"]
    G --> H{"Đủ tin cậy để quyết định?"}
    H -- "Không" --> I["Người có thẩm quyền rà soát"]
    H -- "Có" --> J["Gắn nhãn và lý do"]
    I --> J
    E --> I
    J --> K["Áp dụng quyền truy cập, chia sẻ, masking, retention"]
    K --> L["Giám sát, tái phân loại và xóa đúng hạn"]
```

### Bước 1 — Kiểm kê tài sản và đường đi của dữ liệu

Ghi nhận kho lưu trữ, loại nguồn, chủ sở hữu, bộ phận chịu trách nhiệm, hệ thống nhận dữ liệu, mục đích xử lý, đối tượng được phép truy cập, thời hạn lưu giữ, nơi có bản sao và bên nhận chia sẻ. Kiểm kê có thể bao gồm object storage, ổ chia sẻ, thư điện tử, ticket, ứng dụng chat, log, kho backup, hệ thống kiểm thử và chỉ mục tìm kiếm.

Mỗi tài sản cần có định danh ổn định để có thể lần theo các phiên bản, bản trích xuất và bản dẫn xuất. Không cần sao chép toàn bộ nội dung vào bảng kiểm kê; metadata về nguồn, quyền sở hữu, nhãn và chính sách thường đủ cho công tác quản trị.

### Bước 2 — Trích xuất có kiểm soát

Chọn bộ trích xuất phù hợp: parser cho file văn bản, OCR cho ảnh hoặc trang scan, ASR cho âm thanh, bộ đọc metadata cho hình ảnh/tài liệu. Với email, duyệt cả phần đính kèm và thông điệp được chuyển tiếp. Với PDF, kiểm tra cả trang không có lớp văn bản.

Hoạt động OCR/ASR có thể tự tạo thêm một bản chứa dữ liệu nhạy cảm. Vì vậy, bộ nhớ tạm, hàng đợi, kết quả nhận dạng và log của pipeline phải được bảo vệ và xóa theo chính sách. Nếu dịch vụ trích xuất là bên thứ ba, cần kiểm tra quyền gửi dữ liệu, mục đích, nơi xử lý và retention trước khi sử dụng.

**Không đọc được không đồng nghĩa với an toàn:** file bị khóa, hỏng, định dạng lạ hoặc độ chính xác OCR kém phải nhận trạng thái `REVIEW_REQUIRED`, bị giới hạn truy cập trong khi chờ kiểm tra theo mức rủi ro của luồng xử lý.

### Bước 3 — Phát hiện tín hiệu nhạy cảm

Kết hợp nhiều kỹ thuật, bởi mỗi kỹ thuật đều có giới hạn:

| Kỹ thuật | Phù hợp với | Giới hạn điển hình |
| --- | --- | --- |
| Quy tắc mẫu, regex và checksum | Số định danh theo định dạng, mã, token có tiền tố nhận biết | Dễ nhầm số ngẫu nhiên; dữ liệu có khoảng trắng hoặc OCR sai dễ bị bỏ sót |
| Từ điển và nhãn nghiệp vụ | Tên dự án mật, thuật ngữ hợp đồng, biểu mẫu đặc thù | Cần cập nhật và quản lý từ khóa, có thể phát hiện dư |
| Named Entity Recognition (NER) | Tên người, địa điểm, tổ chức, thông tin liên hệ trong câu tự do | Kết quả phụ thuộc ngôn ngữ, ngữ cảnh và chất lượng văn bản |
| Bộ nhận diện bí mật | API key, private key, token, credential | Không bảo đảm phát hiện mọi loại bí mật, đặc biệt bí mật tùy biến |
| Bộ phân loại nội dung/ML | Chủ đề hồ sơ, loại tài liệu, đoạn mô tả nhạy cảm | Có xác suất sai; cần kiểm chứng theo bộ dữ liệu thực tế |
| Kiểm tra thủ công | Trường hợp biên, tài liệu đặc biệt, nhãn được khiếu nại | Tốn nhân lực; người duyệt cũng phải được cấp quyền phù hợp |

Một kết quả phát hiện nên có `type`, `source_location` (ví dụ `attachment.pdf, trang 2`), `confidence`, phiên bản bộ phát hiện và phần giải thích **đã che thông tin nhạy cảm**. Không ghi toàn bộ đoạn chứa dữ liệu thật vào log chỉ để giải thích quyết định.

### Bước 4 — Quyết định nhãn dựa trên ngữ cảnh

Bộ phát hiện thấy một dãy số giống mã định danh chưa đủ để kết luận. Cần hỏi: tài liệu thuộc quy trình nào? Dữ liệu nói về ai? Có gắn với tên, địa chỉ hoặc hồ sơ khác không? Mục đích xử lý đã được xác định chưa? Ai là người nhận hợp lệ? Nếu lộ lọt, chỉnh sửa hoặc sử dụng sai thì hậu quả là gì?

Tạo cơ chế chuyển người duyệt khi kết quả xung đột, thiếu độ tin cậy, có yêu cầu giảm nhãn hoặc chưa xác định rõ mục đích. Người duyệt cần được cấp quyền hợp lệ, ghi nhận quyết định, lý do và thời điểm. Khi có dấu hiệu bí mật truy cập, ngoài việc gắn nhãn còn phải áp dụng quy trình xử lý/thu hồi hoặc xoay vòng bí mật thích hợp.

### Bước 5 — Gắn nhãn và thực thi chính sách

Nhãn nên đi kèm tài sản thông qua metadata hoặc cơ chế nhãn được hệ thống lưu trữ hỗ trợ; đồng thời lưu nhãn trong danh mục quản trị có liên kết đến đúng phiên bản. Đừng dựa vào tên file như `_private.pdf` để thực thi bảo vệ.

Tại các điểm tải lên, mở tài liệu, tìm kiếm, tải xuống, gửi email, gọi API và xuất dữ liệu, chính sách cần kiểm tra **người dùng + vai trò + mục đích + nhãn + hành động**. Nhãn có thể thay đổi khi nội dung được bổ sung hoặc chính sách đổi, do đó phải hỗ trợ quét lại và áp dụng lại quyền.

## 4. Ví dụ xuyên suốt: ticket hỗ trợ có file scan

Một khách hàng gửi email đến bộ phận hỗ trợ với nội dung “Tôi muốn thay đổi thông tin hợp đồng” và đính kèm `giay-to.pdf`. File đính kèm gồm một trang scan có tên, ảnh chân dung, số định danh và địa chỉ. Hệ thống OCR nhận ra thông tin trên trang scan; bộ phát hiện gắn tín hiệu “thông tin định danh trực tiếp”, còn ngữ cảnh cho biết đây là hồ sơ phục vụ **xác minh yêu cầu hỗ trợ**.

Quyết định minh họa: đánh dấu file gốc `RESTRICTED`, giới hạn truy cập cho nhóm xử lý có nhiệm vụ cụ thể, chỉ hiển thị phần số định danh đã masking trong giao diện phổ thông, không dùng nội dung để huấn luyện mô hình hoặc đưa vào chỉ mục tìm kiếm toàn công ty. Thời hạn lưu giữ phải dựa trên yêu cầu nghiệp vụ và pháp lý đã được duyệt; không mặc định giữ vĩnh viễn sau khi đóng ticket.

Một bản ghi metadata *giả lập*, không chứa thông tin cá nhân thật:

```yaml
asset_id: CASE-482-ATTACHMENT-01
source: "support-ticket/CASE-482/giay-to.pdf"
owner: "support-operations"
purpose: "xac-minh-yeu-cau-dieu-chinh-hop-dong"
classification: RESTRICTED
detected_categories:
  - identity_document
  - direct_identifier
evidence:
  location: "page=1, OCR"
  excerpt: "[DA_CHE_SO_DINH_DANH]"
  detector_version: "dlp-policy-v3"
review:
  required: true
  reason: "ho-so-dinh-danh-co-tac-dong-cao"
controls:
  access_roles: ["assigned_case_handler", "authorized_privacy_reviewer"]
  export: "approval_required"
  display: "masked_by_default"
  searchable_org_wide: false
  ai_training: false
retention_policy_ref: "support-identity-proof-policy"
```

Ở ví dụ này, `retention_policy_ref` trỏ đến chính sách đã được phê duyệt; giá trị trong ví dụ **không tạo ra thời hạn lưu giữ thực tế**. Tương tự, `confidence` do OCR hoặc bộ phát hiện cung cấp chỉ là tín hiệu để quyết định có cần rà soát, không phải bằng chứng tuyệt đối rằng hệ thống đã phát hiện đủ mọi dữ liệu nhạy cảm.

Nếu cần chuyển ticket cho nhóm khác, chỉ chuyển những trường cần thiết cho công việc mới, chẳng hạn mã yêu cầu, loại thay đổi và trạng thái xác minh. Không tự động sao chép bản scan vào tất cả email, báo cáo hoặc dashboard.

## 5. Phân loại theo đơn vị nội dung và dữ liệu dẫn xuất

Một tài sản phi cấu trúc có thể có cấu trúc lồng nhau: **email → file đính kèm → trang → đoạn văn → thực thể**. Nên giữ hai thông tin: mức nhạy cảm của phần nhỏ nhất có thể kiểm soát và mức bảo vệ tổng thể của bản chứa nó.

- **Nội dung hỗn hợp:** một trang có thông tin công khai và một số định danh. Nếu chia sẻ nguyên trang thì phải bảo vệ theo phần nhạy cảm nhất; nếu chia sẻ bản đã redaction, kiểm tra rằng nội dung bị che không thể khôi phục từ lớp văn bản, comment, lịch sử chỉnh sửa hoặc file gốc nhúng bên trong.
- **Tài liệu ghép:** file ZIP, email nhiều đính kèm và bộ hồ sơ phải duyệt từng thành phần. Khi đóng gói lại, nhãn của gói phản ánh rủi ro của những thành phần được đưa vào.
- **Bản tóm tắt/bản dịch:** tuy ít chữ hơn bản gốc nhưng có thể tiết lộ thông tin tương tự. Phân loại theo nội dung thực tế và ngữ cảnh chia sẻ, tránh tự động giảm nhãn.
- **Chunk và embedding trong RAG:** mỗi chunk cần giữ định danh nguồn, nhãn, quyền truy cập và phiên bản chính sách. Vector index, cache câu trả lời và kết quả truy xuất phải được xem xét như dữ liệu dẫn xuất nhạy cảm. Truy xuất phải lọc quyền trên nguồn dữ liệu **trước khi đưa nội dung vào ngữ cảnh mô hình**, kể cả khi người dùng có thể đoán đúng từ khóa.
- **Ảnh và giọng nói:** một bản OCR hay transcript có thể mất ngữ cảnh quan trọng. Giữ liên kết đến bản gốc để rà soát có quyền; chỉ lưu bản trung gian khi thật sự cần.

Ví dụ, một file hợp đồng có nhãn `CONFIDENTIAL` được chia thành 40 chunk cho bộ máy tìm kiếm. Không thể cho phép người dùng thiếu quyền đọc hợp đồng xem 40 chunk chỉ vì chúng nằm trong một hệ thống tìm kiếm mới. Nếu tài liệu gốc bị rút quyền hoặc bị xóa theo chính sách, phải xử lý các chunk, embedding, chỉ mục và cache liên quan theo quy trình nhất quán.

## 6. Từ nhãn đến tối thiểu hóa và kiểm soát vòng đời

Phân loại chỉ phát huy tác dụng khi quyết định bảo vệ được thực thi nhất quán ở mọi điểm dùng dữ liệu.

| Giai đoạn | Kiểm soát được dẫn dắt bởi nhãn |
| --- | --- |
| Thu thập | Chỉ nhận trường, trang hoặc bản đính kèm cần thiết; giải thích mục đích; chặn thu thập dư nếu có thể |
| Lưu trữ | Gắn owner, nhãn, mục đích, retention; mã hóa theo yêu cầu; hạn chế quyền truy cập; bảo vệ bản gốc và metadata |
| Hiển thị và xử lý | Masking trên UI, redaction khi xuất tài liệu, phân quyền theo vai trò và mục đích, hạn chế tải xuống/sao chép |
| Chia sẻ | Kiểm tra người nhận, phạm vi dữ liệu, hợp đồng và yêu cầu pháp lý; cấp quyền có thời hạn khi phù hợp; lưu nhật ký quyết định |
| Log và quan sát | Tránh ghi payload nhạy cảm, secret, prompt hoặc toàn bộ câu trả lời; lọc/che trước khi ghi; hạn chế truy cập log |
| Kiểm thử và phân tích | Ưu tiên dữ liệu tổng hợp; nếu dùng bản sao đã khử định danh thì kiểm tra nguy cơ tái định danh và quyền truy cập |
| Backup và khôi phục | Kế thừa nhãn, mã hóa, quyền và thời hạn; giới hạn người được restore; có cách xử lý yêu cầu xóa trong phạm vi khả thi |
| Kết thúc mục đích | Áp dụng retention đã duyệt, xóa hoặc ẩn danh hóa theo chính sách; xử lý file gốc, bản trích xuất, cache, chỉ mục và bản sao liên quan |

**Masking** thường che một phần giá trị lúc hiển thị, chẳng hạn `****1234`; dữ liệu gốc vẫn có thể tồn tại trong hệ thống nguồn. **Redaction** loại bỏ nội dung không được chia sẻ khỏi bản xuất và phải kiểm tra khả năng khôi phục. **Ẩn danh hóa** cần đánh giá nguy cơ tái định danh từ các nguồn kết hợp; chỉ thay tên bằng mã giả không tự động bảo đảm dữ liệu đã vô danh.

Retention không thể áp chung một số ngày cho mọi tài liệu: thời hạn phụ thuộc mục đích, nghĩa vụ lưu giữ, căn cứ pháp lý và chính sách doanh nghiệp. Khi hết hạn, quy trình xóa cần theo dõi cả bản sao và dữ liệu dẫn xuất; các giới hạn kỹ thuật của backup phải được ghi rõ, kiểm soát và xử lý theo quy trình được phê duyệt.

Với hệ thống AI, cần đặt kiểm tra quyền và phân loại trước khi đưa dữ liệu vào prompt, công cụ tìm kiếm hoặc dịch vụ bên ngoài. Việc masking trong giao diện người dùng không bảo vệ được dữ liệu nếu bản gốc vẫn được gửi nguyên vẹn vào prompt hoặc ghi vào log.

## 7. Tự động hóa và xử lý lỗi an toàn

Quy trình tự động có thể dùng bảng quyết định minh họa sau:

| Tình huống | Hành động khuyến nghị |
| --- | --- |
| Nội dung được phê duyệt công khai, không có tín hiệu nhạy cảm và provenance rõ ràng | Có thể gắn `PUBLIC` theo quy trình phê duyệt |
| Phát hiện điều khoản hợp đồng chưa công bố, ngữ cảnh nhất quán | Gắn ít nhất `CONFIDENTIAL` theo chính sách tổ chức |
| Phát hiện bí mật truy cập hoặc giấy tờ định danh nhạy cảm | Gắn `RESTRICTED`, hạn chế luồng chia sẻ và chuyển xử lý phù hợp |
| Nhiều bộ phát hiện cho kết quả mâu thuẫn hoặc độ tin cậy thấp | Chuyển người rà soát; giữ giới hạn truy cập tạm thời |
| File không parse được, OCR bị lỗi hoặc bản scan không rõ | Đánh dấu `REVIEW_REQUIRED`, không cho đi qua luồng công khai tự động |
| Người dùng yêu cầu giảm nhãn hoặc cấp quyền chia sẻ ngoài | Kiểm tra nội dung mới, mục đích, quyền phê duyệt và lưu dấu vết |

`REVIEW_REQUIRED` nên là **trạng thái xử lý**, không phải cấp phân loại thứ năm. Khi cần, một tài sản vừa có nhãn bảo vệ tạm thời vừa có trạng thái đang chờ kiểm tra. Không tự động cho phép công khai chỉ vì bộ phát hiện không trả về kết quả.

Cần có đường đi cho sự cố: ai nhận cảnh báo, thời gian phản hồi phù hợp mức rủi ro, cách khóa chia sẻ, cách sửa nhãn, xử lý bản đã xuất và cập nhật quy tắc để tránh lặp lại. Việc tự động tái phân loại nên kích hoạt khi có bản tài liệu mới, quyền truy cập thay đổi, công cụ phân loại được nâng cấp hoặc chính sách được cập nhật.

## 8. Kiểm thử chất lượng phân loại

Cần xây dựng tập kiểm thử có dữ liệu giả hoặc được phép dùng, gồm cả những tình huống khó: tiếng Việt không dấu, lỗi OCR, nhiều định dạng file, tài liệu hỗn hợp, trích dẫn email, văn bản có số dễ gây nhầm, hình ảnh chụp nghiêng và dữ liệu trong metadata.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Brochure đã được duyệt công khai | `PUBLIC` nếu quy trình phát hành xác nhận và không còn nội dung ẩn nhạy cảm |
| Ghi chú vận hành nội bộ không nhạy cảm | `INTERNAL`; không chia sẻ công khai tự động |
| Hợp đồng chưa công bố | `CONFIDENTIAL`; chỉ người có nhiệm vụ được truy cập |
| File scan giấy tờ định danh trong ticket | `RESTRICTED`; OCR, masking và hạn chế xuất dữ liệu |
| Log chứa token thử nghiệm giả lập | Phát hiện bí mật và ngăn log/phát tán tiếp; xử lý mức bảo vệ phù hợp |
| PDF lỗi parser hoặc ảnh scan quá mờ | `REVIEW_REQUIRED`; không tự gắn nhãn thấp |
| Chunk tìm kiếm lấy từ tài liệu bị hạn chế | Kế thừa liên kết quyền nguồn; truy xuất tuân thủ quyền |

Các chỉ số cần theo dõi:

- **Precision (độ chính xác của cảnh báo):** trong những mục bị đánh dấu nhạy cảm, tỷ lệ thật sự nhạy cảm là bao nhiêu? Precision thấp làm tăng xử lý nhầm và gây cản trở.
- **Recall (độ bao phủ phát hiện):** trong những mục thật sự nhạy cảm, tỷ lệ được phát hiện là bao nhiêu? Recall thấp dẫn đến bỏ lọt.
- **False negative theo mức độ:** đặc biệt theo dõi bỏ sót dữ liệu có rủi ro cao như secret và tài liệu định danh.
- **Tỷ lệ cần người duyệt, thời gian xử lý, độ trễ pipeline và số bản phân loại lại:** cho biết khả năng vận hành khi quy mô dữ liệu tăng.
- **Độ phủ kiểm kê:** tỷ lệ kho và tài sản đã có owner, nhãn, mục đích, retention và kiểm soát tương ứng.

Khi đánh giá, tách tập dữ liệu theo loại nguồn, ngôn ngữ và chất lượng đầu vào; dùng nhãn chuẩn do người có trách nhiệm xác nhận. Đừng dùng chỉ một con số accuracy tổng thể: bộ dữ liệu có nhiều tài liệu ít nhạy cảm có thể che giấu khả năng bỏ sót nhóm `RESTRICTED`.

## 9. Các sai lầm thường gặp

1. **Phân loại theo đuôi file hoặc tên thư mục:** bỏ lọt nội dung nhạy cảm trong ảnh, PDF scan, bình luận, log và file đính kèm.
2. **Coi quét không phát hiện là an toàn:** parser hoặc OCR có thể lỗi; danh sách regex không bao phủ hết ngôn ngữ tự nhiên và bí mật tùy biến.
3. **Gắn nhãn nhưng không cưỡng chế quyền:** bản gốc bị giới hạn nhưng bản tóm tắt, chunk tìm kiếm hay link chia sẻ lại mở rộng quyền.
4. **Masking hình thức:** che ký tự trên UI hoặc đặt hình chữ nhật lên PDF mà không loại bỏ lớp văn bản có thể sao chép.
5. **Thu thập rồi mới nghĩ đến retention:** tích tụ bản scan, transcript, log và bản sao kiểm thử dù mục đích ban đầu đã hoàn tất.
6. **Đẩy tài liệu nhạy cảm qua dịch vụ bên ngoài theo mặc định:** làm phát sinh bên xử lý và bản sao mới trước khi có kiểm soát mục đích, phạm vi và quyền.
7. **Hạ nhãn không có phê duyệt:** nhất là sau khi biên tập, xuất bản hoặc thay đổi chủ sở hữu.

## 10. Bài thực hành ngắn

Giả sử một nhóm xây dựng cổng tiếp nhận yêu cầu khách hàng, có ba tài sản:

- **A:** mẫu hướng dẫn điền biểu mẫu đã được phê duyệt đăng công khai.
- **B:** email nội bộ trao đổi về lỗi giao diện, có link tới hệ thống staging và không chứa secret.
- **C:** ảnh chụp giấy tờ định danh gửi kèm ticket, đã được OCR và chia thành văn bản để tìm kiếm nội bộ.

Hãy xác định nhãn, đối tượng được phép đọc, dữ liệu cần giữ lại và một trường hợp phải tái phân loại.

**Đáp án tham khảo:** A có thể là `PUBLIC` sau kiểm tra phiên bản phát hành; B thường là `INTERNAL` và chỉ chia sẻ cho người liên quan; C nên được xử lý ở mức `RESTRICTED` theo chính sách ví dụ, giới hạn người xử lý ticket và không cho phép tìm kiếm toàn công ty. Chỉ giữ các trường từ C cần cho mục đích xác minh, quản lý file gốc và OCR theo retention đã duyệt. Nếu C được redaction để chuyển cho bộ phận khác, phải kiểm tra kỹ bản được xuất trước khi gắn nhãn hoặc quyền mới cho **bản dẫn xuất** ấy; nhãn của bản gốc vẫn được bảo toàn.

## Ghi nhớ

Phân loại dữ liệu phi cấu trúc là một **quy trình liên tục**: kiểm kê nguồn, hiểu nội dung đa định dạng, dùng ngữ cảnh để ra quyết định, ghi nhận nhãn có truy vết và thực thi chính sách trên toàn bộ bản gốc, bản sao và dữ liệu dẫn xuất. Kết quả tốt vừa giảm nguy cơ lộ lọt, vừa giúp tổ chức xác định dữ liệu nào thực sự cần thu thập, chia sẻ và lưu giữ.
