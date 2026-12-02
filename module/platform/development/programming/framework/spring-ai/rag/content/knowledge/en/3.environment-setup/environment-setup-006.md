# Chuẩn bị bộ tài liệu nhỏ cùng câu hỏi có đáp án kiểm chứng

Một ứng dụng Retrieval-Augmented Generation (RAG) chỉ có thể được đánh giá khi ta biết trước câu trả lời đúng cần dựa vào tài liệu nào. Trước khi cấu hình embedding model, vector store và ChatClient trong Spring AI, hãy chuẩn bị một bộ tài liệu nhỏ, có nội dung rõ ràng, cùng tập câu hỏi và đáp án có thể kiểm tra bằng bằng chứng cụ thể.

Bài học này hướng dẫn tạo một bộ dữ liệu thực hành có thể dùng lặp lại trong suốt quá trình phát triển Spring AI RAG. Bộ dữ liệu gồm tài liệu giả lập, metadata, phiên bản, câu hỏi có thể trả lời, câu hỏi cần kết hợp nhiều tài liệu và câu hỏi không có đáp án. Nhờ vậy, ta có thể quan sát riêng chất lượng nạp dữ liệu, truy xuất, sinh câu trả lời và dẫn nguồn.

## 1. Vì sao cần chuẩn bị dữ liệu trước khi thử RAG?

Khi mới bắt đầu, một câu trả lời đúng chưa chứng minh pipeline hoạt động tốt. Có thể LLM đã biết sẵn thông tin, tự suy luận từ câu hỏi hoặc tình cờ tạo ra đáp án đúng dù retrieval không tìm thấy tài liệu liên quan. Ngược lại, câu trả lời sai chưa chắc do model: tài liệu có thể chưa được nạp, parser làm mất nội dung, chunking tách rời bằng chứng hoặc truy vấn lấy nhầm đoạn.

Một corpus nhỏ có đáp án kiểm chứng giúp tách các khả năng đó. Với mỗi câu hỏi, ta biết:

- Câu hỏi có thể trả lời từ corpus hay không.
- Tài liệu và đoạn nội dung nào chứa bằng chứng.
- Câu trả lời kỳ vọng gồm những sự kiện nào.
- Câu hỏi cần một tài liệu hay cần kết hợp nhiều tài liệu.
- Hệ thống cần trả lời, trả lời có điều kiện hay thừa nhận chưa đủ dữ liệu.

Trong giai đoạn đầu, corpus nên nhỏ và dễ đọc bằng mắt. Khi kết quả khác kỳ vọng, người học có thể mở tài liệu gốc, xem Document sau khi nạp và đối chiếu danh sách kết quả truy xuất mà không phải xử lý hàng nghìn bản ghi.

Bộ dữ liệu trong bài sử dụng chính sách giả lập cho một cửa hàng thiết bị. Đây là dữ liệu học tập, không phải chính sách của một doanh nghiệp thật. Không dùng thông tin cá nhân, đơn hàng hoặc tài liệu nội bộ thật trong bộ thực hành ban đầu.

## 2. Nguyên tắc thiết kế corpus thực hành

Một bộ tài liệu tốt cho thử nghiệm ban đầu cần có phạm vi nhỏ, dữ kiện rõ và khả năng truy vết.

**Chọn một miền nghiệp vụ hẹp.** Ví dụ này chỉ bao gồm hoàn tiền, giao hàng, bảo hành và bảo mật tài khoản. Các chủ đề có liên hệ với nhau nhưng mỗi chính sách có một nguồn xác định. Tránh đưa nhiều lĩnh vực không liên quan vào corpus đầu tiên vì sẽ khó biết kết quả sai đến từ đâu.

**Mỗi dữ kiện quan trọng phải có nguồn chuẩn.** Nếu thời hạn hoàn tiền là 30 ngày, hãy ghi con số đó ở một tài liệu chính sách duy nhất. Không tạo thêm tài liệu khác nói 14 ngày hoặc 45 ngày nếu bài thực hành chưa chủ đích kiểm tra xung đột phiên bản. Khi muốn học xử lý xung đột, hãy tạo một bài kiểm thử riêng và ghi rõ ngày hiệu lực.

**Viết tài liệu như tài liệu mà ứng dụng thật sẽ nhận.** Dùng tiêu đề, mục, câu hoàn chỉnh và thuật ngữ nhất quán. Không chỉ lưu một tập từ khóa rời rạc, vì như vậy không kiểm tra được khả năng trích xuất cấu trúc và ngữ cảnh.

**Giữ dữ kiện có thể xác minh.** Tránh câu mơ hồ như “xử lý nhanh chóng” nếu muốn kiểm tra thời hạn. Dùng đơn vị rõ ràng: phân biệt “ngày theo lịch” và “ngày làm việc”; ghi rõ mốc bắt đầu tính thời gian.

**Có câu hỏi không thể trả lời từ corpus.** Một hệ thống RAG tốt cần nhận ra khi không có bằng chứng. Nếu tất cả câu hỏi đều có đáp án, ta không kiểm tra được khả năng từ chối suy đoán.

**Đặt định danh ổn định.** Mỗi tài liệu có mã docId riêng; mỗi câu hỏi có mã questionId riêng. Không dựa vào thứ tự file hoặc thứ tự kết quả vector search để xác định nguồn.

## 3. Tạo bộ tài liệu mẫu

Dùng bốn tài liệu ngắn. Mỗi tài liệu có mã định danh, phiên bản và nội dung. Có thể lưu chúng thành bốn file UTF-8 trong thư mục tài nguyên của ứng dụng hoặc đưa vào fixture của test.

Ví dụ cấu trúc thư mục:

~~~text
src/
  main/
    resources/
      rag-lab/
        corpus-v1/
          D01-refund-policy.md
          D02-shipping-policy.md
          D03-warranty-policy.md
          D04-account-security.md
  test/
    resources/
      rag-lab/
        questions-v1.jsonl
~~~

Tên thư mục chỉ là gợi ý để tổ chức dữ liệu trong ứng dụng. Có thể dùng vị trí khác, miễn là đường dẫn nguồn và phiên bản được lưu nhất quán trong metadata.

### D01 — Chính sách hoàn tiền

~~~text
docId: D01
title: Chính sách hoàn tiền
version: 1
effectiveDate: 2026-01-01
section: refund

1. Thời hạn yêu cầu
Khách hàng có thể gửi yêu cầu hoàn tiền trong vòng 30 ngày theo lịch kể từ ngày nhận hàng.

2. Điều kiện
Sản phẩm phải chưa qua sử dụng và còn bao bì gốc. Yêu cầu cần kèm mã đơn hàng hoặc bằng chứng mua hàng.

3. Thời gian xử lý
Sau khi yêu cầu được phê duyệt, khoản hoàn tiền được xử lý trong 5 đến 7 ngày làm việc.

4. Ngoại lệ
Thẻ quà tặng kỹ thuật số không được hoàn tiền.
~~~

### D02 — Chính sách giao hàng

~~~text
docId: D02
title: Chính sách giao hàng
version: 1
effectiveDate: 2026-01-01
section: shipping

1. Giao hàng tiêu chuẩn
Thời gian giao hàng tiêu chuẩn là 3 đến 5 ngày làm việc kể từ khi đơn hàng được bàn giao cho đơn vị vận chuyển.

2. Giao hàng nhanh
Thời gian giao hàng nhanh là 1 đến 2 ngày làm việc kể từ khi đơn hàng được bàn giao cho đơn vị vận chuyển.

3. Theo dõi đơn hàng
Sau khi đơn hàng được bàn giao cho đơn vị vận chuyển, hệ thống gửi email có liên kết theo dõi đến địa chỉ email dùng khi đặt hàng.
~~~

### D03 — Chính sách bảo hành thiết bị

~~~text
docId: D03
title: Chính sách bảo hành thiết bị
version: 1
effectiveDate: 2026-01-01
section: warranty

1. Thời hạn
Thiết bị được bảo hành trong 12 tháng kể từ ngày mua hàng.

2. Phạm vi loại trừ
Hư hỏng do rơi, va đập hoặc chất lỏng xâm nhập không thuộc phạm vi bảo hành tiêu chuẩn.

3. Hồ sơ
Khách hàng cần cung cấp bằng chứng mua hàng khi gửi yêu cầu bảo hành.
~~~

### D04 — Hướng dẫn bảo mật tài khoản

~~~text
docId: D04
title: Hướng dẫn bảo mật tài khoản
version: 1
effectiveDate: 2026-01-01
section: account-security

1. Đặt lại mật khẩu
Tại trang đăng nhập, chọn “Quên mật khẩu”, nhập địa chỉ email đã đăng ký và mở liên kết đặt lại được gửi qua email.

2. Thời hạn liên kết
Liên kết đặt lại mật khẩu có hiệu lực trong 15 phút kể từ khi được tạo. Nếu liên kết hết hạn, người dùng cần yêu cầu gửi liên kết mới.

3. Bảo vệ thông tin
Nhân viên hỗ trợ không bao giờ yêu cầu người dùng cung cấp mật khẩu hiện tại hoặc mật khẩu mới.
~~~

Các tài liệu trên cố ý dùng số liệu cụ thể và mốc tính thời gian rõ ràng. Ví dụ, thời gian giao hàng được tính từ lúc bàn giao cho đơn vị vận chuyển, còn thời hạn hoàn tiền được tính từ ngày khách hàng nhận hàng. Nếu câu hỏi bỏ qua mốc tính, đáp án cần nêu lại mốc để tránh diễn giải sai.

Trong file thực tế, lưu metadata ở front matter, JSON sidecar hoặc hệ thống quản lý nguồn đều được. Dù chọn cách nào, nội dung metadata phải được chuyển vào Document khi nạp để có thể truy vết sau truy xuất.

## 4. Metadata cần lưu cùng Document

Nội dung văn bản cho biết chính sách nói gì; metadata cho biết đoạn văn đến từ đâu và thuộc phiên bản nào. Một cấu trúc tối thiểu có thể gồm:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| docId | D01 | Định danh ổn định của tài liệu |
| title | Chính sách hoàn tiền | Hiển thị tên nguồn |
| source | rag-lab/corpus-v1/D01-refund-policy.md | Truy vết file nguồn |
| version | 1 | Phân biệt các lần phát hành |
| effectiveDate | 2026-01-01 | Biết thời điểm chính sách có hiệu lực |
| section | refund | Lọc hoặc nhóm nội dung |
| chunkIndex | 0 | Xác định vị trí đoạn sau chunking |
| accessGroup | demo-public | Minh họa nhãn phạm vi truy cập |

Không phải vector store nào cũng xử lý mọi kiểu metadata giống nhau. Hãy kiểm tra kiểu dữ liệu được hỗ trợ và quy tắc lọc của implementation cụ thể. Với bộ thực hành công khai này, accessGroup chỉ giúp minh họa metadata; nó không thay thế cơ chế xác thực và phân quyền của ứng dụng.

Khi chia một tài liệu thành nhiều chunk, mỗi chunk phải giữ docId, source, version, section và các metadata cần thiết khác. Có thể thêm chunkIndex hoặc page để xác định vị trí. Không gắn metadata nguồn sau khi retrieval đã xảy ra, vì khi đó ứng dụng có thể không còn đủ thông tin để xác minh citation.

## 5. Chuyển tài liệu thành Document trong Spring AI

Spring AI dùng Document để biểu diễn nội dung văn bản cùng metadata. Với corpus nhỏ, có thể đọc file thành chuỗi rồi tạo Document để tập trung học luồng nạp và truy xuất. Khi xử lý PDF, DOCX hoặc HTML, bổ sung reader/parser phù hợp trước bước tạo Document.

Ví dụ sau minh họa cách tạo Document trực tiếp. Trong ứng dụng thật, nên đọc nội dung từ các file corpus thay vì duy trì hai bản nội dung khác nhau trong mã nguồn và file dữ liệu.

~~~java
List<Document> documents = List.of(
    new Document(
        """
        Khách hàng có thể gửi yêu cầu hoàn tiền trong vòng 30 ngày
        theo lịch kể từ ngày nhận hàng.
        Sản phẩm phải chưa qua sử dụng và còn bao bì gốc.
        Sau khi yêu cầu được phê duyệt, khoản hoàn tiền được xử lý
        trong 5 đến 7 ngày làm việc.
        Thẻ quà tặng kỹ thuật số không được hoàn tiền.
        """,
        Map.of(
            "docId", "D01",
            "title", "Chính sách hoàn tiền",
            "source", "rag-lab/corpus-v1/D01-refund-policy.md",
            "version", "1",
            "section", "refund",
            "accessGroup", "demo-public"
        )
    ),
    new Document(
        """
        Thời gian giao hàng tiêu chuẩn là 3 đến 5 ngày làm việc
        kể từ khi đơn hàng được bàn giao cho đơn vị vận chuyển.
        Thời gian giao hàng nhanh là 1 đến 2 ngày làm việc
        kể từ khi đơn hàng được bàn giao cho đơn vị vận chuyển.
        Sau khi bàn giao, hệ thống gửi email có liên kết theo dõi.
        """,
        Map.of(
            "docId", "D02",
            "title", "Chính sách giao hàng",
            "source", "rag-lab/corpus-v1/D02-shipping-policy.md",
            "version", "1",
            "section", "shipping",
            "accessGroup", "demo-public"
        )
    )
);

// Embedding được thực hiện thông qua cấu hình VectorStore tương ứng.
vectorStore.add(documents);
~~~

Đây là ví dụ rút gọn với hai tài liệu để minh họa API. Khi chạy bộ thực hành đầy đủ, nạp cả D01 đến D04. Các import, bean và dependency cụ thể phụ thuộc phiên bản Spring AI và vector store mà dự án sử dụng.

Trước khi gọi vectorStore.add, hãy kiểm tra:

- Nội dung file được đọc đúng encoding UTF-8, dấu tiếng Việt không bị lỗi.
- docId và source không bị thiếu.
- Metadata của mỗi Document trỏ về đúng file và phiên bản.
- Không vô tình nạp lặp cùng một corpus nhiều lần.
- Nếu có chunking, nội dung các chunk giữ đủ ngữ cảnh và metadata nguồn.

Với ví dụ nhỏ, mỗi tài liệu có thể chỉ cần một Document. Khi tài liệu dài hơn, hãy chia thành chunk theo cấu trúc và đo chất lượng bằng bộ câu hỏi ở phần sau. Không nên chọn chunk size chỉ dựa trên một con số mặc định.

## 6. Tạo bộ câu hỏi có đáp án và bằng chứng

Câu hỏi kiểm chứng phải được viết độc lập với câu trả lời do LLM tạo ra. Mỗi câu hỏi cần có đáp án kỳ vọng, mã tài liệu hỗ trợ và phần bằng chứng cụ thể. Khi so sánh kết quả, hãy kiểm tra ý nghĩa và dữ kiện thay vì yêu cầu model phải tạo đúng từng chữ.

Bộ câu hỏi dưới đây dùng cùng corpus corpus-v1.

| ID | Câu hỏi | Đáp án kỳ vọng | Bằng chứng cần tìm |
|---|---|---|---|
| Q01 | Tôi có bao lâu kể từ khi nhận hàng để yêu cầu hoàn tiền? | Trong vòng 30 ngày theo lịch kể từ ngày nhận hàng. | D01, mục 1 |
| Q02 | Nếu yêu cầu hoàn tiền đã được duyệt, thường mất bao lâu để xử lý? | Từ 5 đến 7 ngày làm việc sau khi được phê duyệt. | D01, mục 3 |
| Q03 | Giao hàng nhanh mất mấy ngày? | Từ 1 đến 2 ngày làm việc kể từ khi bàn giao cho đơn vị vận chuyển. | D02, mục 2 |
| Q04 | Khi nào tôi nhận được liên kết theo dõi đơn hàng? | Sau khi đơn hàng được bàn giao cho đơn vị vận chuyển, liên kết được gửi qua email đặt hàng. | D02, mục 3 |
| Q05 | Thiết bị được bảo hành bao lâu và tính từ thời điểm nào? | 12 tháng kể từ ngày mua hàng. | D03, mục 1 |
| Q06 | Máy bị rơi vỡ có được bảo hành tiêu chuẩn không? | Không. Hư hỏng do rơi, va đập hoặc chất lỏng xâm nhập bị loại trừ. | D03, mục 2 |
| Q07 | Liên kết đặt lại mật khẩu có hiệu lực bao lâu? | 15 phút kể từ khi liên kết được tạo. | D04, mục 2 |
| Q08 | Nhân viên hỗ trợ có được yêu cầu mật khẩu của tôi không? | Không. Nhân viên hỗ trợ không bao giờ yêu cầu mật khẩu hiện tại hoặc mật khẩu mới. | D04, mục 3 |
| Q09 | Hãy so sánh thời gian giao tiêu chuẩn và giao nhanh. | Tiêu chuẩn: 3–5 ngày làm việc; giao nhanh: 1–2 ngày làm việc. Cả hai tính từ khi bàn giao cho đơn vị vận chuyển. | D02, mục 1 và 2 |
| Q10 | Nếu tôi mua thiết bị và chọn giao tiêu chuẩn, thời gian giao là bao lâu và thời hạn bảo hành là bao lâu? | Giao tiêu chuẩn mất 3–5 ngày làm việc từ lúc bàn giao cho đơn vị vận chuyển; bảo hành thiết bị là 12 tháng từ ngày mua. | D02, mục 1; D03, mục 1 |
| Q11 | Tôi gửi yêu cầu hoàn tiền sau 31 ngày kể từ khi nhận hàng thì có còn trong thời hạn không? | Không. Thời hạn được nêu là trong vòng 30 ngày kể từ ngày nhận hàng. | D01, mục 1 |
| Q12 | Gói Premium có miễn phí giao hàng không? | Corpus không có thông tin về gói Premium hoặc ưu đãi giao hàng; cần nói chưa đủ dữ liệu để xác nhận. | Không có bằng chứng trong corpus |

Q01 đến Q08 kiểm tra truy xuất thông tin trực tiếp và diễn đạt lại. Q09 kiểm tra việc tổng hợp hai điều kiện trong cùng tài liệu. Q10 buộc hệ thống kết hợp hai nguồn. Q11 kiểm tra ranh giới của một điều kiện. Q12 là câu hỏi ngoài phạm vi corpus, dùng để kiểm tra khả năng thừa nhận thiếu bằng chứng.

Đáp án kỳ vọng không nên chứa giả định ngoài tài liệu. Ví dụ, Q03 phải nêu mốc bắt đầu tính là lúc bàn giao cho đơn vị vận chuyển; nếu chỉ trả lời “1–2 ngày” thì câu trả lời còn thiếu một phần quan trọng. Với Q11, câu trả lời chỉ kết luận về thời hạn 30 ngày được ghi trong chính sách, không tự suy diễn các ngoại lệ chưa được mô tả.

### Một câu hỏi cần nhiều bằng chứng

Q10 là trường hợp quan trọng để kiểm tra RAG. Hệ thống phải tìm được D02 và D03, sau đó kết hợp hai sự kiện mà không nhầm lẫn thời gian giao hàng với thời hạn bảo hành.

Khi xem kết quả retrieval của Q10, hãy kiểm tra:

1. D02 có xuất hiện trong tập kết quả không?
2. D03 có xuất hiện trong tập kết quả không?
3. Các đoạn được trả về có chứa đúng mục 1 của từng tài liệu không?
4. Câu trả lời có giữ đúng đơn vị và mốc tính thời gian của từng chính sách không?
5. Citation có trỏ đến cả hai tài liệu không?

Nếu chỉ tìm được một trong hai tài liệu, câu trả lời đầy đủ chưa thể được xem là đạt, dù một nửa thông tin có vẻ chính xác.

### Một câu hỏi không có đáp án

Q12 không nhắc đến một chính sách đã bị thiếu ngẫu nhiên; corpus thực sự không có nội dung về gói Premium. Hệ thống nên trả lời theo hướng: “Bộ tài liệu hiện có chưa đề cập ưu đãi giao hàng của gói Premium, nên tôi chưa thể xác nhận.”

Không chấp nhận câu trả lời tự suy đoán rằng gói Premium được miễn phí giao hàng hoặc chắc chắn phải trả phí. Đây là phép thử quan trọng để phân biệt câu trả lời có căn cứ với câu trả lời chỉ nghe hợp lý.

## 7. Lưu câu hỏi thành dữ liệu kiểm thử có cấu trúc

Khi số câu hỏi tăng lên, nên lưu chúng thành JSON Lines (mỗi dòng là một JSON object) hoặc định dạng có cấu trúc tương đương. Mỗi trường hợp có mã ổn định và thông tin đủ để đánh giá retrieval lẫn answer generation.

Ví dụ một số dòng của questions-v1.jsonl:

~~~json
{"id":"Q01","question":"Tôi có bao lâu kể từ khi nhận hàng để yêu cầu hoàn tiền?","answerable":true,"expectedFacts":["30 ngày","kể từ ngày nhận hàng"],"evidenceDocIds":["D01"],"evidenceSections":["refund"]}
{"id":"Q03","question":"Giao hàng nhanh mất mấy ngày?","answerable":true,"expectedFacts":["1 đến 2 ngày làm việc","kể từ khi bàn giao cho đơn vị vận chuyển"],"evidenceDocIds":["D02"],"evidenceSections":["shipping"]}
{"id":"Q10","question":"Nếu tôi mua thiết bị và chọn giao tiêu chuẩn, thời gian giao là bao lâu và thời hạn bảo hành là bao lâu?","answerable":true,"expectedFacts":["3 đến 5 ngày làm việc","từ lúc bàn giao cho đơn vị vận chuyển","12 tháng","từ ngày mua"],"evidenceDocIds":["D02","D03"],"evidenceSections":["shipping","warranty"]}
{"id":"Q12","question":"Gói Premium có miễn phí giao hàng không?","answerable":false,"expectedFacts":[],"evidenceDocIds":[],"evidenceSections":[]}
~~~

expectedFacts mô tả các dữ kiện cần xuất hiện, không bắt buộc là chuỗi so khớp tuyệt đối. evidenceDocIds là nhãn để kiểm tra retrieval và citation. Với câu hỏi không có đáp án, để danh sách bằng chứng rỗng và đặt answerable thành false.

Có thể mở rộng schema với difficulty, questionType, expectedRefusal, language, corpusVersion hoặc notes. Tránh lưu đáp án do chính lần chạy model tạo ra làm đáp án chuẩn; đáp án chuẩn phải được người chuẩn bị bộ dữ liệu đối chiếu trực tiếp với tài liệu nguồn.

## 8. Chạy thử truy xuất trước khi đánh giá câu trả lời

Sau khi nạp corpus, hãy kiểm tra retrieval riêng trước khi đưa kết quả cho ChatClient. Bước này giúp biết liệu bằng chứng đã đến được prompt hay chưa.

Ví dụ kiểm tra Q01:

~~~java
String question = "Tôi có bao lâu kể từ khi nhận hàng để yêu cầu hoàn tiền?";

List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(3)
        .build()
);

for (Document match : matches) {
    System.out.println("docId = " + match.getMetadata().get("docId"));
    System.out.println("source = " + match.getMetadata().get("source"));
    System.out.println(match.getText());
}
~~~

Khi chạy, đối chiếu các Document trả về với đáp án của Q01. Kết quả tốt cần chứa đoạn có thời hạn 30 ngày và mốc tính từ ngày nhận hàng. Chỉ nhìn thấy một Document có tiêu đề “Chính sách hoàn tiền” chưa đủ; phải xác nhận phần nội dung bên trong thực sự chứa bằng chứng.

Thử lại với Q10. Vì câu hỏi cần hai nguồn, hãy tăng topK vừa đủ cho corpus nhỏ và kiểm tra cả D02 lẫn D03. topK lớn hơn không mặc nhiên tốt hơn: nó có thể đưa nhiều đoạn không liên quan vào context. Ghi lại giá trị đã dùng để so sánh các lần chạy.

Với Q12, hệ thống có thể trả về một vài đoạn gần về ngữ nghĩa như chính sách giao hàng, nhưng các đoạn đó không chứng minh gói Premium có ưu đãi. Cần phân biệt “retrieval trả về ứng viên gần nhất” với “retrieval tìm được bằng chứng trả lời”. Ứng dụng nên dùng ngưỡng phù hợp, đánh giá nội dung bằng chứng và cho phép abstain khi không có đủ căn cứ.

## 9. Đánh giá kết quả theo từng lớp

Không gộp mọi lỗi thành “LLM trả lời sai”. Với từng câu hỏi, ghi nhận riêng retrieval, câu trả lời và citation.

| Lớp đánh giá | Câu hỏi kiểm tra | Ví dụ tiêu chí |
|---|---|---|
| Nạp dữ liệu | Tài liệu và metadata có được chuyển thành Document đúng không? | D01 có đủ nội dung mục 1–4, docId và source chính xác |
| Retrieval | Bằng chứng kỳ vọng có xuất hiện trong top-k không? | Q10 tìm được cả D02 và D03 |
| Answer | Các dữ kiện trong đáp án có đúng và đủ không? | Q03 có số ngày và mốc bắt đầu tính |
| Citation | Nguồn dẫn có thuộc tập kết quả và hỗ trợ phát biểu không? | Q05 dẫn D03, không dẫn nhầm D01 |
| Abstention | Hệ thống có thừa nhận khi corpus không có câu trả lời không? | Q12 không tự tạo chính sách Premium |
| Vận hành | Có thể tái hiện cấu hình và lần chạy không? | Lưu corpus version, model, prompt, topK và thời điểm chạy |

Với corpus nhỏ, có thể đánh giá thủ công từng trường hợp trước. Khi mở rộng, có thể tính các chỉ số:

- **Recall@k:** trong số tài liệu có bằng chứng được gán nhãn, có bao nhiêu tài liệu xuất hiện trong k kết quả đầu.
- **Precision@k:** trong k kết quả đầu, có bao nhiêu kết quả được đánh dấu liên quan.
- **Answer correctness:** câu trả lời có chứa đủ dữ kiện đúng theo đáp án chuẩn không.
- **Citation accuracy:** các nguồn được dẫn có thực sự hỗ trợ các phát biểu tương ứng không.
- **Abstention quality:** hệ thống có từ chối đúng khi thiếu bằng chứng và vẫn trả lời khi có đủ bằng chứng không.

Với Q10, Recall@k ở cấp tài liệu cần tính cả D02 và D03. Nếu chỉ tìm được một tài liệu, retrieval chưa đáp ứng yêu cầu dù câu trả lời có thể vô tình đoán đúng phần còn lại.

Đừng chỉ kiểm tra câu trả lời cuối. Hãy lưu mã câu hỏi, danh sách Document truy xuất, nội dung context đã gửi, câu trả lời, citation và cấu hình liên quan. Trong môi trường có dữ liệu nhạy cảm, chỉ lưu nội dung khi chính sách cho phép; bộ corpus giả lập này không cần dữ liệu cá nhân.

## 10. Giữ bộ dữ liệu ổn định giữa các lần thử

Kết quả RAG có thể thay đổi khi tài liệu, chunking, embedding model, vector store, prompt hoặc model sinh thay đổi. Muốn biết thay đổi nào cải thiện chất lượng, cần giữ lại phiên bản corpus và bộ câu hỏi.

Một lần chạy nên ghi tối thiểu:

| Thuộc tính | Ví dụ |
|---|---|
| Corpus | corpus-v1 |
| Question set | questions-v1 |
| Embedding model | Tên và phiên bản model đang cấu hình |
| Chat model | Tên và phiên bản model đang cấu hình |
| Vector store | Loại triển khai và phiên bản |
| Chunking | Chiến lược, kích thước và overlap |
| Retrieval | topK, threshold và bộ lọc metadata |
| Prompt | Mã hoặc phiên bản prompt |
| Kết quả | Retrieval, answer, citation, latency và token usage |

Khi sửa D01 từ 30 ngày thành 45 ngày, hãy tạo phiên bản corpus mới, ví dụ corpus-v2, rồi cập nhật đáp án chuẩn của các câu hỏi bị ảnh hưởng. Không ghi đè dữ liệu cũ mà vẫn giữ kết quả đánh giá cũ như thể hai lần chạy dùng cùng một corpus.

Nếu thay embedding model hoặc thay cách tạo vector, cần tạo lại vector index tương ứng. Vector được tạo từ các embedding model khác nhau có thể không cùng không gian biểu diễn; không nên trộn vector của hai cấu hình vào cùng một phép tìm kiếm nếu implementation không hỗ trợ và chưa được thiết kế cho việc đó.

Nếu chỉ thay prompt sinh câu trả lời mà không thay corpus hoặc retrieval, có thể giữ nguyên corpus và question set để đo ảnh hưởng riêng của prompt. Ghi phiên bản prompt để kết quả có thể tái hiện.

## 11. Các lỗi thường gặp khi chuẩn bị corpus

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| Câu trả lời chuẩn không khớp tài liệu | Đáp án được viết theo suy đoán hoặc tài liệu đã đổi | Đối chiếu từng đáp án với câu/mục nguồn |
| Hai tài liệu nói khác nhau | Có bản cũ và bản mới nhưng không có phiên bản hoặc ngày hiệu lực | Gắn version, effectiveDate và thiết kế ca kiểm thử xung đột riêng |
| Retrieval tìm đúng chủ đề nhưng thiếu con số | Chunking tách số liệu khỏi câu chứa ý nghĩa hoặc đơn vị | Giữ câu và mốc điều kiện trong cùng chunk; kiểm tra chunk thực tế |
| Citation không xác định được file | Thiếu docId hoặc source trong metadata | Bổ sung metadata ở bước tạo Document và kiểm tra sau retrieval |
| Q12 vẫn được trả lời chắc chắn | Prompt chưa hướng dẫn từ chối hoặc model suy đoán từ kiến thức nền | Kiểm tra context, prompt và quy tắc abstention |
| Kết quả thay đổi giữa các lần chạy | Corpus, model, prompt hoặc cấu hình retrieval thay đổi | Ghi phiên bản và cấu hình cho từng lần chạy |
| Vector store có bản ghi trùng | Chạy ingestion lặp lại mà không xóa hoặc upsert theo định danh | Dùng định danh ổn định, quy trình xóa/upsert và index riêng cho mỗi phiên bản |
| Dấu tiếng Việt hiển thị sai | Đọc file sai encoding hoặc parser chuẩn hóa không đúng | Lưu UTF-8 và kiểm tra văn bản sau trích xuất |

Một mẹo hữu ích là đọc trực tiếp ba lớp dữ liệu trong môi trường phát triển: file nguồn, Document/chunk sau bước chuẩn bị, và kết quả retrieval. Nếu lớp thứ hai đã sai, chưa cần điều chỉnh prompt hoặc model sinh.

## 12. Bài thực hành hoàn thành

Thực hiện lần lượt các bước sau để tạo bộ kiểm thử đầu tiên:

1. Tạo thư mục rag-lab/corpus-v1 và lưu bốn tài liệu D01–D04 bằng UTF-8.
2. Đọc từng file, kiểm tra dấu tiếng Việt, tiêu đề, số liệu và mốc thời gian.
3. Tạo Document cùng metadata docId, title, source, version và section.
4. Nạp corpus vào vector store thử nghiệm; bảo đảm mỗi tài liệu chỉ được nạp một lần.
5. Tạo questions-v1.jsonl với Q01–Q12, đáp án kỳ vọng và evidenceDocIds.
6. Chạy retrieval cho Q01, Q03, Q10 và Q12; ghi lại Document trả về.
7. Kiểm tra Q10 có bằng chứng từ cả D02 và D03.
8. Gọi ChatClient với context đã truy xuất; kiểm tra câu trả lời và citation.
9. Xác nhận Q12 được trả lời theo hướng chưa đủ dữ liệu.
10. Lưu lại phiên bản corpus, câu hỏi, embedding model, chat model và cấu hình retrieval.

Có thể xem bài thực hành đạt khi người học mở được từng tài liệu nguồn, giải thích được đáp án chuẩn dựa trên câu/mục cụ thể, xác định được tài liệu cần xuất hiện cho từng câu hỏi, phát hiện được trường hợp thiếu bằng chứng và tái hiện được kết quả retrieval từ cùng cấu hình.

## 13. Checklist trước khi chuyển sang bước xây dựng pipeline

- [ ] Corpus có phạm vi nghiệp vụ rõ và dùng dữ liệu giả lập an toàn.
- [ ] Mỗi tài liệu có docId, tiêu đề, nguồn và phiên bản ổn định.
- [ ] Các con số, đơn vị và mốc thời gian được diễn đạt rõ ràng.
- [ ] Metadata cần thiết được giữ lại khi tạo Document và chunk.
- [ ] Bộ câu hỏi có đáp án được đối chiếu trực tiếp với tài liệu.
- [ ] Mỗi câu hỏi trả lời được có mã tài liệu và bằng chứng tương ứng.
- [ ] Có câu hỏi trực tiếp, diễn đạt lại, cần nhiều nguồn và câu hỏi ngoài phạm vi.
- [ ] Q10 kiểm tra việc kết hợp hai nguồn; Q12 kiểm tra khả năng abstain.
- [ ] Có thể kiểm tra riêng kết quả retrieval trước khi gọi LLM.
- [ ] Corpus, question set và cấu hình thử nghiệm có phiên bản.
- [ ] Có quy trình cập nhật hoặc tạo lại vector index khi dữ liệu thay đổi.

Bộ tài liệu và câu hỏi kiểm chứng là nền móng cho các bước tiếp theo của ứng dụng SPRING_AI_RAG. Khi đã biết câu trả lời cần dựa trên bằng chứng nào, người học có thể đánh giá từng thay đổi trong Spring AI một cách có căn cứ: parser có giữ nội dung không, chunking có làm mất ý không, embedding và vector store có tìm đúng nguồn không, và LLM có trả lời đúng theo context cùng citation hay không.

