# Xử lý nguồn trùng, tài liệu nhiều trang và phiên bản khác nhau

Trong một ứng dụng Retrieval-Augmented Generation (RAG), một câu trả lời có thể được hỗ trợ bởi nhiều chunk cùng trỏ đến một tài liệu, nhiều trang của một tài liệu hoặc các bản phát hành khác nhau của cùng một chính sách. Nếu hệ thống hiển thị từng chunk như một nguồn độc lập, danh sách citation dễ bị lặp và khó đọc. Nếu gộp quá mạnh theo tên tệp hoặc nội dung, hệ thống lại có thể làm mất nguồn gốc, số trang hoặc khác biệt giữa các phiên bản.

Thiết kế citation cần phân biệt ba khái niệm: **nguồn logic** mà người dùng nhận diện, **bản phát hành cụ thể** của nguồn và **đoạn bằng chứng** được dùng để tạo câu trả lời. Một nguồn có thể có nhiều phiên bản; mỗi phiên bản có nhiều trang; mỗi trang có thể sinh ra nhiều chunk. Citation cần giữ đủ mối liên hệ này để người đọc kiểm chứng đúng nội dung, đúng vị trí và đúng thời điểm.

Bài học thuộc chương **Dẫn nguồn** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt nguồn logic, phiên bản tài liệu, trang và chunk được truy xuất.
- Nhận diện nguồn trùng và chunk trùng mà vẫn giữ được provenance.
- Gộp citation cho nhiều chunk cùng tài liệu nhưng bảo toàn các trang và đoạn bằng chứng.
- Xử lý chunk đi qua ranh giới trang và quy ước đánh số trang.
- Phân biệt phiên bản hiện hành, phiên bản lịch sử và phiên bản có hiệu lực theo thời gian.
- Chọn chính sách citation khi nhiều phiên bản hoặc nhiều nguồn có nội dung mâu thuẫn.
- Tạo citation có cấu trúc từ metadata của `Document` trong Spring AI.
- Kiểm tra quyền truy cập và bảo đảm liên kết citation trỏ đến đúng bản nguồn.

## 1. Ba lớp định danh cần có

Một lỗi phổ biến là dùng tên tệp làm định danh duy nhất cho citation. Tên tệp có thể đổi, nhiều thư mục có thể có cùng tên, và một tài liệu có thể được phát hành nhiều lần. Để xử lý đúng, nên tách ít nhất ba lớp:

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| Nguồn logic (`sourceDocumentId`) | Tài liệu mà người dùng nhận diện xuyên suốt các lần sửa đổi | `HR-LEAVE-POLICY` |
| Phiên bản nguồn (`sourceVersion`) | Một bản phát hành cụ thể hoặc revision của tài liệu | `v4`, `2026-10`, revision `a83f...` |
| Đơn vị bằng chứng (`chunkId`) | Một đoạn nội dung đã được trích xuất và lập chỉ mục từ một phiên bản | `HR-LEAVE-POLICY:v4:chunk:0017` |

Ngoài ra, mỗi chunk cần vị trí nguồn, ví dụ số trang, đường dẫn heading, ID bảng, dòng hoặc offset. Vị trí này cho phép ứng dụng đưa người đọc đến đúng đoạn trong bản gốc.

Quan hệ dữ liệu thường là:

```mermaid
flowchart TD
    S[Source document: HR-LEAVE-POLICY] --> V1[Version v3]
    S --> V2[Version v4]
    V1 --> P11[Page 11]
    V1 --> P12[Page 12]
    V2 --> P21[Page 11]
    V2 --> P22[Page 12]
    P21 --> C211[Chunk 0017]
    P21 --> C212[Chunk 0018]
    P22 --> C221[Chunk 0019]
```

Một citation có thể trỏ đến một chunk, nhiều chunk, một trang hoặc một khoảng trang. Nhưng nó phải luôn xác định được phiên bản nguồn mà bằng chứng xuất phát từ đó.

## 2. Phân biệt nguồn trùng với nội dung trùng

Hai tài liệu có thể giống nhau về nội dung nhưng vẫn là hai nguồn khác nhau. Ví dụ, một quy định được đăng trên cổng nhân sự và một bản sao PDF được gửi qua email có cùng văn bản. Ngược lại, cùng một nguồn logic có thể có hai phiên bản khác nội dung.

Không nên dùng một phép so sánh duy nhất cho mọi loại trùng lặp.

| Loại trùng | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Trùng định danh nguồn | Hai bản ghi cùng `sourceDocumentId` và cùng version | Khử trùng lặp bản ghi ingest theo khóa nguồn/version |
| Trùng file byte | Hai đường dẫn chứa cùng một PDF | Có thể lưu một bản vật lý, nhưng giữ alias và nguồn gốc từng vị trí |
| Trùng nội dung sau trích xuất | PDF và HTML có văn bản giống nhau | Xác định nguồn có thẩm quyền; giữ liên kết đến các bản sao nếu cần |
| Trùng chunk trong cùng phiên bản | Một chunk được nạp lặp do job chạy lại | Upsert theo `chunkId` ổn định hoặc loại bản ghi trùng |
| Chunk gần trùng do overlap | Hai chunk liền kề lặp một phần câu | Giữ chunk cần thiết, hợp nhất citation theo đoạn nguồn |
| Nội dung giống ở hai phiên bản | v3 và v4 chưa đổi một mục | Không gộp mất version; giữ quan hệ phiên bản và hiệu lực |
| Nội dung giống ở hai nguồn độc lập | Hai chính sách cùng trích một điều khoản | Có thể hiển thị nguồn chính và nguồn đối chiếu nếu cần |

**Trùng nội dung không đồng nghĩa với cùng provenance.** Nếu hai tài liệu có nội dung giống nhau nhưng chủ sở hữu, trạng thái phê duyệt hoặc quyền truy cập khác nhau, gộp chúng thành một nguồn duy nhất có thể làm sai citation và phân quyền.

## 3. Chọn nguồn có thẩm quyền khi có bản sao

Khi phát hiện bản sao, hệ thống cần xác định nguồn nào là nguồn có thẩm quyền cho loại câu hỏi đang trả lời. Ví dụ:

- Chính sách nhân sự đã phê duyệt trong hệ thống quản lý tài liệu là nguồn chính thức.
- Bản PDF tải xuống hoặc bản đính kèm email có thể là bản sao tham khảo.
- Một trang FAQ có thể diễn giải chính sách nhưng không thay thế văn bản ban hành.
- Bản dịch có thể hữu ích cho người đọc nhưng cần liên kết với bản gốc được phê duyệt.

Có thể lưu quan hệ nguồn như `canonicalSourceId`, `duplicateOf`, `sourceAuthority` hoặc `sourceRelationship`. Những trường này phải do quy trình quản trị hoặc backend xác định, không để LLM tự suy ra từ nội dung.

Một quy tắc chọn nguồn có thể xét:

1. Trạng thái phê duyệt và hiệu lực.
2. Chủ sở hữu dữ liệu và hệ thống phát hành chính thức.
3. Phiên bản và thời điểm cập nhật.
4. Phạm vi áp dụng và tenant.
5. Quyền người dùng được phép xem.
6. Khả năng truy ngược đến bản gốc.

Nếu chưa xác định được nguồn chính thức, có thể hiển thị nhiều nguồn với nhãn rõ ràng hoặc nêu rằng các nguồn có nội dung tương tự. Không âm thầm chọn một bản chỉ vì nó có điểm similarity cao hơn.

## 4. Khử trùng lặp chunk bằng định danh ổn định

Trong quá trình ingest, mỗi chunk nên có ID xác định từ nguồn, version và vị trí hoặc thứ tự chunk. Ví dụ:

```text
HR-LEAVE-POLICY:v4:chunk:0017
HR-LEAVE-POLICY:v4:chunk:0018
HR-LEAVE-POLICY:v4:chunk:0019
```

Khi nhiều query trả về cùng một chunk, dùng ID này để giữ một bản candidate. Nếu dùng ID vector store hoặc `Document.getId()`, cần bảo đảm ID đó thực sự ổn định qua các lần truy xuất và không bị tái sử dụng cho nội dung khác.

Ví dụ loại trùng đơn giản:

```java
Map<String, Document> uniqueByChunkId = new LinkedHashMap<>();

for (Document document : retrievedDocuments) {
    Object rawChunkId = document.getMetadata().get("chunkId");
    String chunkId = rawChunkId == null
        ? document.getId()
        : rawChunkId.toString();

    if (chunkId == null || chunkId.isBlank()) {
        throw new IllegalArgumentException(
            "Document thiếu chunkId hoặc document ID ổn định");
    }

    uniqueByChunkId.putIfAbsent(chunkId, document);
}

List<Document> uniqueDocuments = List.copyOf(uniqueByChunkId.values());
```

Đoạn code minh họa deduplication theo chunk ID. Nếu cùng ID xuất hiện với text hoặc version khác nhau, đó là dấu hiệu xung đột dữ liệu; không nên tùy tiện giữ bản đầu tiên. Cần phát hiện xung đột, ghi log theo ID và xử lý theo chính sách ingest.

### 4.1. Không gộp hai phiên bản thành một chunk

Giả sử chunk số 17 trong v3 và chunk số 17 trong v4 có nội dung giống nhau. Chúng vẫn thuộc hai phiên bản khác nhau:

```text
HR-LEAVE-POLICY:v3:chunk:0017
HR-LEAVE-POLICY:v4:chunk:0017
```

Nếu câu hỏi về chính sách hiện hành, retrieval nên lọc v4 hoặc version đang có hiệu lực. Nếu câu hỏi hỏi “quy định năm trước là gì?”, v3 có thể là bằng chứng cần thiết. Không loại một version chỉ vì text trùng; trạng thái hiệu lực và câu hỏi quyết định version phù hợp.

### 4.2. Overlap không phải lúc nào cũng là duplicate

Chunking có thể lặp một phần nội dung giữa hai chunk liền kề để giữ ngữ cảnh. Hai chunk có phần text chung nhưng vẫn mang các câu hoặc điều kiện khác nhau. Không nên xóa một chunk chỉ vì một phần nội dung trùng nhau.

Nên phân biệt:

- Cùng `chunkId`: cùng đơn vị bằng chứng, thường chỉ cần một candidate.
- Khác `chunkId` nhưng cùng source/version và overlap một phần: có thể là hai đoạn liên tiếp; giữ nếu cả hai cần thiết.
- Nội dung hoàn toàn giống nhưng vị trí khác: kiểm tra parser có lặp header/footer hoặc trích xuất trùng hay không.
- Nội dung giống ở source/version khác: giữ provenance riêng và áp dụng chính sách nguồn.

## 5. Gộp citation cho nhiều chunk của cùng tài liệu

Một câu trả lời có thể dùng nhiều chunk từ cùng một tài liệu. Nếu hiển thị từng chunk thành một citation độc lập, người đọc có thể thấy danh sách lặp như:

```text
[1] Sổ tay nhân viên, trang 12
[2] Sổ tay nhân viên, trang 12
[3] Sổ tay nhân viên, trang 13
```

Có thể gộp thành một nguồn hiển thị:

```text
[1] Sổ tay nhân viên, phiên bản v4, trang 12–13
```

Việc gộp chỉ nên áp dụng ở lớp trình bày citation. Bên trong, ứng dụng vẫn cần giữ danh sách chunk và vị trí cụ thể đã hỗ trợ câu trả lời. Như vậy, citation gọn hơn nhưng vẫn có thể xác minh từng nhận định.

Một khóa nhóm citation thường gồm:

```text
sourceDocumentId + sourceVersion
```

Không nhóm chỉ theo `title` hoặc tên tệp vì hai tài liệu khác nhau có thể cùng tên. Nếu một tài liệu có nhiều bản dịch hoặc nhiều representation, cần thêm loại representation hoặc language vào khóa khi phù hợp.

### 5.1. Gộp các trang liên tiếp

Nếu các chunk được dùng nằm ở trang 12, 13 và 14 của cùng một version, giao diện có thể hiển thị khoảng trang 12–14. Nếu các trang là 12 và 17, không nên hiển thị 12–17 như thể toàn bộ các trang ở giữa đều hỗ trợ câu trả lời. Nên hiển thị `trang 12, 17` hoặc hai khoảng riêng.

Một cách xử lý:

1. Nhóm chunk theo `sourceDocumentId` và `sourceVersion`.
2. Thu thập số trang duy nhất của các chunk thực sự được dùng.
3. Sắp xếp trang tăng dần.
4. Gộp các số trang liên tiếp thành từng khoảng.
5. Giữ danh sách chunk ID và offset để truy xuất đoạn cụ thể.

Ví dụ:

| Trang có bằng chứng | Hiển thị gợi ý |
|---|---|
| 4, 5, 6 | Trang 4–6 |
| 4, 6, 7 | Trang 4, 6–7 |
| 4, 9 | Trang 4, 9 |
| 4, 5, 9, 10, 11 | Trang 4–5, 9–11 |

### 5.2. Giữ các đoạn bằng chứng bên trong citation nhóm

Citation nhóm có thể chứa nhiều đoạn bằng chứng:

```json
{
  "sourceDocumentId": "HR-LEAVE-POLICY",
  "sourceVersion": "v4",
  "title": "Sổ tay nhân viên",
  "pageRanges": [[12, 13]],
  "evidence": [
    {"chunkId": "HR-LEAVE-POLICY:v4:chunk:0017", "page": 12},
    {"chunkId": "HR-LEAVE-POLICY:v4:chunk:0018", "page": 12},
    {"chunkId": "HR-LEAVE-POLICY:v4:chunk:0019", "page": 13}
  ]
}
```

Đây là cấu trúc minh họa. `pageRanges` phục vụ hiển thị; `evidence` giữ quan hệ đến từng chunk thực sự được dùng. Không nên chỉ lưu khoảng trang rồi bỏ các chunk ID, vì sau này khó xác định đoạn nào hỗ trợ nhận định nào.

## 6. Tài liệu nhiều trang và chunk đi qua ranh giới trang

Tài liệu PDF có thể có đoạn văn hoặc bảng kéo dài qua hai trang. Chunker có thể tạo một chunk bắt đầu ở cuối trang 12 và kết thúc ở đầu trang 13. Citation khi đó phải phản ánh đúng phạm vi bằng chứng.

Một số trường metadata hữu ích:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `pageStart` | `12` | Trang đầu tiên có nội dung trong chunk |
| `pageEnd` | `13` | Trang cuối cùng có nội dung trong chunk |
| `pageNumbers` | `[12, 13]` | Danh sách trang thực sự được chunk sử dụng |
| `startOffset` | `18240` | Offset bắt đầu trong representation đã trích xuất |
| `endOffset` | `19510` | Offset kết thúc |
| `sectionPath` | `Nghỉ phép > Điều kiện` | Đường dẫn cấu trúc nguồn |
| `chunkId` | `...:chunk:0019` | Định danh bằng chứng |

Nếu chỉ lưu `pageNumber=12` trong khi chunk chứa cả nội dung trang 13, citation có thể dẫn thiếu. Nếu lưu khoảng trang 12–13, cần bảo đảm cả hai trang thực sự có nội dung trong chunk, không suy ra chỉ từ số thứ tự chunk.

### 6.1. Quy ước số trang PDF

PDF thường có chỉ số trang vật lý bắt đầu từ 1 trong giao diện đọc, nhưng thư viện xử lý PDF có thể dùng index bắt đầu từ 0. Một tài liệu cũng có thể có số trang in trên giấy khác với vị trí trang vật lý, ví dụ phần mở đầu dùng số La Mã.

Nên phân biệt:

- `physicalPageIndex`: index theo API parser, có thể bắt đầu từ 0.
- `physicalPageNumber`: số trang vật lý hiển thị trong PDF, thường bắt đầu từ 1.
- `printedPageLabel`: nhãn trang in trên tài liệu, ví dụ `iv`, `1`, `A-3`.

Citation hiển thị cho người dùng nên dùng quy ước quen thuộc của tài liệu hoặc giao diện PDF, đồng thời có thể giữ physical page để mở đúng vị trí. Không cộng hoặc trừ 1 tùy tiện ở nhiều lớp khác nhau; hãy chuyển đổi một lần tại ranh giới parser và ghi rõ quy ước.

### 6.2. Bảng và hình trải qua nhiều trang

Một bảng có thể có tiêu đề ở trang trước và các hàng tiếp tục ở trang sau. Nếu parser tách bảng thành các chunk riêng, metadata cần giữ ID bảng, tiêu đề cột và trang tương ứng. Citation có thể dẫn đến nhiều trang, nhưng ứng dụng nên chỉ ra hàng hoặc phần bảng hỗ trợ kết luận khi có thể.

Với hình ảnh, sơ đồ hoặc biểu đồ, OCR/caption có thể được lưu thành text chunk. Citation cần trỏ đến trang chứa hình và metadata cần phân biệt nội dung OCR/caption với văn bản gốc. Không nên dẫn một trang chỉ vì chunk gần vị trí đó nếu hình thực tế nằm ở trang khác.

## 7. Phiên bản tài liệu là một phần của citation

Một tài liệu logic có thể có nhiều phiên bản: bản nháp, bản phê duyệt, bản đang hiệu lực, bản hết hiệu lực hoặc bản được lưu để kiểm toán. Citation chỉ ghi tên tài liệu mà không ghi version có thể khiến người đọc mở nhầm bản.

Metadata version nên có các trường phù hợp:

| Trường | Mục đích |
|---|---|
| `sourceVersion` | Revision ID hoặc số phiên bản ổn định |
| `publishedAt` | Thời điểm phát hành |
| `effectiveFrom` | Thời điểm bắt đầu hiệu lực |
| `effectiveTo` | Thời điểm kết thúc hiệu lực, nếu có |
| `approvalStatus` | Trạng thái phê duyệt |
| `supersedesVersion` | Phiên bản bị thay thế |
| `isCurrent` | Có phải phiên bản hiện hành theo chính sách hay không |
| `sourceSnapshotId` | Định danh bất biến của bản nguồn đã ingest |

`publishedAt` và `effectiveFrom` có thể khác nhau. Một chính sách được phát hành ngày 10/10 nhưng chỉ có hiệu lực từ 01/11. Nếu người dùng hỏi “quy định có hiệu lực ngày 20/10 là gì?”, version mới chưa chắc là đáp án đúng dù đã được phát hành.

Không nên chỉ dựa vào tên file như `policy-final-v2.pdf` để xác định version. Hãy lấy revision từ hệ thống nguồn hoặc quản lý một ID nội bộ bất biến.

## 8. Chọn phiên bản theo ý nghĩa câu hỏi

Chính sách chọn version cần dựa trên ý định và thời điểm được hỏi.

| Câu hỏi | Phiên bản nên ưu tiên |
|---|---|
| “Chính sách hiện hành quy định gì?” | Bản được xác nhận đang có hiệu lực tại thời điểm truy vấn |
| “Ngày 20/10/2026 quy định thế nào?” | Bản có khoảng hiệu lực bao phủ ngày 20/10/2026 |
| “Bản trước khi sửa đổi có nội dung gì?” | Version trước đó, được xác định qua lịch sử revision |
| “Điểm khác nhau giữa v3 và v4?” | Cả hai version, giữ citation riêng cho từng bản |
| “Ai phê duyệt bản mới?” | Bản phát hành cùng metadata phê duyệt có thẩm quyền |

Với câu hỏi về hiện tại, backend có thể áp dụng filter version hiện hành trước retrieval. Với câu hỏi lịch sử, cần xác định thời điểm và truy xuất version có hiệu lực tương ứng. Nếu thời điểm chưa rõ và có thể làm thay đổi câu trả lời, hỏi lại người dùng hoặc nêu rõ giả định.

Không nên lấy chunk của v3 và v4 rồi gộp thành một citation duy nhất. Nếu câu trả lời so sánh hai version, hãy hiển thị hai nguồn hoặc hai nhãn version rõ ràng để người đọc thấy nhận định nào thuộc bản nào.

## 9. Xử lý nội dung thay đổi giữa các phiên bản

Một bản phát hành mới có thể:

- Thay đổi một đoạn nhỏ trong khi các trang khác giữ nguyên.
- Chèn hoặc xóa trang làm số trang của các phần sau dịch chuyển.
- Đổi bố cục khiến cùng một điều khoản chuyển sang trang khác.
- Thay tiêu đề, số điều khoản hoặc cấu trúc bảng.
- Chỉ đổi metadata phát hành mà không đổi nội dung.

Vì vậy, không nên coi `chunkIndex=17` trong v3 và `chunkIndex=17` trong v4 là cùng một đoạn. Vị trí và nội dung có thể đã thay đổi. Có thể dùng hash nội dung, section path, anchor nguồn hoặc thuật toán so sánh để tìm đoạn tương ứng giữa hai version, nhưng kết quả đối chiếu cần được xem là quan hệ tham khảo, không thay thế ID riêng của từng version.

Nếu cần so sánh version:

1. Lấy hai snapshot nguồn có thẩm quyền.
2. Chuẩn hóa theo cùng pipeline parser/chunker nếu có thể.
3. So sánh section, đoạn hoặc hash nội dung.
4. Ghi nhận phần thêm, sửa, xóa và vị trí ở từng version.
5. Tạo citation riêng trỏ về từng snapshot và vị trí tương ứng.

Khi parser hoặc chunker thay đổi, cùng một version nguồn có thể tạo chunk khác. Do đó, metadata cần có `parserVersion` và `chunkerVersion` để biết bằng chứng được tạo theo pipeline nào.

## 10. Mô hình dữ liệu citation có cấu trúc

Không nên chỉ lưu citation dưới dạng chuỗi hiển thị như “Sổ tay nhân viên, trang 12”. Chuỗi này không đủ để kiểm tra quyền, mở đúng snapshot hoặc tái tạo citation sau khi đổi giao diện.

Một DTO nội bộ có thể gồm:

```java
public record EvidenceReference(
    String sourceDocumentId,
    String sourceVersion,
    String sourceSnapshotId,
    String chunkId,
    String title,
    List<Integer> pageNumbers,
    String sectionPath,
    Integer startOffset,
    Integer endOffset
) {}

public record CitationGroup(
    String sourceDocumentId,
    String sourceVersion,
    String title,
    List<Integer> pageNumbers,
    List<EvidenceReference> evidence
) {}
```

Đây là kiểu dữ liệu do ứng dụng định nghĩa, không phải class bắt buộc của Spring AI. Có thể mở rộng thêm language, source authority, effective date hoặc loại representation. Nên dùng `sourceSnapshotId` để trỏ đến bản nội dung bất biến nếu hệ thống nguồn cho phép.

Với mỗi chunk được đưa vào context, tạo một `EvidenceReference` từ metadata đáng tin cậy. Sau đó nhóm các reference thành `CitationGroup` theo `sourceDocumentId` và `sourceVersion` để hiển thị gọn.

## 11. Tạo Document với metadata nguồn trong Spring AI

`org.springframework.ai.document.Document` biểu diễn nội dung cùng metadata. Khi ingest, hãy gắn các trường đủ để citation có thể truy ngược:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceDocumentId", "HR-LEAVE-POLICY");
metadata.put("sourceVersion", "v4");
metadata.put("sourceSnapshotId", "snapshot-2026-10-10-001");
metadata.put("chunkId", "HR-LEAVE-POLICY:v4:chunk:0017");
metadata.put("title", "Sổ tay nhân viên");
metadata.put("pageNumbers", List.of(12, 13));
metadata.put("sectionPath", "Nghỉ phép > Điều kiện");
metadata.put("effectiveFrom", "2026-11-01");
metadata.put("parserVersion", "pdf-parser-v2");
metadata.put("chunkerVersion", "semantic-chunker-v3");

Document chunk = Document.builder()
    .id("HR-LEAVE-POLICY:v4:chunk:0017")
    .text("Nhân viên cần gửi yêu cầu nghỉ phép ...")
    .metadata(metadata)
    .build();
```

Ví dụ minh họa cách gắn metadata. Cần xác minh builder API của `Document` theo phiên bản Spring AI đang dùng. Kiểu dữ liệu metadata phải tương thích với vector store; một số store yêu cầu metadata phẳng hoặc chỉ hỗ trợ các kiểu scalar. Nếu `pageNumbers` dạng list không được hỗ trợ, có thể lưu `pageStart`, `pageEnd` và danh sách trang ở kho citation riêng.

Không nên đặt toàn bộ nội dung PDF hoặc URL truy cập không kiểm soát vào metadata. Lưu ID hoặc URI nội bộ, rồi dùng backend để phân giải thành liên kết đã xác thực.

## 12. Nhóm citation từ nhiều Document

Sau retrieval và post-processing, ứng dụng có thể nhận nhiều `Document`. Mỗi document cần được ánh xạ thành evidence reference, sau đó nhóm theo source/version.

Pseudocode:

```text
references = documents.map(toEvidenceReference)

groups = groupBy(references,
    sourceDocumentId + sourceVersion)

for each group:
    pages = uniqueSorted(all pageNumbers)
    pageRanges = mergeConsecutivePages(pages)
    evidence = keepEachChunkReference(group)
    createCitationGroup(group.source, group.version, pageRanges, evidence)
```

Điểm quan trọng là `mergeConsecutivePages` chỉ dùng để trình bày. Không xóa các reference của chunk gốc sau khi đã tạo khoảng trang. Khi cần mở citation, ứng dụng có thể dùng `chunkId` hoặc `sourceSnapshotId` để lấy đúng đoạn bằng chứng.

Nếu một document không có `sourceDocumentId` hoặc `sourceVersion`, không nên nhóm nó theo title. Có thể đánh dấu citation thiếu provenance, từ chối dùng document đó cho câu trả lời cần dẫn nguồn hoặc đưa vào hàng chờ sửa metadata.

## 13. Một nhận định có thể cần nhiều citation

Không phải cứ một câu trả lời là một nguồn. Một nhận định tổng hợp có thể cần nhiều tài liệu độc lập. Ví dụ:

“Nhân viên được nghỉ phép 12 ngày mỗi năm; số ngày tăng theo thâm niên và yêu cầu cần được quản lý phê duyệt.”

Trong đó:

- Số ngày nghỉ có thể được hỗ trợ bởi chính sách nghỉ phép.
- Quy tắc tăng theo thâm niên có thể nằm trong thỏa ước lao động.
- Quy trình phê duyệt có thể nằm trong hướng dẫn nội bộ.

Citation nên gắn với từng nhận định hoặc nhóm nhận định, thay vì chỉ đưa một danh sách nguồn ở cuối câu trả lời mà không rõ nguồn nào hỗ trợ ý nào.

Một cấu trúc response có thể lưu:

```json
{
  "claims": [
    {
      "text": "Nhân viên được nghỉ phép 12 ngày mỗi năm.",
      "citationIds": ["C1"]
    },
    {
      "text": "Số ngày có thể tăng theo thâm niên.",
      "citationIds": ["C2"]
    }
  ],
  "citations": [
    {"id": "C1", "sourceDocumentId": "LEAVE-POLICY", "sourceVersion": "v4"},
    {"id": "C2", "sourceDocumentId": "COLLECTIVE-AGREEMENT", "sourceVersion": "2026"}
  ]
}
```

Đây là ví dụ cấu trúc ứng dụng. Backend cần kiểm tra `citationIds` có tồn tại và nguồn có thực sự nằm trong tập bằng chứng đã truy xuất. Không chấp nhận citation ID do model tự tạo nếu không ánh xạ được đến evidence reference hợp lệ.

## 14. Khi các phiên bản hoặc nguồn mâu thuẫn

Nếu v3 nói thời hạn là 30 ngày và v4 nói 15 ngày, không nên trộn hai đoạn thành một câu trả lời duy nhất mà không nêu version. Trước tiên cần xác định câu hỏi đang hỏi về thời điểm nào và tài liệu nào có thẩm quyền.

Các trường hợp thường gặp:

- **Version cũ đã hết hiệu lực:** dùng version hiện hành cho câu hỏi hiện tại; chỉ dẫn bản cũ khi giải thích lịch sử.
- **Version mới đã phát hành nhưng chưa có hiệu lực:** dùng version đang có hiệu lực cho câu hỏi “hiện tại”; có thể nêu ngày hiệu lực của bản mới nếu liên quan.
- **Hai nguồn chính thức mâu thuẫn:** không tự chọn theo similarity score; áp dụng quy tắc ưu tiên nguồn hoặc nêu rõ mâu thuẫn và yêu cầu xác minh.
- **Bản dịch khác bản gốc:** xác định bản nào có thẩm quyền pháp lý/nghiệp vụ và ghi rõ ngôn ngữ nguồn.
- **Bản sao chưa xác minh:** không coi nó có thẩm quyền ngang với bản đã phê duyệt.

Có thể lưu quan hệ `supersedesVersion`, `effectiveFrom`, `effectiveTo` và `authorityLevel` để hỗ trợ lọc. Quy tắc ưu tiên phải đến từ quản trị dữ liệu hoặc nghiệp vụ, không do LLM tự đặt.

Nếu hệ thống không thể xác định version phù hợp, câu trả lời nên nói rõ giới hạn, ví dụ “Tôi tìm thấy hai bản có thời hạn khác nhau; cần xác nhận ngày áp dụng”. Một câu trả lời có citation nhưng chọn sai version vẫn là câu trả lời sai.

## 15. Citation cho câu hỏi so sánh phiên bản

Khi người dùng hỏi “v4 thay đổi gì so với v3?”, cả hai phiên bản đều là bằng chứng cần thiết. Không lọc bỏ version cũ chỉ vì `isCurrent=false`.

Một cách trình bày:

| Nội dung | v3 | v4 |
|---|---|---|
| Thời hạn đăng ký | 3 ngày trước | 5 ngày trước |
| Phạm vi áp dụng | Nhân viên chính thức | Nhân viên chính thức và thử việc |
| Ngày hiệu lực | 01/06/2026 | 01/11/2026 |

Mỗi cột cần citation trỏ về đúng version và trang/section tương ứng. Nếu một điều khoản giữ nguyên qua hai version, vẫn có thể dẫn cả hai bản nếu mục tiêu là chứng minh sự không thay đổi; nếu chỉ cần câu trả lời hiện hành, thường chỉ cần bản hiện hành.

Không dùng số trang của v3 để dẫn cho v4 vì nội dung có thể đã dịch chuyển. Khi so sánh, tạo hai `EvidenceReference` riêng và chỉ kết luận phần thay đổi sau khi đối chiếu snapshot nguồn.

## 16. Liên kết citation đến đúng bản tài liệu

Citation hiển thị có thể là “Sổ tay nhân viên, v4, trang 12”. Khi người dùng nhấn mở nguồn, backend cần phân giải theo `sourceDocumentId`, `sourceVersion` hoặc `sourceSnapshotId` để trả đúng bản.

Không nên chỉ dùng URL hiện tại của tài liệu logic nếu URL đó luôn trỏ đến bản mới nhất. Khi version thay đổi, người dùng có thể mở v5 trong khi câu trả lời được tạo từ v4. Nếu cần khả năng kiểm toán, nên lưu snapshot bất biến hoặc ID revision có thể tải lại.

Một resolver có thể thực hiện:

1. Nhận citation ID hoặc evidence reference.
2. Xác thực người dùng và kiểm tra tenant/ACL.
3. Tìm snapshot đúng version.
4. Xác minh snapshot còn được phép truy cập.
5. Tạo liên kết có thời hạn hoặc mở viewer tại đúng trang/anchor.
6. Ghi nhận audit event nếu nghiệp vụ yêu cầu.

Không nhúng URL lưu trữ công khai hoặc signed URL dài hạn vào prompt. LLM không nên tự quyết định URL nguồn. Backend tạo liên kết sau khi kiểm tra quyền.

## 17. Bảo mật và quyền truy cập khi gộp citation

Khi gộp nhiều chunk thành một citation nhóm, phải bảo đảm tất cả chunk trong nhóm có cùng phạm vi quyền phù hợp. Không gộp một chunk công khai với một chunk hạn chế rồi hiển thị citation chung mà người dùng không có quyền xem toàn bộ nguồn.

Các nguyên tắc:

- Áp dụng tenant và ACL filter ngay trong retrieval.
- Chỉ nhóm evidence đã được phép sử dụng trong request hiện tại.
- Kiểm tra quyền lại khi resolve hoặc mở citation.
- Không dùng title, URL hoặc metadata do người dùng tải lên làm bằng chứng cấp quyền.
- Nếu một nguồn có nhiều version với ACL khác nhau, kiểm tra quyền theo snapshot/version.
- Không để citation group tiết lộ tên hoặc sự tồn tại của nguồn người dùng không được phép biết.

Post-processing và citation grouping là các bước trình bày và kiểm chứng. Chúng không thay thế authorization tại backend.

## 18. Tích hợp với Spring AI và DocumentPostProcessor

Trong Spring AI, retriever trả về các `Document` chứa text và metadata. `DocumentPostProcessor` có thể loại chunk trùng, lọc version hoặc sắp xếp candidate trước khi context augmentation. Sau khi chọn bằng chứng, một lớp citation builder của ứng dụng có thể tạo citation group.

Ví dụ pipeline:

```mermaid
flowchart TD
    A[VectorStore retrieval] --> B[ACL / tenant filter]
    B --> C[Version and status filter]
    C --> D[Deduplicate by chunk ID]
    D --> E[Rerank and select evidence]
    E --> F[Build evidence references]
    F --> G[Group by source ID + version]
    G --> H[Render citation metadata]
    E --> I[Context augmentation]
    I --> J[Chat model]
    J --> K[Answer with verified citation IDs]
```

Các bước lọc quyền và version phải diễn ra trước khi nội dung được đưa vào prompt hoặc dịch vụ reranker bên ngoài. Citation builder chỉ nhận các document đã qua kiểm tra.

Ví dụ chuyển `Document` thành evidence reference:

```java
static EvidenceReference toEvidenceReference(Document document) {
    Map<String, Object> metadata = document.getMetadata();

    String sourceId = Objects.toString(
        metadata.get("sourceDocumentId"), null);
    String version = Objects.toString(
        metadata.get("sourceVersion"), null);
    String chunkId = Objects.toString(
        metadata.get("chunkId"), document.getId());

    if (sourceId == null || version == null
            || chunkId == null || chunkId.isBlank()) {
        throw new IllegalArgumentException(
            "Document thiếu provenance bắt buộc cho citation");
    }

    @SuppressWarnings("unchecked")
    List<Integer> pages = (List<Integer>) metadata.getOrDefault(
        "pageNumbers", List.of());

    return new EvidenceReference(
        sourceId,
        version,
        Objects.toString(metadata.get("sourceSnapshotId"), null),
        chunkId,
        Objects.toString(metadata.get("title"), "Tài liệu"),
        List.copyOf(pages),
        Objects.toString(metadata.get("sectionPath"), null),
        (Integer) metadata.get("startOffset"),
        (Integer) metadata.get("endOffset")
    );
}
```

Đây là code minh họa cho DTO nội bộ. Trong production, cần validate kiểu metadata thay vì ép kiểu trực tiếp; vector store có thể trả `pageNumbers` dưới dạng array, JSON string hoặc không hỗ trợ list. Có thể chuẩn hóa metadata trong adapter của vector store trước khi tạo evidence reference.

## 19. Giữ citation đúng khi dùng streaming

Nếu câu trả lời được stream, citation có thể đến sau phần văn bản được hỗ trợ. Không nên để model tự phát URL hoặc số trang rồi coi đó là citation đã xác minh.

Một thiết kế an toàn hơn:

1. Retrieval tạo tập evidence reference và citation ID ở backend.
2. Prompt chỉ cung cấp mã nguồn ngắn, ví dụ `[C1]`, `[C2]`, cùng nội dung bằng chứng.
3. Model phát các citation ID trong câu trả lời.
4. Backend kiểm tra mỗi ID có thuộc tập citation của request không.
5. Giao diện ánh xạ ID sang title, version và page sau khi xác minh.

Nếu citation chỉ được xác nhận sau khi stream hoàn tất, giao diện có thể tạm hiển thị marker nhưng cần đánh dấu response chưa hoàn chỉnh. Không cho phép click vào citation chưa được backend resolve.

Nếu yêu cầu không hiển thị bất kỳ nhận định nào trước khi citation được kiểm tra, cần buffer response hoặc dùng `call()` rồi validate trước khi phát nội dung.

## 20. Kiểm thử nguồn trùng, nhiều trang và version

Nên xây dựng bộ kiểm thử bao gồm các trường hợp sau:

1. Hai query trả về cùng `chunkId`; citation chỉ có một evidence reference cho chunk đó.
2. Hai chunk cùng source/version nhưng ở hai trang liên tiếp; citation nhóm hiển thị khoảng trang đúng.
3. Hai chunk ở trang 12 và 17; citation không hiển thị sai thành khoảng 12–17.
4. Một chunk trải qua hai trang; citation giữ cả hai trang.
5. Hai tài liệu cùng title nhưng khác `sourceDocumentId`; citation không gộp nhầm.
6. Hai version có cùng text nhưng khác hiệu lực; truy vấn hiện hành và lịch sử chọn đúng version.
7. Câu hỏi so sánh version; citation riêng cho từng bản.
8. Chunk thuộc version hết hiệu lực không xuất hiện trong câu hỏi hiện hành.
9. Document thiếu version hoặc chunk ID; hệ thống báo lỗi provenance hoặc xử lý theo chính sách.
10. Người dùng không có quyền không nhìn thấy citation group hoặc liên kết nguồn.
11. URL nguồn hiện tại trỏ sang version mới; resolver vẫn mở đúng snapshot được trích dẫn.
12. Citation ID do model tự tạo nhưng không có trong tập evidence bị từ chối.

Các test này nên kiểm tra cả dữ liệu nội bộ lẫn chuỗi hiển thị. Một citation trông đúng ở UI nhưng trỏ sai snapshot vẫn là lỗi.

## 21. Đánh giá chất lượng citation

Một citation hữu ích cần đúng nguồn, đúng phiên bản, đúng vị trí và hỗ trợ nhận định được gắn vào. Có thể đánh giá bằng các tiêu chí:

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| Source accuracy | Citation có trỏ đến nguồn thật sự chứa bằng chứng không? |
| Version accuracy | Version được dẫn có đúng với thời điểm và ý định câu hỏi không? |
| Page/section accuracy | Trang, mục hoặc đoạn trích có đúng vị trí không? |
| Claim support | Đoạn nguồn có thực sự hỗ trợ nhận định trong câu trả lời không? |
| Duplicate handling | Citation có tránh lặp nguồn nhưng vẫn giữ provenance không? |
| Coverage | Các nhận định quan trọng có đủ nguồn hỗ trợ không? |
| Access correctness | Người dùng có quyền xem nguồn và snapshot được dẫn không? |
| Link integrity | Liên kết có mở đúng bản và vị trí đã trích không? |

Có thể đo citation precision (tỷ lệ citation thực sự hỗ trợ claim) và citation coverage (tỷ lệ claim cần dẫn nguồn có citation phù hợp). Không tối ưu số lượng citation đơn thuần; nhiều citation không liên quan có thể làm người đọc khó xác minh hơn.

## 22. Quan sát và quản lý vòng đời citation

Để điều tra lỗi, lưu các định danh cần thiết:

- `requestId` và `answerId`.
- `sourceDocumentId`, `sourceVersion`, `sourceSnapshotId`.
- `chunkId` của từng evidence.
- Trang, section hoặc offset nguồn.
- Phiên bản parser, chunker và embedding model nếu cần tái tạo.
- Citation ID đã gắn vào từng claim.
- Thời điểm truy xuất và trạng thái quyền tại thời điểm tạo câu trả lời.

Không cần ghi toàn bộ nội dung tài liệu vào log. Dùng ID, hash, vị trí và metadata vận hành; nếu cần lưu snapshot để kiểm toán, áp dụng chính sách lưu giữ và quyền truy cập phù hợp.

Khi tài liệu bị xóa hoặc version bị thu hồi, citation lịch sử có thể vẫn cần tồn tại trong audit record. Tuy nhiên, khả năng mở nguồn phải tuân theo chính sách hiện hành. Có thể giữ metadata citation để giải thích câu trả lời cũ nhưng hiển thị nguồn không còn khả dụng hoặc bị thu hồi, thay vì trỏ sang bản mới gây hiểu nhầm.

## 23. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Cùng nội dung nghĩa là cùng nguồn | Provenance, chủ sở hữu, phê duyệt và quyền có thể khác nhau |
| Chỉ cần title để gộp citation | Nên nhóm theo source ID và version, không theo tên hiển thị |
| Gộp citation thì có thể xóa chunk ID | Cần giữ evidence reference cho từng chunk để kiểm chứng claim |
| Trang đầu và cuối đủ mô tả mọi chunk | Chunk có thể chỉ chứa một số trang trong khoảng; lưu danh sách trang thực tế khi cần |
| Số trang parser luôn giống số trang PDF | Parser có thể dùng index từ 0; tài liệu có printed page label riêng |
| Version mới luôn là version có hiệu lực | `publishedAt` có thể khác `effectiveFrom`; câu hỏi có thể hỏi về thời điểm lịch sử |
| Chunk index giống nhau nghĩa là cùng đoạn qua các version | Nội dung và vị trí có thể thay đổi; ID phải gắn với version |
| Reranker hoặc LLM có thể chọn nguồn chính thức | Thẩm quyền nguồn phải đến từ metadata/quy tắc quản trị đáng tin cậy |
| Citation ID do model tạo có thể dùng trực tiếp | Backend phải xác minh ID nằm trong tập evidence của request |
| Xóa version cũ thì phải xóa citation lịch sử | Audit có thể cần giữ metadata citation, nhưng quyền mở nguồn phải theo chính sách |

## 24. Checklist triển khai

- [ ] Có `sourceDocumentId` ổn định cho tài liệu logic.
- [ ] Có `sourceVersion` và `sourceSnapshotId` cho từng bản phát hành.
- [ ] Mỗi chunk có `chunkId` duy nhất trong phạm vi nguồn/version.
- [ ] Metadata lưu page, section, offset hoặc vị trí nguồn phù hợp.
- [ ] Deduplicate theo ID ổn định và phát hiện xung đột cùng ID.
- [ ] Không gộp các nguồn độc lập chỉ vì text hoặc title giống nhau.
- [ ] Gộp citation hiển thị theo source ID + version.
- [ ] Giữ danh sách evidence chunk bên trong citation group.
- [ ] Gộp trang liên tiếp nhưng không tạo khoảng trang bao gồm trang không có bằng chứng.
- [ ] Quy ước physical page, printed page label và page index rõ ràng.
- [ ] Chọn version theo thời điểm hiệu lực và ý định câu hỏi.
- [ ] Câu hỏi so sánh version có citation riêng cho từng bản.
- [ ] Citation resolver mở đúng snapshot và kiểm tra ACL.
- [ ] Citation ID từ model được xác minh với tập evidence backend.
- [ ] Đã kiểm thử nguồn trùng, chunk overlap, nhiều trang và version mâu thuẫn.
- [ ] Theo dõi source accuracy, version accuracy, page accuracy và citation coverage.

Citation RAG đáng tin cậy cần giữ mối liên hệ giữa nguồn logic, phiên bản và từng đoạn bằng chứng. Hãy khử trùng lặp theo ID ổn định, gộp citation ở lớp hiển thị theo `sourceDocumentId` cùng `sourceVersion`, nhưng vẫn giữ các chunk và trang thực sự hỗ trợ câu trả lời. Với tài liệu nhiều trang hoặc nhiều phiên bản, phải xác định đúng vị trí và thời điểm hiệu lực; backend tạo liên kết đến snapshot có thẩm quyền và kiểm tra quyền mỗi khi người dùng mở nguồn.
