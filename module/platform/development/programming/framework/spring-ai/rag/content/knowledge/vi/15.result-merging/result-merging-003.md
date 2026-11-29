# Định nghĩa tài liệu trùng theo ID hoặc nội dung

Trong pipeline Retrieval-Augmented Generation (RAG), cùng một nội dung có thể xuất hiện nhiều lần: một tệp được nạp lại, một tài liệu được chia sẻ ở nhiều thư mục, hai nguồn chứa cùng quy định, hoặc nhiều truy vấn tìm thấy cùng một chunk. Nếu hệ thống không nhận diện các trường hợp này, vector store có thể chứa bản ghi dư thừa và bước ghép kết quả có thể đưa cùng một bằng chứng vào context nhiều lần. Tuy nhiên, gộp mọi bản ghi có nội dung giống nhau cũng có thể làm mất nguồn trích dẫn, phiên bản, phạm vi quyền hoặc khác biệt nghiệp vụ.

Trong module **SPRING_AI_RAG**, cần định nghĩa rõ “trùng” theo mục đích của từng bước. Trùng ID thường biểu thị cùng một thực thể được quản lý trong index; trùng nội dung biểu thị hai bản ghi có phần văn bản giống nhau theo một quy tắc chuẩn hóa; gần trùng biểu thị nội dung tương tự nhưng không hoàn toàn giống. Ba trường hợp này không thể xử lý bằng cùng một phép so sánh.

Mục tiêu của deduplication là giảm bản ghi hoặc đoạn context dư thừa mà vẫn giữ đủ bằng chứng, provenance, phiên bản và quyền truy cập để hệ thống truy xuất và dẫn nguồn chính xác.

## 1. Vì sao cần một định nghĩa trùng rõ ràng?

Một kho tri thức có thể nhận cùng một tài liệu qua nhiều lần ingestion hoặc nhiều nguồn. Ví dụ, quy định nghỉ phép được lưu ở thư mục Nhân sự, gửi qua email và đăng trên cổng nội bộ. Ba bản sao có thể có nội dung giống nhau nhưng tên tệp, URI, thời điểm cập nhật và quyền truy cập khác nhau.

Nếu mỗi bản sao đều được chia chunk và embedding, vector store có thể chứa nhiều vector tương tự. Khi tìm kiếm, top K kết quả có thể bị chiếm bởi các bản sao của cùng một đoạn. Điều này làm giảm độ đa dạng của bằng chứng và lãng phí token context.

Ngược lại, nếu hệ thống gộp quá mạnh, các khác biệt có ý nghĩa có thể bị xóa:

- Hai phiên bản chính sách có nội dung gần giống nhưng khác ngày hiệu lực.
- Hai tài liệu có cùng phần hướng dẫn chung nhưng áp dụng cho tenant khác nhau.
- Hai nguồn trích cùng một đoạn nhưng có mức thẩm quyền hoặc trạng thái phê duyệt khác nhau.
- Hai chunk có nội dung giống nhau nhưng một chunk thuộc tài liệu công khai, chunk còn lại thuộc tài liệu hạn chế.
- Hai đoạn mã giống nhau nhưng nằm trong hai phiên bản phần mềm khác nhau.

Vì vậy, định nghĩa trùng phải trả lời được ba câu hỏi:

1. Hai bản ghi có đại diện cho cùng một thực thể trong vòng đời dữ liệu hay không?
2. Nội dung của chúng có giống nhau theo quy tắc so sánh nào?
3. Nếu gộp chúng để tìm kiếm hoặc dựng context, thông tin nguồn và quyền nào phải được giữ?

## 2. Phân biệt trùng ID, trùng nội dung và gần trùng

Có thể chia thành ba mức chính:

| Loại | Tiêu chí | Ví dụ | Cách xử lý thường dùng |
|---|---|---|---|
| Trùng ID | Cùng định danh bản ghi trong cùng phạm vi quản lý | Cùng chunk ID được gửi lại khi retry | Upsert hoặc cập nhật bản ghi theo quy tắc vòng đời |
| Trùng nội dung chính xác | Nội dung giống nhau sau chuẩn hóa đã định nghĩa | Hai tệp có cùng văn bản, khác tên tệp | Gộp bản ghi tìm kiếm hoặc giữ một nội dung chuẩn cùng nhiều nguồn |
| Gần trùng | Nội dung tương tự nhưng có khác biệt | Hai phiên bản hướng dẫn chỉ thay một đoạn | Gom nhóm để xem xét, giữ riêng nếu khác biệt có ý nghĩa |

Không nên dùng từ “duplicate” mà không chỉ rõ đang nói đến bản ghi, tài liệu nguồn, chunk hay nội dung. Hai Document có thể có ID khác nhau nhưng nội dung giống nhau. Ngược lại, một ID có thể được dùng lại cho phiên bản mới nếu hệ thống định nghĩa thao tác đó là cập nhật; khi ấy đây là cùng một định danh logic nhưng không phải cùng nội dung.

Cũng cần phân biệt deduplication ở hai thời điểm:

- **Ingestion deduplication:** ngăn hoặc kiểm soát việc nạp lại tài liệu và chunk đã tồn tại.
- **Retrieval/result deduplication:** loại các kết quả lặp xuất hiện khi nhiều truy vấn hoặc nhiều retriever cùng tìm thấy một bằng chứng.

Hai bước có mục tiêu khác nhau. Ingestion dedup quản lý dữ liệu lưu trữ; result dedup quản lý tập bằng chứng của một request. Một hệ thống có thể cần cả hai.

## 3. Trùng theo ID: định danh cùng một bản ghi

ID là khóa nhận diện một Document hoặc chunk trong hệ thống. Nếu hai lần ghi có cùng ID trong cùng collection hoặc namespace, backend thường xem chúng là cùng một bản ghi logic. Tùy vector store, thao tác có thể tạo mới, ghi đè, upsert hoặc báo lỗi khi ID đã tồn tại.

Một ID ổn định hữu ích cho:

- Retry một batch sau timeout mà không tạo bản ghi mới ngoài ý muốn.
- Cập nhật nội dung của một chunk đã biết.
- Xóa đúng các chunk thuộc tài liệu hoặc phiên bản cần thu hồi.
- Đối soát số lượng sau ingestion.
- Truy nguyên kết quả retrieval về nguồn ban đầu.

ID cần có phạm vi duy nhất rõ ràng. Một cấu trúc định danh khái niệm có thể gồm:

~~~text
tenant_id
  + source_system
  + document_id
  + document_version
  + chunk_index
~~~

Ví dụ:

~~~text
tenant-42:hr-portal:leave-policy:v3:chunk-0012
~~~

Đây chỉ là một quy ước minh họa. Hệ thống có thể dùng UUID hoặc khóa đã băm thay cho chuỗi ghép. Điều quan trọng là ID không va chạm giữa tenant, nguồn, phiên bản và chunk.

### Cùng ID có nghĩa là cập nhật hay xung đột?

Cần định nghĩa rõ semantics:

- Nếu cùng ID và cùng content hash, đây có thể là lần ghi lặp của cùng dữ liệu.
- Nếu cùng ID nhưng content hash khác, đây có thể là cập nhật nội dung hoặc xung đột định danh.
- Nếu cùng ID xuất hiện trong hai tenant hoặc namespace khác nhau, phải xem phạm vi uniqueness của backend và thiết kế ID.
- Nếu ID được tạo lại mỗi lần ingestion, retry có thể sinh bản ghi dư thừa dù nội dung không đổi.

Không nên âm thầm ghi đè khi cùng ID nhưng nội dung khác nếu pipeline không có quy tắc cập nhật phiên bản. Hãy ghi nhận xung đột, kiểm tra document version hoặc source revision rồi mới quyết định cập nhật.

## 4. Trùng theo nội dung: so sánh bằng fingerprint

Khi ID khác nhau, hệ thống có thể so sánh nội dung để xác định bản sao chính xác. Một cách phổ biến là tạo fingerprint (dấu vân tay nội dung) từ văn bản đã chuẩn hóa rồi băm bằng thuật toán như SHA-256.

Quy trình khái quát:

~~~text
Văn bản gốc
    |
    v
Chuẩn hóa theo quy tắc
    |
    v
Chuỗi văn bản chuẩn
    |
    v
SHA-256
    |
    v
Content fingerprint
~~~

Nếu hai chuỗi chuẩn hóa giống hệt nhau, hash của chúng sẽ giống nhau với xác suất va chạm cực thấp. Trong trường hợp cần bảo đảm tuyệt đối, sau khi hash trùng có thể so sánh lại chuỗi chuẩn hóa trước khi kết luận nội dung giống hệt.

Ví dụ, hai tệp có khác biệt về xuống dòng và khoảng trắng:

~~~text
Nguồn A:
Quản lý trực tiếp phê duyệt yêu cầu nghỉ phép.

Nguồn B:
Quản lý trực tiếp phê duyệt yêu cầu nghỉ phép.
~~~

Nếu quy tắc chuẩn hóa bỏ khác biệt xuống dòng và khoảng trắng thừa, hai nội dung có thể có cùng fingerprint.

Fingerprint giúp phát hiện bản sao chính xác mà không cần so sánh từng cặp văn bản dài. Nó cũng có thể dùng để tránh tạo embedding lại cho nội dung không đổi, nếu chính sách và vòng đời dữ liệu cho phép tái sử dụng vector.

## 5. Chuẩn hóa nội dung trước khi tạo fingerprint

Hash chỉ phản ánh chính xác chuỗi đầu vào. Hai văn bản có ý nghĩa giống nhau nhưng khác cách mã hóa có thể tạo hash khác nhau. Vì vậy, cần xác định quy tắc chuẩn hóa trước khi băm.

Các thao tác thường có thể cân nhắc:

- Chuẩn hóa Unicode về một dạng nhất quán, chẳng hạn NFC.
- Chuẩn hóa kiểu xuống dòng CRLF và LF.
- Loại khoảng trắng thừa ở đầu/cuối dòng.
- Chuẩn hóa chuỗi nhiều khoảng trắng nếu loại tài liệu cho phép.
- Loại phần header/footer lặp đã được nhận diện chắc chắn.
- Chuẩn hóa định dạng trích xuất nếu bộ đọc tạo ra khác biệt không có ý nghĩa.

Không nên áp dụng một bộ chuẩn hóa mất thông tin cho mọi loại nội dung. Những chi tiết sau có thể làm thay đổi ý nghĩa:

- Dấu câu trong mã nguồn, biểu thức hoặc định danh.
- Dấu tiếng Việt và ký tự Unicode.
- Số thập phân, đơn vị, dấu âm và dấu phân tách hàng nghìn.
- Từ phủ định như “không”, “chưa” hoặc “ngoại trừ”.
- Thứ tự các bước hoặc các dòng trong bảng.
- Chữ hoa/chữ thường trong mã, tên biến, mã sản phẩm hoặc ID.
- Ngày hiệu lực và phiên bản của quy định.

Ví dụ, không nên loại dấu tiếng Việt hoặc xóa dấu câu một cách tùy tiện rồi coi hai văn bản là giống nhau. Việc chuẩn hóa phải phù hợp với loại dữ liệu và mục tiêu so sánh.

Nên duy trì hai dạng:

1. **Original content:** nội dung gốc dùng để trích dẫn, hiển thị và kiểm chứng.
2. **Normalized content:** nội dung được chuẩn hóa theo một phiên bản quy tắc để tính fingerprint.

Không thay thế nội dung gốc bằng chuỗi đã chuẩn hóa. Nếu quy tắc chuẩn hóa thay đổi, cần lưu phiên bản normalizer để có thể tính lại fingerprint nhất quán.

## 6. Chọn phạm vi của content hash

Hash có thể được tạo ở cấp tài liệu hoặc cấp chunk. Hai cấp này giải quyết vấn đề khác nhau.

**Document content hash** giúp nhận diện hai bản sao toàn tài liệu. Nó phù hợp để phát hiện cùng một file hoặc nội dung nguồn được nạp qua nhiều đường.

**Chunk content hash** giúp nhận diện các đoạn giống nhau sau khi chia nhỏ. Nó hữu ích khi tài liệu có phần nội dung lặp hoặc nhiều nguồn chia sẻ cùng một đoạn.

Một bản ghi fingerprint có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| document_id | ID tài liệu trong hệ thống |
| document_version | Phiên bản nguồn |
| chunk_id | ID chunk |
| content_hash | Hash của nội dung chuẩn hóa |
| normalizer_version | Phiên bản quy tắc chuẩn hóa |
| content_length | Độ dài nội dung sau chuẩn hóa |
| language | Ngôn ngữ nếu được xác định |
| source_revision | Revision hoặc thời điểm nguồn cập nhật |

Không nên chỉ dùng content hash làm ID duy nhất cho mọi mục đích. Hai tài liệu có cùng nội dung nhưng thuộc hai tenant, hai nguồn có thẩm quyền khác nhau hoặc hai phạm vi ACL khác nhau vẫn có thể cần được quản lý riêng.

Một cách an toàn là giữ ID nghiệp vụ làm định danh bản ghi và dùng content hash làm thuộc tính phát hiện trùng. Hai trường này có trách nhiệm khác nhau.

## 7. Cùng nội dung nhưng khác nguồn: giữ provenance

Một đoạn văn có thể xuất hiện trong nhiều nguồn. Ví dụ, một quy định được đăng trên cổng nội bộ và được trích lại trong tài liệu hướng dẫn của phòng ban. Nếu chỉ giữ một bản ghi mà xóa mọi thông tin nguồn còn lại, hệ thống có thể mất khả năng dẫn nguồn phù hợp với người dùng hoặc mất căn cứ xác định nguồn nào là bản chính thức.

Nên phân biệt:

- **Canonical content:** một bản nội dung chuẩn được dùng để tránh lặp trong context.
- **Provenance:** danh sách nguồn, vị trí và phiên bản đã chứa nội dung đó.
- **Authority:** mức thẩm quyền hoặc độ tin cậy của từng nguồn.
- **Access scope:** tenant, nhóm và chính sách truy cập của từng nguồn.

Ví dụ, hai bản ghi có cùng nội dung:

| Thuộc tính | Nguồn A | Nguồn B |
|---|---|---|
| Nội dung | Giống nhau | Giống nhau |
| Nguồn | Cổng chính sách nhân sự | Sổ tay phòng ban |
| Trạng thái | Chính thức, hiện hành | Bản tham khảo |
| Trang/mục | Mục 4.2 | Trang 12 |
| Quyền | Toàn công ty | Nhóm HR |

Hệ thống có thể chỉ đưa nội dung một lần vào context, nhưng cần giữ provenance để dẫn nguồn đúng. Nếu người hỏi không có quyền xem nguồn B, không được tiết lộ metadata của nguồn B chỉ vì nội dung trùng với nguồn A. Tập provenance được hiển thị phải được lọc theo quyền hiện tại.

Với nguồn có thẩm quyền khác nhau, nên giữ thông tin xếp hạng nguồn. Không nên mặc định nguồn được nạp trước là nguồn chính thức hoặc nguồn nào có nhiều bản sao hơn thì đáng tin hơn.

## 8. Không gộp nhầm các phiên bản khác nhau

Hai tài liệu có thể giống nhau phần lớn nhưng khác ngày hiệu lực, hạn mức, điều kiện hoặc một câu ngoại lệ. Những khác biệt nhỏ này có thể quyết định câu trả lời.

Ví dụ:

~~~text
Phiên bản 2:
Nhân viên được làm việc từ xa tối đa 6 ngày mỗi tháng.

Phiên bản 3:
Nhân viên được làm việc từ xa tối đa 8 ngày mỗi tháng.
~~~

Hai nội dung có mức tương đồng cao nhưng không thể xem là bản sao. Nếu hệ thống gộp chúng thành một chunk đại diện, mô hình có thể lấy sai hạn mức.

Nên quản lý các thuộc tính:

- document version hoặc revision.
- effective_from và effective_to.
- publication status hoặc trạng thái phê duyệt.
- source updated_at và thời điểm ingestion.
- trạng thái hiện hành hoặc đã bị thay thế.

Khi fingerprint khác nhau, giữ riêng các phiên bản. Khi fingerprint giống nhau nhưng version khác nhau, vẫn cần giữ metadata vòng đời và quyết định phiên bản nào được truy xuất. Nếu hai phiên bản có cùng nội dung nhưng khác thời gian hiệu lực, nội dung có thể giống nhưng ý nghĩa áp dụng theo thời gian khác nhau.

Có thể lưu bản cũ để audit hoặc truy vấn lịch sử, nhưng truy vấn mặc định phải lọc phiên bản hiện hành theo chính sách nghiệp vụ. Không xóa phiên bản cũ chỉ vì nó không còn hiện hành nếu hệ thống cần khả năng kiểm toán.

## 9. Gần trùng: nhận diện nội dung tương tự

Exact duplicate dựa trên hash chỉ phát hiện nội dung giống nhau sau chuẩn hóa. Trong thực tế, có nhiều đoạn gần giống nhưng khác một số câu, con số hoặc cách diễn đạt. Có thể dùng kỹ thuật near-duplicate để phát hiện các nhóm này.

Một số phương pháp:

- **Shingling:** chia văn bản thành các chuỗi token hoặc từ liên tiếp rồi so sánh mức giao nhau.
- **MinHash:** ước lượng độ tương đồng giữa các tập shingle với chi phí thấp hơn so sánh đầy đủ.
- **SimHash:** tạo fingerprint gần nhau cho văn bản có nội dung tương tự.
- **Embedding similarity:** so sánh vector ngữ nghĩa để tìm các đoạn gần nghĩa.

Các phương pháp này có mục tiêu và độ nhạy khác nhau. Embedding similarity có thể xem hai câu diễn đạt khác nhau là gần nhau dù không phải bản sao. Đây là đặc tính hữu ích cho semantic retrieval nhưng nguy hiểm nếu dùng trực tiếp để xóa hoặc gộp dữ liệu.

### Đặt ngưỡng gần trùng

Giả sử dùng một điểm tương đồng trong khoảng 0 đến 1. Một hệ thống có thể thử các dải:

| Điểm tương đồng minh họa | Cách diễn giải | Hành động đề xuất |
|---:|---|---|
| Rất cao | Có khả năng là bản sao hoặc chỉ khác định dạng | So sánh nội dung và metadata trước khi gộp |
| Trung bình đến cao | Có thể cùng chủ đề hoặc cùng mẫu nội dung | Gom nhóm để xem xét hoặc rerank |
| Thấp | Ít bằng chứng cho thấy là bản sao | Giữ riêng |

Không có ngưỡng chung cho mọi model, ngôn ngữ và loại tài liệu. Ngưỡng phải được hiệu chỉnh bằng tập cặp văn bản đã gắn nhãn trùng/không trùng. Với nội dung pháp lý, tài chính, bảo mật hoặc chính sách, không nên tự động gộp gần trùng nếu chưa xác minh các khác biệt có ý nghĩa.

Near-duplicate detection nên tạo tín hiệu hỗ trợ kiểm tra, không tự động xóa dữ liệu. Một thay đổi nhỏ trong số tiền, ngày tháng, điều kiện hoặc từ phủ định có thể làm hai đoạn trở thành hai quy tắc khác nhau.

## 10. Dedup ở bước ingestion

Dedup trước khi ghi giúp giảm số embedding và vector không cần thiết. Tuy nhiên, nên thực hiện ở cả cấp tài liệu và cấp chunk.

Pipeline tham khảo:

~~~text
Nguồn tài liệu
    |
    v
Đọc và trích xuất
    |
    v
Chuẩn hóa có kiểm soát
    |
    v
Tạo document fingerprint
    |
    +---- Trùng tài liệu đã biết?
    |          |
    |          +---- Có: kiểm tra version và provenance
    |          |
    |          +---- Không: tiếp tục
    |
    v
Chia thành chunk
    |
    v
Tạo chunk ID và content hash
    |
    v
Dedup theo ID / hash trong đúng phạm vi
    |
    v
Embedding các chunk cần lập chỉ mục
    |
    v
Ghi vector và metadata
~~~

Một thứ tự xử lý thực tế:

1. Xác thực nguồn và quyền nạp dữ liệu.
2. Xác định document ID, version và tenant.
3. Tính hash tài liệu sau chuẩn hóa.
4. So sánh với registry hoặc ledger hiện có.
5. Nếu cùng ID và cùng hash, đánh dấu ingestion không thay đổi và bỏ qua embedding lại nếu chính sách cho phép.
6. Nếu ID giống nhưng hash khác, xử lý như cập nhật hoặc xung đột theo quy tắc version.
7. Nếu ID khác nhưng hash giống, ghi nhận quan hệ nguồn trùng; quyết định có tái sử dụng canonical content hay không.
8. Chia tài liệu thành chunk, tính hash từng chunk và kiểm tra trùng trong phạm vi thích hợp.
9. Ghi vector cùng metadata và provenance.

Không nên bỏ qua toàn bộ tài liệu chỉ vì hash tài liệu đã tồn tại nếu lần nạp mới mang thêm nguồn, ACL hoặc thông tin thẩm quyền cần được lưu. Có thể tái sử dụng embedding của nội dung nhưng vẫn cập nhật quan hệ provenance hoặc metadata trong một registry riêng.

## 11. Dedup kết quả khi ghép nhiều truy vấn

Trong query expansion, hybrid search hoặc nhiều retriever, cùng một chunk có thể xuất hiện trong nhiều danh sách kết quả. Đây là trường hợp result dedup.

Ví dụ:

~~~text
Truy vấn gốc:
- chunk-101, rank 1
- chunk-205, rank 2
- chunk-310, rank 3

Truy vấn mở rộng A:
- chunk-205, rank 1
- chunk-420, rank 2
- chunk-101, rank 3

Truy vấn mở rộng B:
- chunk-101, rank 1
- chunk-510, rank 2
~~~

Tập kết quả duy nhất gồm chunk-101, chunk-205, chunk-310, chunk-420 và chunk-510. Với mỗi chunk, cần giữ danh sách các truy vấn đã tìm thấy nó và thứ hạng tương ứng. Sau đó có thể dùng Reciprocal Rank Fusion hoặc một cơ chế xếp hạng phù hợp để hợp nhất.

Ở bước này, khóa dedup ưu tiên thường là chunk ID ổn định trong phạm vi index. Nếu ID khác nhau nhưng nội dung hash giống nhau, hệ thống có thể gộp nội dung trong context, nhưng cần giữ toàn bộ provenance được phép hiển thị.

Không nên chỉ loại trùng theo tiêu đề hoặc tên tệp. Hai tài liệu có cùng tên có thể là hai phiên bản khác nhau; hai chunk cùng tiêu đề có thể chứa điều kiện khác nhau.

## 12. Dedup không được vượt qua ranh giới ACL

Trong hệ thống multi-tenant, nội dung giống nhau không có nghĩa các bản ghi thuộc cùng phạm vi quyền. Một tài liệu công khai và một tài liệu nội bộ có thể chứa cùng một đoạn, nhưng metadata truy cập khác nhau.

Các quy tắc cần giữ:

- Tính uniqueness theo tenant hoặc security scope nếu chính sách yêu cầu cô lập.
- Không dùng một canonical record chung để làm lộ sự tồn tại của nguồn thuộc tenant khác.
- Áp dụng filter quyền trước khi trả kết quả cho bước hợp nhất.
- Không đưa metadata nguồn ngoài quyền vào provenance hiển thị.
- Không dùng hash hoặc similarity để suy ra người dùng có quyền xem bản ghi khác.
- Nếu chia sẻ embedding hoặc nội dung vật lý giữa tenant, cần thiết kế lớp tham chiếu và ACL độc lập, được kiểm thử kỹ.

Ví dụ, hai tenant có cùng một mẫu quy trình công khai. Hệ thống có thể lưu chung một bản nội dung vật lý nếu kiến trúc hỗ trợ, nhưng mỗi tenant vẫn phải có quan hệ sở hữu, chính sách truy cập và nguồn tham chiếu riêng. Nếu việc chia sẻ vật lý làm khó chứng minh cách ly dữ liệu, hãy giữ bản ghi riêng theo tenant.

Quyền truy cập phải được kiểm tra trước khi dedup kết quả được đưa sang reranker, cache, log hoặc context. Nếu lọc sau khi gộp, một bản ghi hợp lệ có thể mang theo provenance của một nguồn mà người dùng không được xem.

## 13. Triển khai fingerprint trong ứng dụng Java

Có thể dùng SHA-256 để tạo fingerprint từ chuỗi đã chuẩn hóa. Ví dụ sau là mã Java minh họa; quy tắc chuẩn hóa thực tế cần được thiết kế theo loại tài liệu:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;

public final class ContentFingerprint {

    private ContentFingerprint() {}

    public static String sha256(String content) {
        String normalized = normalize(content);

        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(
                normalized.getBytes(StandardCharsets.UTF_8)
            );

            StringBuilder result = new StringBuilder();
            for (byte value : hash) {
                result.append(String.format("%02x", value));
            }
            return result.toString();
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    private static String normalize(String content) {
        String nfc = Normalizer.normalize(content, Normalizer.Form.NFC);
        String lineNormalized = nfc.replace("\r\n", "\n")
                                    .replace('\r', '\n');

        return lineNormalized
            .lines()
            .map(String::strip)
            .filter(line -> !line.isEmpty())
            .collect(java.util.stream.Collectors.joining("\n"));
    }
}
~~~

Đoạn code loại dòng trống và khoảng trắng đầu/cuối dòng. Đây chỉ là một chính sách minh họa cho văn bản thông thường. Không nên áp dụng nguyên trạng cho mã nguồn, bảng hoặc tài liệu mà dòng trống và thụt lề có ý nghĩa. Trong ứng dụng thực tế, nên có normalizer theo loại tài liệu và lưu normalizer version cùng fingerprint.

### Tách ID và fingerprint trong metadata

Một Document trong Spring AI có nội dung và metadata. Tùy phiên bản, cách khởi tạo Document và thao tác metadata có thể khác nhau. Ứng dụng có thể lưu các thuộc tính khái niệm như:

~~~java
Map<String, Object> metadata = new HashMap<>();
metadata.put("document_id", documentId);
metadata.put("document_version", documentVersion);
metadata.put("chunk_id", chunkId);
metadata.put("content_hash", contentHash);
metadata.put("normalizer_version", "text-normalizer-v2");
metadata.put("tenant_id", tenantId);
metadata.put("source_uri", sourceUri);
~~~

ID của Document nên được quản lý theo quy ước ổn định của ứng dụng. Content hash là thuộc tính hỗ trợ so sánh; nó không tự thay thế document ID, chunk ID, tenant hoặc version.

Có thể xây dựng một registry riêng lưu mapping giữa content hash và các nguồn đã chứa nội dung đó. Registry giúp tái sử dụng embedding hoặc nhận diện bản sao mà không làm mất quan hệ nguồn.

## 14. Xử lý bản ghi trùng trong vector store

Khi đã xác định trùng, hành động cần phụ thuộc vào loại trùng và semantics của backend.

| Tình huống | Hành động phù hợp |
|---|---|
| Cùng ID, cùng hash | Xem là lần ghi lặp; không tạo bản sao mới |
| Cùng ID, khác hash | Kiểm tra cập nhật/version hoặc xung đột |
| Khác ID, cùng hash, cùng ACL và cùng vòng đời | Có thể dùng một nội dung chuẩn và lưu nhiều provenance |
| Khác ID, cùng hash, khác tenant hoặc ACL | Giữ ranh giới quyền; chỉ chia sẻ vật lý nếu kiến trúc bảo đảm cách ly |
| Gần trùng, khác ngày hoặc con số | Giữ riêng và xác minh khác biệt |
| Cùng nội dung, nguồn có thẩm quyền khác nhau | Giữ nguồn và trạng thái authority riêng |
| Kết quả lặp từ nhiều truy vấn | Gộp ứng viên theo chunk ID, giữ thứ hạng của từng truy vấn |

Không mặc định rằng phương thức add của mọi Spring AI VectorStore đều có cùng hành vi khi ID trùng. Một backend có thể upsert, backend khác có thể tạo bản ghi mới hoặc trả lỗi. Cần kiểm tra contract của implementation và kiểm thử trên đúng provider.

Nếu backend không hỗ trợ cập nhật theo ID ổn định, ứng dụng có thể cần adapter hoặc thao tác riêng của provider. Khi xóa bản ghi cũ, cần bảo đảm không xóa nội dung đang được tham chiếu bởi nguồn khác. Một canonical content có nhiều provenance cần cơ chế tham chiếu hoặc tombstone để chỉ xóa vật lý khi không còn nguồn hợp lệ nào cần nó.

## 15. Dẫn nguồn sau khi dedup

Dedup có thể giảm số đoạn trong context, nhưng không được làm mất khả năng dẫn nguồn. Nếu hai nguồn chứa cùng một đoạn, hệ thống nên chọn nguồn phù hợp theo trạng thái hiện hành, thẩm quyền và quyền của người hỏi.

Có thể áp dụng quy tắc:

1. Loại kết quả không được phép trước.
2. Nhóm các kết quả có cùng chunk ID hoặc content fingerprint theo phạm vi được phép.
3. Giữ danh sách provenance của các bản ghi trong nhóm.
4. Chọn nguồn đại diện theo chính sách đã định nghĩa.
5. Giữ thông tin các nguồn thay thế nếu chúng có thể hiển thị hợp lệ.
6. Tạo citation trỏ đến vị trí cụ thể của nguồn đại diện.
7. Không suy ra rằng hai nguồn tương đương về thẩm quyền chỉ vì nội dung giống nhau.

Nếu hai tài liệu cùng nội dung nhưng một tài liệu là chính sách đã phê duyệt và tài liệu kia là bản nháp, nguồn chính thức cần được ưu tiên. Nếu cả hai đều hợp lệ, có thể giữ nhiều citation hoặc chọn nguồn phù hợp với ngữ cảnh người dùng.

Khi gộp nhiều chunk giống nhau, không nên chỉ lưu một source URI duy nhất nếu điều đó làm mất khả năng kiểm toán. Một nhóm nội dung có thể giữ nhiều source reference, mỗi reference gồm document ID, version, trang, mục và thời điểm hiệu lực.

## 16. Theo dõi chất lượng dedup

Một cơ chế dedup quá yếu sẽ để lại nhiều bản sao. Một cơ chế quá mạnh có thể xóa nhầm bằng chứng. Cần theo dõi cả hiệu quả và sai lệch.

Các chỉ số hữu ích:

- Số tài liệu nguồn được kiểm tra.
- Số tài liệu trùng ID.
- Số tài liệu trùng exact content hash.
- Số chunk trùng theo hash.
- Số nhóm near-duplicate được phát hiện.
- Số bản ghi bị bỏ qua, cập nhật, gộp hoặc đưa vào review.
- Tỷ lệ bản ghi trùng xuất hiện trong top K trước dedup.
- Số ứng viên duy nhất còn lại sau dedup.
- Tỷ lệ false positive và false negative trên tập đánh giá.
- Dung lượng vector và chi phí embedding tiết kiệm được.
- Tỷ lệ citation bị mất hoặc thay đổi sau dedup.

Với near-duplicate, cần lấy mẫu thủ công để kiểm tra các cặp bị đánh dấu trùng và các cặp hệ thống bỏ sót. Đặc biệt kiểm tra cặp chỉ khác một con số, ngày tháng, từ phủ định, tenant hoặc trạng thái phiên bản.

Nên lưu log quyết định dedup với ID bản ghi, fingerprint, normalizer version, quy tắc được áp dụng và hành động cuối. Hạn chế ghi nội dung nhạy cảm đầy đủ vào log; có thể dùng ID, hash và metadata đã được kiểm soát.

## 17. Kiểm thử định nghĩa trùng

Một bộ kiểm thử cần bao phủ các trường hợp khác nhau:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Hai văn bản giống hệt từng ký tự | Exact duplicate |
| Hai văn bản chỉ khác CRLF/LF | Trùng nếu normalizer chuẩn hóa line ending |
| Hai văn bản khác khoảng trắng không có ý nghĩa | Trùng nếu chính sách chuẩn hóa cho phép |
| Hai văn bản khác dấu tiếng Việt | Không được tự động coi là trùng |
| Hai văn bản khác số tiền hoặc ngày hiệu lực | Không trùng |
| Hai văn bản khác từ phủ định | Không trùng |
| Hai chunk cùng nội dung nhưng khác nguồn | Có thể gộp nội dung context, vẫn giữ provenance |
| Hai chunk cùng nội dung nhưng khác ACL | Không làm mất ranh giới quyền |
| Cùng ID nhưng hash khác | Phát hiện update hoặc conflict |
| ID khác nhưng hash giống | Phát hiện exact content duplicate |
| Hai đoạn gần nghĩa nhưng khác điều kiện | Giữ riêng |
| Cùng chunk xuất hiện ở nhiều truy vấn | Chỉ đưa nội dung một lần vào context, giữ thứ hạng và nguồn |

Ngoài unit test cho normalizer và hash, cần integration test với vector store để xác minh hành vi khi ID trùng, upsert, delete và đọc lại. Cũng cần test retrieval để bảo đảm dedup không làm mất citation hoặc đưa metadata ngoài quyền vào response.

## 18. Quy trình lựa chọn và áp dụng quy tắc dedup

Khi đưa một nguồn tài liệu mới vào pipeline, có thể làm theo trình tự:

1. Xác định đơn vị cần nhận diện trùng: file, Document, chunk hay kết quả retrieval.
2. Xác định phạm vi uniqueness: toàn hệ thống, tenant, collection, namespace hoặc phiên bản.
3. Thiết kế ID ổn định theo document và chunk lifecycle.
4. Chọn quy tắc chuẩn hóa phù hợp với loại nội dung.
5. Tạo document hash và chunk hash, lưu normalizer version.
6. Xác định semantics khi cùng ID nhưng nội dung khác.
7. Xác định cách giữ provenance, authority, version và ACL khi nội dung trùng.
8. Chọn phương pháp near-duplicate nếu có nhu cầu và tạo tập đánh giá riêng.
9. Kiểm thử hành vi add/upsert/delete của vector store.
10. Đo tỷ lệ trùng, false positive, false negative và chất lượng citation sau khi triển khai.

Nên bắt đầu bằng trùng ID và exact content hash vì chúng có tiêu chí rõ ràng, dễ kiểm thử và ít rủi ro hơn near-duplicate. Chỉ thêm cơ chế gần trùng khi có vấn đề cụ thể mà exact hash không giải quyết được và đã có dữ liệu đánh giá ngưỡng.

## 19. Checklist trước khi đưa dedup vào production

- Đã phân biệt trùng ID, trùng nội dung chính xác và gần trùng.
- ID có phạm vi uniqueness rõ ràng theo tenant, nguồn, phiên bản và chunk.
- Content hash được tạo từ nội dung chuẩn hóa có phiên bản.
- Nội dung gốc được giữ nguyên để trích dẫn và kiểm chứng.
- Quy tắc chuẩn hóa không làm mất dấu tiếng Việt, số liệu, dấu phủ định hoặc cấu trúc có ý nghĩa.
- Document hash và chunk hash được dùng đúng cấp.
- Cùng ID nhưng khác hash được xử lý như update hoặc conflict theo quy tắc rõ ràng.
- Cùng nội dung nhưng khác nguồn vẫn giữ provenance và authority.
- Khác phiên bản hoặc ngày hiệu lực không bị gộp nhầm.
- Dedup không vượt qua tenant và ACL.
- Result dedup giữ nguồn gốc và thứ hạng từ từng retriever.
- Near-duplicate được hiệu chỉnh bằng dữ liệu đánh giá và không tự động xóa khác biệt nghiệp vụ.
- Hành vi ID trùng của vector store đã được kiểm thử.
- Citation, cache, logging và audit vẫn đúng sau khi gộp.
- Có chỉ số theo dõi false positive, false negative và lợi ích chi phí.

Trong Spring AI RAG, định nghĩa trùng tốt cần kết hợp định danh ổn định, fingerprint nội dung và ngữ cảnh nguồn. ID giúp quản lý vòng đời bản ghi; hash giúp nhận diện bản sao chính xác; near-duplicate giúp phát hiện nội dung tương tự để xem xét. Khi giữ riêng provenance, version và ACL, hệ thống có thể giảm dữ liệu dư thừa mà vẫn bảo toàn bằng chứng và nguồn trích dẫn cần thiết cho câu trả lời.
