# Phân định trách nhiệm của BA, Product Owner và nhóm phát triển

Một yêu cầu có thể được ghi rất rõ nhưng không ai quyết định thứ tự. Một hạng mục có thể được ưu tiên nhưng chưa có nguồn xác nhận quy tắc. Một bản triển khai có thể được gọi là hoàn thành chỉ vì BA đã xem màn hình, trong khi công việc thực tế vẫn giao sai cấp. Những tình huống này thường liên quan đến việc nhầm công việc thực hiện, trách nhiệm đối với kết quả và quyền quyết định.

Trong Business Analysis, BA giúp làm rõ nhu cầu, mô hình hóa quy trình và quyết định, kết nối dữ liệu với bằng chứng, rồi hỗ trợ các bên hiểu cùng một vấn đề. Những năng lực đó rất hữu ích trong môi trường Agile. Tuy nhiên, chức danh BA không tự xác định quyền sắp thứ tự sản phẩm, phân công công việc kỹ thuật hay phê duyệt giao dịch nghiệp vụ.

Bài dùng Scrum để làm rõ một cách phân định cụ thể, rồi áp dụng vào tình huống duyệt phiếu giả lập. Agile có nhiều cách tổ chức; không dùng các quy định riêng của Scrum như một mô tả bắt buộc cho mọi nhóm Agile. Các bảng phối hợp, mã việc, dữ liệu và phát biểu trong bài là thiết kế học tập, chưa phải phân công hoặc thẩm quyền của một tổ chức thật.

## 1. Tách chức danh, công việc và trách nhiệm đối với kết quả

Ba câu hỏi cần được trả lời riêng:

| Câu hỏi | Ví dụ | Vì sao cần tách? |
|---|---|---|
| Ai đang thực hiện công việc? | Một người mang chức danh BA đang viết ca nghiệm thu | Người viết không tự là người có quyền xác nhận mọi quy tắc |
| Ai chịu trách nhiệm đối với kết quả ở phạm vi này? | Ai bảo đảm nội dung và thứ tự công việc sản phẩm được quản lý hiệu quả | Có thể nhờ người khác làm một phần mà trách nhiệm vẫn còn |
| Ai có quyền quyết định cụ thể? | Ai được đổi quy tắc duyệt, xác nhận chứng từ hoặc tạo tác động | Quyền này cần nguồn xác nhận, không suy từ chức danh |

Một cá nhân có thể thực hiện nhiều loại công việc. Cần nói rõ họ đang hành động trong phạm vi nào. “BA đang hỗ trợ PO” chưa cho biết BA được giao soạn nội dung, đề xuất thứ tự hay có một quyền quyết định nào được xác nhận.

Tương tự, “nhóm phát triển” có thể được tổ chức dùng theo nghĩa rộng hoặc chỉ nói đến người lập trình. Bài dùng **Developers** khi nói đến trách nhiệm theo Scrum; dùng “nhóm thực hiện” hoặc tên công việc khi mô tả phối hợp giả lập.

### Căn cứ Scrum cần hiểu đúng

Scrum Guide 2020 xác định ba trách nhiệm cụ thể trong Scrum Team: Product Owner, Developers và Scrum Master; BA không phải một trách nhiệm thứ tư được định nghĩa trong khung. Chức danh phân tích vẫn có thể tồn tại, nhưng cần xác định người đó tham gia công việc và trách nhiệm nào. Scrum Team tự quản cách tổ chức việc làm trong nhóm. [Scrum Guide 2020 — Scrum Team](https://scrumguides.org/scrum-guide.html#scrum-team)

Điều đó không có nghĩa năng lực phân tích không cần thiết. Nó cho thấy cần phân biệt cơ cấu chức danh của tổ chức với cách làm việc đã chọn. Một người mang chức danh BA có thể trực tiếp đóng góp vào việc tạo sản phẩm trong nhóm; cũng có thể là bên cung cấp chuyên môn ngoài nhóm. Cần ghi vị trí thực tế thay vì mặc định chỉ từ tên gọi.

Bài không yêu cầu mọi tổ chức phải đặt một BA riêng. Công việc phân tích có thể được nhiều người thực hiện, miễn kết quả cần thiết có người nhận trách nhiệm và không mất những giới hạn quyền hạn.

## 2. Vai trò của Product Owner trong cách làm Scrum

Product Owner chịu trách nhiệm tối đa hóa giá trị sản phẩm và quản lý Product Backlog hiệu quả, gồm Product Goal, nội dung, thứ tự và sự minh bạch. Có thể giao người khác thực hiện một phần việc, nhưng trách nhiệm vẫn ở Product Owner. Product Owner là một người, không phải một hội đồng. [Scrum.org — What is a Product Owner?](https://www.scrum.org/learning-series/what-is-scrum/the-scrum-team/what-is-a-product-owner)

Để phối hợp trong tình huống học tập, nên làm rõ những câu hỏi sản phẩm sau:

- Kết quả nào cần được bảo vệ hoặc cải thiện?
- Hạng mục nào cần được làm rõ trước vì ảnh hưởng đến quyết định?
- Bằng chứng nào khiến ưu tiên thay đổi?
- Phạm vi nào được đề nghị trước và phần nào còn chưa nhận?
- Những ý kiến của người dùng hoặc vận hành đã được cân nhắc ra sao?

BA có thể chuẩn bị phân tích để trả lời các câu hỏi này. Việc chuẩn bị một đề xuất có căn cứ không tự chuyển trách nhiệm sản phẩm sang BA.

### Không gán quyền nghiệp vụ từ quyền về sản phẩm

Trong bài, việc quyết định thứ tự công việc của sản phẩm khác với quyền duyệt một phiếu tiền. Một PO không mặc nhiên được duyệt phiếu từ 20 triệu, đổi ngưỡng hoặc xác nhận mọi chứng từ.

Nếu PO đồng thời có một thẩm quyền nghiệp vụ được tổ chức giao, cần ghi căn cứ và phạm vi của quyền đó. Không suy ra từ chức danh Product Owner.

Tương tự, một phản hồi của PO về tính hữu ích không thay thế bằng chứng kiểm thử độ đúng. Nếu ca đã chọn sai cấp, cần ghi sai lệch theo quy tắc. Không đổi đáp án để phù hợp với việc một người muốn hoàn tất hạng mục.

## 3. Developers và trách nhiệm tạo kết quả sử dụng được

Developers trong Scrum không chỉ có nghĩa người viết mã. Họ tạo các phần của Increment sử dụng được, lập và điều chỉnh kế hoạch Sprint, giữ chất lượng theo Definition of Done và chịu trách nhiệm với nhau về công việc chuyên môn. [Scrum.org — What is a Developer?](https://www.scrum.org/learning-series/what-is-scrum/the-scrum-team/what-is-a-developer)

Với cách phối hợp giả lập trong bài, điều đó cần được cụ thể hóa thành những phần việc có thể kiểm tra:

| Phần việc | Kết quả cần thấy |
|---|---|
| Hiểu dữ liệu và quy tắc | Biết nghĩa đầu vào, thứ tự điều kiện và phần chưa có đáp án |
| Thiết kế cách thực hiện | Ranh giới thành phần, dữ liệu và tác động rõ |
| Thực hiện và tích hợp | Đầu ra mô hình khớp công việc thực tế |
| Kiểm chứng | Có ca tiền sai, thiếu chứng từ, biên ngưỡng và bằng chứng phù hợp |
| Quan sát | Có dữ kiện, phiên bản và mốc cần để đánh giá kết quả |
| Phối hợp khi học thêm | Phát hiện giới hạn, nêu tác động và cập nhật kế hoạch theo cơ chế đã chọn |

Bảng là gợi ý công việc cho tình huống, không phải cách chia bắt buộc giữa các cá nhân. Không mặc định BA viết hết mọi ca, tester chịu hết chất lượng còn người lập trình chỉ làm theo tài liệu.

Khi cần đánh giá kích thước công việc, Developers thực hiện việc sizing và chọn kỹ thuật phù hợp. BA có thể giúp làm rõ quy tắc, ca biên và phụ thuộc để đầu vào ước lượng tốt hơn; không tự chốt công sức thay cho người làm. [Scrum.org — Sizing Product Backlog Items](https://www.scrum.org/resources/sizing-product-backlog-items)

Không dùng câu “BA đã ghi yêu cầu” để bỏ qua một dữ kiện mâu thuẫn mới phát hiện. Cũng không tự sửa ngưỡng nghiệp vụ cho dễ triển khai. Cần đưa vấn đề về đúng người có thể làm rõ, đồng thời giữ bằng chứng và phạm vi ảnh hưởng.


## 4. BA đóng góp gì để ba bên làm việc hiệu quả?

Trong phạm vi bài học, có thể đề xuất BA tập trung những công việc sau. Đây là mô tả năng lực và cách phối hợp, không phải một bảng quyền bắt buộc của Scrum hay mọi tổ chức Agile.

| Công việc phân tích | Kết quả giúp nhóm |
|---|---|
| Khảo sát nhu cầu | Tách vấn đề, kết quả cần đạt và giải pháp đang được đề nghị |
| Làm rõ quy tắc | Giữ điều đã xác nhận, giả định và câu hỏi chưa đủ đáp án |
| Mô hình hóa | Làm thấy bước kiểm tra, dữ liệu, điều kiện và trách nhiệm giữa các hệ thống |
| Phân tích dữ liệu | Đối soát định danh, đơn vị, mốc và giới hạn nguồn |
| Chuẩn bị ví dụ | Tạo đầu vào/kết quả mong đợi, ca biên và tổ hợp ngoại lệ |
| Truy vết | Nối nhu cầu với hạng mục, mô hình, ca và bằng chứng |
| Phân tích thay đổi | Nêu tác động đến phạm vi, ưu tiên, dữ liệu và kiểm chứng |
| Điều phối trao đổi | Phân biệt bất đồng dữ kiện, quy tắc, cách làm và ưu tiên |
| Theo dõi kết quả | Giữ định nghĩa chỉ số, dữ liệu thiếu và giả thuyết giá trị |

BA không phải cổng duy nhất mà mọi câu hỏi phải đi qua. Trong cách phối hợp đề xuất, người thực hiện có thể trao đổi trực tiếp với nguồn chuyên môn, đồng thời giữ kết quả quan trọng ở nơi chung để không tạo những đáp án riêng mâu thuẫn.

BA cũng không nên trở thành “PO thay thế” chỉ vì PO chưa trả lời. Có thể ghi đề xuất, câu hỏi và phần việc độc lập tiếp tục được; những quyết định còn chờ cần được thể hiện đúng trạng thái.

### Giao việc phải có phạm vi rõ

Thay vì nói “BA lo backlog”, có thể thỏa thuận:

```text
Phần việc BA thực hiện:
  chuẩn bị mô tả vấn đề, ví dụ và các lựa chọn phạm vi.

Đầu ra:
  hạng mục rõ nghĩa, giả định, phụ thuộc và bằng chứng liên quan.

Quyết định còn cần:
  thứ tự sản phẩm và đánh đổi theo trách nhiệm Product Owner;
  xác nhận quy tắc bởi vai trò có quyền;
  kế hoạch thực hiện với nhóm làm việc.

Giới hạn:
  việc soạn nội dung không tự là quyền cam kết lịch
  hoặc phê duyệt giao dịch.
```

Không cần mọi trao đổi phải thành một văn bản dài. Cần rõ ai đang làm gì, điều gì chưa được quyết định và cách giữ kết quả để người khác kiểm tra.

### Giữ kiến thức được chia sẻ

Nếu chỉ BA biết vì sao ngưỡng là 20 triệu, nhóm sẽ dễ phụ thuộc vào một người. Cần quy tắc, ví dụ và nguồn xác nhận có thể truy lại. Nếu chỉ một người lập trình biết cách cấp được ánh xạ sang công việc, cũng cần làm rõ phần đó.

Chia sẻ không có nghĩa mọi người phải có cùng kỹ năng. Nó giúp các bên nhận ra sai lệch, đặt đúng câu hỏi và tiếp tục phối hợp khi một người vắng mặt.

## 5. Đừng bỏ quên Scrum Master và thẩm quyền ngoài nhóm

Trong Scrum, Scrum Master chịu trách nhiệm thiết lập cách hiểu/thực hành Scrum và hỗ trợ hiệu quả của Scrum Team. Đây không phải chức danh chỉ để ghi biên bản hoặc phân công công việc thay nhóm. [Scrum Guide 2020 — Scrum Master](https://scrumguides.org/scrum-guide.html#scrum-master)

Bài tập tập trung BA, PO và nhóm thực hiện, nhưng không biến ba tên này thành một cơ cấu hoàn chỉnh cho mọi trách nhiệm. Tình huống còn cần nguồn xác nhận nghiệp vụ, nguồn dữ liệu và vai trò vận hành phù hợp.

Có thể dùng bảng câu hỏi để tránh lấp quyền trống bằng suy đoán:

| Quyền/trách nhiệm cần làm rõ | Câu hỏi |
|---|---|
| Xác nhận quy tắc | Ai có thể xác nhận hoặc thay đổi quy tắc tiền, chứng từ và cấp? |
| Xác minh dữ kiện | Ai xác nhận số tiền/đơn vị và trạng thái chứng từ của phiếu? |
| Duyệt phiếu | Người nào có thẩm quyền theo quy tắc đã xác nhận? |
| Sửa tác động đã xảy ra | Ai được chuyển/hủy/sửa công việc và bằng điều kiện nào? |
| Áp dụng ra vận hành | Quyền quyết định và trách nhiệm theo cơ chế tổ chức là gì? |
| Hỗ trợ dữ liệu thiếu | Ai nhận hồ sơ và cung cấp bằng chứng tiếp theo? |

Bài chưa cung cấp câu trả lời cho mọi hàng. Việc chỉ ra khoảng trống là một kết quả phân tích có ích; không tự điền tên PO hoặc BA cho tiện.

### Cơ chế nhóm khác với thẩm quyền duyệt

Một người có thể được nhờ điều phối cuộc trao đổi nhưng không vì thế có quyền chấp nhận quy tắc sai. Một người có quyền quyết định thứ tự sản phẩm cũng không mặc nhiên có quyền sửa dữ liệu lịch sử của phiếu.

Nếu một cá nhân kiêm nhiệm nhiều vai trò, mỗi quyết định cần được gắn với quyền tương ứng. Cách ghi này tránh tình trạng “PO đã nói” nhưng không biết họ đang đưa ưu tiên sản phẩm, nhận xét người dùng hay xác nhận nghiệp vụ.

Không gọi mọi chấp thuận là “sign-off”. Cần nêu đang xác nhận điều gì: hiểu đúng quy tắc, bằng chứng một ca, giá trị sản phẩm, đủ tiêu chuẩn chất lượng hay quyền áp dụng.

## 6. Phân định qua một bản đồ quyết định

Các dòng dưới là **thỏa thuận phối hợp đề xuất cho tình huống học tập**. Chúng cần được điều chỉnh và xác nhận trong dự án; không phải cơ cấu trách nhiệm đã được áp dụng.

| Câu hỏi/việc | BA có thể đóng góp | PO đóng góp theo phạm vi sản phẩm | Nhóm thực hiện đóng góp | Vai trò khác còn cần |
|---|---|---|---|---|
| Vấn đề nào cần giải quyết? | Khảo sát, mô tả, phân tích dữ kiện | Liên kết mục tiêu và giá trị | Nêu khả thi, dữ liệu, hệ quả thiết kế | Người dùng và bên chịu tác động |
| Quy tắc đúng là gì? | Hệ thống hóa, tìm mâu thuẫn, giữ nguồn | Đưa tác động vào quyết định sản phẩm | Nêu câu hỏi và kiểm tra khả năng thực thi | Người có quyền xác nhận nghiệp vụ |
| Điều gì cần làm trước? | Chuẩn bị lựa chọn, rủi ro, phụ thuộc | Xem xét và thể hiện quyết định sản phẩm | Cung cấp phần việc, giới hạn, mức chưa chắc | Nguồn xác nhận ràng buộc |
| Làm thế nào? | Làm rõ nghĩa dữ liệu và kết quả cần bảo vệ | Thảo luận giá trị và đánh đổi phạm vi | Tổ chức thiết kế, thực hiện và kế hoạch | Chuyên môn phụ thuộc khi cần |
| Đúng hay sai trong ca? | Chuẩn bị kỳ vọng, đối soát nguồn | Xem tác động và nhu cầu tiếp theo | Thực thi, giữ bằng chứng, xử lý sai lệch | Nghiệp vụ làm rõ phần chưa có đáp án |
| Có tạo giá trị? | Dựng chỉ số, kiểm tra phạm vi dữ liệu | Dùng kết quả cho định hướng sản phẩm | Cung cấp quan sát và khả năng đo | Người dùng/vận hành cung cấp kết quả sử dụng |
| Có được duyệt một phiếu? | Giúp quy tắc rõ, không tự lấy quyền | Không suy quyền từ chức danh PO | Thực hiện cơ chế đã xác nhận | Người có thẩm quyền duyệt phiếu |
| Khắc phục công việc đã giao sai? | Nêu tác động và liên kết hồ sơ | Xem ảnh hưởng với sản phẩm | Tìm nguyên nhân, đề xuất/sửa cơ chế | Vai trò được phép sửa tác động thực tế |

Bảng giúp tách việc phân tích, quyết định sản phẩm, tổ chức thực hiện và quyền nghiệp vụ. Nó không biến mỗi ô thành một giai đoạn bàn giao.

Nếu dùng một ma trận RACI hoặc mẫu khác, cần định nghĩa từng chữ và phạm vi. Không để một ô “A” của tổ chức làm mất trách nhiệm đã chọn trong khung làm việc, hoặc dùng nhiều tên trong một ô để che việc chưa ai nhận.

### Hỏi theo đầu ra và quyền thay vì chỉ theo chức danh

Một mẫu phân công gọn:

```text
Công việc hoặc quyết định:
Đầu ra cần có:
Người/nhóm thực hiện:
Trách nhiệm đối với kết quả trong phạm vi:
Nguồn/vai trò xác nhận dữ kiện hoặc quy tắc:
Quyền được giao và giới hạn:
Người cần tham gia:
Bằng chứng kết thúc:
Điểm cần chuyển tiếp nếu chưa giải quyết:
```

Từ “cùng làm” là hợp lý với nhiều công việc. Nhưng nếu cần quyết định cụ thể, vẫn phải biết cơ chế và trách nhiệm. Từ “chủ trì” cũng chưa nói rõ người đó có quyền gì.


## 7. Phối hợp quanh một yêu cầu duyệt phiếu

### 7.1. Cơ sở nghiệp vụ

Các quy tắc được cung cấp:

| Mã | Quy tắc đã xác nhận |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có SLA, danh sách chứng từ, lịch áp dụng hoặc quyền ủy quyền được cung cấp.

Một hạng mục giả lập có thể mô tả kết quả:

> Phiếu đi qua kiểm tra tiền, chứng từ và định tuyến theo R1–R4; công việc thực tế khớp cấp cần chọn; có đủ dữ liệu để đối soát lần giao đầu và trạng thái chờ.

Câu này còn cần kênh, hợp đồng dữ liệu, môi trường và giới hạn được làm rõ. Không tự coi một tên hạng mục là đã đủ để bắt đầu mọi phần triển khai.

### 7.2. Những câu hỏi các bên cần cùng làm rõ

| Câu hỏi | Phần đóng góp đề xuất |
|---|---|
| “Nguyên dương” áp dụng ra sao? | BA và nhóm dựng ví dụ số âm, 0, phần lẻ; nguồn nghiệp vụ xác nhận khi còn cách hiểu |
| Trạng thái chứng từ đến từ đâu? | BA làm rõ ý nghĩa/nguồn; nhóm kiểm tra tích hợp; vai trò dữ liệu xác minh |
| Thiếu chứng từ có được chọn cấp trước không? | R2 đã rõ; nhóm cần cách thực thi và bằng chứng; BA giúp giữ nghĩa trong ca |
| Đúng 20 triệu thuộc ai? | R4 đã rõ, giám đốc; không cần bỏ phiếu hay chờ PO chọn một ngưỡng khác |
| Kết quả đúng nhưng giao việc sai thì sao? | Nhóm đối soát ánh xạ/tác động; BA nối với nghĩa vụ; PO xem ảnh hưởng đến phạm vi sản phẩm |
| Chưa xác minh được chứng từ? | Ghi điểm thiếu hợp đồng và đưa đến nguồn có quyền; không tự đổi thành đủ/thiếu |
| Làm trước phạm vi nào? | BA đưa lựa chọn/giới hạn; nhóm nêu phụ thuộc; PO dùng căn cứ sản phẩm để xem xét |
| Đã đủ chất lượng và đúng yêu cầu chưa? | Dùng tiêu chí cùng bằng chứng thực tế; không chỉ dựa một người xem màn hình |

Đây là một cách tổ chức cộng tác cho bài. Không cần mọi câu phải đi tuần tự qua BA, PO rồi người lập trình. Cần các bên hiểu và truy lại được câu trả lời có ý nghĩa.

### 7.3. Ví dụ và ca biên là tài sản chung

| Tiền, đồng | Chứng từ | Kết quả mong đợi |
|---:|---|---|
| -1 | Thiếu | Dừng ở kiểm tra tiền, chưa chọn cấp |
| 0 | Đủ | Dừng ở kiểm tra tiền, chưa chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng vì không nguyên, chưa chọn cấp |
| 19.000.000 | Thiếu | Trả bổ sung trước chọn cấp/tạo công việc |
| 25.000.000 | Thiếu | Trả bổ sung trước chọn cấp/tạo công việc |

Bảng là thiết kế kiểm chứng, không phải kết quả đã chạy trên một engine. Khi tạo payload tự động, dùng đơn vị và kiểu theo hợp đồng; JSON viết phần lẻ bằng dấu chấm, không có dấu phân cách hàng nghìn.

Không để BA giữ đáp án riêng rồi chỉ đưa cho người kiểm thử cuối cùng. Chia sẻ ca giúp phát hiện cách hiểu khác trước khi tạo tác động. Người thực hiện cũng có thể đề xuất ca mới; cần kiểm tra căn cứ thay vì coi tài liệu đầu tiên là bất biến.

Với thiếu chứng từ, cần xem thứ tự và công việc đã tạo. Một phản hồi cuối “cần bổ sung” nhưng đã chọn giám đốc trước đó vẫn không đáp ứng R2.

## 8. Khi học thêm trong lúc thực hiện

Trong Scrum, thay đổi không được gây nguy hiểm cho Sprint Goal; phạm vi có thể được làm rõ và thương lượng lại với Product Owner khi học thêm. Chất lượng không được giảm để đổi lấy việc giữ nguyên danh sách ban đầu. [Scrum Guide 2020 — The Sprint](https://scrumguides.org/scrum-guide.html#the-sprint)

Áp dụng vào bài tập, khi nhóm phát hiện kênh nhập chuyển số tiền sang sai đơn vị, không nên chỉ nói “ngoài phần BA đã ghi” rồi tiếp tục chọn cấp từ dữ liệu sai. Cần giữ phát hiện và nêu ảnh hưởng đến kết quả, công sức, phụ thuộc và phần đang làm.

Một cách phối hợp đề xuất:

1. Người phát hiện ghi dữ liệu và phiên bản cùng dấu hiệu.
2. BA hỗ trợ phân biệt nghĩa dữ liệu, quy tắc và điểm chưa biết.
3. Nhóm xác minh phạm vi kỹ thuật và những công việc có liên quan.
4. PO tham gia lựa chọn đánh đổi phạm vi sản phẩm theo căn cứ, với nhóm thực hiện.
5. Nguồn có quyền xử lý câu hỏi nghiệp vụ hoặc tác động ngoài quyền nhóm.
6. Cập nhật hạng mục, ca, kế hoạch và giới hạn của kết luận.

Không tự đợi đến một cuộc họp định kỳ nếu câu hỏi đang làm sai nghĩa vụ. Cũng không để BA hoặc một bên liên quan tự đẩy thêm công việc vào phần đang thực hiện mà không xem tác động và cơ chế nhóm đã chọn.

### Sửa lỗi khác với thay đổi quy tắc

Phiếu 20 triệu đang giao trưởng bộ phận trong khi R4 đã xác nhận là giám đốc: đó là sai lệch. Chưa biết nguyên nhân không làm quy tắc trở nên chưa rõ.

Có người muốn trưởng bộ phận duyệt 20 triệu để thuận tiện hơn: đó là đề xuất thay quy tắc, chưa có thẩm quyền hay yêu cầu hợp lệ trong đề. Không chỉnh đáp án của ca theo lời đề nghị.

BA cần giữ sự phân biệt này trong mô hình, hạng mục và biên bản. PO cần thấy ảnh hưởng với sản phẩm; nhóm cần biết nghĩa vụ nào vẫn phải giữ. Không ai được dùng “Agile thích thay đổi” như lý do biến phát biểu chưa xác nhận thành quy tắc.

## 9. Tiêu chí nghiệm thu và Definition of Done trả lời hai lớp câu hỏi

Definition of Done mô tả chuẩn chất lượng để Increment được coi là hoàn thành và sử dụng được trong Scrum. Nó giúp các bên hiểu mức đầy đủ của kết quả đang được xem xét. [Scrum.org — The Definition of Done](https://www.scrum.org/resources/definition-done)

Với tình huống học tập, cần phân biệt:

| Lớp | Ví dụ câu hỏi | Cách tổ chức đề xuất |
|---|---|---|
| Đúng nhu cầu/ca cụ thể | 20 triệu đủ chứng từ có giao giám đốc không? | Tiêu chí, ví dụ, quy tắc và bằng chứng của hạng mục |
| Chất lượng chung của kết quả | Các yêu cầu chất lượng của sản phẩm có được đáp ứng không? | Căn cứ chất lượng chung đã được nhóm/tổ chức xác định |
| Quyền áp dụng | Có được tạo tác động thật trong phạm vi này không? | Cơ chế và quyền hạn thực tế, không suy từ chữ “Done” |
| Kết quả sử dụng | Người nhận có xử lý được và chỉ số thay đổi ra sao? | Dữ liệu vận hành cùng giới hạn, không chỉ bản trình diễn |

Bài không tự đặt Definition of Done cho một nhóm thật. Bảng chỉ làm rõ cần trả lời nhiều câu hỏi, không lấy một chữ ký BA thay mọi lớp.

Nếu một ca chứng minh đã chọn cấp sai, sự hài lòng của PO hoặc lời nhận xét “xong phần phân tích” không làm ca đúng. Nếu BA thấy đầu ra phù hợp ở một vài ca, cũng chưa đủ căn cứ thay cho kiểm chứng tích hợp và chuẩn chất lượng có liên quan.

Một bản xem xét có thể ghi “đã đối chiếu quy tắc trên bộ ca này; còn thiếu bằng chứng kênh khác”. Cách ghi đó có ích hơn “BA đã nghiệm thu hết” khi phạm vi không rõ.

### Không biến Sprint Review thành một cửa ký duy nhất

Trong cách làm đề xuất cho bài, thu bằng chứng và phản hồi khi chúng có ích, không đợi một màn trình diễn cuối mới phát hiện cách hiểu sai. Việc trình bày một kết quả cần giữ rõ phần đã đáp ứng và phần chưa có bằng chứng.

Một quyết định áp dụng thật vẫn phải tôn trọng quyền và cơ chế tổ chức. Không tự tạo thêm quyền phát hành cho BA, cũng không tự tạo một quy trình phê duyệt chỉ vì bài dùng từ nghiệm thu.

## 10. Dữ liệu để BA, PO và nhóm cùng đánh giá kết quả

Cần định nghĩa đúng hai chỉ số được yêu cầu.

### Sai cấp lần đầu

```text
Mẫu số:
  phiếu có tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã xác minh.

Tử số:
  phiếu trong mẫu số có cấp đầu khác R3/R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Giữ lịch sử sau sửa. Báo riêng phiếu đủ điều kiện chưa rõ cấp và vi phạm chọn cấp khi tiền sai/thiếu chứng từ. Không có mẫu số đủ điều kiện thì không báo 0% như bằng chứng không có lỗi.

### Chờ từ giao đến bắt đầu

```text
Khoảng chờ hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.
```

Tách khoảng hoàn tất, tuổi chờ mở được xác nhận tại mốc chốt và nguồn bắt đầu chưa xác minh. Không gán thiếu dữ liệu bằng 0 hoặc tự coi thiếu mốc nghĩa đang chờ.

Chờ ở người nhận sai cấp không phải chờ đến người có đúng thẩm quyền sau sửa. Muốn đo chỉ số sau cần thêm mốc. Chưa có SLA nên không tự kết luận tuân thủ. Phút chờ cũng không tự là giờ công hoặc tiền tiết kiệm.

Cách phối hợp học tập có thể là BA giúp giữ nghĩa chỉ số, nhóm làm rõ và cung cấp nguồn/khả năng thu, PO dùng kết quả cùng phản hồi để cân nhắc sản phẩm, người vận hành đối soát dữ kiện. Những công việc này cần phân công thực tế; không mặc định BA làm hết hoặc PO tự xác nhận số liệu.

Nếu hai bên có số khác nhau, kiểm tra định nghĩa, tập dữ liệu, nguồn và thời điểm trước khi tranh luận ai đúng. Một bên dùng cấp hiện tại, bên kia dùng cấp đầu đang trả lời hai câu hỏi khác nhau.


## 11. Thực hành: sửa một cách phân công đang gây khoảng trống

### 11.1. Bối cảnh giả lập

Một nhóm đang nghiên cứu cải tiến duyệt phiếu. Tổ chức có người mang chức danh BA, một người nhận trách nhiệm Product Owner và những người thực hiện phân tích dữ liệu, xây dựng, tích hợp, kiểm thử. Việc một người BA có nằm trong Developers hay ở vị trí phối hợp ngoài nhóm chưa được mô tả; cần làm rõ theo cách tham gia thực tế.

Đề chưa xác định ai có quyền thay quy tắc, ai được sửa tác động vận hành hoặc ai quyết định áp dụng thật. Không tự gán các quyền đó cho ba tên vai trò.

Các phát biểu sau là giả lập, cố ý có vấn đề:

| Mã | Cách phân công được đề nghị |
|---|---|
| A01 | BA viết toàn bộ yêu cầu, rồi mọi câu hỏi của người thực hiện phải qua BA |
| A02 | PO sắp thứ tự sản phẩm nên có thể tự cho trưởng bộ phận duyệt đúng 20 triệu |
| A03 | Nhóm chỉ viết mã theo tài liệu; nếu tiền phần lẻ bị chọn cấp là lỗi của BA, không cần xem chất lượng triển khai |
| A04 | BA tự ước lượng và hứa số việc hoàn thành vì đã hiểu nghiệp vụ |
| A05 | PO có thể nhờ BA chuẩn bị ví dụ và đề xuất thứ tự, nhưng phải ghi rõ việc nào được giao và quyết định nào còn cần |
| A06 | Khi thiếu chứng từ, trước mắt cứ chọn giám đốc rồi trả lại; đến lượt sau làm đúng thứ tự |
| A07 | Người kiểm thử phát hiện mô hình trả giám đốc nhưng công việc giao trưởng bộ phận; nhóm cần đối soát ánh xạ, BA giúp nối với nghĩa vụ và PO xem tác động phạm vi |
| A08 | Nếu BA đã xem màn hình cuối và nói ổn, không cần bằng chứng công việc đã tạo |
| A09 | Mọi chữ “đồng ý” của PO đều là quyền áp dụng vận hành và quyền duyệt phiếu |
| A10 | Cần chỉ ra người xác nhận nghiệp vụ, người ra quyết định sản phẩm, người tổ chức thực hiện và người có quyền tác nghiệp trước khi coi quyền đã rõ |

A05 không phải giấy phép cho BA tự nhận mọi quyền sản phẩm khi PO vắng mặt. A07 cũng không có nghĩa người kiểm thử phải chịu hết việc sửa hoặc có quyền chuyển một công việc thật.

### 11.2. Dữ liệu kết quả giả lập

Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00. Các phiếu độc lập. Đây không phải kết quả chạy trên một engine hoặc sản phẩm thật.

| Phiếu | Tiền, đồng | Chứng từ | Kết quả thực tế lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| B01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:08 |
| B02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| B03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:42 |
| B04 | 18.000.000 | Đủ | Trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| B05 | 19.000.000 | Đủ | Trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| B06 | 0 | Thiếu | Dừng ở kiểm tra tiền, chưa chọn cấp | — | — |
| B07 | 25.000.000 | Thiếu | Đã chọn giám đốc và tạo công việc trước trả bổ sung | — | — |
| B08 | 20.000.000,5 | Đủ | Đã chọn giám đốc và tạo công việc | — | — |

Số tiền, chứng từ, cấp đầu và các hành vi được nêu đã xác minh trong tình huống. B05 có đủ bằng chứng cấp đầu dù nguồn bắt đầu chưa rõ. B06 dừng trước xử lý chứng từ và chọn cấp.

Chưa có mốc người nhận đúng cấp bắt đầu sau sửa B02, phê duyệt cuối hoặc SLA. Dấu gạch không phải khoảng chờ bằng 0. Không có công sức thực tế, cơ sở tiền hoặc kế hoạch lấy mẫu để suy rộng tỷ lệ toàn bộ vận hành.

### 11.3. Nhiệm vụ

1. Xác định chỗ nào nhầm chức danh, việc thực hiện, trách nhiệm và quyền quyết định trong A01–A10.
2. Đề nghị cách phân định cho việc làm rõ quy tắc, soạn ca, chọn thứ tự, sizing, thực hiện, xác minh và xử lý tác động sai.
3. Chỉ ra sai lệch nào đã có căn cứ trong B01–B08; phần nào còn thiếu dữ liệu.
4. Tính hai chỉ số theo phần 10 và nêu giới hạn.
5. Viết một bản ghi phối hợp ngắn cho nhóm sửa, giữ rõ quyền còn cần xác nhận.
6. Nêu bằng chứng cần thu trước khi coi phạm vi sửa đáp ứng R1–R4.

## 12. Tự đối chiếu: phân định mà không tạo bàn giao cứng

### 12.1. Những phát biểu cần sửa

| Mã | Đối chiếu | Cách sửa |
|---|---|---|
| A01 | Tạo một người giữ cổng và điểm nghẽn | BA hỗ trợ làm rõ; những trao đổi chuyên môn trực tiếp cần được giữ kết quả ở nơi chung |
| A02 | Nhầm quyết định sản phẩm với thẩm quyền nghiệp vụ | Giữ R4; chỉ nguồn có quyền mới có thể xác nhận một thay đổi hợp lệ |
| A03 | Đẩy trách nhiệm bằng chứng/chất lượng sang một người | Xác minh toàn chuỗi từ yêu cầu đến tác động; xử lý sai lệch thay vì chỉ tìm người đổ lỗi |
| A04 | Nhầm hiểu nghiệp vụ với quyền chốt công sức | BA làm rõ đầu vào; người làm sizing và kế hoạch theo trách nhiệm đã chọn |
| A05 | Có thể dùng nếu phạm vi giao rõ | Giữ công việc được giao, đầu ra và trách nhiệm còn lại; không tự chuyển toàn quyền |
| A06 | Trái R2 | Không coi phiên bản tạo tác động sai là đáp ứng; sửa và kiểm chứng đúng thứ tự |
| A07 | Cách phối hợp có căn cứ cho tình huống | Giữ dữ liệu thô, kết quả và công việc; trách nhiệm tác nghiệp thật vẫn cần xác nhận |
| A08 | Thiếu bằng chứng | Xem màn hình cuối không chứng minh tác động đúng hoặc chưa có bước sai trước đó |
| A09 | Nhầm các loại chấp thuận | Ghi rõ PO đang đồng ý về giá trị, phạm vi, đề nghị hay quyền nào có căn cứ |
| A10 | Hướng phân định phù hợp | Chốt bằng quyết định/cơ chế thật, không chỉ điền tên theo chức danh |

Một cá nhân có thể kiêm nhiệm, nhưng cần ghi họ đang đưa quyết định dưới trách nhiệm nào. Không giải quyết bằng cách cấm mọi sự chồng lấn công việc; giải quyết bằng phạm vi rõ, quyền có căn cứ và kết quả có bằng chứng.

### 12.2. Cách phân công đề xuất

| Việc | Cách cộng tác trong bài tập |
|---|---|
| Làm rõ R1–R4 | BA hệ thống hóa câu hỏi/ví dụ; người thực hiện cùng đọc; nguồn nghiệp vụ xác nhận khi thật sự cần |
| Chuẩn bị ca | BA và người thực hiện cùng tạo/đối chiếu; không giữ đáp án như tài liệu riêng |
| Đề xuất thứ tự | BA cung cấp căn cứ; nhóm nêu phụ thuộc/khả thi; PO xem xét theo trách nhiệm sản phẩm |
| Sizing và kế hoạch | Người thực hiện dùng dữ liệu, khả năng và phần việc; BA hỗ trợ giảm mơ hồ, không hứa thay |
| Xây/tích hợp | Nhóm tổ chức cách làm, giữ điều kiện và bằng chứng; câu hỏi nghiệp vụ không tự bị đổi thành giả định |
| Đánh giá sai lệch | So quy tắc, dữ kiện, kết quả thô, tác động; không lấy chức danh người đồng ý làm đáp án |
| Sửa tác động thật | Xác định quyền tác nghiệp từ cơ chế tổ chức; phân biệt với sửa mã hoặc mô hình |
| Theo dõi giá trị | Giữ định nghĩa, nguồn, người xác minh và giới hạn; dùng kết quả để học tiếp |

Đây là đề xuất cho tình huống, không phải phân công đã được tổ chức chấp thuận. Không thể từ đề suy ra một tên cụ thể có quyền phê duyệt.

### 12.3. Sai lệch và chỉ số

B02 sai cấp lần đầu tại đúng 20 triệu. B07 vi phạm R2 vì đã chọn cấp và tạo công việc trước trả bổ sung. B08 vi phạm R1 vì tiền không nguyên vẫn được chọn cấp. B06 đang xử lý đúng nhánh theo bằng chứng.

Sai cấp lần đầu dùng B01–B05: năm phiếu đủ điều kiện và cấp đầu đã xác minh. Chỉ B02 sai trong tập.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Khoảng chờ hoàn tất:
  B01 = 8 phút.
  B02 = 20 phút.
  B03 = 32 phút.
Trung bình = (8 + 20 + 32)/3 = 20 phút.
```

B04 đang mở 40 phút tại mốc chốt theo xác nhận. B05 chưa rõ nguồn bắt đầu, không gán 0 hoặc tự coi đang mở 30 phút. B05 vẫn thuộc mẫu số sai cấp vì cấp đầu đã rõ.

B06–B08 không thuộc mẫu số đủ điều kiện; vi phạm của B07/B08 vẫn cần báo riêng. Không xóa lỗi B02 sau sửa. Khoảng 20 phút của B02 không phải thời gian đến khi giám đốc bắt đầu.

Chưa đủ căn cứ tính phê duyệt cuối, SLA, tiền tiết kiệm hoặc tỷ lệ toàn bộ vận hành. Không dùng tổng số ca phù hợp để chứng minh một chức danh đã hoàn thành mọi trách nhiệm.

### 12.4. Bản ghi phối hợp minh họa

> **Kết quả cần bảo vệ:** R1–R4, đúng công việc và dữ liệu đo.  
> **Bằng chứng:** B02, B07, B08 có sai lệch xác nhận; B05 còn thiếu nguồn bắt đầu.  
> **Công việc phân tích đề nghị:** nối ca, quy tắc và dữ liệu; giữ phần chưa rõ; đối soát nguyên nhân mô hình/ánh xạ.  
> **Quyết định sản phẩm cần xem xét:** phạm vi nhóm sửa, thứ tự và phần học hỏi cần làm trước; không đổi quyền duyệt.  
> **Công việc thực hiện đề nghị:** sizing, kế hoạch, sửa thành phần phù hợp và thử đầu-cuối với kết quả/công việc.  
> **Quyền còn cần xác nhận:** xử lý công việc thật đã tạo sai và điều kiện áp dụng.  
> **Giới hạn:** đây là đề nghị phối hợp, chưa có lịch, cam kết năng lực hoặc chấp thuận vận hành.

Không ghi “BA đã nhận toàn bộ trách nhiệm” hoặc “PO đã duyệt mọi việc” chỉ vì họ tham gia trao đổi. Mỗi câu phải có phạm vi.

### 12.5. Bằng chứng kết thúc

Cần thử lại đúng các kiểu sai, cùng các ca liên quan quanh ngưỡng, tiền không hợp lệ và thiếu chứng từ; đối soát tác động thực tế. Cần nguồn dữ liệu giữ cấp đầu và nhóm bắt đầu chưa rõ.

Nếu còn phần nghĩa vụ chưa có bằng chứng, nêu rõ trong trạng thái; không giải quyết bằng một cuộc ký xác nhận chung. Nếu phần chưa rõ là quy tắc, đưa đến nguồn có quyền; nếu là dữ kiện, đối soát; nếu là lựa chọn sản phẩm, chuẩn bị đánh đổi; nếu là cách làm, nhóm thực hiện cần tổ chức và kiểm chứng.

## 13. Hai ví dụ độc lập về trách nhiệm không thể suy từ chức danh

### Hoàn tiền có bản gửi lại

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu được thực hiện đúng một lần, tổng hoàn là 500.000 đồng, giá trị còn lại là 400.000 đồng.

BA có thể làm rõ yêu cầu nghiệp vụ khác lần truyền, khóa nhận diện và ca đối soát. PO có thể xem giá trị và thứ tự cải tiến sản phẩm. Nhóm thực hiện cần cơ chế và bằng chứng không lặp tác động trong phạm vi được giao. Không ai tự có quyền hoàn, hủy hoặc bù giao dịch chỉ từ các chức danh đó.

Không coi bản gửi lại là khoản mới để ra tổng 700.000 đồng. Cũng không kết luận đã hoàn thừa chỉ từ ba bản nhận; cần bút toán. Không dùng riêng số tiền làm khóa vì hai yêu cầu độc lập có thể cùng số tiền. Hợp đồng khóa và cách xử lý trạng thái chưa rõ cần được xác nhận.

Một chấp thuận về tính năng “gửi lại” không cho phép thực hiện lại khoản đã hoàn. Khi phát hiện sai, phân biệt sửa cơ chế với khắc phục giao dịch theo quyền thực tế.

### API giao hàng sai thứ tự, trùng hoặc thất lạc

Dữ kiện độc lập: đối soát theo mã vận đơn và mã sự kiện. BA có thể giúp giữ nghĩa dữ liệu, thời điểm và câu hỏi trạng thái. Nhóm làm rõ cách nhận diện/cập nhật và thu bằng chứng. PO dùng tác động đối với sản phẩm để xem ưu tiên; nguồn nghiệp vụ/dữ liệu xác nhận hợp đồng chưa rõ.

Không coi bản nhận sau cùng là sự kiện nghiệp vụ mới nhất, không có bản ghi chưa chứng minh hoạt động chưa xảy ra. Không tự đặt SLA, trạng thái hay chính sách giao hàng để có một đáp án.

Nếu thông báo lặp đã được xác minh, không cho qua vì hạng mục có điểm giá trị cao hoặc người có chức danh đã đồng ý. Cần sửa và thử lại đúng ca, cùng việc xử lý tác động theo quyền được giao.

Hai ví dụ này không cộng vào mẫu số hoặc chỉ số của duyệt phiếu. Chúng minh họa rằng công việc phân tích, quyết định sản phẩm, thực hiện và quyền tác nghiệp vẫn cần tách rõ.

## 14. Giữ thỏa thuận trách nhiệm sống cùng cách làm

Một thỏa thuận trách nhiệm cần được xem lại khi phạm vi, dữ liệu hoặc cách tham gia đổi. Có thể hỏi:

- Đầu ra nào đang không có người nhận trách nhiệm?
- Một người có đang giữ quá nhiều quyết định mà không có quyền hoặc thời gian?
- Câu hỏi có bị chuyển qua nhiều cổng dù nguồn có thể trao đổi trực tiếp không?
- Việc được giao có bị hiểu thành chuyển toàn trách nhiệm đối với kết quả?
- Người thực hiện có đang làm theo một giả định chưa xác nhận vì không biết hỏi ai?
- Bằng chứng được chia sẻ hay chỉ nằm ở một cá nhân?
- Có nhầm quyết định sản phẩm, chất lượng và quyền tác nghiệp không?

Ghi phần cần sửa trong cách cộng tác, trách nhiệm và cơ chế quyết định; không chỉ đổi tên chức danh trên bảng. Khi một người kiêm nhiệm hoặc được giao thêm công việc, cập nhật phạm vi thay vì giả định tất cả đã rõ.

Một cách phân định tốt cho phép cùng làm mà không mất trách nhiệm: BA làm cho nhu cầu và bằng chứng rõ hơn, PO giữ trọng tâm quyết định sản phẩm theo cách làm đã chọn, nhóm thực hiện tạo và kiểm chứng kết quả, còn thẩm quyền nghiệp vụ được truy về đúng nguồn. Người đọc cần biết điều gì đã được quyết định, dựa vào đâu và việc nào còn cần người có quyền xác nhận.
