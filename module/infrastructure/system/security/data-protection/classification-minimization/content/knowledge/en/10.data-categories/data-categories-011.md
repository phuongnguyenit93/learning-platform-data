# Derived data

## Mục tiêu học tập

Sau khi học xong, người học có thể:

- Giải thích **derived data (dữ liệu dẫn xuất)** là gì, phân biệt với dữ liệu nguồn, bản sao nguyên vẹn, metadata và dữ liệu đã ẩn danh hóa.
- Nhận diện dữ liệu dẫn xuất trong ETL/ELT, báo cáo, chỉ mục tìm kiếm, OCR, log, cache, phân tích hành vi và hệ thống AI/RAG.
- Thiết kế **data lineage/provenance** để biết nguồn nào tạo ra dẫn xuất, bằng phép biến đổi nào, cho mục đích nào và do ai chịu trách nhiệm.
- Đánh giá lại **nhãn phân loại, rủi ro tiết lộ, khả năng tái định danh, quyền truy cập và mục đích** cho bản dẫn xuất; không tự động hạ nhãn chỉ vì dữ liệu đã được biến đổi.
- Áp dụng data minimization, masking, redaction, aggregation và kiểm soát điểm xuất khi tạo hoặc chia sẻ dữ liệu dẫn xuất.
- Liên kết retention, thu hồi quyền, sửa dữ liệu và xóa dữ liệu gốc với các bản dẫn xuất, bản sao, cache, index, backup và bên xử lý.
- Xây dựng metadata, chính sách kiểm soát và ca kiểm thử có thể kiểm chứng trong một luồng dữ liệu thực tế.

Bài thuộc chương **Nhóm dữ liệu** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu của mô-đun là kiểm kê, phân loại, xác định mục đích và tối thiểu hóa dữ liệu, sau đó bảo vệ việc chia sẻ, log, dữ liệu kiểm thử, bản sao, retention và xóa trong **toàn bộ vòng đời**. Derived data là một nhóm đặc biệt vì nó **được tạo ra từ dữ liệu khác nhưng vẫn có thể mang thông tin và rủi ro của nguồn**.

## 1. Derived data là gì?

**Derived data** là dữ liệu được **tính toán, trích xuất, kết hợp, chuyển đổi, tổng hợp hoặc suy luận** từ một hay nhiều nguồn dữ liệu đã tồn tại. Dữ liệu đầu ra có thể khác định dạng, độ chi tiết, cấu trúc hoặc ý nghĩa so với nguồn ban đầu.

Ví dụ:

- Một tập giao dịch được tính thành **doanh thu theo tuần**.
- Ảnh giấy tờ được **OCR** thành văn bản.
- Một ticket dài được **tóm tắt** thành các ý chính.
- Bản ghi khách hàng và đơn hàng được **JOIN** thành bảng phân tích.
- Các lần truy cập được dùng để tính **điểm rủi ro tài khoản**.
- Một tài liệu được cắt thành **chunk** và chuyển thành **embedding** trong hệ thống RAG.
- Dữ liệu nguồn được chuyển thành **bảng search index** để truy vấn nhanh hơn.
- Một trường nhạy cảm được **che bớt** khi tạo bản xem hoặc bản xuất.

Công thức khái niệm:

```text
D1, D2, ... Dn --[transformation T; purpose P]--> D_derived

Input:   dữ liệu nguồn, phiên bản và nhãn
T:       phép biến đổi, cấu hình, mã, mô hình, tham số
P:       mục đích sử dụng được phê duyệt
Output:  dữ liệu mới cần inventory, nhãn, quyền, retention và owner
```

**Dữ liệu dẫn xuất không có nghĩa là dữ liệu ẩn danh.** Một bản OCR giữ nguyên số giấy tờ; một summary có thể tiết lộ bệnh trạng; embedding có thể tạo ra khả năng suy luận hoặc truy xuất nội dung nguồn. Ngược lại, một kết quả thống kê tổng hợp được thiết kế và kiểm chứng tốt có thể giảm đáng kể nguy cơ nhận dạng. Phải đánh giá **đầu ra thực tế và bối cảnh tiếp cận**, không suy từ tên kỹ thuật.

### Phân biệt bốn khái niệm dễ nhầm

| Khái niệm | Bản chất | Ví dụ | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Source data** | Dữ liệu được sử dụng làm đầu vào của hoạt động | File scan, giao dịch gốc | Cần biết nơi lưu, owner, mục đích, nhãn |
| **Copy/replica** | Bản sao về cơ bản giữ cùng nội dung | File được đồng bộ sang backup | Thường kế thừa rủi ro của bản gốc; không tự là một mục đích mới |
| **Derived data** | Nội dung mới hình thành qua phép biến đổi hoặc suy luận | OCR text, summary, feature, report | Cần đánh giá thông tin vẫn còn và thông tin mới có thể suy ra |
| **Metadata** | Thông tin mô tả dữ liệu/tài sản | `source_id`, loại file, thời điểm | Metadata cũng có thể là dữ liệu cá nhân/nhạy cảm, tùy nội dung và khả năng liên kết |

Một bản dữ liệu vừa có thể là **derived data** vừa là **bản sao** ở một bước khác. Ví dụ bảng tổng hợp được tạo bằng SQL là dẫn xuất của giao dịch gốc; bản sao bảng tổng hợp sang kho BI là replica của tài sản dẫn xuất. Cả hai quan hệ cần được ghi trên data map.

## 2. Nhóm dữ liệu dẫn xuất thường gặp

| Nhóm dẫn xuất | Nguồn và phép biến đổi | Đầu ra | Rủi ro điển hình |
| --- | --- | --- | --- |
| **Trích xuất** | OCR ảnh/PDF, ASR âm thanh, parser email | Văn bản, transcript, các trường nhận dạng | Chuyển dữ liệu khó tìm kiếm thành văn bản dễ sao chép |
| **Chuẩn hóa/chuyển đổi** | Đổi encoding, đơn vị, format, schema | Bản ghi đã chuẩn hóa | Mang nguyên định danh hoặc secret sang hệ thống mới |
| **Kết hợp/làm giàu** | JOIN dữ liệu hồ sơ và hành vi | Hồ sơ tổng hợp, customer 360 | Tăng khả năng nhận dạng, suy luận dữ liệu nhạy cảm |
| **Tổng hợp** | COUNT, SUM, AVG, grouping | Báo cáo, dashboard, chỉ số | Nhóm nhỏ và truy vấn chênh lệch có thể tiết lộ cá nhân |
| **Chấm điểm/phân loại** | Rules hoặc ML trên dữ liệu nguồn | Fraud score, phân khúc, nhãn dự đoán | Kết quả có thể là thông tin nhạy cảm hoặc ảnh hưởng tới cá nhân |
| **Nội dung sinh** | Tóm tắt, dịch, phân loại tài liệu bằng AI | Summary, bản dịch, câu trả lời | Có thể giữ lại/suy diễn dữ liệu nguồn, đồng thời có sai số |
| **Tìm kiếm/RAG** | Chunking, tokenization, embedding, indexing | Chunk, vector, chỉ mục, snippet | Truy xuất sai quyền, rò rỉ qua cache hoặc kết quả tìm kiếm |
| **Bản hiển thị** | Masking/redaction có kiểm soát | Preview, bản chia sẻ | Che sai kỹ thuật có thể để lộ bản gốc, text layer, metadata |
| **Dữ liệu kiểm thử** | Chuyển đổi dữ liệu production | Dataset giả danh hóa/đã thay trường | Có thể còn định danh gián tiếp, bảng mapping và mối tương quan thật |
| **Log/telemetry dẫn xuất** | Tạo sự kiện, trace, exception, metrics | Audit record, event, biểu đồ | Payload, ID, token bị chép vào hệ thống quan sát |

Một biến đổi có thể tạo **nhiều sản phẩm đồng thời**. Khi xử lý tài liệu PDF, ứng dụng có thể sinh OCR text, ảnh preview, thumbnail, snippet, embedding và audit event. Nếu chỉ kiểm kê file gốc, tổ chức sẽ bỏ sót những tài sản chứa nội dung gần tương đương nhưng nằm ở hệ thống khác.

## 3. Dữ liệu dẫn xuất có thể tạo ra thông tin mới

Không phải phép biến đổi nào cũng làm giảm rủi ro. Có ít nhất ba kiểu thay đổi cần đánh giá:

1. **Giữ lại:** đầu ra vẫn chứa một phần hoặc toàn bộ thông tin nhạy cảm nguồn, như bản dịch hoặc OCR.
2. **Kết hợp:** từ nhiều nguồn riêng lẻ, hệ thống tạo một hồ sơ có giá trị suy luận lớn hơn, ví dụ liên kết lịch sử mua hàng, vị trí và email.
3. **Suy luận:** mô hình tạo thông tin mới về người/đơn vị dựa trên dấu hiệu đầu vào, như điểm nguy cơ gian lận hoặc ước đoán sở thích.

Điều này ảnh hưởng trực tiếp đến **classification**: một bản tóm tắt ngắn không mặc nhiên ít nhạy cảm; một dự đoán có thể cần được bảo vệ dù những trường đầu vào riêng lẻ không được đánh nhãn cao.

### Ví dụ kết hợp định danh gián tiếp

Giả sử hệ thống A có mã người dùng và lịch sử truy cập, hệ thống B có bảng mapping mã người dùng với email, hệ thống C có thông tin đơn hàng. Khi join ba bảng, kết quả có thể thể hiện hành vi mua sắm của một người xác định.

Ngay cả khi đầu ra không giữ cột `email`, bản ghi vẫn có thể liên kết ngược qua `user_id` hoặc các đặc trưng hiếm. Việc bỏ họ tên **không đủ** để khẳng định dữ liệu dẫn xuất đã ẩn danh.

### Ví dụ thống kê nhóm nhỏ và truy vấn chênh lệch

Một dashboard chỉ trả số người trong nhóm. Nhưng nếu người dùng có thể lọc liên tiếp “tất cả khách hàng trong nhóm” rồi “tất cả trừ người X” và lấy hiệu hai kết quả, họ có thể suy ra thông tin về X.

Vì vậy, với dữ liệu tổng hợp cần xem xét **kích thước nhóm, bộ lọc kết hợp, khả năng truy vấn lặp, dữ liệu đối chiếu và hạn mức công bố**. Các biện pháp như ngưỡng nhóm, hạn chế truy vấn hoặc differential privacy có thể thích hợp trong một số bài toán, nhưng không có ngưỡng chung bảo đảm ẩn danh cho mọi trường hợp.

## 4. Lineage và provenance: không mất dấu nguồn

**Data lineage** mô tả dữ liệu đi qua những nguồn, phép biến đổi và hệ thống nào. **Provenance** nhấn mạnh xuất xứ và bằng chứng về **cách một đầu ra được tạo**: nguồn, phiên bản, thời điểm, job, cấu hình và người/đơn vị chịu trách nhiệm.

Một lineage hữu ích cần trả lời:

- Dữ liệu đầu ra bắt nguồn từ những `asset_id` và phiên bản nào?
- Phép biến đổi là SQL, ETL, OCR, thuật toán hay model? Phiên bản nào?
- Ai chạy job, tại thời điểm nào, với mục đích/phạm vi cho phép nào?
- Đầu ra nằm ở đâu, ai nhận, thuộc tenant nào, có bản sao nào?
- Nếu nguồn bị sửa, hạ/nâng nhãn, thu hồi quyền hoặc xóa, **những dẫn xuất nào bị ảnh hưởng**?
- Có thể tái tạo đầu ra từ nguồn đáng tin cậy không? Nếu không, cần quản lý nó như tài sản độc lập tới mức nào?

### Sơ đồ lineage minh họa

```mermaid
flowchart LR
  S1["File đính kèm: ID-IMAGE"] --> OCR["OCR / parser"]
  OCR --> TXT["OCR-TEXT"]
  TXT --> EXTRACT["Bộ trích xuất trường"]
  EXTRACT --> FIELDS["IDENTITY-FIELDS"]
  FIELDS --> VERIFY["Quy trình xác minh"]
  VERIFY --> FLAG["VERIFICATION-STATUS"]
  TXT --> CHUNK["Chunking / embedding"]
  CHUNK --> INDEX["RAG-INDEX"]
  TXT --> PREVIEW["Masked preview"]
  FLAG --> TICKET["Ticket"]
  TXT -. "Audit metadata, không raw text" .-> LOG["Monitoring"]
  INDEX --> CACHE["Search / answer cache"]
```

Trong sơ đồ, `VERIFICATION-STATUS` có thể ít thông tin hơn bản scan, nhưng `OCR-TEXT` và `RAG-INDEX` cần đánh giá nghiêm ngặt. Các asset còn lại không bị xóa tự động chỉ vì ứng dụng đã đổi màn hình sang hiển thị trạng thái.

### Lineage cấp dữ liệu và cấp tài sản

- **Asset-level lineage:** liên kết bảng, file, kho dữ liệu, pipeline, model với nhau. Hữu ích để kiểm kê và xác định phạm vi ảnh hưởng.
- **Column/field-level lineage:** trường nào của output đến từ những trường nào của input. Quan trọng cho data minimization và masking.
- **Record/document-level lineage:** bản dẫn xuất này liên quan hồ sơ hoặc tài liệu cụ thể nào. Quan trọng cho thu hồi quyền, sửa và xóa theo chủ thể.
- **Model/version lineage:** output được sinh bởi model, prompt template, cấu hình hoặc phiên bản nào. Hữu ích cho giải thích và kiểm tra lại khi model thay đổi.

Không cần lưu toàn bộ payload nhạy cảm trong catalog lineage. Dùng tham chiếu ID, version và metadata đã phân quyền; bảo vệ mapping giữa ID và người dùng.

## 5. Kế thừa nhãn: quy tắc an toàn ban đầu, không phải kết luận cuối cùng

Một cách thiết kế thường dùng là **không tự động hạ nhãn** khi tạo dữ liệu dẫn xuất. Trong quá trình xử lý chưa được thẩm định, có thể dùng **mức bảo vệ tối thiểu không thấp hơn nguồn liên quan**, kết hợp các policy theo tenant, mục đích và quyền. Sau đó đánh giá lại đầu ra thực tế để xác định chính sách riêng.

Ví dụ một tổ chức dùng bốn nhãn `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` và `RESTRICTED` (chỉ là mẫu nội bộ). Nếu kết hợp nguồn `CONFIDENTIAL` và `RESTRICTED`, việc đặt bản dẫn xuất ở `PUBLIC` chỉ vì đã đổi định dạng là sai. Nhưng phép tổng hợp được thiết kế và kiểm chứng nghiêm ngặt **có thể** tạo một đầu ra ít nhạy cảm hơn, nếu được người có thẩm quyền phê duyệt và quyền riêng của đầu ra được xác định.

| Kiểu biến đổi | Quy tắc đánh giá nhãn ban đầu | Khi nào xem xét thay đổi nhãn? |
| --- | --- | --- |
| Copy, OCR, dịch, reformat | Giữ mức bảo vệ tương ứng với thông tin nguồn | Chỉ khi đầu ra thật sự loại bỏ thông tin và đã được kiểm tra |
| JOIN/làm giàu | Bảo vệ ít nhất phù hợp tập nguồn, đồng thời kiểm tra rủi ro suy luận mới | Có thể phải **nâng** mức bảo vệ vì liên kết làm tăng khả năng nhận dạng |
| Tóm tắt/AI-generated answer | Xem xét mọi thông tin được giữ hoặc suy ra; không mặc nhiên giảm nhãn | Đánh giá nội dung đầu ra, nguồn trích và đối tượng nhận |
| Aggregation | Áp bảo vệ của nguồn trong lúc xử lý | Hạ mức chỉ sau khi kiểm tra nguy cơ nhóm nhỏ, chênh lệch và tái định danh |
| Masked view | Bảo vệ bản gốc vẫn giữ nguyên | Có thể phân loại và cấp quyền riêng **cho bản masked** đã xác minh |
| Redaction đã kiểm chứng | Ban đầu bảo vệ như nguồn tới khi kiểm tra | Có thể phân loại lại **bản xuất** nếu dữ liệu nhạy cảm đã thật sự bị loại bỏ |
| Embedding/vector | Xem là tài sản dẫn xuất có liên hệ nguồn và nguy cơ lộ thông tin | Không coi vector là anonymous chỉ vì khó đọc trực tiếp |
| Scoring/profiling | Đánh giá nội dung mới được suy ra, tác động và bối cảnh sử dụng | Có thể cần mức bảo vệ cao hơn dữ liệu đầu vào riêng lẻ |

**Không lấy giá trị `MAX(label)` làm toàn bộ chính sách.** Các nhãn có thể là tập có thứ tự hoặc các compartment/thuộc tính không thể so sánh bằng số. Ngoài mức nhạy cảm, phải giữ **tenant, purpose, nguồn quyền, người nhận và điều kiện chia sẻ**. Một báo cáo `CONFIDENTIAL` của tenant A không được chia cho tenant B chỉ vì hai bên có cùng clearance.

### Declassification hoặc cấp nhãn lại

Một quy trình phê duyệt bản ít nhạy cảm hơn cần có:

1. **Mục đích chia sẻ** và danh mục dữ liệu cần thiết của bên nhận.
2. **Cơ chế biến đổi** (redaction, aggregation hoặc loại trường) với cấu hình/phiên bản.
3. **Kiểm tra đầu ra**: nội dung hiển thị, lớp ẩn, metadata, khả năng khôi phục, suy luận và nhóm nhỏ.
4. **Người/nhóm có thẩm quyền** duyệt nhãn và phạm vi chia sẻ.
5. **Bằng chứng, version và hiệu lực** áp dụng chỉ cho bản đã kiểm tra.
6. **Ràng buộc lại** nếu output, source, schema, model hoặc dữ liệu liên kết thay đổi.

Không hạ nhãn trên **nguồn gốc** chỉ vì một bản export đã được làm sạch.

## 6. Derived data và purpose limitation

Bản dẫn xuất có thể được tạo ra cho **một mục đích cụ thể** nhưng sau đó bị tái sử dụng cho mục đích khác. Đây là vấn đề dù cả hai bên đều có quyền kỹ thuật truy cập hệ thống.

Ví dụ:

- Tạo `verification_status` để xác minh yêu cầu đổi thông tin tài khoản có thể phù hợp với hoạt động hỗ trợ được duyệt.
- Dùng `verification_status` cùng lịch sử liên hệ để quyết định chiến dịch marketing là một mục đích mới cần được đánh giá.
- Dùng summary ticket để nhân viên được phân công xử lý nhanh hơn không tự cho phép đưa summary vào bộ dữ liệu huấn luyện AI.
- Biểu đồ doanh thu tổng hợp để quản trị kinh doanh không mặc nhiên được chuyển cho đối tác bên ngoài với những bộ lọc có thể nhận dạng cá nhân.

Một bản ghi dẫn xuất cần liên kết tới **processing activity**, `allowed_purposes`, `prohibited_reuses` và **đánh giá điều kiện cho phép** theo quy định áp dụng. Việc dữ liệu được sinh tự động không miễn trừ nghĩa vụ quản trị.

**Không dùng purpose do client tự khai** làm bằng chứng: workflow phải được nhận diện và kiểm chứng phía máy chủ. Mỗi điểm xuất và hành động truy vấn/huấn luyện/chia sẻ cần đánh giá lại phạm vi purpose.

### Khi phải tách một activity mới

Cân nhắc tách hoạt động xử lý khi thay đổi:

- Kết quả/đối tượng sử dụng (ví dụ từ xác minh hồ sơ sang profiling).
- Nguồn dữ liệu hoặc loại dẫn xuất có độ nhạy cảm mới.
- Người nhận, processor/subprocessor, khu vực xử lý.
- Điều kiện cho phép và quyền của chủ thể liên quan.
- Retention hoặc mô hình lưu bản sao.
- Quyền export hoặc việc sử dụng cho training, phân tích quy mô lớn.

Trong mỗi trường hợp, data inventory và lineage giúp xác định những source/derived assets sẽ nằm trong phạm vi thay đổi.

## 7. Tối thiểu hóa dữ liệu trước, trong và sau biến đổi

Một phép biến đổi không tự động là minimization. Ví dụ, tóm tắt toàn bộ hợp đồng 30 trang có thể vẫn tiết lộ điều khoản nhạy cảm; tạo embedding cho mọi file có thể mở rộng phạm vi truy vấn, dù không gửi bản PDF cho người dùng.

Cần xem xét ít nhất ba lớp:

| Thời điểm | Câu hỏi | Kiểm soát |
| --- | --- | --- |
| **Trước biến đổi** | Có cần đọc tất cả nguồn, trang, cột, hồ sơ không? | Chọn đúng tài sản, query projection, lọc tenant, page/field selection |
| **Trong biến đổi** | Có tạo file tạm, log, cache, bản staging hoặc dữ liệu trung gian dư thừa? | In-memory khi phù hợp, hạn chế tệp tạm, log sanitization, quyền worker |
| **Sau biến đổi** | Đầu ra có chứa thông tin dư, còn liên kết được tới cá nhân không? | Masking/redaction/aggregation phù hợp, giới hạn quyền xuất, kiểm tra kết quả |

### Ví dụ 1 — Từ ảnh định danh tới kết quả xác minh

Thay vì cho mọi bộ phận truy cập ảnh gốc hoặc OCR text, hệ thống có thể xuất một kết quả `VERIFIED` hoặc `REVIEW_REQUIRED` nếu đó là thông tin đủ cho nhiệm vụ. Tuy nhiên, dịch vụ xác minh vẫn có thể cần xem ảnh trong phạm vi được phê duyệt; việc tối thiểu hóa phải dựa trên chức năng thật, không tạo nguy cơ kết luận sai.

### Ví dụ 2 — Từ giao dịch tới dashboard

Dashboard số lượng đơn theo tháng thường không cần số điện thoại, địa chỉ và file chứng từ. Data pipeline nên **chọn trường và nhóm dữ liệu tối thiểu** từ nguồn, tránh gửi bản ghi đầy đủ vào kho phân tích rồi chỉ ẩn cột trên biểu đồ.

### Ví dụ 3 — Từ ticket tới RAG

Nếu người dùng hỏi “ticket đã hoàn tất chưa?”, chỉ cần trạng thái từ nguồn có thẩm quyền. Không cần đưa toàn bộ cuộc hội thoại chứa tài liệu định danh vào prompt. Khi cần tra nội dung ticket, retrieval phải kiểm tra quyền theo hồ sơ **trước** khi cung cấp chunk cho model.

## 8. Biến đổi giảm rủi ro: giá trị và giới hạn

| Kỹ thuật | Mục tiêu | Điều không được ngộ nhận |
| --- | --- | --- |
| **Masking** | Che giá trị khi xem hoặc xuất | Backend và bản raw vẫn có thể giữ nguyên; che frontend không bảo vệ API |
| **Redaction** | Loại nội dung khỏi bản chia sẻ | PDF có hình chữ nhật che nhưng text layer/comment còn nguyên vẫn lộ |
| **Pseudonymization** | Thay định danh trực tiếp bằng mã và giữ khả năng nối có kiểm soát | Dữ liệu vẫn có thể liên kết ngược; không tự thành anonymous |
| **Tokenization** | Thay dữ liệu nhạy cảm bằng token tham chiếu tới vault/mapping | Vault, quyền tra ngược và vòng đời token cần được bảo vệ |
| **Aggregation** | Thống kê theo nhóm thay vì từng cá nhân | Nhóm nhỏ, bộ lọc lặp hoặc chênh lệch kết quả có thể tiết lộ |
| **Generalization/bucketing** | Giảm độ chi tiết thời gian, tuổi, địa điểm... | Tổ hợp thuộc tính vẫn có thể nhận dạng |
| **Sampling** | Dùng một phần tập nguồn | Mẫu vẫn có thể chứa dữ liệu cá nhân đầy đủ |
| **Differential privacy** | Hạn chế mức ảnh hưởng của một bản ghi lên kết quả theo cơ chế xác suất có tham số | Cần thiết kế ngân sách riêng tư, điều kiện truy vấn và đánh giá tính hữu ích; không phải nút bật chung |
| **Hash/HMAC** | Tạo dấu vết/khóa đối chiếu ở một số trường hợp | Hash dữ liệu ít entropy có thể bị dò; chưa chắc làm dữ liệu vô danh |
| **Encryption** | Bảo vệ nội dung khi lưu/truyền hoặc xử lý trong cơ chế phù hợp | Người nhận được giải mã vẫn có thể dùng dữ liệu sai mục đích |

Không chọn kỹ thuật chỉ để đạt một tên nhãn đẹp. Phải kiểm thử bằng **dữ liệu đại diện hoặc dữ liệu giả** và đánh giá bối cảnh bên nhận. Một báo cáo tổng hợp đã kiểm chứng có thể được chia sẻ rộng hơn, nhưng bản gốc, bảng trung gian và mapping vẫn được quản lý với chính sách riêng.

## 9. Chính sách bảo vệ: nguồn, phép biến đổi và đầu ra

Một kiến trúc quản trị nên kiểm tra ba cổng độc lập:

1. **Can read source?** Job hoặc người dùng có quyền đọc những nguồn cần thiết cho hoạt động được duyệt không?
2. **Can derive?** Mục đích, phép biến đổi và phạm vi dữ liệu/đích tạo ra có hợp lệ không?
3. **Can release output?** Người nhận có quyền xem, tải, chia sẻ hoặc tái sử dụng **đầu ra này** không?

```mermaid
flowchart TD
  REQ["Yêu cầu tạo/chia sẻ dẫn xuất"] --> ACT["Xác minh activity, subject và purpose"]
  ACT --> SRC["Tra cứu source IDs, nhãn, tenant, quyền"]
  SRC --> A{"Được phép đọc và biến đổi nguồn?"}
  A -- "Không / thiếu thuộc tính" --> DENY["DENY / REVIEW"]
  A -- "Có" --> MIN["Đọc đúng trường/hồ sơ cần thiết"]
  MIN --> TRANS["Transform trong môi trường kiểm soát"]
  TRANS --> META["Gắn lineage, owner, version, nhãn tạm"]
  META --> ASSESS{"Đánh giá nội dung/rủi ro đầu ra"}
  ASSESS -- "Chưa đủ" --> HOLD["Hạn chế truy cập, yêu cầu review"]
  ASSESS -- "Đạt" --> POLICY["Gắn nhãn, purpose, quyền, retention được duyệt"]
  POLICY --> OUT{"Người nhận/action/đích được phép?"}
  OUT -- "Không" --> DENY
  OUT -- "Có" --> SERVE["Trả dữ liệu tối thiểu / chia sẻ có kiểm soát"]
  SERVE --> AUDIT["Audit metadata, không raw payload"]
  POLICY --> LIFE["Theo dõi sửa/xóa nguồn và bản dẫn xuất"]
```

Nếu mất metadata nguồn, policy engine lỗi, output chưa được kiểm tra hoặc có vấn đề ở bước parser, không chuyển mặc định sang public. Chọn nhánh **deny/review** theo chính sách, đồng thời để nghiệp vụ có cách rà soát/hợp thức hóa nguồn và xử lý lỗi.

### Mô hình kiểm soát hành động

| Hành động | Điều kiện cần xét |
| --- | --- |
| `derive` | Quyền đọc nguồn, purpose, transform đã được duyệt, giới hạn scope |
| `read` | Nhãn output, subject, tenant, quan hệ công việc, purpose |
| `download` | Quyền tải riêng, phạm vi file, nhãn và chính sách endpoint |
| `share` | Bên nhận, mục đích chia sẻ, bảo vệ output, ranh giới tin cậy |
| `index` | Có được tạo chỉ mục/tìm kiếm từ nguồn này không? Chunk được kế thừa policy ra sao? |
| `train` | Có được dùng tập dữ liệu dẫn xuất cho huấn luyện không, theo điều kiện nào? |
| `update` | Dẫn xuất có thể tính lại không, người nào được can thiệp dữ liệu/scores? |
| `delete` | Nghĩa vụ, lineage, bản sao, quyền thực hiện và bằng chứng |
| `restore` | Không tái mở quyền hoặc tái xuất hiện dữ liệu đã bị hạn chế/xóa trái chính sách |

Một người có quyền xem output `masked` không đương nhiên có quyền đọc source raw; quyền của một job ETL không nên được chia sẻ với giao diện cho người dùng cuối.

## 10. Mẫu inventory cho derived data

Cần xem mỗi dẫn xuất đáng quản trị là một **data asset** với ID riêng, đồng thời liên kết nhiều nguồn (nếu có). Không đặt thông tin cá nhân thật vào record quản trị.

| Trường | Nội dung nên lưu | Lý do |
| --- | --- | --- |
| `derived_asset_id` | ID ổn định của output | Xác định đối tượng quyền/xóa/chia sẻ |
| `source_asset_refs` | Các nguồn và version tương ứng | Truy vết nguồn gốc và ảnh hưởng khi đổi |
| `transformation_ref` | Job/model/code/prompt/config version | Reproduce hoặc kiểm chứng kết quả |
| `processing_activity_id` | Hoạt động và mục đích đã duyệt | Không tái sử dụng vô hạn theo khả năng kỹ thuật |
| `classification` và `status` | Nhãn output, trạng thái đánh giá | Chọn policy thích hợp; phân biệt chưa duyệt |
| `sensitive_features` | Các nhóm thông tin nguồn còn tồn tại/suy ra | Giải thích vì sao output vẫn cần bảo vệ |
| `tenant_scope` / `compartments` | Phạm vi chủ thể được phép | Tránh cross-tenant, cross-project |
| `recipients` / `egress_points` | Ai và qua đâu nhận output | Theo dõi dữ liệu rời hệ thống |
| `retention_policy_ref` | Chính sách lưu riêng của output | Phù hợp mục đích, không chỉ copy từ nguồn |
| `source_change_behavior` | Rebuild/invalidate/delete/review | Xử lý khi dữ liệu gốc đổi hoặc hết quyền |
| `copies` / `processors` | Cache, index, backup, vendor | Hoàn thiện vòng đời |
| `owner` / `evidence_ref` | Người quyết định và bằng chứng | Chịu trách nhiệm khi thay nhãn |

### Ví dụ YAML

Dưới đây là metadata **giả lập để học tập**, không phải cấu hình chuẩn cho IAM, DLP, OPA hoặc một sản phẩm data catalog cụ thể:

```yaml
derived_asset_id: DER-CASE-SUMMARY-001
name: authorized-support-case-summary
asset_type: ai_generated_summary
owner_team: support-platform
environment: production

processing:
  activity_id: ACT-CASE-RESOLUTION
  purpose: assist_assigned_case_agent
  prohibited_reuses:
    - general_model_training
    - unrelated_marketing

lineage:
  source_assets:
    - asset_id: SUPPORT-TICKET
      source_field_groups: [case_text, case_status]
    - asset_id: SUPPORT-ATTACHMENT
      source_field_groups: [approved_excerpts]
  transformation:
    type: summarize
    pipeline_ref: support-summary-pipeline
    pipeline_version: v3
    model_ref: approved-model-reference
    prompt_template_ref: approved-summary-template
  source_version_tracking: required

classification:
  provisional_level: RESTRICTED
  approved_output_level: null
  review_status: REVIEW_REQUIRED
  possible_sensitive_content: [identity_data, account_context]
  declassification_requires_approval: true

access:
  tenant_isolation: true
  case_assignment_required: true
  permitted_actions: [read_authorized, correct, delete_per_policy]
  original_document_export: forbidden
  egress_destinations: [approved-support-ui]

lifecycle:
  output_retention_policy_ref: SUPPORT-SUMMARY-RETENTION
  invalidate_on_source_permission_change: true
  refresh_on_source_update: true
  delete_when_source_deleted_if_required_by_policy: true
  derived_copies: [search_cache, ai_output_store, backup_per_policy]
  processor_deletion_ref: PROVIDER-DELETION-REVIEW-PENDING

controls:
  raw_prompt_logging: false
  source_payload_in_audit: false
  test_data_policy: synthetic_preferred

review:
  privacy_owner_role: data-governance
  decision: PENDING
  evidence_ref: null
```

**Cách hiểu đúng:** `approved_output_level: null` và `REVIEW_REQUIRED` thể hiện đầu ra **chưa được hạ nhãn/cho phép chia sẻ rộng**. `raw_prompt_logging: false` là kiểm soát mong muốn cần được xác minh bằng cấu hình và test, không tự chứng minh provider không ghi log. `delete_when_source_deleted_if_required_by_policy` phải được triển khai thành hành động thực tế theo luật/chính sách áp dụng; không suy ra xóa diễn ra ngay trong mọi backup hay mọi bản huấn luyện.

## 11. Pseudocode bảo vệ luồng tạo dẫn xuất

```python
# Pseudocode mô tả ý tưởng, không phải triển khai production.
def create_derived_asset(subject, sources, transformation, activity_id):
    activity = activity_registry.get_approved(activity_id)
    if activity is None:
        return deny("ACTIVITY_NOT_APPROVED")

    metadata = data_catalog.load_authoritative(sources)
    if not metadata or any(x.classification_status != "CLASSIFIED" for x in metadata):
        return review("SOURCE_CLASSIFICATION_REQUIRED")

    if not access_policy.may_derive(
        subject=subject,
        sources=metadata,
        transformation=transformation,
        purpose=activity.purpose,
    ):
        return deny("DERIVATION_NOT_ALLOWED")

    minimal_inputs = select_allowed_fields(sources, activity, transformation)
    output = controlled_transform(minimal_inputs, transformation)

    output_metadata = build_lineage(
        sources=metadata,
        activity=activity,
        transformation_version=transformation.version,
    )
    # Nhãn bảo thủ ban đầu: chưa công khai khi chưa review đầu ra.
    output_metadata.review_status = "REVIEW_REQUIRED"
    output_metadata.restrictions = combine_source_restrictions(metadata)

    data_catalog.register(output, output_metadata)
    return restricted_handle(output_metadata.derived_asset_id)


def release_derived_asset(subject, asset_id, action, destination):
    asset = data_catalog.load_authoritative(asset_id)

    if asset is None or asset.review_status != "APPROVED":
        return deny("OUTPUT_NOT_APPROVED")

    if not access_policy.may_release(subject, asset, action, destination):
        return deny("OUTPUT_EGRESS_NOT_ALLOWED")

    return deliver_minimal_approved_view(asset, destination)
```

Đây là mã giả: `combine_source_restrictions` không có nghĩa chỉ lấy nhãn cao nhất. Nó phải xem các ràng buộc không so sánh được như tenant, compartment, purpose, cấm chia sẻ, quyền theo quan hệ và điều kiện đích. Ở hệ thống thật còn cần transaction, xử lý lỗi giữa data store/catalog, idempotency, cache invalidation, thay đổi quyền trong lúc xử lý và thu hồi tài sản chưa được duyệt.

## 12. Derived data trong ETL/ELT, BI và feature pipeline

ETL/ELT thường tạo tập dữ liệu mới bằng trích xuất, chuẩn hóa, join và tổng hợp. Rủi ro không nằm riêng ở kho dữ liệu cuối mà ở **toàn bộ các tầng trung gian**:

```text
Operational DB
    -> Extract / CDC / staging
    -> Clean / Join / Enrich
    -> Curated dataset
    -> Aggregation / BI export
    -> Cache / download / report
```

Ở mỗi tầng cần biết:

- **Ai có quyền đọc** dữ liệu nguồn và tạo dữ liệu mới?
- **Trường nào bị chuyển**? Có cần giữ cột định danh ở staging không?
- **Nhóm người dùng mới** có thể xem output không?
- **Thời hạn lưu** của staging, warehouse, bản export và bảng trung gian là gì?
- **Nguồn và output có đồng bộ** khi sửa dữ liệu, xóa hoặc thay đổi phạm vi quyền không?
- **Chất lượng dữ liệu** được kiểm tra thế nào để tránh join sai người, timestamp sai hoặc gán nhầm tenant?

### Feature data cho mô hình ML

`feature` như số giao dịch trong 30 ngày hoặc tần suất sử dụng dịch vụ có thể là dữ liệu dẫn xuất về cá nhân. Nó cần owner, purpose, nhãn, retention và quyền tương ứng; không phải chỉ là một số vô hại.

Khi feature store cung cấp dữ liệu cho nhiều model, cần tránh việc **một phép trích xuất đã được duyệt cho phát hiện gian lận** tự động được sử dụng cho mọi model hoặc mục đích khác. Phân quyền nên kết hợp `model_use_case`, `processing_activity`, môi trường và nhóm chủ thể được phép.

### Data quality cũng là bảo vệ

Một phép JOIN sai khóa có thể làm lẫn dữ liệu của hai người; một pipeline tính `risk_score` với dữ liệu cũ có thể tạo quyết định sai. Derived data cần kiểm thử **integrity và provenance** ngoài confidentiality:

- Join theo khóa được xác minh, không ghép theo tên gần giống khi không có cơ sở.
- Kiểm tra hàng trùng, null, schema, timezone, đơn vị và phiên bản source.
- Định nghĩa độ trễ chấp nhận và hành vi khi nguồn lỗi hoặc stale.
- Có cách sửa/rebuild dẫn xuất khi bản gốc được chỉnh.
- Audit việc thay đổi phép biến đổi/model, nhưng không ghi raw identity data vào log rộng quyền.

## 13. Derived data phi cấu trúc và AI/RAG

Đối với tài liệu, ảnh, âm thanh hoặc hội thoại, một luồng có thể tạo nhiều dẫn xuất mang nhạy cảm nguồn:

| Dẫn xuất | Ví dụ | Kiểm soát quan trọng |
| --- | --- | --- |
| OCR/ASR transcript | Scan ID, audio hỗ trợ khách hàng | Nhãn, quyền và retention phù hợp với nội dung trích xuất |
| Chunk tài liệu | Các đoạn hợp đồng hoặc ticket | Gắn `source_id`, `tenant_id`, version, quyền và mục đích |
| Embedding | Vector của chunk | Giới hạn truy vấn, lưu riêng theo quyền/tenant; đánh giá suy luận |
| Search snippet | Đoạn văn ngắn hiển thị khi tìm kiếm | Không trả tiêu đề/snippet nhạy cảm khi không có quyền |
| Summary | Bản tóm tắt được model tạo | Đánh giá thông tin còn lại và nội dung suy ra; tránh xem là nguồn chân lý |
| Model/tool output | Câu trả lời, JSON extract, recommendation | Kiểm tra schema, độ đúng, tác động và việc lưu log/cache |
| Conversation cache | Prompt/answer được tái sử dụng | Scope theo người dùng/case/quyền, thời hạn và invalidation |
| Training/evaluation dataset | Tài liệu đã chọn làm mẫu | Mục đích riêng, điều kiện cho phép, kiểm tra dữ liệu cá nhân/secret |

### RAG: lọc quyền trước khi dùng dữ liệu

Luồng an toàn thường gồm:

1. Xác thực người hỏi và xác định tài liệu/chunk **được phép truy xuất** theo tenant, vai trò, quan hệ hồ sơ và purpose.
2. Lọc ở retrieval và xác minh quyền với nguồn metadata đáng tin cậy trước khi đưa chunk vào ngữ cảnh.
3. Không cung cấp chunk ngoài quyền cho model rồi chỉ dựa vào prompt “không được tiết lộ”.
4. Kiểm tra nội dung và trích dẫn của câu trả lời; đường download file nguồn vẫn cần kiểm tra riêng.
5. Giới hạn việc lưu prompt, output, trace và cache; gắn lineage về nguồn và cơ chế xử lý khi nguồn đổi/xóa.
6. Đánh giá điều kiện của provider: việc dùng dữ liệu cho huấn luyện/cải thiện dịch vụ, subprocessors, khu vực xử lý và retention.

**Embedding không tự động là dữ liệu đã ẩn danh.** Vector có thể không đọc được trực tiếp như văn bản, nhưng vẫn có nguy cơ suy luận, membership hoặc tái dựng trong những điều kiện nhất định. Cần kiểm tra thiết kế cụ thể, không khẳng định rằng mọi embedding đều cho phép khôi phục văn bản, cũng không mặc định mọi embedding an toàn để công bố.

### Dẫn xuất do model sinh có thể sai

Một summary AI có thể gán nhầm một hành động cho khách hàng; một score có thể phản ánh dữ liệu thiếu hoặc bias. Khi đầu ra dùng để quyết định có tác động cao, phải xác định nguồn chân lý, kiểm tra độ tin cậy, quy trình rà soát phù hợp và quyền sửa thông tin. Không để tóm tắt thay thế giao dịch hoặc hồ sơ đã xác minh khi chưa có kiểm chứng.

## 14. Quản trị quyền chia sẻ và điểm xuất dữ liệu dẫn xuất

Derived data thường được tạo ra **để dễ chia sẻ hơn**, nhưng chính lúc đó ranh giới tin cậy thay đổi. Phải xác định bên nhận và hành động, không chỉ nhãn.

| Điểm xuất | Vấn đề cần hỏi | Kiểm soát điển hình |
| --- | --- | --- |
| API trả summary | Người gọi có quyền trên tài liệu nguồn hoặc bản output đã phê duyệt không? | Authz theo resource, tenant, purpose, field allowlist |
| Dashboard BI | Dữ liệu có nhóm quá nhỏ, có bộ lọc làm lộ cá nhân không? | Điều kiện công bố, chỉ số tổng hợp, giới hạn filter |
| CSV/PDF export | Bản export có metadata hoặc text layer nhạy cảm không? | Redaction test, quyền export riêng, scope và audit |
| Search snippet | Tiêu đề và đoạn trích có thể tiết lộ dữ liệu cấm không? | Filter quyền trước khi trả kết quả |
| AI prompt/API | Nhà cung cấp nhận raw chunk/prompt hay chỉ phần cần? | Egress review, minimization, vendor controls |
| Event/webhook | Payload biến đổi có cột không cần thiết hoặc định danh không? | Schema allowlist, contract test, destination policy |
| Log/monitoring | Dẫn xuất có bị chép vào trace, debug log hoặc exception không? | Sanitization tại nguồn, giới hạn quyền, retention |
| Backup/restore | Dữ liệu dẫn xuất có thể tái xuất hiện sau khi đã xóa? | Backup policy và xử lý quyền/xóa sau restore |

**Mã hóa khi truyền** không bù được việc chia sẻ sai người hoặc vượt mục đích. **Được xem bản gốc** không tự động cho phép xuất bản dẫn xuất tới một đối tác khác. **Được xem bản đã masking** cũng không mặc nhiên được tải raw source.

Khi tạo bản redaction để công bố, cần gắn `approved_output_version` và bằng chứng kiểm tra **đúng phiên bản**; thay đổi một trang PDF, model summary hoặc tập bản ghi có thể làm quyết định trước đó không còn áp dụng.

## 15. Retention: bản dẫn xuất có vòng đời riêng nhưng phụ thuộc nguồn

Dữ liệu dẫn xuất vừa là **tài sản mới có thể có mục đích/retention riêng**, vừa phụ thuộc nguồn. Không có quy tắc “xóa nguồn thì luôn xóa tất cả dẫn xuất ngay” hoặc “dẫn xuất có quyền tồn tại vĩnh viễn”. Cần đánh giá chính sách, nghĩa vụ và quan hệ thông tin thực tế.

Ba trường hợp thường gặp:

1. **Dẫn xuất chỉ phục vụ nguồn:** bản OCR tạm, thumbnail hoặc cache dùng cho ticket; khi ticket hết mục đích và không còn nghĩa vụ liên quan, các bản này thường cần xử lý theo chính sách kết thúc.
2. **Dẫn xuất có mục đích độc lập được cho phép:** báo cáo tổng hợp hoặc chứng cứ tối thiểu phù hợp; có thể có retention và điều kiện riêng, nhưng phải chứng minh được phạm vi và rủi ro.
3. **Dẫn xuất không thể tách đơn giản:** model đã được huấn luyện, báo cáo đã phát hành, backup theo chu kỳ hoặc file người nhận đã tải; cần xem khả năng truy hồi, giới hạn kỹ thuật và nghĩa vụ tương ứng, không hứa “xóa tức thì” khi không kiểm chứng được.

Một record nên có `source_change_behavior` mô tả ít nhất:

| Sự kiện ở nguồn | Hành động cần đánh giá đối với dẫn xuất |
| --- | --- |
| Sửa dữ liệu sai | Recompute/reindex; ngăn dùng summary/feature cũ làm nguồn chân lý |
| Nâng nhãn | Hạn chế quyền, invalidation cache, kiểm tra bản đã chia sẻ |
| Thu hồi quyền người dùng | Không trả chunk/snippet/cached result cho người mất quyền |
| Đổi purpose hoặc processor | Rà soát lại phạm vi tạo và chia sẻ bản dẫn xuất |
| Xóa theo yêu cầu/chính sách | Xác định bản dẫn xuất còn liên quan, việc phải xóa/hạn chế và chứng cứ |
| Hết thời hạn retention của output | Xóa hoặc xử lý output và bản sao theo chính sách riêng |
| Khôi phục từ backup | Áp lại trạng thái xóa/hạn chế và tính nhất quán mới nhất |
| Thay model/pipeline | Recompute/đánh giá lại chất lượng, nhãn và phạm vi output |

### Đồ thị xóa minh họa

```mermaid
flowchart TD
  A["Yêu cầu sửa/xóa tài sản nguồn"] --> B["Tra cứu lineage và mục đích liên quan"]
  B --> C["Xác định nghĩa vụ giữ, ngoại lệ, quyền"]
  C --> D["Tạo danh sách dẫn xuất chịu ảnh hưởng"]
  D --> E["OCR / transcript / summary"]
  D --> F["Chunk / embedding / index / cache"]
  D --> G["Report / feature / export"]
  D --> H["Processor / subprocessor / backup"]
  E --> I["Xóa / hạn chế / recompute theo policy"]
  F --> I
  G --> I
  H --> I
  I --> J["Kiểm chứng hiệu quả và ghi phạm vi hoàn tất"]
```

**Không xóa bừa các bản ghi có quan hệ nghiệp vụ còn hiệu lực** nếu hành động làm mất tính toàn vẹn giao dịch hoặc bằng chứng cần giữ. Cũng không giữ mọi bản dẫn xuất chỉ vì chúng “có thể hữu ích”. Cần người sở hữu dữ liệu và nhóm privacy/legal giải quyết xung đột giữa mục đích, các nghĩa vụ và khả năng kỹ thuật.

### Backup và dữ liệu đã huấn luyện

Backup có thể không hỗ trợ xóa chọn lọc từng record ngay; quy trình phải chỉ rõ thời gian giữ, quyền truy cập, cách xóa theo chu kỳ và bước xử lý khi restore.

Với model đã huấn luyện trên dữ liệu thuộc phạm vi cần xóa, không được mặc định **xóa tập training là đã loại bỏ mọi ảnh hưởng của dữ liệu khỏi model**. Cần đánh giá mô hình, đường dữ liệu, khả năng ghi nhớ/trích xuất, phương án retrain hoặc unlearning khi có thể và yêu cầu cụ thể. Không khẳng định có một cơ chế xóa hoàn hảo chung cho mọi model.

## 16. Log, bản sao, môi trường test và các processor

Đây là bốn nơi dữ liệu dẫn xuất thường bị thất lạc khỏi inventory:

### Log và trace

Pipeline có thể ghi raw input/output khi debug, ví dụ parser in toàn bộ PDF text, model client in prompt và response, hoặc job BI log một sample row. Những giá trị ấy có thể chứa định danh, secret hoặc thông tin tài chính.

Nên thiết kế **log theo schema được phép**: job ID, asset ID, transformation version, số lượng record, thời gian, trạng thái, mã lỗi và decision policy. Không ghi raw file, token hoặc full prompt/response chỉ để dễ tìm lỗi. Kiểm tra logging tại **nguồn trước khi gửi** tới collector, thay vì chỉ masking ở giao diện monitoring.

### Backup, snapshot và cache

Bản dẫn xuất có thể ở trong cache, object storage, snapshot, warehouse hoặc vùng backup khác nguồn chính. Mỗi kho có quyền, TTL, retention và khả năng phục hồi riêng. Đặc biệt cần tránh cache câu trả lời RAG/summary của người A bị phục vụ cho người B sau khi chỉ kiểm tra key theo câu hỏi.

### Test và dữ liệu tổng hợp

Ưu tiên **synthetic data** với schema và bất biến đúng để test ETL, OCR, mapping, model output và xóa. Nếu sao chép production rồi chỉ hash email, có thể vẫn giữ lịch sử giao dịch hiếm, vị trí, timestamp, quan hệ liên kết cho phép nhận dạng người.

Khi cần dùng dẫn xuất từ dữ liệu thật cho test, phải đánh giá purpose và mức rủi ro của dataset **sau biến đổi**, quyền đối với bảng mapping, thời gian giữ, log, backup và đối tượng vendor nhận.

### Processor, subprocessor và dịch vụ bên ngoài

Một vendor OCR hoặc AI nhận dữ liệu để tạo dẫn xuất có thể là **processor** trong một hoạt động cụ thể nếu xử lý thay mặt bên kiểm soát, tùy sự phân định thực tế và quy định áp dụng. Cần ghi rõ bên nhận, loại input/output, purpose, vùng xử lý, subprocessor, retention, quyền hỗ trợ, việc dùng cho mục đích riêng và cơ chế trả/xóa.

Việc vendor cung cấp chứng nhận bảo mật không chứng minh mọi luồng dữ liệu đều được phép hoặc không có log/training; cần đối chiếu hợp đồng, cấu hình và bằng chứng cho **chính activity đang xét**.

## 17. Kiểm thử tính đúng và bảo vệ cho derived data

Kiểm thử derived data không chỉ có một phép so sánh dữ liệu đầu vào/đầu ra. Phải kiểm tra **tính bảo mật, quyền riêng tư, độ chính xác, lineage và vòng đời**.

| Tình huống | Kỳ vọng |
| --- | --- |
| OCR file scan có số định danh | OCR text được nhận diện là dữ liệu liên quan; không tự gán `PUBLIC` |
| Mô hình tóm tắt ngắn nhưng nhắc tên và bệnh trạng | Bản tóm tắt vẫn được đánh giá nhạy cảm theo nội dung thực |
| JOIN mã người dùng với lịch sử giao dịch | Đánh giá rủi ro liên kết/tái định danh; gắn lineage nhiều nguồn |
| Báo cáo tổng hợp cho nhóm một người | Không tự công bố; review nguy cơ nhóm nhỏ và truy vấn chênh lệch |
| PDF che số giấy tờ bằng hình chữ nhật | Test redaction phát hiện lớp text/metadata còn nội dung |
| Người không phụ trách ticket tìm thấy chunk đúng từ vector search | Chunk không được gửi vào prompt hoặc trả làm snippet/citation |
| Người có quyền `read_masked` gọi API tải OCR/raw source | **DENY** do thiếu quyền hành động |
| Cùng vai trò nhưng khác tenant xem report chi tiết | **DENY** hoặc chỉ xem bản aggregate được duyệt |
| Source thiếu nhãn hoặc parser thất bại | `REVIEW_REQUIRED`, không tự công bố output |
| Log ETL chứa raw ID/token trong exception | Sanitizer/test phát hiện và ngăn nội dung ra monitoring |
| Nguồn đổi nhãn từ `INTERNAL` lên `RESTRICTED` | Chính sách, cache và điểm xuất của các dẫn xuất được xét lại |
| Nguồn được sửa nhưng dashboard còn kết quả cũ | Data quality/lineage phát hiện stale và cập nhật hoặc cảnh báo |
| Nguồn bị xóa nhưng OCR/search index vẫn truy xuất được | Test vòng đời phát hiện và xử lý những bản liên quan |
| Backup phục hồi dữ liệu đã bị hạn chế | Tái áp quyền và trạng thái xử lý sau restore |
| RAG cache chung giữa hai khách hàng | Không trả lời chéo do khác tenant/user scope |
| Dùng dataset dẫn xuất cho training ngoài purpose | **DENY/REVIEW** theo quyền và hoạt động đã duyệt |
| Processor mới nhận derived data khi chưa được rà soát | Không mở egress mới trước khi hoàn tất kiểm soát |
| Bản redaction đã kiểm chứng được phép chia sẻ | **ALLOW** đúng bản/version, người nhận và mục đích |

Kiểm thử cần cả **đường được phép** lẫn **đường phải từ chối**. Một hệ thống chặn toàn bộ báo cáo có thể giảm rò rỉ nhưng không đáp ứng mục đích nghiệp vụ; đích đến là **đúng người nhận, đúng output, đúng mục đích và đúng chính sách**.

### Chỉ số quan sát hữu ích

- Tỷ lệ derived assets có `source_asset_refs`, version, owner, purpose và nhãn.
- Tỷ lệ output đã được review trước khi cho chia sẻ rộng hơn nguồn.
- Tỷ lệ pipeline có contract tests về trường cho phép và phân tách tenant.
- Số đoạn OCR/summary/log bị phát hiện còn chứa dữ liệu nhạy cảm ngoài thiết kế.
- Thời gian cập nhật/invalidate các dẫn xuất sau khi nguồn đổi hoặc quyền bị thu hồi.
- Tỷ lệ yêu cầu xóa/sửa có xác nhận xử lý bản dẫn xuất và các ngoại lệ.
- Tỷ lệ search/RAG chunks có provenance và thực thi quyền.
- Tỷ lệ báo cáo/tập test có đánh giá khả năng tái định danh.

Các chỉ số giúp xác định lỗ hổng, không thay thế việc review nội dung hoặc chứng minh đáp ứng nghĩa vụ pháp lý.

## 18. Quy trình tạo và phê duyệt một derived asset

```text
1. Xác định activity và purpose được phê duyệt
2. Liệt kê nguồn, owner, nhãn, quyền, tenant và điều kiện sử dụng
3. Xác định các trường cần thiết, transform, model/job và đầu ra mong muốn
4. Phân tích khả năng tiết lộ/suy luận mới và điểm xuất dự kiến
5. Thiết kế lineage, phân loại tạm, quyền, log, cache, retention và xóa
6. Triển khai trong môi trường kiểm soát; kiểm thử bằng dữ liệu giả thích hợp
7. Rà soát đầu ra, nguy cơ tái định danh và yêu cầu hạ/nâng nhãn nếu có
8. Phê duyệt đúng version, người nhận, purpose và điều kiện kỹ thuật
9. Giám sát schema/source/model thay đổi; tái đánh giá phần chịu ảnh hưởng
10. Xử lý end-of-life, thu hồi quyền, sửa/xóa, backup và vendor copies
```

Một quyết định duyệt cần có **`approved_asset_id`, `output_version`, `purpose`, `allowed_recipients`, `conditions`, `reviewer` và `evidence_ref`** hoặc trường tương đương. Nếu output được tạo lại từ model/prompt mới, bản duyệt cũ không mặc nhiên áp cho output thay đổi nội dung.

## 19. Lỗi thiết kế thường gặp

1. **Coi mọi dẫn xuất là “đã làm sạch”:** OCR, tóm tắt, vector và điểm dự đoán có thể còn/sinh thông tin nhạy cảm.
2. **Hạ nhãn tự động sau phép biến đổi:** thay định dạng hoặc đếm số lượng chưa chứng minh ẩn danh.
3. **Lấy nhãn cao nhất làm quyết định duy nhất:** bỏ qua tenant, purpose, quyền theo hồ sơ, ràng buộc chéo nguồn và thông tin suy ra.
4. **Không ghi lineage:** không biết bản dẫn xuất cần cập nhật hoặc xóa khi nguồn thay đổi.
5. **Chỉ kiểm tra quyền tại màn hình:** API, cache, search snippet, download và provider call vẫn có thể lộ nội dung.
6. **Redaction không loại text layer/metadata:** bản chia sẻ khôi phục được thông tin đã che.
7. **Lạm dụng hashing:** identifier ít entropy hoặc bảng mapping tồn tại làm dữ liệu có thể tái định danh.
8. **Báo cáo tổng hợp nhóm nhỏ:** lọc và truy vấn chênh lệch làm lộ thông tin cá nhân.
9. **Không phân biệt output với source of truth:** summary/stale feature bị sử dụng làm dữ liệu giao dịch xác thực.
10. **Không có giới hạn mục đích:** derived dataset tạo cho hỗ trợ được tái sử dụng cho marketing hoặc AI training.
11. **Không quản lý bản trung gian:** file tạm, staging, log, queue, snapshot và test giữ bản dữ liệu khác nguồn.
12. **Đồng nhất xóa nguồn với xóa tất cả:** không kiểm chứng cache/index/vendor/backup/model liên quan.
13. **Giữ dẫn xuất vô thời hạn:** thiếu retention vì “đã tách khỏi nguồn” nhưng vẫn còn dữ liệu về cá nhân.
14. **Tin mọi output model có thể giải thích đầy đủ:** cần kiểm soát version, nguồn, tính không tất định và mức sai số.
15. **Đổi nhãn mà không đổi policy thực thi:** quyền cache, export, search và bộ dữ liệu downstream vẫn hoạt động theo metadata cũ.

## 20. Bài thực hành tổng hợp

Một công ty có cổng hỗ trợ khách hàng, ứng dụng bán hàng, hệ thống BI và trợ lý RAG. Đang tồn tại những nguồn và dẫn xuất sau:

- **A — `identity_scan.pdf`:** ảnh định danh được khách hàng gửi khi yêu cầu thay đổi hợp đồng.
- **B — `identity_ocr_text`:** văn bản OCR từ A, có tên và số giấy tờ.
- **C — `verification_flag`:** trạng thái đã xác minh được sinh sau khi nhân viên có quyền thực hiện đối chiếu.
- **D — `ticket_summary`:** tóm tắt AI tạo từ hội thoại và một phần attachment, có thể chứa tên cá nhân.
- **E — `rag_chunks` và `rag_embeddings`:** chỉ mục từ ticket, hiện chưa lưu metadata quyền/tenant.
- **F — `weekly_support_dashboard`:** số ticket theo tuần, có thể lọc theo mã khách hàng và trạng thái.
- **G — `analytics_feature_customer`:** feature kết hợp số giao dịch, số ticket và thông tin hành vi.
- **H — `etl_debug_log`:** log chứa sample row và raw OCR text khi pipeline lỗi.

Đội sản phẩm muốn chia sẻ **C** với đối tác để hoàn tất nghiệp vụ, cho nhân viên hỗ trợ dùng **D** và **E**, dùng **F** để báo cáo, và đưa **G** vào một model marketing mới. Họ cũng đề xuất xóa A sau khi xử lý xong nhưng chưa biết B/D/E/H còn tồn tại hay không.

### Nhiệm vụ

1. Ghi nguồn, phép biến đổi, mục đích và nhóm dữ liệu của B–H; phân biệt bản sao với dẫn xuất.
2. Đánh giá nhãn bảo vệ **tạm thời** và điều kiện cần để cân nhắc bản đầu ra ít nhạy cảm hơn.
3. Đề xuất field minimization cho việc chia sẻ C; quyền read/export riêng của D và E.
4. Nêu khả năng tái định danh của F/G và lý do không thể dùng G cho marketing chỉ vì nó đã là feature.
5. Thiết kế đồ thị sửa/xóa A và những dẫn xuất cần kiểm tra, gồm provider, log, index và backup.
6. Viết hai ca test dương, ít nhất bốn ca test âm, cùng bằng chứng phê duyệt.

### Gợi ý đáp án

| Tài sản | Nhận định về dẫn xuất | Kiểm soát ưu tiên |
| --- | --- | --- |
| **B — OCR** | Gần như giữ thông tin định danh nguồn, dễ tìm kiếm hơn | Nhãn và quyền tương xứng A; hạn chế processor, log, retention |
| **C — Trạng thái** | Đầu ra ít trường; vẫn có thể gắn với một người/ticket | Chỉ gửi mã yêu cầu và trạng thái khi mục đích/bên nhận được duyệt; kiểm tra nhãn output |
| **D — Summary** | Có thể chứa hoặc suy luận dữ liệu cá nhân từ ticket/attachment | Phân loại theo nội dung; quyền theo case/tenant; cache và source version |
| **E — Chunk/embedding** | Dữ liệu dẫn xuất từ nội dung nhạy cảm; thiếu metadata quyền là rủi ro | Gắn nguồn, tenant, nhãn, ACL và version; hạn chế retrieval đến khi hoàn thiện |
| **F — Dashboard** | Tổng hợp nhưng bộ lọc theo cá nhân có thể tái định danh | Giới hạn lọc, nhóm nhỏ và dữ liệu cần xuất; review trước chia sẻ |
| **G — Feature** | Kết hợp nhiều nguồn và có thể suy ra hành vi cá nhân | Activity/purpose riêng, rà quyền, nguy cơ profiling và điều kiện xử lý |
| **H — Debug log** | Bản dẫn xuất chép raw source, mở thêm kho lưu rủi ro | Ngừng log raw, bảo vệ/xử lý log đã tồn tại, retention và quyền riêng |

**Hai test dương:** nhân viên được phân công xem D đúng ticket sau khi có nhãn/quyền hợp lệ; đối tác được duyệt nhận C chỉ gồm mã yêu cầu và trạng thái tối thiểu. **Bốn test âm:** người khác tenant truy xuất E; người có quyền xem masked tải A hoặc B raw; pipeline ghi OCR text vào H; dùng G để train marketing khi chưa có đánh giá purpose; F trả số liệu nhóm một người ngoài phạm vi công bố.

Với yêu cầu xóa A, phải xác định **B, D, E, H**, cũng như cache, processor OCR/AI, backup và những bản đã xuất có liên quan. **C** có thể có mục đích/nghĩa vụ lưu độc lập và cần đánh giá riêng; không mặc định xóa hoặc giữ vĩnh viễn. Khi dữ liệu bị xóa hoặc sửa, lineage cho phép xử lý đúng bản ảnh hưởng và kiểm chứng kết quả.

## Ghi nhớ

**Derived data không tự động an toàn hơn dữ liệu nguồn.** Trích xuất, kết hợp, tổng hợp hoặc suy luận có thể giữ lại, tiết lộ hoặc tạo thêm thông tin nhạy cảm. Muốn kiểm soát đúng, mỗi dẫn xuất cần **nguồn gốc/lineage, mục đích, owner, nhãn được đánh giá, quyền theo hành động và người nhận, data minimization, retention, đường sửa/xóa và bằng chứng**. Chính sách phải đi xuyên suốt từ nguồn đến ETL/BI, OCR, summary, embedding, RAG, log, cache, backup, dữ liệu kiểm thử và processor, thay vì dừng ở file hoặc bảng ban đầu.
