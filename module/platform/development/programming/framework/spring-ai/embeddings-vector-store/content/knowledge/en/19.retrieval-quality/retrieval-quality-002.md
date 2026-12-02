# Tạo bộ truy vấn đánh giá và gán nhãn tài liệu liên quan

Muốn biết một hệ thống tìm kiếm ngữ nghĩa có tìm đúng tài liệu hay không, cần có một tập truy vấn đại diện và nhãn cho biết tài liệu nào thực sự liên quan đến từng truy vấn. Nếu chỉ thử vài câu hỏi rồi đọc kết quả bằng cảm giác, nhóm phát triển khó so sánh embedding model, cách chunking, `topK`, similarity threshold hoặc cấu hình `VectorStore` một cách khách quan.

Bộ dữ liệu đánh giá (evaluation set) gồm các câu truy vấn, phạm vi tìm kiếm và các nhãn liên quan được xác định trước. Với ứng dụng Spring AI dùng `EmbeddingModel` và `VectorStore`, bộ dữ liệu này cho phép chạy lại cùng một nhóm truy vấn trên nhiều cấu hình retrieval, đo chất lượng bằng các chỉ số như Precision@k, Recall@k, MRR và nDCG, rồi chọn cấu hình phù hợp với nghiệp vụ.

Trọng tâm của bài là tạo query set có tính đại diện, xác định đơn vị cần đánh giá, xây dựng quy tắc gán nhãn nhất quán và quản lý bộ nhãn đủ tin cậy để dùng lâu dài.

## 1. Vì sao cần một bộ truy vấn đánh giá?

Một hệ thống có thể trả về những đoạn văn nghe có vẻ liên quan nhưng vẫn không trả lời đúng câu hỏi. Ví dụ, truy vấn “khôi phục kết nối PostgreSQL sau khi đổi mật khẩu” có thể nhận được tài liệu nói về cấu hình PostgreSQL nói chung, trong khi tài liệu hướng dẫn cập nhật secret và khởi động lại connection pool mới là tài liệu cần thiết.

Nếu chỉ xem một vài kết quả đầu, người đánh giá có thể không nhận ra hệ thống bỏ sót tài liệu quan trọng hoặc xếp một tài liệu chỉ cùng chủ đề lên trên tài liệu trả lời trực tiếp. Evaluation set giúp biến nhận xét này thành dữ liệu có thể kiểm tra và so sánh.

Một bộ truy vấn được gán nhãn tốt hỗ trợ:

- So sánh các embedding model hoặc provider trên cùng một corpus.
- Đo ảnh hưởng của chunk size, overlap, metadata và cách tiền xử lý.
- Hiệu chỉnh `topK`, `similarityThreshold` và metadata filter.
- Phát hiện nhóm truy vấn yếu, ví dụ mã lỗi, truy vấn tiếng Việt hoặc câu hỏi cần điều kiện cụ thể.
- Theo dõi chất lượng sau khi cập nhật tài liệu, model, index hoặc phiên bản Spring AI.
- Xác định thay đổi nào cải thiện retrieval và thay đổi nào chỉ làm kết quả trông khác đi.

Evaluation set không thay thế kiểm thử chức năng hay kiểm thử bảo mật. Nó trả lời câu hỏi về mức độ liên quan của kết quả truy xuất trên một tập tình huống đã xác định.

## 2. Xác định đơn vị được gán nhãn

Trước khi viết truy vấn, cần thống nhất kết quả tìm kiếm được đánh giá ở cấp nào. Với hệ thống RAG, `VectorStore` thường trả về các chunk, nhưng người dùng có thể quan tâm đến tài liệu gốc. Hai cấp này liên quan nhau nhưng không giống nhau.

| Đơn vị | Câu hỏi đánh giá | Khi phù hợp |
|---|---|---|
| Tài liệu (document-level) | Tài liệu nguồn này có chứa thông tin cần tìm không? | Hệ thống hiển thị hoặc định tuyến tới tài liệu gốc |
| Chunk (chunk-level) | Đoạn cụ thể này có cung cấp bằng chứng hữu ích cho truy vấn không? | RAG đưa trực tiếp các đoạn vào context của mô hình sinh |
| Passage/section-level | Mục hoặc nhóm đoạn này có đủ ngữ cảnh để trả lời không? | Tài liệu dài, có nhiều chunk gần nhau hoặc cần giữ điều kiện liên quan |

Nếu đánh giá ở cấp chunk, nhãn phải tham chiếu đến ID chunk ổn định. Nếu đánh giá ở cấp document, cần ánh xạ các chunk kết quả về ID tài liệu nguồn. Nên lưu cả `documentId` và `chunkId` khi có thể để phân tích được kết quả ở hai cấp.

Không nên dùng đường dẫn file hoặc tiêu đề hiển thị làm định danh duy nhất nếu chúng có thể thay đổi. Dùng ID ổn định của tài liệu và ghi nhận phiên bản corpus. Với Spring AI, metadata của `Document` có thể giữ `sourceId`, `documentVersion`, `chunkIndex` và thông tin vị trí; cần bảo đảm những trường này được duy trì trong quá trình ingest.

## 3. Cố định phạm vi corpus trước khi gán nhãn

Một truy vấn chỉ có thể được đánh giá đúng khi biết nó đang tìm trong tập dữ liệu nào. Cùng một câu hỏi có thể có câu trả lời khác nhau theo phiên bản tài liệu, tenant, thời gian hiệu lực hoặc quyền truy cập.

Trước khi xây query set, ghi lại một corpus snapshot hoặc ít nhất một manifest có thể tái lập:

- ID và phiên bản tài liệu nguồn.
- ID chunk và phiên bản chunking.
- Model ID/revision đã tạo embedding.
- Phiên bản parser, OCR hoặc pipeline tiền xử lý nếu có.
- Metadata quan trọng dùng để lọc, như tenant, trạng thái, loại tài liệu và ngày hiệu lực.
- Thời điểm snapshot và nguồn dữ liệu.

Khi chạy đánh giá, dùng cùng một snapshot cho các cấu hình được so sánh. Nếu corpus thay đổi giữa hai lần chạy, chênh lệch kết quả có thể đến từ dữ liệu mới hoặc dữ liệu bị xóa chứ không phải từ thay đổi embedding hay retrieval.

Với dữ liệu có thời hạn, cần ghi rõ thời điểm truy vấn hoặc ngày hiệu lực. Ví dụ, một truy vấn về chính sách áp dụng tại năm 2024 phải được đánh giá theo tài liệu có hiệu lực ở thời điểm đó, không tự động coi chính sách mới nhất là câu trả lời đúng.

## 4. Thu thập truy vấn đại diện

Truy vấn đánh giá nên phản ánh cách người dùng thực sự đặt câu hỏi. Nguồn có thể gồm log tìm kiếm đã được xử lý phù hợp, câu hỏi từ bộ phận hỗ trợ, tình huống do chuyên gia nghiệp vụ tạo, câu hỏi trong tài liệu hướng dẫn và các truy vấn phát sinh trong quá trình kiểm thử.

Nên kết hợp nhiều nguồn:

1. **Truy vấn thực tế:** phản ánh từ ngữ, lỗi chính tả, cách viết tắt và mức độ cụ thể của người dùng.
2. **Truy vấn do chuyên gia tạo:** bổ sung tình huống quan trọng nhưng ít xuất hiện trong log.
3. **Truy vấn kiểm tra biên:** kiểm tra mã lỗi, tên API, phiên bản, phủ định, điều kiện thời gian và trường hợp không có tài liệu phù hợp.
4. **Truy vấn đa dạng ngôn ngữ:** bao gồm tiếng Việt, tiếng Anh hoặc cách diễn đạt pha trộn nếu corpus có nội dung đa ngôn ngữ.

Không nên chỉ tạo truy vấn bằng cách diễn đạt lại tiêu đề tài liệu. Những truy vấn như vậy thường quá dễ và không đại diện cho cách người dùng mô tả vấn đề khi họ chưa biết tài liệu đang có.

### Phân tầng theo loại truy vấn

Phân nhóm truy vấn giúp phát hiện chất lượng không đồng đều giữa các tình huống.

| Nhóm truy vấn | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Câu hỏi tự nhiên | “Làm sao khôi phục kết nối sau khi đổi mật khẩu?” | Khả năng hiểu ý nghĩa dù từ ngữ khác tài liệu |
| Truy vấn thuật ngữ | “PGvector HNSW ef_search” | Khả năng tìm đúng khái niệm kỹ thuật |
| Mã định danh | `ORA-01017`, `INC-2026-0412` | Khả năng tìm đúng mã và không nhầm mã gần giống |
| Câu hỏi nhiều điều kiện | “Hướng dẫn cho PostgreSQL 16 đang được hỗ trợ” | Khả năng tôn trọng phiên bản và phạm vi |
| Phủ định/đối lập | “Cách giữ service không tự khởi động lại” | Tránh trả tài liệu nói về hành vi ngược lại |
| Đa ngôn ngữ | Câu hỏi tiếng Việt về tài liệu tiếng Anh | Khả năng truy xuất xuyên ngôn ngữ |
| Truy vấn không có đáp án | “Cấu hình tính năng chưa được triển khai” | Khả năng không trả kết quả sai một cách tự tin |
| Truy vấn cần filter | Câu hỏi trong một tenant hoặc loại tài liệu cụ thể | Filter có giới hạn đúng tập dữ liệu |

Phân tầng không có nghĩa mỗi nhóm phải có số lượng bằng nhau. Hãy ưu tiên tần suất sử dụng, mức độ quan trọng và rủi ro khi truy xuất sai. Tuy nhiên, nhóm hiếm nhưng có hậu quả cao vẫn nên có một số truy vấn kiểm tra riêng.

## 5. Viết truy vấn rõ ràng nhưng vẫn giống người dùng

Một truy vấn đánh giá tốt phải có đủ thông tin để người gán nhãn hiểu ý định, nhưng không được vô tình tiết lộ sẵn tên tài liệu hoặc câu trả lời nếu người dùng thực tế không biết chúng.

Ví dụ chưa tốt:

```text
Tìm tài liệu "Cập nhật secret khi xoay vòng thông tin xác thực database".
```

Truy vấn này gần như sao chép tiêu đề tài liệu, nên chỉ kiểm tra khả năng khớp từ ngữ.

Ví dụ thực tế hơn:

```text
Dịch vụ không kết nối được database sau khi nhóm vận hành đổi mật khẩu. Cần kiểm tra và cập nhật những gì?
```

Truy vấn thứ hai mô tả tình huống và mục tiêu. Tài liệu liên quan có thể dùng các thuật ngữ “rotate credentials”, “update secret” hoặc “refresh connection pool”. Đây là tình huống phù hợp để đánh giá semantic retrieval.

Khi viết query, nên ghi thêm intent hoặc thông tin làm rõ dành cho người đánh giá, nhưng không đưa phần giải thích nội bộ đó vào chuỗi query thực sự gửi cho `VectorStore`.

## 6. Thiết kế schema cho evaluation set

Nên tách danh sách truy vấn và bảng nhãn liên quan. Cách này cho phép một truy vấn có nhiều tài liệu liên quan và nhiều người đánh giá mà không phải lặp lại toàn bộ câu hỏi.

### 6.1. Tập truy vấn

Một bản ghi query có thể lưu các trường:

| Trường | Ý nghĩa |
|---|---|
| `queryId` | ID ổn định của truy vấn |
| `query` | Chuỗi được gửi tới hệ thống tìm kiếm |
| `queryType` | Nhóm truy vấn như natural-language, identifier hoặc multilingual |
| `language` | Ngôn ngữ chính của truy vấn |
| `intent` | Mô tả ngắn mục tiêu tìm kiếm dành cho người đánh giá |
| `filters` | Điều kiện metadata cần áp dụng khi chạy truy vấn |
| `asOf` | Thời điểm nghiệp vụ nếu câu hỏi phụ thuộc thời gian |
| `split` | Nhóm dev, validation hoặc test |
| `source` | Nguồn tạo truy vấn, không chứa dữ liệu nhạy cảm |

Ví dụ `queries.jsonl`:

```json
{"queryId":"q-001","query":"Dịch vụ không kết nối được database sau khi đổi mật khẩu. Cần kiểm tra gì?","queryType":"natural-language","language":"vi","intent":"Tìm quy trình cập nhật thông tin xác thực và khôi phục kết nối","filters":{"tenantId":"tenant-a","status":"PUBLISHED"},"split":"test","source":"support-scenario"}
{"queryId":"q-002","query":"PGvector HNSW ef_search","queryType":"technical-term","language":"mixed","intent":"Tìm hướng dẫn điều chỉnh tham số tìm kiếm HNSW","filters":{"tenantId":"tenant-a"},"split":"test","source":"expert-authored"}
{"queryId":"q-003","query":"ORA-01017","queryType":"identifier","language":"en","intent":"Tìm tài liệu xử lý lỗi xác thực Oracle đúng mã lỗi","filters":{"tenantId":"tenant-b"},"split":"validation","source":"incident-log-sanitized"}
```

Các giá trị tenant trong ví dụ chỉ minh họa schema. Trong dữ liệu thực tế, phải dùng phạm vi đã được phê duyệt và bảo đảm người đánh giá có quyền truy cập corpus tương ứng.

### 6.2. Bảng nhãn liên quan

Một bảng qrels (query relevance judgments) lưu mối quan hệ giữa query và document/chunk:

| Trường | Ý nghĩa |
|---|---|
| `queryId` | Tham chiếu truy vấn |
| `documentId` | ID tài liệu nguồn ổn định |
| `chunkId` | ID chunk nếu đánh giá ở cấp chunk |
| `relevance` | Mức độ liên quan theo thang đã định nghĩa |
| `rationale` | Lý do gán nhãn ngắn, có căn cứ |
| `annotatorId` | Người gán nhãn hoặc mã người đánh giá |
| `judgmentVersion` | Phiên bản quy tắc gán nhãn |

Ví dụ dạng TSV:

```text
query_id	document_id	chunk_id	relevance
q-001	doc-credential-rotation	chunk-04	3
q-001	doc-db-connection-pool	chunk-02	2
q-001	doc-postgresql-installation	chunk-01	1
q-001	doc-backup-policy	chunk-07	0
q-002	doc-pgvector-indexing	chunk-08	3
q-002	doc-vector-distance	chunk-03	2
```

Một dòng `relevance=0` nghĩa là tài liệu đã được xem xét và được xác định là không liên quan. Nếu tài liệu chưa được đánh giá, phải để trạng thái unjudged riêng; không được tự coi việc thiếu dòng qrels là nhãn 0.

## 7. Xây dựng thang điểm relevance

Với nhiều truy vấn, nhãn nhị phân có thể quá thô. Một thang điểm nhiều mức giúp phân biệt tài liệu trả lời trực tiếp với tài liệu chỉ cùng chủ đề.

Một thang 0–3 có thể dùng như sau:

| Điểm | Mức độ | Tiêu chí gợi ý |
|---:|---|---|
| 0 | Không liên quan | Không giúp trả lời truy vấn hoặc nói về chủ đề khác |
| 1 | Liên quan yếu | Cùng chủ đề hoặc cung cấp bối cảnh, nhưng không đưa ra thông tin cần thiết |
| 2 | Liên quan một phần | Có bằng chứng hoặc một phần câu trả lời, nhưng thiếu điều kiện, bước hoặc chi tiết quan trọng |
| 3 | Liên quan cao | Trả lời trực tiếp, đúng phạm vi và đủ căn cứ cho mục tiêu truy vấn |

Ví dụ với truy vấn “khôi phục kết nối database sau khi đổi mật khẩu”:

- Tài liệu hướng dẫn cập nhật secret và khởi động lại connection pool: có thể là mức 3.
- Tài liệu cấu hình datasource nhưng không nói về thay đổi credential: có thể là mức 2.
- Tài liệu cài PostgreSQL nói chung: có thể là mức 1.
- Tài liệu về backup database không liên quan tới xác thực: mức 0.

Điểm cụ thể phụ thuộc tiêu chí nghiệp vụ. Một tài liệu chứa đúng từ “password” nhưng hướng dẫn thu hồi quyền có thể không được coi là liên quan cao. Người gán nhãn phải xét nội dung và mục tiêu, không chỉ đếm từ trùng khớp.

### Khi nào dùng nhãn nhị phân?

Nhãn nhị phân (relevant/irrelevant) dễ áp dụng khi nghiệp vụ chỉ cần biết một kết quả có đáp ứng điều kiện tối thiểu hay không. Tuy nhiên, nếu có nhiều mức hữu ích, thang graded relevance 0–3 hoặc 0–4 sẽ phù hợp hơn cho các metric như nDCG.

Chọn một thang điểm và giữ nguyên định nghĩa trong toàn bộ một phiên bản evaluation set. Không đổi ý nghĩa điểm 2 giữa các nhóm truy vấn mà không ghi rõ quy tắc riêng.

## 8. Viết guideline gán nhãn trước khi phân công

Nếu hai người hiểu “liên quan” theo hai cách khác nhau, kết quả đánh giá sẽ không ổn định. Trước khi gán nhãn hàng loạt, cần viết guideline ngắn, có ví dụ tích cực và tiêu cực.

Guideline nên trả lời:

1. Người đánh giá phải xác định mục tiêu nào của query?
2. Tài liệu phải trả lời trực tiếp hay chỉ cần có thông tin nền?
3. Thiếu một điều kiện quan trọng thì điểm tối đa là bao nhiêu?
4. Tài liệu đúng chủ đề nhưng sai phiên bản hoặc sai tenant được đánh giá thế nào?
5. Một chunk chứa câu trả lời nhưng thiếu ngữ cảnh từ chunk cha có được xem là hữu ích không?
6. Khi không đủ thông tin để kết luận, dùng nhãn nào?
7. Nếu tài liệu mâu thuẫn với nguồn có thẩm quyền hoặc đã hết hiệu lực, xử lý ra sao?

Ví dụ quy tắc:

- Tài liệu sai tenant hoặc người dùng không có quyền xem không được coi là kết quả hợp lệ, kể cả nội dung rất liên quan.
- Tài liệu đã hết hiệu lực không được gán mức 3 cho truy vấn yêu cầu chính sách hiện hành.
- Tài liệu chỉ giải thích khái niệm chung nhưng không có bước xử lý cụ thể thường không vượt mức 1 hoặc 2, tùy intent.
- Nếu không thể xác định relevance vì thiếu nguồn hoặc nội dung lỗi, đánh dấu `needs-review` thay vì đoán điểm.

Guideline phải có ngày hiệu lực và version. Khi sửa định nghĩa, cần ghi nhận các nhãn cũ có được giữ nguyên hay phải gán lại.

## 9. Quy trình gán nhãn tài liệu liên quan

Một quy trình gán nhãn có thể thực hiện theo các bước:

1. Chốt query set và corpus snapshot.
2. Thu thập candidate documents cho từng query.
3. Ẩn thứ hạng hoặc nguồn sinh candidate khi có thể để giảm thiên lệch.
4. Đưa query cùng nội dung tài liệu và metadata cần thiết cho người đánh giá.
5. Người đánh giá đọc nội dung, áp dụng guideline và gán relevance grade.
6. Ghi rationale ngắn cho các trường hợp quan trọng hoặc dễ tranh luận.
7. Chuyển các trường hợp không chắc chắn sang `needs-review`.
8. Tổng hợp bất đồng và thực hiện adjudication.
9. Khóa phiên bản qrels sau khi hoàn tất.

Không nên yêu cầu người gán nhãn chỉ nhìn tiêu đề hoặc snippet quá ngắn nếu nội dung đầy đủ mới xác định được mức liên quan. Nếu đánh giá chunk-level, nên cung cấp đủ ngữ cảnh lân cận khi nghiệp vụ phụ thuộc vào đoạn trước/sau, nhưng vẫn ghi rõ chunk nào đang được chấm.

## 10. Tạo candidate pool để tránh nhãn bị thiên lệch

Không thể gán nhãn mọi document trong một corpus lớn cho từng query. Một cách thực tế là tạo candidate pool từ nhiều phương pháp retrieval, sau đó gán nhãn hợp nhất.

Candidate pool có thể gồm:

- Top kết quả từ cấu hình embedding hiện tại.
- Kết quả từ một embedding model hoặc chunking baseline khác.
- Kết quả keyword/full-text search.
- Tài liệu do chuyên gia nghiệp vụ xác định là nguồn trả lời.
- Tài liệu liên quan được tìm thấy trong các lần điều tra hoặc hỗ trợ trước.

Việc kết hợp nhiều nguồn giúp giảm thiên lệch về một model. Nếu chỉ gán nhãn các kết quả mà model đang thử nghiệm trả về, những tài liệu mà model bỏ sót sẽ không xuất hiện trong qrels; Recall có thể bị đánh giá cao giả tạo.

Ghi lại nguồn candidate và run ID để có thể truy vết. Khi tính metric, phân biệt tài liệu đã được đánh giá với tài liệu chưa được đánh giá. Có thể dùng pooling sâu hơn hoặc lấy mẫu bổ sung khi một hệ thống mới trả về nhiều tài liệu chưa có nhãn.

## 11. Phân biệt irrelevant và unjudged

Đây là một quy tắc quan trọng khi xây qrels:

- **Relevant:** người đánh giá đã xem và xác định tài liệu có ích ở mức nào đó.
- **Irrelevant (grade 0):** người đánh giá đã xem và xác định tài liệu không giúp trả lời query.
- **Unjudged:** tài liệu chưa được người đánh giá xem xét.
- **Needs review:** đã xem nhưng chưa đủ căn cứ để kết luận hoặc có tranh chấp.

Không gán 0 cho mọi tài liệu không xuất hiện trong qrels. Một tài liệu chưa được đánh giá có thể vẫn liên quan; coi nó là irrelevant sẽ làm sai Precision/Recall và có thể thiên vị hệ thống trả về những tài liệu đã được pooling.

Khi một run retrieval mới trả về nhiều document unjudged, cần mở rộng candidate pool và gán nhãn thêm trước khi kết luận hệ thống đó kém hoặc tốt.

## 12. Kiểm soát chất lượng và bất đồng giữa người gán nhãn

Với truy vấn quan trọng, nên có ít nhất hai người gán nhãn độc lập cho một phần hoặc toàn bộ candidate pool. Bất đồng giúp phát hiện guideline chưa rõ hoặc tài liệu thực sự mơ hồ.

Các cách kiểm tra:

- Tỷ lệ đồng thuận tuyệt đối giữa người gán nhãn.
- Cohen's kappa cho hai người gán nhãn với nhãn phân loại; dùng weighted kappa khi điểm có thứ tự.
- Krippendorff's alpha nếu có nhiều người gán nhãn hoặc dữ liệu thiếu, với cấu hình phù hợp loại thang đo.
- Tỷ lệ nhãn `needs-review` và tỷ lệ trường hợp phải adjudicate.
- Phân tích bất đồng theo query type, loại tài liệu và nhóm nghiệp vụ.

Không nên coi một hệ số agreement là bằng chứng duy nhất cho chất lượng nhãn. Agreement cao có thể xuất hiện khi guideline quá dễ hoặc dữ liệu mất cân bằng; agreement thấp có thể chỉ ra câu hỏi mơ hồ hoặc các tài liệu có mức liên quan gần nhau. Cần xem cả rationale và các trường hợp cụ thể.

### Adjudication

Khi hai người chấm khác nhau, người có thẩm quyền nghiệp vụ hoặc nhóm đánh giá sẽ xem lại query, tài liệu, guideline và rationale để đưa ra nhãn cuối. Không nên lấy trung bình số học một cách máy móc nếu hai mức điểm thể hiện bất đồng về bản chất, ví dụ một người cho 0 vì sai phiên bản còn người kia cho 3 vì chỉ thấy nội dung trùng chủ đề.

Lưu nhãn gốc của từng annotator cùng nhãn cuối đã adjudicate. Điều này giúp phân tích nguồn bất đồng và cập nhật guideline mà không làm mất dấu lịch sử.

## 13. Chia dev, validation và test

Evaluation set thường được chia thành các phần có mục đích khác nhau:

| Split | Mục đích | Cách sử dụng |
|---|---|---|
| Development | Thử nghiệm chunking, model, filter và tham số | Được phép dùng lặp lại để cải tiến |
| Validation | Chọn giữa một số cấu hình ứng viên | Dùng để ra quyết định trước khi khóa cấu hình |
| Test | Ước lượng chất lượng cuối trên truy vấn chưa dùng để tinh chỉnh | Chỉ chạy định kỳ hoặc khi cần đánh giá chính thức |

Nếu liên tục điều chỉnh theo kết quả trên test set, test set dần trở thành dữ liệu development và kết quả không còn phản ánh khả năng tổng quát hóa. Hãy giới hạn quyền truy cập hoặc quy trình thay đổi test set.

Tránh để các câu hỏi diễn đạt lại cùng một tình huống xuất hiện ở cả dev và test nếu điều đó làm rò rỉ thông tin. Có thể chia theo intent, nguồn, thời gian hoặc nhóm tài liệu để giảm phụ thuộc giữa các split. Với dữ liệu cập nhật theo thời gian, một test set theo thời gian có thể giúp đánh giá khả năng xử lý tài liệu mới.

## 14. Gắn nhãn theo quyền truy cập và metadata filter

Trong ứng dụng nhiều tenant hoặc có tài liệu phân loại, relevance không chỉ phụ thuộc nội dung. Một document đúng về ngữ nghĩa nhưng người dùng không có quyền xem không phải kết quả hợp lệ cho truy vấn đó.

Query record nên lưu filter/scope kỳ vọng, chẳng hạn tenant, loại tài liệu, trạng thái hoặc ngày hiệu lực. Khi gán nhãn, đánh giá relevance trong phạm vi người dùng thực sự được phép tìm kiếm.

Ví dụ:

```json
{
  "queryId": "q-tenant-01",
  "query": "Quy trình xử lý lỗi thanh toán",
  "filters": {
    "tenantId": "tenant-a",
    "status": "PUBLISHED"
  },
  "scopePolicy": "only-documents-visible-to-tenant-a"
}
```

Không đưa dữ liệu bí mật hoặc thông tin cá nhân không cần thiết vào evaluation set. Nếu query được lấy từ log, cần loại bỏ hoặc giả danh hóa thông tin nhận dạng theo chính sách dữ liệu của tổ chức. Người gán nhãn chỉ nên nhìn thấy nội dung cần thiết cho công việc và có quyền truy cập phù hợp.

## 15. Ví dụ một bộ truy vấn và qrels hoàn chỉnh

Giả sử kho tri thức có ba tài liệu:

| ID | Nội dung chính |
|---|---|
| `doc-credential-rotation` | Cập nhật secret sau khi xoay vòng mật khẩu và khôi phục kết nối |
| `doc-connection-pool` | Cấu hình và làm mới connection pool |
| `doc-postgresql-backup` | Sao lưu và phục hồi PostgreSQL |

Truy vấn:

```json
{
  "queryId": "q-001",
  "query": "Dịch vụ không kết nối được database sau khi đổi mật khẩu. Cần kiểm tra gì?",
  "queryType": "natural-language",
  "language": "vi",
  "intent": "Khôi phục kết nối sau khi credential thay đổi",
  "split": "test"
}
```

Qrels:

| queryId | documentId | relevance | Rationale |
|---|---|---:|---|
| q-001 | doc-credential-rotation | 3 | Hướng dẫn trực tiếp cập nhật secret sau khi đổi mật khẩu |
| q-001 | doc-connection-pool | 2 | Có bước làm mới connection pool nhưng không mô tả toàn bộ credential rotation |
| q-001 | doc-postgresql-backup | 0 | Chỉ nói về backup/restore, không giúp khôi phục xác thực kết nối |

Một truy vấn có thể có nhiều tài liệu grade 3 nếu nhiều nguồn độc lập đều trả lời đầy đủ. Không cần ép chỉ một tài liệu có nhãn cao nhất nếu nghiệp vụ chấp nhận nhiều nguồn đúng.

## 16. Chạy evaluation set với Spring AI VectorStore

Spring AI cung cấp abstraction `VectorStore` để ghi và tìm kiếm document. Bộ đánh giá có thể lưu query và qrels độc lập với code ứng dụng, sau đó chạy từng query qua cùng một `VectorStore` đã được cấu hình.

Ví dụ một test harness đơn giản:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

record EvaluationQuery(
        String queryId,
        String query,
        int topK,
        String filterExpression) {}

class RetrievalRunner {

    private final VectorStore vectorStore;

    RetrievalRunner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> run(EvaluationQuery item) {
        SearchRequest.Builder builder = SearchRequest.builder()
                .query(item.query())
                .topK(item.topK());

        if (item.filterExpression() != null
                && !item.filterExpression().isBlank()) {
            builder.filterExpression(item.filterExpression());
        }

        return vectorStore.similaritySearch(builder.build());
    }
}
```

Đây là khung minh họa; cần điều chỉnh constructor, builder type và cách tạo filter theo release Spring AI đang dùng. Trong hệ thống thật, nên lưu thêm run ID, model ID, corpus snapshot, cấu hình chunking, filter và thời gian chạy cùng kết quả.

Khi chạy test, ánh xạ mỗi `Document` trả về về `documentId` hoặc `chunkId` ổn định. Có thể lấy thông tin từ ID hoặc metadata, tùy cách ingest và vector store implementation. Nếu backend sinh ID mới mỗi lần ingest mà không giữ mapping tới nguồn, evaluation sẽ khó đối chiếu qrels.

Kết quả retrieval nên được lưu dưới dạng run file:

```text
query_id	rank	document_id	score	model_id	index_version
q-001	1	doc-credential-rotation	0.91	embedding-model-a	corpus-v3
q-001	2	doc-connection-pool	0.84	embedding-model-a	corpus-v3
q-002	1	doc-pgvector-indexing	0.89	embedding-model-a	corpus-v3
```

Các score ở ví dụ chỉ để minh họa định dạng. Ý nghĩa score phụ thuộc vector store và metric; không nên so sánh trực tiếp score giữa các model hoặc backend khác nhau nếu chưa chuẩn hóa và xác minh cách tính.

## 17. Kiểm tra độ đầy đủ của qrels

Trước khi tính metric, hãy kiểm tra:

- Mỗi `queryId` trong query set có duy nhất và có query text không rỗng.
- Mỗi qrels record tham chiếu tới query tồn tại.
- `documentId` hoặc `chunkId` tồn tại trong corpus snapshot.
- Relevance grade nằm trong thang điểm đã công bố.
- Không có bản ghi qrels trùng khóa nếu quy tắc dữ liệu không cho phép.
- Trạng thái unjudged được giữ riêng, không tự đổi thành grade 0.
- Query filter và corpus scope được lưu đủ để tái lập lần chạy.
- Những query không có tài liệu phù hợp được đánh dấu rõ là no-answer/known-empty khi đã xác minh.
- Các nhãn mâu thuẫn đã được adjudicate hoặc vẫn được đánh dấu cần xem xét.

Với truy vấn không có đáp án, qrels rỗng chỉ có ý nghĩa nếu người đánh giá đã xác nhận trong corpus snapshot không có tài liệu phù hợp. Nếu chưa kiểm tra đủ candidate pool, không thể kết luận truy vấn đó là no-answer.

## 18. Những lỗi thường gặp khi tạo evaluation set

- **Chỉ dùng truy vấn quá dễ:** lấy nguyên tiêu đề tài liệu làm query khiến kết quả đánh giá lạc quan.
- **Chỉ lấy query từ một nguồn:** bỏ sót cách diễn đạt, nhóm người dùng và trường hợp hiếm.
- **Không cố định corpus:** so sánh các run trên dữ liệu khác nhau rồi quy kết thay đổi cho model.
- **Không thống nhất document-level và chunk-level:** qrels tham chiếu document nhưng kết quả lại chấm chunk mà không có mapping.
- **Gán 0 cho tài liệu chưa đánh giá:** làm sai nhãn và méo các metric.
- **Không có guideline:** người đánh giá chấm cùng một loại tài liệu theo tiêu chí khác nhau.
- **Không tạo candidate pool đa dạng:** qrels chỉ chứa kết quả của một model, làm Recall bị thiên lệch.
- **Rò rỉ test set:** dùng test để tinh chỉnh lặp lại khiến kết quả cuối không còn độc lập.
- **Bỏ qua filter và quyền truy cập:** tài liệu đúng nội dung nhưng không hợp lệ trong scope người dùng.
- **Không version hóa nhãn:** không biết thay đổi metric đến từ model hay từ việc sửa relevance judgment.

## 19. Quy trình duy trì evaluation set

Evaluation set là tài sản cần được quản lý như code và dữ liệu kiểm thử. Khi có tài liệu mới, query mới hoặc thay đổi nghiệp vụ, nên cập nhật theo quy trình có kiểm soát:

1. Ghi nhận query mới hoặc nhóm tình huống cần bổ sung.
2. Xác định corpus snapshot và phạm vi quyền truy cập liên quan.
3. Thu thập candidate từ nhiều phương pháp retrieval và nguồn chuyên gia.
4. Gán nhãn theo guideline đã version hóa.
5. Adjudicate các bất đồng và lưu rationale.
6. Chạy kiểm tra qrels và split để tránh trùng lặp/rò rỉ.
7. Tăng version evaluation set và ghi lại thay đổi.
8. Chạy baseline trước khi dùng set mới để so sánh các cấu hình retrieval.

Không nên âm thầm sửa nhãn test set để một model cụ thể đạt kết quả cao hơn. Nếu phát hiện nhãn sai, lưu lý do, người phê duyệt và phiên bản thay đổi; có thể cần chạy lại các baseline trước đó trên phiên bản mới để so sánh công bằng.

## 20. Checklist trước khi dùng bộ đánh giá

- [ ] Đã xác định rõ document-level, chunk-level hay passage-level.
- [ ] Đã cố định corpus snapshot và mapping ID nguồn/chunk.
- [ ] Query set có truy vấn thực tế và truy vấn kiểm tra biên.
- [ ] Các nhóm query quan trọng được phân tầng và có đủ đại diện.
- [ ] Mỗi query có intent, language và filter/scope cần thiết.
- [ ] Thang relevance có định nghĩa và ví dụ cho từng mức.
- [ ] Guideline gán nhãn có version và quy tắc xử lý trường hợp mơ hồ.
- [ ] Candidate pool đến từ nhiều nguồn retrieval hoặc chuyên gia.
- [ ] Irrelevant, unjudged và needs-review được phân biệt.
- [ ] Các bất đồng quan trọng đã được adjudicate.
- [ ] Dev/validation/test được chia để tránh rò rỉ.
- [ ] Qrels tham chiếu đúng ID và đúng corpus version.
- [ ] Query filter phản ánh đúng quyền truy cập và phạm vi nghiệp vụ.
- [ ] Run output lưu model, index, chunking, filter và tham số retrieval.
- [ ] Evaluation set có version và lịch sử thay đổi.

## Tài liệu tham khảo

- [Stanford Information Retrieval Book – Evaluation in information retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
- [TREC – Text REtrieval Conference](https://trec.nist.gov/)
- [BEIR – A Heterogeneous Benchmark for Information Retrieval](https://github.com/beir-cellar/beir)
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
