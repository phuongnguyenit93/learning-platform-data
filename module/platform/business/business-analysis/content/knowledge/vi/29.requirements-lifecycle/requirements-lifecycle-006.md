# Phân định quyền phê duyệt và ghi lại căn cứ chốt từng phiên bản yêu cầu

Một câu “đã đồng ý” có thể nói về nhiều việc: nội dung được hiểu đúng, một hạng mục nên được ưu tiên, kết quả thử phù hợp hay có thể áp dụng ra vận hành. Nếu không chỉ rõ người có quyền, đối tượng, phiên bản và phạm vi, nhóm dễ biến một nhận xét thành một phê duyệt mà người phát biểu chưa từng đưa ra.

Trong Business Analysis, BA giúp các bên biết quyết định nào cần được đưa ra, ai có thể xác nhận theo cơ chế tổ chức, thông tin nào cần có và kết quả được ghi ở đâu. Việc này giúp tiếp tục công việc với căn cứ rõ, đồng thời giữ được lý do vì sao một phiên bản đã được chọn hoặc chưa thể chốt. Nó không làm BA trở thành người có quyền phê duyệt mọi nội dung.

Bài dùng tình huống duyệt phiếu giả lập. Các mã phiên bản, vai trò được nhắc trong trao đổi, bản ghi và phản hồi bổ sung đều phục vụ học tập. Bài không chỉ định một cơ cấu phê duyệt yêu cầu thật, không cấp quyền triển khai hay tác nghiệp, và không tự thêm SLA, danh sách chứng từ hoặc chính sách ủy quyền.

## 1. Phê duyệt là một quyết định có đối tượng và phạm vi

Trước khi hỏi “ai ký?”, cần hỏi “đang cần quyết định điều gì?”.

| Loại quyết định/xác nhận | Câu hỏi | Không tự thay thế được |
|---|---|---|
| Xác minh dữ kiện | Số tiền, trạng thái hoặc nguồn dữ liệu nào đáng tin cho phạm vi này? | Quyền đổi quy tắc hoặc duyệt giao dịch |
| Xác nhận nghĩa nghiệp vụ | Cách diễn đạt có đúng quy tắc đã xác nhận không? | Chấp thuận mọi phần của một tập yêu cầu |
| Phê duyệt phiên bản/tập yêu cầu | Có chấp thuận chính nội dung xác định cho bước và phạm vi này không? | Bằng chứng bản thực hiện đã đúng |
| Quyết định ưu tiên | Việc nào nên nhận năng lực trước theo mục tiêu sản phẩm? | Quyền đổi thẩm quyền nghiệp vụ |
| Xác nhận kết quả kiểm chứng | Kết quả nào phù hợp trong ca, bản và môi trường đã quan sát? | Phê duyệt mọi đầu vào hoặc mọi phiên bản |
| Cho phép áp dụng | Có thể tạo tác động trong phạm vi vận hành nào, với điều kiện gì? | Phê duyệt từng giao dịch hoặc quyền sửa tác động |
| Tác nghiệp nghiệp vụ | Ai được duyệt một phiếu hoặc khắc phục công việc theo quy tắc? | Quyền phê duyệt toàn bộ yêu cầu sản phẩm |

Một người có thể giữ nhiều quyền nếu được tổ chức giao, nhưng mỗi quyền cần căn cứ tương ứng. Không suy từ quyền ở một hàng sang mọi hàng khác.

IIBA mô tả việc lập cách quản trị phân tích nghiệp vụ là làm rõ người ra quyết định, cách thay đổi, ưu tiên, phê duyệt và thông tin cần cho quyết định. Điều đó giúp các quyết định yêu cầu và thiết kế nhất quán với cách tổ chức đã chọn. [IIBA — Plan Business Analysis Governance](https://production.iiba.org/contentassets/51221b54f83a40998de06e45763e2f77/task-card-plan-business-analysis-governance.pdf)

Bài sử dụng ý tưởng làm rõ quyền và thông tin, không áp đặt một hội đồng, bộ chữ ký hay quy trình nhiều cấp cho mọi sáng kiến. Cơ chế có thể gọn hoặc chi tiết tùy phạm vi đã được xác nhận.

### Được xem xét khác với được phê duyệt

Một chuyên gia có thể kiểm tra nội dung và nêu không thấy sai trong phần họ hiểu. Đó là thông tin có giá trị. Nó chưa tự chứng minh họ được quyền chấp thuận cả tập hoặc chấp nhận rủi ro của phần khác.

Tương tự, việc nhiều người dự họp không phản đối chưa tự là một quyết định hợp lệ. Cần biết cơ chế ghi nhận, người có quyền và nội dung họ thật sự đã được yêu cầu quyết định.

Không cần phủ nhận các hình thức trao đổi gọn như công cụ, biên bản hoặc phản hồi có định danh. Cần chúng trả lời được cùng những câu hỏi về quyền, đối tượng, quyết định và điều kiện.

## 2. Giữ quy tắc duyệt phiếu tách khỏi quyền phê duyệt yêu cầu

Các quy tắc đã được cung cấp:

| Mã học tập | Quy tắc đã xác nhận |
|---|---|
| RQ-01 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| RQ-02 | Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| RQ-03 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| RQ-04 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mức mục tiêu, SLA, danh sách chứng từ, quyền ủy quyền hoặc cơ cấu phê duyệt yêu cầu.

Trưởng bộ phận và giám đốc được nêu ở đây là cấp duyệt **phiếu** theo số tiền, không tự là người phê duyệt phiên bản đặc tả, mô hình DMN hoặc hợp đồng API.

Đúng 20 triệu thuộc giám đốc khi tiền hợp lệ và đủ chứng từ. Nếu một người đề nghị trưởng bộ phận duyệt cho tiện, đó chưa phải thay đổi đã được xác nhận. Không dùng biểu quyết hoặc một chức danh khác để đổi đáp án của RQ-04.

Nếu tiền không nguyên dương, cần dừng ở RQ-01 trước. Nếu tiền hợp lệ nhưng thiếu chứng từ, phải trả lại trước khi chọn cấp; chọn rồi xóa không đáp ứng RQ-02.

### Điều chưa biết không được tự thành chính sách

Chứng từ chưa xác minh được khác với đã xác nhận thiếu. Nguồn, cách biểu diễn và quy tắc xử lý trạng thái chưa biết chưa được đề cung cấp.

BA có thể lập câu hỏi, tìm nguồn và mô tả ảnh hưởng. Không tự phê duyệt một nhánh mặc định cho trạng thái đó. PO có thể cân nhắc ưu tiên làm rõ; không vì vậy có quyền xác nhận trạng thái chứng từ của mọi phiếu.

Nếu tổ chức có một người kiêm nhiệm cả quyền sản phẩm và nghiệp vụ, phải ghi phạm vi được giao. Trong bài không có căn cứ cho sự kiêm nhiệm này.

## 3. Phân định quyền bằng quyết định cụ thể

Một bảng chỉ có “BA, PO, Dev, Business” thường quá chung. Cần tách việc chuẩn bị, tham gia, đưa quyết định và thực hiện sau quyết định.

| Thành phần cần làm rõ | Câu hỏi |
|---|---|
| Đối tượng | Một mục yêu cầu, tập phiên bản, định nghĩa dữ liệu hay phạm vi áp dụng? |
| Loại quyết định | Xác nhận đúng nghĩa, phê duyệt nội dung, ưu tiên, chấp thuận thử hay áp dụng? |
| Phạm vi quyền | Quyền bao phủ phần nào, giới hạn theo kênh/nhóm/loại thay đổi nào? |
| Căn cứ quyền | Nguồn nào xác nhận người/vai trò được quyết định? |
| Người thực hiện chuẩn bị | Ai tổng hợp dữ liệu, mô hình, thay đổi và lựa chọn? |
| Nguồn chuyên môn | Ai có thể xác minh dữ kiện hoặc nghĩa chuyên biệt? |
| Cơ chế khi khác ý | Cần thêm bằng chứng, làm rõ quy tắc hay chuyển quyết định đến vai trò nào? |
| Ghi nhận | Quyết định được giữ ở đâu, gắn với phiên bản nào? |
| Điều kiện tiếp theo | Ai thực hiện và bằng chứng nào cần có trước bước phụ thuộc? |

Không bịa một nguồn phân quyền. Nếu chưa được cung cấp, ghi “chưa xác nhận quyền” cùng ảnh hưởng, không điền chức danh có vẻ gần nhất.

### Mẫu bản đồ quyền cần hoàn thiện trong dự án

| Câu hỏi quyết định | Người/vai trò có quyền | Nguồn căn cứ | Người cung cấp đầu vào | Trạng thái cần lưu |
|---|---|---|---|---|
| Phiên bản RQ-01–RQ-04 diễn đạt đúng và được chọn làm căn cứ nào? | Cần xác nhận theo cơ chế tổ chức | Chưa được cung cấp trong bài | Nguồn nghiệp vụ, BA và nhóm liên quan | Phạm vi, tập phiên bản, kết quả quyết định |
| Hợp đồng trạng thái chứng từ có ý nghĩa gì? | Cần xác nhận | Cần nguồn dữ liệu/quy tắc tương ứng | Chủ nguồn, người dùng và nhóm tích hợp | Điều đã biết, câu hỏi còn mở |
| Thứ tự công việc sản phẩm thế nào? | Theo cách tổ chức sản phẩm đã được xác nhận | Không suy từ người đang viết tài liệu | Giá trị, rủi ro, phụ thuộc, khả thi | Lựa chọn và điều kiện |
| Có thể áp dụng bản thực hiện ở đâu? | Cần quyền áp dụng thực tế | Chưa được cung cấp | Bằng chứng, vận hành, phạm vi | Điều kiện và môi trường |
| Có thể sửa công việc đã giao sai không? | Cần quyền tác nghiệp | Không suy từ quyền sửa mã/mô hình | Dữ kiện và tác động liên quan | Hành động, căn cứ và đối soát |

Bảng cố ý không điền một tên thật. Nó là công cụ để hỏi đúng câu hỏi, chưa phải phân công đã có hiệu lực.

### BA và người viết không tự trở thành người phê duyệt

Người soạn thường hiểu tài liệu sâu, nên có thể chuẩn bị phân tích và phát hiện mâu thuẫn. Cần phân biệt năng lực đó với quyền chấp thuận.

Người thực hiện có thể nêu khả thi và kết quả thử. Nhà cung cấp có thể xác nhận chức năng họ cung cấp theo phạm vi. Không bên nào tự có quyền thay quy tắc của tổ chức chỉ vì họ tạo giải pháp.

Một người có quyền quyết định cũng cần thông tin đủ cho quyết định. Chức danh không thay bằng chứng nội dung nhất quán hoặc dữ liệu đúng.


## 4. Làm rõ ủy quyền và vắng mặt mà không suy đoán

Nếu cơ chế tổ chức có ủy quyền, cần xác minh:

- Ai giao quyền và căn cứ của việc giao.
- Quyết định, đối tượng và phạm vi nào được bao phủ.
- Giới hạn hoặc điều kiện áp dụng.
- Thời gian hoặc tình huống còn hiệu lực nếu có quy định.
- Cách ghi quyết định được đưa ra dưới quyền đó.
- Cách xử lý phần ngoài phạm vi.

Bài không khẳng định tổ chức có ủy quyền hoặc đặt một thời hạn cho nó. Đây là thông tin cần kiểm tra khi tình huống thực tế có viện dẫn.

“Đang phụ trách thay”, “được nhờ xem hộ” và “có quyền phê duyệt” không tự cùng nghĩa. Có thể một người được nhờ kiểm tra chuyên môn nhưng chưa được giao quyền quyết định.

Nếu người có quyền vắng mặt, không coi im lặng là chấp thuận. Cần dùng cơ chế đã được tổ chức xác nhận hoặc giữ phần quyết định đang chờ. Có thể tiếp tục công việc độc lập đã có căn cứ, như so sánh nội dung, tạo ví dụ hoặc đối soát dữ kiện; không tự làm bước phụ thuộc quyền còn thiếu.

### Không tự tạo yêu cầu nhiều người ký

Nhiều chuyên môn có thể cần tham gia, nhưng chưa chắc mọi người phải ký mọi phiên bản. Cần biết ai cung cấp ý kiến, ai quyết định nội dung nào và những quyết định nào cần kết hợp.

Một bản đồ quyền tốt có thể giảm chờ do xin nhầm người. Nó không phải lý do tăng thêm một lớp phê duyệt cho mọi thay đổi.

Nếu có yêu cầu tránh một người vừa đề nghị vừa tự xác nhận trong một phạm vi, phải ghi nguồn và cách áp dụng thực tế. Bài không tự biến nguyên tắc đó thành một chính sách kiểm soát bắt buộc của doanh nghiệp.

## 5. Chuẩn bị căn cứ trước khi yêu cầu chốt phiên bản

Phê duyệt yêu cầu và thiết kế giúp các bên thống nhất nội dung để tiếp tục hoạt động sau đó. IIBA đặt việc này trong cách quản trị, phạm vi giải pháp và những căn cứ liên quan; việc chấp thuận nội dung không tự chứng minh giải pháp đã được thực hiện. [IIBA — Approve Requirements and Designs](https://www.iiba.org/contentassets/49f563f67a294abbaae89384bf9e2db5/task-card-approve-req-and-designs.pdf)

Một gói quyết định gọn có thể gồm:

| Phần | Nội dung cần rõ |
|---|---|
| Câu hỏi quyết định | Đang xin xác nhận đúng nghĩa, chấp thuận tập yêu cầu hay một việc khác? |
| Đối tượng cố định | Mã mục/tập và phiên bản, cách dựng lại đúng nội dung |
| Thay đổi | Nội dung trước/sau, lý do, nguồn và loại thay đổi |
| Căn cứ nghiệp vụ | Quy tắc, dữ kiện, giả định và phần chưa được xác nhận |
| Phạm vi ảnh hưởng | Mô hình, dữ liệu, story, ca, tích hợp, vận hành và công việc mở |
| Lựa chọn | Chấp thuận, yêu cầu sửa, hoãn để lấy bằng chứng hoặc lựa chọn phù hợp khác |
| Bằng chứng hiện có | Điều đã được quan sát, bản và môi trường, giới hạn |
| Điều kiện còn lại | Việc nào phải có trước bước tiếp, ảnh hưởng nếu chưa giải quyết |
| Quyền quyết định | Nguồn xác nhận phạm vi quyền, không chỉ một chức danh |
| Kết quả cần ghi | Quyết định, lý do, điều kiện, người/vai trò và thời điểm |

Không cần mọi phần thành một tài liệu riêng. Cần người quyết định tìm và hiểu được căn cứ mà không tự đoán phiên bản hoặc ý nghĩa của “OK”.

### Nhìn thay đổi bằng nghĩa, không chỉ số dòng

Ví dụ nháp:

| Trước | Sau đề nghị | Câu hỏi khi chốt |
|---|---|---|
| Tiền phải nguyên dương | Tiền phải lớn hơn 0 | Đã làm mất điều kiện nguyên và thứ tự; không phải chỉ rút gọn câu |
| Trưởng bộ phận dưới 20 triệu | Trưởng bộ phận đến 20 triệu | Dấu bằng đổi kết quả tại ngưỡng, trái căn cứ đang có |
| Thiếu chứng từ trả trước chọn cấp | Chọn cấp rồi trả nếu thiếu | Đổi nghĩa vụ thứ tự, không được gọi là chi tiết kỹ thuật |
| Giữ cấp giao lần đầu | Giữ cấp hiện tại | Làm đổi nghĩa đo sai cấp |
| Mốc bắt đầu chưa xác minh | Thời gian chờ bằng 0 | Biến thiếu bằng chứng thành một kết quả đã biết |

Các nội dung sau trong bảng chưa được cung cấp như thay đổi hợp lệ. Cần sửa về đúng căn cứ hoặc ghi đề xuất ngoài phạm vi đã xác nhận, không đưa vào một phiên bản được gọi là “chốt” bằng lời đồng ý chung.

### Mô hình và ví dụ giúp làm rõ quyết định

Đối với RQ-01–RQ-04, người xem cần thấy thứ tự, hai phía và điểm bằng ngưỡng. Có thể dùng lưu đồ ngắn, bảng và các ca:

```text
Tiền -1 hoặc 0 -> dừng vì tiền.
Tiền dương có phần lẻ -> dừng vì không nguyên.
Tiền hợp lệ, thiếu chứng từ -> trả lại trước chọn cấp.
19.999.999, đủ chứng từ -> trưởng bộ phận.
20.000.000, đủ chứng từ -> giám đốc.
20.000.001, đủ chứng từ -> giám đốc.
```

Đây là kỳ vọng theo quy tắc đã cho, không phải kết quả engine đã thực thi. Trong dữ liệu JSON, số phần lẻ dùng dấu chấm và không có dấu phân cách hàng nghìn trong giá trị số.

Có thể chuẩn bị ca để hỗ trợ kiểm tra tính rõ và nhất quán của yêu cầu trước khi có bản chạy. Cần phân biệt việc đó với kết luận đã kiểm thử giải pháp.

### Điều kiện chưa đóng phải được nhìn thấy

Nếu chưa biết nguồn chứng từ hoặc quyền tra cứu, không tự đánh cả tập đầy đủ. Có thể lựa chọn phạm vi giới hạn theo một quyết định có căn cứ, nhưng phải nói rõ phần được chốt và phần chưa được áp dụng.

Một điều kiện liên quan độ đúng hoặc quyền không tự được đẩy sang tương lai chỉ vì người quyết định muốn tiếp tục. Cần biết bước nào thật sự được phép tiếp tục và điều kiện nào vẫn chặn bước khác.

## 6. Ghi căn cứ chốt cho đúng phiên bản

Một bản ghi quyết định có thể dùng mẫu:

```text
DecisionId:
Loại quyết định:
Đối tượng và phiên bản/tập phiên bản:
Phạm vi và mục đích:
Nguồn xác nhận quyền:
Người/vai trò đưa quyết định:
Thời điểm và kênh ghi nhận:

Căn cứ đã xem:
  nhu cầu/quy tắc;
  thay đổi trước/sau;
  phân tích ảnh hưởng;
  mô hình/ca/bằng chứng cùng phiên bản;
  phần còn chưa biết.

Quyết định:
Lý do:
Điều kiện, phần loại trừ và bước bị chặn:
Ý kiến khác biệt còn giữ:
Hành động, trách nhiệm và bằng chứng cần tiếp:
Mốc/điều kiện áp dụng nếu đã được xác nhận:
Quan hệ với quyết định trước:
Cách tìm lại nội dung và bằng chứng:
```

Các trường không có dữ kiện phải được ghi đúng là chưa có hoặc không áp dụng có lý do, không điền suy đoán. Nếu chưa xác nhận quyền hoặc đối tượng, chưa gọi một phản hồi là phê duyệt hợp lệ.

### Đối tượng cần cố định

“Phê duyệt bản mới nhất” có thể trỏ đến nội dung khác vào ngày sau. Cần mã phiên bản, định danh nội dung hoặc một tập cố định tương đương.

Một cách ghi đề xuất:

```text
Tập ứng viên SET-A:
  RQ-01@v1
  RQ-02@v2
  RQ-03@v1
  RQ-04@v1
  DATA-01@v1
  METRIC-01@v1
```

DATA-01/METRIC-01 và SET-A ở đây là ví dụ tổ chức thông tin. Sự xuất hiện trong mẫu không chứng minh chúng đã được phê duyệt.

Nếu chỉ RQ-02@v2 được chấp thuận, không suy ra cả SET-A đã được chốt. Nếu quyết định có phạm vi cả tập, bản ghi phải nhận diện đúng tập và điều kiện nhất quán giữa các mục.

### Giữ quan sát gốc và diễn giải

Một người nói “phần quy tắc tôi đọc thấy đúng” cần được ghi đúng phạm vi. Nếu sau đó được yêu cầu quyết định khác, cần một kết quả rõ cho câu hỏi đó; không sửa câu cũ thành “đồng ý triển khai”.

Có thể lưu bản gốc hoặc tham chiếu có quyền truy cập, kèm tóm tắt được đánh dấu. Không đổi nghĩa ý kiến để tạo đồng thuận.

Một chữ ký, mã xác nhận hoặc tài khoản công cụ giúp nhận diện nguồn, nhưng vẫn cần đối tượng và quyền tương ứng. Ngược lại, không phủ nhận một ghi nhận điện tử đủ căn cứ chỉ vì không có tệp ký riêng, nếu cơ chế tổ chức đã chấp nhận cách đó.

### Không ghi đè quyết định cũ

Khi quyết định mới thay một phần, giữ quan hệ “thay thế ở phạm vi nào”, lý do và căn cứ mới. Một phiên bản bị từ chối hoặc yêu cầu sửa cũng cần được giải thích nếu nó từng là căn cứ trao đổi.

Không sửa lịch sử thành toàn bộ đã được chấp thuận từ đầu. Đặc biệt, một phản hồi làm rõ đến muộn chưa tự có hiệu lực hồi tố cho mọi phiếu.

Thời điểm, danh tính, quyền truy cập và thời hạn lưu cần theo điều kiện thực tế. Bài không đặt một chính sách lưu vô hạn hay phát tán nội dung phê duyệt cho mọi người.


## 7. Từ chối suy quyền qua Product Owner, BA hoặc Developer

Một số người có thể tham gia mọi cuộc họp nhưng không vì thế có mọi quyền. Cần phân biệt:

| Người/vai trò có thể tham gia | Đóng góp thường có thể làm | Quyền chưa được tự suy |
|---|---|---|
| BA | Phân tích, mô hình hóa, chuẩn bị lựa chọn và quản lý quan hệ | Phê duyệt quy tắc/tập, duyệt phiếu hoặc cho phép áp dụng |
| Product Owner | Quyết định/đại diện giá trị và thứ tự sản phẩm theo cơ chế đã chọn | Đổi thẩm quyền phiếu, xác nhận mọi nguồn dữ liệu hoặc ký thay tổ chức |
| Nhóm thực hiện | Làm rõ, thiết kế, ước lượng, tạo và kiểm chứng bản thực hiện | Tự thay yêu cầu nghiệp vụ hoặc tác nghiệp ngoài quyền |
| Chuyên gia nghiệp vụ | Xác nhận nghĩa và cách xử lý trong phạm vi họ có thẩm quyền | Tự ưu tiên toàn sản phẩm hay duyệt triển khai nếu chưa được giao |
| Vận hành/hỗ trợ | Nêu khả năng, dữ liệu, tác động và chịu phần việc theo phân công | Tự thay quy tắc hoặc xác nhận mọi story |
| Nhà cung cấp | Cung cấp thông tin/đề xuất theo hợp đồng hoặc phạm vi được giao | Tự phê duyệt yêu cầu hoặc quyền tác nghiệp của khách hàng |

Một người có thể kiêm nhiệm các vai trò nếu tổ chức xác nhận. Khi đó ghi từng quyết định họ đang đưa dưới quyền nào. Không dùng một dòng “PO approve” để bao phủ mọi loại chấp thuận.

### Dữ kiện và quyền không cùng chiều

Một người quản lý dữ liệu có thể biết nguồn trạng thái chứng từ nhưng không có quyền thay RQ-02. Một chuyên gia nghiệp vụ có thể xác nhận cấp tại 20 triệu nhưng không có quyền sửa bộ tích hợp.

Cần tách:

- Người cung cấp dữ kiện.
- Người giải thích nghĩa.
- Người đưa quyết định.
- Người thực hiện.
- Người xác nhận kết quả sau thực hiện.

Một nhóm có thể đảm nhận nhiều hàng; không mặc định một người hoặc chức danh làm tất cả chỉ vì họ thuận tiện.

### Định nghĩa đo và nhãn phiên bản dùng trong bài tập

Để tập ứng viên có nội dung xác định, bài gán nhãn giả lập cho các căn cứ sau:

| Mục | Nội dung gốc dùng để đối chiếu |
|---|---|
| RQ-01@v1 đến RQ-04@v1 | Giữ nguyên bốn quy tắc ở phần 2 |
| DATA-01@v1 | Tiền theo đồng; giữ dữ kiện tại lần đánh giá, cấp đầu và lịch sử; phân biệt mốc chưa xác minh với chưa bắt đầu đã xác nhận |
| METRIC-01@v1 | Dùng hai định nghĩa dưới đây |
| FLOW-01@v1 | Tiền trước, chứng từ tiếp, rồi chọn cấp khi đủ điều kiện |
| CASESET-01@v1 | Kỳ vọng theo bốn quy tắc gốc, gồm đúng 20 triệu là giám đốc khi đủ điều kiện |

Các nhãn v1 chỉ nhận diện nội dung học tập, không tự chứng minh một tổ chức đã phê duyệt chúng. SET-01 cần được so với nội dung này; không dựa vào việc số v2/v3 lớn hơn.

Định nghĩa sai cấp lần đầu:

```text
Mẫu số:
  phiếu có tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã xác minh.

Tử số:
  phiếu trong mẫu số có cấp đầu khác RQ-03/RQ-04.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Giữ lỗi lần đầu dù đã sửa. Báo riêng phiếu đủ điều kiện chưa rõ cấp và vi phạm chọn cấp khi tiền sai/thiếu chứng từ. Không có mẫu số đủ điều kiện thì không báo 0% như bằng chứng không có lỗi.

Định nghĩa thời gian chờ:

```text
Khoảng chờ hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.
```

Báo riêng tuổi chờ mở đã xác nhận tại mốc chốt và nhóm nguồn bắt đầu chưa rõ. Thiếu mốc không tự là 0 hoặc chưa bắt đầu. Không lấy mốc chốt làm thời điểm đã bắt đầu.

Chờ ở người nhận sai cấp khác thời gian đến người có đúng thẩm quyền sau sửa; cần thêm mốc cho chỉ số sau. Chưa có SLA thì không kết luận tuân thủ. Phút chờ cũng không tự là giờ lao động hoặc tiền tiết kiệm.

## 8. Thực hành: kiểm tra một tập phê duyệt đang bị lẫn phạm vi

### 8.1. Tình huống giả lập

Một nhóm đề xuất tập **SET-01**:

```text
RQ-01@v1: tiền phải nguyên dương trước.
RQ-02@v2: thiếu chứng từ trả trước chọn cấp.
RQ-03@v1: dưới 20 triệu, trưởng bộ phận.
RQ-04@v2: từ 20 triệu, giám đốc.
DATA-01@v2: K2 gửi số tiền theo triệu đồng, sau đó có thể đổi.
METRIC-01@v2: dùng cấp hiện tại, mốc bắt đầu trống = 0.
FLOW-01@v2: chọn cấp trước, kiểm tra chứng từ sau.
CASESET-01@v3: ca 20 triệu, đủ chứng từ -> trưởng bộ phận.
```

Các ghi chú đi kèm:

| Ghi chú | Nội dung |
|---|---|
| AP-X | Một người nói “tôi đồng ý tập này để nhóm tiếp tục” |
| AP-Y | Một nguồn nghiệp vụ nói RQ-02@v2 làm rõ phần trả lại trước, không thay RQ-02 |
| AP-Z | Một người triển khai nói BUILD-7 chạy được ca 25 triệu, đủ chứng từ |
| AP-W | Một người dùng nói muốn thử ngay K2 để tránh chờ |
| Phân công chưa rõ | Không có thông tin ai có quyền chấp thuận tập, ai xác nhận RQ-04, ai cho phép tạo tác động thật |

AP-X/Y/Z/W là phát biểu giả lập, không tự là bản ghi phê duyệt hợp lệ. Không có thông tin để gọi người phát biểu là PO, BA, cấp duyệt hoặc đại diện được ủy quyền.

### 8.2. Nhiệm vụ

1. Phân loại từng mục trong SET-01: đã xác nhận, đề xuất, mâu thuẫn hay chưa có căn cứ.
2. Chỉ ra loại quyền còn thiếu trong phân công.
3. Tạo tập ứng viên đã sửa mà không tự gọi nó là đường cơ sở đã phê duyệt.
4. Viết câu hỏi và căn cứ cần người có quyền trả lời.
5. Nêu ca kiểm chứng bị ảnh hưởng bởi RQ-04/RQ-02, DATA-01@v2, FLOW-01@v2 và METRIC-01@v2.
6. Tính chỉ số từ bộ lịch sử học tập và giữ giới hạn.
7. Lập một bản ghi quyết định đề xuất, phân biệt “đồng ý thử”, “đồng ý nội dung” và “được phép áp dụng”.

### 8.3. Dữ liệu lịch sử để đối chiếu

Các phiếu độc lập, cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00:

| Phiếu | Tiền, đồng | Chứng từ | Cấp/hành vi thực tế lần đầu | Cấp hiện tại | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|---|
| A01 | 19.000.000 | Đủ | Trưởng bộ phận | Trưởng bộ phận | 09:00 | 09:08 |
| A02 | 20.000.000 | Đủ | Trưởng bộ phận; đã sửa sang giám đốc | Giám đốc | 09:05 | 09:25 |
| A03 | 25.000.000 | Đủ | Giám đốc | Giám đốc | 09:10 | 09:42 |
| A04 | 18.000.000 | Đủ | Trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | Chưa bắt đầu |
| A05 | 19.000.000 | Đủ | Trưởng bộ phận; nguồn bắt đầu chưa xác minh | Trưởng bộ phận | 09:30 | Chưa biết |
| A06 | 25.000.000 | Thiếu | Chọn giám đốc/tạo công việc trước trả lại | Chưa cung cấp | — | — |
| A07 | 20.000.000,5 | Đủ | Chọn giám đốc/tạo công việc | Chưa cung cấp | — | — |

Đây là dữ liệu học tập, không phải bằng chứng gắn với BUILD-7. Cấp đầu, tiền, chứng từ và hành vi trong bảng đã được xác minh theo tình huống. Chưa có mốc cấp đúng bắt đầu sau sửa A02, phê duyệt cuối hoặc SLA. Dấu gạch không phải thời gian chờ bằng 0.

## 9. Tự đối chiếu: tập bị lẫn và quyền còn thiếu

### 9.1. Phân loại SET-01

| Mục | Đối chiếu |
|---|---|
| RQ-01@v1 | Phù hợp với quy tắc đã cung cấp |
| RQ-02@v2 | Có thể là bản làm rõ phù hợp nếu nội dung thực sự giữ “trước chọn cấp”; AP-Y hỗ trợ một phát biểu, chưa tự là phê duyệt của tập |
| RQ-03@v1 | Phù hợp với quy tắc đã cung cấp |
| RQ-04@v2 | Nội dung “từ 20 triệu, giám đốc” có thể cùng nghĩa RQ-04; cần xác định bản v2 có gì khác và ai xác nhận |
| DATA-01@v2 | Thay đổi đơn vị/ánh xạ còn chưa có hợp đồng và bằng chứng; không ghép vào tập đã chốt |
| METRIC-01@v2 | Đổi nghĩa cấp đầu và xử lý thiếu mốc, trái định nghĩa học tập; chưa có căn cứ |
| FLOW-01@v2 | Mâu thuẫn RQ-02; không thể là mô hình đã chốt cùng tập |
| CASESET-01@v3 | Đáp án 20 triệu thành trưởng bộ phận trái RQ-04; phải sửa hoặc loại khỏi căn cứ |
| BUILD-7 | Một bản thực hiện chạy một ca, không tự thuộc đường cơ sở yêu cầu hoặc chứng minh toàn tập |

SET-01 không phải đường cơ sở đã phê duyệt. AP-X chỉ là một câu nói chưa rõ quyền và đối tượng. AP-Y liên quan phần nội dung RQ-02; AP-Z là quan sát hẹp về bản thực hiện; AP-W là mong muốn thử, không phải quyền áp dụng.

Tập ứng viên sửa có thể giữ RQ-01@v1, RQ-02@v2 nếu nội dung đã rõ, RQ-03@v1, RQ-04@v1 hoặc một phiên bản mới đã được xác nhận cùng nghĩa, DATA-01@v1, METRIC-01@v1, FLOW-01@v1 và CASESET-01@v1. Đây vẫn chỉ là **ứng viên cần xem xét**, không tự gọi là đường cơ sở mới.

Không tự chọn RQ-04@v2 chỉ vì số lớn hơn; cần nội dung và căn cứ xác nhận. Không chọn các mục DATA/METRIC/FLOW/CASE v2/v3 đang đổi nghĩa/trái quy tắc.

### 9.2. Quyền còn thiếu

Cần xác định riêng:

- Ai có thể xác nhận nội dung RQ-01–RQ-04 và các thay đổi của chúng.
- Ai chấp thuận tập phiên bản để dùng làm căn cứ cho bước cụ thể.
- Ai quyết định ưu tiên/thử K2 trong phạm vi sản phẩm.
- Ai cho phép bản thực hiện tạo tác động thật.
- Ai được duyệt phiếu và sửa công việc đã tạo sai.
- Ai giữ nguồn dữ liệu, bằng chứng và lịch sử quyết định.
- Ai giải quyết trạng thái chứng từ chưa xác minh.

Không lấy việc một người nói “đồng ý” làm câu trả lời cho mọi hàng. Không tự gán BA, PO, người triển khai hoặc nhà cung cấp các quyền trên.

### 9.3. Ca bị ảnh hưởng

- RQ-04/CASESET-01: ca đúng 20 triệu, đủ chứng từ phải mong đợi giám đốc.
- RQ-02/FLOW-01: ca tiền hợp lệ thiếu chứng từ phải trả trước chọn cấp/công việc, không theo FLOW v2.
- DATA-01@v2: mọi ca K2 phải rõ đơn vị; không dùng 20 triệu thành 20 trong trường theo đồng.
- METRIC-01@v2: cấp hiện tại và mốc trống = 0 sẽ làm sai chỉ số; phải giữ định nghĩa cấp đầu và nhóm dữ liệu chưa rõ.

Các ca nền:

| Tiền, đồng | Chứng từ | Kỳ vọng theo căn cứ đúng |
|---:|---|---|
| -1 | Thiếu | Dừng vì tiền |
| 0 | Đủ | Dừng vì tiền |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng vì tiền không nguyên |
| 25.000.000 | Thiếu | Trả trước chọn cấp/công việc |

Đây là ca thiết kế, chưa có kết quả thực thi BUILD-7. Một ca 25 triệu chạy được không thay ca biên, tiền sai hoặc thứ tự thiếu chứng từ.

### 9.4. Chỉ số theo căn cứ đã được cung cấp

A01–A05 là năm phiếu tiền nguyên dương, đủ chứng từ và cấp đầu đã xác minh. A02 sai cấp tại đúng 20 triệu.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Chờ hoàn tất:
  A01 = 8 phút.
  A02 = 20 phút.
  A03 = 32 phút.
Trung bình = (8 + 20 + 32)/3 = 20 phút.
```

A04 có tuổi chờ mở được xác nhận 40 phút tại mốc chốt. A05 chưa xác minh nguồn bắt đầu, không gán 0 và không tự coi đang mở 30 phút. A05 vẫn ở mẫu số sai cấp vì cấp đầu đã rõ.

A06 thiếu chứng từ, A07 tiền không nguyên không thuộc mẫu số. Phải báo riêng A06 vi phạm RQ-02 và A07 vi phạm RQ-01. Không dùng 3/7 làm tỷ lệ sai cấp đã định nghĩa.

Không đủ dữ liệu cho thời gian đến cấp đúng sau sửa A02, phê duyệt cuối, SLA, chi phí hoặc tỷ lệ toàn vận hành. Không gắn chỉ số này với BUILD-7 khi chưa có liên kết phiên bản/lần chạy.

### 9.5. Bản ghi quyết định phân biệt ba loại “đồng ý”

Một mẫu bản ghi **đề xuất**:

> **Đối tượng:** tập ứng viên gồm RQ-01@v1, RQ-02@v2, RQ-03@v1, RQ-04@v1, DATA-01@v1 và METRIC-01@v1; FLOW/CASE cần rà theo cùng nghĩa.  
> **Ý kiến hiện có:** AP-Y hỗ trợ làm rõ RQ-02; AP-Z chỉ quan sát một ca BUILD-7; AP-W là đề nghị thử K2. Chưa có xác nhận quyền cho tập hoặc áp dụng.  
> **Căn cứ:** RQ-01–RQ-04 đã được cung cấp; ca biên cần giữ; DATA-01@v2, METRIC-01@v2, FLOW-01@v2, CASESET-01@v3 chưa phù hợp/ chưa đủ căn cứ.  
> **Đề nghị tiếp:** xác minh quyền và nội dung phiên bản, rà ánh xạ K2, sửa mô hình/ca trái RQ-02/RQ-04, rồi lập tập nhất quán để xem xét.  
> **Phân biệt:** “đồng ý thử” K2 (nếu được xác nhận) không phải “đồng ý nội dung” của DATA-01@v2 và không phải “được phép tạo tác động thật”.  
> **Lịch sử:** giữ tập căn cứ gốc, những bản nháp bị loại, A02 sai cấp, A06/A07 vi phạm và số liệu nhóm chưa rõ.  
> **Giới hạn:** chưa có quyết định thật, thời hạn, người phê duyệt hoặc quyền áp dụng trong dữ liệu bài.

Bản ghi phải được người có quyền xác nhận nếu dùng trong dự án thật. Ở bài này, nó chỉ minh họa cách tách ba loại đồng ý.

### 9.6. Đường cơ sở mới không được gọi là đã chốt

Cần có bản ghi quyết định xác định:

- Tập phiên bản cố định.
- Mục đích/phạm vi sử dụng.
- Người/vai trò có quyền theo cơ chế thật.
- Nội dung/điều kiện và phần loại trừ.
- Quan hệ với tập căn cứ trước đó.
- Bằng chứng và ca cần chạy sau khi chốt.
- Cách cập nhật khi thay đổi tiếp.

Không tự yêu cầu hội đồng hoặc số chữ ký. Cần quy trình tương xứng, nhưng đề chưa cho cách tổ chức.

### 9.7. Hai ví dụ độc lập về lịch sử và quyền

**Hoàn tiền:** đơn hàng 900.000 đồng, hai lần hoàn 300.000 và 200.000; yêu cầu thứ hai gửi trùng. Nếu mỗi yêu cầu đúng một lần, tổng 500.000, còn 400.000. Không coi bản gửi lại là khoản mới để ra 700.000. Khi đổi phiên bản tích hợp, phải giữ khóa/yêu cầu, trạng thái thực hiện và bút toán; người quản lý yêu cầu không tự có quyền hủy/bù.

**API giao hàng:** sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn + mã sự kiện. Bản nhận cuối không tự là sự kiện mới nhất; thiếu bản ghi không chứng minh hoạt động chưa xảy ra. Khi thay schema hoặc bộ xử lý, tập yêu cầu/chính sách trạng thái và bản thực hiện phải có căn cứ phiên bản. Chưa có hợp đồng trạng thái/thời hạn thì ghi câu hỏi, không tự thêm.

Hai ví dụ độc lập không được cộng vào chỉ số A01–A07 hoặc làm căn cứ phê duyệt tập yêu cầu duyệt phiếu.


## 10. Xử lý ý kiến khác biệt trước và sau khi chốt

Một ý kiến còn khác có thể xuất phát từ những câu hỏi khác nhau:

| Dạng khác biệt | Ví dụ giả lập | Cách giải quyết |
|---|---|---|
| Dữ kiện | Không thống nhất công việc đã tạo trước trả lại hay chưa | Đối soát theo phiếu/lần xử lý, không lấy đa số |
| Quy tắc đã rõ | Có người muốn đúng 20 triệu thuộc trưởng bộ phận | Đối chiếu RQ-04; đề nghị thay quy tắc là một việc khác chưa được xác nhận |
| Phạm vi quyết định | Một bên chỉ xác nhận câu chữ, bên kia hiểu là cả tập | Viết lại đối tượng và mục đích, lấy quyết định đúng câu hỏi |
| Bằng chứng | Một ca 25 triệu được coi là đủ cho mọi nhánh | Liên kết nghĩa vụ với ca/thứ tự/tác động còn thiếu |
| Ưu tiên | Muốn làm K2 trước hay hoàn thiện nguồn đo trước | Trình bày giá trị, phụ thuộc và quyền quyết định tương ứng |
| Quyền | Người tham gia không biết ai có thể chốt | Xác minh cơ chế tổ chức; giữ phần quyết định đang chờ |

Không biến ý kiến có căn cứ thành nhãn “phản đối” chung. Ví dụ, “cần thấy lịch sử cấp đầu” là một nhu cầu bằng chứng liên quan chỉ số, không phải không muốn triển khai.

Ngược lại, một ý kiến trái quy tắc không cần được coi là phương án hợp lệ ngang nhau để tỏ ra trung lập. Có thể ghi ý kiến đã được nêu, căn cứ không chấp nhận và nhu cầu phía sau cần được hiểu.

### Một biên bản giữ được khác biệt

```text
Điểm các bên hiểu cùng:
Ý kiến còn khác:
Bằng chứng/lý do của mỗi ý kiến:
Đó là dữ kiện, quy tắc, phạm vi, quyền hay đánh đổi?
Điều cần làm rõ:
Người/vai trò có quyền quyết định theo nguồn thực tế:
Quyết định và lý do nếu đã có:
Điều kiện, ý kiến còn giữ và cách xem xét lại:
```

Không ghi “đã thống nhất” nếu mới có đề xuất tổng hợp của người điều phối. Nếu người có quyền ra quyết định trong khi một ý kiến vẫn được bảo lưu, giữ cả lý do lựa chọn và ý kiến đó theo cách phù hợp.

Nếu không xác minh được quyền hoặc thông tin đủ cho bước cần quyết định, kết quả có thể là yêu cầu bổ sung căn cứ. Không dùng chữ “phê duyệt có điều kiện” để che việc chưa có một quyết định rõ.

## 11. Viết điều kiện sao cho biết lúc nào được tiếp tục

Một điều kiện tốt nêu:

- Nội dung còn thiếu và nghĩa vụ liên quan.
- Hoạt động hoặc bằng chứng phải có.
- Nguồn/vai trò xác nhận kết quả.
- Bước được tiếp tục và bước chưa được tiếp tục.
- Cách ghi khi đã có kết quả.
- Điều gì cần xem lại nếu kết quả không phù hợp.

Ví dụ đề xuất:

> Có thể chuẩn bị phép thử quy tắc trên dữ liệu đã chuẩn hóa trong môi trường thử đã xác định. Trước khi áp dụng từ K2, cần xác nhận hợp đồng đơn vị tiền, thử giá trị nguồn/sau chuyển đổi và đối soát công việc. Quyền áp dụng thật chưa được cung cấp trong bài.

Đây là cách mô tả một phạm vi tiếp tục để học, chưa phải một phê duyệt thật. Nó không cho phép tạm dùng dữ liệu đơn vị sai hoặc bỏ chứng từ trong phần tạo tác động.

Một điều kiện yếu là “sẽ hoàn thiện sau”. Người đọc không biết thiếu gì, ai xác nhận hoặc bước nào còn bị chặn.

### Căn cứ để đóng điều kiện

Có kế hoạch hoặc lời hứa khác với đã hoàn thành. Nếu điều kiện là chức năng mới phải qua cùng bộ thử, cần có phiên bản, ca, dữ liệu, kết quả và giới hạn. Nếu điều kiện là nguồn xác nhận quyền, cần bản ghi đúng nguồn và phạm vi.

Một ca lỗi đã sửa cần được chạy lại theo nghĩa vụ đúng, không chỉ thay đáp án. Khi phần dùng chung đổi, phải xem những ca và consumer liên quan.

Đóng một điều kiện chưa tự đóng mọi điều kiện khác. Xác minh một mốc bắt đầu không chứng minh mọi dữ liệu bắt đầu đều đầy đủ; sửa ánh xạ K2 không tự làm FLOW-01@v2 đúng thứ tự.

### Khi phát hiện tập đã chốt có sai lệch hoặc hồ sơ không đủ

Cần phân biệt:

1. Bản yêu cầu được chọn đã thể hiện trái nguồn nghiệp vụ.
2. Tập yêu cầu đúng nhưng bản thực hiện không phù hợp.
3. Quyền hoặc phạm vi của bản ghi chốt chưa rõ.
4. Báo cáo/ca dùng nhầm căn cứ.
5. Dữ liệu lịch sử không đủ để tái dựng.

Mỗi loại dẫn tới phạm vi xử lý khác. Không sửa mọi thứ bằng cách đổi nhãn “approved” thành “draft” hoặc ngược lại.

Giữ bằng chứng hiện có, xác định phần bị ảnh hưởng, đưa vấn đề đến đúng quyền và ghi quyết định tiếp theo. Một phê duyệt tồn tại không tự làm kết quả trái RQ-01–RQ-04 thành đúng; nó có thể cho thấy cần xem lại cả nội dung và cơ chế ra quyết định.

Không âm thầm thay bản đã chốt rồi tuyên bố phiên bản cũ chưa từng có. Việc đính chính phải giúp người dùng biết đâu là căn cứ hiện tại và đâu là lịch sử.

## 12. Kiểm tra hồ sơ bằng các câu hỏi truy lại

Trước khi coi một phiên bản đã được chốt, thử trả lời:

| Câu hỏi | Nếu chưa trả lời được |
|---|---|
| Chính xác mục/tập phiên bản nào được quyết định? | Cần cố định đối tượng; tên “mới nhất” không đủ |
| Ai đưa quyết định và căn cứ quyền bao phủ phần nào? | Cần xác minh quyền, không suy từ chức danh hoặc người dự họp |
| Quyết định là nội dung, thử hay áp dụng? | Cần tách loại và bước được tiếp tục |
| Người quyết định đã xem những căn cứ nào? | Cần giữ nguồn, thay đổi, ảnh hưởng và giới hạn quan trọng |
| Có điều kiện hoặc ý kiến khác biệt gì? | Cần ghi rõ, không chuyển thành đồng thuận vô điều kiện |
| Phiên bản trước còn được giải thích ở đâu? | Cần giữ lịch sử và quan hệ thay thế |
| Ca và bản thực hiện nào đã được kiểm chứng? | Cần bằng chứng riêng, không suy từ phê duyệt yêu cầu |
| Dữ liệu và tác động lịch sử có bị đổi nghĩa không? | Cần đối soát cấp đầu, mốc, đơn vị và phạm vi chỉ số |

Một sáng kiến nhỏ có thể ghi đủ thông tin bằng một mục công cụ có lịch sử, tập phiên bản và các liên kết. Một sáng kiến nhiều nhóm hoặc nhiều quyền có thể cần cấu trúc chi tiết hơn. Chọn mức đủ để trả lời câu hỏi, không tạo thêm thủ tục vì một mẫu có nhiều ô.

Cơ chế tốt làm cho quyền quyết định, việc chuẩn bị và việc thực hiện cùng rõ. Người đọc phải dựng lại được ai đã chốt điều gì, cho phiên bản và phạm vi nào, dựa vào căn cứ nào, còn điều kiện nào và bước tiếp đã được xác nhận đến đâu.
