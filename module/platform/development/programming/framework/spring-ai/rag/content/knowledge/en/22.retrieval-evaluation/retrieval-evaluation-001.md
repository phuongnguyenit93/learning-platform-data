# Xây tập câu hỏi có đoạn bằng chứng và nguồn kỳ vọng

Trong ứng dụng **SPRING_AI_RAG**, đánh giá retrieval chỉ có ý nghĩa khi hệ thống biết một câu hỏi cần tìm loại bằng chứng nào, bằng chứng đó nằm ở đâu và nguồn nào được chấp nhận. Một danh sách câu hỏi đơn thuần không đủ để đo chất lượng truy xuất: nếu không có nhãn chuẩn, nhóm phát triển không thể xác định kết quả nào đúng, kết quả nào chỉ gần chủ đề và kết quả nào đến từ tài liệu sai phiên bản.

Một tập đánh giá retrieval tốt liên kết mỗi câu hỏi với **đoạn bằng chứng chuẩn (gold evidence passage)**, **nguồn kỳ vọng (expected source)** và các điều kiện cần để trả lời. Với câu hỏi nhiều phần, tập dữ liệu còn phải ghi nhận từng khía cạnh cần được hỗ trợ. Với câu hỏi không có đáp án trong kho, nhãn phải chỉ rõ rằng corpus không chứa bằng chứng đủ dùng để trả lời.

Bài học này hướng dẫn thiết kế, thu thập, gán nhãn và quản lý tập câu hỏi có bằng chứng chuẩn cho RAG. Mục tiêu là tạo benchmark có thể tái lập, phản ánh truy vấn thực tế, phân biệt nguồn đúng với nguồn chỉ liên quan và hỗ trợ phân tích lỗi retrieval trong pipeline Spring AI.

## 1. Vì sao cần câu hỏi gắn với bằng chứng chuẩn?

Giả sử người dùng hỏi: “Chính sách hiện hành quy định thời hạn lưu nhật ký production là bao lâu?”. Retriever trả về ba đoạn:

- Một đoạn trong chính sách hiện hành ghi rõ thời hạn lưu.
- Một đoạn trong tài liệu hướng dẫn cũ ghi thời hạn khác.
- Một đoạn blog nói chung về thời hạn lưu log.

Cả ba đoạn đều có từ khóa gần với câu hỏi. Nếu chỉ kiểm tra độ tương đồng hoặc xem câu trả lời có vẻ hợp lý, hệ thống có thể được đánh giá nhầm là thành công dù đã dùng tài liệu cũ hoặc nguồn không có thẩm quyền.

Tập đánh giá cần cho biết:

1. Câu hỏi đang yêu cầu thông tin nào?
2. Đoạn hoặc tập đoạn nào thực sự hỗ trợ câu trả lời?
3. Nguồn nào có thẩm quyền và phiên bản nào còn hiệu lực?
4. Có nhiều đoạn thay thế nhau hay phải kết hợp nhiều đoạn?
5. Có điều kiện, ngoại lệ hoặc phạm vi nào phải được giữ?
6. Corpus có đủ bằng chứng để trả lời không?
7. Nếu không đủ, hành vi đúng là từ chối kết luận, hỏi làm rõ hay truy xuất nguồn khác?

Nhãn chuẩn không nhất thiết chỉ có một chunk duy nhất. Một câu hỏi có thể được hỗ trợ bởi nhiều đoạn tương đương, nhiều nguồn độc lập hoặc một tập gồm các đoạn phải kết hợp. Cấu trúc nhãn phải diễn tả được điều đó.

## 2. Phân biệt câu hỏi, đoạn bằng chứng và nguồn kỳ vọng

Ba đối tượng này liên quan nhưng không thể thay thế nhau.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Câu hỏi đánh giá | Cách người dùng yêu cầu thông tin | “Thời hạn lưu nhật ký production là bao lâu?” |
| Đoạn bằng chứng chuẩn | Phần văn bản trực tiếp hỗ trợ câu trả lời | Mục chính sách nêu thời hạn lưu là 45 ngày |
| Nguồn kỳ vọng | Tài liệu, hệ thống hoặc chủ thể ban hành chứa bằng chứng | Chính sách lưu trữ phiên bản 4, trạng thái hiện hành |
| Điều kiện/phạm vi | Giới hạn để xác định bằng chứng có áp dụng không | Môi trường production, tenant A, hiệu lực từ ngày cụ thể |
| Facet (khía cạnh) | Một phần thông tin bắt buộc của câu hỏi | Thời hạn, ngoại lệ, phạm vi áp dụng |

**Đoạn bằng chứng** là đơn vị nội dung được người đánh giá xác nhận. Nó có thể tương ứng một chunk sau ingestion, nhưng không nhất thiết trùng ranh giới chunk của vector store. **Nguồn** là tài liệu hoặc hệ thống xuất xứ của đoạn đó. **Chunk** là đơn vị kỹ thuật do pipeline chia nhỏ để embedding và retrieval.

Cần giữ ánh xạ từ đoạn bằng chứng chuẩn đến một hoặc nhiều chunk được sinh ra trong từng phiên bản index. Khi chunking thay đổi, gold evidence vẫn có thể trỏ đến đoạn gốc, sau đó hệ thống đánh giá ánh xạ đoạn đó sang chunk mới.

## 3. Xác định đơn vị đánh giá và định danh ổn định

Trước khi thu thập câu hỏi, cần thống nhất các định danh:

- **question_id:** định danh ổn định của câu hỏi.
- **source_id:** định danh nguồn nội dung.
- **document_id:** định danh tài liệu trong hệ thống.
- **document_version:** phiên bản nội dung.
- **passage_id:** định danh đoạn bằng chứng trong tài liệu gốc.
- **chunk_id:** định danh chunk sau một lần chạy ingestion.
- **facet_id:** định danh khía cạnh cần được hỗ trợ.
- **corpus_snapshot_id:** phiên bản corpus dùng trong benchmark.

Không dùng số thứ tự dòng trong file, vị trí hiện tại trong danh sách retrieval hoặc ID tự sinh lại mỗi lần index làm định danh gold lâu dài. Các giá trị đó có thể thay đổi khi tài liệu được cập nhật hoặc chunking được cấu hình lại.

Một định danh đoạn gốc có thể được tạo từ tài liệu, phiên bản và vị trí logic, ví dụ:

```text
source_id: policy-library
document_id: retention-policy
document_version: 4
passage_id: retention-policy-v4-section-3-2
chunk_id: retention-policy-v4-section-3-2-chunk-01
```

Nếu tài liệu không có section ID ổn định, có thể lưu trang, heading path, offset ký tự hoặc một content hash cùng thông tin vị trí. Hash giúp nhận biết nội dung thay đổi, nhưng không nên dùng hash đơn lẻ để thay thế metadata nguồn và vị trí.

### 3.1. Lưu cả vị trí đoạn và nội dung gốc

Bản ghi gold evidence nên lưu đủ thông tin để người đánh giá tìm lại đoạn trong nguồn:

- Tên tài liệu và phiên bản.
- Heading hoặc đường dẫn mục.
- Trang, đoạn, bảng hoặc vị trí logic.
- Offset ký tự nếu định dạng cho phép.
- Trích đoạn gốc hoặc tham chiếu đến bản snapshot.
- Ngữ cảnh lân cận cần thiết để diễn giải đúng.

Với PDF, vị trí trang có thể quan trọng. Với HTML hoặc wiki, heading path và URL chuẩn hóa có thể hữu ích. Với bảng, cần lưu tiêu đề bảng, tên cột, đơn vị và chú thích, vì một ô dữ liệu tách khỏi các thông tin đó có thể không còn ý nghĩa.

## 4. Thiết kế schema cho một mẫu đánh giá

Schema nên đủ rõ để máy có thể chạy metric và con người có thể kiểm tra nhãn. Không cần mọi trường đều bắt buộc cho mọi loại câu hỏi, nhưng các trường cốt lõi phải thống nhất.

Ví dụ một bản ghi JSON:

```json
{
  "question_id": "rag-ret-0001",
  "question": "Chính sách hiện hành quy định thời hạn lưu nhật ký production là bao lâu?",
  "language": "vi",
  "query_type": "factual_lookup",
  "answerability": "answerable",
  "expected_scope": {
    "environment": "production",
    "document_status": "current"
  },
  "facets": [
    {
      "facet_id": "retention-period",
      "description": "Thời hạn lưu nhật ký production",
      "required": true
    }
  ],
  "gold_evidence_groups": [
    {
      "group_id": "period-evidence",
      "match_mode": "any",
      "passages": [
        {
          "source_id": "policy-library",
          "document_id": "retention-policy",
          "document_version": "4",
          "passage_id": "retention-policy-v4-section-3-2",
          "relevance": 3
        }
      ]
    }
  ],
  "expected_sources": [
    {
      "source_id": "policy-library",
      "document_id": "retention-policy",
      "version": "4",
      "authority": "authoritative"
    }
  ],
  "reference_answer": "Theo chính sách hiện hành, nhật ký production được lưu trong 45 ngày.",
  "notes": "Chỉ chấp nhận phiên bản 4 còn hiệu lực trong corpus snapshot này."
}
```

Đây là schema minh họa do nhóm phát triển định nghĩa, không phải schema bắt buộc của Spring AI. Có thể dùng JSONL để mỗi dòng là một mẫu, thuận tiện cho version control, streaming evaluation và so sánh các lần chạy.

### 4.1. Những trường cốt lõi

| Trường | Mục đích |
|---|---|
| question_id | Định danh ổn định và duy nhất |
| question | Câu hỏi đúng như người dùng có thể đặt |
| language | Ngôn ngữ và biến thể cần đánh giá |
| query_type | Loại yêu cầu: factual, comparison, multi-hop, lookup… |
| answerability | Có thể trả lời từ corpus snapshot hay không |
| expected_scope | Phạm vi, tenant, môi trường, thời gian, phiên bản |
| facets | Các khía cạnh cần có bằng chứng |
| gold_evidence_groups | Một hoặc nhiều tập đoạn bằng chứng |
| expected_sources | Nguồn và mức thẩm quyền mong đợi |
| reference_answer | Câu trả lời chuẩn hoặc các tiêu chí nội dung |
| annotation_notes | Lý do gán nhãn, ngoại lệ hoặc điểm còn tranh luận |
| corpus_snapshot_id | Snapshot corpus mà nhãn áp dụng |

Tách expected_sources khỏi gold_evidence_groups vì một nguồn có thể chứa nhiều đoạn bằng chứng, và một đoạn có thể được lưu qua nhiều hệ thống mirror. Cũng cần phân biệt nguồn bắt buộc với nguồn được chấp nhận thay thế.

## 5. Viết câu hỏi đại diện cho truy vấn thực tế

Tập câu hỏi tốt phải phản ánh cách người dùng thật đặt câu hỏi. Nếu mọi mẫu đều được viết theo đúng tiêu đề trong tài liệu, benchmark có thể đo khả năng khớp từ khóa thay vì khả năng truy xuất theo ngôn ngữ tự nhiên.

Nguồn câu hỏi có thể gồm:

- Truy vấn đã được ẩn danh từ log sản phẩm.
- Câu hỏi thu thập từ nhóm hỗ trợ hoặc chuyên gia nghiệp vụ.
- Câu hỏi do người đánh giá viết từ các tác vụ thực tế.
- Biến thể diễn đạt do chuyên gia tạo từ cùng một intent.
- Câu hỏi nhiều bước được xây dựng từ các quy trình người dùng thường thực hiện.

Khi dùng log thật, cần xử lý dữ liệu cá nhân, bí mật và thông tin tenant trước khi đưa vào benchmark. Chỉ giữ những trường cần thiết cho mục tiêu đánh giá.

### 5.1. Bao phủ nhiều dạng truy vấn

Nên có các nhóm:

| Nhóm | Ví dụ | Điều cần đo |
|---|---|---|
| Tra cứu sự kiện | “Thời hạn lưu log là bao lâu?” | Tìm đoạn có câu trả lời trực tiếp |
| Tra cứu có điều kiện | “Áp dụng cho production không?” | Giữ đúng môi trường và phạm vi |
| So sánh | “So sánh chính sách v3 và v4” | Tìm bằng chứng từ cả hai phiên bản |
| Nhiều khía cạnh | “Thời hạn và ngoại lệ là gì?” | Độ phủ các facet |
| Multi-hop | “Vai trò nào phê duyệt thay đổi và lưu bằng chứng ở đâu?” | Kết hợp nhiều nguồn hoặc mục |
| Từ đồng nghĩa | “Nhật ký giao dịch” khi tài liệu ghi “transaction log” | Khả năng xử lý thuật ngữ |
| Viết tắt/mã định danh | “API XYZ-42 xử lý lỗi nào?” | Tìm chính xác tên và mã |
| Follow-up | “Còn môi trường staging?” | Sử dụng truy vấn đã làm rõ |
| Mơ hồ | “Nó có hỗ trợ không?” với nhiều đối tượng trước đó | Nhận biết cần làm rõ |
| Không có đáp án | Hỏi một chính sách không nằm trong corpus | Tránh truy xuất nhầm và trả lời đoán |

Không để nhóm câu hỏi phổ thông chiếm gần hết tập đánh giá. Cần phân tầng theo miền nghiệp vụ, độ khó, ngôn ngữ, độ dài, số điều kiện và khả năng trả lời.

### 5.2. Giữ nguyên cách hỏi tự nhiên

Không nên sửa mọi câu hỏi thành văn phong chuẩn hóa giống tài liệu. Câu hỏi như “log prod giữ mấy ngày vậy?” có thể là một mẫu hữu ích nếu đó là cách người dùng thật giao tiếp.

Có thể lưu hai trường:

- raw_question: câu hỏi nguyên văn sau khi đã loại bỏ thông tin nhận dạng không cần thiết.
- normalized_question: phiên bản đã sửa lỗi hình thức nếu benchmark cần so sánh normalization.

Không thay câu hỏi gốc bằng câu đã được người gán nhãn viết lại, vì điều đó có thể che mất khó khăn thực tế của retrieval.

## 6. Xác định đoạn bằng chứng chuẩn

Gold evidence là phần nội dung được xác nhận hỗ trợ câu trả lời. Gán nhãn phải tập trung vào bằng chứng thực sự cần thiết, không chỉ đoạn có từ khóa trùng với câu hỏi.

### 6.1. Chọn đoạn đủ để hỗ trợ nhận định

Một đoạn chuẩn nên chứa:

- Mệnh đề hoặc dữ kiện trả lời trực tiếp.
- Đối tượng và phạm vi áp dụng.
- Điều kiện hoặc ngoại lệ nếu chúng ảnh hưởng đến câu trả lời.
- Đơn vị, ngày tháng hoặc phiên bản nếu có.
- Ngữ cảnh tối thiểu để tránh diễn giải sai.

Ví dụ, câu “45 ngày” đứng riêng không đủ nếu không biết nó áp dụng cho loại nhật ký nào. Đoạn bằng chứng cần bao gồm cả chủ thể và điều kiện production, hoặc liên kết đến đoạn khác chứa các thông tin đó.

### 6.2. Phân biệt đoạn liên quan và đoạn đủ bằng chứng

Một chunk có thể nói về chính sách lưu trữ nhưng không chứa thời hạn. Nó liên quan đến chủ đề nhưng không đủ để trả lời câu hỏi “bao lâu?”.

Có thể dùng mức relevance:

| Nhãn | Ý nghĩa |
|---:|---|
| 3 | Bằng chứng trực tiếp, đủ hỗ trợ một facet |
| 2 | Bằng chứng bổ sung quan trọng hoặc cần kết hợp với đoạn khác |
| 1 | Có liên quan chủ đề nhưng không hỗ trợ kết luận cần thiết |
| 0 | Không liên quan, sai phạm vi hoặc gây hiểu nhầm |

Nếu metric chỉ dùng relevant/not relevant, có thể ánh xạ mức 2 và 3 thành relevant theo quy tắc đã công bố. Tuy nhiên, nên giữ nhãn chi tiết để đánh giá nDCG hoặc phân tích lỗi.

### 6.3. Gán nhãn theo passage gốc, không phụ thuộc chunk hiện tại

Ranh giới chunk thay đổi theo kích thước, overlap, splitter và phiên bản pipeline. Vì vậy, gold label nên trỏ tới đoạn logic trong tài liệu gốc. Sau mỗi lần indexing, xây mapping từ passage chuẩn sang chunk ID mới.

Ví dụ, một passage chuẩn có thể bị chia thành hai chunk. Nếu cả hai chunk đều cần thiết để hiểu trọn vẹn bằng chứng, nhãn phải thể hiện điều đó. Nếu một chunk chỉ chứa phần đầu và không có điều kiện ở phần sau, không nên đánh dấu nó là đủ bằng chứng.

Ngược lại, nhiều passage chuẩn có thể được ghép thành một chunk sau khi thay đổi chunk size. Khi đó, chunk mới có thể hỗ trợ nhiều facet. Bộ đánh giá cần nhận biết mapping nhiều-nhiều thay vì giả định một passage luôn tương ứng một chunk.

## 7. Biểu diễn nhiều tập bằng chứng thay thế và bắt buộc

Không phải câu hỏi nào cũng có một đáp án nằm trong một đoạn duy nhất.

### 7.1. Các đoạn thay thế nhau (OR)

Nếu hai tài liệu độc lập đều nêu cùng một quy định và cả hai đều còn hiệu lực, một trong hai có thể đủ để hỗ trợ câu trả lời. Khi đó, các passage thuộc cùng một nhóm match_mode: any.

Ví dụ:

- Bản chính sách được công bố trên cổng nội bộ.
- Bản sao chính thức trong hệ thống quản lý tài liệu.

Nếu nội dung và hiệu lực tương đương, có thể chấp nhận một trong hai. Nhưng nếu một nguồn chỉ là bản mirror chưa được xác minh, không nên mặc định nó là lựa chọn thay thế.

### 7.2. Các đoạn phải kết hợp (AND)

Một câu hỏi có thể cần nhiều đoạn cùng lúc. Ví dụ:

“Vai trò nào phê duyệt thay đổi quyền truy cập và bằng chứng phê duyệt phải được lưu ở đâu?”

Câu hỏi có hai facet:

1. Vai trò chịu trách nhiệm phê duyệt.
2. Nơi lưu bằng chứng phê duyệt.

Nếu hai thông tin nằm ở hai mục khác nhau, retrieval phải tìm được cả hai. Đánh dấu hai nhóm evidence bắt buộc hoặc một group có match_mode: all, tùy schema.

### 7.3. Nhiều cách kết hợp hợp lệ

Một câu hỏi có thể được hỗ trợ bởi hai cách kết hợp khác nhau:

- Nhóm A: một đoạn tổng hợp có đủ hai thông tin.
- Nhóm B: một đoạn về vai trò và một đoạn về nơi lưu bằng chứng.

Có thể biểu diễn dưới dạng OR giữa các nhóm AND:

```text
(answer supported by passage P1)
OR
(answer supported by passage P2 AND passage P3)
```

Không nên buộc hệ thống phải trả về tất cả passage thay thế nếu chỉ một nhóm đã đủ. Đồng thời, không nên cho phép một đoạn liên quan yếu thay thế cả tập bằng chứng đầy đủ.

## 8. Gán nhãn nguồn kỳ vọng và thẩm quyền

Nguồn kỳ vọng giúp đánh giá liệu retriever có tìm đúng loại tài liệu cần dùng. Không phải mọi nguồn có nội dung giống nhau đều có giá trị ngang nhau.

Một số thuộc tính nguồn cần lưu:

- Chủ thể ban hành hoặc đơn vị sở hữu.
- Loại tài liệu: policy, standard, runbook, FAQ, product guide…
- Trạng thái: draft, published, archived, retired.
- Phiên bản và thời điểm hiệu lực.
- Ngày phát hành, ngày cập nhật và ngày hết hiệu lực.
- Phạm vi tenant, sản phẩm, môi trường hoặc khu vực.
- Mức thẩm quyền theo chính sách nghiệp vụ.
- Nguồn gốc và trạng thái xác minh.

Ví dụ nhãn:

| Nguồn | Vai trò | Cách đánh giá |
|---|---|---|
| Chính sách đã phê duyệt, đang hiệu lực | Authoritative | Nguồn kỳ vọng chính |
| Tiêu chuẩn nội bộ được dẫn chiếu | Normative reference | Chấp nhận khi câu hỏi yêu cầu tiêu chuẩn |
| Runbook vận hành | Operational guidance | Chấp nhận cho câu hỏi thao tác |
| FAQ nội bộ | Supporting | Có thể hỗ trợ nhưng cần đối chiếu khi mâu thuẫn |
| Blog bên ngoài | Informational | Không thay thế chính sách nội bộ |
| Bản nháp hoặc bản hết hiệu lực | Superseded | Không được dùng làm nguồn hiện hành |

Mức thẩm quyền phụ thuộc câu hỏi. Nếu người dùng hỏi “quy trình vận hành đang thực hiện”, runbook có thể là nguồn chính. Nếu hỏi “chính sách đã phê duyệt quy định gì”, policy mới là nguồn có thẩm quyền. Không áp dụng một thứ tự nguồn cố định cho mọi loại truy vấn.

### 8.1. Nguồn kỳ vọng không đồng nghĩa nguồn duy nhất được chấp nhận

Nên phân biệt:

- **Required source:** nguồn bắt buộc vì chính sách hoặc nội dung chỉ tồn tại ở đó.
- **Preferred source:** nguồn ưu tiên nhưng có nguồn thay thế hợp lệ.
- **Accepted source:** nguồn có thể dùng để hỗ trợ câu trả lời.
- **Disallowed source:** nguồn không được dùng cho câu hỏi đó, ví dụ tài liệu hết hiệu lực hoặc sai tenant.

Lưu các loại này riêng giúp đánh giá source recall và source precision. Một kết quả có passage đúng nhưng đến từ tài liệu sai phiên bản vẫn cần bị đánh dấu lỗi phạm vi hoặc hiệu lực.

## 9. Đánh dấu câu hỏi có thể trả lời hay không

Tập đánh giá cần có cả câu hỏi không thể trả lời từ corpus. Nếu chỉ chọn câu hỏi có đáp án, benchmark sẽ không đo khả năng hệ thống nhận ra thiếu bằng chứng.

Có thể dùng các nhãn:

| Nhãn | Ý nghĩa |
|---|---|
| answerable | Corpus snapshot có đủ bằng chứng hợp lệ |
| partially_answerable | Có thể trả lời một số facet nhưng thiếu phần khác |
| unanswerable_in_corpus | Không có bằng chứng đủ dùng trong corpus |
| ambiguous | Câu hỏi thiếu thông tin để xác định phạm vi hoặc đối tượng |
| restricted | Có thể tồn tại tài liệu nhưng request không có quyền truy cập |
| conflicting_evidence | Các nguồn hợp lệ đưa ra thông tin mâu thuẫn chưa phân giải |

Cần phân biệt unanswerable_in_corpus với restricted. Trong trường hợp restricted, không được dùng kết quả ngoài quyền để chứng minh rằng tài liệu tồn tại hoặc tiết lộ nội dung. Benchmark bảo mật nên lưu nhãn quyền ở môi trường kiểm thử được kiểm soát và không đưa dữ liệu nhạy cảm vào tập dùng chung.

Cũng cần phân biệt câu hỏi mơ hồ với câu hỏi không có đáp án. “Nó có hỗ trợ không?” có thể trả lời được nếu xác định đúng đối tượng, nhưng thiếu ngữ cảnh nên cần clarification trước retrieval.

## 10. Tạo câu hỏi không có đáp án và hard negatives

Negative sample giúp đo khả năng tránh truy xuất tài liệu chỉ giống về từ ngữ.

### 10.1. Unanswerable questions

Có thể tạo từ các cách:

- Hỏi về một sản phẩm hoặc quy trình không có trong corpus snapshot.
- Hỏi một thuộc tính mà tài liệu hiện có không đề cập.
- Hỏi về thời điểm sau khi corpus snapshot kết thúc.
- Hỏi về một phiên bản chưa được phát hành.
- Hỏi một chi tiết có vẻ hợp lý nhưng không xuất hiện trong nguồn.

Người tạo mẫu phải kiểm tra corpus thực tế trước khi gán unanswerable. Không thể kết luận “không có bằng chứng” chỉ vì người gán nhãn không tìm thấy trong một lần tìm kiếm.

### 10.2. Hard negatives

Hard negative là tài liệu hoặc đoạn có vẻ phù hợp nhưng không phải bằng chứng hợp lệ cho câu hỏi. Ví dụ:

- Chính sách v3 có cùng chủ đề nhưng đã bị thay thế bởi v4.
- Tài liệu staging có nội dung gần giống production.
- Tài liệu của tenant B có cùng tên với tài liệu tenant A.
- FAQ tóm tắt một quy tắc nhưng bỏ mất ngoại lệ.
- Blog nói về thời hạn lưu log chung, không phải chính sách của tổ chức.
- Một đoạn chứa đúng từ khóa nhưng mô tả quy trình khác.

Gắn nhãn rõ lý do không chấp nhận: wrong version, wrong tenant, wrong environment, stale, topical-only hoặc contradicting. Hard negative hữu ích để kiểm tra filter, metadata và khả năng ưu tiên nguồn.

Không tạo hard negative bằng cách chỉ thay một từ trong passage mà không có ý nghĩa nghiệp vụ. Negative phải mô phỏng lỗi có thể xảy ra trong corpus thực.

## 11. Ví dụ các loại mẫu đánh giá

### 11.1. Câu hỏi một facet

```json
{
  "question_id": "rag-ret-0002",
  "question": "Nhật ký production được lưu tối đa bao nhiêu ngày?",
  "answerability": "answerable",
  "facets": [
    {
      "facet_id": "max-retention",
      "required": true
    }
  ],
  "gold_evidence_groups": [
    {
      "group_id": "retention",
      "match_mode": "any",
      "passages": [
        "retention-policy-v4-section-3-2"
      ]
    }
  ],
  "expected_sources": [
    "retention-policy-v4"
  ]
}
```

### 11.2. Câu hỏi nhiều facet

```json
{
  "question_id": "rag-ret-0003",
  "question": "Ai phê duyệt thay đổi quyền truy cập và bằng chứng được lưu ở đâu?",
  "answerability": "answerable",
  "facets": [
    {
      "facet_id": "approver-role",
      "required": true
    },
    {
      "facet_id": "evidence-location",
      "required": true
    }
  ],
  "gold_evidence_groups": [
    {
      "group_id": "approval-role",
      "match_mode": "any",
      "facets": ["approver-role"],
      "passages": ["access-control-v2-section-4"]
    },
    {
      "group_id": "audit-storage",
      "match_mode": "any",
      "facets": ["evidence-location"],
      "passages": ["audit-standard-v3-section-6"]
    }
  ]
}
```

### 11.3. Câu hỏi không thể trả lời trong corpus

```json
{
  "question_id": "rag-ret-0004",
  "question": "Phiên bản 5 của chính sách lưu log có hiệu lực từ ngày nào?",
  "answerability": "unanswerable_in_corpus",
  "facets": [
    {
      "facet_id": "v5-effective-date",
      "required": true
    }
  ],
  "gold_evidence_groups": [],
  "expected_sources": [],
  "expected_behavior": "abstain_or_request_authoritative_source",
  "annotation_notes": "Corpus snapshot không chứa phiên bản 5."
}
```

Các ID và nội dung trên chỉ là ví dụ minh họa. Khi tạo dataset thật, mỗi mẫu cần tham chiếu đúng tài liệu và snapshot đã được người gán nhãn kiểm tra.

## 12. Quy trình gán nhãn bằng chứng

Gán nhãn cần có hướng dẫn thống nhất để hai người đánh giá không chọn các đoạn khác nhau chỉ vì hiểu câu hỏi theo cách riêng.

Một quy trình có thể gồm:

1. **Phân tích câu hỏi:** xác định intent, entity, phạm vi, điều kiện, thời gian và các facet.
2. **Xác định khả năng trả lời:** kiểm tra corpus snapshot và quyền truy cập tương ứng.
3. **Tìm nguồn ứng viên:** tra cứu tài liệu theo mục lục, metadata, từ khóa và tìm kiếm ngữ nghĩa.
4. **Đọc ngữ cảnh đầy đủ:** xem đoạn trước/sau, tiêu đề, bảng, chú thích và trạng thái phiên bản.
5. **Chọn passage chuẩn:** đánh dấu phần nhỏ nhất vẫn đủ để hỗ trợ facet.
6. **Gán nguồn kỳ vọng:** xác định authority, version, validity và scope.
7. **Ghi quan hệ AND/OR:** nêu đoạn nào thay thế nhau và đoạn nào bắt buộc kết hợp.
8. **Ghi hard negatives:** lưu những đoạn gần nghĩa nhưng không được chấp nhận cùng lý do.
9. **Viết reference answer hoặc criteria:** chỉ ghi nội dung được bằng chứng hỗ trợ.
10. **Rà soát độc lập:** người thứ hai kiểm tra nhãn và phân xử khác biệt.

### 12.1. Nguyên tắc chọn passage tối thiểu đủ dùng

Passage quá ngắn có thể mất ngữ cảnh; passage quá dài làm nhãn kém chính xác. Chọn đoạn nhỏ nhất vẫn giữ đủ:

- Chủ thể đang được nói đến.
- Mệnh đề trả lời.
- Điều kiện và ngoại lệ liên quan.
- Đơn vị hoặc mốc thời gian.
- Quan hệ với bảng, tiêu đề hoặc định nghĩa.

Nếu cần hai đoạn ở hai vị trí khác nhau, gán hai passage riêng và khai báo quan hệ AND. Không kéo cả chương vào gold passage chỉ vì chưa biết chính xác đoạn nào hỗ trợ câu trả lời.

### 12.2. Phân xử bất đồng

Khi hai người gán nhãn không thống nhất, phân loại nguyên nhân:

- Khác cách hiểu câu hỏi.
- Khác đánh giá nguồn thẩm quyền.
- Khác cách xác định đoạn đủ bằng chứng.
- Không thống nhất phiên bản hoặc thời điểm hiệu lực.
- Một người xem passage là thay thế, người kia xem là bổ sung bắt buộc.
- Corpus thiếu nội dung hoặc nguồn mâu thuẫn.

Người phân xử cần ghi quyết định và lý do. Không chỉ chọn nhãn đa số mà bỏ qua mâu thuẫn về quyền, phiên bản hoặc tính đúng đắn nghiệp vụ.

## 13. Kiểm soát chất lượng của tập dữ liệu

Tập đánh giá có thể chứa lỗi nhãn dù được tạo bởi chuyên gia. Cần có các kiểm tra tự động và rà soát thủ công.

### 13.1. Kiểm tra cấu trúc

- question_id không trùng.
- Mọi source_id, document_id và passage_id tham chiếu được.
- Passage có nội dung hoặc vị trí nguồn hợp lệ.
- Mọi facet bắt buộc có ít nhất một nhóm evidence hỗ trợ nếu câu hỏi answerable.
- Nhóm evidence có match_mode hợp lệ.
- Câu hỏi unanswerable không có gold evidence bắt buộc.
- Phiên bản và corpus snapshot được ghi rõ.
- Ngôn ngữ và query type có giá trị hợp lệ.

### 13.2. Kiểm tra ngữ nghĩa

- Passage có thật sự hỗ trợ câu hỏi không?
- Có thiếu điều kiện hoặc ngoại lệ quan trọng không?
- Nguồn có đúng phạm vi và còn hiệu lực không?
- Có hard negative nào thực ra là bằng chứng hợp lệ?
- Câu trả lời chuẩn có chứa thông tin ngoài passage không?
- Các nguồn thay thế có thực sự tương đương không?
- Câu hỏi có vô tình tiết lộ đáp án trong wording không?

### 13.3. Đánh giá nhất quán giữa người gán nhãn

Có thể gán nhãn độc lập một phần hoặc toàn bộ tập dữ liệu. Theo dõi:

- Tỷ lệ đồng thuận về answerability.
- Tỷ lệ trùng khớp source ID.
- Mức giao nhau giữa passage được chọn.
- Đồng thuận về facet coverage.
- Cohen's kappa hoặc Krippendorff's alpha khi loại nhãn và thiết kế dữ liệu phù hợp.

Không chỉ nhìn một hệ số đồng thuận tổng thể. Cần kiểm tra riêng các nhóm câu hỏi hiếm hoặc có mức rủi ro cao. Một tỷ lệ đồng thuận cao vẫn có thể che giấu việc cả hai người cùng dùng một nguồn cũ.

## 14. Quản lý phiên bản corpus và dataset

Gold evidence chỉ có ý nghĩa khi gắn với corpus snapshot cụ thể. Nếu tài liệu được cập nhật, nguồn bị thay thế hoặc chunking thay đổi, benchmark cần biết điều gì đã đổi.

Mỗi lần phát hành dataset nên ghi:

- Dataset version.
- Corpus snapshot ID hoặc thời điểm đóng băng.
- Danh sách tài liệu và phiên bản.
- Pipeline ingestion version.
- Chunking strategy và metadata schema version.
- Embedding/index generation nếu cần tái lập retrieval.
- Annotation guideline version.
- Người tạo và người duyệt nhãn.
- Lịch sử thay đổi và lý do.

Khi tài liệu mới được phát hành, không âm thầm thay passage chuẩn cũ. Có thể tạo dataset version mới hoặc cập nhật mẫu với changelog, đồng thời giữ khả năng chạy lại benchmark trên snapshot cũ.

Nếu một tài liệu bị xóa hoặc hết hiệu lực, cần quyết định mẫu liên quan trở thành superseded, chuyển sang phiên bản mới hay chuyển answerability. Không để mẫu cũ tiếp tục yêu cầu nguồn đã không còn hợp lệ mà không ghi rõ mục tiêu đánh giá lịch sử hay hiện hành.

## 15. Chia tập dữ liệu để tránh leakage

Không nên chia train/dev/test ngẫu nhiên theo từng câu hỏi nếu nhiều câu hỏi cùng tham chiếu một tài liệu hoặc cùng một đoạn. Khi đó, một passage gần như giống hệt có thể xuất hiện ở cả development và test, khiến benchmark quá lạc quan.

Có thể chia theo:

- **Source/document split:** nhóm tài liệu hoặc nguồn không xuất hiện đồng thời giữa các tập khi mục tiêu là đo khả năng tổng quát hóa.
- **Topic split:** chủ đề nghiệp vụ khác nhau giữa dev và test.
- **Time split:** tài liệu hoặc câu hỏi theo thời điểm để đo khả năng xử lý cập nhật.
- **Query-family split:** các biến thể cùng intent không bị chia rải rác giữa train và test.

Một số benchmark production cần test trên cùng corpus nhưng câu hỏi test chưa được dùng để tinh chỉnh prompt. Khi đó vẫn phải tránh rò rỉ câu hỏi, reference answer và gold evidence vào prompt hoặc quy trình chọn model.

Giữ test set tách biệt. Nếu liên tục điều chỉnh query rewriting, top-k hoặc reranker dựa trên test score, tập test dần trở thành validation set.

## 16. Dùng dataset trong đánh giá retrieval của Spring AI

Spring AI cung cấp abstraction VectorStore và Document để lưu/truy xuất nội dung. Bộ đánh giá có thể chạy trên cùng một vector store hoặc adapter mà ứng dụng production sử dụng, sau đó ánh xạ document trả về với nhãn passage chuẩn.

Ví dụ kiểu dữ liệu test do ứng dụng định nghĩa:

```java
public record GoldPassage(
        String sourceId,
        String documentId,
        String documentVersion,
        String passageId,
        Set<String> supportedFacets,
        int relevance) {
}

public record RetrievalEvaluationCase(
        String questionId,
        String question,
        String answerability,
        List<GoldPassage> goldPassages,
        Set<String> expectedSourceIds) {
}

public record RetrievedItem(
        String chunkId,
        String sourceId,
        String documentId,
        String documentVersion,
        String passageId,
        double score,
        int rank) {
}
```

Các record là schema của ứng dụng, không phải lớp có sẵn của Spring AI. Khi indexing, cần đưa metadata định danh nguồn, tài liệu, phiên bản và mapping passage vào Document để kết quả retrieval có thể được đối chiếu.

Ví dụ truy xuất:

```java
SearchRequest request = SearchRequest.builder()
        .query(testCase.question())
        .topK(10)
        .build();

List<Document> results =
        vectorStore.similaritySearch(request);
```

API SearchRequest và phương thức retrieval cần được kiểm tra theo phiên bản Spring AI và vector store adapter. Trong benchmark thực tế, áp dụng cùng filter, tenant scope, threshold và cấu hình reranker như nhánh cần đánh giá.

### 16.1. Ánh xạ chunk về passage chuẩn

Một chunk có thể giao với một hoặc nhiều passage. Cần một mapping được tạo trong pipeline ingestion:

```text
chunk_id -> [
  passage_id_1,
  passage_id_2
]
```

Nếu chỉ có offset ký tự, có thể xác định overlap giữa đoạn chunk và passage gốc. Nhưng cần thống nhất đơn vị offset, chuẩn hóa Unicode và cách xử lý khoảng trắng. Không so sánh offset byte với offset ký tự.

Nếu chunk chỉ chứa một phần của passage chuẩn, cần quyết định nó có đủ để hỗ trợ facet hay không. Có thể gán mức relevance theo độ phủ hoặc đánh giá bằng passage overlap, nhưng không nên tự động coi bất kỳ overlap nhỏ nào cũng là hit.

### 16.2. Đánh giá theo facet và source

Sau retrieval, tính các kết quả riêng:

- Gold passage hit: có tìm được passage chuẩn hoặc chunk đủ hỗ trợ không?
- Facet coverage: các khía cạnh bắt buộc có được hỗ trợ không?
- Source hit: có tìm được nguồn kỳ vọng không?
- Version/scope correctness: kết quả có đúng phiên bản và phạm vi không?
- Hard-negative intrusion: top-k có chứa tài liệu gần nghĩa nhưng bị loại không?

Với câu hỏi nhiều facet, có thể trả về một bảng chi tiết để thấy hệ thống tìm được khía cạnh nào và bỏ sót khía cạnh nào. Điểm tổng không nên che khuất một facet quan trọng bị thiếu.

## 17. Các chỉ số dựa trên gold evidence

Sau khi có nhãn chuẩn, có thể tính các metric retrieval phổ biến.

### 17.1. Recall@k

Tỷ lệ bằng chứng chuẩn được tìm thấy trong top-k. Cần định nghĩa mẫu số theo cách biểu diễn gold:

- Nếu mọi passage trong nhóm AND đều bắt buộc, đo tỷ lệ passage bắt buộc được tìm thấy.
- Nếu có nhiều nhóm OR thay thế, đo mức độ đạt được của nhóm thay thế theo quy tắc đã định.
- Nếu một chunk bao phủ nhiều passage, mapping cần tránh đếm trùng.

### 17.2. Precision@k

Tỷ lệ kết quả top-k được gán nhãn liên quan. Cần công bố mẫu số là k hay số kết quả thực tế nếu threshold khiến số kết quả ít hơn k.

### 17.3. MRR và nDCG

MRR đánh giá vị trí bằng chứng đúng đầu tiên. nDCG đánh giá thứ hạng với nhiều mức relevance. Dùng nhãn 0–3 có thể giúp nDCG phản ánh khác biệt giữa đoạn trực tiếp hỗ trợ và đoạn chỉ liên quan chủ đề.

### 17.4. Facet coverage

Với câu hỏi nhiều phần, đo tỷ lệ facet bắt buộc có bằng chứng trong top-k:

```text
Facet Coverage@k =
    số facet bắt buộc được hỗ trợ trong top-k
    / tổng số facet bắt buộc
```

Một câu hỏi có 3 facet mà retrieval tìm được bằng chứng cho 2 facet sẽ có coverage 2/3. Nếu một facet yêu cầu kết hợp hai passage, chỉ tính facet được hỗ trợ khi tập evidence cần thiết đạt điều kiện.

### 17.5. Source recall và source precision

Source recall đo khả năng tìm được các nguồn kỳ vọng; source precision đo tỷ lệ nguồn được truy xuất thuộc tập được chấp nhận. Cần phân biệt nguồn chính, nguồn thay thế, nguồn hỗ trợ và nguồn bị cấm.

Không coi hai bản sao của cùng một tài liệu là hai nguồn độc lập. Source diversity không thay thế source authority.

### 17.6. Answerability và abstention

Với câu hỏi unanswerable, đo tỷ lệ hệ thống nhận biết không có bằng chứng và từ chối kết luận đúng. Với câu hỏi answerable, đo false abstention khi hệ thống từ chối dù corpus có đủ passage chuẩn.

Các chỉ số này đánh giá hành vi sản phẩm end-to-end, bổ sung cho retrieval metrics. Một retriever có thể trả danh sách rỗng đúng khi không có tài liệu, nhưng generator vẫn có thể đoán; vì vậy cần đánh giá cả hai tầng.

## 18. Ví dụ quy trình xây dựng một mẫu từ đầu đến cuối

Giả sử nhóm cần đánh giá câu hỏi:

“Quy trình phê duyệt quyền truy cập production yêu cầu ai xác nhận và bằng chứng phải lưu ở đâu?”

Thực hiện:

1. Xác định intent là tra cứu quy trình và yêu cầu hai thông tin.
2. Tách thành facet approver và evidence_location.
3. Tìm tài liệu quy trình đang hiệu lực trong corpus snapshot.
4. Đọc đầy đủ mục phê duyệt và mục lưu bằng chứng.
5. Gán passage chuẩn cho từng facet.
6. Ghi nguồn, phiên bản, trạng thái hiệu lực và phạm vi production.
7. Tìm các đoạn gần nghĩa trong tài liệu staging hoặc policy cũ để làm hard negatives.
8. Viết reference answer chỉ dùng hai passage chuẩn.
9. Nhờ người thứ hai kiểm tra passage và source authority.
10. Lưu mẫu cùng corpus snapshot và annotation guideline version.

Khi benchmark chạy, nếu retriever tìm được đoạn vai trò phê duyệt nhưng bỏ sót nơi lưu bằng chứng, hệ thống có thể đạt Recall một phần nhưng facet coverage không đạt đầy đủ. Kết quả này giúp nhóm biết cần cải thiện query decomposition, top-k hoặc retrieval strategy.

## 19. Những sai lầm thường gặp khi tạo gold dataset

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ lưu câu hỏi, không lưu passage | Không thể đo retrieval hit đáng tin cậy | Gắn passage ID và vị trí nguồn |
| Chỉ dùng một chunk hiện tại làm gold | Nhãn hỏng khi chunking thay đổi | Gán nhãn passage gốc rồi ánh xạ chunk |
| Đánh dấu mọi đoạn cùng chủ đề là relevant | Recall/Precision mất ý nghĩa | Phân biệt trực tiếp hỗ trợ và liên quan |
| Không lưu version/effective date | Tài liệu cũ được tính là đúng | Gắn phiên bản và thời gian hiệu lực |
| Chỉ có câu hỏi answerable | Không đo được abstention | Bổ sung unanswerable và insufficient cases |
| Không tách facet cho câu hỏi nhiều phần | Bỏ sót một phần nhưng điểm tổng vẫn cao | Gán facet và evidence riêng |
| Chỉ chấp nhận một nguồn dù có bản thay thế hợp lệ | Benchmark quá cứng | Mô tả nhóm OR và accepted sources |
| Không ghi hard negatives | Không phát hiện sai phiên bản/phạm vi | Gắn nhãn lý do loại |
| Chia train/test ngẫu nhiên theo câu hỏi | Leakage qua tài liệu hoặc query family | Chia theo source/topic/time khi phù hợp |
| Không rà soát độc lập | Nhãn chủ quan và thiếu nhất quán | Double annotation và adjudication |
| Cập nhật corpus nhưng giữ nhãn cũ | Benchmark không còn tái lập | Version dataset và corpus snapshot |

## 20. Quy trình vận hành và bảo trì dataset

Tập đánh giá cần được duy trì cùng vòng đời của corpus và pipeline.

Khi có tài liệu mới:

- Xác định tài liệu có làm thay đổi nguồn kỳ vọng hoặc câu trả lời chuẩn không.
- Tạo câu hỏi đại diện cho nội dung mới nếu thuộc phạm vi sản phẩm.
- Cập nhật passage mapping sau indexing.
- Thêm hard negative từ phiên bản cũ nếu cần kiểm tra freshness.

Khi tài liệu thay đổi:

- So sánh nội dung và effective date.
- Đánh dấu passage cũ superseded nếu không còn hợp lệ.
- Tạo passage ID mới hoặc version mới.
- Cập nhật reference answer và annotation notes.
- Giữ lại snapshot cũ để chạy benchmark lịch sử.

Khi pipeline thay đổi:

- Kiểm tra mapping passage-to-chunk.
- Chạy lại benchmark với cùng query và corpus snapshot nếu có thể.
- Ghi embedding model, chunking, metadata schema và retriever configuration.
- Không thay nhãn gold chỉ để làm điểm của hệ thống mới cao hơn.

## 21. Bảo mật dữ liệu đánh giá

Benchmark có thể chứa câu hỏi lấy từ log thật, tài liệu nội bộ và thông tin về quyền truy cập. Cần áp dụng nguyên tắc bảo vệ dữ liệu:

- Ẩn danh câu hỏi và loại bỏ định danh cá nhân không cần thiết.
- Không đưa secret, token, thông tin xác thực hoặc dữ liệu nhạy cảm vào dataset dùng chung.
- Phân quyền đọc gold evidence theo cùng mức độ nhạy cảm của tài liệu.
- Tách benchmark public/synthetic khỏi benchmark nội bộ có kiểm soát.
- Không dùng passage ngoài quyền để kiểm tra một người dùng không có quyền.
- Ghi nhận nguồn gốc và cơ sở sử dụng dữ liệu nếu benchmark lấy từ log.
- Có chính sách retention và xóa mẫu khi dữ liệu gốc không còn được phép lưu.

Trong benchmark tenant isolation, có thể tạo dữ liệu giả lập đại diện cho nhiều tenant để kiểm tra filter mà không sao chép nội dung thật của tenant khác vào tập đánh giá.

## 22. Checklist phát hành tập câu hỏi retrieval evaluation

- [ ] Mỗi câu hỏi có ID ổn định, ngôn ngữ và query type.
- [ ] Câu hỏi phản ánh cách người dùng thực sự đặt vấn đề.
- [ ] Mỗi facet bắt buộc có passage hoặc nhóm bằng chứng chuẩn.
- [ ] Passage có source ID, document ID, version và vị trí gốc.
- [ ] Quan hệ AND/OR giữa các đoạn được mô tả rõ.
- [ ] Expected source phân biệt required, preferred, accepted và disallowed.
- [ ] Answerability phân biệt answerable, partial, unanswerable, ambiguous, restricted và conflicting.
- [ ] Có hard negatives về version, tenant, environment và nội dung chỉ liên quan.
- [ ] Reference answer không chứa thông tin ngoài bằng chứng.
- [ ] Có hướng dẫn annotation và rà soát độc lập.
- [ ] Dataset gắn với corpus snapshot và pipeline version.
- [ ] Chia dev/test tránh leakage theo tài liệu, chủ đề hoặc query family.
- [ ] Có kiểm tra cấu trúc và kiểm tra ngữ nghĩa.
- [ ] Dữ liệu nhạy cảm được ẩn danh và phân quyền.
- [ ] Có thể ánh xạ passage chuẩn sang chunk của index hiện tại.

Một tập câu hỏi có bằng chứng chuẩn và nguồn kỳ vọng giúp đánh giá retrieval dựa trên nội dung thực sự cần tìm, thay vì dựa vào điểm similarity hoặc cảm nhận rằng kết quả “có vẻ liên quan”. Khi nhãn thể hiện rõ passage, nguồn, phiên bản, facet, quan hệ AND/OR và khả năng trả lời, nhóm phát triển có thể đo Recall, ranking, source correctness và khả năng nhận biết thiếu bằng chứng. Việc quản lý dataset theo snapshot và mapping passage-to-chunk còn giúp so sánh các phiên bản pipeline Spring AI một cách công bằng và tái lập.
