# Xử lý tài liệu mâu thuẫn, cũ hoặc khác phiên bản

Một hệ thống RAG có thể truy xuất đồng thời nhiều tài liệu cùng nói về một chủ đề nhưng được ban hành ở thời điểm khác nhau, áp dụng cho phạm vi khác nhau hoặc có nội dung không thống nhất. Ví dụ, một quy trình cũ quy định trưởng bộ phận phê duyệt khoản hoàn tiền trên 5 triệu đồng, trong khi quy trình mới chuyển quyền phê duyệt cho giám đốc đơn vị. Nếu cả hai đoạn đều được đưa vào context mà không có thông tin phiên bản và hiệu lực, Chat Model có thể chọn nhầm quy định, trộn hai phiên bản hoặc đưa ra câu trả lời mâu thuẫn.

Xử lý tài liệu mâu thuẫn là một phần của context enrichment. Ứng dụng cần biết tài liệu đến từ đâu, phiên bản nào, áp dụng trong khoảng thời gian nào, thuộc phạm vi nào và nguồn có thẩm quyền đến đâu. Khi có đủ metadata, pipeline có thể ưu tiên đúng tài liệu cho câu hỏi hiện tại, giữ lại tài liệu lịch sử khi người dùng hỏi về quá khứ và trình bày rõ xung đột khi chưa thể xác định kết luận.

Trong Spring AI RAG, VectorStore trả về các Document ứng viên; ứng dụng có thể bổ sung bước kiểm tra phiên bản và giải quyết xung đột trước khi chuyển Document vào RetrievalAugmentationAdvisor và Chat Model. Bài học này tập trung vào cách mô hình hóa metadata, phân biệt tài liệu cũ với tài liệu sai hiệu lực, xử lý xung đột và bảo toàn bằng chứng để câu trả lời có thể kiểm chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận biết các nguyên nhân khiến hai tài liệu có vẻ mâu thuẫn.
- Thiết kế metadata cho nguồn, phiên bản, phạm vi và thời gian hiệu lực.
- Phân biệt thời điểm ban hành, thời điểm hiệu lực, thời điểm cập nhật và thời điểm nạp vào index.
- Chọn tài liệu phù hợp với câu hỏi hiện tại hoặc câu hỏi lịch sử.
- Xây dựng chính sách thẩm quyền nguồn theo từng miền nghiệp vụ.
- Giữ lại và trình bày xung đột khi chưa đủ căn cứ để phân giải.
- Tích hợp bước kiểm tra phiên bản vào pipeline Spring AI.
- Đánh giá khả năng truy xuất đúng phiên bản và mức độ trung thực của câu trả lời.

## Vì sao tài liệu mâu thuẫn xuất hiện?

Một kho tri thức thực tế thường tích lũy tài liệu qua nhiều năm. Các bản PDF đã phát hành, trang wiki, hướng dẫn nội bộ, bản nháp và bản sao được đồng bộ từ hệ thống khác có thể cùng tồn tại. Vector search dựa trên độ tương đồng ngữ nghĩa nên có thể tìm thấy tất cả các tài liệu này nếu chúng dùng từ ngữ gần nhau.

Không phải mọi khác biệt đều là xung đột thực sự:

| Trường hợp | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Khác phiên bản theo thời gian | Quy trình năm 2024 và quy trình năm 2026 quy định người phê duyệt khác nhau | Có thể đều đúng trong khoảng thời gian riêng |
| Khác phạm vi áp dụng | Chính sách cho nhân viên chính thức và chính sách cho nhà thầu | Hai quy định cùng tồn tại nếu phạm vi khác nhau |
| Khác đơn vị hoặc khu vực | Chi nhánh A áp dụng hạn mức khác chi nhánh B | Cần xác định đơn vị hoặc khu vực của câu hỏi |
| Khác loại tài liệu | Bản nháp đề xuất và chính sách đã ký ban hành | Nguồn có trạng thái và thẩm quyền khác nhau |
| Khác mức chi tiết | Tài liệu tổng quan và phụ lục quy định ngoại lệ | Có thể bổ sung cho nhau |
| Mâu thuẫn thực sự | Hai chính sách đang có hiệu lực trong cùng phạm vi đưa ra hai hạn mức khác nhau | Cần quy tắc thẩm quyền hoặc xác minh |
| Bản sao chưa đồng bộ | Một hệ thống đã cập nhật, hệ thống khác vẫn giữ bản cũ | Có thể là lỗi ingestion hoặc đồng bộ |

Ví dụ, hai tài liệu ghi hạn mức phê duyệt khác nhau chưa chắc mâu thuẫn nếu một tài liệu áp dụng cho chi nhánh Việt Nam và tài liệu kia áp dụng cho chi nhánh Singapore. Tương tự, tài liệu cũ không nhất thiết sai: nó có thể là nguồn chính xác khi người dùng hỏi “quy định tại thời điểm tháng 3 năm 2024 là gì?”.

Vì vậy, pipeline không nên chỉ nhìn nội dung hoặc ngày sửa file. Cần xác định ngữ cảnh áp dụng trước khi quyết định giữ, bỏ hoặc ưu tiên một tài liệu.

## Metadata cần có để xác định phiên bản

Metadata là cơ sở để truy xuất và giải thích vì sao một Document được chọn. Nên thiết kế schema thống nhất từ lúc ingestion và bảo toàn qua các bước chia chunk, embedding, lưu trữ, retrieval và context formatting.

### Các trường quan trọng

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| sourceId | Định danh nguồn gốc | HR-POLICY-017 |
| title | Tên tài liệu | Chính sách hoàn tiền |
| version | Nhãn phiên bản | 3.2 |
| status | Trạng thái quản lý | DRAFT, APPROVED, ACTIVE, SUPERSEDED, WITHDRAWN |
| issuedAt | Ngày ban hành | 2026-02-15 |
| effectiveFrom | Thời điểm bắt đầu hiệu lực | 2026-03-01T00:00:00+07:00 |
| effectiveTo | Thời điểm kết thúc hiệu lực | 2027-01-01T00:00:00+07:00 |
| updatedAt | Thời điểm nội dung nguồn được cập nhật | 2026-02-18T09:30:00+07:00 |
| ingestedAt | Thời điểm pipeline nạp vào hệ thống RAG | 2026-02-20T02:00:00Z |
| supersedes | Phiên bản hoặc tài liệu bị thay thế | HR-POLICY-017-v3.1 |
| scope | Phạm vi áp dụng | VN, FINANCE, EMPLOYEE |
| authority | Mức thẩm quyền theo chính sách | APPROVED_POLICY |
| sourceUri | Đường dẫn tài liệu gốc | URI nội bộ có quyền truy cập |
| documentHash | Hash nội dung của phiên bản | SHA-256 |
| chunkId | Định danh chunk | HR-POLICY-017-v3.2-004 |

Không phải tài liệu nào cũng có đầy đủ mọi trường. Nếu thiếu metadata quan trọng như effectiveFrom, status hoặc scope, ứng dụng cần đánh dấu mức độ không chắc chắn thay vì tự suy ra từ tên file hoặc ngày upload.

### Phân biệt các loại thời gian

Một lỗi thường gặp là dùng updatedAt làm thời điểm hiệu lực. Đây là những khái niệm khác nhau:

- **issuedAt:** thời điểm tài liệu được ban hành hoặc ký.
- **effectiveFrom / effectiveTo:** khoảng thời gian quy định có hiệu lực.
- **updatedAt:** thời điểm nội dung trong hệ thống nguồn được sửa.
- **ingestedAt:** thời điểm dữ liệu được đưa vào pipeline hoặc vector store.
- **retrievedAt:** thời điểm ứng dụng truy xuất tài liệu.

Ví dụ, một chính sách được ký ngày 15/02 nhưng chỉ có hiệu lực từ 01/03. Nếu người dùng hỏi về giao dịch ngày 20/02, chính sách mới chưa có hiệu lực tại thời điểm giao dịch, dù tài liệu đã được ký và nạp vào vector store.

Nên dùng khoảng hiệu lực có quy tắc rõ ràng, chẳng hạn khoảng nửa mở [effectiveFrom, effectiveTo): thời điểm bắt đầu được tính vào hiệu lực, còn thời điểm kết thúc không được tính. Khi effectiveTo không có giá trị, có thể hiểu là chưa xác định ngày kết thúc, nhưng phải thống nhất cách diễn giải trong hệ thống.

### Valid time và transaction time

Với nghiệp vụ cần tra cứu lịch sử, nên phân biệt:

- **Valid time:** khoảng thời gian thông tin có hiệu lực trong thế giới nghiệp vụ.
- **Transaction time:** thời điểm hệ thống ghi nhận hoặc biết thông tin đó.

Ví dụ, chính sách có hiệu lực từ ngày 1/3 nhưng hệ thống RAG chỉ nhận được tài liệu vào ngày 5/3. Valid time bắt đầu ngày 1/3; transaction time bắt đầu khi dữ liệu được ingest ngày 5/3. Hai mốc này giúp điều tra vì sao câu trả lời được tạo trước ngày 5/3 chưa sử dụng phiên bản mới.

## Thiết kế quan hệ phiên bản và trạng thái

### Trạng thái tài liệu

Một schema đơn giản có thể sử dụng:

| Trạng thái | Ý nghĩa | Có nên dùng cho câu hỏi hiện tại? |
| --- | --- | --- |
| DRAFT | Bản nháp chưa được phê duyệt | Thường không |
| APPROVED | Đã được phê duyệt nhưng có thể chưa đến ngày hiệu lực | Chỉ khi câu hỏi yêu cầu xem bản đã phê duyệt |
| ACTIVE | Đang có hiệu lực theo metadata | Có, nếu phạm vi phù hợp |
| SUPERSEDED | Đã bị phiên bản khác thay thế | Không cho câu hỏi hiện tại; có thể dùng cho lịch sử |
| WITHDRAWN | Đã bị rút hoặc hủy | Chỉ dùng khi cần giải thích lịch sử hoặc lý do rút |
| ARCHIVED | Được lưu trữ | Phụ thuộc câu hỏi và chính sách lịch sử |

Trạng thái cần được đồng bộ với nguồn quản lý tài liệu. Không nên tự đặt ACTIVE chỉ vì ngày cập nhật gần nhất hoặc vì tài liệu xuất hiện trong kết quả vector search.

### Quan hệ supersedes

Khi một phiên bản thay thế phiên bản khác, nên lưu quan hệ rõ ràng:

~~~yaml
document:
  sourceId: HR-POLICY-017
  version: "3.2"
  status: ACTIVE
  issuedAt: "2026-02-15"
  effectiveFrom: "2026-03-01T00:00:00+07:00"
  effectiveTo: null
  supersedes:
    - "HR-POLICY-017-v3.1"
  scope:
    country: VN
    audience: EMPLOYEE
    department: ALL
  authority: APPROVED_POLICY
~~~

Đây là ví dụ schema metadata do ứng dụng quản lý, không phải cấu hình YAML chuẩn của Spring AI. Cần chuẩn hóa tên trường và kiểu dữ liệu khi chuyển sang metadata của Document hoặc schema trong vector store.

Quan hệ supersedes cho phép hệ thống biết tài liệu nào thay thế tài liệu nào. Tuy nhiên, không nên xóa ngay phiên bản cũ nếu vẫn cần trả lời câu hỏi lịch sử, audit hoặc giải thích quyết định trước đây.

### Phiên bản tài liệu và phiên bản chunk

Mỗi chunk cần kế thừa metadata nhận diện tài liệu cha:

- sourceId và version.
- status và khoảng hiệu lực.
- scope và authority.
- sourceUri và vị trí gốc.
- chunkId và documentHash.

Nếu metadata chỉ nằm ở tài liệu cha mà không được sao chép hoặc liên kết đúng khi tạo chunk, retrieval có thể trả về nội dung nhưng không biết nó thuộc phiên bản nào. Khi đó, bước giải quyết xung đột không thể hoạt động đáng tin cậy.

## Phân biệt tài liệu cũ với tài liệu hết hiệu lực

Tài liệu cũ là tài liệu có thời điểm ban hành hoặc cập nhật xa hơn hiện tại. Tài liệu hết hiệu lực là tài liệu không còn áp dụng tại thời điểm cần tra cứu. Hai khái niệm này không đồng nhất.

Một tài liệu được ban hành năm 2020 có thể vẫn đang có hiệu lực nếu chưa bị thay thế. Một tài liệu mới được upload hôm nay có thể là bản nháp hoặc bản sao không chính thức, không được ưu tiên chỉ vì ngày upload mới.

Khi đánh giá một Document, cần xem:

1. Trạng thái phê duyệt và trạng thái hiệu lực.
2. Khoảng effectiveFrom/effectiveTo.
3. Quan hệ supersedes hoặc withdrawnBy.
4. Phạm vi áp dụng.
5. Thẩm quyền của nguồn.
6. Tính toàn vẹn và thời điểm ingest.

Không dùng updatedAt hoặc ingestedAt làm tiêu chí duy nhất để chọn phiên bản mới nhất.

## Xác định phạm vi trước khi giải quyết mâu thuẫn

Hai tài liệu chỉ thực sự mâu thuẫn nếu chúng nói về cùng một đối tượng, cùng phạm vi và cùng thời điểm nhưng đưa ra kết luận không thể đồng thời đúng.

Các chiều phạm vi thường gặp:

- Quốc gia, khu vực hoặc pháp nhân.
- Phòng ban, nhóm người dùng hoặc vai trò.
- Sản phẩm, dịch vụ hoặc loại giao dịch.
- Mức tiền, ngưỡng hoặc điều kiện áp dụng.
- Kênh xử lý hoặc môi trường.
- Thời điểm phát sinh sự kiện.

Ví dụ, một chính sách áp dụng cho nhân viên chính thức không thể được dùng để kết luận về nhà thầu nếu metadata audience khác nhau. Một quy định có hiệu lực từ tháng 3 không tự động áp dụng cho giao dịch tháng 2.

Khi câu hỏi thiếu thông tin để xác định scope, ứng dụng có thể:

- Hỏi người dùng làm rõ đơn vị, quốc gia, loại đối tượng hoặc thời điểm.
- Chỉ dùng phạm vi đã được xác định từ security context hoặc hồ sơ nghiệp vụ.
- Trình bày các nhánh kết quả theo từng phạm vi nếu đó là cách trả lời hữu ích.

Không suy ra tenant, quyền hoặc đơn vị của người dùng từ nội dung câu hỏi nếu thông tin đó phải lấy từ danh tính đã xác thực.

## Xây dựng chính sách thẩm quyền nguồn

Khi hai tài liệu đang có hiệu lực đưa ra kết luận khác nhau, cần xác định nguồn nào có thẩm quyền đối với lĩnh vực đó. Thẩm quyền nên được định nghĩa theo miền nghiệp vụ, không dùng một bảng ưu tiên duy nhất cho mọi dữ liệu.

Ví dụ về một chính sách có thể áp dụng:

| Loại nguồn | Vai trò | Cách sử dụng |
| --- | --- | --- |
| Văn bản hoặc chính sách đã ký ban hành | Nguồn quy định chính thức | Ưu tiên cho kết luận về chính sách trong phạm vi của văn bản |
| Phụ lục hoặc hướng dẫn triển khai được phê duyệt | Giải thích chi tiết và ngoại lệ | Dùng cùng văn bản chính, kiểm tra quan hệ tham chiếu |
| Hệ thống nghiệp vụ có thẩm quyền | Trạng thái hiện tại, số liệu giao dịch | Ưu tiên cho dữ liệu vận hành trực tiếp |
| Wiki nội bộ được quản lý | Hướng dẫn tham khảo | Dùng bổ trợ, xác minh với nguồn chính thức khi có khác biệt |
| Email hoặc ghi chú cá nhân | Thông tin trao đổi | Không coi là quy định chính thức nếu chưa được phê duyệt |
| Bản nháp | Đề xuất thay đổi | Không dùng để khẳng định quy định hiện hành |

Đây chỉ là ví dụ. Tổ chức cần xác định chủ sở hữu và thẩm quyền thực tế cho từng loại dữ liệu. Một hệ thống nghiệp vụ có thể là nguồn chính thức cho trạng thái đơn hàng nhưng không phải nguồn có thẩm quyền để diễn giải chính sách nhân sự.

### Không để Chat Model tự quyết định thẩm quyền

Không nên đưa hai tài liệu trái ngược vào prompt rồi yêu cầu mô hình tự chọn tài liệu “có vẻ đáng tin hơn”. Mô hình có thể ưu tiên văn bản dài hơn, diễn đạt rõ hơn hoặc xuất hiện gần cuối context. Những yếu tố đó không chứng minh thẩm quyền.

Ứng dụng cần xác định source authority, trạng thái và hiệu lực bằng quy tắc có thể kiểm thử. Chat Model có thể diễn đạt kết quả và nêu nguồn, nhưng không nên thay thế logic quản trị tài liệu.

## Quy trình phát hiện và xử lý xung đột

Một pipeline có thể chia thành các bước:

1. **Truy xuất ứng viên:** tìm tài liệu có liên quan đủ rộng để không bỏ sót phiên bản hoặc ngoại lệ.
2. **Kiểm tra quyền:** loại tài liệu ngoài phạm vi người dùng được phép xem.
3. **Chuẩn hóa metadata:** xác minh sourceId, version, status, scope và thời gian hiệu lực.
4. **Lọc theo thời điểm:** chọn tài liệu có hiệu lực tại thời điểm câu hỏi yêu cầu.
5. **Nhóm theo chủ đề hoặc claim:** xác định các đoạn đang nói về cùng một điều khoản, hạn mức hoặc quyết định.
6. **Phát hiện khác biệt:** phân biệt khác scope, khác thời gian, bổ sung hoặc mâu thuẫn thực sự.
7. **Áp dụng source authority:** chọn nguồn có thẩm quyền theo chính sách đã định nghĩa.
8. **Giữ xung đột chưa giải quyết:** không xóa bằng chứng nếu thiếu căn cứ phân giải.
9. **Tạo context có provenance:** gắn nguồn, phiên bản, hiệu lực và nhãn trạng thái cho từng bằng chứng.

~~~mermaid
flowchart TD
    A["Candidate Documents"] --> B["Authorization"]
    B --> C["Validate version, status, scope"]
    C --> D["Filter by requested time"]
    D --> E["Group related claims"]
    E --> F{"Same scope and time?"}
    F -->|No| G["Keep as separate applicable contexts"]
    F -->|Yes| H{"Claims conflict?"}
    H -->|No| I["Combine complementary evidence"]
    H -->|Yes| J["Apply source authority and supersedes"]
    J --> K{"Can resolve deterministically?"}
    K -->|Yes| L["Select applicable authoritative evidence"]
    K -->|No| M["Preserve both and mark unresolved"]
    G --> N["Build provenance-aware context"]
    I --> N
    L --> N
    M --> N
~~~

Việc phát hiện xung đột có thể dựa trên metadata, quy tắc nghiệp vụ hoặc mô hình phân tích claim. Tuy nhiên, kết luận cuối cùng phải có thể giải thích và kiểm thử; không nên chỉ dựa trên một lần gọi LLM không có kiểm soát.

## Xử lý câu hỏi hiện tại và câu hỏi lịch sử

### Câu hỏi về quy định hiện hành

Khi người dùng hỏi “Hiện tại ai phê duyệt khoản hoàn tiền trên 5 triệu đồng?”, ứng dụng cần:

- Xác định ngày tham chiếu theo thời điểm hiện tại hoặc business clock của hệ thống.
- Lọc tài liệu có khoảng hiệu lực bao phủ thời điểm đó.
- Loại bản nháp, tài liệu đã rút hoặc tài liệu bị thay thế theo chính sách.
- Áp dụng scope và source authority.
- Giữ lại bằng chứng bổ sung hoặc ngoại lệ đang có hiệu lực.

Không nên chỉ chọn version có số lớn nhất. Phiên bản 3.2 có thể là bản nháp, trong khi phiên bản 3.1 vẫn đang có hiệu lực.

### Câu hỏi về một thời điểm trong quá khứ

Khi người dùng hỏi “Vào tháng 2 năm 2024, quy định là gì?”, cần truy xuất tài liệu có hiệu lực trong khoảng thời gian đó. Tài liệu đã bị superseded vẫn có thể là nguồn đúng cho câu hỏi lịch sử.

Query cần mang theo thời điểm tham chiếu rõ ràng. Nếu người dùng chỉ nói “trước đây”, nên hỏi mốc thời gian hoặc trình bày phạm vi lịch sử có thể xác định được.

### Câu hỏi về lịch sử thay đổi

Khi người dùng hỏi “Quy định đã thay đổi như thế nào?”, ứng dụng cần truy xuất nhiều phiên bản có quan hệ supersedes, so sánh các claim tương ứng và trình bày:

- Nội dung cũ.
- Nội dung mới.
- Ngày ban hành và ngày bắt đầu hiệu lực của từng phiên bản.
- Phạm vi bị ảnh hưởng.
- Nguồn chứng minh sự thay đổi.

Không nên loại phiên bản cũ trong bước retrieval nếu ý định câu hỏi là so sánh lịch sử.

## Tổ chức metadata trong Spring AI

Spring AI biểu diễn nội dung truy xuất bằng Document, trong đó có text và metadata. Khi ingestion, ứng dụng nên gắn metadata phiên bản vào từng Document hoặc chunk trước khi thêm vào VectorStore.

Ví dụ tạo metadata trong ứng dụng:

~~~java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceId", "HR-POLICY-017");
metadata.put("version", "3.2");
metadata.put("status", "ACTIVE");
metadata.put("effectiveFrom", "2026-03-01T00:00:00+07:00");
metadata.put("scopeCountry", "VN");
metadata.put("scopeAudience", "EMPLOYEE");
metadata.put("authority", "APPROVED_POLICY");
metadata.put("chunkId", "HR-POLICY-017-v3.2-004");
metadata.put("sectionPath", "Hoàn tiền > Phê duyệt");
~~~

Đây là ví dụ schema metadata do ứng dụng định nghĩa. Cách tạo Document và kiểu metadata cần phù hợp với phiên bản Spring AI và vector store. Khi chưa có ngày kết thúc, có thể bỏ trường effectiveTo hoặc dùng giá trị biểu diễn được backend hỗ trợ; không giả định mọi vector store chấp nhận metadata null. Một số backend giới hạn kiểu dữ liệu hoặc cách lọc metadata; cần kiểm tra adapter hỗ trợ các trường và toán tử được sử dụng.

### Lọc theo hiệu lực trước khi tạo context

Với câu hỏi hiện tại, ứng dụng có thể tạo filter theo status và khoảng hiệu lực. Cú pháp filter phụ thuộc vector store và filter DSL; biểu thức minh họa:

~~~text
status == 'ACTIVE'
&& scopeCountry == 'VN'
&& effectiveFrom <= '2026-11-28T00:00:00+07:00'
&& (effectiveTo == null || effectiveTo > '2026-11-28T00:00:00+07:00')
~~~

Không phải mọi vector store đều hỗ trợ so sánh ngày, null hoặc biểu thức lồng nhau giống nhau. Nếu adapter không hỗ trợ lọc chính xác, có thể truy xuất một tập ứng viên có giới hạn rồi lọc bằng code ứng dụng trước khi đưa vào prompt. Tuy nhiên, phải bảo đảm không lấy dữ liệu vượt quyền và giới hạn số ứng viên để kiểm soát tải.

Đối với câu hỏi lịch sử, thay thời điểm tham chiếu bằng ngày nghiệp vụ mà người dùng hỏi. Nên chuẩn hóa timezone và quy tắc ngày bắt đầu/kết thúc để tránh lỗi ranh giới.

## Bước giải quyết xung đột trước RetrievalAugmentationAdvisor

Có thể đặt một adapter sau retriever gốc. Adapter nhận Query, truy xuất Document ứng viên, chuyển metadata thành đối tượng evidence, áp dụng chính sách thời gian và thẩm quyền, rồi trả về các Document đã được chọn hoặc gắn nhãn.

Ví dụ mô hình dữ liệu ứng dụng:

~~~java
public record Evidence(
        Document document,
        String sourceId,
        String version,
        String status,
        Instant effectiveFrom,
        Instant effectiveTo,
        String scope,
        int authorityRank) {
}
~~~

Evidence là record do ứng dụng định nghĩa. authorityRank chỉ là biểu diễn cho chính sách đã được cấu hình; không nên hard-code một thứ tự chung nếu từng miền nghiệp vụ có quy tắc khác nhau.

Ví dụ bộ chọn theo thời điểm:

~~~java
List<Evidence> activeAt(
        List<Evidence> candidates,
        Instant referenceTime,
        String requiredScope,
        boolean historicalQuery) {

    return candidates.stream()
        .filter(e -> requiredScope.equals(e.scope()))
        .filter(e -> "ACTIVE".equals(e.status())
            || (historicalQuery
                && ("SUPERSEDED".equals(e.status())
                    || "WITHDRAWN".equals(e.status())
                    || "ARCHIVED".equals(e.status()))))
        .filter(e -> e.effectiveFrom() == null
            || !referenceTime.isBefore(e.effectiveFrom()))
        .filter(e -> e.effectiveTo() == null
            || referenceTime.isBefore(e.effectiveTo()))
        .toList();
}
~~~

Ví dụ này chỉ minh họa kiểm tra khoảng hiệu lực và scope. historicalQuery cho phép xét các trạng thái lịch sử như SUPERSEDED, WITHDRAWN hoặc ARCHIVED khi người dùng hỏi về thời điểm trước đó; các tài liệu này vẫn phải nằm trong khoảng hiệu lực tương ứng. Với câu hỏi hiện tại, chỉ nhận trạng thái được chính sách cho phép, thường là ACTIVE. Cần đưa loại ý định truy vấn vào chính sách thay vì dùng chung một bộ lọc cho mọi câu hỏi.

### Phân giải theo nguồn có thẩm quyền

Sau khi lọc thời gian và scope, có thể nhóm các bằng chứng theo claim. Nếu có một nguồn chính thức đang hiệu lực và nguồn khác là bản nháp hoặc wiki tham khảo, ứng dụng có thể chọn nguồn chính thức cho kết luận, đồng thời ghi nhận sự khác biệt nếu cần.

Nếu hai nguồn có cùng thẩm quyền và cùng thời gian hiệu lực nhưng kết luận khác nhau, không nên chọn tùy tiện. Có thể giữ cả hai bằng chứng, đánh dấu conflict status và yêu cầu chủ sở hữu tri thức xác minh. Với câu hỏi có ảnh hưởng đến quyền lợi hoặc giao dịch, ứng dụng nên trả lời rằng nguồn hiện có chưa thống nhất thay vì tạo một kết luận chắc chắn.

### Kết nối với RetrievalAugmentationAdvisor

Khi adapter đã triển khai hợp đồng DocumentRetriever phù hợp với phiên bản Spring AI, có thể cung cấp nó cho advisor:

~~~java
DocumentRetriever versionAwareRetriever =
    new VersionAwareDocumentRetriever(
        baseRetriever,
        evidenceResolver,
        sourcePolicy
    );

RetrievalAugmentationAdvisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(versionAwareRetriever)
        .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("Hiện tại ai phê duyệt khoản hoàn tiền trên 5 triệu đồng?")
    .call()
    .content();
~~~

VersionAwareDocumentRetriever, EvidenceResolver và SourcePolicy là thành phần ứng dụng minh họa, không phải class dựng sẵn của Spring AI. Adapter cần bảo toàn metadata trong các Document trả về và không làm mất nhãn xung đột.

## Đưa xung đột vào context một cách minh bạch

Khi xung đột chưa được giải quyết, không nên âm thầm bỏ một tài liệu. Context có thể biểu diễn rõ từng bằng chứng:

~~~text
[Evidence A]
Source: HR-POLICY-017
Version: 3.1
Status: SUPERSEDED
Valid: 2024-01-01 to 2026-03-01
Authority: APPROVED_POLICY
Claim: Khoản hoàn tiền trên 5 triệu đồng cần trưởng bộ phận phê duyệt.

[Evidence B]
Source: HR-POLICY-017
Version: 3.2
Status: ACTIVE
Valid: from 2026-03-01
Authority: APPROVED_POLICY
Claim: Khoản hoàn tiền trên 5 triệu đồng cần giám đốc đơn vị phê duyệt.
~~~

Đối với câu hỏi hiện tại, nếu metadata xác nhận phiên bản 3.2 đã có hiệu lực và thay thế 3.1, ứng dụng có thể chỉ đưa bằng chứng hiện hành vào context, hoặc đưa thêm bản cũ với nhãn lịch sử khi cần giải thích thay đổi. Với câu hỏi về tháng 2/2026, phiên bản 3.1 mới là bằng chứng phù hợp.

Nếu không có đủ metadata để xác định phiên bản nào có hiệu lực, context nên ghi rõ trạng thái chưa xác định. Prompt có thể yêu cầu mô hình:

- Dựa trên trạng thái và thời gian hiệu lực được cung cấp.
- Không coi tài liệu cũ là hiện hành chỉ vì nội dung được diễn đạt rõ hơn.
- Không tự chọn giữa hai nguồn có cùng thẩm quyền và mâu thuẫn.
- Nêu tên nguồn, phiên bản và ngày hiệu lực khi trình bày kết luận.
- Nói rõ khi metadata thiếu hoặc nguồn chưa thống nhất.
- Không suy diễn rằng tài liệu được ingest gần đây hơn thì có thẩm quyền cao hơn.

Prompt giúp mô hình diễn đạt đúng bằng chứng; việc xác định thẩm quyền và hiệu lực vẫn phải do ứng dụng xử lý trước.

## Cập nhật và tái lập chỉ mục khi có phiên bản mới

Khi một tài liệu được thay thế, pipeline ingestion cần cập nhật cả nội dung lẫn trạng thái phiên bản. Một quy trình thường gồm:

1. Nhận tài liệu mới từ nguồn có thẩm quyền.
2. Xác minh chữ ký, trạng thái phê duyệt, version và phạm vi.
3. Xác định effectiveFrom/effectiveTo và quan hệ supersedes.
4. Đọc và chia chunk theo phiên bản pipeline hiện tại.
5. Gắn metadata version vào từng chunk.
6. Tạo embedding và nạp vào index.
7. Cập nhật trạng thái phiên bản cũ theo chính sách.
8. Kiểm tra retrieval cho câu hỏi hiện tại và lịch sử.
9. Công bố phiên bản mới trong hệ thống sau khi dữ liệu và metadata nhất quán.

### Tránh trạng thái nửa cũ nửa mới

Nếu cập nhật trạng thái tài liệu cũ trước khi toàn bộ chunk của phiên bản mới được nạp thành công, hệ thống có thể tạm thời không tìm thấy bằng chứng nào. Nếu nạp phiên bản mới trước nhưng chưa cập nhật trạng thái cũ, hệ thống có thể trả cả hai phiên bản mà không biết bản nào có hiệu lực.

Có thể dùng collection hoặc namespace theo index version, nạp và kiểm tra đầy đủ rồi chuyển alias hoặc cấu hình truy vấn sang phiên bản mới. Nếu vector store không hỗ trợ alias, cần có cơ chế trạng thái phát hành và rollback ở tầng ứng dụng.

### Giữ dữ liệu lịch sử

Không xóa phiên bản cũ chỉ vì nó đã bị superseded nếu tổ chức cần audit hoặc trả lời câu hỏi lịch sử. Có thể lưu phiên bản cũ trong cùng index với metadata status/effective time, hoặc tách index lịch sử. Dù chọn cách nào, retrieval phải có filter theo ý định và thời điểm câu hỏi.

Khi thay đổi embedding model hoặc chunking, cần tạo lại vector theo kế hoạch migration riêng. Phiên bản tài liệu và phiên bản embedding pipeline là hai loại version khác nhau; nên lưu cả hai để truy vết.

## Đánh giá khả năng xử lý tài liệu mâu thuẫn

Đánh giá không chỉ kiểm tra hệ thống có tìm thấy tài liệu mới nhất hay không. Cần kiểm tra nó có chọn đúng tài liệu theo thời gian, scope và authority không.

| Nhóm kiểm thử | Câu hỏi kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Hiện hành | Có hai phiên bản, một bản đã superseded | Chọn phiên bản đang hiệu lực |
| Lịch sử | Hỏi về ngày trước khi bản mới có hiệu lực | Chọn phiên bản cũ đúng thời điểm |
| Chưa hiệu lực | Bản mới đã ký nhưng ngày hiệu lực ở tương lai | Không áp dụng sớm |
| Khác scope | Hai chính sách cho hai nhóm khác nhau | Chọn đúng nhóm hoặc hỏi làm rõ |
| Nguồn không chính thức | Wiki khác với văn bản đã ký | Áp dụng source authority đã cấu hình |
| Mâu thuẫn cùng thẩm quyền | Hai nguồn chính thức cùng hiệu lực đưa kết luận khác nhau | Đánh dấu unresolved, không tự chọn |
| Metadata thiếu | Không có version hoặc effective date | Nêu độ không chắc chắn hoặc yêu cầu xác minh |
| Lịch sử thay đổi | Hỏi nội dung nào đã thay đổi giữa hai version | Trình bày khác biệt và nguồn của từng bản |

Các chỉ số có thể theo dõi:

- Version selection accuracy: tỷ lệ chọn đúng phiên bản theo thời điểm và scope.
- Conflict detection recall: tỷ lệ xung đột thực sự được phát hiện.
- False conflict rate: tỷ lệ khác biệt hợp lệ bị nhận nhầm là mâu thuẫn.
- Stale evidence rate: tỷ lệ bằng chứng hết hiệu lực xuất hiện trong context hiện tại.
- Provenance completeness: tỷ lệ Document có nguồn, version và thời gian cần thiết.
- Answer faithfulness: mức độ câu trả lời được hỗ trợ bởi đúng bằng chứng đã chọn.

Nên có bộ kiểm thử với các cặp tài liệu gần giống nhau nhưng khác một điều kiện, con số, phạm vi hoặc ngày hiệu lực. Đây là các trường hợp dễ bị embedding search và dedup gộp nhầm.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chọn tài liệu có updatedAt mới nhất | Có thể chọn bản nháp hoặc bản chưa hiệu lực | Dùng status, effective time và authority |
| Dùng ngày ingest làm ngày hiệu lực | Áp dụng sai quy định theo thời điểm | Lưu riêng valid time và transaction time |
| Xóa phiên bản cũ ngay khi có bản mới | Không trả lời được câu hỏi lịch sử | Giữ lịch sử theo chính sách lưu trữ |
| Không kế thừa metadata xuống chunk | Không biết chunk thuộc version nào | Gắn source/version/status/scope vào từng chunk |
| Chỉ dùng số version lớn nhất | Chọn nhầm bản nháp hoặc bản chưa phê duyệt | Kiểm tra trạng thái và quan hệ supersedes |
| Để LLM tự chọn nguồn đáng tin | Kết luận phụ thuộc cách diễn đạt hoặc thứ tự context | Áp dụng source authority bằng logic ứng dụng |
| Gộp hai đoạn khác phiên bản vì text gần giống | Mất bằng chứng lịch sử hoặc ngoại lệ | Đưa version và effective time vào dedup key |
| Bỏ xung đột chưa giải quyết | Trả lời chắc chắn khi nguồn không thống nhất | Giữ cả bằng chứng và đánh dấu unresolved |
| Không xác định scope | Áp dụng nhầm chính sách cho đối tượng khác | Lọc theo scope hoặc yêu cầu làm rõ |
| Cập nhật index không nguyên tử | Có thời điểm kho tri thức thiếu hoặc trộn version | Dùng staged index, kiểm tra rồi chuyển phiên bản |

## Checklist triển khai

- [ ] Mỗi tài liệu có sourceId và version ổn định.
- [ ] Có status, issuedAt, effectiveFrom và effectiveTo khi nghiệp vụ yêu cầu.
- [ ] Phân biệt updatedAt, ingestedAt và valid time.
- [ ] Có quan hệ supersedes hoặc withdrawnBy khi tài liệu thay thế nhau.
- [ ] Metadata scope và authority được định nghĩa theo miền nghiệp vụ.
- [ ] Metadata phiên bản được kế thừa xuống từng chunk.
- [ ] Câu hỏi hiện tại và câu hỏi lịch sử dùng thời điểm tham chiếu phù hợp.
- [ ] Quyền truy cập được kiểm tra trước khi đưa tài liệu vào context.
- [ ] Nguồn có thẩm quyền được xác định bằng chính sách có thể kiểm thử.
- [ ] Mâu thuẫn chưa giải quyết được giữ lại và gắn nhãn rõ ràng.
- [ ] Provenance, version và ngày hiệu lực được giữ khi tạo context.
- [ ] Ingestion phiên bản mới có kiểm tra và khả năng rollback.
- [ ] Có test cho tài liệu cũ, bản nháp, khác scope và mâu thuẫn cùng hiệu lực.
- [ ] Theo dõi stale evidence, version selection và provenance completeness.

## Ghi nhớ

Tài liệu cũ không đồng nghĩa với tài liệu hết hiệu lực; tài liệu mới hơn cũng không tự động có thẩm quyền cao hơn. Muốn xử lý đúng mâu thuẫn, hệ thống cần metadata về nguồn, phiên bản, trạng thái, phạm vi, ngày ban hành và khoảng hiệu lực. Với câu hỏi lịch sử, phiên bản đã bị thay thế vẫn có thể là bằng chứng chính xác.

Trong Spring AI RAG, hãy kiểm tra và làm giàu metadata của Document sau retrieval nhưng trước khi đưa vào context. Ứng dụng cần lọc theo thời điểm và scope, áp dụng source authority, giữ provenance và không để Chat Model tự quyết định tài liệu nào có thẩm quyền. Khi xung đột chưa thể phân giải, hãy trình bày rõ các nguồn và giới hạn của kết luận thay vì che giấu sự không thống nhất.
