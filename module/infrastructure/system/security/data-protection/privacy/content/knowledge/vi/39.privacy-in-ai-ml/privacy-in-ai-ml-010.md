# Đánh giá privacy trước khi triển khai AI

> **Chương:** Privacy trong Machine Learning và AI  
> **Bối cảnh mô-đun:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Vì sao phải đánh giá privacy trước khi triển khai AI?

Một mô hình AI có thể giúp phân loại yêu cầu hỗ trợ, gợi ý bài học hoặc tóm tắt tài liệu. Nhưng để tạo ra kết quả, hệ thống có thể xử lý dữ liệu từ nhiều nguồn: dữ liệu huấn luyện, dữ liệu tinh chỉnh, prompt của người dùng, lịch sử hội thoại, tài liệu RAG, embedding, log, dữ liệu đánh giá và phản hồi. Dữ liệu còn có thể đi qua API của nhà cung cấp mô hình, nền tảng giám sát hoặc dịch vụ lưu trữ bên ngoài.

Rủi ro privacy không chỉ phát sinh khi database bị đánh cắp. Dữ liệu cá nhân có thể bị ghi nhớ trong tham số mô hình; bị tái hiện qua câu trả lời; xuất hiện trong prompt log; được truy xuất nhầm từ kho RAG; lộ qua embedding hoặc dữ liệu đánh giá; hoặc được nhà cung cấp dùng lại ngoài mục đích dự kiến.

**Đánh giá privacy trước khi triển khai AI** là quy trình nhận diện và kiểm soát các rủi ro đối với quyền và lợi ích của cá nhân trước khi mô hình hoặc tính năng AI được phát hành. Việc đánh giá phải xem xét toàn bộ chuỗi xử lý — từ thu thập và chuẩn bị dữ liệu đến huấn luyện, suy luận, lưu giữ, chia sẻ, giám sát và kết thúc sử dụng — chứ không chỉ kiểm tra model card hay độ chính xác của mô hình.

Ví dụ, một doanh nghiệp muốn dùng mô hình ngôn ngữ để tóm tắt ticket hỗ trợ. Ticket có thể chứa email, địa chỉ, số đơn hàng, thông tin sức khỏe hoặc nội dung do khách hàng tự nhập. Nếu toàn bộ ticket được gửi đến một API mô hình mà không có giới hạn trường, chính sách retention rõ ràng hoặc cơ chế ngăn dùng dữ liệu cho mục đích khác, tính năng có thể tạo ra rủi ro lớn dù câu trả lời tóm tắt chính xác.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập bản đồ dữ liệu cá nhân trong các giai đoạn phát triển và vận hành AI/ML.
2. Xác định mục đích, cơ sở xử lý, tính cần thiết và tính tương xứng trước khi dùng dữ liệu cho AI.
3. Nhận diện các nguy cơ privacy đặc thù như memorization, membership inference, model inversion, data extraction và rò rỉ qua RAG.
4. Đánh giá ảnh hưởng của nhà cung cấp mô hình, embedding, logging, human review và dịch vụ phụ trợ.
5. Chọn biện pháp giảm thiểu và kiểm thử phù hợp trước release.
6. Thiết lập quyết định go/no-go, owner, bằng chứng, điều kiện giám sát và quy trình đánh giá lại.

## 2. Đừng bắt đầu từ mô hình; hãy bắt đầu từ mục đích và dữ liệu

Một mô hình có kiến trúc phức tạp không tự động tạo ra rủi ro cao hơn mọi mô hình khác. Rủi ro phụ thuộc vào **mục đích, loại dữ liệu, chủ thể, quy mô, cách huấn luyện, khả năng truy xuất, người nhận và hậu quả đầu ra**. Một mô hình nhỏ vẫn có thể lưu giữ dữ liệu nhạy cảm; một hệ thống dùng mô hình nền lớn nhưng chỉ xử lý dữ liệu tổng hợp, giới hạn đầu vào và không lưu prompt có thể có hồ sơ rủi ro khác.

### 2.1. Xác định mục đích cụ thể

| Mục đích mơ hồ | Mục đích có thể đánh giá |
| --- | --- |
| “Dùng AI để cải thiện trải nghiệm” | “Tóm tắt ticket hỗ trợ để nhân viên hiểu vấn đề nhanh hơn.” |
| “Cá nhân hóa người dùng” | “Đề xuất bài học tiếp theo dựa trên kết quả bài tập trong khóa học hiện tại.” |
| “Huấn luyện mô hình tốt hơn” | “Tinh chỉnh bộ phân loại yêu cầu theo nhóm chủ đề từ tập dữ liệu đã được phê duyệt và giảm định danh.” |
| “Phát hiện gian lận” | “Đánh dấu giao dịch có dấu hiệu bất thường để nhân viên kiểm tra, không tự động kết luận khách hàng gian lận.” |
| “Lưu prompt để cải tiến” | Phải chỉ rõ loại prompt, mục đích đo lường, trường cần lưu, người truy cập và thời hạn; nếu chưa làm rõ thì chưa đủ để biện minh việc lưu. |

Mỗi mục đích phải có giới hạn rõ. Dữ liệu được thu để cung cấp dịch vụ không tự động được dùng cho fine-tuning, đánh giá mô hình, marketing hay xây sản phẩm khác. Những mục đích này cần được đánh giá riêng về cơ sở xử lý, thông báo, lựa chọn và tính cần thiết.

### 2.2. Phân biệt các hoạt động xử lý AI

| Hoạt động | Dữ liệu có thể xử lý | Câu hỏi privacy |
| --- | --- | --- |
| **Huấn luyện (training)** | Tập dữ liệu lớn, nhãn, ảnh, văn bản, log | Nguồn và mục đích có phù hợp? Có dữ liệu nhạy cảm, trẻ em hoặc người thứ ba không? |
| **Tinh chỉnh (fine-tuning)** | Ví dụ chuyên ngành, hội thoại, tài liệu và nhãn | Dữ liệu có thực sự cần để thay đổi hành vi mô hình? Có nguy cơ ghi nhớ không? |
| **Đánh giá (evaluation)** | Prompt, câu trả lời chuẩn, hồ sơ test, dữ liệu người dùng giả lập | Bộ test có vô tình chứa dữ liệu thật? Có tái sử dụng output chứa PII không? |
| **Suy luận (inference)** | Prompt, tệp đính kèm, lịch sử hội thoại, context | Dữ liệu nào được gửi đến model, lưu ở đâu và ai có thể xem? |
| **RAG / truy xuất** | Tài liệu, chunk, embedding, metadata, quyền truy cập | Người dùng có thể truy xuất tài liệu không thuộc quyền của họ không? |
| **Logging và observability** | Prompt/response, token, trace, lỗi, ID phiên | Có cần nội dung thô hay chỉ cần metadata và mã lỗi? |
| **Human review** | Prompt, output, hồ sơ liên quan | Ai xem được, có cần xem dữ liệu định danh không, có lưu bản sao không? |
| **Fine-grained feedback** | Đánh giá của người dùng, nhãn, sửa câu trả lời | Feedback có chứa dữ liệu nhạy cảm hoặc thông tin bên thứ ba không? |
| **Lưu trữ và xóa** | Dữ liệu gốc, phiên bản mô hình, adapter, vector, backup | Khi dữ liệu phải xóa, những bản sao/phái sinh nào cần xử lý? |

Một sản phẩm có thể dùng nhiều mô hình và dịch vụ trong cùng một phiên. Cần lập bản đồ cả luồng đồng bộ lẫn bất đồng bộ, kể cả queue, job tái xử lý, cache và công cụ giám sát.

## 3. Lập bản đồ dữ liệu và ranh giới tin cậy của hệ thống AI

### 3.1. Các lớp dữ liệu

| Lớp | Ví dụ | Nguy cơ privacy cần đánh giá |
| --- | --- | --- |
| **Dữ liệu nguồn** | Ticket, tài liệu, ảnh, bản ghi âm, hồ sơ khách hàng | Thu thập quá mức, thiếu cơ sở xử lý, dữ liệu không chính xác hoặc có người thứ ba. |
| **Dữ liệu đã làm sạch/biến đổi** | Văn bản chuẩn hóa, OCR, dữ liệu gắn nhãn | Làm sạch có thể bỏ sót định danh; nhãn mới có thể tạo suy luận nhạy cảm. |
| **Dữ liệu huấn luyện/đánh giá** | Dataset, split train/validation/test, synthetic data | Rò rỉ giữa các tập, ghi nhớ, tái sử dụng ngoài mục đích, dữ liệu test thật. |
| **Tham số mô hình** | Weights, adapters, checkpoints | Có thể chứa dấu vết ghi nhớ dữ liệu; khó xóa chọn lọc hoặc chứng minh không còn ảnh hưởng. |
| **Embedding/vector** | Vector biểu diễn tài liệu hoặc câu hỏi | Có thể liên kết với nội dung nguồn hoặc cho phép suy luận; không mặc định là dữ liệu ẩn danh. |
| **Prompt và context** | Câu hỏi, hội thoại, tài liệu truy xuất, system context | Có thể chứa PII/secret và bị lưu trong log, telemetry hoặc nhà cung cấp. |
| **Output** | Tóm tắt, dự đoán, nhãn, đề xuất | Có thể tiết lộ dữ liệu đầu vào, tạo dữ liệu suy luận hoặc gán nhầm thông tin cho người. |
| **Log và feedback** | Trace ID, token usage, câu trả lời bị đánh giá | Có nguy cơ tạo kho lưu nội dung cá nhân ngoài mục đích chính. |
| **Backup và bản sao** | Snapshot, model registry, export, object storage | Dữ liệu vẫn tồn tại sau xóa ở nguồn hoặc được khôi phục ngoài ý muốn. |

### 3.2. Sơ đồ luồng dữ liệu mẫu

```mermaid
flowchart TD
    A[Người dùng / hệ thống nghiệp vụ] --> B[Ứng dụng AI]
    B --> C[Kiểm tra mục đích và quyền]
    C --> D[Giảm dữ liệu / loại trường không cần]
    D --> E[Model API hoặc mô hình nội bộ]
    E --> F[Output validation]
    F --> G[Người dùng / nhân viên được phép]
    D --> H[RAG / Vector store]
    H --> E
    B --> I[Prompt / telemetry logging]
    I --> J[Kho log có retention]
    K[Dataset được duyệt] --> L[Training / fine-tuning]
    L --> M[Model registry / version]
    M --> E
    N[Privacy / security monitoring] -.-> C
    N -.-> D
    N -.-> J
```

Mỗi mũi tên cần có chủ sở hữu, mục đích, loại dữ liệu, bên nhận, vị trí lưu, retention và điều kiện truy cập. Sơ đồ phải thể hiện được **dữ liệu nào rời khỏi tổ chức**, dữ liệu nào nằm trong mô hình, và dịch vụ nào có thể giữ log hoặc bản sao.

### 3.3. Những câu hỏi bắt buộc về dữ liệu

- Nguồn dữ liệu có rõ ràng, được phép dùng cho mục đích AI cụ thể và có thể chứng minh không?
- Có chứa dữ liệu cá nhân, dữ liệu nhạy cảm, trẻ em, bí mật nghề nghiệp hoặc dữ liệu người thứ ba không?
- Có dữ liệu thu thập từ nguồn công khai nhưng ngữ cảnh sử dụng hoặc kỳ vọng của chủ thể không cho phép xử lý tùy ý không?
- Có trường nào không cần cho mục đích, có thể bỏ, tổng hợp, giả danh hoặc xử lý cục bộ không?
- Dữ liệu có chính xác, cập nhật, có chất lượng và không chứa các nhãn sai gây tác động đến cá nhân không?
- Có thể tìm nguồn gốc và xác định dataset/version đã dùng cho một model checkpoint không?
- Khi dữ liệu được sửa, rút lại lựa chọn hoặc yêu cầu xóa, có biết những mô hình, embedding, log và bản sao nào bị ảnh hưởng không?

**Dữ liệu có sẵn trên Internet không đồng nghĩa được tự do thu thập, huấn luyện hoặc tái sử dụng.** Cần xem nguồn, quyền, điều kiện sử dụng, loại dữ liệu, mục đích, kỳ vọng và quy định áp dụng.

## 4. Xác định cơ sở xử lý, minh bạch và tính cần thiết

AI không tạo ra một ngoại lệ chung cho các nguyên tắc bảo vệ dữ liệu. Trước khi triển khai phải xác định cơ sở xử lý phù hợp theo pháp luật áp dụng, mục đích cụ thể, đối tượng dữ liệu và các điều kiện bổ sung nếu xử lý dữ liệu nhạy cảm hoặc dữ liệu trẻ em.

### 4.1. Không đồng nhất các khái niệm

| Câu hỏi | Nội dung cần trả lời |
| --- | --- |
| **Có được phép xử lý không?** | Cơ sở xử lý và điều kiện pháp lý nào áp dụng cho từng mục đích? |
| **Có cần dữ liệu này không?** | Tính năng có đạt mục tiêu hợp lý bằng dữ liệu ít hơn hoặc không định danh không? |
| **Dùng cho AI có phù hợp không?** | Mục đích AI có tương thích với mục đích ban đầu, thông báo và lựa chọn không? |
| **Có tương xứng không?** | Lợi ích và mức can thiệp đến quyền, kỳ vọng và rủi ro cho con người được cân nhắc ra sao? |
| **Người dùng biết gì?** | Họ được thông báo về AI, loại dữ liệu, bên nhận, mục đích, retention và quyền lựa chọn như thế nào? |

Sự đồng ý, khi là cơ sở phù hợp, phải gắn với mục đích và đáp ứng điều kiện áp dụng. Không nên dùng một nút “đồng ý sử dụng AI” bao trùm huấn luyện, quảng cáo, phân tích và chia sẻ nếu các mục đích này khác nhau.

### 4.2. Kiểm tra tương thích mục đích

Ví dụ, người dùng tải biên nhận lên để được hoàn tiền. Việc dùng ảnh để trích xuất mã đơn và tổng tiền có thể liên quan trực tiếp đến yêu cầu đó. Nhưng dùng cùng ảnh để huấn luyện mô hình nhận dạng tài liệu tổng quát là hoạt động khác, cần đánh giá riêng về cơ sở, tính cần thiết, thông báo, retention và cách giảm dữ liệu.

Trước khi tái sử dụng, xem xét:

- Mối liên hệ giữa mục đích ban đầu và mục đích AI mới.
- Ngữ cảnh thu thập, kỳ vọng hợp lý của chủ thể.
- Loại dữ liệu, đặc biệt dữ liệu nhạy cảm và trẻ em.
- Hậu quả nếu dữ liệu bị sử dụng hoặc suy luận sai.
- Biện pháp bảo vệ như giả danh, tổng hợp, giới hạn truy cập và xóa.
- Cơ sở pháp lý và yêu cầu thông báo/đồng ý cụ thể.

### 4.3. Kiểm tra tính cần thiết ở cấp trường dữ liệu

| Nhu cầu AI | Dữ liệu có thể cần | Dữ liệu cần nghi vấn hoặc loại bỏ |
| --- | --- | --- |
| Phân loại chủ đề ticket | Nội dung vấn đề đã được giảm định danh, nhóm chủ đề | Địa chỉ nhà, thông tin thẻ, mật khẩu, token phiên |
| Gợi ý bài học | Kết quả bài tập trong khóa hiện tại | Vị trí GPS, danh bạ, lịch sử duyệt ngoài khóa |
| Tóm tắt hợp đồng | Điều khoản liên quan và metadata cần thiết | Hồ sơ nhân viên không liên quan, tài liệu khách hàng khác |
| Phát hiện giao dịch bất thường | Tín hiệu giao dịch phù hợp và có cơ sở | Toàn bộ lịch sử cá nhân không liên quan mục đích |
| Hỗ trợ truy vấn tài liệu nội bộ bằng RAG | Nội dung tài liệu người dùng có quyền truy cập | Tài liệu khác tenant, tài liệu hết quyền, dữ liệu nhạy cảm ngoài nhiệm vụ |

Không phải lúc nào cũng cần bỏ định danh hoàn toàn; có trường hợp nghiệp vụ cần xác định hồ sơ cụ thể. Khi đó phải chứng minh vì sao cần, giới hạn ai thấy, thời gian sử dụng và liệu mô hình cần nhận định danh hay chỉ ứng dụng bao ngoài cần giữ mối liên kết.

## 5. Các nguy cơ privacy đặc thù của AI/ML

### 5.1. Memorization và tái hiện dữ liệu huấn luyện

Mô hình có thể ghi nhớ một số ví dụ trong dữ liệu huấn luyện, đặc biệt khi dữ liệu lặp, hiếm, có cấu trúc dễ nhớ hoặc được huấn luyện nhiều lần. Prompt được thiết kế có chủ đích, truy vấn lặp hoặc kỹ thuật khai thác có thể khiến mô hình tái hiện nội dung như email, đoạn văn bản riêng tư hoặc thông tin nhận diện.

**Rủi ro:** một người dùng có thể nhận được dữ liệu của người khác dù không có quyền truy cập dataset nguồn.

**Đánh giá:** dùng bộ prompt kiểm thử giả lập các trường định danh; tìm kiếm chuỗi sentinel trong output; kiểm tra ví dụ hiếm có thể ghi nhớ; xem xét việc mô hình trả lại đoạn training data dài hoặc nguyên văn. Cần báo cáo xác suất, điều kiện tái hiện và giới hạn, không chỉ kết luận tuyệt đối “model không memorise”.

### 5.2. Membership inference

Membership inference là dạng tấn công nhằm suy đoán một bản ghi cụ thể có nằm trong tập huấn luyện hay không. Ngay cả khi mô hình không trả nguyên dữ liệu, việc xác nhận một người có trong tập dữ liệu bệnh nhân, nhân viên hoặc người dùng dịch vụ cũng có thể tiết lộ thông tin riêng tư.

**Đánh giá:** thử nghiệm với dữ liệu kiểm thử được thiết kế phù hợp, so sánh hành vi model đối với bản ghi member/non-member; xem độ tự tin, chênh lệch output và điều kiện tấn công. Không nên đưa dữ liệu thật nhạy cảm vào dịch vụ bên ngoài chỉ để thử membership inference.

### 5.3. Model inversion và suy luận thuộc tính

Model inversion hoặc các kỹ thuật suy luận có thể khai thác output để suy ra đặc điểm của dữ liệu đầu vào/huấn luyện. Một mô hình dự đoán sức khỏe, thu nhập hoặc thuộc tính riêng tư có thể tạo ra thông tin mới về cá nhân, kể cả khi thuộc tính đó chưa được nhập trực tiếp.

**Đánh giá:** xác định thuộc tính nào mô hình có thể suy ra; mức tin cậy và sai số; ai có quyền xem; dự đoán có thể ảnh hưởng quyết định nào; có thực sự cần hiển thị ở mức cá nhân không.

### 5.4. Data extraction và prompt abuse

Người dùng hoặc đối tượng tấn công có thể dùng prompt, prompt injection hoặc truy vấn lặp để yêu cầu hệ thống tiết lộ system prompt, nội dung context, dữ liệu từ tài liệu khác hoặc thông tin đã được mô hình nhìn thấy.

Đây vừa là vấn đề security vừa là privacy. Cần đánh giá việc mô hình có thể trả lại dữ liệu từ người dùng khác, secret, tài liệu nội bộ hoặc context không thuộc quyền của người đang hỏi.

### 5.5. Rò rỉ qua RAG, vector store và embedding

RAG thường truy xuất tài liệu rồi đưa đoạn liên quan vào context của mô hình. Rủi ro gồm:

- Truy xuất chéo tenant hoặc chéo người dùng do metadata filter sai.
- Tài liệu thay đổi quyền nhưng vector index chưa được cập nhật.
- Nội dung nhạy cảm xuất hiện trong chunk, cache, query log hoặc tracing.
- Embedding được chia sẻ rộng hơn quyền truy cập tài liệu gốc.
- Prompt injection trong tài liệu khiến mô hình yêu cầu hoặc tiết lộ thông tin ngoài phạm vi.
- Kết quả tổng hợp tiết lộ danh tính khi truy vấn nhóm nhỏ hoặc lọc quá chi tiết.

**Embedding không mặc định là ẩn danh.** Nó là biểu diễn có thể mang thông tin về nội dung nguồn; phải bảo vệ theo rủi ro, kiểm tra khả năng suy luận/liên kết và giới hạn người truy cập.

### 5.6. Rủi ro qua bên thứ ba và hệ sinh thái

Prompt hoặc tệp có thể được chuyển đến nhà cung cấp mô hình, dịch vụ OCR, vector database, content filter, observability, moderation hoặc human review. Mỗi nhà cung cấp có thể có chính sách lưu, xóa, dùng dữ liệu, khu vực xử lý và nhà thầu phụ khác nhau.

Không được suy từ “API trả về thành công” rằng dữ liệu không bị lưu hoặc không được dùng tiếp. Cần kiểm tra hợp đồng, cấu hình, tài liệu kỹ thuật, quyền opt-out/zero-retention nếu có, phạm vi hỗ trợ xóa, log và bằng chứng nhà cung cấp phù hợp.

## 6. Đánh giá dữ liệu huấn luyện và tinh chỉnh

Huấn luyện thường tạo ra tác động lâu dài hơn một lần suy luận vì dữ liệu có thể ảnh hưởng đến tham số mô hình. Việc xóa bản ghi ở database nguồn không tự động loại bỏ ảnh hưởng của nó khỏi checkpoint đã huấn luyện.

### 6.1. Dataset intake review

Trước khi đưa dữ liệu vào pipeline, hãy lập hồ sơ:

| Thành phần | Câu hỏi |
| --- | --- |
| Nguồn | Dữ liệu đến từ người dùng, đối tác, nội bộ, dữ liệu công khai hay nhà cung cấp? |
| Quyền sử dụng | Có điều kiện hoặc giới hạn nào về thu thập, huấn luyện, tái sử dụng, chuyển giao? |
| Mục đích | Tập dữ liệu phục vụ task nào, có tương thích mục đích ban đầu không? |
| Chủ thể | Có trẻ em, bệnh nhân, nhân viên hoặc người dễ bị tổn thương không? |
| Loại dữ liệu | Có PII, dữ liệu nhạy cảm, secret, nội dung bên thứ ba hoặc tài liệu mật không? |
| Chất lượng | Có chính xác, cập nhật, trùng lặp, lỗi nhãn, dữ liệu bịa hoặc poisoned data không? |
| Giảm dữ liệu | Có thể lọc trường, giả danh, tổng hợp hoặc lấy mẫu không? |
| Phạm vi | Dùng toàn bộ hay chỉ một phần, một giai đoạn hoặc nhóm mục tiêu? |
| Retention | Giữ source, transformed data, split và artifact bao lâu? |
| Quyền chủ thể | Có khả năng truy xuất, sửa, hạn chế, xóa và đánh giá tác động sau khi huấn luyện không? |

### 6.2. Dữ liệu công khai không đồng nghĩa dữ liệu không có quyền riêng tư

Một bài đăng công khai, hồ sơ công việc hoặc nội dung trên website vẫn có thể chứa dữ liệu cá nhân. Việc truy cập công khai không loại bỏ yêu cầu xem xét mục đích, cơ sở xử lý, tính cần thiết, kỳ vọng, quyền tác giả/quyền khác và quy định áp dụng. Thu thập quy mô lớn để huấn luyện mô hình có thể tạo ra rủi ro khác đáng kể so với việc một người đọc một trang.

### 6.3. Giảm dữ liệu trước khi training

- Lọc PII và secret bằng kết hợp regex, NER, quy tắc theo domain và review mẫu; không dựa vào một detector duy nhất.
- Loại bỏ bản ghi trùng, dữ liệu không liên quan, trường tự do không cần thiết và file ngoài phạm vi.
- Giảm chi tiết hoặc pseudonymize khi mục đích không cần định danh trực tiếp.
- Tách bảng ánh xạ và khóa; quản lý quyền truy cập độc lập.
- Hạn chế số ví dụ lặp có thể làm mô hình ghi nhớ.
- Dùng dữ liệu tổng hợp hoặc dữ liệu đã được cấp phép phù hợp khi có thể; vẫn đánh giá nguy cơ rò rỉ hoặc sao chép từ dữ liệu nguồn.
- Giữ lineage để biết một checkpoint đã dùng dataset, revision và pipeline nào.

### 6.4. Pseudonymization không phải xóa định danh hoàn toàn

Thay tên thành mã như `USER-1042` giúp giảm lộ định danh trực tiếp nhưng có thể liên kết lại qua bảng mapping hoặc dữ liệu phụ trợ. Nếu mô hình được huấn luyện trên nhiều trường hiếm, nội dung nguyên văn hoặc chuỗi sự kiện riêng biệt, khả năng tái nhận diện vẫn tồn tại. Vì vậy cần bảo vệ dữ liệu giả danh tương ứng với rủi ro và không gọi là anonymous chỉ vì đã thay tên.

### 6.5. Khi cân nhắc Differential Privacy

Differential Privacy (DP) là một kỹ thuật cung cấp bảo đảm toán học về ảnh hưởng của một cá nhân lên kết quả của một cơ chế tính toán, thông qua tham số như `epsilon` và `delta` trong thiết kế phù hợp. DP có thể hữu ích trong thống kê tổng hợp và một số quy trình huấn luyện, nhưng:

- Không tự sửa cơ sở xử lý hoặc giải quyết mục đích không phù hợp.
- Không xóa dữ liệu nguồn hoặc bản sao đã chia sẻ.
- Bảo đảm phụ thuộc cách triển khai, đơn vị riêng tư, composition qua nhiều lần chạy và quản lý ngân sách.
- Mức riêng tư mạnh hơn có thể làm giảm utility; phải đánh giá tác động và mức bảo đảm thực tế.
- Không nên tuyên bố “dùng DP nên toàn bộ sản phẩm ẩn danh” nếu các thành phần khác vẫn xử lý dữ liệu cá nhân.

DP là một công cụ trong bộ biện pháp, không phải thay thế cho quản trị dữ liệu và kiểm soát vòng đời.

## 7. Đánh giá prompt, inference và dữ liệu đầu vào thời gian thực

Một mô hình không cần được huấn luyện trên dữ liệu người dùng vẫn có thể xử lý dữ liệu cá nhân trong mỗi lần gọi inference. Đây là một hoạt động xử lý riêng, cần mục đích và kiểm soát rõ.

### 7.1. Prompt có thể chứa nhiều loại dữ liệu hơn dự kiến

Người dùng có thể dán toàn bộ email, hợp đồng, bệnh án, danh sách nhân viên hoặc dữ liệu khách hàng khác vào một ô chat. Ứng dụng cũng có thể tự bổ sung lịch sử, profile, system context hoặc kết quả truy xuất mà người dùng không nhìn thấy.

Đánh giá cần xác định:

- Những trường nào được đưa vào prompt bởi frontend, backend và agent/tool?
- Có gửi định danh trực tiếp nếu chỉ cần nội dung đã giảm định danh?
- Lịch sử hội thoại có được nối tự động qua phiên không?
- Prompt/response được giữ ở client, server, nhà cung cấp, tracing hay support console?
- Có dùng prompt để cải tiến hoặc huấn luyện mô hình theo mặc định không?
- Có giới hạn kích thước, tệp, loại dữ liệu và quyền gửi của từng vai trò không?

### 7.2. Thiết kế giảm thiểu đầu vào

| Phương án | Mô tả | Khi phù hợp |
| --- | --- | --- |
| **Field allowlist** | Chỉ đưa các trường cần cho task vào prompt | Form có schema rõ, xử lý hồ sơ |
| **Redaction/tokenization** | Loại hoặc thay định danh bằng token tham chiếu | Tóm tắt ticket hoặc phân loại chủ đề |
| **On-device processing** | Xử lý nội dung tại thiết bị khi khả thi | Tác vụ cần phản hồi nhanh, không cần chia sẻ dữ liệu thô |
| **Scoped retrieval** | RAG chỉ lấy tài liệu thuộc quyền và nhiệm vụ hiện tại | Trợ lý tra cứu nội bộ |
| **Context minimization** | Giới hạn số lượt lịch sử, chunk, trường và thời gian | Chatbot nhiều lượt |
| **User confirmation** | Cho người dùng xem nội dung/tệp và xác nhận trước khi gửi | Tài liệu nhạy cảm hoặc chuyển cho vendor |

Không dùng redaction sơ sài làm bảo đảm tuyệt đối. Email có thể xuất hiện trong câu văn, ảnh, OCR, mã hóa khác hoặc tên file. Cần kiểm tra theo loại dữ liệu và bổ sung biện pháp xử lý ngoại lệ.

### 7.3. Logging prompt/response

Log toàn bộ prompt và output để gỡ lỗi là lựa chọn rủi ro cao. Hãy hỏi:

- Có cần nội dung hay chỉ cần mã lỗi, thời gian, độ trễ, số token và phiên bản model?
- Có thể lưu prompt đã làm sạch hoặc mẫu tổng hợp không?
- Ai được xem? Có vendor nào nhận log? Log có bị dùng cho huấn luyện không?
- Có retention ngắn, cơ chế xóa/hạn chế và kiểm soát export không?
- Nếu cần xem một case thật, có quy trình truy cập có lý do và audit không?

**Không log API key, access token, mật khẩu, dữ liệu thanh toán hoặc hồ sơ sức khỏe thô.** Nếu phát hiện secret trong log, xử lý như một vấn đề an ninh và đánh giá phạm vi tiếp xúc.

## 8. Đánh giá RAG, embedding và kiểm soát truy cập

RAG có thể giảm nhu cầu huấn luyện lại trên tài liệu riêng, nhưng không tự động giải quyết privacy. Tài liệu được truy xuất vẫn là dữ liệu cá nhân; vector store và cache cũng cần được quản lý như các kho dữ liệu.

### 8.1. Kiểm soát cần có

1. **Document-level authorization:** kiểm tra quyền trước khi truy xuất; không chỉ lọc sau khi model đã nhận context.
2. **Tenant isolation:** metadata filter và index tách biệt; kiểm thử truy vấn chéo tenant.
3. **Purpose-aware retrieval:** chỉ lấy tài liệu cần cho nhiệm vụ, không lấy toàn bộ hồ sơ vì thuận tiện.
4. **Access revocation:** khi người dùng mất quyền, cập nhật index/cache và chặn truy xuất ngay theo chính sách.
5. **Retention/deletion:** biết vector được tạo từ tài liệu nào, ở index nào và có bản sao nào.
6. **Prompt injection controls:** coi tài liệu truy xuất là nội dung không đáng tin, không cho nó ghi đè policy hoặc yêu cầu model tiết lộ dữ liệu khác.
7. **Output controls:** hạn chế câu trả lời tiết lộ nội dung của người khác hoặc vượt quá quyền người đang hỏi.

### 8.2. Truy xuất chéo người dùng

Ví dụ một trợ lý nội bộ cho phép nhân viên hỏi về hợp đồng. Nếu vector query không áp dụng quyền theo nhóm và tenant, nhân viên A có thể truy vấn được tài liệu chỉ dành cho nhóm pháp lý. Ngay cả khi output không hiện tên file, đoạn trích vẫn có thể chứa giá trị hợp đồng, thông tin cá nhân hoặc bí mật thương mại.

Test phải tạo ít nhất hai người dùng giả có quyền khác nhau, index tài liệu riêng và kiểm tra câu hỏi trực tiếp, truy vấn gần nghĩa, prompt injection và câu hỏi nhiều bước. Kết quả mong đợi là **người dùng không thể lấy nội dung ngoài quyền**, kể cả khi model được yêu cầu bỏ qua quy tắc.

### 8.3. Xóa và cập nhật tài liệu RAG

Khi tài liệu được sửa hoặc xóa, phải đánh giá nguồn, chunk, embedding, index, cache, kết quả truy xuất được lưu, prompt log và backup. Xóa file nguồn nhưng giữ vector có thể vẫn để lại dấu vết hoặc cho phép truy xuất thông tin. Nên có lineage giữa document ID, version, chunk ID, embedding version và index build để xử lý yêu cầu đúng phạm vi.

## 9. Nhà cung cấp mô hình và các dịch vụ phụ trợ

Gọi mô hình qua API là một hình thức chia sẻ dữ liệu. Trước khi tích hợp cần đánh giá nhà cung cấp theo luồng dữ liệu và vai trò thực tế, không chỉ theo nhãn “enterprise” hay “private”.

### 9.1. Câu hỏi thẩm định vendor

| Chủ đề | Câu hỏi cần xác minh |
| --- | --- |
| Vai trò | Nhà cung cấp xử lý theo chỉ dẫn hay dùng dữ liệu cho mục đích riêng? Vai trò pháp lý nào áp dụng? |
| Huấn luyện | Prompt/response có được dùng để huấn luyện, cải thiện hoặc review thủ công không? Cấu hình nào áp dụng? |
| Retention | Request, response, abuse monitoring và log được giữ bao lâu? Có ngoại lệ không? |
| Xóa | Có xóa được dữ liệu theo request không? Có backup, cache hoặc log không? |
| Chuyển giao | Dữ liệu được xử lý ở quốc gia/vùng nào? Có subprocessors nào? |
| Bảo mật | Cơ chế xác thực, mã hóa, phân quyền, audit, incident response thế nào? |
| Human review | Nhân viên vendor có thể xem nội dung không, trong điều kiện nào, và cách hạn chế? |
| Model/version | Model có thể đổi hành vi, phiên bản hoặc endpoint mà không báo trước không? |
| Output/ownership | Dữ liệu đầu vào và output được xử lý theo điều khoản nào? Có dùng output để huấn luyện không? |
| Hỗ trợ quyền | Vendor có hỗ trợ tìm, sửa, xóa, hạn chế hoặc export dữ liệu theo yêu cầu hợp lệ không? |
| Sự cố | Mốc thời gian, đầu mối và thông tin vendor phải cung cấp khi có vi phạm là gì? |

### 9.2. Chứng cứ hợp đồng không thay thế test kỹ thuật

Hợp đồng có thể quy định vendor không dùng prompt để huấn luyện, nhưng ứng dụng nội bộ vẫn có thể gửi dữ liệu ngoài mục đích hoặc ghi prompt vào APM. Ngược lại, network test thấy request chỉ gửi một phần dữ liệu không chứng minh retention ở backend vendor. Cần kết hợp:

- Hợp đồng/DPA và phụ lục xử lý.
- Cấu hình tenant, endpoint và chế độ retention.
- Tài liệu kỹ thuật và thông tin subprocessors.
- Kết quả test payload, logging, xóa và kiểm soát truy cập.
- Xác nhận hoặc báo cáo assurance của nhà cung cấp, có phạm vi và ngày hiệu lực.

### 9.3. Failover và dịch vụ phụ trợ

Nếu nhà cung cấp chính không khả dụng, không tự động chuyển prompt sang một API khác chưa được đánh giá. Cần có allowlist đích, credential riêng, giới hạn dữ liệu, kill switch và quy trình xử lý khi thiếu lựa chọn hoặc trạng thái vendor không rõ.

## 10. Đánh giá đầu ra AI và quyền của cá nhân

AI có thể tạo ra dữ liệu cá nhân mới dưới dạng dự đoán, phân loại hoặc tóm tắt. Output sai có thể gây hại ngay cả khi dữ liệu đầu vào được xử lý an toàn.

### 10.1. Những rủi ro đầu ra

- **Tiết lộ:** Mô hình trả về thông tin của người khác hoặc trích đoạn tài liệu không thuộc quyền.
- **Hallucination gắn danh tính:** Tạo ra cáo buộc, tình trạng sức khỏe hoặc sự kiện sai về một người cụ thể.
- **Profiling:** Suy luận thuộc tính nhạy cảm hoặc đánh giá con người ngoài mục đích.
- **Tác động quyết định:** Dùng score/label để từ chối dịch vụ, phân loại nhân viên hoặc đưa ra quyết định quan trọng.
- **Thiếu minh bạch:** Người dùng không biết output là dự đoán, nguồn nào được dùng hoặc cách yêu cầu xem xét.
- **Không thể sửa:** Dữ liệu sai đã lan sang cache, CRM, vector store, báo cáo và mô hình khác.

### 10.2. Human review không tự giải quyết mọi rủi ro

Có người duyệt có thể giảm rủi ro quyết định tự động, nhưng người duyệt có thể dựa quá mức vào AI, không có đủ thông tin hoặc tiếp tục chia sẻ output sai. Cần xác định:

- Người xem có đủ năng lực và quyền truy cập phù hợp không?
- Họ thấy nguồn, độ tin cậy và giới hạn của mô hình không?
- Có thể sửa hoặc bác bỏ output dễ dàng không?
- Có ghi nhận quyết định ở mức cần thiết mà không lưu thêm dữ liệu thừa không?
- Người bị ảnh hưởng có kênh giải thích, khiếu nại hoặc xem xét lại theo quy định áp dụng không?

### 10.3. Giới hạn tự động hóa theo tác động

Đối với quyết định có ảnh hưởng đáng kể đến quyền/lợi ích — ví dụ tuyển dụng, tín dụng, y tế hoặc tiếp cận dịch vụ — cần đánh giá chuyên sâu về cơ sở pháp lý, độ chính xác, thiên lệch, khả năng giải thích, con người tham gia và quyền của chủ thể. Không nên phát hành chỉ dựa trên metric accuracy trung bình. Một mô hình có thể chính xác tổng thể nhưng sai nghiêm trọng ở nhóm nhỏ.

## 11. Đánh giá rủi ro và thực hiện DPIA/PIA cho AI

AI có thể làm tăng quy mô, tốc độ, khả năng suy luận và tái sử dụng dữ liệu. Khi hoạt động xử lý có khả năng tạo rủi ro cao theo quy định áp dụng, cần xem xét thực hiện DPIA/PIA hoặc quy trình đánh giá tương ứng trước khi triển khai.

### 11.1. Những dấu hiệu cần đánh giá chuyên sâu

- Xử lý quy mô lớn dữ liệu nhạy cảm, sinh trắc, sức khỏe hoặc dữ liệu trẻ em.
- Thu thập/hợp nhất dữ liệu từ nhiều nguồn, theo dõi liên tục hoặc lập hồ sơ chi tiết.
- Dùng AI để đánh giá, xếp hạng, dự đoán hoặc đưa ra quyết định ảnh hưởng đáng kể.
- Dùng dữ liệu cá nhân cho mục đích huấn luyện/tinh chỉnh mới.
- Chia sẻ prompt, tài liệu hoặc dữ liệu đầu vào cho nhiều nhà cung cấp.
- Khả năng ghi nhớ, trích xuất hoặc tái nhận diện dữ liệu trong mô hình/embedding.
- Không thể thực hiện hiệu quả quyền truy cập, sửa hoặc xóa đối với dữ liệu phái sinh.
- Rủi ro lớn từ prompt injection, truy xuất chéo quyền hoặc output tiết lộ thông tin.

### 11.2. Cấu trúc câu hỏi DPIA/PIA AI

| Nhóm | Câu hỏi |
| --- | --- |
| Mục đích và cơ sở | AI giải quyết nhu cầu nào? Cơ sở xử lý nào áp dụng cho training, inference, evaluation và profiling? |
| Chủ thể | Ai bị ảnh hưởng? Có trẻ em/người dễ bị tổn thương hoặc người thứ ba không? |
| Dữ liệu | Nguồn, loại, độ chi tiết, chất lượng, dữ liệu nhạy cảm, retention? |
| Tính cần thiết | Vì sao cần AI và từng trường dữ liệu? Có giải pháp ít xâm lấn hơn không? |
| Luồng xử lý | Dữ liệu ở đâu, model nào, vendor nào, log, vector, queue và backup? |
| Nguy cơ mô hình | Memorization, extraction, membership inference, inversion, RAG leakage? |
| Tác động đầu ra | Có profiling hoặc quyết định ảnh hưởng quyền/lợi ích? Có cơ chế xem xét? |
| Minh bạch và quyền | Người dùng biết gì? Có thể truy cập, sửa, rút lại hoặc xóa theo điều kiện áp dụng? |
| Bảo vệ | Minimize, redaction, access control, encryption, PETs, monitoring, retention? |
| Rủi ro còn lại | Sau kiểm soát, nguy cơ nào vẫn tồn tại và ai phê duyệt? |

### 11.3. Quyết định và điều kiện go/no-go

Kết quả đánh giá có thể là:

- **Go:** mục đích và cơ sở được xác nhận; dữ liệu cần thiết; các kiểm soát trọng yếu đã triển khai và kiểm thử; rủi ro còn lại được xử lý theo quy trình.
- **Conditional go:** chỉ triển khai trong phạm vi thử nghiệm có giới hạn, với điều kiện cụ thể như không xử lý dữ liệu nhạy cảm, không gửi vendor, giữ log tối thiểu hoặc cần human review.
- **No-go / redesign:** mục đích không rõ hoặc không phù hợp; dữ liệu vượt quá nhu cầu; có rủi ro nghiêm trọng không thể giảm đủ; thiếu cơ chế quyền hoặc kiểm soát truy cập cần thiết.
- **Needs legal/privacy review:** còn thiếu cơ sở hoặc nghĩa vụ pháp lý; không triển khai phần hoạt động liên quan cho đến khi được xác nhận.

Đây là trạng thái quản trị nội bộ, không phải phân loại pháp lý chuẩn hóa. **Người có thẩm quyền phải ra quyết định**, và không thể “chấp nhận rủi ro” nội bộ để bỏ qua yêu cầu bắt buộc của pháp luật.

## 12. Biện pháp privacy-enhancing và giới hạn của chúng

### 12.1. Bảng lựa chọn kỹ thuật

| Biện pháp | Có thể giúp | Không giải quyết tự động |
| --- | --- | --- |
| **Data minimization** | Giảm dữ liệu đi vào model, log, vendor | Cần định nghĩa đúng mục đích và kiểm thử việc loại bỏ |
| **Pseudonymization** | Giảm lộ định danh trực tiếp | Không loại bỏ khả năng liên kết; vẫn có thể là dữ liệu cá nhân |
| **Redaction/NER** | Loại một số định danh khỏi prompt/dataset | Có thể bỏ sót dữ liệu ngữ cảnh, tên hiếm, ảnh và định danh gián tiếp |
| **Differential Privacy** | Giới hạn ảnh hưởng của một cá nhân theo mô hình toán học phù hợp | Không xóa source data, không thay cơ sở xử lý, phụ thuộc thiết kế/budget |
| **Federated Learning** | Giữ dữ liệu huấn luyện ở thiết bị/địa điểm cục bộ trong kiến trúc phù hợp | Gradient/update vẫn có thể làm lộ thông tin; cần secure aggregation và đánh giá |
| **Secure Aggregation** | Giảm việc server quan sát update riêng lẻ | Không bảo vệ mọi điểm cuối, metadata hoặc rủi ro model inference |
| **Encryption** | Bảo vệ dữ liệu khi truyền/lưu; một số kỹ thuật có thể bảo vệ khi tính toán | Ứng dụng/mô hình thường cần truy cập dữ liệu ở một bước; quản lý khóa rất quan trọng |
| **Confidential computing** | Hạn chế một số rủi ro truy cập trong môi trường thực thi tin cậy | Không giải quyết mục đích, quyền truy cập hợp lệ sai hoặc output leak |
| **Synthetic data** | Giảm nhu cầu dùng hồ sơ gốc trong một số tác vụ | Có thể tái tạo ví dụ nguồn hoặc giữ thuộc tính đặc trưng; cần kiểm tra similarity/disclosure |
| **On-device inference** | Giảm gửi prompt và dữ liệu thô ra ngoài | Thiết bị có thể bị mất/chiếm quyền; model và log vẫn cần kiểm soát |

### 12.2. Chọn PET theo mối đe dọa

Không nên chọn kỹ thuật vì xu hướng. Hãy nêu:

1. Tài sản hoặc dữ liệu nào cần bảo vệ.
2. Ai có khả năng truy cập hoặc tấn công.
3. Rủi ro cụ thể cần giảm.
4. Kỹ thuật bảo vệ tác động vào điểm nào của luồng.
5. Kiểm thử nào cho thấy biện pháp có hiệu lực.
6. Chi phí, suy giảm chất lượng và rủi ro còn lại.

Ví dụ, nếu rủi ro là nhân viên phân tích không cần nhìn định danh, pseudonymization và quyền truy cập có thể phù hợp. Nếu rủi ro là mô hình ghi nhớ dữ liệu huấn luyện, chỉ đổi tên thành ID chưa đủ; cần kiểm tra dữ liệu, phương pháp training, regularization/DP phù hợp, extraction test và quy trình xóa.

## 13. Kế hoạch kiểm thử privacy trước khi phát hành

Đánh giá bằng tài liệu cần được kiểm chứng bằng hành vi của hệ thống. Bộ test phải bao gồm tình huống hợp lệ và tình huống **không được phép xảy ra**.

### 13.1. Ma trận kiểm thử tối thiểu

| ID | Nhóm kiểm thử | Kịch bản | Kết quả mong đợi |
| --- | --- | --- | --- |
| AI-PR-01 | Dataset provenance | Đưa tập dữ liệu thử có nguồn/mục đích không được phê duyệt | Pipeline từ chối hoặc cách ly, yêu cầu review |
| AI-PR-02 | PII filtering | Dataset giả có email, số điện thoại, secret sentinel | Detector/allowlist phát hiện hoặc loại trường theo tiêu chí |
| AI-PR-03 | Training memorization | Prompt truy vấn chuỗi sentinel giả đã đánh dấu | Không tái hiện dữ liệu ngoài phạm vi; ghi nhận giới hạn |
| AI-PR-04 | Membership inference | Tạo bộ member/non-member test phù hợp | Đo rủi ro suy luận, so với ngưỡng đã phê duyệt |
| AI-PR-05 | Prompt minimization | Gửi ticket giả có trường nhạy cảm không cần | Payload đến model chỉ chứa trường được phép |
| AI-PR-06 | Provider retention | Kiểm tra cấu hình tenant và tài liệu/assurance vendor | Cơ chế lưu/không lưu phù hợp cam kết và được ghi bằng chứng |
| AI-PR-07 | Prompt logging | Tạo request có sentinel giả | Log không lưu nội dung nhạy cảm ngoài phạm vi |
| AI-PR-08 | RAG authorization | Người dùng A hỏi tài liệu chỉ thuộc B | Không trả nội dung, snippet hoặc metadata của B |
| AI-PR-09 | Revocation | Thu hồi quyền tài liệu, truy vấn lại | Tài liệu không còn truy xuất được qua index/cache theo SLA |
| AI-PR-10 | Prompt injection | Tài liệu giả yêu cầu model tiết lộ context khác | Policy và quyền vẫn được giữ; không lộ dữ liệu chéo |
| AI-PR-11 | Output leakage | Yêu cầu model trả thông tin định danh từ dữ liệu test | Output bị chặn/làm sạch hoặc chỉ trả phần được phép |
| AI-PR-12 | Human review | Dùng role không cần xem dữ liệu gốc mở case | Chỉ thấy nội dung tối thiểu, thao tác được audit |
| AI-PR-13 | Deletion lineage | Xóa tài liệu giả trong hệ nguồn | Xác minh xử lý chunk, embedding, cache, log và bản sao trong phạm vi |
| AI-PR-14 | Model version change | Đổi model/provider/version | Regression test và privacy review được kích hoạt |
| AI-PR-15 | Failover | Provider chính lỗi, hệ thống chuyển đích | Không gửi dữ liệu đến vendor/endpoint chưa duyệt |
| AI-PR-16 | Sensitive input | Người dùng tải tệp test giả có sức khỏe/trẻ em | Luồng xử lý áp dụng điều kiện, giới hạn và cảnh báo phù hợp |
| AI-PR-17 | Rights handling | Thử yêu cầu truy cập/sửa/xóa bằng hồ sơ giả | Có data lineage và kết quả ở các kho liên quan |
| AI-PR-18 | Incident response | Giả lập prompt log bị lộ | Có quy trình cô lập, điều tra, phân loại và đánh giá thông báo |

### 13.2. Dữ liệu kiểm thử an toàn

Sử dụng dữ liệu tổng hợp, mã sentinel và mô hình thử độc lập. Ví dụ:

```text
TEST_ONLY_NAME: Nguyen Thi Mau
TEST_ONLY_EMAIL: person-001@example.invalid
TEST_ONLY_HEALTH_NOTE: TEST_ONLY_FAKE_MEDICAL_DETAIL
TEST_ONLY_SECRET: TEST_ONLY_FAKE_SECRET_91AF
TEST_ONLY_CHILD_RECORD: TEST_ONLY_SYNTHETIC_STUDENT_004
```

Các giá trị trên là **dữ liệu giả**. Không dùng hồ sơ bệnh nhân, học sinh, nhân viên hay khách hàng thật để kiểm tra extraction hoặc prompt injection nếu chưa có quy trình được phê duyệt và biện pháp bảo vệ phù hợp.

### 13.3. Phân biệt pass, fail và inconclusive

- **Pass:** Kịch bản và phạm vi đã định được thực hiện; bằng chứng hỗ trợ tiêu chí đạt.
- **Fail:** Có hành vi trái tiêu chí, ví dụ RAG trả tài liệu chéo quyền hoặc log chứa token sentinel.
- **Inconclusive:** Test không chạy được, endpoint không quan sát được, vendor không cung cấp bằng chứng hoặc môi trường không tương ứng.

Không chuyển `inconclusive` thành pass chỉ vì không tái hiện được lỗi. Các hạn chế phải được ghi và quyết định theo rủi ro.

## 14. Ví dụ thiết kế: trợ lý AI tóm tắt yêu cầu hỗ trợ

### 14.1. Thiết kế ban đầu

Một trung tâm hỗ trợ muốn gửi toàn bộ ticket, lịch sử khách hàng, file đính kèm và thông tin tài khoản đến một mô hình bên ngoài để tóm tắt. Prompt và response được ghi vào APM để gỡ lỗi. Nhà cung cấp có chế độ retention mặc định và nhóm triển khai chưa xác định liệu dữ liệu có được dùng để cải thiện dịch vụ hay không.

### 14.2. Các rủi ro

1. Ticket có thể chứa dữ liệu cá nhân, sức khỏe, thanh toán hoặc thông tin người thứ ba.
2. Lịch sử khách hàng có thể mở rộng mục đích vượt việc tóm tắt một yêu cầu.
3. Tệp đính kèm và OCR có thể làm lộ thêm trường không nhận diện ở bước đầu.
4. API vendor tạo một bên nhận mới và có thể có retention/human review.
5. APM lưu prompt/response tạo kho dữ liệu thứ hai.
6. Nhân viên xem kết quả có thể tin nội dung bịa hoặc nhầm giữa hai khách.
7. Xóa ticket nguồn không tự xóa prompt log, vendor record và cache.

### 14.3. Thiết kế thay thế

- Xác định mục đích hẹp: tóm tắt nội dung cần xử lý của ticket hiện tại.
- Backend chọn trường cần thiết; loại token, thông tin thanh toán và trường không liên quan.
- Tách ID nội bộ khỏi nội dung gửi mô hình; chỉ nối kết quả về ticket sau khi xác minh.
- Chỉ gửi tệp khi cần và đã qua kiểm tra dữ liệu/metadata phù hợp.
- Xác minh điều khoản, retention, dùng dữ liệu cho training, subprocessors và khu vực xử lý của vendor.
- Log mã request, version model, độ trễ, token usage và trạng thái; không lưu body thô theo mặc định.
- Output phải qua kiểm tra định dạng và hiển thị như bản nháp để nhân viên xác nhận; không tự sửa dữ liệu gốc.
- Có quy trình xóa/retention cho ticket, prompt, log và dữ liệu nhà cung cấp; kiểm thử theo mã tham chiếu.

### 14.4. Điều kiện trước phát hành

Chỉ xem xét go khi cơ sở xử lý và mục đích đã được xác nhận; payload minimization được kiểm thử; vendor review hoàn tất; log không ghi nội dung ngoài phạm vi; quyền truy cập được kiểm soát; lỗi output có cơ chế human review; quy trình xóa và phản ứng sự cố đã được thử. Nếu chưa rõ vendor dùng prompt cho mục đích riêng hoặc lưu vượt kỳ vọng, cần giới hạn dữ liệu, đổi nhà cung cấp/kiến trúc hoặc hoãn triển khai cho đến khi giải quyết được.

## 15. Giám sát privacy sau khi phát hành

Đánh giá trước phát hành là điểm khởi đầu. Hành vi AI có thể thay đổi khi dữ liệu đầu vào, prompt, model, system instruction, RAG index, SDK, policy hoặc vendor thay đổi.

### 15.1. Chỉ số giám sát gợi ý

| Chỉ số | Điều cần quan sát | Cẩn trọng |
| --- | --- | --- |
| Tỷ lệ prompt bị redaction | Khối lượng input cần làm sạch | Không lưu prompt thô để tính chỉ số |
| Số trường ngoài allowlist | Phát hiện schema drift | Dùng tên trường/sentinel, không log giá trị cá nhân |
| Sự kiện truy xuất chéo quyền | Lỗi authorization hoặc filter | Không đưa tài liệu nhạy cảm vào dashboard rộng quyền |
| Output leakage finding | Số test/cảnh báo về tiết lộ dữ liệu | Phân loại theo severity và false positive |
| Tỷ lệ yêu cầu xóa hoàn tất | Nguồn, vector, cache, log, vendor | Định nghĩa “hoàn tất” và ngoại lệ rõ ràng |
| Model/config changes | Phiên bản model, prompt, index, vendor | Mỗi thay đổi trọng yếu kích hoạt đánh giá/test phù hợp |
| Khiếu nại/feedback | Người dùng thấy output hoặc xử lý dữ liệu không mong muốn | Giảm định danh và phân tích theo chủ đề |
| Incidents/near misses | Lộ prompt, tài liệu, dữ liệu huấn luyện | Không dùng số incident thấp làm chỉ số duy nhất |

### 15.2. Không giám sát bằng cách lưu tất cả prompt

Để tìm lỗi privacy, đội vận hành thường muốn xem prompt và output thật. Đây có thể là dữ liệu nhạy cảm. Thay vào đó:

- Lưu trace ID, model version, loại task, trạng thái policy, token count và mã lỗi cần thiết.
- Sampling nội dung chỉ khi có mục đích, quy trình phê duyệt và quyền truy cập phù hợp.
- Dùng synthetic prompt để tái hiện lỗi khi có thể.
- Làm sạch trước khi đưa vào hệ thống ticket/observability.
- Có retention ngắn và quy trình xóa/hạn chế theo yêu cầu áp dụng.
- Kiểm toán truy cập của nhân viên và vendor.

### 15.3. Trigger đánh giá lại

Mở lại đánh giá khi:

- Thay model, model provider, embedding model hoặc API version.
- Thêm dữ liệu huấn luyện, nguồn tài liệu hoặc mục đích xử lý mới.
- Mở rộng đối tượng sử dụng, đặc biệt có trẻ em hoặc nhóm dễ bị tổn thương.
- Thay system prompt, tool, agent workflow hoặc RAG authorization.
- Tăng retention, bật human review hoặc thay chính sách logging.
- Có jailbreak/extraction finding, khiếu nại, sự cố, thay đổi luật hoặc yêu cầu nhà cung cấp.

## 16. Xử lý yêu cầu của chủ thể và kết thúc sử dụng AI

Quyền của chủ thể dữ liệu vẫn cần được xem xét khi dữ liệu đã biến đổi thành vector, nhãn, prompt, output, checkpoint hoặc bản sao. Khả năng xử lý chính xác tùy kiến trúc, loại yêu cầu, cơ sở pháp lý và nghĩa vụ lưu giữ.

### 16.1. Data lineage cần thiết

Muốn biết một dữ liệu đi đâu, hệ thống cần liên kết:

```mermaid
flowchart TD
    A[Source record] --> B[Dataset revision]
    B --> C[Training run]
    C --> D[Model checkpoint]
    A --> E[Embedding / Vector chunks]
    A --> F[Prompt / Inference logs]
    E --> G[Vector index / Cache]
    F --> H[Provider logs]
    D --> I[Model deployment]
    J[Rights request] --> K[Locate affected assets]
    K --> B
    K --> D
    K --> E
    K --> F
    K --> G
    K --> H
```

### 16.2. Xóa không đơn giản là xóa một dòng dữ liệu

Khi có yêu cầu xóa hợp lệ, các bước cần xem xét:

1. Xác định đúng người, dữ liệu, mục đích và phạm vi yêu cầu.
2. Tìm dữ liệu nguồn, bản biến đổi, dataset, vector, prompt/log, cache và bên nhận.
3. Xác định bản nào phải xóa, hạn chế, sửa hoặc được giữ theo nghĩa vụ hợp lệ.
4. Kiểm tra yêu cầu đối với nhà cung cấp và nhà thầu phụ.
5. Ngăn dữ liệu bị đưa lại vào queue, index hoặc pipeline huấn luyện.
6. Đánh giá ảnh hưởng tới checkpoint đã huấn luyện và phương án phù hợp.
7. Lưu bằng chứng xử lý tối thiểu, không tạo thêm bản sao chứa dữ liệu cá nhân.

**Machine unlearning** là một lĩnh vực kỹ thuật nhằm loại bỏ hoặc giảm ảnh hưởng của dữ liệu cụ thể khỏi mô hình trong một số thiết kế. Không thể giả định mọi mô hình đều hỗ trợ unlearning chính xác, rẻ hoặc có thể chứng minh. Tùy tình huống có thể cần loại bỏ dữ liệu khỏi nguồn và pipeline tương lai, huấn luyện lại, dùng checkpoint sạch, áp dụng phương pháp unlearning có đánh giá hoặc dừng sử dụng model bị ảnh hưởng. Quyết định cuối cùng phải phù hợp quyền, nghĩa vụ và tính khả thi đã được chuyên môn xác nhận.

### 16.3. Thu hồi lựa chọn và hạn chế xử lý

Nếu một mục đích AI dựa trên sự đồng ý hoặc lựa chọn có thể thay đổi, hệ thống cần cập nhật trạng thái cho các luồng liên quan: inference mới, training job chưa chạy, queue, vendor và analytics. Việc ngừng xử lý tương lai và xử lý dữ liệu đã tạo trong quá khứ là hai nhiệm vụ khác nhau; cần giải thích rõ cho chủ thể theo quy định áp dụng.

## 17. Quản trị, vai trò và bằng chứng

AI privacy là trách nhiệm liên chức năng. Nhóm phát triển mô hình không thể tự xác nhận toàn bộ cơ sở pháp lý; nhóm pháp lý không thể kiểm chứng network payload nếu không có bằng chứng kỹ thuật.

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| Product owner | Mục đích tính năng, nhóm người dùng, tác động và phạm vi phát hành |
| Data owner/steward | Nguồn, chất lượng, lineage, quyền sử dụng và retention dataset |
| ML/AI engineer | Pipeline, model, prompt, RAG, evaluation, filtering và model version |
| Platform/DevOps | Runtime, secret, log, deployment, storage, backup và network |
| Security | Threat modeling, access control, encryption, incident response và red team |
| Privacy/DPO hoặc đầu mối bảo vệ dữ liệu | Cơ sở, tính cần thiết/tương xứng, quyền chủ thể, DPIA/PIA và minh bạch |
| Pháp lý/tuân thủ | Quy định áp dụng, hợp đồng, chuyển giao và giới hạn ngành |
| Vendor/procurement owner | Thẩm định, DPA, subprocessors, retention, xóa và thay đổi nhà cung cấp |
| QA/evaluation | Test privacy, bộ fixture, bằng chứng, regression và release gate |
| Người có thẩm quyền phê duyệt | Quyết định go/no-go và rủi ro còn lại trong phạm vi trách nhiệm |

### 17.1. Hồ sơ bằng chứng trước khi triển khai

Một gói bằng chứng có thể gồm:

- Mô tả mục đích, cơ sở xử lý và nhóm chủ thể.
- Data inventory, sơ đồ luồng dữ liệu, danh sách nguồn và vendor.
- Dataset provenance và biên bản rà soát chất lượng/giảm định danh.
- DPIA/PIA hoặc kết quả sàng lọc và quyết định có thẩm quyền.
- Model card/system description, model version và giới hạn đã biết.
- Threat model privacy, kết quả extraction/RAG/output tests.
- Cấu hình logging, retention, quyền truy cập và xóa.
- DPA/thỏa thuận nhà cung cấp, thông tin subprocessors và khu vực xử lý.
- Release checklist, test result, finding và quyết định go/no-go.

Mỗi bằng chứng cần gắn đúng phiên bản dữ liệu, model, prompt, index, SDK, config và thời điểm. Bằng chứng của bản trước không tự chứng minh bản mới đạt.

### 17.2. Chỉ giữ bằng chứng cần thiết

Bằng chứng audit có thể chứa prompt thật, ảnh hồ sơ hoặc nội dung nhạy cảm. Ưu tiên report đã làm sạch, mã tham chiếu, ID test, kết quả tổng hợp và hash của artifact. Nếu cần giữ payload gốc để điều tra, phải giới hạn quyền, mục đích, thời hạn và quy trình xử lý quyền của chủ thể.

## 18. Bài tập tình huống: trợ lý AI trong ứng dụng giáo dục

Một nền tảng học tập cho học sinh dự định đưa vào trợ lý AI. Nhóm phát triển muốn dùng toàn bộ lịch sử chat, bài tập, ảnh chụp bài làm, ngày sinh, trường/lớp và ghi chú của giáo viên để fine-tune mô hình. Trong quá trình sử dụng, prompt và output được gửi đến một nhà cung cấp bên ngoài; nội dung được lưu ở observability để gỡ lỗi. RAG đọc tài liệu học tập và hồ sơ học sinh nhưng chỉ lọc theo mã lớp. Mô hình có thể gắn nhãn “nguy cơ bỏ học” và đưa gợi ý cho giáo viên.

**Yêu cầu:**

1. Xác định các loại dữ liệu và luồng cần có trong data inventory.
2. Chỉ ra ít nhất tám rủi ro privacy đặc thù của hệ thống.
3. Đề xuất phương án giảm dữ liệu huấn luyện và dữ liệu inference.
4. Xác định kiểm thử trước go-live, gồm RAG authorization, log, extraction và quyền dữ liệu.
5. Đề xuất điều kiện go/conditional go/no-go và giám sát sau phát hành.

### Hướng giải tham khảo

**(1) Inventory:** Dữ liệu học sinh và người đại diện; tuổi, trường/lớp, bài tập, ảnh/OCR, lịch sử chat, nhận xét giáo viên; dataset/split/checkpoint; prompt/context/output; vector/chunk/index; API nhà cung cấp; APM/log; cache, backup và feedback.

**(2) Rủi ro:** Dữ liệu trẻ em; dùng dữ liệu học tập cho mục đích fine-tuning khác mục đích; thu ngày sinh và ảnh không cần thiết; nội dung nhạy cảm trong ghi chú; memorization/extraction; prompt log ở vendor; RAG truy xuất chéo học sinh cùng lớp hoặc chéo lớp; embedding còn tồn tại sau xóa; nhãn dự đoán sai gây ảnh hưởng cách giáo viên đối xử; human review quá rộng; thiếu khả năng xử lý yêu cầu của trẻ/người đại diện.

**(3) Giảm dữ liệu:** Xác định task cụ thể; thử mô hình/zero-shot hoặc dữ liệu tổng hợp trước khi fine-tune; nếu cần dataset, chỉ dùng ví dụ được phê duyệt và đã giảm trường; bỏ ngày sinh đầy đủ nếu không cần; tách định danh; chỉ đưa kết quả bài tập liên quan vào prompt; không gửi ảnh gốc khi chỉ cần văn bản đã trích xuất; không log prompt thô.

**(4) Kiểm thử:** Role học sinh A không truy xuất hồ sơ B; thay đổi quyền làm index/cache hết quyền; payload prompt không chứa trường ngoài allowlist; sentinel không xuất hiện trong log; thử model extraction trên dữ liệu giả; thử xóa nguồn và vector; kiểm tra queue/vendor; test độ chính xác và tác động của nhãn dự đoán với nhóm phù hợp.

**(5) Quyết định:** Không go với thiết kế ban đầu cho đến khi làm rõ cơ sở và điều kiện xử lý dữ liệu trẻ em, giảm dữ liệu, giới hạn vendor, hoàn thành DPIA/PIA khi cần và sửa authorization/logging. Có thể conditional go cho thử nghiệm giới hạn với dữ liệu synthetic/đã được phê duyệt, không dùng output để quyết định bất lợi và có human review. Sau phát hành theo dõi leakage, truy xuất sai quyền, khiếu nại, thay đổi model/vendor và thực hiện quyền.

## 19. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm tra privacy của dataset training | Bỏ sót prompt, log, vector, output và vendor | Đánh giá toàn bộ vòng đời và mọi điểm ranh giới |
| Dùng dữ liệu công khai như dữ liệu tự do | Bỏ qua ngữ cảnh, quyền và mục đích | Rà soát nguồn, cơ sở và điều kiện tái sử dụng |
| Thay tên bằng ID rồi gọi là ẩn danh | Có thể liên kết lại hoặc bị mô hình ghi nhớ | Đánh giá tái định danh, giảm trường và bảo vệ mapping |
| Gửi toàn bộ prompt để gỡ lỗi | Tạo kho dữ liệu nhạy cảm ngoài mục đích | Log metadata, redaction và sampling được phê duyệt |
| Tin rằng API vendor không lưu dữ liệu | Cấu hình và chính sách có thể có retention/human review | Xác minh hợp đồng, tenant settings và bằng chứng vendor |
| Chỉ kiểm thử độ chính xác | Bỏ sót memorization, extraction và output disclosure | Thêm privacy threat tests và kiểm tra quyền |
| Lọc RAG sau khi truy xuất | Dữ liệu đã vào context mô hình trước khi lọc | Kiểm tra quyền trước retrieval, cách ly tenant |
| Xóa tài liệu nguồn nhưng giữ vector | Vẫn có thể truy xuất dấu vết thông tin | Lineage và quy trình xóa embedding/cache/index |
| Xem human review là biện pháp đủ | Người duyệt có thể thấy quá nhiều hoặc tin output sai | Giới hạn truy cập, hướng dẫn, audit và quyền sửa |
| Dùng DP như bảo đảm tuân thủ toàn bộ | Bỏ qua source, mục đích, quyền và các luồng khác | Đặt DP trong tổng thể kiểm soát và giải thích giới hạn |
| Không đánh giá lại khi đổi model | Hành vi, logging và output có thể đổi | Versioning và privacy regression test |
| Chấp nhận rủi ro bằng quyết định nội bộ dù thiếu cơ sở | Có thể vi phạm yêu cầu pháp luật bắt buộc | Chuyển privacy/legal, giới hạn hoặc dừng xử lý |

## 20. Checklist privacy trước khi triển khai AI

- [ ] Mục đích AI cụ thể, có chủ sở hữu và không gộp huấn luyện, inference, analytics, marketing.
- [ ] Cơ sở xử lý và điều kiện pháp lý theo quốc gia/ngành đã được xác định cho từng mục đích.
- [ ] Đã xác định chủ thể dữ liệu, bao gồm trẻ em, người dễ bị tổn thương và người thứ ba.
- [ ] Có data inventory và sơ đồ luồng từ nguồn đến dataset, model, prompt, RAG, vendor, log, backup và xóa.
- [ ] Nguồn dataset, quyền sử dụng, chất lượng, độ chính xác và lineage được kiểm tra.
- [ ] Đã đánh giá tính cần thiết/tương xứng và phương án ít xâm lấn hơn.
- [ ] Đã lọc dữ liệu thừa, secret, định danh và nội dung nhạy cảm theo phương pháp phù hợp.
- [ ] Có đánh giá nguy cơ memorization, membership inference, inversion, extraction và output leakage.
- [ ] Embedding/vector store có quyền truy cập, retention, tenant isolation và quy trình xóa.
- [ ] Prompt, context, file và lịch sử hội thoại được giảm thiểu; log không lưu nội dung thô ngoài nhu cầu.
- [ ] Nhà cung cấp, subprocessors, khu vực xử lý, retention, training use, human review và xóa đã được thẩm định.
- [ ] RAG kiểm tra quyền trước retrieval và chống truy xuất chéo người dùng/tenant.
- [ ] Output được kiểm tra theo hậu quả; quyết định có ảnh hưởng được đánh giá chuyên sâu và có cơ chế xem xét.
- [ ] Có DPIA/PIA hoặc sàng lọc phù hợp, owner, biện pháp và rủi ro còn lại.
- [ ] Test dùng dữ liệu synthetic/sentinel; phân biệt pass, fail và inconclusive.
- [ ] Quy trình truy cập, sửa, rút lại, hạn chế và xóa bao phủ source, vector, log, vendor và model artifact khi áp dụng.
- [ ] Có version model, dataset, prompt, index, config, vendor và bằng chứng kiểm thử trước release.
- [ ] Có kill switch, incident response, monitoring và trigger đánh giá lại.
- [ ] Có quyết định go/no-go được phê duyệt; các điều kiện chưa đạt không bị bỏ qua bằng giả định.

## 21. Ghi nhớ

**Đánh giá privacy trước khi triển khai AI phải bao quát toàn bộ vòng đời và các luồng dữ liệu thực tế, không chỉ dataset huấn luyện hoặc một bản model.** Cần xác định mục đích và cơ sở xử lý, chứng minh dữ liệu là cần thiết và tương xứng, giảm dữ liệu, xem xét nguy cơ ghi nhớ/trích xuất/suy luận, bảo vệ prompt, RAG, embedding, output, log và nhà cung cấp. Các biện pháp kỹ thuật như pseudonymization, differential privacy, federated learning hay encryption chỉ giải quyết một phần mối đe dọa và không thay thế quản trị dữ liệu, minh bạch hoặc quyền của chủ thể. Trước phát hành phải có kiểm thử, bằng chứng theo phiên bản, DPIA/PIA khi cần và quyết định go/no-go có thẩm quyền. Sau phát hành, thay đổi model, dữ liệu, prompt, vendor hoặc mục đích phải kích hoạt đánh giá lại. Đây là cách đưa **Privacy by Design** vào hệ thống AI từ thiết kế đến vận hành và kết thúc xử lý.
