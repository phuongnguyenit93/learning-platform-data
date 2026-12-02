# Giới hạn của embeddings với mã định danh, số liệu, phủ định và ngữ cảnh

Embedding giúp Spring AI tìm những đoạn văn có ý nghĩa gần với câu truy vấn, kể cả khi hai bên dùng từ ngữ khác nhau. Tuy nhiên, embedding là biểu diễn số có mất mát thông tin. Nó được tối ưu để nắm bắt quan hệ ngữ nghĩa trong dữ liệu huấn luyện, không phải để lưu giữ chính xác mọi ký tự, thực hiện phép tính số học hay suy luận logic trên từng câu.

Điểm này đặc biệt quan trọng khi kho tri thức chứa mã sản phẩm, số tài khoản, phiên bản phần mềm, địa chỉ IP, số liệu vận hành, điều kiện phủ định hoặc câu hỏi phụ thuộc vào ngữ cảnh hội thoại. Hai đoạn có thể gần nhau về chủ đề nhưng khác nhau ở một ký tự, một dấu âm, một đơn vị hoặc một từ phủ định. Nếu hệ thống chỉ dựa vào vector similarity, nó có thể trả về tài liệu trông rất liên quan nhưng lại sai ở chi tiết quyết định.

Bài học này phân tích bốn nhóm giới hạn thường gặp và cách thiết kế retrieval có kiểm soát bằng `EmbeddingModel`, `VectorStore`, metadata, tìm kiếm từ khóa và đánh giá chất lượng trong Spring AI.

## 1. Embedding biểu diễn ý nghĩa, không bảo đảm giữ nguyên mọi chi tiết

Embedding model nhận văn bản và chuyển nó thành vector có số chiều cố định. Quá trình này giúp mô hình đặt các văn bản có quan hệ ngữ nghĩa vào những vùng có quan hệ hình học nhất định. Nó cũng nén rất nhiều chi tiết của văn bản vào một dãy số, nên không thể xem vector như bản sao có thể khôi phục nguyên văn.

```text
Văn bản gốc
    │
    ▼
Tokenizer và EmbeddingModel
    │
    ▼
Vector số có số chiều cố định
    │
    ▼
So sánh với vector truy vấn
    │
    ▼
Các đoạn được xếp hạng theo metric
```

Embedding có thể nắm bắt rằng “đăng nhập”, “xác thực người dùng” và “user authentication” có quan hệ về chủ đề. Nhưng điều đó không đồng nghĩa nó luôn phân biệt hoàn hảo `SRV-02` với `SRV-20`, `30 giây` với `300 giây`, hoặc “được phép” với “không được phép”.

Khả năng biểu diễn còn phụ thuộc tokenizer, kiến trúc và dữ liệu huấn luyện của model, ngôn ngữ, cách viết, độ dài văn bản và ngữ cảnh xung quanh. Những chi tiết hiếm gặp hoặc có ý nghĩa phụ thuộc quy ước nội bộ của doanh nghiệp thường cần một cơ chế tìm kiếm bổ sung.

Vì vậy, nên đặt câu hỏi: phần nào của truy vấn cần hiểu theo ngữ nghĩa, phần nào cần khớp chính xác, phần nào cần so sánh có cấu trúc và phần nào cần hiểu quan hệ trong ngữ cảnh? Mỗi loại tín hiệu nên được xử lý bằng cơ chế phù hợp.

## 2. Giới hạn với mã định danh và chuỗi ký tự chính xác

### 2.1. Mã định danh thường không mang ngữ nghĩa tự nhiên

Mã định danh được thiết kế để nhận diện duy nhất một đối tượng theo quy tắc của hệ thống. Ví dụ:

- Mã sản phẩm: `SKU-AX19-0042`.
- Mã thiết bị: `GW-HCM-02`.
- Mã ticket: `INC-2026-01873`.
- Mã khách hàng: `CUS-009184`.
- Phiên bản: `2.10.3`.
- Hash commit: `8f3a91c2`.
- Địa chỉ IP: `10.24.8.17`.
- UUID: `550e8400-e29b-41d4-a716-446655440000`.

Với con người, mỗi ký tự có thể mang ý nghĩa quyết định. `GW-HCM-02` và `GW-HCM-20` có thể là hai gateway khác nhau. Với embedding, cả hai chuỗi có cấu trúc và ngữ cảnh rất giống nhau, nên vector của chúng có thể ở gần nhau. Nếu tìm kiếm gần đúng trả về mã gần giống, ứng dụng có nguy cơ mở nhầm thiết bị hoặc hiển thị nhầm hồ sơ.

### 2.2. Tokenizer có thể chia mã thành các mảnh

Tokenizer thường chia văn bản thành token theo quy tắc của model. Một mã có dấu gạch nối, tiền tố, hậu tố, chữ số hoặc chuỗi ký tự hiếm có thể được chia thành nhiều token. Model có thể học được một phần mẫu ký tự, nhưng không có cam kết rằng vector sẽ bảo toàn từng vị trí ký tự hoặc quan hệ phân biệt giữa hai mã gần giống.

Các trường hợp dễ gặp gồm:

- Hai mã chỉ khác một chữ số hoặc một ký tự cuối.
- Mã có số 0 ở đầu, ví dụ `00047` và `47`.
- Mã phân biệt chữ hoa và chữ thường.
- Dấu gạch nối, dấu gạch dưới hoặc dấu chấm có ý nghĩa trong quy ước mã.
- Mã nội bộ chỉ xuất hiện vài lần trong dữ liệu huấn luyện.
- Chuỗi có độ dài lớn như UUID, hash hoặc mã giao dịch.

Không nên giả định embedding model sẽ xử lý những khác biệt này như một phép so khớp chuỗi chính xác.

### 2.3. Cách xử lý mã định danh

Khi truy vấn chứa mã định danh, hãy tách mã thành tín hiệu có cấu trúc và dùng tra cứu chính xác khi nghiệp vụ yêu cầu đúng đối tượng:

1. Nhận diện mã theo quy tắc miền nghiệp vụ, chẳng hạn tiền tố `INC-`, `SKU-` hoặc định dạng UUID.
2. Chuẩn hóa theo quy ước đã thống nhất. Chỉ chuyển chữ hoa/thường, dấu phân cách hoặc khoảng trắng nếu hệ thống định nghĩa chúng không có ý nghĩa phân biệt.
3. Tra cứu bằng chỉ mục từ khóa, cột có index hoặc truy vấn chính xác trong cơ sở dữ liệu.
4. Dùng vector search để tìm phần mô tả ngữ nghĩa liên quan đến mã đó.
5. Đối chiếu mã trong kết quả với mã người dùng yêu cầu trước khi trả nội dung.

Ví dụ, người dùng hỏi “Tình trạng incident `INC-2026-01873` thế nào?”. Ứng dụng nên tìm bản ghi theo đúng `incident_id`, sau đó có thể dùng embedding để tìm runbook hoặc hướng dẫn xử lý liên quan đến loại incident đó. Nếu chỉ dùng vector search, kết quả có thể là một incident khác có mô tả tương tự.

Một truy vấn SQL minh họa cho tra cứu chính xác:

```sql
SELECT incident_id, status, updated_at
FROM incidents
WHERE incident_id = :incident_id;
```

Đây là ví dụ ở tầng dữ liệu nghiệp vụ. Bảng và tên cột cần thay đổi theo schema thực tế. Ý chính là mã định danh nên được lưu và tra cứu trong trường có ý nghĩa cấu trúc, thay vì trông chờ vector tái tạo tính duy nhất của nó.

## 3. Giới hạn với số liệu, đơn vị và quan hệ số học

### 3.1. Gần nhau về văn bản không có nghĩa là gần nhau về giá trị

Embedding có thể đặt các câu “thời gian chờ 30 giây” và “thời gian chờ 300 giây” gần nhau vì chúng nói về cùng một khái niệm. Nhưng về nghiệp vụ, hai giá trị này khác nhau gấp mười lần.

Các khác biệt số học cần được bảo toàn gồm:

- Độ lớn: `10`, `100`, `1000`.
- Dấu: `-5` và `5`.
- Số thập phân: `0.05` và `0.5`.
- Phần trăm: `0.5%` và `50%`.
- Đơn vị: `5 MB` và `5 GB`.
- Khoảng: `10–20` và `20–30`.
- Thời gian: `01/02/2026`, `2026-02-01`, `1 giờ` và `1 ngày`.
- Độ chính xác: `1.0` và `1.00` có thể tương đương về giá trị số nhưng khác ý nghĩa trong một số ngữ cảnh đo lường.

Model embedding không phải máy tính số học. Nó không bảo đảm thực hiện phép so sánh `x > 100`, chuyển đổi đơn vị, tính khoảng thời gian hoặc xác định giá trị mới nhất chỉ từ vector similarity.

### 3.2. Số liệu cần gắn với đơn vị và đối tượng

Một con số đứng riêng thường thiếu ý nghĩa. `95` có thể là 95%, 95 mili giây, 95 bản ghi hoặc mã trạng thái. Ngay cả khi câu chứa đơn vị, retrieval vẫn cần giữ liên kết giữa số liệu, tên chỉ số, đối tượng, thời điểm và điều kiện đo.

Ví dụ, hai đoạn sau có thể có embedding gần nhau:

> Tỷ lệ lỗi của dịch vụ A là 0,5% trong tuần 42.

> Tỷ lệ lỗi của dịch vụ A là 5% trong tuần 42.

Về chủ đề, chúng gần như giống nhau. Về vận hành, chênh lệch mười lần có thể làm thay đổi quyết định xử lý. Tương tự, “p95 latency là 250 ms” khác “p99 latency là 250 ms” vì percentile khác nhau.

Khi lưu số liệu, nên giữ các thuộc tính có cấu trúc như tên metric, giá trị, đơn vị, thời gian đo, đối tượng và nguồn. Nếu cần lọc hoặc so sánh, thực hiện trên trường dữ liệu có kiểu phù hợp thay vì suy ra từ embedding.

Ví dụ cấu trúc metadata minh họa:

```json
{
  "service": "checkout",
  "metric": "p95_latency",
  "value": 250,
  "unit": "ms",
  "observed_at": "2026-11-28T10:00:00Z",
  "environment": "production"
}
```

Đây là dữ liệu minh họa; kiểu lưu thực tế cần nhất quán với schema. Metadata có thể hỗ trợ lọc theo `service`, `environment` hoặc thời gian. So sánh số như `value > 200` nên thực hiện bằng truy vấn có kiểu số trong hệ thống dữ liệu phù hợp.

### 3.3. Chuẩn hóa số liệu phải giữ nguyên ý nghĩa

Chuẩn hóa giúp giảm khác biệt cách viết, nhưng có thể làm sai dữ liệu nếu bỏ đơn vị hoặc quy ước. Ví dụ:

- Chuyển `1 GB` sang byte cần thống nhất GB thập phân hay GiB nhị phân.
- Chuyển `1,5` thành `1.5` cần biết dấu phẩy là dấu thập phân hay dấu phân cách hàng nghìn theo locale.
- Chuyển ngày `03/04/2026` cần biết định dạng ngày/tháng hay tháng/ngày.
- Chuyển `500 ms` thành `0,5 s` cần giữ độ chính xác và quy tắc làm tròn.

Không xóa chuỗi gốc khi chuẩn hóa. Nên lưu giá trị gốc để hiển thị và một trường chuẩn hóa để lọc, so sánh. Với dữ liệu quan trọng, ghi rõ đơn vị chuẩn và múi giờ.

### 3.4. Tách câu hỏi ngữ nghĩa khỏi phép tính

Ví dụ câu hỏi: “Những lần deploy nào có p95 latency lớn hơn 500 ms trong 24 giờ qua?”. Có hai phần:

- Tìm hiểu ý nghĩa của `p95 latency` và tài liệu giải thích quy trình deploy.
- Lọc dữ liệu metric theo điều kiện số và khoảng thời gian.

Vector search có thể tìm runbook hoặc giải thích thuật ngữ. Truy vấn dữ liệu có cấu trúc cần thực hiện điều kiện `value > 500`, `unit = 'ms'` và `observed_at` thuộc khoảng thời gian tương ứng. Không nên yêu cầu similarity score thay thế phép lọc số học.

## 4. Giới hạn với phủ định và cực tính của phát biểu

### 4.1. Hai câu trái nghĩa có thể rất gần nhau

Embedding được huấn luyện để nắm bắt quan hệ ngữ nghĩa. Các câu có cùng chủ đề và cấu trúc thường có thể nằm gần nhau, kể cả khi một từ phủ định làm thay đổi hoàn toàn ý nghĩa:

- “Hệ thống cho phép truy cập từ mạng bên ngoài.”
- “Hệ thống không cho phép truy cập từ mạng bên ngoài.”

Hai câu nói về cùng hệ thống, cùng hành động và cùng đối tượng. Khác biệt “không” rất nhỏ về mặt ký tự nhưng quyết định chính sách. Nếu retrieval trả về câu đầu cho câu hỏi về trường hợp bị cấm, kết quả có thể gây hiểu nhầm nghiêm trọng.

Không phải embedding model nào cũng bỏ qua phủ định. Một số model có thể học được sắc thái phủ định tốt hơn model khác. Tuy nhiên, không thể mặc định vector similarity luôn phân biệt đúng cực tính trong mọi câu, nhất là với câu dài, nhiều mệnh đề hoặc ngôn ngữ chuyên ngành.

### 4.2. Phủ định có phạm vi và ngoại lệ

Phủ định không chỉ là một từ “không”. Ý nghĩa có thể phụ thuộc vào phạm vi tác động:

- “Không bật xác thực hai yếu tố cho tài khoản dịch vụ.”
- “Chỉ bật xác thực hai yếu tố cho tài khoản quản trị.”
- “Không phải mọi tài khoản đều cần xác thực hai yếu tố.”
- “Không được bỏ qua xác thực hai yếu tố, trừ tài khoản khẩn cấp đã được phê duyệt.”

Các câu trên có thể chứa cùng cụm từ chính nhưng biểu đạt quy tắc khác nhau. Cần phân biệt đối tượng, hành động, điều kiện, ngoại lệ và phạm vi áp dụng. Embedding retrieval không thay thế phân tích chính sách hoặc kiểm tra logic điều kiện.

### 4.3. Biện pháp bảo toàn phủ định

- Giữ nguyên các từ phủ định, điều kiện và ngoại lệ trong nội dung được index; không loại chúng như stop words trong pipeline xử lý văn bản.
- Khi chunking, tránh tách câu phủ định khỏi chủ thể hoặc điều kiện mà nó bổ nghĩa.
- Giữ tiêu đề, tên chính sách, trạng thái và phạm vi áp dụng trong cùng đoạn hoặc metadata.
- Với yêu cầu tuân thủ, quyền truy cập hoặc cấu hình bảo mật, xác minh cực tính bằng quy tắc hoặc trường trạng thái có cấu trúc.
- Dùng reranker hoặc bộ phân loại chuyên biệt để đánh giá quan hệ chi tiết sau bước tìm ứng viên, nếu bộ đánh giá đã được kiểm chứng trên dữ liệu tương ứng.
- Kiểm thử bằng các cặp câu chỉ khác một từ phủ định hoặc một ngoại lệ.

Ví dụ, nếu câu hỏi là “Có cho phép kết nối SSH từ Internet không?”, hệ thống nên tìm chính sách có nội dung về SSH và phạm vi Internet, sau đó kiểm tra chính xác trường `allowed`, `source_network` và ngoại lệ nếu chính sách được lưu có cấu trúc. Chỉ dựa vào điểm gần của câu “SSH được hỗ trợ” là chưa đủ để kết luận quyền truy cập.

## 5. Giới hạn với ngữ cảnh và quan hệ giữa các đoạn

### 5.1. Từ đa nghĩa và thuật ngữ theo miền nghiệp vụ

Một từ có thể mang nhiều nghĩa. “Vector”, “index”, “port”, “token”, “model” hay “cluster” có cách hiểu khác nhau trong các lĩnh vực. Embedding model dựa vào ngữ cảnh nhìn thấy trong văn bản; nếu đoạn quá ngắn hoặc thiếu thông tin miền nghiệp vụ, vector có thể phản ánh nghĩa phổ biến thay vì nghĩa mà người dùng đang cần.

Ví dụ, “port 8080” trong tài liệu mạng là cổng TCP/UDP; “port” trong ngữ cảnh khác có thể là cảng biển hoặc thao tác chuyển phần mềm sang nền tảng khác. Thêm tiêu đề, hệ thống, thành phần và đoạn giải thích giúp giảm mơ hồ.

### 5.2. Đại từ và câu hỏi phụ thuộc hội thoại

Các câu hỏi như “Nó có hỗ trợ phiên bản đó không?” hoặc “Còn giới hạn trước đây thì sao?” phụ thuộc vào các lượt trao đổi trước. Nếu chỉ embed câu hỏi cuối cùng, model có thể không biết “nó”, “phiên bản đó” hay “giới hạn trước đây” đang nói về đối tượng nào.

Trước khi truy xuất, ứng dụng có thể tạo truy vấn đã làm rõ tham chiếu dựa trên lịch sử hội thoại được phép sử dụng. Cần bảo toàn ý định và các thực thể đã xác định; không tự suy diễn thông tin chưa được người dùng cung cấp.

Ví dụ:

```text
Lịch sử:
  Người dùng: Dịch vụ payment-api đang chạy phiên bản 2.10.3.
  Trợ lý: Bạn muốn kiểm tra thay đổi nào của phiên bản này?
  Người dùng: Nó có còn hỗ trợ Java 17 không?

Truy vấn đã làm rõ:
  "payment-api phiên bản 2.10.3 có còn hỗ trợ Java 17 không?"
```

Truy vấn đã làm rõ giúp retrieval nhận được các thực thể quan trọng. Tuy nhiên, nếu câu hỏi có yêu cầu khớp phiên bản chính xác, cần tiếp tục tra cứu phiên bản bằng dữ liệu có cấu trúc.

### 5.3. Chunking có thể làm mất ngữ cảnh

Khi tài liệu dài được chia thành nhiều chunk, một đoạn có thể mất tiêu đề, phần định nghĩa, điều kiện hoặc câu giải thích ở đoạn trước. Ví dụ:

```text
Tiêu đề: Quy tắc truy cập cơ sở dữ liệu

Chunk A:
  Tài khoản ứng dụng chỉ được đọc dữ liệu trong schema được cấp.

Chunk B:
  Ngoại lệ: tài khoản migration được phép ghi trong cửa sổ triển khai.
```

Nếu chunk B được truy xuất riêng, người đọc có thể không biết ngoại lệ áp dụng cho tài khoản nào và trong điều kiện nào. Ngược lại, nếu chunk A bị tách khỏi tiêu đề, cụm “tài khoản ứng dụng” có thể không còn rõ phạm vi.

Khi thiết kế chunking:

- Giữ tiêu đề và đường dẫn mục lục cùng chunk hoặc gắn vào metadata.
- Không cắt giữa câu, bảng, danh sách điều kiện hoặc khối mã có quan hệ chặt chẽ.
- Dùng overlap có kiểm soát để giữ một phần ngữ cảnh ở ranh giới chunk.
- Lưu `documentId`, `parentId`, số thứ tự chunk, tiêu đề và phiên bản tài liệu.
- Khi một chunk được chọn, cân nhắc lấy thêm chunk lân cận hoặc đoạn cha trước khi tạo câu trả lời.
- Với bảng, giữ tiêu đề cột, đơn vị, tên hàng và chú thích khi chuyển thành văn bản.

Overlap không tự giải quyết mọi vấn đề. Chunk quá lớn làm tăng chi phí và nhiễu; chunk quá nhỏ làm mất ngữ cảnh. Cần đánh giá bằng tài liệu và câu hỏi thực tế.

### 5.4. Ngữ cảnh thời gian và phiên bản

Một đoạn có thể đúng tại thời điểm phát hành nhưng đã lỗi thời. Vector similarity không tự biết chính sách nào còn hiệu lực hoặc phiên bản nào mới nhất. Cần lưu metadata như `effectiveFrom`, `effectiveTo`, `version`, `status`, `updatedAt` và áp dụng bộ lọc phù hợp trước hoặc trong retrieval.

Nếu người dùng hỏi “quy trình hiện tại”, hệ thống phải xác định hiện tại theo múi giờ và thời điểm nghiệp vụ, rồi lọc các tài liệu còn hiệu lực. Không nên chọn một đoạn cũ chỉ vì cách diễn đạt của nó giống truy vấn hơn.

## 6. Kết hợp semantic search với tìm kiếm chính xác

Một hệ thống retrieval vững chắc thường kết hợp nhiều tín hiệu:

| Loại thông tin trong câu hỏi | Cơ chế phù hợp | Vai trò của embedding |
|---|---|---|
| Ý định hoặc mô tả bằng ngôn ngữ tự nhiên | Semantic search | Tìm đoạn có nội dung gần nghĩa |
| Mã ticket, SKU, UUID, IP, hash | Exact lookup hoặc lexical search | Tìm tài liệu ngữ nghĩa liên quan sau khi định danh đúng đối tượng |
| Giá trị số, khoảng, đơn vị, thời gian | Truy vấn dữ liệu có kiểu và bộ lọc | Tìm giải thích, tài liệu hướng dẫn hoặc ngữ cảnh liên quan |
| Phủ định, điều kiện, ngoại lệ | Bộ lọc/rule, reranker và kiểm tra nội dung | Tìm ứng viên có cùng chủ đề |
| Đại từ, câu hỏi nối tiếp | Query rewriting có lịch sử | Tìm tài liệu sau khi làm rõ thực thể |
| Chủ đề rộng trong tài liệu dài | Semantic search kết hợp parent/neighbor retrieval | Tìm chunk ứng viên |

### 6.1. Luồng truy xuất kết hợp

```mermaid
flowchart TD
    A[Người dùng đặt câu hỏi] --> B[Phân tích ý định và thực thể]
    B --> C[Chuẩn hóa mã, số, đơn vị và thời gian]
    C --> D[Viết lại truy vấn theo ngữ cảnh]
    D --> E[Semantic search bằng VectorStore]
    D --> F[Exact lookup / keyword search]
    D --> G[Truy vấn dữ liệu có cấu trúc]
    E --> H[Hợp nhất và xếp hạng ứng viên]
    F --> H
    G --> H
    H --> I[Kiểm tra mã, giá trị, phủ định, phiên bản]
    I --> J[Lấy thêm ngữ cảnh cần thiết]
    J --> K[Tạo câu trả lời có dẫn nguồn]
```

Các nhánh không nhất thiết đều chạy trong mọi truy vấn. Bộ phân tích có thể quyết định nhánh nào cần thiết dựa trên nội dung câu hỏi và yêu cầu nghiệp vụ. Với dữ liệu nhạy cảm, quyền truy cập phải được áp dụng trước khi nội dung được đưa vào context.

### 6.2. Ví dụ semantic retrieval bằng Spring AI

`VectorStore` cung cấp abstraction tìm kiếm tương đồng. Ví dụ sau lấy một tập ứng viên ngữ nghĩa để xử lý tiếp:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> findSemanticCandidates(String query) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(20)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`topK(20)` chỉ giới hạn số ứng viên được lấy theo cách xếp hạng của vector store. Nó không bảo đảm 20 tài liệu đều đúng, và cũng không bảo đảm kết quả có mã định danh hoặc số liệu chính xác. Tập ứng viên cần được lọc, hợp nhất hoặc xếp hạng lại theo yêu cầu của ứng dụng.

### 6.3. Bổ sung exact lookup và keyword search

Spring AI `VectorStore` tập trung vào abstraction lưu và tìm kiếm vector. Tìm kiếm từ khóa hoặc tra cứu chính xác có thể do PostgreSQL, OpenSearch, Elasticsearch, hệ thống nghiệp vụ hoặc một thành phần riêng đảm nhiệm. Cách tích hợp phụ thuộc backend và kiến trúc ứng dụng.

Ví dụ ở mức orchestration, trong đó `keywordIndex` và `identifierRepository` là các thành phần do ứng dụng định nghĩa:

```java
List<Document> semanticHits = vectorSearch.findSemanticCandidates(query);
List<Document> lexicalHits = keywordIndex.search(query);

Identifier identifier = identifierParser.findIdentifier(query);
List<Document> exactHits = identifier == null
        ? List.of()
        : identifierRepository.findDocumentsByExactId(identifier.value());

List<Document> candidates = candidateFusion.merge(
        semanticHits,
        lexicalHits,
        exactHits
);
```

Đây là ví dụ kiến trúc, không phải các API có sẵn của Spring AI. `keywordIndex`, `identifierParser`, `identifierRepository` và `candidateFusion` là abstraction của ứng dụng. Cần khử trùng lặp theo ID tài liệu và giữ lại nguồn, thứ hạng, loại tín hiệu đã tìm thấy mỗi ứng viên.

Có thể hợp nhất thứ hạng bằng Reciprocal Rank Fusion (RRF) khi có nhiều danh sách kết quả:

\[
\operatorname{RRF}(d)=\sum_{r\in R}\frac{1}{k+\operatorname{rank}_r(d)}
\]

Trong đó `R` là các danh sách xếp hạng, `rank` là vị trí của tài liệu trong một danh sách và `k` là hằng số làm trơn. RRF giúp kết hợp các thứ hạng có thang điểm khác nhau mà không cần so sánh trực tiếp cosine score với điểm BM25. Sau khi hợp nhất, ứng dụng vẫn cần kiểm tra các điều kiện bắt buộc như ID chính xác, trạng thái và phạm vi quyền truy cập.

## 7. Thiết kế metadata và nội dung index

### 7.1. Giữ cả nội dung đọc được và trường có cấu trúc

Một bản ghi tài liệu có thể chứa phần văn bản để embedding và metadata để lọc hoặc định danh. Ví dụ metadata:

```json
{
  "documentId": "runbook-042",
  "parentId": "runbook-database-access",
  "title": "Quy trình cấp quyền cơ sở dữ liệu",
  "version": "3.2.1",
  "status": "ACTIVE",
  "service": "payment-api",
  "environment": "production",
  "tenantId": "tenant-17",
  "effectiveFrom": "2026-10-01"
}
```

Các giá trị này chỉ là ví dụ. Metadata nên có kiểu và quy ước thống nhất, đặc biệt với thời gian, số, ID và trạng thái. Đừng chỉ nhúng toàn bộ metadata vào một chuỗi văn bản rồi kỳ vọng model luôn lọc chính xác.

### 7.2. Đưa ngữ cảnh cần thiết vào văn bản chunk

Với các đoạn nội dung phụ thuộc tiêu đề hoặc đối tượng, có thể tạo văn bản index theo dạng:

```text
Tài liệu: Quy trình cấp quyền cơ sở dữ liệu
Phiên bản: 3.2.1
Mục: Tài khoản ứng dụng
Phạm vi: payment-api, môi trường production

Tài khoản ứng dụng chỉ được đọc dữ liệu trong schema đã được cấp.
Mọi quyền ghi phải được phê duyệt riêng và có thời hạn.
```

Đưa tiêu đề và phạm vi vào chunk giúp vector mang thêm tín hiệu ngữ cảnh. Tuy nhiên, ID, phiên bản và quyền truy cập quan trọng vẫn cần được lưu ở trường có cấu trúc để kiểm tra chính xác.

### 7.3. Lọc metadata không thay thế xác thực quyền

Filter theo `tenantId`, `environment`, `status` hoặc phạm vi tài liệu giúp giới hạn ứng viên. Nhưng ứng dụng vẫn phải xác minh danh tính và quyền của người dùng tại tầng truy cập dữ liệu. Không được để người dùng tự truyền filter tùy ý rồi coi đó là cơ chế phân quyền.

Với dữ liệu nhiều tenant, cần bảo đảm bộ lọc tenant và quyền truy cập được áp dụng nhất quán cho cả semantic search, keyword search, exact lookup và bước lấy chunk lân cận. Một nhánh retrieval bỏ quên filter có thể làm rò rỉ nội dung dù nhánh vector đã lọc đúng.

## 8. Reranking và kiểm tra sau retrieval

Reranker nhận truy vấn và các ứng viên rồi đánh giá mức độ liên quan chi tiết hơn. Nó có thể cải thiện thứ tự khi embedding similarity chưa đủ phân biệt các đoạn gần nghĩa. Tuy nhiên, reranker cũng có thể mắc lỗi với mã định danh, số liệu hoặc phủ định nếu model không được huấn luyện và đánh giá cho các trường hợp đó.

Nên xem reranker là một bước xếp hạng ứng viên, kết hợp với các kiểm tra có tính quyết định:

- Mã định danh có khớp chính xác không?
- Số liệu và đơn vị có đúng với điều kiện truy vấn không?
- Phát biểu có cùng cực tính không, hay chứa phủ định/ngoại lệ làm thay đổi nghĩa?
- Tài liệu có đúng phiên bản, thời điểm và phạm vi không?
- Người dùng có quyền đọc tài liệu và các chunk liên quan không?
- Đoạn được chọn có đủ ngữ cảnh để diễn giải không?

Nếu điều kiện bắt buộc không đạt, cần loại kết quả hoặc yêu cầu làm rõ. Không nên để điểm reranker cao ghi đè một sai khác ID hay một điều kiện nghiệp vụ không thỏa mãn.

## 9. Đánh giá các giới hạn bằng tập kiểm thử chuyên biệt

Tập đánh giá retrieval cần có các ví dụ kiểm tra chính xác những khác biệt mà embedding dễ làm mờ. Không nên chỉ dùng câu hỏi chung chung về chủ đề.

### 9.1. Bộ trường hợp kiểm thử

| Nhóm | Cặp hoặc tình huống kiểm thử | Điều cần xác nhận |
|---|---|---|
| Mã định danh | `GW-HCM-02` và `GW-HCM-20` | Kết quả đúng ID được ưu tiên; không trả nhầm mã gần giống |
| Số 0 đầu | `CUS-00047` và `CUS-47` | Giữ quy tắc chuẩn hóa và tính duy nhất của mã |
| Phiên bản | `2.10.3` và `2.1.3` | Không nhầm phiên bản khi truy vấn chính xác |
| Số liệu | `30 giây` và `300 giây` | Bảo toàn giá trị và đơn vị |
| Phần trăm | `0,5%` và `5%` | Không nhầm độ lớn hoặc locale |
| Dấu âm | `-5°C` và `5°C` | Bảo toàn dấu và đơn vị |
| Phủ định | “được phép” và “không được phép” | Kết quả giữ đúng cực tính |
| Ngoại lệ | “chỉ trừ tài khoản khẩn cấp” | Giữ phạm vi ngoại lệ và điều kiện |
| Ngữ cảnh | “Nó hỗ trợ phiên bản đó không?” | Truy vấn được làm rõ đúng thực thể từ hội thoại |
| Chunk boundary | Điều kiện ở chunk trước, ngoại lệ ở chunk sau | Lấy đủ đoạn liên quan để hiểu toàn bộ quy tắc |
| Thời gian | Tài liệu cũ và tài liệu đang hiệu lực | Chọn đúng phiên bản theo thời điểm hỏi |

### 9.2. Chỉ số và cách đọc kết quả

Một số chỉ số retrieval phổ biến vẫn hữu ích:

- **Recall@K:** tài liệu liên quan có xuất hiện trong K kết quả đầu không?
- **Precision@K:** bao nhiêu kết quả đầu thực sự liên quan?
- **MRR:** kết quả liên quan đầu tiên xuất hiện ở vị trí nào?
- **nDCG@K:** thứ tự kết quả có phản ánh mức độ liên quan đã gán nhãn không?

Với bài toán chính xác, nên bổ sung chỉ số theo yêu cầu nghiệp vụ:

- Tỷ lệ khớp chính xác mã định danh.
- Tỷ lệ sai khác giá trị số hoặc đơn vị.
- Tỷ lệ đảo cực tính với câu phủ định.
- Tỷ lệ chọn sai phiên bản hoặc tài liệu hết hiệu lực.
- Tỷ lệ truy xuất thiếu ngữ cảnh cần thiết.
- Tỷ lệ từ chối đúng khi không có tài liệu phù hợp.

Đánh giá retrieval và đánh giá câu trả lời là hai bước khác nhau. Một tài liệu có thể được truy xuất đúng nhưng câu trả lời vẫn tính sai hoặc diễn giải sai. Ngược lại, câu trả lời nghe hợp lý không chứng minh retrieval đã chọn đúng nguồn. Cần kiểm tra cả tài liệu ứng viên lẫn câu trả lời cuối cùng có dẫn chứng.

### 9.3. Dùng cặp truy vấn đối nghịch

Tạo các cặp truy vấn chỉ khác một chi tiết quan trọng:

- “Gateway `GW-HCM-02` có lỗi gì?” và “Gateway `GW-HCM-20` có lỗi gì?”.
- “Timeout lớn hơn 30 giây” và “Timeout nhỏ hơn 30 giây”.
- “Cho phép truy cập SSH từ Internet” và “Không cho phép truy cập SSH từ Internet”.
- “Phiên bản 2.10.3” và “Phiên bản 2.1.3”.

Nếu hai truy vấn trả về cùng một đối tượng hoặc cùng một chính sách mà không phân biệt được điều kiện, pipeline cần thêm exact lookup, structured filter hoặc kiểm tra logic. Tăng `topK` hay thay threshold không giải quyết được sai lệch bản chất này.

## 10. Quy trình thiết kế retrieval có kiểm soát

Một quy trình triển khai thực tế có thể đi theo các bước sau:

1. **Phân tích truy vấn:** nhận diện ý định, mã định danh, số, đơn vị, dấu phủ định, điều kiện và tham chiếu hội thoại.
2. **Chuẩn hóa có kiểm soát:** chuẩn hóa cách viết theo quy ước miền nghiệp vụ, giữ lại chuỗi gốc và không làm mất số 0 đầu, dấu hoặc đơn vị.
3. **Chọn nguồn dữ liệu:** dùng `VectorStore` cho nội dung ngữ nghĩa; dùng chỉ mục từ khóa cho cụm từ và mã; dùng cơ sở dữ liệu có cấu trúc cho phép so sánh, lọc và tra cứu chính xác.
4. **Áp dụng phạm vi:** lọc theo tenant, quyền, trạng thái, phiên bản và thời gian hiệu lực ở tất cả các nhánh tìm kiếm.
5. **Hợp nhất ứng viên:** khử trùng lặp, giữ lại nguồn và thứ hạng của từng nhánh, sau đó rerank nếu cần.
6. **Kiểm tra điều kiện bắt buộc:** đối chiếu ID, số liệu, đơn vị, cực tính và phiên bản trước khi đưa tài liệu vào context.
7. **Bổ sung ngữ cảnh:** lấy tiêu đề, chunk cha hoặc chunk lân cận khi cần để giữ nguyên điều kiện và ngoại lệ.
8. **Tạo câu trả lời có căn cứ:** chỉ khẳng định những gì nguồn hỗ trợ; nêu rõ khi thiếu dữ liệu hoặc có xung đột giữa các nguồn.
9. **Đánh giá và theo dõi:** ghi lại truy vấn, model embedding, cấu hình chunking, filter, metric, thứ hạng, nguồn được chọn và lỗi thực tế để cải tiến tập đánh giá.

Khi thay embedding model, tokenizer, chiến lược chunking hoặc backend, cần chạy lại bộ kiểm thử chuyên biệt. Một model mới có thể cải thiện truy vấn ngữ nghĩa chung nhưng thay đổi cách xử lý mã hiếm, số liệu hoặc ngôn ngữ chuyên ngành.

## 11. Những cách hiểu sai thường gặp

| Cách hiểu sai | Cách hiểu đúng |
|---|---|
| Hai vector gần nhau nghĩa là hai mã giống nhau. | Vector similarity chỉ cho biết quan hệ hình học; mã định danh cần exact lookup hoặc kiểm tra chuỗi. |
| Embedding hiểu được số nên có thể so sánh số. | Embedding không thay thế phép tính và truy vấn dữ liệu có kiểu. |
| Từ “không” luôn được model xử lý chính xác. | Khả năng phân biệt phủ định phụ thuộc model và ngữ cảnh; phải kiểm thử các cặp trái nghĩa. |
| Chunk nào gần nhất cũng đủ ngữ cảnh. | Chunk có thể thiếu tiêu đề, điều kiện, ngoại lệ hoặc phần giải thích ở đoạn lân cận. |
| Tăng threshold sẽ loại mọi kết quả sai. | Threshold chỉ lọc theo score của metric; nó không bảo đảm khớp ID, số hoặc cực tính. |
| Metadata trong vector store tự động bảo vệ dữ liệu. | Phân quyền phải được thực thi nhất quán ở mọi nhánh retrieval và tầng truy cập dữ liệu. |
| Reranker luôn sửa được lỗi embedding. | Reranker cải thiện xếp hạng ứng viên nhưng không bảo đảm điều kiện nghiệp vụ chính xác. |

## 12. Ghi nhớ

- Embedding là biểu diễn ngữ nghĩa có mất mát; không phải kho lưu trữ nguyên văn, công cụ tính toán hay bộ suy luận logic.
- Mã định danh như SKU, ticket ID, UUID, IP và hash cần exact lookup hoặc lexical search khi phải khớp chính xác.
- Số liệu phải đi kèm đơn vị, đối tượng, thời điểm và quy ước chuẩn hóa. Phép so sánh số nên chạy trên dữ liệu có kiểu.
- Phủ định, điều kiện và ngoại lệ có thể làm đảo nghĩa dù phần lớn từ ngữ giống nhau. Hãy giữ chúng khi chunking và xác minh bằng dữ liệu hoặc quy tắc phù hợp.
- Ngữ cảnh hội thoại, tiêu đề, phiên bản và các chunk lân cận có thể quyết định ý nghĩa của một đoạn được truy xuất.
- Spring AI `VectorStore` là một phần của pipeline. Kết hợp nó với exact lookup, keyword search, metadata filter, reranking và đánh giá chuyên biệt khi bài toán yêu cầu.
- Đo riêng chất lượng retrieval, tính chính xác của chi tiết và chất lượng câu trả lời cuối cùng.

Khi phân chia đúng vai trò giữa semantic search và các cơ chế tra cứu chính xác, ứng dụng Spring AI có thể tận dụng ưu điểm của embedding mà vẫn kiểm soát được những khác biệt nhỏ nhưng quan trọng trong mã định danh, số liệu, phủ định và ngữ cảnh.
