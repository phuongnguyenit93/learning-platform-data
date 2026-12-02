# Truy xuất lặp khi bằng chứng ban đầu chưa đủ

Trong Retrieval-Augmented Generation (RAG), một lượt truy xuất ban đầu có thể tìm được tài liệu liên quan nhưng vẫn chưa đủ để trả lời trọn vẹn câu hỏi. Người dùng có thể hỏi nhiều điều kiện trong cùng một câu, cần nối thông tin từ nhiều tài liệu hoặc hỏi về một ngoại lệ chỉ xuất hiện trong một nguồn chuyên biệt. Nếu hệ thống dừng ngay sau top K đầu tiên, câu trả lời có thể thiếu một mắt xích quan trọng. Nếu cứ tìm kiếm thêm một cách tùy tiện, hệ thống lại dễ tăng chi phí và thu thập nhiều nội dung nhiễu.

**Truy xuất lặp (iterative retrieval)** là cách tổ chức pipeline trong đó hệ thống đánh giá tập bằng chứng hiện có, xác định phần thông tin còn thiếu, tạo truy vấn bổ sung có mục tiêu, rồi truy xuất thêm cho đến khi đạt điều kiện dừng. Mỗi vòng phải đóng góp bằng chứng mới cho câu hỏi đang xử lý.

Trong module **SPRING_AI_RAG**, mẫu này giúp xử lý câu hỏi nhiều phần và tình huống cần bằng chứng từ nhiều nguồn. Nó kết hợp retrieval, query transformation, đánh giá độ đầy đủ, hợp nhất kết quả và kiểm soát ngân sách. Mục tiêu là tạo một tập bằng chứng đủ để trả lời có căn cứ, đồng thời biết dừng hoặc hỏi làm rõ khi kho tri thức không cung cấp được thông tin cần thiết.

## 1. Vì sao một lượt retrieval có thể chưa đủ?

Một truy vấn đơn thường tối ưu cho việc tìm các đoạn gần với cách diễn đạt của câu hỏi. Tuy nhiên, một câu hỏi nghiệp vụ có thể yêu cầu nhiều loại thông tin khác nhau.

Ví dụ:

~~~text
Nếu khách hàng yêu cầu hoàn tiền sau 30 ngày kể từ khi mua hàng,
trường hợp nào được chấp nhận, ai có quyền phê duyệt và thời gian
xử lý tối đa là bao lâu?
~~~

Truy vấn ban đầu có thể tìm thấy trang hướng dẫn hoàn tiền, trong đó mô tả các bước gửi yêu cầu và kiểm tra đơn hàng. Nhưng tài liệu đó có thể không chứa:

- Ngoại lệ cho trường hợp sản phẩm lỗi.
- Cấp có thẩm quyền phê duyệt yêu cầu quá hạn.
- Thời gian xử lý của bộ phận kế toán.

Nếu mô hình chỉ dựa vào đoạn đầu tiên, nó có thể tự suy diễn các chi tiết còn thiếu hoặc bỏ qua một phần câu hỏi. Truy xuất lặp giúp hệ thống nhận ra rằng đã tìm được quy trình chung nhưng chưa có bằng chứng cho ngoại lệ, vai trò phê duyệt và SLA.

Một lượt retrieval cũng có thể chưa đủ khi:

- Câu hỏi có nhiều mệnh đề cần bằng chứng riêng.
- Thông tin được phân tán trong chính sách, phụ lục, FAQ và quy trình.
- Câu trả lời phụ thuộc vào kết quả của một bước tìm kiếm trước.
- Câu hỏi tiếp nối cần bổ sung chủ thể hoặc điều kiện từ hội thoại.
- Tài liệu dùng thuật ngữ khác với câu hỏi và truy vấn đầu chưa tìm được alias phù hợp.
- Nguồn đầu tiên chỉ nêu quy tắc chung, còn ngoại lệ nằm trong tài liệu chuyên biệt.

## 2. Truy xuất lặp hoạt động như thế nào?

Một vòng lặp retrieval có thể mô tả bằng sáu bước:

1. Truy xuất lần đầu từ câu hỏi hoặc truy vấn đã contextualize.
2. Đánh giá bằng chứng đã thu được so với những thông tin cần trả lời.
3. Xác định các khoảng trống cụ thể, chẳng hạn thiếu điều kiện, vai trò hoặc mốc thời gian.
4. Tạo truy vấn bổ sung tập trung vào từng khoảng trống.
5. Truy xuất thêm, hợp nhất và xếp hạng lại bằng chứng.
6. Đánh giá lại độ đầy đủ và quyết định tiếp tục, dừng hoặc yêu cầu làm rõ.

~~~text
Câu hỏi
   |
   v
Lập yêu cầu bằng chứng
   |
   v
Retrieval lần đầu
   |
   v
Đánh giá độ đầy đủ
   |
   +---- Đủ bằng chứng? ---- Có ----> Generation + kiểm chứng
   |
  Không
   |
   v
Xác định khoảng trống
   |
   v
Tạo truy vấn bổ sung
   |
   v
Retrieval có mục tiêu
   |
   v
Hợp nhất / dedup / rerank
   |
   +---- Đủ, còn thiếu hay mâu thuẫn?
             |
             +---- Đủ ------> Generation + kiểm chứng
             |
             +---- Còn thiếu, còn ngân sách --> Lặp
             |
             +---- Hết ngân sách / không thể tìm --> Abstain hoặc hỏi rõ
~~~

Điểm quan trọng là vòng tiếp theo phải xuất phát từ một khoảng trống đã được nhận diện. Không nên lặp lại cùng một truy vấn chỉ vì kết quả đầu tiên chưa làm mô hình hài lòng.

## 3. Phân biệt iterative retrieval với các kỹ thuật gần nhau

Một số kỹ thuật có thể xuất hiện trong cùng pipeline nhưng giải quyết các vấn đề khác nhau.

| Kỹ thuật | Mục tiêu chính | Điểm khác với truy xuất lặp |
|---|---|---|
| Query rewriting | Viết lại một truy vấn để phù hợp với retriever | Có thể chỉ diễn ra một lần, không nhất thiết đánh giá bằng chứng sau tìm kiếm |
| Query expansion | Sinh các biến thể để tăng độ bao phủ | Thường tạo nhiều truy vấn từ câu hỏi ban đầu; iterative retrieval tạo truy vấn mới dựa trên khoảng trống quan sát được |
| Query decomposition | Chia câu hỏi phức tạp thành các câu hỏi con | Tạo cấu trúc các phần cần tìm; truy xuất lặp dùng kết quả từng phần để quyết định bước tiếp theo |
| Multi-hop retrieval | Tìm bằng chứng qua nhiều bước có phụ thuộc | Có thể là một dạng iterative retrieval khi mỗi bước phụ thuộc kết quả trước |
| Reranking | Sắp xếp lại các ứng viên đã có | Không tự tìm thêm tài liệu ngoài candidate pool |
| Self-reflection | Đánh giá hoặc phản biện câu trả lời của mô hình | Chỉ trở thành retrieval loop khi phản hồi tạo ra truy vấn mới và tìm thêm bằng chứng |

Ví dụ, query decomposition có thể chia câu hỏi về hoàn tiền thành ba câu hỏi con: điều kiện quá hạn, cấp phê duyệt và thời gian xử lý. Nếu ba câu hỏi con được truy xuất song song ngay từ đầu, đó là multi-query retrieval. Nếu hệ thống tìm quy trình trước, phát hiện chưa có cấp phê duyệt rồi mới tạo truy vấn tiếp theo, đó là truy xuất lặp có điều kiện.

Hai cách có thể kết hợp. Với câu hỏi có nhiều phần độc lập, nên tìm song song các phần đã biết. Với câu hỏi có quan hệ phụ thuộc, kết quả của vòng trước có thể xác định truy vấn kế tiếp.

## 4. Xác định câu hỏi cần những bằng chứng nào

Trước khi truy xuất, hệ thống cần hiểu điều gì phải được chứng minh để trả lời. Một câu hỏi dài không nhất thiết cần nhiều vòng; một câu hỏi ngắn cũng có thể cần nhiều nguồn.

Có thể tạo một danh sách yêu cầu bằng chứng (evidence requirements) từ câu hỏi:

| Mã | Yêu cầu cần trả lời | Loại bằng chứng |
|---|---|---|
| R1 | Trường hợp nào được hoàn tiền sau 30 ngày? | Điều kiện và ngoại lệ |
| R2 | Ai có quyền phê duyệt? | Vai trò và thẩm quyền |
| R3 | Thời gian xử lý tối đa? | SLA hoặc thời hạn |
| R4 | Quy tắc áp dụng cho loại đơn hàng nào? | Phạm vi và đối tượng |

Mỗi yêu cầu nên có trạng thái riêng: chưa tìm thấy, có bằng chứng một phần, được hỗ trợ, bị mâu thuẫn hoặc không thể xác minh. Điều này giúp hệ thống không nhầm việc tìm được một tài liệu liên quan với việc đã trả lời đủ mọi phần.

Với câu hỏi đơn giản, danh sách có thể chỉ có một yêu cầu. Với câu hỏi nhiều bước, các yêu cầu có thể có quan hệ phụ thuộc. Ví dụ, muốn tìm người phê duyệt cho trường hợp quá hạn, hệ thống cần xác định loại yêu cầu và mức giá trị trước.

## 5. Đánh giá độ đầy đủ của bằng chứng

Không nên kết luận bằng chứng đủ chỉ vì retriever trả về top K hoặc điểm similarity cao. Cần đánh giá xem nội dung thu được có hỗ trợ từng yêu cầu cụ thể không.

Một mô hình đánh giá có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| SUPPORTED | Có đoạn nguồn đủ hỗ trợ yêu cầu |
| PARTIAL | Có thông tin liên quan nhưng thiếu điều kiện, phạm vi hoặc chi tiết |
| MISSING | Chưa tìm được bằng chứng phù hợp |
| CONFLICTED | Có các nguồn hợp lệ đưa ra nội dung khác nhau |
| UNVERIFIABLE | Không thể đánh giá do lỗi nguồn, parser hoặc truy cập |

Ví dụ, tài liệu mô tả “khách hàng gửi yêu cầu hoàn tiền qua cổng hỗ trợ” chỉ hỗ trợ quy trình gửi yêu cầu. Nó chưa trả lời điều kiện chấp nhận sau 30 ngày, người có quyền phê duyệt hay SLA.

Có thể đánh giá độ đầy đủ bằng nhiều lớp:

- Kiểm tra xem từng yêu cầu đã có evidence reference chưa.
- Kiểm tra nội dung evidence có thực sự kéo theo câu trả lời dự kiến không.
- Kiểm tra metadata về phiên bản, hiệu lực và thẩm quyền.
- Kiểm tra có điều kiện hoặc ngoại lệ ở đoạn lân cận không.
- Kiểm tra có nguồn khác mâu thuẫn không.

LLM có thể hỗ trợ phân loại SUPPORTED, PARTIAL hoặc MISSING, nhưng kết quả của nó cũng cần được kiểm soát. Với trường có cấu trúc như số tiền, ngày tháng, mã và trạng thái phê duyệt, nên bổ sung kiểm tra xác định.

## 6. Xác định khoảng trống trước khi tạo truy vấn mới

Sau khi đánh giá, hệ thống cần tạo một mô tả ngắn cho từng khoảng trống. Mô tả này phải cụ thể hơn câu “cần thêm thông tin”.

Ví dụ:

~~~text
Đã có:
- Quy trình gửi yêu cầu hoàn tiền.
- Bộ phận kiểm tra đơn hàng.

Còn thiếu:
- Điều kiện ngoại lệ khi yêu cầu được gửi sau 30 ngày.
- Vai trò có quyền phê duyệt ngoại lệ.
- SLA xử lý sau khi phê duyệt.
~~~

Mỗi khoảng trống nên chỉ rõ:

- Thông tin nào đang thiếu.
- Chủ thể hoặc loại đối tượng liên quan.
- Điều kiện đã biết từ câu hỏi hoặc evidence.
- Phạm vi tài liệu cần tìm.
- Những nội dung đã được xác nhận để không tìm lại vô ích.

Không nên đưa các kết luận chưa được kiểm chứng vào mô tả khoảng trống như sự thật. Nếu tài liệu đầu tiên chỉ nói bộ phận hỗ trợ kiểm tra đơn hàng, không được mặc định bộ phận đó có quyền phê duyệt.

## 7. Tạo truy vấn bổ sung có mục tiêu

Truy vấn vòng sau cần tìm đúng phần còn thiếu, giữ các ràng buộc của câu hỏi và tận dụng thuật ngữ trong nguồn đã biết.

Ví dụ:

| Khoảng trống | Truy vấn bổ sung |
|---|---|
| Ngoại lệ sau 30 ngày | “Điều kiện ngoại lệ hoàn tiền khi khách hàng gửi yêu cầu sau 30 ngày mua hàng là gì?” |
| Cấp phê duyệt | “Vai trò nào có thẩm quyền phê duyệt yêu cầu hoàn tiền quá hạn?” |
| SLA | “Thời hạn tối đa xử lý yêu cầu hoàn tiền sau khi được phê duyệt là bao lâu?” |

Truy vấn bổ sung nên:

- Nhắm vào một yêu cầu chưa được hỗ trợ.
- Giữ nguyên đối tượng, thời gian, đơn vị và điều kiện liên quan.
- Dùng alias hoặc thuật ngữ chính thức phát hiện trong tài liệu.
- Tránh mở rộng sang chủ đề chung không giúp lấp khoảng trống.
- Không giả định câu trả lời mà hệ thống đang tìm.
- Có thể kèm ID hoặc loại tài liệu đã xác định nếu bộ lọc cho phép.

Nếu truy vấn ban đầu là “hoàn tiền sau 30 ngày”, truy vấn mới không nên bỏ mốc 30 ngày rồi tìm “chính sách hoàn tiền” nói chung. Việc bỏ điều kiện có thể thu được nhiều tài liệu không trả lời đúng trường hợp.

## 8. Ví dụ một chuỗi truy xuất lặp

Giả sử người dùng hỏi:

~~~text
Khách hàng có thể hoàn tiền cho đơn hàng sau 30 ngày trong trường hợp
nào, ai phê duyệt và mất tối đa bao lâu?
~~~

**Vòng 1 — truy xuất ban đầu**

Truy vấn:

~~~text
Chính sách hoàn tiền cho đơn hàng sau 30 ngày
~~~

Kết quả tìm được tài liệu hướng dẫn chung. Tài liệu nêu khách hàng gửi yêu cầu, bộ phận hỗ trợ xác minh đơn hàng và chuyển yêu cầu cho bộ phận liên quan. Đánh giá:

- Quy trình chung: SUPPORTED.
- Điều kiện ngoại lệ sau 30 ngày: MISSING.
- Cấp phê duyệt: PARTIAL.
- Thời gian xử lý tối đa: MISSING.

**Vòng 2 — tìm ngoại lệ và thẩm quyền**

Hệ thống tạo hai truy vấn tập trung:

~~~text
Điều kiện chấp nhận hoàn tiền sau 30 ngày kể từ ngày mua hàng.
Cấp có thẩm quyền phê duyệt ngoại lệ hoàn tiền quá thời hạn.
~~~

Kết quả tìm được một phụ lục chính sách nêu trường hợp sản phẩm lỗi và vai trò quản lý vận hành có quyền phê duyệt. Đánh giá:

- Điều kiện ngoại lệ: SUPPORTED.
- Cấp phê duyệt: SUPPORTED.
- Thời gian xử lý tối đa: MISSING.

**Vòng 3 — tìm SLA**

Truy vấn:

~~~text
SLA tối đa xử lý hoàn tiền sau khi yêu cầu ngoại lệ được phê duyệt.
~~~

Kết quả tìm được quy trình kế toán với thời hạn xử lý. Hệ thống kiểm tra tài liệu có đúng phiên bản và phạm vi quy định không.

**Kết thúc**

Nếu cả ba yêu cầu đều có evidence hợp lệ và không mâu thuẫn, hệ thống có thể dựng context và tạo câu trả lời. Nếu SLA không xuất hiện trong kho sau khi hết ngân sách hoặc đã tìm đúng nguồn có thẩm quyền, câu trả lời cần nêu rõ phần chưa tìm thấy căn cứ.

Ví dụ này minh họa rằng mỗi vòng truy xuất có mục tiêu khác nhau. Vòng sau được quyết định bởi trạng thái bằng chứng đã thu thập, không phải bằng việc lặp lại câu hỏi ban đầu.

## 9. Hợp nhất kết quả giữa các vòng

Nhiều vòng retrieval có thể trả về cùng một Document hoặc chunk. Nếu nối tất cả kết quả vào context, các đoạn lặp sẽ chiếm token và làm méo cảm nhận về mức độ độc lập của bằng chứng.

Quy trình hợp nhất nên:

1. Giữ ID ổn định của Document và chunk.
2. Loại bản ghi trùng theo định danh trong đúng phạm vi.
3. Nếu nội dung trùng nhưng ID khác, giữ quan hệ provenance và nguồn.
4. Lưu truy vấn/vòng nào tìm thấy từng kết quả.
5. Giữ điểm và thứ hạng retrieval ban đầu riêng với điểm rerank.
6. Hợp nhất hoặc rerank trên tập ứng viên duy nhất.
7. Chọn context theo ngân sách token và độ bao phủ yêu cầu.

Ví dụ một chunk được tìm thấy ở vòng 1 và vòng 3 không phải hai bằng chứng độc lập. Hệ thống có thể ghi nhận nó được nhiều truy vấn phát hiện, nhưng chỉ đưa nội dung một lần vào context.

Khi nhiều nguồn có nội dung giống nhau, không được xóa provenance. Một tài liệu chính thức và một bản FAQ tham khảo có thể chứa cùng câu chữ nhưng có thẩm quyền khác nhau. Citation cần trỏ đến nguồn phù hợp và người dùng được phép xem.

## 10. Xử lý bằng chứng mâu thuẫn

Truy xuất thêm có thể phát hiện nguồn mới mâu thuẫn với bằng chứng ban đầu. Đây không phải lúc nào cũng là lỗi retrieval; có thể là hai tài liệu áp dụng cho hai nhóm hoặc hai thời điểm khác nhau.

Ví dụ:

- Chính sách chung cho phép tối đa 6 ngày làm việc từ xa mỗi tháng.
- Phụ lục của nhóm trực vận hành quy định tối đa 4 ngày.
- Tài liệu cũ ghi giới hạn 8 ngày nhưng đã hết hiệu lực.

Trước khi kết luận mâu thuẫn, kiểm tra:

- Phiên bản và ngày hiệu lực.
- Đối tượng hoặc đơn vị áp dụng.
- Phạm vi địa lý và tenant.
- Trạng thái phê duyệt.
- Nguồn ban hành và mức thẩm quyền.
- Quan hệ giữa chính sách chung và phụ lục cụ thể.

Nếu một quy tắc cụ thể thay thế quy tắc chung theo chính sách đã xác định, hệ thống có thể chọn nguồn áp dụng. Nếu chưa biết người dùng thuộc nhóm nào hoặc không có quy tắc ưu tiên, cần hỏi làm rõ hoặc trình bày cả hai phạm vi. Không nên để điểm similarity cao hơn tự quyết định nguồn nào đúng.

## 11. Multi-hop retrieval và chuỗi phụ thuộc

Một số câu hỏi cần tìm thông tin qua nhiều bước. Kết quả của bước trước cung cấp thực thể hoặc điều kiện để tìm bước tiếp theo.

Ví dụ:

~~~text
Câu hỏi:
Ai phê duyệt yêu cầu truy cập hệ thống sản xuất của nhà thầu
và người phê duyệt phải hoàn thành khóa đào tạo nào?
~~~

Có thể cần:

1. Tìm quy trình cấp quyền cho nhà thầu.
2. Xác định vai trò phê duyệt theo loại quyền sản xuất.
3. Dùng vai trò hoặc nhóm người phê duyệt đó để tìm yêu cầu đào tạo.
4. Kiểm tra đào tạo có hiệu lực với đúng nhóm vai trò và thời điểm không.

Đây là chuỗi multi-hop. Nếu bước 1 chưa xác định loại quyền, bước 2 có thể tìm sai vai trò. Nếu bước 2 không có bằng chứng, không nên tiếp tục giả định một vai trò để tìm đào tạo.

Cần biểu diễn phụ thuộc giữa các câu hỏi con:

~~~text
Q1: Loại quyền và phạm vi yêu cầu là gì?
 |
 v
Q2: Ai có thẩm quyền phê duyệt loại quyền đó?
 |
 v
Q3: Vai trò phê duyệt cần hoàn thành đào tạo nào?
~~~

Các câu hỏi độc lập có thể truy xuất song song. Các câu hỏi phụ thuộc cần chờ kết quả trước và xác minh đầu vào trước khi tiếp tục.

## 12. Khi nào nên truy xuất song song?

Không phải mọi vòng đều phải chạy tuần tự. Nếu câu hỏi có nhiều phần độc lập, có thể tạo các truy vấn con ngay sau bước lập kế hoạch và chạy song song.

Ví dụ câu hỏi về chính sách hoàn tiền có ba phần độc lập:

- Điều kiện hoàn tiền.
- Cấp phê duyệt.
- Thời hạn xử lý.

Nếu không có quan hệ phụ thuộc giữa chúng, có thể gửi ba truy vấn cùng lúc để giảm latency. Sau đó hợp nhất và đánh giá coverage.

Nên dùng tuần tự khi:

- Truy vấn tiếp theo phụ thuộc vào thực thể vừa tìm được.
- Cần biết phiên bản hoặc phạm vi trước khi tìm ngoại lệ.
- Kết quả trước giúp thu hẹp thuật ngữ hoặc nguồn.
- Cần tránh tạo truy vấn dựa trên một giả định chưa xác minh.

Nên dùng song song khi:

- Các câu hỏi con đã rõ và độc lập.
- Mọi truy vấn có thể dùng cùng security context và filter.
- Backend đủ khả năng chịu concurrency.
- Ngân sách request và latency cho phép.

Có thể kết hợp: chạy song song các nhánh độc lập trong một vòng, rồi tiếp tục tuần tự cho các bước phụ thuộc.

## 13. Điều kiện dừng của retrieval loop

Một vòng lặp cần có điều kiện dừng rõ ràng. Nếu không, hệ thống có thể tiếp tục tạo truy vấn dù không còn cơ hội tìm được bằng chứng mới.

Các điều kiện dừng thường dùng:

- Mọi yêu cầu bằng chứng quan trọng đã đạt SUPPORTED.
- Các khoảng trống còn lại đã được xác định là không có tài liệu phù hợp sau khi tìm đúng nguồn.
- Truy vấn mới không tạo thêm evidence duy nhất hoặc không cải thiện coverage.
- Tỷ lệ kết quả trùng lặp tăng cao.
- Hết số vòng tối đa.
- Hết ngân sách token, request, thời gian hoặc chi phí.
- Phát hiện mâu thuẫn cần người dùng cung cấp thêm điều kiện.
- Không thể thực hiện retrieval an toàn do lỗi ACL hoặc nguồn.

Một chính sách dừng có thể kết hợp điều kiện chất lượng và giới hạn kỹ thuật. Ví dụ, dừng khi mọi claim bắt buộc đã có evidence được xác minh; hoặc dừng sau tối đa ba vòng, dù vẫn còn một claim phụ chưa tìm thấy. Khi đó, câu trả lời phải nêu rõ claim phụ chưa có căn cứ.

Không nên dùng một ngưỡng similarity duy nhất làm tiêu chí “đủ bằng chứng”. Điểm similarity phụ thuộc embedding model và corpus, không chứng minh rằng các điều kiện quan trọng đã được hỗ trợ.

## 14. Ngăn lặp truy vấn và vòng lặp vô ích

Một retrieval loop có thể bị mắc kẹt nếu mỗi vòng sinh ra câu hỏi gần giống vòng trước. Ví dụ, hệ thống tìm không thấy SLA, rồi lần lượt tạo “thời gian xử lý hoàn tiền”, “thời hạn hoàn tiền”, “bao lâu để hoàn tiền” mà tất cả đều truy xuất cùng tập tài liệu.

Để hạn chế:

- Lưu truy vấn đã chạy cùng fingerprint hoặc dạng chuẩn hóa.
- So sánh truy vấn mới với các truy vấn trước trong cùng request.
- Ghi lại kết quả rỗng và nguồn đã kiểm tra.
- Tránh truy vấn lại cùng tài liệu nếu không có điều kiện mới.
- Yêu cầu gap planner chỉ ra thông tin mới nào khiến truy vấn tiếp theo khác đi.
- Dừng nếu truy vấn mới không làm tăng số evidence liên quan hoặc coverage.

Có thể dùng similarity giữa truy vấn để phát hiện gần trùng, nhưng không nên loại truy vấn chỉ vì câu chữ giống nhau nếu phạm vi khác. Ví dụ “SLA cho hoàn tiền tiêu chuẩn” và “SLA cho hoàn tiền ngoại lệ” có thể gần nhau về từ vựng nhưng khác loại yêu cầu.

## 15. Thiết kế bộ điều phối trong Spring AI

Spring AI cung cấp các thành phần cho chat, embedding, vector store và retrieval-augmented generation. Với retrieval lặp, ứng dụng thường cần một lớp điều phối ở cấp use case để quản lý trạng thái qua nhiều lần tìm kiếm.

Một RetrievalAugmentationAdvisor phù hợp với luồng RAG tiêu chuẩn. Tuy nhiên, khi cần đánh giá bằng chứng rồi tạo truy vấn mới dựa trên kết quả trước, ứng dụng cần kiểm soát vòng lặp ở tầng orchestration. Có thể gọi VectorStore hoặc retriever nhiều lần thông qua adapter, sau đó đưa tập evidence cuối vào bước generation.

Nên tách các trách nhiệm:

- EvidenceRetriever: tìm Document theo query và security filter.
- EvidenceEvaluator: đánh giá mức hỗ trợ cho từng yêu cầu.
- GapQueryPlanner: tạo truy vấn bổ sung từ khoảng trống.
- EvidenceMerger: dedup và giữ provenance.
- EvidenceRanker: xếp hạng lại ứng viên nếu cần.
- RetrievalBudget: quản lý số vòng, request, token và deadline.
- AnswerGenerator: tạo câu trả lời khi bằng chứng đạt điều kiện.

Các interface dưới đây là contract do ứng dụng định nghĩa, không phải API chuẩn bắt buộc của Spring AI.

~~~java
public record EvidenceRequirement(
    String id,
    String description,
    String status
) {}

public record RetrievalGap(
    String requirementId,
    String missingInformation,
    String targetedQuery
) {}

public record EvidenceAssessment(
    List<EvidenceRequirement> requirements,
    List<RetrievalGap> gaps,
    boolean sufficient
) {}

public record RetrievalState(
    String originalQuestion,
    List<EvidenceRequirement> requirements,
    List<Document> evidence,
    Set<String> executedQueryKeys,
    int iteration
) {}
~~~

Một trạng thái tường minh giúp hệ thống biết đã tìm gì, còn thiếu gì và đã dùng bao nhiêu ngân sách. Không nên dựa vào một đoạn văn tự do trong prompt để lưu toàn bộ trạng thái điều phối.

## 16. Mã giả cho vòng lặp truy xuất lặp

Ví dụ dưới đây minh họa cách tổ chức logic trong một service. Các interface EvidenceRetriever, EvidenceEvaluator, GapQueryPlanner và EvidenceMerger do ứng dụng triển khai bằng các thành phần Spring AI và adapter của vector store.

~~~java
public RetrievalState retrieveUntilSufficient(
        String question,
        RetrievalBudget budget,
        SecurityContext securityContext) {

    List<EvidenceRequirement> requirements =
        requirementPlanner.plan(question);

    RetrievalState state = RetrievalState.initial(
        question, requirements
    );

    while (budget.canContinue(state.iteration())) {
        List<Document> initialOrAdditional =
            state.iteration() == 0
                ? evidenceRetriever.search(
                    question, securityContext, budget
                  )
                : List.of();

        state = state.withEvidence(
            evidenceMerger.merge(
                state.evidence(), initialOrAdditional
            )
        );

        EvidenceAssessment assessment =
            evidenceEvaluator.evaluate(
                question,
                state.requirements(),
                state.evidence()
            );

        state = state.withAssessment(assessment);

        if (assessment.sufficient()) {
            return state;
        }

        List<RetrievalGap> gaps =
            gapQueryPlanner.plan(
                question,
                assessment,
                state.executedQueryKeys()
            );

        if (gaps.isEmpty()) {
            return state;
        }

        List<Document> additional = new ArrayList<>();

        for (RetrievalGap gap : gaps) {
            if (!budget.canIssueAnotherQuery()) {
                break;
            }

            String key = normalizeQueryKey(gap.targetedQuery());
            if (!state.executedQueryKeys().add(key)) {
                continue;
            }

            additional.addAll(
                evidenceRetriever.search(
                    gap.targetedQuery(),
                    securityContext,
                    budget
                )
            );
        }

        state = state.withEvidence(
            evidenceMerger.merge(state.evidence(), additional)
        ).nextIteration();
    }

    return state;
}
~~~

Đây là mã giả về orchestration, không phải một đoạn có thể biên dịch nguyên trạng. Các phương thức initial, withEvidence, withAssessment, nextIteration, normalizeQueryKey và canContinue là helper do ứng dụng định nghĩa. Trong code thực tế, cần xử lý lỗi provider, timeout, concurrency, kết quả rỗng và trạng thái UNVERIFIABLE.

Điều quan trọng trong ví dụ:

- Câu hỏi gốc được giữ suốt vòng đời request.
- Mọi lượt retrieval dùng cùng security context đã xác thực.
- Truy vấn đã chạy được ghi nhận để ngăn lặp.
- Evidence được hợp nhất thay vì thay thế bằng kết quả vòng mới.
- Vòng lặp dừng khi đủ bằng chứng hoặc hết ngân sách.

## 17. Kết nối retriever với VectorStore

Một adapter có thể chuyển truy vấn bổ sung thành yêu cầu tìm kiếm trong vector store. Tên phương thức và cách tạo SearchRequest có thể khác theo phiên bản Spring AI và vector store provider, vì vậy nên giữ phần khác biệt trong adapter.

Ví dụ ở mức khái niệm:

~~~java
public interface EvidenceRetriever {
    List<Document> search(
        String query,
        SecurityContext securityContext,
        RetrievalBudget budget
    );
}
~~~

Phần triển khai có thể dùng VectorStore hoặc VectorStoreDocumentRetriever để lấy Document. Với mỗi lần tìm kiếm, cần:

- Áp dụng tenant và ACL filter do server tạo.
- Giới hạn top K.
- Đặt timeout theo deadline còn lại.
- Ghi nhận query ID và vòng retrieval.
- Giữ metadata nguồn và phiên bản.
- Không trả kết quả ngoài quyền vào evaluator hoặc gap planner.

Không để gap planner sinh metadata filter tùy ý. Mô hình có thể đề xuất cụm từ tìm kiếm, nhưng tenant, collection, namespace và điều kiện ACL phải do ứng dụng quyết định từ security context.

## 18. Giới hạn context và chọn bằng chứng cuối

Truy xuất lặp có thể thu thập nhiều bằng chứng hơn khả năng chứa của context window. Vì vậy, sau khi hợp nhất, hệ thống vẫn cần chọn các đoạn phù hợp nhất.

Có thể thực hiện:

1. Loại bản ghi ngoài phạm vi và trùng lặp.
2. Ưu tiên tài liệu có thẩm quyền và còn hiệu lực.
3. Rerank theo câu hỏi và các yêu cầu bằng chứng.
4. Giữ đủ nguồn cho từng claim quan trọng.
5. Giới hạn tổng token context.
6. Giữ provenance và citation cho từng đoạn được chọn.

Không nên chỉ lấy top N toàn cục nếu điều đó khiến một yêu cầu bằng chứng bị mất hết nguồn. Ví dụ, nếu có ba yêu cầu: ngoại lệ, phê duyệt và SLA, context selector nên kiểm tra mỗi nhóm đã có đoạn hỗ trợ trước khi phân bổ token còn lại cho tài liệu bổ sung.

Nếu không thể đưa tất cả bằng chứng vào context, cần ưu tiên theo mức quan trọng của câu hỏi và độ tin cậy nguồn. Những phần bị loại khỏi context không được xem là đã hỗ trợ câu trả lời cuối.

## 19. Bảo vệ ACL trên mọi vòng retrieval

Mỗi vòng là một lần truy cập dữ liệu mới. Việc vòng đầu đã được lọc quyền không có nghĩa vòng sau có thể dùng truy vấn tự do.

Các nguyên tắc:

- Xác thực principal và tenant ở đầu request.
- Dùng security context bất biến trong toàn bộ vòng lặp.
- Tạo filter bắt buộc ở phía server cho từng truy vấn.
- Không nhận tenant hoặc role từ LLM-generated query.
- Không dùng kết quả của một vòng để mở rộng quyền ở vòng tiếp theo.
- Kiểm tra quyền trước khi gửi Document tới reranker, evaluator hoặc generation model.
- Phân vùng cache theo tenant, principal và policy version.
- Kiểm tra lại quyền khi tạo citation hoặc đọc nguồn.

Ví dụ, gap planner phát hiện cần tìm “phụ lục dành cho nhóm HR”. Điều này chỉ là nội dung truy vấn. Nó không cấp quyền truy cập tài liệu HR. Retriever vẫn phải áp dụng ACL của người dùng hiện tại.

Nếu ACL thay đổi giữa các vòng, hệ thống cần chính sách nhất quán: có thể dùng snapshot quyền trong request hoặc kiểm tra lại theo policy hiện hành ở từng lần đọc. Không được để một kết quả đã truy xuất trước đó tiếp tục được sử dụng nếu quyền đã bị thu hồi và chính sách yêu cầu kiểm tra lại.

## 20. Kiểm soát chi phí, latency và ngân sách

Mỗi vòng bổ sung có thể tạo thêm chi phí embedding, vector search, reranking và đánh giá bằng LLM. Vì vậy, retrieval loop cần ngân sách tường minh.

Các giới hạn nên có:

- Số vòng tối đa.
- Số truy vấn tối đa trong mỗi vòng.
- Tổng số lần gọi retriever.
- Top K mỗi truy vấn.
- Tổng số Document duy nhất.
- Tổng token dành cho evaluator và context.
- Deadline của toàn request.
- Ngân sách chi phí hoặc quota provider.
- Concurrency và retry tối đa.

Ví dụ cấu hình minh họa:

| Tham số | Giá trị thử nghiệm | Mục đích |
|---|---:|---|
| Số vòng tối đa | 3 | Ngăn lặp vô hạn |
| Truy vấn bổ sung mỗi vòng | 2 | Giới hạn fan-out |
| Top K mỗi truy vấn | 5 | Kiểm soát candidate pool |
| Tổng ứng viên duy nhất | 30 | Giới hạn merge/rerank |
| Deadline retrieval | 4 giây | Giữ ngân sách latency |
| Context budget | Theo model và ứng dụng | Tránh vượt context window |

Các con số chỉ là ví dụ để bắt đầu thử nghiệm, không phải mặc định của Spring AI. Cần đo trên corpus, vector store, model và lưu lượng thực tế.

Có thể giảm chi phí bằng cách dùng rule-based sufficiency check trước khi gọi LLM evaluator, chạy song song các truy vấn độc lập, loại trùng trước rerank và chỉ mở rộng khi khoảng trống ảnh hưởng đến câu trả lời. Cache chỉ an toàn khi query, evidence version, tenant, ACL và model version phù hợp.

## 21. Xử lý lỗi, timeout và fallback

Một vòng retrieval có thể thất bại do vector store lỗi, provider hết quota, evaluator timeout hoặc nguồn không đọc được. Không nên coi mọi lỗi là “không có bằng chứng”.

Cần phân biệt:

| Tình huống | Trạng thái phù hợp | Hành động |
|---|---|---|
| Search thành công nhưng không có kết quả | MISSING | Có thể thử query khác nếu còn lý do và ngân sách |
| Search timeout | UNVERIFIABLE | Retry có giới hạn hoặc dừng theo deadline |
| ACL từ chối | Access denied | Dừng nhánh truy cập và không thử truy vấn rộng để vượt quyền |
| Evaluator lỗi | UNVERIFIABLE | Dùng kiểm tra xác định nếu đủ, nếu không thì dừng |
| Nguồn mâu thuẫn | CONFLICTED | Kiểm tra version, authority và phạm vi |
| Hết ngân sách | Incomplete | Trả lời phần đã hỗ trợ và nêu rõ phần còn thiếu |
| Gap planner tạo truy vấn lặp | No progress | Dừng vòng lặp |

Fallback có thể giữ bằng chứng đã được truy xuất và kiểm tra thành công. Nhưng nếu đánh giá độ đầy đủ bị lỗi, không được tự tuyên bố tập bằng chứng là đầy đủ. Câu trả lời cần giới hạn theo những phần đã xác minh hoặc yêu cầu người dùng thử lại.

## 22. Generation chỉ sau khi đủ bằng chứng

Khi retrieval loop dừng, hệ thống cần đưa trạng thái evidence vào bước generation. Không nên chỉ gửi danh sách Document và kỳ vọng mô hình tự biết phần nào chưa được tìm thấy.

Một context có thể bao gồm:

- Câu hỏi gốc.
- Các yêu cầu bằng chứng và trạng thái của chúng.
- Các đoạn nguồn được phép sử dụng.
- Citation ID và metadata phiên bản cần thiết.
- Những khoảng trống còn lại hoặc nguồn mâu thuẫn.
- Hướng dẫn không suy diễn phần chưa có căn cứ.

Ví dụ chỉ dẫn:

~~~text
Trả lời theo câu hỏi gốc và các đoạn bằng chứng được cung cấp.
Mỗi phát biểu về chính sách phải có nguồn hỗ trợ.
Không tự điền thông tin cho yêu cầu có trạng thái MISSING.
Nếu nguồn mâu thuẫn, nêu rõ phạm vi và phiên bản.
Nếu một phần chưa có bằng chứng, nói rõ giới hạn đó.
Không biến kết quả truy vấn hoặc lịch sử hội thoại thành bằng chứng.
~~~

Sau generation, nên kiểm tra claim và citation theo từng phát biểu. Việc retrieval loop đánh giá đủ evidence không bảo đảm mô hình sẽ diễn đạt đúng; answer validation vẫn là bước độc lập cần thiết.

## 23. Đánh giá hiệu quả của iterative retrieval

Cần đánh giá cả độ đầy đủ bằng chứng và chi phí của các vòng bổ sung. Nếu chỉ đo số Document tìm được, hệ thống có thể trông hiệu quả dù phần lớn kết quả mới không giúp trả lời.

Tập đánh giá nên có:

- Câu hỏi một phần và nhiều phần.
- Câu hỏi cần nhiều nguồn.
- Câu hỏi nhiều bước có phụ thuộc.
- Câu hỏi có ngoại lệ hoặc điều kiện.
- Câu hỏi thiếu thông tin hoặc không có câu trả lời trong kho.
- Câu hỏi có nguồn cũ và mới mâu thuẫn.
- Câu hỏi có kết quả retrieval ban đầu tốt nhưng thiếu một claim quan trọng.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Evidence requirement coverage | Tỷ lệ yêu cầu bằng chứng được hỗ trợ |
| Claim support coverage | Tỷ lệ claim cuối có evidence hợp lệ |
| Recall@K | Khả năng tìm thấy bằng chứng liên quan |
| Precision@K | Tỷ lệ kết quả retrieval thực sự liên quan |
| Marginal evidence gain | Số bằng chứng liên quan mới mỗi vòng |
| Duplicate rate | Tỷ lệ ứng viên trùng giữa các vòng |
| Unsupported answer rate | Tỷ lệ câu trả lời có claim không được hỗ trợ |
| Clarification / abstention rate | Tần suất cần hỏi thêm hoặc không trả lời |
| Iteration count | Số vòng trung bình cho một request |
| Latency and cost | Thời gian và chi phí trên mỗi câu hỏi |

So sánh ít nhất hai cấu hình: retrieval một lượt và retrieval lặp có điều kiện. Giữ nguyên corpus, chunking, embedding, ACL, reranker và model generation khi có thể. Đánh giá trên cùng tập câu hỏi và relevance judgments.

Cần kiểm tra marginal gain: mỗi vòng bổ sung có tìm được bằng chứng mới có ích không? Nếu vòng 2 và 3 chủ yếu tạo kết quả trùng, chi phí tăng nhưng coverage không đổi, cần điều chỉnh gap planner hoặc điều kiện dừng.

## 24. Quan sát retrieval loop trong production

Để điều tra một câu trả lời, cần biết mỗi vòng đã tìm gì và vì sao hệ thống tiếp tục hoặc dừng.

Các thông tin nên ghi nhận:

- Request ID và conversation ID đã được bảo vệ.
- Số vòng và số truy vấn mỗi vòng.
- Truy vấn gốc và query key ở dạng được phép log.
- Mã yêu cầu bằng chứng và trạng thái trước/sau mỗi vòng.
- Số ứng viên thô, số Document duy nhất và tỷ lệ trùng.
- ID nguồn, phiên bản và trạng thái hiệu lực trong phạm vi được phép.
- Số truy vấn bị bỏ qua do trùng hoặc hết ngân sách.
- Thời gian retriever, evaluator, merger và reranker.
- Token, số request, retry và chi phí ước tính từ provider.
- Lý do dừng: đủ bằng chứng, không tiến triển, mâu thuẫn, hết ngân sách hoặc lỗi.
- Kết quả generation và answer validation ở dạng metadata.

Không ghi toàn bộ nội dung nhạy cảm hoặc prompt chứa dữ liệu người dùng vào log mặc định. Dùng ID, hash, trạng thái và mã lỗi; nếu cần lưu payload để audit, phải áp dụng chính sách truy cập và thời gian lưu phù hợp.

## 25. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Lặp lại truy vấn gốc ở mọi vòng | Kết quả gần như không đổi | Tạo query từ khoảng trống cụ thể |
| Để LLM tự quyết định lặp vô hạn | Tăng chi phí và latency | Đặt max iteration, deadline và request budget |
| Coi top K có điểm cao là đủ | Bỏ sót claim hoặc điều kiện | Đánh giá theo evidence requirements |
| Tạo truy vấn quá rộng | Thu nhiều nhiễu và drift | Giữ chủ thể, điều kiện và phạm vi |
| Thay toàn bộ evidence bằng kết quả vòng mới | Mất bằng chứng tốt ở vòng trước | Hợp nhất tăng dần và dedup |
| Không giữ provenance | Citation sai hoặc không audit được | Giữ nguồn và thứ hạng từng vòng |
| Gộp nguồn khác phiên bản | Dùng nhầm chính sách | Kiểm tra version và effective date |
| Để truy vấn do model sinh quyết định ACL | Có nguy cơ vượt ranh giới dữ liệu | Filter quyền do server áp dụng mọi vòng |
| Tiếp tục khi evaluator lỗi | Nhầm lỗi kỹ thuật với thiếu bằng chứng | Phân biệt UNVERIFIABLE và MISSING |
| Không đo marginal gain | Tiếp tục tìm dù không thêm giá trị | Theo dõi evidence mới mỗi vòng |
| Generation không biết gap còn lại | Mô hình tự điền phần thiếu | Truyền trạng thái coverage vào prompt |
| Không kiểm chứng câu trả lời cuối | Claim sai vẫn có thể được hiển thị | Validation theo claim và citation |

## 26. Quy trình triển khai

Khi đưa iterative retrieval vào ứng dụng Spring AI RAG, có thể thực hiện theo thứ tự:

1. Chọn nhóm câu hỏi thực sự cần nhiều nguồn hoặc nhiều bước.
2. Xác định evidence requirements và mức quan trọng của từng yêu cầu.
3. Thiết lập retrieval baseline một lượt.
4. Tạo evaluator trả về trạng thái theo từng requirement.
5. Tạo gap planner chỉ sinh truy vấn cho phần thiếu hoặc cần xác minh.
6. Tạo retriever adapter áp dụng ACL và budget ở mỗi lần gọi.
7. Hợp nhất kết quả theo ID, giữ provenance và version.
8. Thêm reranking và context selection khi cần.
9. Đặt max iteration, timeout, request/token budget và no-progress stop.
10. Xử lý trạng thái missing, conflicted và unverifiable.
11. Chỉ generation khi có đủ bằng chứng hoặc đã xác định rõ giới hạn.
12. Kiểm chứng claim và citation sau generation.
13. Đo coverage, marginal gain, latency, cost và tỷ lệ abstain.

Nên bắt đầu với một vòng bổ sung có điều kiện. Sau khi có dữ liệu đánh giá, mới mở rộng sang nhiều vòng hoặc multi-hop orchestration phức tạp hơn.

## 27. Checklist trước khi phát hành

- Câu hỏi được phân rã thành các yêu cầu bằng chứng có thể kiểm tra.
- Mỗi yêu cầu có trạng thái coverage riêng.
- Vòng đầu sử dụng câu hỏi gốc hoặc truy vấn đã contextualize đúng.
- Mỗi vòng tiếp theo được tạo từ một khoảng trống cụ thể.
- Truy vấn mới giữ nguyên chủ thể, điều kiện, thời gian và phạm vi.
- Các truy vấn độc lập được chạy song song khi phù hợp; truy vấn phụ thuộc chạy tuần tự.
- Kết quả các vòng được hợp nhất và dedup, không ghi đè evidence cũ.
- Provenance, version, authority và citation được giữ.
- ACL và tenant filter được áp dụng ở mọi lần retrieval.
- Query history ngăn lặp truy vấn không tiến triển.
- Có giới hạn số vòng, top K, concurrency, token, timeout và chi phí.
- Phân biệt MISSING, CONFLICTED và UNVERIFIABLE.
- Có điều kiện dừng theo coverage và marginal gain.
- Generation nhận trạng thái các yêu cầu chưa được hỗ trợ.
- Claim và citation được kiểm tra sau generation.
- Đánh giá trên tập câu hỏi một lượt, nhiều phần, multi-hop và không có đáp án.
- Theo dõi iteration count, evidence gain, duplicate rate, latency và cost.

Truy xuất lặp giúp RAG tiếp tục tìm kiếm khi bằng chứng ban đầu chưa đáp ứng đầy đủ câu hỏi. Trong Spring AI, ứng dụng có thể tổ chức mẫu này bằng một lớp orchestration quản lý nhiều lần gọi retriever, đánh giá coverage, lập truy vấn bổ sung và hợp nhất Document. Khi mỗi vòng có mục tiêu rõ, ACL được giữ nhất quán, ngân sách và điều kiện dừng được kiểm soát, hệ thống có thể thu thập đủ bằng chứng cho câu hỏi phức tạp mà vẫn biết khi nào cần dừng, hỏi làm rõ hoặc thừa nhận kho tri thức chưa có câu trả lời.
