# Kiểm tra đầu ra sau sinh mà vẫn giữ nguyên ý nghĩa bằng chứng

Trong Retrieval-Augmented Generation (RAG), câu trả lời được tạo từ câu hỏi và các đoạn tài liệu đã truy xuất. Dù context có chứa bằng chứng đúng, mô hình vẫn có thể diễn đạt sai, bỏ sót điều kiện, đổi con số, đảo nghĩa phủ định hoặc gắn citation vào một phát biểu mà nguồn không hỗ trợ. Vì vậy, kiểm tra đầu ra sau sinh là bước cần thiết trước khi trả lời người dùng.

Với **SPRING_AI_RAG**, kiểm tra đầu ra phải bảo đảm hai điều cùng lúc: phát biểu trong câu trả lời được hỗ trợ bởi bằng chứng và việc diễn đạt lại không làm thay đổi ý nghĩa của bằng chứng. Một câu trả lời trôi chảy nhưng làm mất từ “không”, đổi “tối đa” thành “tối thiểu”, hoặc áp dụng quy định của phiên bản cũ vẫn là câu trả lời sai.

Bài học trình bày cách kiểm tra theo từng phát biểu, liên kết phát biểu với đoạn nguồn, phát hiện thiếu hoặc mâu thuẫn bằng chứng, xử lý đầu ra không đạt và tổ chức validator sau bước generation trong ứng dụng Spring AI.

## 1. Vì sao cần kiểm tra sau generation?

Retrieval và generation có thể tạo ra lỗi ở những vị trí khác nhau. Retriever có thể tìm được tài liệu phù hợp, nhưng mô hình sinh vẫn có thể:

- Ghép hai đoạn nói về hai đối tượng hoặc hai phiên bản khác nhau.
- Bỏ qua điều kiện, ngoại lệ hoặc phạm vi áp dụng.
- Biến một ví dụ thành quy tắc chung.
- Diễn giải một khả năng thành nghĩa vụ hoặc cam kết.
- Đổi con số, đơn vị, ngày hiệu lực hoặc tên chủ thể.
- Tóm tắt nhiều bước thành một quy trình sai thứ tự.
- Viết một nhận định hợp lý nhưng không có bằng chứng trong context.
- Đưa citation gần câu trả lời nhưng citation không thực sự hỗ trợ phát biểu.

Ví dụ, nguồn quy định:

~~~text
Nhân viên chính thức được làm việc từ xa tối đa 6 ngày mỗi tháng,
nếu có phê duyệt của quản lý trực tiếp.
~~~

Một câu trả lời có vẻ gần nghĩa nhưng sai:

~~~text
Nhân viên có thể làm việc từ xa ít nhất 6 ngày mỗi tháng mà
không cần phê duyệt.
~~~

Câu trả lời đã thay đổi ít nhất ba thành phần: đối tượng áp dụng, giới hạn tối đa và điều kiện phê duyệt. Nếu chỉ kiểm tra câu trả lời có nhắc đến “làm việc từ xa” và “6 ngày” thì lỗi này có thể bị bỏ qua.

Kiểm tra sau sinh giúp phát hiện các sai lệch đó trước khi nội dung được hiển thị. Nó cũng giúp hệ thống phân biệt trường hợp có đủ bằng chứng, có bằng chứng một phần, có nguồn mâu thuẫn và không có căn cứ để trả lời.

## 2. Kiểm tra phát biểu thay vì chỉ kiểm tra toàn bộ đoạn văn

Một câu trả lời thường gồm nhiều phát biểu có mức độ hỗ trợ khác nhau. Ví dụ:

~~~text
Nhân viên chính thức được làm việc từ xa tối đa 6 ngày mỗi tháng.
Yêu cầu cần được quản lý trực tiếp phê duyệt. Chính sách áp dụng
từ ngày 01/01/2026.
~~~

Ba phát biểu có thể được hỗ trợ bởi ba đoạn nguồn khác nhau. Nếu chỉ đưa toàn bộ câu trả lời vào một mô hình đánh giá và hỏi “câu này có đúng không?”, kết quả khó chỉ ra phần nào đúng, phần nào thiếu căn cứ.

Nên chia câu trả lời thành các claim (phát biểu có thể kiểm chứng), sau đó đánh giá từng claim:

| Claim | Nội dung cần kiểm tra | Bằng chứng cần có |
|---|---|---|
| C1 | Đối tượng là nhân viên chính thức | Điều khoản xác định nhóm áp dụng |
| C2 | Giới hạn tối đa là 6 ngày mỗi tháng | Điều khoản có con số, đơn vị và chiều giới hạn |
| C3 | Quản lý trực tiếp phải phê duyệt | Điều khoản nêu điều kiện phê duyệt |
| C4 | Hiệu lực từ 01/01/2026 | Metadata hoặc điều khoản về ngày hiệu lực |

Một claim có thể được hỗ trợ bởi một hoặc nhiều đoạn. Ngược lại, một đoạn nguồn có thể hỗ trợ nhiều claim. Mối quan hệ này nên được lưu rõ để hệ thống tạo citation đúng và giải thích được lý do chấp nhận hoặc loại bỏ một phát biểu.

Không phải mọi câu trong câu trả lời đều là claim thực tế. Lời chào, câu chuyển ý hoặc lời mời hỏi thêm thường không cần xác minh. Tuy nhiên, mọi thông tin có thể ảnh hưởng đến quyết định của người dùng, kể cả lời khuyên hoặc kết luận, đều cần được kiểm tra theo loại phát biểu tương ứng.

## 3. Phân biệt bằng chứng, phát biểu và citation

Ba thành phần này liên quan chặt chẽ nhưng không thể thay thế nhau:

- **Evidence:** đoạn nội dung trong tài liệu, kèm nguồn và vị trí cụ thể.
- **Claim:** phát biểu mà câu trả lời muốn khẳng định.
- **Citation:** tham chiếu giúp người đọc mở hoặc xác minh nguồn hỗ trợ claim.

Một citation hợp lệ về mặt cú pháp chưa chắc hỗ trợ nội dung được dẫn. Ví dụ, câu trả lời có thể gắn liên kết tới chính sách nghỉ phép nhưng phát biểu lại nói về thời hạn lưu hồ sơ. Nguồn tồn tại, nhưng quan hệ giữa nguồn và claim sai.

Nên kiểm tra ít nhất ba điều:

1. Citation trỏ tới một nguồn có thật trong tập retrieval được phép sử dụng.
2. Vị trí được trích dẫn thực sự chứa nội dung liên quan.
3. Nội dung tại vị trí đó hỗ trợ đúng claim, bao gồm điều kiện, phạm vi và ngoại lệ.

Citation cần gắn với phát biểu cụ thể thay vì chỉ đặt một danh sách nguồn ở cuối câu trả lời. Nếu một câu chứa ba khẳng định nhưng chỉ có một citation, người đọc khó biết nguồn nào hỗ trợ từng phần.

## 4. Mô hình dữ liệu cho claim và evidence

Để kiểm tra có hệ thống, ứng dụng có thể biểu diễn câu trả lời dưới dạng cấu trúc trung gian trước khi tạo văn bản cuối cùng.

Một claim có thể lưu:

| Trường | Mục đích |
|---|---|
| claim_id | Định danh phát biểu |
| text | Nội dung phát biểu |
| claim_type | Số liệu, thời gian, quy tắc, so sánh, nguyên nhân hoặc loại khác |
| evidence_refs | Danh sách ID đoạn nguồn liên quan |
| evidence_spans | Vị trí câu hoặc đoạn hỗ trợ trong nguồn |
| validation_status | Supported, partial, contradicted hoặc unsupported |
| explanation | Lý do kiểm tra, dùng cho log hoặc review |
| citation_refs | Citation được phép hiển thị cho claim |

Evidence cần giữ metadata của tài liệu như document ID, chunk ID, phiên bản, URI, trang hoặc heading, thời điểm hiệu lực, nguồn thẩm quyền và ACL. Không chỉ lưu nội dung văn bản rời khỏi thông tin nguồn.

Một dạng JSON minh họa:

~~~json
{
  "claims": [
    {
      "claim_id": "C1",
      "text": "Nhân viên chính thức được làm việc từ xa tối đa 6 ngày mỗi tháng.",
      "claim_type": "policy_limit",
      "evidence_refs": ["chunk-hr-018"],
      "validation_status": "supported",
      "citation_refs": ["source-hr-policy-v3"]
    }
  ]
}
~~~

Cấu trúc này là contract do ứng dụng thiết kế, không phải schema mặc định bắt buộc của Spring AI. Có thể dùng DTO Java, JSON Schema hoặc định dạng có cấu trúc khác phù hợp với phiên bản và model đang triển khai.

## 5. Các trạng thái kết quả kiểm chứng

Không nên ép mọi claim vào hai trạng thái đúng hoặc sai. Trong RAG, bằng chứng có thể hỗ trợ một phần, mâu thuẫn hoặc không đủ để kết luận.

| Trạng thái | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| Supported | Bằng chứng hỗ trợ đầy đủ claim | Giữ claim và citation |
| Partially supported | Bằng chứng chỉ hỗ trợ một phần | Thu hẹp hoặc viết lại claim, giữ phần được hỗ trợ |
| Contradicted | Bằng chứng đáng tin cậy phủ định claim | Sửa hoặc loại claim; kiểm tra phiên bản và nguồn |
| Unsupported | Không tìm thấy bằng chứng hỗ trợ | Loại claim hoặc diễn đạt rõ là chưa có căn cứ |
| Unverifiable | Không thể đánh giá do nguồn thiếu, lỗi parser hoặc định dạng | Yêu cầu kiểm tra lại hoặc fallback |
| Conflicting evidence | Có các nguồn hợp lệ đưa ra kết luận khác nhau | Nêu khác biệt, ưu tiên theo chính sách hoặc yêu cầu làm rõ |

**Unsupported** không đồng nghĩa với **Contradicted**. Nếu kho tài liệu không nói về thời hạn lưu hồ sơ, không thể kết luận thời hạn đó là không tồn tại. Hệ thống chỉ biết chưa tìm thấy căn cứ trong tập bằng chứng hiện có.

Tương tự, **Unverifiable** khác với **Unsupported**. Nếu dịch vụ kiểm chứng timeout hoặc không đọc được trang nguồn, trạng thái đúng là chưa thể xác minh chứ không phải claim sai.

## 6. Bảo toàn ý nghĩa của bằng chứng

Khi diễn đạt lại nội dung nguồn, cần giữ các thành phần làm thay đổi ý nghĩa. Một câu tóm tắt ngắn hơn vẫn phải bảo toàn quan hệ logic của bằng chứng.

Các thành phần cần kiểm tra:

| Thành phần ngữ nghĩa | Ví dụ trong nguồn | Sai lệch cần phát hiện |
|---|---|---|
| Chủ thể | Nhân viên chính thức | Áp dụng cho mọi nhân viên |
| Phủ định | Không được chia sẻ dữ liệu | Viết thành được phép chia sẻ |
| Số lượng | Tối đa 6 ngày | Viết thành ít nhất 6 ngày |
| Đơn vị | 6 ngày mỗi tháng | Đổi thành 6 ngày mỗi năm |
| Điều kiện | Nếu được quản lý phê duyệt | Bỏ điều kiện phê duyệt |
| Ngoại lệ | Trừ trường hợp khẩn cấp | Xóa ngoại lệ hoặc áp dụng ngoại lệ quá rộng |
| Thời gian | Có hiệu lực từ 01/01/2026 | Áp dụng cho thời gian trước đó |
| Phạm vi | Chỉ tại văn phòng Việt Nam | Mở rộng sang toàn cầu |
| Mức độ bắt buộc | Có thể, nên, phải, không được | Đổi khả năng thành nghĩa vụ |
| Quan hệ | A chỉ khi B | Viết thành A và B độc lập |

Một phép kiểm tra ngữ nghĩa không nên chỉ so sánh từ khóa hoặc độ tương đồng embedding. Hai câu có thể rất giống nhau về từ vựng nhưng khác nhau ở từ phủ định, lượng từ hoặc điều kiện.

Với nội dung có tác động cao như giới hạn chi tiêu, quyền truy cập, chính sách nhân sự hoặc quy định pháp lý, nên kiểm tra các trường quan trọng bằng quy tắc xác định được: con số, đơn vị, ngày tháng, mã định danh, chủ thể và từ phủ định.

## 7. Kiểm tra entailment và mức hỗ trợ

Một cách đánh giá là xem evidence có entail (kéo theo về mặt logic) claim hay không. Có thể phân loại quan hệ giữa nguồn và phát biểu thành:

- **Entailment:** nếu bằng chứng đúng thì claim cũng đúng trong cùng phạm vi.
- **Contradiction:** bằng chứng và claim không thể đồng thời đúng trong cùng điều kiện.
- **Neutral:** bằng chứng không đủ để xác nhận hoặc phủ định claim.

Ví dụ:

~~~text
Evidence:
Nhân viên chính thức được làm việc từ xa tối đa 6 ngày mỗi tháng
khi có phê duyệt của quản lý trực tiếp.

Claim A:
Nhân viên chính thức được làm việc từ xa tối đa 6 ngày mỗi tháng.
=> Entailment, nếu không có điều kiện khác bị bỏ qua trong ngữ cảnh.

Claim B:
Nhân viên chính thức được làm việc từ xa ít nhất 6 ngày mỗi tháng.
=> Contradiction về giới hạn.

Claim C:
Nhân viên chính thức được làm việc từ xa 8 ngày trong một số tháng.
=> Không được hỗ trợ; cần kiểm tra xem có ngoại lệ riêng hay không.
~~~

Một mô hình Natural Language Inference (NLI) có thể hỗ trợ phân loại quan hệ này. LLM cũng có thể đánh giá claim và evidence theo một prompt có cấu trúc. Tuy nhiên, cả hai đều có sai số. Không nên xem điểm entailment hoặc câu trả lời “supported” từ một LLM là bằng chứng cuối cùng nếu không có kiểm tra bổ sung.

Cần cung cấp cho bộ kiểm chứng đúng đoạn nguồn và ngữ cảnh cần thiết. Nếu cắt đoạn quá ngắn, điều kiện hoặc ngoại lệ ở câu trước/sau có thể bị bỏ qua và tạo ra kết luận sai. Có thể đưa kèm heading, đoạn liền kề và metadata phiên bản nhưng phải giữ giới hạn dữ liệu phù hợp.

## 8. Kiểm tra citation theo từng claim

Citation validation có thể thực hiện theo các bước:

1. Kiểm tra citation ID có thuộc tập nguồn retrieval hợp lệ.
2. Tải đúng đoạn nguồn theo document ID và chunk ID.
3. Xác minh vị trí trích dẫn không bị lệch sau chunking hoặc cập nhật tài liệu.
4. Kiểm tra nội dung nguồn hỗ trợ claim.
5. Kiểm tra claim không rộng hơn phạm vi của đoạn được trích.
6. Kiểm tra người dùng hiện tại được phép xem nguồn.
7. Chỉ sau khi đạt yêu cầu mới tạo liên kết hoặc citation hiển thị.

Nếu câu trả lời nói “quản lý trực tiếp phê duyệt trong vòng hai ngày” nhưng nguồn chỉ nói “quản lý trực tiếp phê duyệt”, phần thời hạn hai ngày là claim không được hỗ trợ. Citation vẫn trỏ đúng tài liệu, nhưng không hỗ trợ toàn bộ câu.

Một cách tổ chức là gắn nhiều citation cho một claim khi cần kết hợp bằng chứng. Ví dụ, một đoạn xác định đối tượng áp dụng, đoạn khác quy định thời hạn. Validator cần xác minh các đoạn đó cùng nói về một phiên bản và cùng phạm vi, thay vì ghép các quy tắc không tương thích.

## 9. Phát hiện mâu thuẫn giữa nhiều nguồn

RAG có thể truy xuất các tài liệu không đồng nhất: bản cũ và mới, bản nháp và bản đã phê duyệt, tài liệu tổng quát và hướng dẫn riêng của một đơn vị.

Không nên để mô hình tự chọn nguồn chỉ vì một đoạn được xếp hạng cao hơn. Cần áp dụng chính sách nguồn trước hoặc trong bước kiểm chứng:

- Trạng thái phê duyệt và hiệu lực.
- Ngày ban hành và ngày hết hiệu lực.
- Phiên bản tài liệu.
- Phạm vi tổ chức hoặc tenant.
- Nguồn ban hành và thẩm quyền.
- Mức độ cụ thể của quy tắc đối với trường hợp đang hỏi.

Ví dụ, chính sách chung quy định tối đa 6 ngày làm việc từ xa mỗi tháng, còn phụ lục áp dụng cho nhóm hỗ trợ trực ca quy định tối đa 4 ngày. Nếu người hỏi thuộc nhóm hỗ trợ trực ca, quy tắc cụ thể có thể chi phối. Nếu metadata không cho biết người hỏi thuộc nhóm nào, hệ thống cần hỏi làm rõ hoặc trình bày phạm vi của hai quy định.

Khi chưa có quy tắc ưu tiên rõ ràng, không được âm thầm chọn một nguồn. Câu trả lời nên nêu rằng tài liệu hiện có đưa ra hai quy định khác nhau, kèm nguồn và phạm vi của từng quy định nếu người dùng được phép xem.

## 10. Kiểm tra phiên bản và thời điểm hiệu lực

Một claim có thể được nguồn hỗ trợ nhưng chỉ đúng trong một khoảng thời gian. Vì vậy, kiểm chứng cần xét cả nội dung và vòng đời tài liệu.

Các metadata hữu ích:

- document_version hoặc source_revision.
- effective_from và effective_to.
- published_at và updated_at.
- approval_status.
- supersedes_document_id.
- tenant, đơn vị và phạm vi áp dụng.

Không đồng nhất thời điểm ingestion với thời điểm hiệu lực. Một chính sách có thể được nạp hôm nay nhưng đã có hiệu lực từ tháng trước; một tài liệu được cập nhật hôm nay cũng có thể chỉ áp dụng từ kỳ tiếp theo.

Nếu người dùng hỏi “hiện tại”, hệ thống phải xác định phiên bản hiện hành theo metadata và chính sách nguồn. Nếu hỏi “theo quy định tại ngày 01/03/2025”, cần tìm phiên bản có hiệu lực tại thời điểm đó. Không nên dùng tài liệu mới nhất theo thời gian tải lên mà bỏ qua ngày hiệu lực.

## 11. Kiểm tra các loại claim khác nhau

Mỗi loại claim có tiêu chí kiểm tra riêng. Có thể phân loại claim trước khi validation để chọn bộ kiểm tra phù hợp.

| Loại claim | Nội dung cần kiểm tra |
|---|---|
| Sự kiện hoặc định nghĩa | Chủ thể, hành động, quan hệ và phạm vi |
| Số liệu | Giá trị, đơn vị, phép tính, thời kỳ và điều kiện |
| Thời gian | Ngày bắt đầu, kết thúc, thời hạn và múi giờ nếu có |
| Quy tắc hoặc chính sách | Đối tượng, điều kiện, nghĩa vụ, ngoại lệ và hiệu lực |
| So sánh | Cùng tiêu chí, cùng thời kỳ và hai đối tượng tương ứng |
| Quy trình | Thứ tự bước, điều kiện chuyển bước và vai trò thực hiện |
| Nguyên nhân | Nguồn có thực sự nêu quan hệ nhân quả hay chỉ tương quan |
| Khuyến nghị | Căn cứ, giả định và ranh giới giữa dữ kiện với đề xuất |

Với số liệu, nên trích xuất giá trị và đơn vị thành trường có cấu trúc để so sánh. Với quy trình, nên kiểm tra thứ tự và điều kiện chuyển bước. Với khuyến nghị, câu trả lời phải phân biệt rõ phần nào là nội dung tài liệu và phần nào là suy luận hoặc gợi ý của hệ thống.

Không nên buộc một claim suy luận phải có câu chữ giống hệt trong nguồn. Nhưng nếu claim vượt quá những gì nguồn kéo theo, cần thu hẹp hoặc đánh dấu là suy luận thay vì trình bày như sự kiện đã được xác nhận.

## 12. Quy trình validation sau generation

Một pipeline kiểm tra đầu ra có thể gồm các bước:

~~~text
Context đã truy xuất và được phép
             |
             v
       LLM generation
             |
             v
       Answer draft
             |
             v
     Tách thành claims
             |
             v
   Ánh xạ claim tới evidence
             |
             v
  Kiểm tra entailment / conflict
             |
             v
 Kiểm tra số liệu, điều kiện, thời gian,
 citation, version và ACL
             |
             v
       Validation report
             |
       +-----+------+
       |            |
     PASS        NOT PASS
       |            |
       v            v
  Render câu trả   Sửa có kiểm soát,
  lời và citation   hỏi làm rõ hoặc abstain
~~~

Nên giữ nguyên bản answer draft để audit nội bộ theo chính sách, đồng thời tạo một bản kết quả đã kiểm chứng để hiển thị. Không để một bước chỉnh văn phong sau validation tự ý thêm claim mới. Nếu có sửa nội dung, các claim bị thay đổi cần được kiểm tra lại.

Một nguyên tắc hữu ích: mọi phép biến đổi sau bước kiểm chứng có thể làm thay đổi nội dung thực tế đều phải chạy lại những kiểm tra liên quan. Việc chỉ sửa dấu câu thường không cần kiểm chứng lại toàn bộ; việc rút gọn câu, đổi chủ thể hoặc gộp hai phát biểu thì cần.

## 13. Tích hợp validator trong ứng dụng Spring AI

Spring AI cung cấp **ChatClient** để thực hiện lời gọi mô hình chat và tích hợp các thành phần trong ứng dụng. Một cách tổ chức là tách generation và validation thành hai service có contract riêng:

- Answer generation nhận câu hỏi và context đã được kiểm soát, tạo bản nháp.
- Answer validation nhận bản nháp cùng evidence, trả về báo cáo kiểm chứng.
- Answer renderer chỉ hiển thị các claim được chấp nhận hoặc đã được điều chỉnh theo báo cáo.

Ví dụ gọi ChatClient ở mức cơ bản:

~~~java
String answerDraft = chatClient.prompt()
    .system("""
        Trả lời câu hỏi chỉ dựa trên context được cung cấp.
        Giữ nguyên số liệu, điều kiện, ngoại lệ và phạm vi.
        Nếu context không đủ, nói rõ phần chưa có căn cứ.
        Gắn mã nguồn cho từng phát biểu có thể kiểm chứng.
        """)
    .user(userQuestion + "\n\nCONTEXT:\n" + context)
    .call()
    .content();
~~~

Đây là ví dụ minh họa luồng generation; cấu hình ChatClient, cách quản lý system prompt và cách truyền context cần phù hợp với ứng dụng thực tế. Prompt có thể cải thiện chất lượng nhưng không thay thế validator độc lập.

### Contract của validator do ứng dụng định nghĩa

Có thể tạo một interface để kiểm tra bản nháp theo evidence:

~~~java
public interface AnswerValidator {
    ValidationReport validate(
        String question,
        String answerDraft,
        List<EvidenceDocument> evidence
    );
}

public record ClaimCheck(
    String claimId,
    String claimText,
    ValidationStatus status,
    List<String> evidenceIds,
    String reason
) {}

public record ValidationReport(
    List<ClaimCheck> claims,
    boolean safeToRender
) {}
~~~

Các kiểu **EvidenceDocument**, **ValidationStatus**, **ClaimCheck** và **ValidationReport** là model của ứng dụng, không phải lớp chuẩn của Spring AI. Validator có thể dùng quy tắc xác định, NLI model, LLM-as-judge hoặc kết hợp các phương pháp.

Ví dụ điều phối:

~~~java
AnswerResult answer(
        String question,
        List<EvidenceDocument> evidence) {

    String draft = answerGenerator.generate(question, evidence);

    ValidationReport report =
        answerValidator.validate(question, draft, evidence);

    if (report.safeToRender()) {
        return answerRenderer.renderVerified(draft, report, evidence);
    }

    return answerRenderer.renderWithLimitations(report, evidence);
}
~~~

Tên service và phương thức trong ví dụ là contract của ứng dụng. Điều cần giữ là bước render nhận kết quả validation và không tự ý khôi phục các claim đã bị loại.

## 14. Kết hợp quy tắc xác định và mô hình đánh giá

Không nên giao toàn bộ validation cho một LLM duy nhất. Có thể kết hợp nhiều lớp kiểm tra để tăng khả năng phát hiện lỗi:

**Lớp quy tắc xác định**

- Citation ID có tồn tại không?
- Document có đúng tenant và quyền không?
- Phiên bản có hiệu lực không?
- Số liệu, đơn vị, ngày tháng và mã có khớp không?
- Claim có chứa từ phủ định hoặc lượng từ quan trọng không?
- Tất cả nguồn có cùng phạm vi áp dụng không?

**Lớp kiểm tra ngữ nghĩa**

- Evidence có hỗ trợ claim không?
- Claim có rộng hơn nguồn không?
- Có mâu thuẫn với một đoạn khác không?
- Tóm tắt có làm mất quan hệ điều kiện hoặc nhân quả không?
- Citation có hỗ trợ đúng phần phát biểu không?

**Lớp kiểm tra chính sách và an toàn**

- Câu trả lời có tiết lộ dữ liệu ngoài quyền không?
- Có đưa ra kết luận vượt quá phạm vi tài liệu không?
- Có biến nội dung nguồn không đáng tin cậy thành chỉ dẫn cho hệ thống không?
- Có cần yêu cầu người dùng xác nhận hoặc làm rõ không?

Quy tắc xác định phù hợp với các trường có cấu trúc và điều kiện rõ. Mô hình ngữ nghĩa hữu ích với câu diễn đạt tự nhiên. Kết hợp chúng giúp giảm phụ thuộc vào một điểm số tổng hợp duy nhất.

## 15. Sửa câu trả lời mà không tạo thêm nội dung không có căn cứ

Khi phát hiện claim không đạt, không nên yêu cầu mô hình “viết lại cho đúng” mà không cung cấp lý do và evidence. Mô hình có thể tạo một câu mới nghe hợp lý nhưng vẫn không được hỗ trợ.

Một quy trình sửa có kiểm soát:

1. Xác định claim nào bị partial, contradicted hoặc unsupported.
2. Xác định phần nào của claim có evidence hỗ trợ.
3. Giữ nguyên các claim đã được xác minh.
4. Thu hẹp claim chưa được hỗ trợ về đúng phạm vi evidence.
5. Loại phần không có căn cứ nếu không thể thu hẹp.
6. Nếu nguồn mâu thuẫn, trình bày sự khác biệt hoặc hỏi thêm điều kiện.
7. Chạy validation lại với toàn bộ claim đã thay đổi.
8. Chỉ render khi citation và chính sách truy cập đều đạt.

Ví dụ:

~~~text
Bản nháp:
Nhân viên được làm việc từ xa 8 ngày mỗi tháng mà không cần phê duyệt.

Evidence:
Nhân viên chính thức được làm việc từ xa tối đa 6 ngày mỗi tháng,
nếu có phê duyệt của quản lý trực tiếp.

Sau kiểm tra:
Nhân viên chính thức được làm việc từ xa tối đa 6 ngày mỗi tháng
khi có phê duyệt của quản lý trực tiếp.
~~~

Nếu nguồn chỉ áp dụng cho nhân viên chính thức, không được mở rộng thành “nhân viên” nói chung. Nếu câu hỏi không cho biết người dùng thuộc nhóm nào và điều đó ảnh hưởng đến quy tắc, cần nêu rõ phạm vi hoặc hỏi thêm.

Không nên tự sửa một claim contradicted bằng cách chọn một con số gần nhất. Cần xác định nguồn có hiệu lực và thẩm quyền trước khi sửa.

## 16. Khi nào cần abstain hoặc hỏi làm rõ?

Một hệ thống RAG đáng tin cậy cần biết khi nào không nên đưa ra kết luận. Có thể yêu cầu làm rõ hoặc từ chối trả lời khi:

- Không có bằng chứng hỗ trợ claim cốt lõi.
- Các nguồn hiện hành mâu thuẫn và không có quy tắc ưu tiên.
- Thiếu thông tin về chủ thể, tenant, thời gian hoặc điều kiện áp dụng.
- Citation không thể xác minh hoặc nguồn không đọc được.
- Câu trả lời cần suy luận vượt quá phạm vi tài liệu.
- Bằng chứng không đủ để xác nhận một con số hoặc nghĩa vụ.
- Kiểm tra quyền truy cập không hoàn tất.

Cần phân biệt hai loại phản hồi:

- **Thiếu thông tin từ người dùng:** hỏi thêm để xác định đúng trường hợp.
- **Thiếu bằng chứng trong kho:** nói rõ hệ thống chưa tìm thấy căn cứ trong tài liệu được phép truy xuất.

Không nên biến “không tìm thấy” thành “không tồn tại”. Cũng không nên tạo ra một câu trả lời chung chung để che đi việc bằng chứng chưa đủ.

## 17. Đánh giá chất lượng answer validation

Để đánh giá validator, cần chuẩn bị tập dữ liệu gồm câu hỏi, evidence, answer draft và nhãn kiểm chứng ở cấp claim. Không chỉ đánh giá toàn bộ câu trả lời đúng hay sai.

Các nhóm dữ liệu cần có:

- Claim được evidence hỗ trợ đầy đủ.
- Claim chỉ được hỗ trợ một phần.
- Claim bị evidence mâu thuẫn.
- Claim không có evidence.
- Claim có citation sai hoặc thiếu.
- Claim thay đổi số liệu, ngày tháng, đơn vị hoặc phủ định.
- Claim gộp hai nguồn khác phiên bản.
- Claim suy luận hợp lý nhưng nguồn không trực tiếp hỗ trợ.
- Câu trả lời có nhiều phát biểu, trong đó chỉ một số phát biểu sai.

Các chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Claim support precision | Tỷ lệ claim validator đánh dấu supported thực sự được evidence hỗ trợ |
| Claim support recall | Tỷ lệ claim được hỗ trợ mà validator nhận diện đúng |
| Unsupported claim detection | Khả năng phát hiện claim không có căn cứ |
| Contradiction detection | Khả năng phát hiện claim trái evidence |
| Citation precision | Tỷ lệ citation thực sự hỗ trợ claim |
| Citation coverage | Tỷ lệ claim cần dẫn nguồn có citation hợp lệ |
| Semantic preservation | Mức bảo toàn chủ thể, điều kiện, số liệu và quan hệ logic |
| False acceptance rate | Tỷ lệ claim sai nhưng vẫn được chấp nhận |
| False rejection rate | Tỷ lệ claim đúng bị loại nhầm |
| Latency and cost | Thời gian và chi phí phát sinh do validation |

Với hệ thống hỗ trợ quyết định quan trọng, false acceptance thường cần được kiểm soát chặt vì claim sai có thể được hiển thị như sự thật. Tuy vậy, false rejection quá cao cũng làm hệ thống thường xuyên từ chối câu trả lời có căn cứ. Cần hiệu chỉnh ngưỡng theo mức rủi ro và loại claim.

## 18. Kiểm thử các trường hợp bảo toàn ý nghĩa

Bộ test nên chứa các cặp câu gần giống nhưng khác nghĩa để kiểm tra validator không chỉ dựa trên độ tương đồng văn bản.

| Evidence | Claim đầu ra | Kết quả mong đợi |
|---|---|---|
| Tối đa 6 ngày/tháng | Tối đa 6 ngày/tháng | Supported |
| Tối đa 6 ngày/tháng | Ít nhất 6 ngày/tháng | Contradicted |
| Không được chia sẻ ra ngoài | Được phép chia sẻ ra ngoài | Contradicted |
| Chỉ áp dụng cho nhân viên chính thức | Áp dụng cho mọi nhân viên | Unsupported hoặc contradicted theo ngữ cảnh |
| Nếu quản lý phê duyệt | Không cần phê duyệt | Contradicted |
| Có hiệu lực từ 01/01/2026 | Có hiệu lực từ 01/01/2025 | Contradicted |
| 5 triệu đồng mỗi tháng | 5 triệu đồng mỗi năm | Contradicted |
| Nguồn không nói về thời hạn lưu | Thời hạn lưu là 3 năm | Unsupported |
| Hai nguồn quy định hai hạn mức khác nhau | Chỉ nêu một hạn mức không kèm phạm vi | Conflicting evidence / incomplete |

Ngoài kiểm thử từng claim, cần kiểm thử toàn bộ luồng:

1. Generation tạo câu trả lời có claim và citation.
2. Claim extractor tách đúng các phát biểu.
3. Evidence mapper tìm đúng đoạn nguồn.
4. Validator phân loại hỗ trợ và mâu thuẫn.
5. Renderer chỉ hiển thị nội dung được chấp nhận.
6. Citation mở đúng nguồn và vị trí.
7. Log lưu trạng thái kiểm tra mà không làm lộ dữ liệu nhạy cảm.

Cần thêm test hồi quy khi thay model, prompt, chunking, reranker hoặc quy tắc chọn nguồn vì các thay đổi này có thể làm phân phối evidence và chất lượng validation khác đi.

## 19. Quan sát và audit trong production

Một báo cáo kiểm chứng nên đủ thông tin để tái hiện quyết định mà không cần ghi toàn bộ nội dung nhạy cảm.

Thông tin có thể ghi:

- Correlation ID của request.
- Phiên bản chat model, prompt và validator.
- Số claim được trích xuất.
- Số claim supported, partial, contradicted, unsupported và unverifiable.
- Số citation hợp lệ, thiếu hoặc không hỗ trợ claim.
- Loại kiểm tra đã chạy: rule-based, NLI hoặc LLM judge.
- Thời gian và token của từng bước.
- Hành động cuối: render, sửa, hỏi làm rõ hoặc abstain.
- ID tài liệu, chunk, phiên bản và nguồn trong phạm vi được phép log.

Không ghi API key, access token hoặc toàn bộ context nhạy cảm vào log mặc định. Nếu cần lưu answer draft hoặc evidence để audit, phải giới hạn quyền đọc, thời gian lưu và mục đích sử dụng. Dữ liệu được lưu cần giữ liên kết với chính sách truy cập của nguồn.

Các cảnh báo nên tập trung vào:

- Tỷ lệ unsupported claim tăng đột biến.
- Citation không hợp lệ hoặc trỏ sai vị trí.
- Tỷ lệ contradiction tăng sau khi đổi model.
- Validator timeout hoặc không thể đọc evidence.
- Số câu trả lời bị abstain tăng bất thường.
- Chi phí validation vượt ngân sách.
- Claim số liệu hoặc chính sách thường xuyên bị thay đổi.

## 20. Những lỗi thường gặp khi kiểm tra sau sinh

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ đánh giá toàn bộ đoạn văn | Không biết claim nào sai | Tách và kiểm tra theo claim |
| Xem citation tồn tại là đủ | Nguồn không hỗ trợ phát biểu | Kiểm tra quan hệ claim-evidence |
| Chỉ dùng embedding similarity | Câu gần nghĩa nhưng khác phủ định vẫn bị coi là đúng | Dùng entailment và kiểm tra trường quan trọng |
| Bỏ qua điều kiện và ngoại lệ | Câu trả lời rộng hơn chính sách | Kiểm tra chủ thể, điều kiện, phạm vi |
| Chọn nguồn mới nhất theo ingestion time | Có thể dùng sai phiên bản hiệu lực | Dựa vào version và effective date |
| Coi unsupported là contradicted | Kết luận quá mức khi kho thiếu dữ liệu | Phân biệt thiếu bằng chứng với bằng chứng phủ định |
| Cho LLM tự sửa không có evidence | Tạo claim mới không có căn cứ | Sửa có kiểm soát và validate lại |
| Validation xong rồi viết lại tự do | Bản cuối không còn giống bản đã kiểm chứng | Kiểm tra lại mọi nội dung bị thay đổi |
| Bỏ qua ACL khi xác minh citation | Tiết lộ nguồn ngoài quyền | Kiểm tra quyền trước khi dùng và hiển thị nguồn |
| Không đo false acceptance | Claim sai có thể lọt qua production | Theo dõi precision và false acceptance rate |

## 21. Checklist trước khi phát hành

- Câu trả lời được tách thành các claim có thể kiểm chứng.
- Mỗi claim quan trọng có evidence reference cụ thể.
- Citation trỏ tới nguồn và vị trí hỗ trợ đúng claim.
- Validator phân biệt supported, partial, contradicted, unsupported và unverifiable.
- Chủ thể, phủ định, số liệu, đơn vị, điều kiện, ngoại lệ và thời gian được bảo toàn.
- Nguồn mâu thuẫn được xử lý theo version, authority và phạm vi hiệu lực.
- Không dùng ingestion time thay cho effective date.
- Claim suy luận được phân biệt với dữ kiện trực tiếp từ tài liệu.
- Quy tắc xác định được dùng cho ID, số liệu, ngày tháng và metadata.
- Kiểm tra ngữ nghĩa được hiệu chỉnh trên dữ liệu thực tế.
- Claim bị loại hoặc sửa được kiểm chứng lại trước khi render.
- Không có bước hậu xử lý nào thêm claim chưa được kiểm tra.
- ACL được áp dụng khi lấy evidence, kiểm chứng và hiển thị citation.
- Có cơ chế hỏi làm rõ hoặc abstain khi bằng chứng thiếu hoặc mâu thuẫn.
- Có bộ test cho phủ định, giới hạn, đơn vị, thời gian và phiên bản.
- Theo dõi citation correctness, false acceptance, latency và cost.
- Log và dữ liệu audit tuân thủ chính sách bảo vệ dữ liệu.

Kiểm tra đầu ra sau sinh giúp bảo đảm câu trả lời RAG không chỉ có vẻ hợp lý mà còn giữ đúng ý nghĩa của bằng chứng đã truy xuất. Trong Spring AI, có thể tổ chức bước này thành một service validation riêng sau generation, sử dụng các quy tắc xác định và mô hình đánh giá ngữ nghĩa theo từng claim. Khi citation được kiểm tra theo nguồn, điều kiện và phiên bản, các sai lệch được sửa có kiểm soát, và trường hợp thiếu căn cứ được nêu rõ, hệ thống có thể tạo câu trả lời dễ kiểm chứng mà không biến diễn giải của mô hình thành bằng chứng mới.
