# Privacy owner review

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **privacy owner review** là gì, vì sao cần có người chịu trách nhiệm đánh giá việc xử lý dữ liệu, và phân biệt privacy owner với business owner, security owner, bộ phận pháp chế, DPO và bên xử lý dữ liệu.
- Xác định những thay đổi cần kích hoạt rà soát: thu thập mới, thay mục đích, chia sẻ ngoài, tăng mức nhạy cảm, tích hợp AI/processor, thay retention, log hoặc môi trường kiểm thử.
- Xây dựng hồ sơ đề nghị rà soát với **mục đích, cơ sở cho phép, loại dữ liệu, nhãn, nguồn, nơi nhận, quyền truy cập, phạm vi tối thiểu, lưu giữ và xóa dữ liệu**.
- Triển khai quy trình quyết định có điều kiện, bằng chứng và cơ chế chuyển cấp khi rủi ro cao hoặc thiếu thông tin.
- Kết nối kết quả rà soát với chính sách thực thi ở API, luồng dữ liệu, log, backup, dữ liệu dẫn xuất và hoạt động kiểm thử.

Bài thuộc chương **Cơ sở và trách nhiệm** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng tới thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** trong toàn bộ vòng đời: kiểm kê, gắn nhãn, xác định mục đích, giới hạn chia sẻ, masking, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử. Privacy owner review là điểm kiểm soát giúp các chính sách ấy được xem xét có trách nhiệm trước khi triển khai hoặc thay đổi.

## 1. Privacy owner review là gì?

**Privacy owner review** là hoạt động đánh giá có chủ sở hữu rõ ràng, nhằm xác nhận một hoạt động xử lý dữ liệu có **mục đích xác định**, phạm vi dữ liệu phù hợp, cơ sở/điều kiện xử lý được xem xét theo quy định áp dụng, quyền của các bên được kiểm soát, và các biện pháp bảo vệ có thể được thực thi, kiểm chứng.

**Privacy owner** là vai trò quản trị do tổ chức phân công để điều phối hoặc chịu trách nhiệm đối với việc đánh giá quyền riêng tư trong một phạm vi. Tên gọi này là một mô hình vận hành nội bộ; **không tự động đồng nghĩa với Data Protection Officer (DPO)**, cán bộ được pháp luật quy định, chủ thể quyết định mục đích xử lý hay người có toàn quyền chấp thuận mọi hoạt động.

Một privacy owner review không chỉ hỏi: “Đã có checkbox đồng ý chưa?” hoặc “Dữ liệu đã mã hóa chưa?”. Quy trình cần đánh giá tổng thể:

1. **Vì sao xử lý:** mục đích nghiệp vụ có đủ cụ thể, có được phép và có được giải thích phù hợp không?
2. **Xử lý cái gì:** trường, bản ghi, file, nguồn và dữ liệu dẫn xuất có thật sự cần thiết không?
3. **Ai tham gia:** bên quyết định mục đích, bên xử lý, bên nhận, nhóm được truy cập, subprocessor là ai?
4. **Xử lý như thế nào:** thu thập, làm giàu, truy vấn, chia sẻ, xuất, dùng AI, lưu log và kiểm thử ra sao?
5. **Xử lý trong bao lâu:** retention, sự kiện kết thúc, cơ chế xóa/trả dữ liệu và ngoại lệ thế nào?
6. **Ai xác nhận và bằng chứng gì:** quyết định, điều kiện, người phê duyệt đúng thẩm quyền, thời hạn hiệu lực và kế hoạch giám sát.

### Ví dụ ngắn

Đội sản phẩm muốn thêm tính năng tự động tóm tắt ticket bằng dịch vụ AI. Ticket có thể chứa số định danh, file đính kèm và trao đổi nhạy cảm. Review cần hỏi: mục đích chỉ để hỗ trợ nhân viên đọc nhanh hay còn để huấn luyện mô hình? Có cần gửi toàn bộ ticket không? Provider có giữ prompt/response không? Ai có quyền đọc bản tóm tắt? Log, cache và retention được xử lý thế nào? Có cần đánh giá tác động bổ sung hoặc ý kiến pháp chế không?

Nếu chỉ xác nhận “dịch vụ AI có TLS”, quyết định **chưa đủ căn cứ**. TLS bảo vệ đường truyền nhưng không chứng minh mục đích hợp lệ, dữ liệu tối thiểu, vai trò của bên nhận hay khả năng xóa.

## 2. Phân biệt trách nhiệm giữa các vai trò

| Vai trò | Trách nhiệm trong một privacy review | Không nên mặc định |
| --- | --- | --- |
| **Business/process owner** | Mô tả nhu cầu, mục đích, dữ liệu cần dùng, kết quả mong đợi và tác động nghiệp vụ; chịu trách nhiệm thực hiện đúng mục đích | “Có nhu cầu kinh doanh” là đủ để dùng bất kỳ dữ liệu sẵn có |
| **Privacy owner / data governance** | Điều phối và ghi nhận đánh giá, kiểm tra inventory, purpose, loại dữ liệu, quyền cá nhân, luồng chia sẻ, retention; chuyển cấp khi cần | Người này tự thay thế mọi đánh giá pháp lý hoặc kỹ thuật |
| **Legal/compliance** | Đánh giá quy định áp dụng, điều kiện/cơ sở xử lý, yêu cầu thông báo, quyền của chủ thể, hợp đồng, chuyển giao | Mọi hoạt động chỉ cần một mẫu hợp đồng chung |
| **Security/technical owner** | Kiểm chứng phân quyền, mã hóa, masking, logging, backup, isolation, data flow và khả năng thực thi | Mã hóa hoặc kiểm thử bảo mật là đủ để cho phép mục đích mới |
| **Data/system owner** | Xác nhận loại dữ liệu, nhãn, nguồn gốc, đối tượng nhận, luồng sao chép và thực thi retention/xóa | Chủ sở hữu kỹ thuật có thể tự đổi mục đích hoặc hạ nhãn |
| **DPO hoặc chức năng độc lập tương đương (nếu áp dụng)** | Tư vấn, giám sát hoặc thực hiện nhiệm vụ theo quy định và cơ cấu được thiết lập | Luôn là người quyết định mục đích hoặc bắt buộc phê duyệt mọi thay đổi |
| **Processor / vendor owner** | Cung cấp thông tin nhà cung cấp, luồng xử lý, subprocessors, vùng xử lý, hợp đồng và bằng chứng thực hiện | Vendor có chứng nhận thì mọi mục đích và mọi loại dữ liệu đều được phép |
| **Người có thẩm quyền phê duyệt** | Ký quyết định trong phạm vi được ủy quyền và chịu trách nhiệm cho điều kiện phê duyệt | Reviewer và approver luôn phải là cùng một người |

Khi dùng khung pháp lý có khái niệm **controller** và **processor**, cần xác định vai trò theo **hoạt động xử lý cụ thể**. Một nhà cung cấp có thể là processor đối với dữ liệu dịch vụ theo chỉ dẫn nhưng giữ vai trò khác với dữ liệu dùng cho mục đích riêng của họ. Trách nhiệm pháp lý không tự thay đổi chỉ vì tổ chức bổ nhiệm một privacy owner nội bộ.

Để tránh xung đột lợi ích, những trường hợp nhạy cảm hoặc yêu cầu ngoại lệ nên có bước đánh giá độc lập và người phê duyệt phù hợp. Người yêu cầu thay đổi không mặc nhiên được tự duyệt yêu cầu của mình.

## 3. Khi nào cần kích hoạt review?

Không nên phụ thuộc hoàn toàn vào việc đội phát triển tự nhớ “mở một ticket privacy”. Nên định nghĩa **trigger** theo thay đổi của xử lý dữ liệu và liên kết với quy trình phát triển sản phẩm, mua sắm, quản lý vendor và vận hành.

| Trigger | Ví dụ | Câu hỏi review chính |
| --- | --- | --- |
| **Thu thập dữ liệu mới** | Thêm trường ngày sinh hoặc yêu cầu ảnh giấy tờ | Có cần thiết cho mục đích không? Có thể dùng ít dữ liệu hơn? |
| **Mục đích mới hoặc tái sử dụng dữ liệu** | Dùng lịch sử ticket để quảng cáo hoặc huấn luyện AI | Mục đích khác gì, được phép dựa trên điều kiện nào? |
| **Mở rộng đối tượng dữ liệu** | Tính năng trước đây chỉ dùng cho nhân viên, nay áp dụng khách hàng | Nhãn, thông báo, phạm vi và tác động có đổi? |
| **Tăng mức nhạy cảm hoặc quy mô** | Bổ sung số định danh, hồ sơ nhạy cảm hoặc hàng triệu bản ghi | Kiểm soát và đánh giá rủi ro có còn phù hợp? |
| **Bên nhận/processor mới** | Thêm công cụ OCR, SaaS hỗ trợ hoặc monitoring | Dữ liệu đi tới đâu? Có subprocessor? Phạm vi chia sẻ thế nào? |
| **Đổi vùng xử lý hoặc chuyển giao** | Vendor đưa dữ liệu sang hạ tầng/khu vực khác | Cần đánh giá điều kiện xử lý/chuyển giao và hợp đồng nào? |
| **Kênh xuất hoặc quyền mới** | Cho phép CSV export, API public, presigned URL | Ai được phép xuất gì, với mục đích nào, thu hồi ra sao? |
| **Đổi retention/xóa** | Kéo dài lưu log hoặc ngừng xóa bản OCR | Có lý do và điều kiện cho phép? Những bản sao nào bị ảnh hưởng? |
| **Môi trường test/backup/log** | Sao chép production vào staging, log request body | Có thể dùng dữ liệu giả, giảm payload và hạn chế truy cập? |
| **Mô hình AI và dữ liệu dẫn xuất** | RAG index, embedding, tóm tắt, transcription | Quyền nguồn, mục đích và retention có được truyền sang dẫn xuất? |
| **Sự cố, khiếu nại, kiểm toán** | Phát hiện dữ liệu đi tới vendor ngoài danh mục | Cần tạm dừng, điều tra, bổ sung kiểm soát hoặc đánh giá lại? |

Không phải mọi thay đổi nhỏ đều cần một vòng review đầy đủ. Có thể dùng **sàng lọc theo rủi ro**, nhưng phải có tiêu chí rõ và đường chuyển cấp. Ví dụ chỉ sửa lỗi hiển thị không làm thay đổi dữ liệu, người nhận hay quyền thì có thể được ghi nhận ở mức kiểm tra ngắn; thêm trường nhạy cảm vào export phải được đánh giá đầy đủ.

Một activity đã được duyệt không có nghĩa mọi biến thể triển khai trong tương lai đều được duyệt. Quyết định chỉ có hiệu lực với **phạm vi, dữ liệu, mục đích, người nhận và điều kiện đã xác định**.

## 4. Hồ sơ đầu vào tối thiểu của một yêu cầu review

Bản đề nghị nên đủ chi tiết để người đánh giá không phải suy đoán từ tên tính năng:

| Nhóm | Thông tin cần cung cấp | Ví dụ |
| --- | --- | --- |
| Thông tin yêu cầu | Mã request, người đề xuất, owner, hệ thống, môi trường, mốc dự kiến | `PRV-2026-014`, support-platform |
| Processing activity | Mục đích cụ thể, kết quả nghiệp vụ, ranh giới phạm vi | Tóm tắt ticket để hỗ trợ người được phân công |
| Cơ sở/điều kiện xử lý | Kết quả đánh giá hoặc tài liệu cần thẩm định theo quy định áp dụng | `legal_assessment_ref`; không tự ghi mặc định |
| Đối tượng và nguồn | Nhóm cá nhân liên quan, dữ liệu được thu từ đâu | Khách hàng; ticket và file đính kèm |
| Loại và nhãn dữ liệu | Danh mục trường/file, phân loại hiện tại, thông tin nhạy cảm có thể xuất hiện | Nội dung tự do; có thể có `RESTRICTED` |
| Hoạt động xử lý | Thu thập, đọc, biến đổi, suy luận, lưu, xóa; tần suất và quy mô | Tóm tắt theo yêu cầu; không chạy toàn bộ kho |
| Data map | Nguồn → API/job → destination → bản sao/log/backup | Ticket → bộ lọc → provider AI → summary |
| Người nhận | Nhân sự, tenant, processor, subprocessor, nơi xử lý | Người được phân công; provider và khu vực cần xác minh |
| Quyền và bảo vệ | Vai trò, action, masking, approval, encryption, audit | `read_masked`; chặn export bản gốc |
| Vòng đời | Retention, mốc kết thúc, xóa, dữ liệu dẫn xuất và bản sao | Chính sách riêng cho summary và log |
| Bằng chứng | Contract/DPA, thiết kế, threat/risk assessment, testcase, cấu hình | Liên kết tài liệu đã phân quyền |

Một request thiếu purpose, bản đồ bên nhận, nhãn hoặc retention phải được đánh dấu **chưa đủ thông tin**; không tự cho phép chỉ vì còn thiếu bằng chứng về rủi ro. Người duyệt nên yêu cầu bổ sung những trường cần thiết, tránh biến form thành thủ tục thu thập dữ liệu cá nhân thật.

### Tách ba loại metadata

- **Metadata quản trị:** mục đích, cơ sở/điều kiện xử lý, người chịu trách nhiệm, trạng thái review.
- **Metadata kỹ thuật:** tài sản, trường, API, job, vai trò, destination, policy version, bản dẫn xuất.
- **Bằng chứng:** thiết kế, hợp đồng, kết quả kiểm thử, đánh giá chuyên môn, quyết định và việc đóng điều kiện.

Ba nhóm phải liên kết qua ID ổn định. Một dòng “privacy approved” mà không có phạm vi và phiên bản tài liệu sẽ khó truy vết khi API hoặc vendor thay đổi.

## 5. Rà soát mục đích và cơ sở cho phép xử lý

### 5.1. Mục đích phải cụ thể và có thể kiểm tra

Mô tả `“cải thiện dịch vụ”` có thể quá rộng để đánh giá lượng dữ liệu, người nhận và thời hạn cần thiết. Mô tả `“tổng hợp số ticket giải quyết theo tuần để đo chất lượng hỗ trợ”` cho phép xem xét liệu chỉ cần **số liệu tổng hợp** hay có phải gửi cả nội dung ticket và giấy tờ định danh.

Privacy owner nên yêu cầu business owner trả lời:

1. Ai hưởng lợi và kết quả nào là cần thiết?
2. Có thể thực hiện kết quả đó bằng **ít trường hơn, dữ liệu tổng hợp, dữ liệu giả hoặc ít bản sao hơn** không?
3. Có sử dụng lại dữ liệu đã thu thập cho hoạt động trước đây hay không?
4. Có truyền cho bên nhận mới hoặc mục đích riêng của provider hay không?
5. Có thể phân biệt xử lý bắt buộc cho dịch vụ với xử lý tùy chọn không?

### 5.2. Đánh giá căn cứ pháp lý và điều kiện áp dụng

Cơ sở/điều kiện cho phép xử lý **phụ thuộc hệ thống pháp luật, loại dữ liệu, mục đích và tư cách các bên**. Trong khung GDPR, ví dụ các cơ sở pháp lý được đặt ra cho hoạt động xử lý gồm đồng ý, thực hiện hợp đồng, nghĩa vụ pháp lý, lợi ích sống còn, nhiệm vụ vì lợi ích công/quyền lực công, và lợi ích hợp pháp khi đáp ứng điều kiện áp dụng. Nhưng **không được chép nguyên danh sách đó làm một bảng chọn chung cho mọi nước, mọi tổ chức hoặc mọi loại dữ liệu**.

Đối với dữ liệu thuộc phạm vi pháp luật Việt Nam, các khái niệm, điều kiện, ngoại lệ và nghĩa vụ có thể khác. Bài học không khẳng định một cơ sở cụ thể hợp lệ trong mọi tình huống; nhóm pháp chế/quyền riêng tư phải xác nhận quy định **đang có hiệu lực**, phạm vi áp dụng, yêu cầu thông báo/đồng ý, quyền chủ thể dữ liệu, ràng buộc chuyển giao và hồ sơ cần lưu.

Những lỗi cần tránh:

- **Mặc định xin consent cho mọi trường hợp:** có hoạt động cần đánh giá theo căn cứ/điều kiện khác; consent phải đáp ứng yêu cầu riêng khi được dùng, bao gồm cách chứng minh và quản lý thay đổi/rút lại nếu áp dụng.
- **Dùng “thực hiện hợp đồng” quá rộng:** không phải dữ liệu nào có sẵn trong quan hệ khách hàng cũng thật sự cần để cung cấp dịch vụ cụ thể.
- **Mượn căn cứ của hoạt động cũ:** việc thu thập cho xác minh không tự cấp quyền huấn luyện AI hoặc marketing.
- **Dùng hợp đồng với vendor thay cho đánh giá xử lý:** thỏa thuận dịch vụ không tự chứng minh mọi loại dữ liệu và mục đích đều được phép.

Kết quả nên có `legal_assessment_ref` hoặc `authorization_basis_ref` liên kết tài liệu đã được xem xét đúng thẩm quyền, kèm giả định và điều kiện. Không yêu cầu kỹ sư tự chọn một “legal basis” theo cảm giác.

### 5.3. Đánh giá quyền và thông báo với chủ thể dữ liệu

Tùy quy định áp dụng, cần xem các yêu cầu về thông tin minh bạch, khả năng thực hiện quyền truy cập/chỉnh sửa/xóa/hạn chế/phản đối/rút đồng ý khi phù hợp, cơ chế tiếp nhận yêu cầu và việc phối hợp với processor. Review cần xác định **dữ liệu ở những đâu** để xử lý yêu cầu trên cả bản gốc, bản dẫn xuất và bên nhận.

Không hứa “xóa ngay mọi bản sao” khi backup hoặc nghĩa vụ lưu giữ có giới hạn khác; phải mô tả chính xác phạm vi và thời điểm xử lý theo chính sách áp dụng.

## 6. Rà soát phân loại và tối thiểu hóa dữ liệu

**Classification** giúp xác định mức bảo vệ cần thiết. **Minimization** đặt câu hỏi liệu dữ liệu đó có cần được thu thập hoặc đi qua từng bước hay không. Privacy review phải kiểm tra đồng thời hai chiều:

| Loại dữ liệu theo ví dụ chính sách | Tình huống | Câu hỏi review |
| --- | --- | --- |
| `PUBLIC` | Tài liệu đã phê duyệt công bố | Có đúng phiên bản công khai và không còn thông tin ẩn nhạy cảm? |
| `INTERNAL` | Trạng thái ticket | Chỉ người có nhiệm vụ/tenant phù hợp mới xem được chưa? |
| `CONFIDENTIAL` | Hợp đồng chưa công bố | Có thật sự cần gửi toàn bộ hợp đồng sang công cụ hỗ trợ hoặc BI? |
| `RESTRICTED` | Ảnh định danh, secret, hồ sơ có tác động cao | Có thể thay bằng trạng thái xác minh? Ai xem được bản gốc, export có cần duyệt? |

Bốn nhãn này chỉ là **ví dụ chính sách nội bộ**, không phải mức phân loại do pháp luật thống nhất quy định. Hệ thống có thể có nhiều trường với nhãn khác nhau. Nếu phải xuất cả file thì toàn bộ file cần bảo vệ theo nội dung nhạy cảm nhất mà người nhận có thể thấy; muốn chia sẻ bản ít nhạy cảm hơn, phải tạo bản đã **redaction** và kiểm tra không thể khôi phục thông tin từ lớp văn bản, metadata hoặc file nhúng.

### Câu hỏi kiểm tra ở từng bước

- **Thu thập:** Tại sao cần trường/attachment này? Có cách khác ít thông tin hơn?
- **Xử lý:** Bộ phận hoặc processor có phải nhận raw payload hay có thể nhận mã tham chiếu, vùng nội dung nhỏ hơn hoặc dữ liệu đã che?
- **Hiển thị:** Backend có trả thừa trường mà frontend chỉ ẩn không?
- **Chia sẻ:** Bên nhận chỉ cần một kết quả hay cần đầy đủ hồ sơ?
- **Log và telemetry:** Có thể dùng request ID, mã lỗi, số đếm thay vì body, cookie hoặc token?
- **AI/RAG:** Có cần đưa tài liệu nguyên vẹn vào prompt, chunk hoặc embedding không; quyền nguồn có được giữ không?
- **Kiểm thử:** Có thể dùng synthetic data, kiểm tra rủi ro tái định danh và tách môi trường?
- **Kết thúc:** Có xóa bản tạm, OCR, chunk, cache và dữ liệu không còn mục đích không?

Một review thành công có thể dẫn tới quyết định **bỏ hẳn trường hoặc bước xử lý**, thay vì chỉ bổ sung mã hóa và quyền truy cập cho dữ liệu dư thừa.

## 7. Rà soát access control, chia sẻ và ranh giới tin cậy

Nhãn dữ liệu không tự động cho phép người dùng xem hoặc xuất nội dung. Quyền phải được đánh giá theo:

```text
subject + resource + action + relationship + purpose + context + destination
                           |
                  policy decision
                           |
                  ALLOW / DENY / REVIEW
```

Ví dụ, nhân viên hỗ trợ có thể được đọc trạng thái và xem bản masking của hồ sơ mình phụ trách nhưng không được phép tải ảnh giấy tờ gốc hoặc dùng ảnh để phân tích hành vi. Người quản trị hạ tầng có thể vận hành storage mà không cần quyền xem mọi hồ sơ khách hàng.

Review phải kiểm tra những **điểm xuất (egress)** sau: UI/preview, API response, CSV/PDF export, signed URL, email, webhook, event bus, batch/ETL, BI, log/monitoring, OCR, AI API, backup, restore và môi trường test. Phải chỉ rõ nguồn, dữ liệu thực gửi, bên nhận, channel, ranh giới tin cậy và bản sao tiếp theo.

### Ba quyết định thường bị gộp nhầm

1. **Được đọc:** xem nội dung trong giao diện hoặc API theo quyền.
2. **Được xuất/chia sẻ:** đưa bản dữ liệu hoặc bản sao khỏi hệ thống/nhóm hiện tại. Quyền này có thể cần scope và phê duyệt khác.
3. **Được dùng cho mục đích mới:** dù người dùng có thể đọc dữ liệu, tái sử dụng cho AI, marketing hoặc theo dõi nhân viên phải được đánh giá riêng.

Đối với processor/subprocessor, privacy owner review cần nối inventory với hợp đồng và **luồng xử lý thực tế**: dữ liệu nào tới ai, nơi lưu/xử lý, người hỗ trợ có truy cập không, có sử dụng cho mục đích riêng không, quyền export, log/backup và cơ chế trả/xóa thế nào. Chỉ nhìn tên nhà cung cấp hoặc chứng nhận không chứng minh từng luồng cụ thể đã được phép.

## 8. Sàng lọc rủi ro và yêu cầu đánh giá bổ sung

Nên dùng sàng lọc có tiêu chí, thay vì đánh dấu mọi request cùng một mức:

| Dấu hiệu rủi ro | Cần xem xét |
| --- | --- |
| Thu thập hồ sơ nhạy cảm mới, ảnh định danh hoặc dữ liệu quy mô lớn | Mức độ cần thiết, phân loại, biện pháp bảo vệ và đánh giá tác động nếu có yêu cầu |
| Kết hợp nhiều tập dữ liệu tạo khả năng nhận diện hoặc suy luận | Khả năng tái định danh và thay đổi mục đích |
| Giám sát hoặc đánh giá hành vi cá nhân bằng tự động hóa | Tác động tới cá nhân, minh bạch, quyền và quy trình rà soát |
| Thu thập dữ liệu trẻ em hoặc nhóm dễ bị ảnh hưởng | Điều kiện/bảo vệ riêng theo quy định áp dụng |
| Chuyển dữ liệu cho bên thứ ba hoặc vùng xử lý mới | Vai trò các bên, hợp đồng, điều kiện chia sẻ/chuyển giao |
| Đưa dữ liệu nhạy cảm vào AI hoặc mô hình tìm kiếm | Provider use, prompt/log/cache, training, output, nguồn quyền và xóa |
| Dữ liệu không đọc/kiểm kê được hoặc thiếu provenance | Chưa thể kết luận an toàn; phải hạn chế và rà soát bổ sung |
| Không có retention hoặc không thể xử lý dữ liệu dẫn xuất | Cần thiết kế lại vòng đời trước khi mở rộng |
| Quyền export rộng, link không thu hồi được | Rủi ro lan truyền dữ liệu vượt người nhận dự kiến |

**Privacy impact assessment (PIA)** hoặc **data protection impact assessment (DPIA)** là phương pháp đánh giá tác động/rủi ro được dùng khi phù hợp; một số khuôn khổ có quy định trường hợp bắt buộc, nội dung và trách nhiệm riêng. Privacy owner không nên tự tuyên bố “không cần DPIA” chỉ vì sản phẩm đã có security review. Nếu nghi ngờ có nghĩa vụ đánh giá theo pháp luật, chuyển nhóm có chuyên môn xác nhận.

### Ma trận quyết định gợi ý

| Trạng thái | Khi sử dụng | Hệ quả thực thi |
| --- | --- | --- |
| `DRAFT` | Đề nghị còn đang xây dựng | Chưa triển khai luồng mới |
| `NEEDS_INFORMATION` | Thiếu purpose, nguồn, nhãn, người nhận hoặc retention | Yêu cầu bổ sung và không tự mặc định cho phép |
| `UNDER_REVIEW` | Đang đánh giá liên chức năng hoặc đánh giá tác động | Giữ phạm vi hiện tại; luồng mới chờ quyết định |
| `APPROVED` | Đủ căn cứ và bằng chứng, không còn điều kiện chưa hoàn thành | Chỉ cho phép phạm vi đã ghi trong quyết định |
| `APPROVED_WITH_CONDITIONS` | Có thể cho phép sau khi hoàn thành và xác minh điều kiện | Chưa mở phần phụ thuộc điều kiện chưa được đáp ứng |
| `REJECTED` | Vượt mục đích/không đáp ứng yêu cầu và không thể khắc phục phù hợp | Không triển khai đề nghị đó |
| `SUSPENDED` | Phát hiện vấn đề sau phê duyệt | Hạn chế hoặc dừng luồng liên quan tới khi khắc phục |
| `EXPIRED` / `SUPERSEDED` | Hết hiệu lực hoặc đã có đánh giá mới | Phải tái đánh giá trước khi tiếp tục theo phạm vi thay đổi |

**`APPROVED_WITH_CONDITIONS` không có nghĩa tự động mở quyền ngay.** Mỗi điều kiện phải có owner, bằng chứng đóng và điểm chặn tương ứng. Ví dụ “hoàn tất DPA với OCR provider” phải được thực hiện/xác minh trước khi gửi ảnh thật cho provider.

## 9. Workflow review từ đề xuất đến đóng điều kiện

```mermaid
flowchart TD
  A["Đề xuất tính năng / activity / thay đổi dữ liệu"] --> B["Kiểm tra đủ metadata và mục đích"]
  B --> C{"Đủ thông tin tối thiểu?"}
  C -- "Không" --> D["NEEDS_INFORMATION: yêu cầu bổ sung"]
  D --> B
  C -- "Có" --> E["Sàng lọc nhãn, rủi ro và luật/chính sách áp dụng"]
  E --> F{"Cần đánh giá chuyên sâu?"}
  F -- "Có" --> G["Legal / security / DPO / vendor / PIA-DPIA khi phù hợp"]
  F -- "Không" --> H["Đánh giá mục đích, tối thiểu hóa, quyền, retention"]
  G --> H
  H --> I{"Quyết định theo thẩm quyền"}
  I -- "REJECTED" --> J["Không mở luồng mới"]
  I -- "Chưa đủ điều kiện" --> K["Khắc phục và nộp bằng chứng"]
  K --> H
  I -- "APPROVED" --> L["Gắn policy với phiên bản và phạm vi đã duyệt"]
  L --> M["Kiểm thử bằng dữ liệu giả và đối chiếu điều kiện"]
  M --> N{"Kiểm thử và điều kiện đạt?"}
  N -- "Không" --> K
  N -- "Có" --> O["Cho phép triển khai trong phạm vi"]
  O --> P["Theo dõi thay đổi, retention, quyền và sự cố"]
  P --> E
```

### Các bước thực hiện

**Bước 1 — Intake:** người đề xuất ghi activity, kết quả nghiệp vụ, đối tượng, dữ liệu, nguồn/đích, thay đổi so với trạng thái hiện tại và mốc cần triển khai. Hệ thống có thể tự liên kết data asset và vendor record nhưng không tự suy mục đích.

**Bước 2 — Completeness gate:** privacy owner kiểm tra các trường bắt buộc. Nếu chưa rõ bên nhận, mức nhạy cảm, policy retention hoặc căn cứ xử lý, chuyển `NEEDS_INFORMATION`. Với dữ liệu rủi ro cao, không được coi thông tin thiếu là bằng chứng rủi ro thấp.

**Bước 3 — Cross-functional review:** chủ dữ liệu xác nhận nhãn và nguồn; security rà phân quyền và nơi xuất; legal/compliance rà căn cứ, nghĩa vụ; owner nhà cung cấp rà subprocessor và hợp đồng; DPO/chức năng liên quan tham gia theo quy định/cơ cấu áp dụng.

**Bước 4 — Decision:** ghi người quyết định theo thẩm quyền, ngày/phiên bản, phạm vi phê duyệt, điều kiện, bằng chứng và thời điểm đánh giá lại. Không chấp thuận chung chung “toàn bộ dữ liệu khách hàng cho AI”.

**Bước 5 — Enforcement:** đưa điều kiện vào config/policy tại điểm kiểm soát, ví dụ giới hạn trường API, role + tenant + purpose, chặn export, lọc log, giới hạn OCR provider. Chỉ triển khai khi kiểm thử và bằng chứng về điều kiện đã đạt.

**Bước 6 — Monitoring:** sau triển khai, thay đổi schema, data map, vendor, model/provider, retention hoặc báo cáo sự cố phải tạo yêu cầu rà soát lại phần bị ảnh hưởng. Khi hoạt động kết thúc, thực thi lưu giữ và xóa theo chính sách.

## 10. Hồ sơ review YAML minh họa

Ví dụ sau dùng **dữ liệu hoàn toàn giả lập**. Đây là định dạng quản trị mẫu, không phải cấu hình có thể nạp trực tiếp vào mọi hệ thống IAM, ticket hay sản phẩm privacy.

```yaml
review_id: PRV-2026-014
title: support-ticket-summary-ai
status: UNDER_REVIEW
proposed_by_role: support-product-owner
privacy_owner_role: data-governance-reviewer
activity_id: ACT-SUPPORT-SUMMARY-01
version: 1

purpose:
  statement: "tom-tat-ticket-cho-nhan-vien-duoc-phan-cong"
  expected_output: "case_summary"
  prohibited_reuses:
    - general_model_training
    - marketing
    - unrelated_employee_monitoring

legal_and_accountability:
  applicable_rules_assessment_ref: "LEGAL-REVIEW-PENDING"
  transparency_review_ref: "NOTICE-REVIEW-PENDING"
  final_approver_role: privacy-approval-authority
  independent_review_required: true

data:
  subject_categories: [customers]
  sources: [support-ticket, authorized-attachments]
  categories: [case_text, contact_metadata]
  possible_classification: RESTRICTED
  allowed_fields_ref: "PURPOSE-FIELDS-REVIEW-PENDING"
  raw_identity_documents_allowed: false

flow:
  source: ticket-service
  transformation: field-filter-and-redaction
  external_processor: "AI-PROVIDER-TO-BE-VERIFIED"
  subprocessors: "PENDING_CONFIRMATION"
  processing_regions: "PENDING_CONFIRMATION"
  output: case_summary

controls:
  require_ticket_assignment: true
  require_tenant_match: true
  provider_training_use: prohibited_pending_verification
  log_raw_prompt_or_response: false
  cache_scope: authorized_case_users
  summary_classification_review: required
  audit_metadata_only: true

retention:
  source_policy_ref: support-ticket-retention
  output_policy_ref: "SUMMARY-RETENTION-PENDING"
  delete_related_cache_and_index: true
  provider_deletion_requirements_ref: "PENDING_CONFIRMATION"

review_conditions:
  - id: C1
    owner_role: legal-and-vendor-management
    requirement: "xac-minh-vai-tro-provider-va-hop-dong"
    state: OPEN
  - id: C2
    owner_role: security-engineering
    requirement: "kiem-thu-field-allowlist-va-log-sanitization"
    state: OPEN
  - id: C3
    owner_role: data-governance
    requirement: "xac-nhan-retention-va-phuong-an-xoa"
    state: OPEN

decision:
  state: PENDING
  approved_scope_ref: null
  decision_evidence_ref: null
  effective_from: null
  re_review_trigger: [new_data_category, new_provider, new_purpose]
```

**Cách đọc:** đây là một yêu cầu chưa được duyệt. Các trường `PENDING_CONFIRMATION`, `OPEN` và `decision.state: PENDING` thể hiện rõ rằng chưa thể gửi dữ liệu thật tới provider theo luồng này. Giá trị `provider_training_use: prohibited_pending_verification` là yêu cầu chính sách đang chờ kiểm chứng; không phải bằng chứng nhà cung cấp đã chặn training. Việc xác nhận phải dựa vào điều khoản và cấu hình có hiệu lực.

Một `retention_policy_ref` chỉ trỏ tới quy tắc được duyệt; tên trường không tạo ra thời hạn cụ thể. Không tự đặt số ngày cho dữ liệu hoặc khẳng định cơ sở pháp lý chỉ từ mẫu này.

## 11. Review phải tạo kết quả kỹ thuật có thể thực thi

Một quyết định phê duyệt cần chuyển thành yêu cầu kiểm thử được, ví dụ:

| Điều kiện review | Điểm thực thi | Cách chứng minh |
| --- | --- | --- |
| Chỉ người phụ trách ticket được tóm tắt | API + search/RAG PEP; tenant và quan hệ hồ sơ | Test người ngoài tenant/ngoài ticket bị từ chối |
| Không gửi ảnh định danh gốc | Request builder / field allowlist trước provider | Kiểm thử payload bằng dữ liệu giả và contract |
| Bản tóm tắt giữ kiểm soát của tài liệu nguồn | Output store, nhãn, quyền theo hồ sơ | Kiểm tra nhãn/owner của summary và quyền đọc |
| Không dùng prompt để training theo phạm vi đánh giá | Điều khoản/cấu hình provider được xác minh | Bằng chứng nhà cung cấp + kiểm tra cấu hình |
| Không log raw prompt, response, secret | Bộ lọc log tại nguồn; monitoring | Test log có dữ liệu giả dạng token/định danh |
| Chỉ dùng processor/subprocessor đã duyệt | Gateway egress, allowlist đích và quản lý vendor | Đối chiếu connection/config với inventory |
| Hạn chế retention và xử lý xóa | Scheduler, index, cache, hợp đồng processor | Test xóa dữ liệu dẫn xuất và bằng chứng |
| Export nhạy cảm cần quyền riêng | API download/export, không chỉ UI | Test quyền xem masked không tải được bản gốc |
| Đổi mục đích phải rà soát lại | Activity registry + rule khi gọi workflow | Test một `activity_id` không được mượn cho mục đích khác |

Phê duyệt chỉ tồn tại trong bảng quản trị nhưng API không kiểm tra quyền hoặc job tự gửi toàn bộ payload thì kiểm soát chưa hoàn chỉnh.

### Pseudocode ý tưởng: kiểm tra cổng triển khai

```python
# Mã giả mô tả quy tắc; không phải policy engine production.
def can_enable_processing(change, registry, evidence):
    review = registry.get_review(change.review_id)

    if review is None:
        return False
    if review.decision.state not in {"APPROVED", "APPROVED_WITH_CONDITIONS"}:
        return False
    if change.activity_id != review.activity_id:
        return False
    if change.purpose not in review.approved_purposes:
        return False
    if not change.data_categories.issubset(review.approved_data_categories):
        return False
    if not change.destinations.issubset(review.approved_destinations):
        return False
    if not evidence.all_required_conditions_closed(review.id):
        return False
    if not evidence.required_security_tests_passed(change.version):
        return False
    if review.expired_or_superseded:
        return False

    return True
```

Hàm trên là kiểm tra ở **release gate**. Khi hệ thống thực hiện truy cập thực tế, vẫn phải đánh giá subject, resource, action, tenant, quan hệ và purpose tại API/job/egress point. Approval cho một tính năng không cấp quyền đọc toàn bộ dữ liệu của tính năng đó cho mọi người dùng.

Đặc biệt với AI/RAG, cần lọc quyền trên chunk/tài liệu **trước khi** đưa dữ liệu vào prompt. Không đưa nội dung ngoài quyền rồi mới nhờ mô hình “đừng tiết lộ”.

## 12. Quản lý điều kiện, ngoại lệ và quyết định có thời hạn

**Điều kiện phê duyệt** là công việc có thể xác minh, ví dụ “loại bỏ số định danh khỏi payload BI”, “xác nhận subprocessor”, “thêm quyền riêng cho export”. Mỗi điều kiện nên có:

- Mã và mô tả một kết quả đo được.
- Owner chịu trách nhiệm triển khai.
- Người hoặc bộ phận xác minh đóng điều kiện.
- Bằng chứng liên kết đúng phiên bản triển khai.
- Thời điểm cần hoàn thành hoặc mốc trước khi bật luồng.
- Hành động khi điều kiện không đạt: chặn, thu hẹp hoặc quay lại review.

**Ngoại lệ** không được suy từ “sếp đã đồng ý qua chat”. Phải có phạm vi, lý do, rủi ro còn lại, người chấp thuận đúng thẩm quyền, thời hạn hiệu lực, biện pháp bù đắp và lịch rà soát. Với xử lý không đáp ứng nghĩa vụ bắt buộc, một ngoại lệ nội bộ không thể tự làm cho hoạt động trở thành hợp lệ.

**Quyết định có thời hạn** giúp tránh áp dụng approval cũ cho sản phẩm mới. Có thể thiết lập sự kiện bắt buộc tái review: thay nguồn/loại dữ liệu, volume, mục đích, API schema, bên nhận, subprocessors, vùng xử lý, AI provider/model use, retention hoặc chính sách. Không phải mọi approval cần cùng kỳ hạn; cơ chế dựa trên rủi ro và thay đổi thường hiệu quả hơn.

### Khi có sự cố hoặc phát hiện vượt phạm vi

Nếu phát hiện dữ liệu đã được xuất tới đích ngoài phạm vi, cần có quy trình tạm dừng hoặc giới hạn luồng, bảo toàn bằng chứng thích hợp, đánh giá mức ảnh hưởng, liên hệ owner/security/privacy/legal và processor, xử lý dữ liệu đã truyền trong phạm vi có thể, rồi kiểm chứng thay đổi trước khi bật lại. Các nghĩa vụ thông báo hoặc xử lý theo pháp luật cần do người có thẩm quyền xác định. Không ghi nguyên dữ liệu nhạy cảm vào ticket hoặc log điều tra chỉ để mô tả sự cố.

## 13. Review các trường hợp log, backup, test và dữ liệu dẫn xuất

Những kho phụ có thể vượt khỏi sự chú ý của review nếu chỉ xét database production.

### Log và observability

Log phục vụ giám sát và khắc phục lỗi, nhưng không vì thế được quyền thu nguyên body, prompt, access token, cookie, số định danh hoặc bản scan. Review cần xác nhận:

- Trường nào được phép ghi, có thể dùng mã lỗi, correlation ID và sự kiện thay cho nội dung?
- Dữ liệu nhạy cảm được che **trước khi** gửi tới log collector hay chỉ che khi hiển thị?
- Ai có quyền xem log, vendor monitoring nào nhận log và retention của log là gì?
- Nếu hệ thống lỗi hoặc debug mode bật, liệu log sanitizer có còn chạy?

### Backup và restore

Backup là bản sao có thể chứa dữ liệu phân loại cao. Review cần ghi phạm vi sao lưu, mã hóa, quyền restore, khu vực lưu, chính sách retention và cách xử lý yêu cầu xóa trong các giới hạn được phê duyệt. Restore không được tạo lại quyền truy cập trái phép hoặc đưa dữ liệu đã bị hạn chế sang môi trường rộng quyền.

### Test/staging và dữ liệu tổng hợp

Với môi trường thử nghiệm, ưu tiên **synthetic data**. Nếu phải dùng bản dữ liệu biến đổi từ production, đánh giá rủi ro tái định danh, quyền của người dùng test, vendor CI/CD, log, backup và quy trình dọn dẹp. Masking trong UI của môi trường test không đủ nếu database phía sau vẫn có dữ liệu gốc.

### Dữ liệu dẫn xuất, chỉ mục và AI

OCR text, transcript, thumbnail, embedding, chunk, summary và cache có thể còn tiết lộ hoặc cho phép suy ra dữ liệu nguồn. Review cần yêu cầu link tới asset nguồn và chính sách quyền, retention/xóa tương ứng. Việc tài liệu gốc bị thu hồi quyền hoặc xóa phải kéo theo xử lý phù hợp đối với chỉ mục và các bản dẫn xuất liên quan.

## 14. RACI và bằng chứng trách nhiệm

RACI là công cụ phân vai **Responsible** (thực hiện), **Accountable** (chịu trách nhiệm cuối cùng theo phân công), **Consulted** (được tham vấn) và **Informed** (được thông báo). Bảng dưới đây là **ví dụ nội bộ**, cần điều chỉnh theo cơ cấu, thẩm quyền và nghĩa vụ pháp lý của tổ chức.

| Hoạt động | Business owner | Privacy owner | Legal/compliance | Security/tech | Phê duyệt được ủy quyền |
| --- | --- | --- | --- | --- | --- |
| Mô tả purpose, nhu cầu và phạm vi | R/A | C | C | C | I |
| Kiểm kê nguồn, nhãn, bên nhận | R | A | C | R | I |
| Đánh giá điều kiện pháp lý | C | C | R/A | C | I |
| Thiết kế phân quyền, masking, log, xóa | C | C | C | R/A | I |
| Điều phối review và điều kiện | C | R/A | C | C | I |
| Quyết định phê duyệt trong phạm vi được giao | C | C | C | C | A |
| Kiểm chứng kỹ thuật trước triển khai | I | C | C | R/A | I |
| Giám sát thay đổi và tái review | R | A | C | R | I |

Trong RACI chuẩn, nên tránh nhiều người cùng được ghi **A** cho **một quyết định đơn lẻ**; nếu công việc có hai phần độc lập, tách thành hai quyết định. Bảng là cách gợi ý phân vai, không phải tuyên bố privacy owner có thẩm quyền pháp lý thay controller hoặc DPO.

### Audit trail cần lưu

Một quyết định có thể được truy vết tối thiểu qua: `review_id`, `activity_id`, người đề xuất, những người đã tham gia, scope được duyệt, phiên bản chính sách, điều kiện, bằng chứng đóng, thời điểm hiệu lực, trigger tái review và liên kết đến thay đổi kỹ thuật. Nhật ký triển khai cần ghi rằng version tương ứng đã đáp ứng gate nào; audit hoạt động thực tế cần ghi subject/action/resource/decision mà không ghi payload nhạy cảm.

## 15. Đo lường chất lượng privacy owner review

| Chỉ số | Ý nghĩa | Cách tránh hiểu sai |
| --- | --- | --- |
| Tỷ lệ activity có review/owner và scope | Độ phủ quản trị | “Có ticket” không bằng “đã phê duyệt đúng phạm vi” |
| Tỷ lệ review có inventory/data map và retention | Độ đầy đủ thông tin | Phải kiểm chứng, không chỉ bắt buộc form |
| Số điều kiện mở và thời gian đóng | Khả năng triển khai kiểm soát | Không khuyến khích đóng cho đủ số lượng khi thiếu bằng chứng |
| Số luồng mới chưa review | Dấu hiệu tích hợp ngoài quy trình | Đối chiếu config/API/SDK thực tế, không chỉ danh sách dự án |
| Thời gian cập nhật approval khi thay đổi | Tính kịp thời | Review nhanh nhưng bỏ sót rủi ro không phải thành công |
| Tỷ lệ kiểm thử privacy/security gate đạt | Khả năng thực thi | Cần test âm/dương, bao phủ API, log, export, vendor |
| Số trường/bản sao được loại bỏ | Kết quả minimization | Không cắt dữ liệu cần thiết gây hỏng nghiệp vụ |
| Số lần xử lý sai purpose hoặc truy cập vượt scope | Chất lượng kiểm soát đang vận hành | Dùng kết quả để cải tiến, không che giấu sự cố |

Nên rà soát cả **false approvals** (cho phép khi chưa đủ điều kiện) và **false blocks** (chặn hoạt động hợp lệ, gây vòng xử lý kéo dài). Mục tiêu là ra quyết định có thể giải thích và thực thi, không phải tối đa hóa tỷ lệ “approved”.

## 16. Bộ kiểm thử minh họa

Xây dựng test với người dùng giả, tenant riêng, tài liệu có nhãn khác nhau, bản scan/OCR giả và nhà cung cấp giả lập.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Activity mới chưa có approval nhưng job muốn gửi dữ liệu thật tới provider AI | **DENY** ở release/egress gate |
| Review ghi `APPROVED_WITH_CONDITIONS` nhưng hợp đồng provider chưa xác minh | **Không mở** luồng phụ thuộc điều kiện |
| Người dùng đúng vai trò nhưng không phụ trách ticket tải file gốc | **DENY** do thiếu quan hệ/permission |
| UI xem masked nhưng API xuất trả số định danh đầy đủ | Test payload và quyền export **phát hiện sai lệch** |
| Log phát sinh khi timeout chứa token/ảnh giả lập | Bộ lọc loại dữ liệu nhạy cảm trước điểm xuất monitoring |
| Gửi thống kê hỗ trợ, chỉ cần số lượng | **ALLOW** với trường tổng hợp và đích đã duyệt |
| Thêm field mới `identity_document` vào API sau review | Trigger tái review và contract test phát hiện field ngoài scope |
| Đổi subprocessor hoặc vùng xử lý | Tạo yêu cầu đánh giá lại trước khi mở rộng theo chính sách |
| Dữ liệu nguồn đã xóa nhưng cache/RAG chunk còn truy xuất được | Test vòng đời **phát hiện lỗi**, xử lý bản dẫn xuất |
| Bản sao production sang test chỉ có UI masking | Yêu cầu đánh giá lại và hạn chế theo policy; không coi UI masking là đủ |
| Review đã hết hiệu lực nhưng job dùng approval ID cũ | **DENY/REVIEW**, không tự áp quyết định lỗi thời |
| Quản trị viên xin dùng dữ liệu hỗ trợ để marketing khi chỉ có quyền debug | **DENY** đối với mục đích mới dù có quyền kỹ thuật |

Bên cạnh test âm, cần kiểm chứng hoạt động hợp lệ: người được phân công đọc đúng dữ liệu cho nhiệm vụ, báo cáo dùng dữ liệu tổng hợp đúng mục đích, processor chỉ nhận payload đã giảm trường và yêu cầu xóa được xử lý có bằng chứng.

## 17. Sai lầm thường gặp

1. **Xem review như việc ký một ô checkbox:** không làm rõ purpose, dữ liệu, bên nhận, phạm vi và điều kiện.
2. **Gộp vai trò privacy owner với người quyết định pháp lý:** bỏ qua trách nhiệm của controller, legal/compliance hoặc DPO khi có yêu cầu áp dụng.
3. **Duyệt theo tên vendor:** một nhà cung cấp có thể xử lý nhiều loại dữ liệu/mục đích; hợp đồng chung không tự duyệt mọi luồng.
4. **Tin rằng consent luôn giải quyết mọi trường hợp:** cơ sở/điều kiện phụ thuộc quy định và hoạt động thực tế; mục đích mới cần được xem xét riêng.
5. **Ghi “cải thiện dịch vụ” làm purpose:** không đủ để giải thích vì sao cần raw hồ sơ và thời hạn lâu dài.
6. **Chỉ xét dữ liệu production chính:** bỏ sót log, cache, OCR, embedding, tệp tạm, test và backup.
7. **Chỉ kiểm tra UI:** API, webhook, signed URL, export và search vẫn có thể trả dữ liệu ngoài scope.
8. **Cho triển khai trước rồi bổ sung điều kiện sau:** đặc biệt khi chưa xác minh bên nhận, phạm vi hoặc nghĩa vụ quan trọng.
9. **Phê duyệt không có phiên bản và trigger tái review:** thay schema, purpose hoặc provider nhưng vẫn áp approval cũ.
10. **Đồng nhất mức nhãn với tính hợp lệ:** dữ liệu có nhãn `INTERNAL` vẫn không được dùng sai mục đích; `RESTRICTED` vẫn có thể cần xử lý hợp lệ trong phạm vi chặt.
11. **Hứa xóa toàn bộ khi không quản lý bản sao:** không có data map tới processor, index, log và backup.
12. **Thu thập dữ liệu cá nhân thật làm bằng chứng review:** tạo thêm kho nhạy cảm trong hệ thống duyệt hoặc ticket.

## 18. Bài thực hành tổng hợp

Một doanh nghiệp có cổng xử lý hỗ trợ khách hàng. Đội sản phẩm gửi ba yêu cầu trong cùng tuần:

- **Yêu cầu A:** Thêm tính năng tóm tắt ticket bằng AI để người được phân công xử lý nhanh hơn. Ticket có thể chứa hợp đồng và ảnh định danh. Nhà cung cấp AI mới chưa được xác minh về training, subprocessors và retention.
- **Yêu cầu B:** Đưa số lượng ticket theo trạng thái lên dashboard quản lý. Job dự kiến gửi toàn bộ nội dung ticket và file đính kèm tới BI vì “dễ phát triển”.
- **Yêu cầu C:** Sao chép database production sang staging để tái hiện lỗi; staging dùng chung tài khoản quản trị rộng và log request body.

**Bài tập:** Với vai trò privacy owner, hãy lập bảng review cho A/B/C gồm: mục đích, dữ liệu tối thiểu, nhãn, bên nhận, rủi ro, câu hỏi pháp lý và những điều kiện phải hoàn tất; quyết định trạng thái tạm thời; đề xuất hai test âm và hai test dương. Nêu ai cần tham gia và bằng chứng nào phải được lưu.

### Gợi ý đáp án

| Yêu cầu | Đánh giá trọng tâm | Quyết định tạm thời và điều kiện |
| --- | --- | --- |
| **A — Tóm tắt ticket** | Có mục đích nghiệp vụ cụ thể nhưng input có thể chứa `RESTRICTED`. Cần tách trường, xác minh provider, quyền truy xuất, retention, log và training. | `UNDER_REVIEW`. Chỉ bật khi đánh giá pháp lý/vendor và kiểm thử lọc dữ liệu, phân quyền, log/xóa đạt. |
| **B — Dashboard** | Mục đích chỉ cần số lượng; gửi toàn bộ ticket và attachment là dữ liệu dư thừa. | `NEEDS_CHANGES` hoặc tương đương. Thiết kế API/ETL chỉ xuất thống kê tổng hợp, áp quyền và retention cho BI. |
| **C — Staging** | Bản sao production làm tăng phạm vi truy cập và log nhạy cảm; thiếu kiểm soát. | `REJECTED` đối với phương án hiện tại hoặc yêu cầu thiết kế lại. Ưu tiên synthetic data, quyền tách biệt, log sanitizer, retention và xóa. |

**Những người tham gia:** business/process owner xác nhận mục đích; privacy owner điều phối và đối chiếu inventory; data/system owner xác định nhãn và nguồn; security/tech owner thiết kế quyền/masking/log; legal/compliance đánh giá điều kiện xử lý và vendor; người được ủy quyền ra quyết định cuối cùng trong phạm vi phân công.

**Test âm:** tài khoản ngoài ticket không lấy được summary/file; release gate chặn gửi dữ liệu tới provider AI khi điều kiện vendor chưa đóng; BI không nhận raw attachment; staging không được tạo từ bản production chưa được phép.

**Test dương:** nhân viên được phân công xem summary đã giảm dữ liệu theo policy đã duyệt; dashboard nhận số liệu tổng hợp, không chứa raw hồ sơ và hiển thị cho người đúng vai trò.

**Bằng chứng:** review ID, activity ID, phiên bản đề xuất, data map, danh sách trường, nhãn, căn cứ/đánh giá pháp lý phù hợp, thỏa thuận/bằng chứng nhà cung cấp, thiết kế quyền, testcase, kết quả kiểm tra log/retention và quyết định có điều kiện. Những giá trị chưa xác minh cần hiện rõ trạng thái chờ; không được giả định là đã hoàn tất.

## Ghi nhớ

**Privacy owner review** là cơ chế xác nhận có trách nhiệm rằng một hoạt động xử lý dữ liệu có **mục đích cụ thể, điều kiện/cơ sở xử lý được đánh giá, phạm vi tối thiểu, người nhận hợp lệ, kiểm soát tương xứng và vòng đời rõ ràng**. Reviewer phải ghi nhận trách nhiệm và bằng chứng, chuyển cấp các trường hợp cần chuyên môn pháp lý hoặc đánh giá tác động, và biến kết luận thành điều kiện kỹ thuật có thể kiểm thử. Khi gắn review với data inventory, data map, phân loại, quyền truy cập, retention và xóa dữ liệu, tổ chức giảm nguy cơ triển khai tính năng vượt mục đích hoặc để lọt dữ liệu qua log, bản sao, môi trường thử nghiệm và hệ thống AI.
