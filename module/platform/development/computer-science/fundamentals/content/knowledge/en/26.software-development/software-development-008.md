# Tài liệu sử dụng, tài liệu thiết kế và ví dụ có thể kiểm chứng

Một chương trình có thể chạy đúng trên máy của tác giả nhưng vẫn rất khó sử dụng, bàn giao và bảo trì. Người dùng không biết cần cài phiên bản nào, lệnh nào cần chạy hoặc xử lý lỗi ra sao. Người phát triển khác không biết vì sao hệ thống chọn một cấu trúc dữ liệu, API hay giao dịch cụ thể. Người kiểm thử không thể xác nhận một ví dụ trong tài liệu có thực sự chạy được. **Tài liệu phần mềm** giải quyết khoảng trống ấy khi được viết cho đúng người đọc và gắn với những bằng chứng có thể kiểm tra.

Xét ứng dụng giả định *TaskBox* dùng để thêm, xem và hoàn thành công việc. Một người mới hỏi: “Làm sao tạo task đầu tiên?”. Người bảo trì hỏi: “Vì sao ID phải duy nhất, dữ liệu được lưu thế nào và nếu hai tiến trình cùng sửa thì sao?”. Người kiểm thử hỏi: “Ví dụ thêm task có thể được thực thi và đối chiếu kết quả không?”. Cả ba đều nói về TaskBox nhưng cần **ba sản phẩm tài liệu khác nhau**.

~~~text
                     Hệ thống phần mềm
                            |
           +----------------+----------------+
           |                |                |
           v                v                v
    Tài liệu sử dụng  Tài liệu thiết kế  Ví dụ kiểm chứng
      (Làm thế nào?)   (Vì sao như vậy?) (Đúng thế nào?)
           |                |                |
        Các bước       Kiến trúc, dữ liệu   Input → run
        và kết quả     bất biến, đánh đổi   → assertion
           |                |                |
           +----------------+----------------+
                            |
               Đều phải khớp phiên bản,
                môi trường và hành vi code
~~~

Bài **“Tài liệu sử dụng, tài liệu thiết kế và ví dụ có thể kiểm chứng”** thuộc chương **Phát triển phần mềm** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Bài liên hệ tư duy đặc tả, logic, thuật toán, cấu trúc dữ liệu, độ phức tạp, hệ điều hành, mạng và cơ sở dữ liệu với việc phát triển, kiểm thử và vận hành phần mềm thực tế. Không có ghi chú bổ sung ngoài phạm vi học phần đã được cung cấp.

Các ví dụ sau dùng Python chuẩn và câu lệnh minh họa. Bài luôn phân biệt **đoạn chạy được với đoạn giả mã/định dạng đề xuất**; ví dụ minh họa không được xem là bằng chứng ứng dụng TaskBox giả định đã triển khai thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tài liệu như một **phần của giao diện và hợp đồng phần mềm**.
2. Phân biệt mục tiêu, người đọc và cấu trúc của **user docs, design docs, API reference** và ví dụ có thể kiểm chứng.
3. Chọn loại nội dung **tutorial, how-to, reference, explanation** theo câu hỏi cần trả lời.
4. Viết hướng dẫn gồm **tiền điều kiện, bước làm, đầu ra, tiêu chí thành công và lỗi thường gặp**.
5. Mô tả lệnh CLI/API bằng tham số, đơn vị, điều kiện hợp lệ, kết quả và trạng thái lỗi.
6. Trình bày kiến trúc qua thành phần, interface, luồng dữ liệu, ranh giới tin cậy và ràng buộc.
7. Viết quyết định kiến trúc (*Architecture Decision Record* — ADR) có ngữ cảnh, lựa chọn, lý do, đánh đổi và hệ quả.
8. Phân biệt **giả định thiết kế, tính chất đã kiểm tra, yêu cầu và công việc dự định**.
9. Tạo ví dụ có thể tái lập với **môi trường, input, lệnh chạy và expected output**.
10. Diễn đạt điều kiện tiền đề, hậu điều kiện và bất biến bằng **assertion** hoặc test.
11. Dùng **doctest, unit test, integration test và contract test** ở phạm vi phù hợp.
12. Phân biệt **ví dụ đúng cú pháp** với **ví dụ đúng ngữ nghĩa và có kiểm chứng**.
13. Xử lý khác biệt OS, phiên bản runtime, dữ liệu ban đầu, thời gian và network để tăng tính tái lập.
14. Phối hợp mock/fake, fixtures, seed và isolation khi ví dụ phụ thuộc hệ ngoài.
15. Gắn snippets/docs vào quy trình **CI hoặc docs-as-code** phù hợp.
16. Viết nội dung bảo mật và quyền riêng tư, không đưa mật khẩu thật hoặc lệnh phá dữ liệu không kiểm soát vào hướng dẫn.
17. Tổ chức tài liệu dễ tìm, dễ đọc, có khả năng tiếp cận và hỗ trợ người mới.
18. Kiểm soát **version, ownership, review, release, deprecation** và vòng đời bảo trì.
19. Đánh giá tài liệu bằng tính đúng, độ mới, độ bao phủ tác vụ, khả năng sử dụng và tính kiểm chứng.
20. Nhận ra lỗi thường gặp như lời hứa API mơ hồ, sơ đồ lỗi thời, snippet không import đủ thư viện hoặc output được viết theo cảm giác.
21. Biết cách thiết kế **tài liệu giúp người khác sửa đổi an toàn**, không chỉ mô tả hiện trạng.
22. Hoàn thành bài luyện tập xây dựng ba loại tài liệu trên cùng một sản phẩm nhỏ.

## 2. Vai trò của tài liệu trong kỹ nghệ phần mềm

### 2.1. Chuyển kiến thức ngầm thành tri thức dùng chung

Tác giả chương trình có thể ngầm biết lệnh phải chạy tại thư mục nào, định dạng dữ liệu ra sao, quyền filesystem cần gì và hệ thống phản hồi thế nào khi mất mạng. Người dùng khác không có những thông tin đó.

Tài liệu hữu ích làm rõ: **ai cần biết điều gì, để làm gì, ở môi trường và phiên bản nào?** Chất lượng không được đo chỉ bằng số trang. Một quick start 20 dòng nhưng có bước kiểm chứng rõ có thể hữu ích hơn một trăm trang chứa mô tả chung chung.

### 2.2. Tài liệu là một phần hợp đồng giao diện

Một API gồm nhiều hơn tên endpoint: còn có input, output, quy tắc xác thực, trạng thái lỗi, idempotency, phiên bản, giới hạn và ngữ nghĩa thời điểm hoàn tất. Nếu tài liệu nói request timeout nghĩa là chưa xử lý, nhưng server có thể commit rồi mất response, tài liệu đang **mô tả sai hệ thống**.

Tương tự, tài liệu CLI nói flag chỉ “xem thử” nhưng lệnh lại xóa file thật là lỗi nghiêm trọng trong giao diện người dùng.

### 2.3. Tài liệu không thay code hoặc kiểm thử

Một trang ghi “lệnh luôn hoạt động” không làm lệnh thành đúng. Một sơ đồ kiến trúc đẹp cũng không chứng minh ràng buộc dữ liệu được enforce. Tài liệu phải có **đường kiểm tra bằng code, test, mô hình hoặc quan sát thực tế**. Khi code và tài liệu mâu thuẫn, cần điều tra rồi sửa nguồn sai, không tự cho một phía luôn đúng.

### 2.4. Tài liệu phục vụ cả sử dụng và thay đổi

User docs giúp hoàn thành tác vụ hôm nay. Design docs giúp quyết định sửa gì ngày mai mà không phá những bất biến quan trọng. Ví dụ được kiểm chứng đóng vai trò như **bằng chứng có thể chạy lại** khi refactor, đổi phiên bản hoặc sửa lỗi.

### 2.5. Đối tượng đọc thay đổi yêu cầu

| Đối tượng | Điều họ thường cần | Điều không nên ép họ đọc |
|---|---|---|
| Người mới | Cài, chạy và thấy thành công đầu tiên | Toàn bộ lịch sử kiến trúc |
| Người dùng thường xuyên | Các thao tác chuẩn, lỗi và mẹo | Giải thích thuật toán nội bộ không cần thiết |
| Người tích hợp | API contract, schema, auth, mẫu request/response | Câu chuyện UI không liên quan |
| Developer bảo trì | Module, dữ liệu, invariants, ADR, trade-offs | Hướng dẫn click từng nút giao diện |
| Operator/SRE | Deploy, backup, rollback, giám sát, xử lý sự cố | Giả định môi trường dev luôn giống production |
| Reviewer/QA | Yêu cầu đo được, tiêu chí chấp nhận, tests | Khẳng định “đã thử” mà không có phương pháp |

Một tài liệu có thể liên kết tới tài liệu khác, không phải sao chép tất cả thông tin cho mọi đối tượng.

## 3. Phân biệt ba loại nội dung

### 3.1. Tài liệu sử dụng (*user documentation*)

Trả lời: **Làm thế nào để tôi đạt mục tiêu?**

Ví dụ TaskBox: cài công cụ, thêm task, xem danh sách, hoàn thành task, sửa lỗi “không ghi được file”. Cấu trúc thường gồm tiền điều kiện, thao tác, output mong đợi và khắc phục sự cố.

User docs không cần mô tả toàn bộ cấu trúc index hay thuật toán, trừ khi điều đó ảnh hưởng trực tiếp tới cách dùng.

### 3.2. Tài liệu thiết kế (*design documentation*)

Trả lời: **Hệ thống được tổ chức ra sao, vì sao chọn như vậy, cần giữ những bất biến gì khi sửa?**

Ví dụ TaskBox: vì sao dữ liệu ban đầu lưu trong JSON thay vì SQL? ID có khóa duy nhất thế nào? Có hỗ trợ hai tiến trình ghi đồng thời hay không? Khi nào cần migration? Nếu đổi định dạng file, tương thích ngược ra sao?

Tài liệu này hướng tới developer, reviewer, người triển khai và vận hành. Nó nên ghi rõ **hiện trạng đã triển khai, thiết kế đề xuất hoặc quyết định đã chấp nhận**.

### 3.3. Ví dụ có thể kiểm chứng (*verifiable example*)

Trả lời: **Làm sao xác nhận chính xác hành vi được mô tả?**

~~~text
Input: danh sách task rỗng
Action: thêm task "Học SQL"
Expected: danh sách có một task, completed=False, ID duy nhất
Verification: chạy test với assertion và kiểm mã thoát
~~~

Một code block đẹp không đủ: cần **môi trường, input xác định, cách thực thi, expected output/hậu điều kiện**. Nếu đoạn chỉ là giả mã, phải gọi đúng tên.

### 3.4. Bốn hướng tổ chức: tutorial, how-to, reference, explanation

| Dạng | Câu hỏi chính | Thành phần thường có |
|---|---|---|
| **Tutorial** | Dẫn tôi học qua một hành trình nhỏ | Từng bước có thứ tự, thành công đầu tiên |
| **How-to guide** | Làm tác vụ cụ thể X ra sao? | Bước thực hiện, điều kiện, xử lý lỗi |
| **Reference** | Trường/tham số/lệnh chính xác có nghĩa gì? | Bảng ký hiệu, giá trị, lỗi, giới hạn |
| **Explanation** | Vì sao cơ chế hay quyết định ấy được chọn? | Nguyên lý, ràng buộc và trade-off |

Hướng dẫn thực hành và giải thích có thể bổ trợ nhau; đừng khiến người mới phải đọc toàn bộ ADR trước khi chạy được lệnh đầu tiên.

### 3.5. Bảng so sánh

| Tiêu chí | Tài liệu sử dụng | Tài liệu thiết kế | Ví dụ kiểm chứng |
|---|---|---|---|
| Đối tượng | Người dùng/tích hợp/vận hành | Developer/reviewer/maintainer | Người học/QA/CI |
| Mục đích | Hoàn thành tác vụ | Bảo vệ kiến trúc và quyết định | Xác nhận hành vi |
| Chất liệu | Lệnh, UI, config, lỗi | Sơ đồ, data flow, ADR, invariants | Setup, input, output, assertions |
| Dấu hiệu đạt | Người mới tự làm được | Người mới biết cách sửa an toàn | Test/trình tự quan sát đạt |
| Rủi ro | Thiếu bước hoặc lệnh sai version | Thiếu bối cảnh và lý do | Snippet thiếu phụ thuộc hoặc output bịa |

### 3.6. Không nhầm dự định với hiện trạng

Một trang có status *Proposed* chỉ là phương án đang xem xét; status *Implemented* nói về giải pháp đã được triển khai và xác minh. Một design doc không ghi status/version có thể khiến operator nhầm sơ đồ dự kiến với sản phẩm đang chạy.

### 3.7. Tài liệu tham chiếu API là một giao diện riêng

API reference cần mức chính xác cao về signature, kiểu, đơn vị, errors, validation và auth. Có thể sinh một phần từ schema/code, nhưng nội dung giải thích hành vi và giới hạn nghiệp vụ vẫn cần được review.

## 4. Xác định người đọc, tác vụ và tiêu chí thành công

### 4.1. Người đọc biết gì?

Cần xác định trình độ với terminal, Git, JSON, HTTP, hệ điều hành, quyền cài phần mềm và dữ liệu thử. Cùng một thao tác restart ở laptop cá nhân và ở production có yêu cầu an toàn khác nhau.

### 4.2. Viết mục tiêu đo được

**Mơ hồ:** “Học quản lý công việc dễ dàng.”

**Đo được:** “Trong môi trường TaskBox demo, sau ba thao tác, người đọc tạo task ‘Học SQL’, thấy task trong danh sách và hoàn thành nó mà không tạo thêm bản sao.”

Mục tiêu này xác định được điều gì là thành công.

### 4.3. Phân biệt tiền điều kiện và thao tác

**Tiền điều kiện:** phiên bản runtime đã cài, đang ở thư mục dự án, có quyền ghi vào thư mục demo, không dùng dữ liệu production, các dependency cần thiết đã sẵn sàng.

**Thao tác:** chạy lệnh hoặc gọi API cụ thể.

**Hậu điều kiện:** đầu ra/mã thoát/trạng thái dữ liệu nào phải thay đổi.

### 4.4. Nêu đơn vị và thời gian

Thời gian chờ 30 là 30 giây hay mili giây? Dung lượng 5 là 5 MB hay MiB? Nếu có timestamp, lưu UTC hay offset? Những đơn vị mơ hồ gây lỗi khi người đọc làm theo đúng chữ nhưng sai ý.

### 4.5. Bước nào cũng nên có phép kiểm

~~~text
Bước: tạo công việc tên "Học SQL"
Kỳ vọng: lệnh trả ID không rỗng
Kiểm tra: list hiển thị đúng một công việc mang ID vừa tạo
Nếu lỗi: kiểm thư mục dữ liệu, quyền ghi và cú pháp lệnh
~~~

“Đã thiết lập thành công” không có giá trị kiểm chứng nếu không biết quan sát gì.

### 4.6. Không biến dữ liệu thử thành rủi ro

Ví dụ nên dùng namespace demo, file tạm, ID giả và endpoint sandbox. Không đưa token thật, password thật hay lệnh xóa dữ liệu không có cảnh báo/backup. Khi trình bày lệnh nguy hiểm, cần ghi rõ tác dụng, tiền điều kiện và cách đảo ngược nếu có.

## 5. Cấu trúc một hướng dẫn sử dụng tốt

### 5.1. Khung nội dung

~~~markdown
# Hoàn thành công việc đầu tiên

**Áp dụng cho:** TaskBox v1.x, Python 3.11+.
**Đối tượng:** Người mới dùng CLI.
**Kết quả:** Tạo, kiểm tra, hoàn thành một task demo.

## Trước khi bắt đầu
- Python đã cài, có quyền ghi thư mục demo.
- Không dùng dữ liệu nhạy cảm.

## Các bước
1. Kiểm tra phiên bản/cài đặt.
2. Thêm một task có tên mẫu.
3. Liệt kê để lấy ID và kiểm tra trạng thái.
4. Đánh dấu hoàn tất.
5. Liệt kê lần nữa.

## Kết quả mong đợi
Task có completed=true và không có bản ghi trùng.

## Nếu gặp lỗi
- ID sai: xem lại danh sách.
- Permission denied: chọn thư mục có quyền ghi.

## Tiếp theo
Tài liệu tham chiếu CLI và quy trình sao lưu.
~~~

Đây là **mẫu bố cục**, chưa phải chứng cứ các lệnh TaskBox thật tồn tại. Một hướng dẫn triển khai phải thay bước tổng quát bằng lệnh thực tế đã được thử.

### 5.2. Thành công đầu tiên nên gần đầu trang

Một quick start cho người mới không nên yêu cầu đọc hết kiến trúc hoặc thiết lập một cluster lớn nếu phần mềm có cách chạy thử đơn giản. Ưu tiên kết quả nhỏ nhưng **có thể quan sát**.

### 5.3. Mỗi bước chỉ diễn đạt một mục đích

“Cấu hình mọi thứ rồi tạo task” không phải một bước. Hãy tách: kiểm version, tạo data dir, chạy lệnh, đối chiếu output. Nếu dùng biến môi trường, giải thích nơi khai báo và khi nào nó có hiệu lực.

### 5.4. Lệnh và mã lỗi

Tài liệu CLI nên nêu flag bắt buộc, default, cách quote đường dẫn có khoảng trắng, exit code và thông báo lỗi. Với HTTP/API cần nêu method, endpoint, authentication, request body, response schema và ý nghĩa mã trạng thái.

### 5.5. Môi trường có thể khác nhau

Lệnh POSIX shell không nhất thiết chạy được nguyên văn trên PowerShell. Cần ghi rõ môi trường hoặc cung cấp phiên bản đã được kiểm chứng tương ứng. Trong container, đường dẫn storage và quyền volume khác máy host.

### 5.6. Trợ giúp khi lỗi phải có hành động

**Kém:** “Lệnh thất bại, thử lại.”

**Tốt hơn:** “Không ghi được dữ liệu demo: kiểm quyền của thư mục, dung lượng trống và đường dẫn cấu hình; không chạy lệnh xóa dữ liệu hiện có để chữa lỗi chưa được chẩn đoán.”

### 5.7. Dễ tìm và dễ tiếp cận

Tiêu đề rõ như “Xuất dữ liệu” hoặc “Lỗi không có quyền ghi” có giá trị tìm kiếm hơn “Một số vấn đề”. Dùng heading theo cấp, bảng có header, hình có chú thích bằng chữ và không dùng màu sắc làm tín hiệu duy nhất.

### 5.8. Không dựa vào screenshot duy nhất

Ảnh chụp UI có thể cũ và khó tra cứu. Hãy mô tả bằng chữ tên nút, vị trí theo khu vực chức năng và trạng thái kết quả. Trên màn hình nhỏ, UI có thể sắp xếp lại.

### 5.9. Cần biết tài liệu thuộc phiên bản nào

Một flag từng có ở v1 nhưng bị thay ở v2 cần được ghi trạng thái deprecation và đường dẫn migration. Một trang không ghi version dễ khiến kết quả tìm kiếm dẫn người dùng mới tới lệnh cũ.

## 6. Tài liệu thiết kế: giải thích hệ thống và bảo vệ quyết định

Tài liệu thiết kế không chỉ là danh sách tên lớp hoặc một bức sơ đồ. Nó làm rõ **vấn đề, yêu cầu, ranh giới, phương án, bất biến, các lựa chọn bị loại và cách chứng minh giải pháp phù hợp**.

### 6.1. Bắt đầu từ vấn đề và phạm vi

Ví dụ TaskBox phiên bản đầu:

> Hệ thống cho một người dùng quản lý tối đa vài trăm task tại một máy, hoạt động offline. Chưa hỗ trợ đồng bộ giữa nhiều thiết bị hoặc hai process ghi đồng thời. Cần giữ dữ liệu sau khi thoát chương trình.

Những câu này có giá trị vì chúng **giới hạn phạm vi**. Nếu về sau thêm multi-user hoặc cloud sync, người bảo trì biết phải đánh giá lại giả định nào.

### 6.2. Yêu cầu chức năng và phi chức năng

**Chức năng:**

- Thêm task với nội dung không rỗng.
- Liệt kê task theo ID.
- Chuyển một task từ chưa hoàn thành sang hoàn thành.
- Lưu và đọc dữ liệu.

**Phi chức năng và ràng buộc:**

- Không yêu cầu mạng cho phiên bản offline.
- Dữ liệu của một lần ghi thành công phải tồn tại sau khi restart theo hợp đồng lưu bền.
- Task ID không trùng trong một kho dữ liệu.
- Có giới hạn kích thước file/tên task để tránh dùng bộ nhớ không kiểm soát.
- Trả lỗi rõ nếu file không đọc/ghi được.

Không viết “hiệu năng cao” như một yêu cầu đủ kiểm chứng. Nếu cần hiệu năng, nêu ngưỡng/tải/môi trường và cách đo, ví dụ “p95 thời gian liệt kê 1.000 task trên máy cấu hình X nhỏ hơn Y ms”, với X/Y được đo/duyệt chứ không tự bịa.

### 6.3. Cấu trúc một design document

~~~markdown
# Design: lưu dữ liệu TaskBox v1

Status: Proposed / Accepted / Implemented
Owner: nhóm chịu trách nhiệm
Applies to: TaskBox v1.x

## Vấn đề và mục tiêu
## Ngoài phạm vi (Non-goals)
## Giả định và ràng buộc
## Yêu cầu chức năng/phi chức năng
## Mô hình thành phần và luồng dữ liệu
## Mô hình dữ liệu, API và invariants
## Phương án được cân nhắc
## Phương án chọn và lý do
## Failure modes, bảo mật, vận hành
## Di trú và tương thích
## Kiểm thử và tiêu chí chấp nhận
## Rủi ro còn lại/câu hỏi chưa giải đáp
~~~

Không phải dự án nào cũng cần đủ mọi heading, nhưng mọi tài liệu thiết kế quan trọng nên có **bối cảnh và cách đánh giá đúng sai**, không chỉ kết luận.

### 6.4. Thành phần và trách nhiệm

~~~text
              +---------------------+
CLI / UI ---> | Task Application    |
              | - kiểm input        |
              | - điều phối usecase |
              +----------+----------+
                         |
                         v
              +---------------------+
              | Task Repository     |
              | - read/write        |
              | - kiểm schema       |
              +----------+----------+
                         |
                         v
              +---------------------+
              | Storage Adapter     |
              | JSON file / DB      |
              +---------------------+
~~~

**Đây là sơ đồ phương án**, không phải bằng chứng code hiện hành có đúng các lớp này. Nếu tài liệu ghi status Implemented, cần kiểm lại implementation và tên interface thực tế.

Tách lớp không nhằm có nhiều lớp cho đẹp; mục tiêu là cô lập nghiệp vụ khỏi cách lưu. Nếu bộ lưu thay JSON bằng database, UI và validation không phải đổi toàn bộ.

### 6.5. Mô hình dữ liệu và invariants

Một task có thể biểu diễn:

~~~json
{
  "id": 7,
  "title": "Học SQL",
  "completed": false
}
~~~

Các bất biến ví dụ:

1. `id` là số nguyên dương, duy nhất trong kho dữ liệu.
2. `title` sau chuẩn hóa whitespace không rỗng và dưới giới hạn đã thống nhất.
3. `completed` là boolean, không phải chuỗi `"false"`.
4. Một request đánh dấu hoàn thành task chưa tồn tại trả lỗi, không lặng lẽ tạo task mới.
5. Ghi dữ liệu thất bại không được làm file trở thành trạng thái không thể phục hồi theo durability policy.

Đó là các tính chất cần phản ánh trong code, test và reference. Không coi JSON ví dụ đủ để định nghĩa toàn bộ schema.

### 6.6. Luồng dữ liệu và failure modes

Một thao tác lưu:

~~~text
User action
   ↓
Validate input
   ↓
Load current tasks
   ↓
Check business invariants
   ↓
Apply state transition
   ↓
Persist result
   ↓
Return confirmation / error
~~~

Các điểm có thể lỗi: file không tồn tại, schema sai, permission denied, thiếu dung lượng, crash giữa chừng, dữ liệu bị người khác sửa. Với hệ chỉ hỗ trợ một process, cần nêu rõ **concurrent writes là ngoài phạm vi** thay vì hứa tránh mất cập nhật khi chưa thiết kế transaction/lock.

### 6.7. Quyết định lưu dữ liệu: tệp hay DB?

| Phương án | Ưu điểm | Giới hạn và rủi ro |
|---|---|---|
| JSON file | Dễ đọc, offline, không cần server | Tệp lớn, ghi đồng thời, crash consistency |
| SQLite | Transaction, ràng buộc, truy vấn | Migration/schema, locking và vận hành file |
| DB server | Nhiều client, vận hành tập trung | Network, credentials, server/cost, recovery |
| In-memory only | Đơn giản cho demo | Mất dữ liệu sau khi thoát |

Chọn phương án phải dựa vào **đối tượng dùng, kích thước, đồng thời, độ bền và kế hoạch mở rộng**, không kết luận “cơ sở dữ liệu luôn tốt hơn” hoặc “JSON luôn đủ”.

### 6.8. Những điều chưa chứng minh

Trong design doc nên phân biệt:

- **Đã đo:** kết quả benchmark với điều kiện/môi trường nêu rõ.
- **Đã kiểm:** test nào xác nhận behavior nào.
- **Giả định:** dự báo workload hoặc yêu cầu chưa được xác minh.
- **Quyết định:** phương án được chọn theo đánh đổi.
- **Đề xuất:** thay đổi chưa triển khai.
- **Rủi ro còn lại:** tình huống chưa xử lý.

Một quyết định “dùng JSON vì chỉ một người dùng” không chứng minh “một người dùng không bao giờ chạy hai process”. Phải ghi giới hạn cụ thể.

### 6.9. Thiết kế ở đúng mức chi tiết

Phần khó sửa và có nhiều phụ thuộc cần mô tả sâu: schema migration, ownership dữ liệu, consistency, security boundary, error policy. Các helper nội bộ đơn giản có thể đủ tên và chữ ký. Mục tiêu là **giảm chi phí quyết định và sửa đổi tương lai**, không sao chép từng dòng code vào Markdown.

## 7. Architecture Decision Record (ADR)

**ADR** là tài liệu ngắn ghi **một quyết định kiến trúc quan trọng** cùng bối cảnh và đánh đổi. Khi thiết kế thay đổi, ADR giúp người sau biết vì sao hệ thống chọn phương án cũ trước khi sửa.

### 7.1. Những trường nên có

- ID hoặc tên ổn định.
- Ngày/ngữ cảnh phiên bản.
- Status: Proposed, Accepted, Superseded, Rejected... theo quy ước.
- Vấn đề và ràng buộc.
- Các lựa chọn khả thi.
- Quyết định và lý do.
- Trade-offs/hệ quả tích cực và tiêu cực.
- Tác động migration/compatibility.
- Cách kiểm chứng hoặc tiêu chí xem xét lại.
- Liên kết tới ADR thay thế nếu bị supersede.

### 7.2. Ví dụ ADR cho TaskBox

~~~markdown
# ADR-001: Lưu task bằng JSON file trong bản thử nghiệm

Status: Accepted
Context: TaskBox v1 phục vụ một người dùng, offline,
dữ liệu nhỏ, chưa hỗ trợ hai process ghi đồng thời.

Options:
A. JSON file trong thư mục người dùng
B. SQLite database
C. Chỉ lưu trong RAM

Decision:
Chọn A cho v1 để giảm yêu cầu cài đặt.

Consequences:
- Dễ sao lưu và đọc file.
- Phải validate schema khi load.
- Không tuyên bố an toàn khi có concurrent writers.
- Cần kiểm tra hành vi ghi khi mất điện/crash.
- Khi workload hoặc đồng thời tăng, đánh giá lại B.

Verification:
- Unit test serialize/deserialize.
- Test dữ liệu rỗng, lỗi schema và lỗi I/O.
- Integration test lưu rồi nạp lại sau restart.
~~~

Đây là một **ADR mẫu**, không phải bằng chứng về ứng dụng thật. Một ADR có giá trị khi câu “vì sao” và các điều kiện để xem xét lại quyết định được nêu rõ.

### 7.3. Không chỉ ghi phương án thắng

“Chọn SQLite vì tốt hơn JSON” không giúp reviewer. Cần đánh giá theo tiêu chí: transaction, schema integrity, quy mô, độ phức tạp triển khai, concurrency và backup. Có thể công nhận JSON là lựa chọn hợp lý cho một phạm vi hẹp.

### 7.4. Quyết định không bất biến

Khi thêm multi-user hoặc phải cập nhật từ nhiều process, ADR cũ có thể bị superseded. Không xóa lịch sử lý do; tạo ADR mới với liên kết và mô tả migration. Điều này tạo **dòng quyết định có thể truy vết**, không phải đống file kết luận mâu thuẫn.

### 7.5. ADR không thay mọi thiết kế chi tiết

ADR giải thích quyết định. API reference nêu hành vi chính xác. Design doc lớn nêu luồng, components và test plan. Một ADR ngắn không thể thay toàn bộ threat model hoặc data migration runbook khi hệ thống phức tạp.

## 8. Tài liệu API, CLI và hợp đồng có thể kiểm tra

### 8.1. Tài liệu lệnh CLI

Một lệnh demo có thể được mô tả:

~~~text
taskbox add --title <string>
  Purpose: tạo công việc mới
  Required: --title không rỗng
  Success: in ID mới, exit code 0
  Failure: trả code khác 0 và thông báo không chứa bí mật
  Side effect: ghi dữ liệu vào kho TaskBox được chọn
~~~

Nếu công cụ chưa triển khai, đây là **đặc tả đề xuất**, không phải transcript chạy thật. Khi CLI đã có, có thể kiểm chứng cú pháp bằng công cụ help/contract tests.

### 8.2. Hợp đồng request và response

API giả định:

~~~http
POST /v1/tasks
Content-Type: application/json
Authorization: Bearer <demo-token>

{"title":"Học SQL"}
~~~

Phản hồi thành công *theo thiết kế đề xuất*:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":7,"title":"Học SQL","completed":false}
~~~

Phải ghi rõ đây là **cú pháp minh họa** và ID tự sinh có thể khác. Không để token thật trong bài học; chuỗi trên là placeholder không dùng để xác thực.

### 8.3. Các trường cần có trong API reference

| Trường | Câu hỏi cần trả lời |
|---|---|
| Method/path | Endpoint nào và phiên bản nào? |
| Authentication | Ai có quyền gọi, token nào cần dùng? |
| Request schema | Trường nào required/optional, kiểu, đơn vị, max length? |
| Response schema | Trường nào luôn có, giá trị thay đổi khi nào? |
| Error model | Mã lỗi và ý nghĩa phân biệt ra sao? |
| Side effects | DB/queue/email nào có thể được thay đổi? |
| Retry/idempotency | Timeout có thể đã commit không? Dùng key nào để retry? |
| Pagination/ordering | Giới hạn và tính ổn định thứ tự? |
| Version/deprecation | Trường nào bị thay, tới bao giờ còn hỗ trợ? |
| Rate limits | Quota, đơn vị và hướng xử lý khi quá giới hạn? |

### 8.4. Tính đúng dữ liệu trả về

Nếu request thêm task thành công, response có thể trả ID do server sinh. Không nên viết expected response luôn có `id=7` nếu môi trường có dữ liệu khác. Có thể dùng ký hiệu `<generated-id>` và test **tính chất** (ID dương, task tồn tại, không trùng) thay vì so khớp literal quá chặt.

### 8.5. Lỗi được tài liệu hóa như một phần hành vi

Không chỉ có 201. Cần định nghĩa 400/422 khi title không hợp lệ, 401/403 cho xác thực và phân quyền, 404 cho task không tồn tại, 409 cho xung đột nếu có, 429 khi rate limited, và 5xx cho lỗi phía server theo contract sản phẩm. **Không giả định mọi API dùng các mã giống hệt nhau**; phải khớp code và tiêu chuẩn triển khai thực tế.

### 8.6. Lặp yêu cầu và trạng thái chưa rõ

Nếu client gửi POST rồi timeout, server có thể đã commit task. Tài liệu không nên nói “chỉ gửi lại là chắc chắn không tạo trùng” khi thiếu idempotency. Nếu hỗ trợ, mô tả **idempotency key, phạm vi duy nhất, thời hạn và hành vi khi gửi lại payload khác**.

### 8.7. Hợp đồng schema không chỉ là JSON đúng cú pháp

Chuỗi title có thể là valid JSON nhưng vi phạm max length. ID số có thể dương nhưng không tồn tại. Một request có thể đúng schema nhưng người gửi không có quyền. Phải phân biệt **syntax validation, semantic validation và authorization**.

### 8.8. Hợp đồng thời gian và consistency

Một API trả 202 Accepted có thể chỉ chấp nhận xử lý bất đồng bộ; không nói công việc đã hoàn tất. Reference cần nêu cách theo dõi trạng thái, deadline hoặc retry. Nếu dữ liệu đọc từ replica có độ trễ, người dùng cần biết trường hợp ngay sau khi ghi đọc lại chưa thấy kết quả.

### 8.9. Tài liệu của code package

Với thư viện lập trình, reference nên có: signature, kiểu trả về, exceptions, side effects, complexity khi quan trọng, thread-safety, ownership, lifecycle và ví dụ. Chẳng hạn một hàm trả iterator cần ghi rõ **khi nào iterator bị invalidated** nếu loại container có quy tắc đó.

## 9. Sơ đồ thiết kế: dùng đúng cấp trừu tượng

### 9.1. Sơ đồ không chứng minh hệ thống chạy đúng

Sơ đồ truyền tải các quan hệ có ý nghĩa, nhưng không phải một test. Nếu muốn dùng làm bằng chứng implementation, cần có đường xác minh: code modules, config hiện tại, trace hoặc integration tests.

### 9.2. Sơ đồ ngữ cảnh

~~~text
User/CLI → TaskBox Application → Local Data Store
                         |
                         +→ Error/Diagnostics output
~~~

Giúp người đọc xác định ranh giới hệ thống và nguồn data. Nếu sau này có cloud sync, phải cập nhật sơ đồ/ADR và threat model.

### 9.3. Sơ đồ trình tự

~~~text
User           Application       Repository       Storage
 | add(task)       |                 |               |
 |---------------->| validate        |               |
 |                 |--save---------->|               |
 |                 |                 |--write------->|
 |                 |                 |<--result------|
 |                 |<--result--------|               |
 |<--new ID--------|                 |               |
~~~

Sơ đồ mô tả thứ tự các thao tác **theo phương án thiết kế**. Cần ghi nơi transaction/commit thật xảy ra nếu yêu cầu dữ liệu bền vững. Nếu storage dùng file mà không fsync hoặc atomic replace, không tự hứa dữ liệu vẫn tồn tại qua mất điện.

### 9.4. Sơ đồ trạng thái

~~~text
      +--------+
      |  NEW   |
      +---+----+
          |
          v
      +--------+
      | ACTIVE |
      +---+----+
          |
          v
      +-----------+
      | COMPLETED |
      +-----------+
~~~

Một state diagram cần nêu **chuyển trạng thái nào bị cấm** và tác dụng của từng transition. Nếu TaskBox chỉ có boolean completed, việc bổ sung NEW/ACTIVE là một **mô hình dự kiến**, không khẳng định code hiện tại có đủ các trạng thái.

### 9.5. Sơ đồ dữ liệu

Nếu lưu bằng database:

~~~text
tasks(
  id          PRIMARY KEY
  title       NOT NULL
  completed   NOT NULL
  created_at  NOT NULL
)
~~~

Đây là định hướng lược đồ. Khi tài liệu được gắn nhãn Implemented, phải kiểm tra migration thật, kiểu timestamp, uniqueness, constraints và chính sách xóa.

### 9.6. Kèm chữ để bảo vệ ý nghĩa

Một sơ đồ chỉ có hình mũi tên mà không giải thích “gọi đồng bộ hay phát event”, “bản ghi bền vững ở bước nào” hay “lỗi của bên nào” dễ gây hiểu nhầm. Nên ghi assumptions và failure cases ngay dưới sơ đồ.

### 9.7. Kiến trúc và sự thật hiện hành

Sơ đồ phải có **version, owner và status** nếu hệ thống thay đổi liên tục. Sơ đồ cũ có thể vẫn hữu ích như lịch sử quyết định, nhưng cần ghi rõ nếu không còn là kiến trúc hiện tại.

## 10. Chuyển yêu cầu và bất biến thành tiêu chí chấp nhận

### 10.1. Từ câu mô tả tới đặc tả có thể kiểm

**Mơ hồ:** “Chương trình không bao giờ tạo task trùng.”

“Trùng” có thể nghĩa là cùng title hay cùng ID? Hai task cùng title có hợp lệ không? Đặc tả tốt hơn:

> Trong một kho dữ liệu, mỗi task có ID duy nhất. Hai task có thể cùng title nếu sản phẩm cho phép. Khi thêm task thành công, ID mới không trùng với ID hiện có.

Câu này cho phép viết test rõ.

### 10.2. Tiền điều kiện và hậu điều kiện

Ví dụ một hàm `add_task(tasks, title)`:

- Tiền điều kiện: `tasks` là dữ liệu có schema hợp lệ; `title` sau trim không rỗng và không quá độ dài quy định.
- Hậu điều kiện khi thành công: số task tăng 1; ID mới duy nhất; title được chuẩn hóa; completed=false; các task cũ không bị sửa.
- Hậu điều kiện khi input sai: trả lỗi xác định; danh sách ban đầu không bị thay đổi.

Các điều kiện này xác định **cần test gì**, thay vì chỉ nêu “hàm thêm task”.

### 10.3. Bất biến và trạng thái

Bất biến như “ID duy nhất” phải đúng sau mọi thao tác hợp lệ. Một thiết kế đơn luồng dùng ID bằng max+1 có thể giữ bất biến trong process, nhưng khi hai process ghi DB cần **constraint/transaction** để bảo vệ. Tài liệu phải gắn bất biến với mô hình đồng thời thật.

### 10.4. Complexity khi có ý nghĩa

Nếu tìm task theo ID phải quét danh sách n phần tử, chi phí có thể là \(O(n)\) trong mô hình phù hợp. Nếu dùng hash map và hash tốt, tra cứu trung bình có thể gần \(O(1)\), nhưng phải xét chi phí bộ nhớ và hành vi xấu. Đừng viết “mọi thao tác O(1)” khi không phân biệt worst-case, average-case, storage và workload.

### 10.5. Test không thay spec, spec không thay test

Spec nêu **điều phải đúng**; test kiểm một số trường hợp thực thi. Một test suite hữu hạn không chứng minh mọi đầu vào đều đúng, còn spec không tự kiểm tra code. Kết hợp contract, proof reasoning khi cần, unit/integration tests và quan sát vận hành.

### 10.6. Bằng chứng phải tương ứng lời khẳng định

Nếu một trang viết “an toàn khi retry”, kiểm thử chỉ gọi một lần không đủ. Nếu viết “không mất dữ liệu khi crash”, unit test serialize/deserialize không đủ. Phải kiểm **mức độ bằng chứng**: test concurrency, fault injection, durable writes, contract/provider integration tùy lời hứa.

### 10.7. Ranh giới của giả định

“Ứng dụng chỉ có một process ghi” nên được ghi trong **Assumptions/Non-goals**. Nếu đây không phải yêu cầu dài hạn, cần một trigger để xem lại, ví dụ thêm đồng bộ cloud hoặc mở API multi-client.

### 10.8. Người đọc cần biết cách kiểm bằng mắt và bằng máy

Không phải mọi tài liệu đều có automated test. Với tác vụ UI có thể dùng hình minh họa và checklist người dùng thực hiện, nhưng nên có **dấu hiệu quan sát khách quan**: một trạng thái hiển thị, file được tạo, record tồn tại hoặc API trả schema. Những chỗ có thể kiểm tự động nên cân nhắc biến thành assertions để chống drift.

## 11. Ví dụ có thể kiểm chứng cần những thành phần nào?

Một ví dụ kiểm chứng tốt phải tạo đủ điều kiện để người khác **lặp lại phép kiểm và biết khi nào nó thất bại**. Một lời khẳng định “đã chạy trên máy tác giả” thiếu input, môi trường và kết quả không tạo được bằng chứng tái lập.

### 11.1. Sáu thành phần cơ bản

1. **Mục tiêu:** kiểm hành vi gì? Ví dụ “thêm task giữ ID duy nhất”.
2. **Môi trường:** phiên bản Python/OS/dependency và cách chuẩn bị.
3. **Dữ liệu đầu vào:** fixture, file, tham số hoặc trạng thái ban đầu.
4. **Thao tác thực thi:** lệnh, endpoint hoặc hàm được gọi.
5. **Kết quả mong đợi:** output, trạng thái mới, exception và mã thoát.
6. **Cách xác nhận:** assertion, test command, so sánh dữ liệu hoặc dấu hiệu quan sát có thể kiểm.

Một ví dụ dùng network còn phải mô tả quyền/API sandbox, credentials giả, timeout và khả năng dịch vụ thay đổi.

### 11.2. Ví dụ chạy được khác đoạn giả mã

**Giả mã** hữu ích khi truyền thuật toán:

~~~text
FUNCTION add_task(tasks, title):
    validate title
    choose unused identifier
    append task
    return new task list
~~~

Nó không có syntax của một ngôn ngữ cụ thể để chạy trực tiếp. Hãy ghi **pseudocode**, không đặt trong trang như “copy và chạy bằng Python”.

**Code chạy được** cần import, scope, kiểu, dữ liệu ban đầu và output/hậu điều kiện nhất quán. Nếu snippet phụ thuộc file khác, chỉ rõ file nào và cung cấp nội dung/cách lấy đã kiểm.

### 11.3. Đầu ra ổn định và đầu ra biến đổi

Dữ liệu như timestamp, generated UUID, đường dẫn tạm, process ID, port hoặc thứ tự từ xử lý đồng thời có thể thay đổi giữa các lần chạy.

Đừng viết:

~~~text
Mỗi lần chạy chắc chắn trả id = 5271
~~~

nếu ID phụ thuộc database đã có bao nhiêu bản ghi. Thay vào đó kiểm **tính chất**:

~~~python
assert isinstance(new_task["id"], int)
assert new_task["id"] > 0
assert new_task["completed"] is False
~~~

Hoặc tạo fixture mới hoàn toàn để ID được xác định bởi dữ liệu đã quy định, nếu hệ cho phép.

### 11.4. Môi trường cô lập

Một ví dụ nên tránh sửa dữ liệu người dùng thật. Có thể dùng:

- Hàm thuần hoặc kho dữ liệu in-memory.
- Thư mục tạm riêng.
- Database thử nghiệm được tạo mới và xóa theo policy.
- Docker/container sandbox được cấu hình đúng.
- Mock/fake cho API ngoài khi đang dạy hành vi cục bộ.

Cô lập giúp tái lập và giảm rủi ro; nhưng test bằng fake **không chứng minh** hệ ngoài thật có cùng hành vi.

### 11.5. Ví dụ phải kiểm cả đường sai

Nếu hàm yêu cầu title không rỗng, cần test cả “Học SQL” và title chỉ có whitespace. Nếu hàm đánh dấu task theo ID, test ID tồn tại và ID không tồn tại. Một example chỉ chạy happy path dễ che **hợp đồng đầu vào** quan trọng.

### 11.6. Tính xác định và tính thực tế

Để có output lặp lại, có thể seed random, dùng fake clock, timezone rõ, dữ liệu cố định. Nhưng nếu software thật phụ thuộc network hoặc concurrency, ví dụ cần nói rõ **những giả định đang được thay thế**, tránh nhầm unit test với cam kết end-to-end.

### 11.7. Bằng chứng đến từ đâu?

Có ít nhất ba cấp:

- **Có thể đọc để tự suy luận:** code/logic và expected result rõ; chưa có bằng chứng chạy máy.
- **Có thể thực thi:** snippet, fixtures, lệnh test đã nêu đầy đủ, người đọc có thể chạy.
- **Đã được kiểm chứng trong pipeline:** một CI job chạy ở môi trường xác định và ghi kết quả, gắn với commit/version.

Bài học có thể đưa một ví dụ **được thiết kế để chạy** mà không khẳng định nó đã được CI chạy trong môi trường hiện tại. Ngôn từ ấy giúp tài liệu trung thực.

## 12. Xây một ví dụ Python tự chứa cho TaskBox

Ta xây **lõi xử lý trong bộ nhớ**, không có CLI, database, network hoặc filesystem. Tách phần này khỏi lưu bền giúp tập trung vào hợp đồng dữ liệu và kiểm thử xác định.

### 12.1. Đặc tả hàm

Dữ liệu đầu vào là danh sách task đã hợp lệ:

~~~text
Task:
  id         số nguyên dương, duy nhất
  title      chuỗi không rỗng, dài tối đa 120 ký tự sau trim
  completed  boolean

add_task(tasks, title):
  -> một danh sách mới gồm các task cũ và task mới
  -> title được trim, ID = max(ID hiện có) + 1
  -> title trắng/rỗng hoặc >120 ký tự: ValueError
  -> không thay đổi danh sách input

complete_task(tasks, task_id):
  -> một danh sách mới với task tương ứng completed=True
  -> task_id không phải int dương: ValueError
  -> ID không tồn tại: KeyError
  -> không thay đổi danh sách input
~~~

Đây là hợp đồng **chỉ dành cho môi trường đơn luồng/in-memory**, giả định danh sách ban đầu có schema và ID đúng. ID max+1 không phù hợp để nhiều tiến trình ghi cùng DB nếu không có transaction/uniqueness được đảm bảo tại storage.

### 12.2. File nguồn hoàn chỉnh: task_core.py

Người học có thể tạo **file demo riêng** tên `task_core.py` với đoạn sau:

~~~python
from typing import TypedDict


class Task(TypedDict):
    id: int
    title: str
    completed: bool


def add_task(tasks: list[Task], title: str) -> list[Task]:
    """
    Tạo danh sách mới chứa một task chưa hoàn thành.

    >>> add_task([], "  Học SQL  ")
    [{'id': 1, 'title': 'Học SQL', 'completed': False}]
    >>> add_task([{'id': 4, 'title': 'A', 'completed': True}], 'B')
    [{'id': 4, 'title': 'A', 'completed': True}, {'id': 5, 'title': 'B', 'completed': False}]
    >>> add_task([], '  ')
    Traceback (most recent call last):
    ...
    ValueError: title must not be blank
    """
    if not isinstance(title, str):
        raise TypeError("title must be a string")

    clean_title = title.strip()
    if not clean_title:
        raise ValueError("title must not be blank")
    if len(clean_title) > 120:
        raise ValueError("title exceeds 120 characters")

    next_id = max((task["id"] for task in tasks), default=0) + 1

    # Sao chép để caller không thấy input bị thay đổi.
    result = [dict(task) for task in tasks]
    result.append({
        "id": next_id,
        "title": clean_title,
        "completed": False,
    })
    return result


def complete_task(tasks: list[Task], task_id: int) -> list[Task]:
    """
    Đánh dấu một task hoàn thành mà không sửa input.

    >>> complete_task([{'id': 1, 'title': 'Học SQL', 'completed': False}], 1)
    [{'id': 1, 'title': 'Học SQL', 'completed': True}]
    >>> complete_task([], 99)
    Traceback (most recent call last):
    ...
    KeyError: 99
    """
    if type(task_id) is not int or task_id <= 0:
        raise ValueError("task_id must be a positive integer")
    if not any(task["id"] == task_id for task in tasks):
        raise KeyError(task_id)

    return [
        {**task, "completed": True}
        if task["id"] == task_id
        else dict(task)
        for task in tasks
    ]
~~~

Cú pháp typing dùng Python 3.9+ cho `list[Task]`; ở đây chọn **Python 3.11+** làm môi trường tài liệu để nhất quán với ví dụ. Code không ghi file nên lời hứa dữ liệu “bền qua restart” **không thuộc phạm vi** ví dụ này.

### 12.3. Input và expected output xác định

~~~python
from task_core import add_task, complete_task

initial = []
after_add = add_task(initial, "  Học SQL  ")
after_done = complete_task(after_add, 1)

assert initial == []
assert after_add == [
    {"id": 1, "title": "Học SQL", "completed": False}
]
assert after_done == [
    {"id": 1, "title": "Học SQL", "completed": True}
]

print(after_done)
~~~

Kết quả dự kiến:

~~~text
[{'id': 1, 'title': 'Học SQL', 'completed': True}]
~~~

Đây là ví dụ tự chứa ở mức logic nếu file `task_core.py` ở cùng thư mục import. Không yêu cầu database hoặc internet; nếu chạy trong thư mục khác cần cấu hình đường import phù hợp.

### 12.4. Những điều đoạn code cố ý không xử lý

- Danh sách input ban đầu bị sai schema hoặc trùng ID.
- Overflow số nguyên trên nền lưu trữ giới hạn kiểu ID.
- Đồng thời hoặc nhiều tiến trình.
- Lưu dữ liệu và crash recovery.
- Định dạng JSON trên đĩa.
- Phân quyền người dùng.
- Hiệu năng khi danh sách rất lớn.
- Chuẩn Unicode/locale cho phép đếm “120 ký tự”.

Đặt **Non-goals** rõ để người đọc không suy snippet demo thành thiết kế production.

### 12.5. Độ phức tạp của ví dụ

`add_task` tìm max ID và sao chép danh sách n phần tử nên có chi phí \(O(n)\) thời gian và \(O(n)\) bộ nhớ bổ sung theo mô hình thông thường. `complete_task` kiểm tồn tại rồi sao chép n phần tử, cũng là \(O(n)\) thời gian/bộ nhớ.

Nếu hệ có hàng triệu task và nhiều thao tác theo ID, có thể chọn map/index hoặc database để đáp ứng workload; **đừng đặt chữ “nhanh” trong reference nếu không định nghĩa miền và phép đo**.

### 12.6. Bất biến và ranh giới hàm thuần

Các hàm trên trả danh sách mới và **không mutate input** theo cấu trúc dữ liệu task đã giả định. Điều này giúp dễ so sánh before/after trong test. Tuy nhiên dùng shallow copy trên dictionary chỉ đảm bảo an toàn cho schema có các giá trị primitive hiện tại; nếu sau này thêm nested mutable objects, cần xét copy semantics.

### 12.7. Khi yêu cầu thay đổi

Nếu sản phẩm muốn task có nhiều lần thử, task ID UUID, soft delete hoặc người dùng riêng, code và **đặc tả, ví dụ và test** phải đổi đồng bộ. Một design doc tốt ghi rõ thay đổi ảnh hưởng hợp đồng hiện hành ở đâu.

## 13. Doctest: tài liệu hàm có thể chạy như bài kiểm

**Doctest** trong thư viện chuẩn Python đọc một số ví dụ tương tác trong docstring hoặc tệp văn bản rồi so sánh output thực với expected output.

### 13.1. Ví dụ trong docstring

Ở `add_task`, các dòng bắt đầu bằng `>>>` mô phỏng Python interactive prompt:

~~~python
>>> add_task([], "  Học SQL  ")
[{'id': 1, 'title': 'Học SQL', 'completed': False}]
~~~

Doctest thực thi biểu thức và so sánh output dạng text theo quy tắc của doctest. Khi biểu thức ném exception, doctest có thể kiểm tên exception và phần thông báo phù hợp, với dấu `...` ở traceback được xử lý theo quy tắc nhận diện traceback của nó.

### 13.2. Lệnh chạy

Sau khi lưu đoạn code ở phần 12 vào `task_core.py`:

~~~bash
python -m doctest -v task_core.py
~~~

Kỳ vọng khi mọi ví dụ khớp: doctest báo các ví dụ được thử đều pass và tiến trình có exit code thành công. Số lượng test và format báo cáo có thể phụ thuộc phiên bản Python, nên tài liệu nên kiểm **status thành công** thay vì hardcode toàn bộ transcript của tool nếu không cần.

### 13.3. Vì sao doctest giúp chống tài liệu lỗi thời?

Khi signature hoặc output đổi, ví dụ cũ có thể fail trong pipeline. Thay vì tồn tại một đoạn docstring minh họa sai nhiều tháng, CI có thể báo ngay ở commit khiến hành vi thay đổi.

### 13.4. Giới hạn của doctest

- So khớp text có thể nhạy với whitespace, thứ tự hiển thị và representation.
- Ví dụ có random/time/network khó ổn định nếu không cố định môi trường.
- Doctest chỉ chạy những đường được viết trong ví dụ.
- Một ví dụ pass không chứng minh tất cả inputs hoặc concurrency đúng.
- Side effects có thể làm test phụ thuộc thứ tự nếu không reset trạng thái.

Với logic phức tạp, nên có **unit/property/integration tests** và dùng doctest cho ví dụ nhỏ, xác định, hỗ trợ học và tra cứu.

### 13.5. Không chỉnh output chỉ để “cho test xanh”

Nếu implementation trả hành vi ngoài hợp đồng, cần xem **code sai hay đặc tả phải đổi**. Việc cập nhật expected output để khớp bất cứ kết quả hiện tại nào mà không review semantics có thể hợp thức hóa một regression.

### 13.6. Cẩn thận với snippet không có đầy đủ phạm vi

Một doctest viết `add_task(...)` trong docstring sẽ chạy được nếu hàm tồn tại trong namespace của module theo cách doctest sử dụng. Một snippet trong Markdown dùng tên không import/chưa định nghĩa sẽ thất bại nếu copy độc lập; tài liệu phải nêu rõ import/setup.

### 13.7. Cái gì không nên là doctest?

Không nên nhúng một quy trình deploy production, xóa DB hay gọi API thanh toán thật vào doctest chỉ vì có thể gắn prompt `>>>`. Những thao tác ấy cần môi trường và quyền kiểm soát riêng, dùng integration/system tests trong sandbox thích hợp.

## 14. Unit tests và kiểm chứng bất biến

Doctest thích hợp cho các minh họa ngắn; unit tests thường dễ tổ chức kiểm **tập trường hợp và invariant** lớn hơn.

### 14.1. File test_task_core.py hoàn chỉnh

Sau khi tạo `task_core.py` như phần 12, tạo một file test trong thư mục demo:

~~~python
import unittest

from task_core import add_task, complete_task


class TaskCoreTests(unittest.TestCase):
    def test_add_to_empty_list(self):
        original = []
        result = add_task(original, "  Học SQL  ")
        self.assertEqual(original, [])
        self.assertEqual(result, [{
            "id": 1,
            "title": "Học SQL",
            "completed": False,
        }])

    def test_id_uses_max_existing_id(self):
        original = [{
            "id": 9,
            "title": "Cũ",
            "completed": True,
        }]
        result = add_task(original, "Mới")
        self.assertEqual(result[-1]["id"], 10)
        self.assertEqual(len(result), 2)

    def test_blank_title_rejected_without_mutation(self):
        original = []
        with self.assertRaises(ValueError):
            add_task(original, "   ")
        self.assertEqual(original, [])

    def test_title_max_length(self):
        self.assertEqual(len(add_task([], "X" * 120)), 1)
        with self.assertRaises(ValueError):
            add_task([], "X" * 121)

    def test_complete_is_idempotent_for_same_id(self):
        tasks = add_task([], "Học SQL")
        once = complete_task(tasks, 1)
        twice = complete_task(once, 1)
        self.assertEqual(once, twice)
        self.assertFalse(tasks[0]["completed"])

    def test_missing_id_raises_key_error(self):
        with self.assertRaises(KeyError):
            complete_task([], 99)

    def test_invalid_id_rejected(self):
        with self.assertRaises(ValueError):
            complete_task([], True)

    def test_unrelated_task_is_unchanged(self):
        tasks = add_task(add_task([], "A"), "B")
        result = complete_task(tasks, 2)
        self.assertFalse(result[0]["completed"])
        self.assertTrue(result[1]["completed"])


if __name__ == "__main__":
    unittest.main()
~~~

### 14.2. Lệnh kiểm

~~~bash
python -m unittest -v test_task_core.py
~~~

Kỳ vọng khi code/test theo các đoạn đã cung cấp: tất cả test được báo pass và exit code thành công. **Bài học mô tả cách chạy; ở quy trình tạo tài liệu này không thực thi lệnh trên máy người dùng**, nên không tuyên bố một bản CI đã chạy.

### 14.3. Test hàm không đột biến input

Test `original == []` sau khi thêm là một phép kiểm cụ thể cho lời hứa “trả danh sách mới”. Nếu chỉ kiểm result, một implementation thay input rồi trả lại có thể vô tình pass nhiều trường hợp.

### 14.4. Test hành vi lặp

Hoàn thành cùng task hai lần là idempotent theo **trạng thái completed** trong ví dụ:

\[
complete(complete(tasks,id),id)=complete(tasks,id).
\]

Bài toán thực với side effects như gửi email hoặc trừ kho cần idempotency riêng; không suy từ việc boolean đã true rằng **mọi công việc liên quan** có thể chạy lại an toàn.

### 14.5. Test đường lỗi và type conversion

Python coi `bool` là subclass của `int`; vì vậy kiểm `isinstance(True,int)` là true. Hàm dùng `type(task_id) is int` để từ chối `True` khi contract yêu cầu ID là số nguyên, không phải boolean. Đây là ví dụ **test ngữ nghĩa kiểu**, không chỉ test cú pháp.

### 14.6. Tránh khẳng định quá mức về coverage

Tám unit tests chỉ kiểm các trường hợp được viết. Chúng không chứng minh:

- Input list ban đầu không hợp lệ được xử lý đúng.
- Tính duy nhất khi hai process cùng tạo ID.
- Dữ liệu được lưu bền qua crash.
- Tính đúng nếu bộ nhớ hết.
- Hành vi của mọi chuỗi Unicode.
- Quyền truy cập và bảo mật.

Một test suite có coverage cao vẫn cần review **chất lượng assertions** và những tình huống chưa xét.

### 14.7. Kết nối code và tài liệu

Khi đổi giới hạn title từ 120 thành 200, cần cập nhật ít nhất:

- Đặc tả user/reference.
- Validation code.
- Unit tests tại các biên 200/201.
- Ví dụ input nếu dùng giới hạn cũ.
- Release/migration notes nếu thay đổi hợp đồng.

Đây chính là vai trò của ví dụ có thể kiểm chứng: làm giảm khả năng **code thay đổi nhưng người dùng tiếp tục học hành vi cũ**.

## 15. Các cấp kiểm chứng: unit, integration, contract và end-to-end

### 15.1. Unit test

Kiểm một đơn vị nhỏ trong cô lập tương đối: hàm trim title, tạo ID, chuyển completed. Chạy nhanh, phù hợp giải thích thuật toán và bất biến.

### 15.2. Integration test

Kiểm nhiều thành phần kết nối thật: TaskBox với SQLite, filesystem hoặc một service phụ thuộc được kiểm soát. Ví dụ thêm task, commit DB, đóng connection, mở lại và đọc được bản ghi. Đây là loại bằng chứng cho **lưu bền ở mức đã thử**, khác unit test in-memory.

### 15.3. Contract test

Kiểm producer/consumer hoặc client/server cùng tuân theo **giao diện đã công bố**: schema, field bắt buộc, response code, version và error semantics. Có thể sinh test từ API schema hoặc viết expectations tiêu biểu; vẫn cần kiểm ngữ nghĩa nghiệp vụ quan trọng.

### 15.4. End-to-end test

Kiểm hành trình người dùng từ UI/CLI qua nhiều thành phần tới kết quả. Dùng được cho các tác vụ sống còn nhưng thường chậm, dễ bị ảnh hưởng bởi network, thời gian và dữ liệu chia sẻ. Không nên ép mọi chi tiết nhỏ vào E2E nếu unit/integration test phù hợp hơn.

### 15.5. Property-based test

Thay vì chỉ vài input, sinh nhiều chuỗi title hợp lệ và kiểm bất biến: đầu vào không thay đổi, ID mới lớn hơn max cũ, kết quả có thêm một task chưa hoàn tất. Thuộc tính cần đúng với hợp đồng; nếu giả định input tasks đã hợp lệ, generator cũng phải tôn trọng điều đó.

### 15.6. Golden file và snapshot test

Một hệ có thể lưu output kỳ vọng vào file rồi so sánh với output mới. Hữu ích cho CLI, compiler diagnostics hoặc dữ liệu có định dạng ổn định. Rủi ro là reviewer **cập nhật snapshot một cách máy móc** khiến regression được chấp nhận. Phải review semantic diff và chuẩn hóa các trường biến động được phép.

### 15.7. Manual verification

Với UI accessibility, workflow hỗ trợ hoặc tính dễ hiểu cho người mới, có thể cần người thật thực hiện checklist. Đây cũng là một phép kiểm hợp lệ khi quy trình, môi trường và tiêu chí quan sát được ghi rõ; không được ghi “đã test” nếu chỉ dự định.

### 15.8. Mỗi lời hứa cần đúng cấp test

| Lời hứa trong tài liệu | Bằng chứng phù hợp hơn |
|---|---|
| Hàm trim title và không sửa input | Unit test/doctest |
| API trả schema đúng | Contract/integration test |
| Task còn sau restart | Integration test persistence |
| Hai client cùng ghi không trùng ID | Concurrency test + DB unique constraint |
| Retry request không tạo hai task | Idempotency/integration tests |
| Người mới dùng được UI | Usability test có đối tượng thật |
| Không mất dữ liệu khi máy tắt bất ngờ | Durability/fault-injection theo nền tảng |
| Release tương thích bản cũ | Migration/compatibility test |

**Không dùng bằng chứng ở mức yếu hơn để chứng minh một lời hứa mạnh hơn.**

## 16. Docs-as-code: tài liệu tham gia quy trình phát triển

**Docs-as-code** là cách quản lý tài liệu với một phần thực hành tương tự mã nguồn: lưu trong version control, review qua pull request, kiểm tra tự động và xuất bản có kiểm soát.

### 16.1. Một cấu trúc tham khảo

~~~text
project/
  src/
    task_core.py
  tests/
    test_task_core.py
  docs/
    index.md
    getting-started.md
    cli-reference.md
    architecture.md
    decisions/
      001-storage.md
  pyproject.toml / cấu hình build tương ứng
~~~

Cây thư mục là **ví dụ cấu trúc**, không phải yêu cầu tạo những file này trong công việc hiện tại. Tên file và vị trí có thể thay theo công nghệ, miễn người đọc tìm được thông tin và code/Docs có phiên bản tương ứng.

### 16.2. Một thay đổi code kéo theo thay đổi tài liệu

Giả sử PR đổi `add_task` để giới hạn title ở 200 thay vì 120 ký tự:

~~~text
Change request
  |
  +-- đổi validation trong code
  +-- đổi unit tests biên 120/121 → 200/201
  +-- cập nhật CLI/API reference
  +-- cập nhật tutorial nếu nhắc giới hạn cũ
  +-- xác định tương thích với dữ liệu cũ
  +-- review bởi người sở hữu hành vi
  |
  v
CI + review + merge + release docs cùng phiên bản
~~~

Nếu thiếu một mắt xích, tài liệu có thể lệch code mà không ai nhận ra cho tới khi người dùng báo lỗi.

### 16.3. Những kiểm tra CI phổ biến

| Loại kiểm | Phát hiện | Giới hạn |
|---|---|---|
| Markdown lint | Cấu trúc heading, bảng, code fence | Không chứng minh nội dung đúng |
| Spell/terminology check | Chính tả, thuật ngữ không nhất quán | Có false positive tên riêng |
| Link check | Liên kết hỏng, anchor lỗi | Site ngoài có thể chặn hoặc không ổn định |
| Snippet execution | Code block được chỉ định có chạy | Không tự kiểm mọi giả định |
| Doctest | Output trong docstring khớp code | Nhạy output text |
| Unit/integration test | Hành vi và bất biến cụ thể | Chỉ các ca được viết |
| API/schema validation | Contract fields/methods | Có thể không kiểm logic nghiệp vụ |
| Docs build | Site sinh được, menu/link nội bộ | Chưa chứng minh dễ hiểu |
| Accessibility checks | Một số vấn đề accessibility tự động | Cần kiểm thủ công bổ sung |

### 16.4. Vì sao chỉ lint không đủ?

Một Markdown đẹp không làm code snippet đúng. Một code snippet chạy được cũng có thể hướng dẫn người dùng làm việc nguy hiểm. **Kiểm tra hình thức, hành vi và nghiệp vụ là ba lớp khác nhau**.

### 16.5. Phân biệt lệnh kiểm với lệnh có side effect

Một số tài liệu chứa:

~~~bash
python -m doctest -v task_core.py
python -m unittest -v test_task_core.py
~~~

Đây là lệnh tương đối an toàn với ví dụ in-memory, nếu file người đọc đã tạo theo bài. Nhưng docs thực có thể chứa `rm -rf`, lệnh migration hoặc deploy production; không tự trích mọi code block rồi thực thi trong CI. Cần **đánh dấu snippet nào được phép test**, chạy trong sandbox và dùng allowlist.

### 16.6. Nguồn duy nhất cho code snippet khi có thể

Một đoạn code có thể được:

1. **Viết tay trong Markdown** rồi đồng bộ bằng review/test; đơn giản nhưng dễ lệch.
2. **Trích từ file test/source thật** bằng công cụ docs hỗ trợ; ít duplication nhưng cần bảo đảm phần trích vẫn có context.
3. **Sinh reference từ schema/type signatures**; dễ cập nhật hình thức nhưng thiếu diễn giải “vì sao”.
4. **Dùng doctest** để kết hợp chú giải và ví dụ chạy ngay trong docstring.

Không có một cách đúng mọi lúc. Mục tiêu là có **owner và đường phát hiện drift**.

### 16.7. Code fences không tự chạy

Khối:

~~~~markdown
~~~python
print("xin chào")
~~~
~~~~

là biểu diễn source, không phải một phép kiểm tự động chỉ vì Markdown renderer tô màu cú pháp. Muốn chạy cần test runner/extractor có kiểm soát, hoặc dẫn tới file có tests. Ví dụ có lệnh minh họa không phải bằng chứng nó đã được thực thi.

### 16.8. Không biến mọi file tài liệu thành kiểm tra nặng

Quick start chủ yếu cần xác thực lệnh và kết quả. Design doc có thể cần review kiến trúc/ADR và integration evidence hơn là chạy mọi bảng Markdown như code. Độ tự động hóa nên theo **mức rủi ro và khả năng kiểm chứng**, không phải mục tiêu “100% tài liệu đều có lệnh chạy”.

### 16.9. Pipeline phải xét môi trường

Test code snippet Linux shell không nên được tuyên bố hỗ trợ Windows nếu chưa có pipeline tương ứng. Nếu môi trường bắt buộc Docker/Postgres, cần version image, seed, cleanup và thời gian chạy hợp lý; network-based checks cần phân biệt lỗi hệ ngoài với lỗi tài liệu.

### 16.10. Không che thất bại CI

Nếu code example không còn chạy vì API đổi, cần sửa code hoặc docs có review. Bỏ qua lỗi bằng “continue-on-error” vĩnh viễn có thể khiến CI xanh trong khi tài liệu sai. Có thể tạm phân loại **known issue** với owner/deadline nếu cần, nhưng không gọi nó là pass.

## 17. Tái lập ví dụ trong các môi trường khác nhau

### 17.1. Xác định phiên bản chính xác

“Cài Python” chưa đủ nếu code dùng syntax khác nhau giữa phiên bản. Hãy nêu baseline được hỗ trợ (ví dụ Python 3.11+) và ghi rõ dependency nếu có. Với ví dụ chỉ dùng standard library, nói vậy để người đọc không tự cài thêm package vô ích.

### 17.2. Kích thước đầu vào và trạng thái khởi tạo

Một bài nói “task mới có ID=1” chỉ xác định nếu kho dữ liệu **ban đầu rỗng** và thuật toán cấp ID được quy định. Nếu dùng database thật, test nên tạo namespace/tables riêng và xóa theo policy sau khi xong; không dùng production DB giả định rỗng.

### 17.3. Random seed

Với ví dụ random:

~~~python
import random

generator = random.Random(12345)
values = [generator.randint(1, 10) for _ in range(4)]
assert len(values) == 4
assert all(1 <= x <= 10 for x in values)
~~~

Seed cố định giúp lặp lại một luồng pseudo-random trong môi trường tương thích, nhưng **không biến random thành cơ chế mật mã**, và không nhất thiết bảo đảm output ổn định giữa mọi thuật toán/thư viện/version. Nếu mục đích là test property, thường nên assert miền giá trị thay vì hardcode một danh sách tùy ý.

### 17.4. Clock cố định

Code tạo timestamp bằng đồng hồ hiện tại có output khác nhau mỗi lần chạy. Có thể **inject clock** vào hàm:

~~~python
from datetime import datetime, timezone


def create_timestamp(clock) -> str:
    return clock().isoformat()


def fixed_clock():
    return datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)


assert create_timestamp(fixed_clock) == "2026-01-01T00:00:00+00:00"
~~~

Như vậy ví dụ có expected output xác định. Với hệ thật, cần quy định timezone, clock skew và thời điểm ghi nhận đúng nghiệp vụ.

### 17.5. Network và dependency bên ngoài

Một ví dụ gọi một API công cộng có thể fail do DNS, auth, network policy hoặc service thay đổi. Nếu mục tiêu dạy format request, có thể dùng mock hoặc sample response **gắn nhãn minh họa**. Nếu muốn chứng minh tích hợp thật, chạy test với sandbox được cấp quyền và ghi môi trường/timestamp/phiên bản.

### 17.6. Filesystem và đường dẫn

Ví dụ tạo file nên dùng thư mục tạm, không ghi đè file hiện có:

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as directory:
    target = Path(directory) / "task_demo.txt"
    target.write_text("Học SQL\n", encoding="utf-8")
    assert target.read_text(encoding="utf-8") == "Học SQL\n"
~~~

Ví dụ này minh họa filesystem với cleanup khi thoát context. Nó không chứng minh an toàn qua crash/mất điện hoặc nhiều tiến trình ghi đồng thời.

### 17.7. OS và shell khác nhau

Trên PowerShell, cách khai báo biến môi trường và một số cú pháp pipe/quote khác POSIX. Một tài liệu hỗ trợ đa hệ phải **nêu rõ shell đang dùng** hoặc cung cấp các bản lệnh đã được thử, thay vì lẫn cú pháp rồi kết luận “copy vào terminal bất kỳ”.

### 17.8. Locale, encoding và byte order

Output có dấu tiếng Việt cần kiểm encoding UTF-8. Số thập phân, ngày tháng và dấu phân cách phụ thuộc locale nếu dùng formatting theo hệ. Ví dụ nhị phân cần nêu endian và đơn vị bytes; không được so screenshot khiến parser sai vẫn “trông giống”.

### 17.9. Concurrency và dữ liệu bất định

Nếu tác vụ chạy song song, thứ tự output có thể biến đổi hợp lệ. Thay vì assert một thứ tự ngẫu nhiên, test **tập kết quả hoặc ordering contract thật**. Nếu đã hứa FIFO trong một phạm vi, cần thiết kế test thể hiện phạm vi đó, không chỉ chạy một worker.

### 17.10. Bảng nguồn gây không tái lập

| Nguồn | Vấn đề | Kỹ thuật giảm |
|---|---|---|
| Phiên bản runtime | Syntax/API khác | Nêu baseline và test matrix |
| Dữ liệu cũ | ID thay đổi | Seed/isolated database |
| Đồng hồ hệ thống | Timestamp thay đổi | Inject/freeze clock |
| Randomness | Output thay | Fixed seed/property assertion |
| Mạng/API | Timeout và version | Mock hoặc sandbox integration test |
| Filesystem | Quyền/đường dẫn | TemporaryDirectory, path rõ |
| Locale/encoding | Ngày và văn bản khác | UTF-8, format cụ thể |
| Nhiều thread | Thứ tự bất định | Assertions theo invariant |
| Secrets/quyền | Thiếu credentials | Sandbox credentials qua secret management |
| Cache | Kết quả cũ | Reset hoặc scope cache rõ |

## 18. Bảo mật và quyền riêng tư trong tài liệu

### 18.1. Tài liệu có thể tạo rủi ro thật

Một lệnh trong tài liệu có thể được người đọc copy trên máy production; một token mẫu vô tình là credential thật; một screenshot hiển thị email khách hàng. Do đó **nội dung hướng dẫn là một phần của bề mặt vận hành và bảo mật**.

### 18.2. Không đặt secret thật vào code block

Dùng placeholder rõ:

~~~http
Authorization: Bearer <sandbox-token>
~~~

Không sao chép API key từ log production vào tài liệu hay issue. Nếu chương trình yêu cầu secret, hướng dẫn lấy qua công cụ được tổ chức cho phép hoặc biến môi trường/secret manager thích hợp, và cảnh báo không commit secret vào Git.

### 18.3. Lệnh phá hủy cần điều kiện rõ

Không viết “dọn môi trường bằng cách xóa toàn bộ thư mục” nếu người đọc có thể đang ở nơi chứa dữ liệu thật. Với migration hay thao tác xóa, nêu:

- Phạm vi ảnh hưởng.
- Cách preview/dry-run khi có.
- Backup và restore.
- Quyền cần thiết.
- Thời điểm phù hợp, downtime và rủi ro.
- Điều kiện xác nhận kết quả.

Nếu không thể đảm bảo an toàn, nên đặt lệnh trong runbook có phê duyệt, không trong tutorial công cộng.

### 18.4. Dữ liệu mẫu phải giả

Sử dụng miền ví dụ như `example.test`, tên/ID không đại diện cho cá nhân thật, dữ liệu tài chính không thật, account sandbox. Khi copy payload từ hệ thật để debug, cần ẩn dữ liệu cá nhân và secrets trước khi đưa vào tài liệu.

### 18.5. Phân quyền không được suy từ ví dụ thành công

Một ví dụ API trả 200 với token admin không chứng minh người dùng thường có quyền tương tự. Tài liệu cần ghi **vai trò/permission** cho từng thao tác và kết quả khi thiếu quyền, tránh khuyến nghị cấp quyền rộng không cần thiết.

### 18.6. Giới hạn độ chính xác của sơ đồ bảo mật

Một sơ đồ mạng không ghi ranh giới tin cậy, luồng dữ liệu nhạy cảm hoặc mã hóa có thể gây ảo giác an toàn. Design doc của tính năng quan trọng nên có **threat model, data classification, trust boundaries, logging/retention** ở mức phù hợp.

### 18.7. Code example cũng có thể sai về bảo mật

Một snippet nói “để đơn giản, bỏ qua certificate validation” hoặc ghi token ra log có thể bị sao chép vào production. Nên ưu tiên mẫu **safe by default**, hoặc ghi rất rõ điều kiện demo không được dùng trong thực tế. Không dạy người mới bỏ qua cơ chế bảo vệ chỉ để lệnh “chạy được”.

### 18.8. Kiểm thử không có nghĩa được gọi hệ thật tùy ý

Một integration test nên chạy trên môi trường thử được cấp quyền, không gọi dịch vụ của bên thứ ba hoặc khách hàng khi chưa được phép. CI cần giới hạn side effects, dữ liệu và quyền của test credentials.

## 19. Khả năng tiếp cận, ngôn ngữ và thiết kế thông tin

### 19.1. Hệ thống heading theo cấu trúc

Dùng một H1 cho tiêu đề bài và các H2/H3 theo thứ bậc. Trình đọc màn hình và mục lục cần cấu trúc này. Đừng dùng số lượng dấu # chỉ để làm chữ to/nhỏ; bố cục là một phần của semantics.

### 19.2. Mỗi hình cần giải thích bằng chữ

Một sơ đồ hệ thống có thể có mũi tên và màu sắc; người không nhìn được hình vẫn cần đoạn văn mô tả thành phần/luồng quan trọng. Nếu sơ đồ là nguồn chính của một quyết định, có thể thêm bảng trạng thái, tiền điều kiện và failure modes.

### 19.3. Tránh liên kết mơ hồ

“Xem tại đây” không nói đích. “Xem tài liệu tham chiếu lệnh TaskBox” hữu ích hơn cho tìm kiếm và screen reader. Với link nội bộ, check anchor khi đổi heading để tránh 404.

### 19.4. Thuật ngữ nhất quán

Một khái niệm như “công việc”/“task”, “hoàn tất”/“completed”, “mã định danh”/“ID” nên được chọn và dùng nhất quán. Có thể giới thiệu tiếng Anh lần đầu trong ngoặc để giúp người học tra cứu.

### 19.5. Viết văn bản có thể quét nhanh

Đặt kết luận hoặc tác vụ gần đầu mục, dùng heading mô tả, bảng cho dữ liệu so sánh, code block cho lệnh và callout cảnh báo khi thực sự có rủi ro. Không cần làm mọi câu thành bullet; ưu tiên đoạn văn ngắn và cấu trúc giúp định hướng.

### 19.6. Tài liệu đa ngôn ngữ

Nếu hỗ trợ tiếng Việt và tiếng Anh, phải xác định **nguồn sự thật**, version và người chịu trách nhiệm đồng bộ. Không dịch tên flag hoặc JSON field tùy ý; dịch phần giải thích nhưng giữ cú pháp API/CLI nguyên văn.

### 19.7. Accessibility của code block

Nêu ngôn ngữ code đúng để tô cú pháp, không thêm prompt vào nội dung cần copy nếu không cần, tránh dòng quá dài, và ghi rõ khi output chỉ là mẫu. Không chỉ biểu diễn lỗi bằng chữ màu đỏ; hãy có mã và thông điệp để người đọc hiểu qua văn bản.

## 20. Bảo trì tài liệu: owner, version, review và vòng đời

### 20.1. Tài liệu là một phần của thay đổi

Khi code thay signature, thông báo lỗi, điều kiện mặc định hoặc quyền, cần cập nhật docs và tests trong cùng luồng review. Không để tài liệu “sẽ cập nhật sau” kéo dài mà không có owner.

### 20.2. Owner rõ ràng

Một trang cần có nhóm/người chịu trách nhiệm theo quy ước dự án, không nhất thiết phải ghi thông tin cá nhân công khai. Reviewer nên biết ai xác nhận API semantics, kiến trúc và vận hành.

### 20.3. Versioning

Có hai chiến lược phổ biến:

- **Docs theo release:** tài liệu v1, v2 tách rõ để người dùng phiên bản cũ không bị hướng dẫn sai.
- **Docs theo nhánh hiện tại:** cập nhật liên tục cho sản phẩm luôn triển khai một phiên bản chính.

Có thể kết hợp: giữ archive các phiên bản được hỗ trợ, còn trang mặc định trỏ latest. Cần tránh link cũ tự động chuyển sang nội dung không tương thích.

### 20.4. Deprecation

Khi một lệnh/API bị thay, thông báo cần ghi:

- Phiên bản bắt đầu deprecate.
- Phương án thay thế.
- Hành vi cũ sẽ còn hỗ trợ đến khi nào (nếu đã quyết định).
- Hướng migration.
- Kết quả/lỗi của lệnh cũ ở các phiên bản liên quan.

Không tự bịa ngày ngừng hỗ trợ khi chưa có quyết định.

### 20.5. Review theo hai chiều

**Technical review:** hành vi/syntax/schema/architecture/limits đúng không?

**User review:** người đọc mục tiêu có tìm thấy, hiểu và tự làm được không?

Một kỹ sư hiểu code có thể bỏ qua nhiều bước “hiển nhiên” mà người mới không biết; usability review hoặc thử nghiệm với người mới giúp tìm khoảng trống ấy.

### 20.6. Dữ liệu kiểm chứng gắn với commit

Nếu một CI job đã chạy doctest/unittest, có thể lưu report gắn với commit hash và môi trường. Đừng tuyên bố “đã được kiểm chứng” chỉ vì có code block; cần **bằng chứng thực thi hoặc quy trình kiểm thực tế**. Một bản report cũ không chứng minh release mới còn khớp.

### 20.7. Nội dung lỗi thời cần được nhận diện

Một trang không còn đúng có thể được:

- Cập nhật.
- Đánh dấu obsolete/superseded, liên kết tới phương án mới.
- Archive có cảnh báo phiên bản.
- Loại khỏi điều hướng mặc định khi không còn áp dụng.

Không âm thầm xóa ADR lịch sử quan trọng khi hệ thống thay đổi, vì nó giữ lý do quyết định.

### 20.8. Quy trình tài liệu khi xảy ra incident

Sau sự cố, runbook/troubleshooting cần được cập nhật theo sự thật đã xác minh: triệu chứng, dấu hiệu quan sát, cách giảm tác động và điều không nên làm. Không viết runbook dựa trên giả thuyết chưa kiểm mà thiếu nhãn.

### 20.9. Đo chất lượng thực tế

Các chỉ số tham khảo:

- Người mới hoàn thành quick start với tỷ lệ và thời gian nào.
- Tỷ lệ failed snippets/link checks.
- Số support tickets do thiếu hướng dẫn.
- Tuổi kể từ lần review cuối cho trang quan trọng.
- Độ phủ của lỗi phổ biến trong troubleshooting.
- Số thay đổi API không có cập nhật docs.
- Tỷ lệ điều kiện đã hứa có test/verification tương ứng.

Không dùng riêng độ dài trang hoặc số page views làm thước đo độ đúng. Một trang nhiều lượt xem có thể vì **người đọc liên tục gặp lỗi**.

### 20.10. Quy trình review gợi ý

~~~text
Phát hiện nhu cầu thay đổi
     |
Định nghĩa người đọc và mục tiêu
     |
Chỉnh code, spec và docs liên quan
     |
Tạo/cập nhật ví dụ và tests
     |
Chạy kiểm tự động theo phạm vi
     |
Technical + usability review
     |
Merge/release theo version
     |
Đo lỗi/feedback và cập nhật
~~~

Đây là vòng lặp phát triển có bằng chứng, không phải nhiệm vụ viết Markdown chỉ một lần.

## 21. Case study: bộ tài liệu cho TaskBox từ góc nhìn ba đối tượng

Ta gom những ý tưởng đã học thành một **gói tài liệu nhỏ**. TaskBox ở đây vẫn là sản phẩm **giả định**, còn lõi Python ở phần 12 là đoạn có thể tự sao chép ra file demo.

### 21.1. User story và acceptance criteria

**User story:** “Là người dùng mới, tôi muốn thêm một công việc và đánh dấu hoàn thành để tự theo dõi việc học hằng ngày.”

**Acceptance criteria:**

1. Nhập title hợp lệ tạo ra một task có ID dương, completed=false.
2. Title được trim hai đầu trước khi lưu.
3. Title rỗng hoặc chỉ whitespace bị từ chối.
4. Yêu cầu hoàn thành ID tồn tại trả task có completed=true.
5. ID không tồn tại trả lỗi, không tạo task mới.
6. Các tác vụ trước đó không bị thay đổi ngoài phần được yêu cầu.

Các điều kiện này thuộc **lõi xử lý in-memory**; yêu cầu lưu bền qua restart phải có phần thiết kế/test khác.

### 21.2. Trang hướng dẫn sử dụng: quick start

~~~markdown
# Bắt đầu với lõi TaskBox

Áp dụng cho ví dụ Python 3.11+ trong thư mục demo riêng.

## Chuẩn bị

Tạo task_core.py từ đoạn mã được cung cấp trong hướng dẫn.
Không dùng dữ liệu thật hoặc thông tin nhạy cảm.

## Thực hiện

Mở Python trong cùng thư mục và chạy:

    from task_core import add_task, complete_task
    tasks = add_task([], "Học SQL")
    print(tasks)
    done = complete_task(tasks, 1)
    print(done)

## Kết quả mong đợi

- tasks chứa một task có id=1, completed=False.
- done chứa cùng task, completed=True.
- tasks ban đầu không bị sửa.

## Nếu gặp lỗi

- ModuleNotFoundError: kiểm thư mục chứa task_core.py.
- ValueError title: dùng chuỗi không chỉ có khoảng trắng.
- KeyError ID: kiểm ID thật tồn tại trong danh sách.
~~~

Đây là **nội dung hướng dẫn minh họa** có thể được gắn với source/fixtures, không phải tài liệu CLI mà TaskBox đã triển khai.

### 21.3. Trang thiết kế: logic nghiệp vụ và storage adapter

~~~markdown
# Design: TaskBox core và lưu dữ liệu

Status: Proposed cho application hoàn chỉnh.
Implemented trong ví dụ: hai hàm thuần in-memory.

Goals:
- Lõi xử lý nhận danh sách task và trả bản mới.
- Validation title và ID được tách khỏi I/O.

Non-goals của ví dụ:
- Persist file/DB, đa người dùng, đồng thời, auth.

Invariants:
- ID của task mới lớn hơn ID hiện có.
- completed là boolean.
- Input được giữ nguyên theo dữ liệu primitive hiện tại.

Options cho storage tương lai:
- JSON file: phù hợp demo nhỏ offline.
- SQLite: phù hợp khi cần transaction/query.

Risk:
- max(ID)+1 không đủ an toàn cho concurrent writes.
- Nếu nested mutable data xuất hiện, shallow copy cần xem lại.
~~~

Đoạn này giúp maintainer không suy “đã kiểm chứng lưu bền” từ unit tests in-memory.

### 21.4. Trang ví dụ kiểm chứng

~~~text
Preconditions:
  Python 3.11+; tạo task_core.py và test_task_core.py theo bài.

Action:
  python -m doctest -v task_core.py
  python -m unittest -v test_task_core.py

Expected:
  các doctest và unit tests đạt, exit code 0.

Assertions đáng chú ý:
  add_task không mutate input;
  ID mới là max+1 trong phạm vi demo;
  title trắng bị reject;
  complete_task cùng ID lặp lại cho cùng trạng thái;
  KeyError khi ID không có.

Limit:
  không kiểm persistence, API server, multi-process hoặc security.
~~~

Đây là hướng dẫn **cách kiểm**, không phải báo cáo đã chạy trong môi trường xây dựng bài viết. Khi pipeline có log test gắn commit, mới có thêm bằng chứng chạy.

### 21.5. Một bảng truy vết requirement → design → evidence

| Yêu cầu | Tài liệu sử dụng | Quyết định/thiết kế | Bằng chứng |
|---|---|---|---|
| Thêm task | Quick start hướng dẫn call add_task | Core API và title normalization | doctest + test_add_to_empty_list |
| Không sửa input | Mô tả danh sách mới | Immutable-style transformation | test kiểm original vẫn rỗng |
| ID hợp lệ | Tài liệu nêu ID của task mới | max ID + 1 trong phạm vi demo | test_id_uses_max_existing_id |
| Reject title trắng | Hướng dẫn lỗi ValueError | Điều kiện clean_title không rỗng | test_blank_title_rejected_without_mutation |
| Complete task | Hướng dẫn complete_task | Đổi completed ở bản copy | test_complete_is_idempotent_for_same_id |
| Lưu qua restart | Chưa được tuyên bố trong quick start | Storage adapter mới chỉ đề xuất | Chưa có integration test; phải làm trước khi hứa |

Bảng này giúp phân biệt **đã hỗ trợ, đang đề xuất và chưa có chứng cứ**. Đây là cách làm tài liệu có thể bảo vệ khi review.

### 21.6. Khi hệ thống phát triển lên multi-user

Giả sử TaskBox v2 thêm web API và database, các thay đổi cần phản ánh:

- User docs: xác thực, URL, request, retry, xử lý lỗi, điều kiện hoàn tất.
- Design docs: mô hình multi-tenant, transaction, ID generation, consistency, phân quyền.
- ADR: vì sao chuyển storage, cách migration dữ liệu v1 và rủi ro rollback.
- Examples: API sandbox và contract tests; không dùng token thật.
- CI: test concurrency/DB/permissions đúng mức.
- Release notes: đường chuyển đổi và thay đổi phá tương thích.

Không thể chỉ cập nhật screenshot UI mà bỏ qua mô hình dữ liệu và API semantics.

### 21.7. Trường hợp khác biệt giữa tài liệu và code

Nếu docs nói `complete_task` trả về chính danh sách input đã mutate nhưng code thật trả **danh sách mới**, người dùng có thể làm:

~~~python
tasks = add_task([], "A")
complete_task(tasks, 1)  # Giá trị trả về bị bỏ qua.
assert tasks[0]["completed"] is False
~~~

Kết quả này đúng theo **hợp đồng không mutate** của code; tài liệu cũ là sai. Cần sửa docs hoặc thay contract có review, không xóa assertion để che sự khác biệt.

### 21.8. Sửa một ví dụ mà không sửa design doc có thể vẫn sai

Nếu code đổi sang `add_task` tạo UUID và unit test cập nhật, một ADR vẫn nói “ID=max+1” sẽ trở thành thông tin sai cho maintainer. Vì vậy code examples, reference, design rationale và release docs cần có **đường truy vết ảnh hưởng**.

### 21.9. Sơ đồ vòng đời tài liệu theo tính năng

~~~text
Requirement
    |
    +--> User task → How-to / tutorial
    |
    +--> Design constraints → ADR / architecture / API spec
    |
    +--> Acceptance criteria → Tests / examples
    |
    v
Implement → Review → Verify → Release → Observe → Change
    ^                                             |
    +---------------------------------------------+
~~~

Không phải mọi tài liệu sinh ra cùng lúc, nhưng khi tính năng đi vào sử dụng, những lời hứa quan trọng phải có nơi **được diễn đạt, kiểm tra và cập nhật**.

## 22. Bằng chứng kiểm chứng: phân biệt mức độ chắc chắn

### 22.1. “Có ví dụ” không tương đương “đã thử”

Một trang code có thể không chạy do thiếu import; một output có thể chỉ được tác giả viết theo tưởng tượng. Cần đánh dấu rõ:

- **Ví dụ minh họa:** mô tả cách dùng/ý tưởng, chưa kiểm chạy.
- **Ví dụ có thể chạy:** cung cấp đầy đủ code, phụ thuộc, cách chạy và expected behavior.
- **Ví dụ đã chạy và ghi nhận:** có bằng chứng thực thi theo commit/version/môi trường.
- **Tính chất được chứng minh bằng lập luận:** có tiền đề và chuỗi suy luận, khác test thực nghiệm.

### 22.2. Ví dụ nào phù hợp với kiểm toán?

Nếu cần chứng minh một cấu hình bảo mật được bật, snippet cấu hình là chưa đủ; phải kiểm **trạng thái triển khai thật**, version, log hoặc cơ chế test phù hợp. Nếu cần chứng minh một API không trả dữ liệu của user khác, phải có **authorization tests và review trust boundaries**, không chỉ một response mẫu.

### 22.3. Mối quan hệ giữa spec và oracle

**Test oracle** là cách xác định expected result. Nó có thể đến từ đặc tả, công thức, model độc lập, dữ liệu đã kiểm duyệt, invariant hoặc human review.

Nếu expected output được copy trực tiếp từ **hành vi lỗi hiện tại**, test có thể hợp thức hóa regression. Cần giữ nguồn của expected behavior tách khỏi implementation khi thích hợp.

### 22.4. Expected output biến đổi

Với output có ID/time/random, nên kiểm đúng invariant thay vì literal không ổn định. Ví dụ:

~~~python
tasks = add_task([], "A")
assert len(tasks) == 1
assert tasks[0]["completed"] is False
assert tasks[0]["id"] > 0
~~~

Tài liệu có thể ghi “giá trị ID minh họa là 1 khi danh sách ban đầu rỗng”; không tuyên bố mọi cơ sở dữ liệu và mọi phiên bản đều phát ID đó.

### 22.5. Lời hứa vượt mức test

Một unit test add_task trong memory không chứng minh dữ liệu bền sau crash; một successful API call không chứng minh 99.99% availability; một diagram không chứng minh encryption hoạt động. **Mức chứng cứ phải tỷ lệ với lời khẳng định**, và tài liệu phải ghi giới hạn.

### 22.6. Khi test fail

Một test fail có thể do:

- Code sai.
- Expected output trong tài liệu sai.
- Môi trường/version không đúng.
- Fixture bẩn hoặc test không cô lập.
- Dependency ngoài tạm lỗi.
- Test giả định thứ tự/thời gian không ổn định.

Nên phân loại nguyên nhân thay vì sửa expected output theo hướng làm test xanh bằng mọi giá.

### 22.7. Ví dụ trong tài liệu là một regression guard

Nếu ví dụ API tạo task được thực thi trong CI, một breaking change sẽ khiến nó thất bại. Tuy nhiên **bản thân test fail chưa quyết định** code phải giữ hành vi cũ hay tài liệu phải cập nhật; cần xét versioning/compatibility và quyết định đã duyệt.

### 22.8. Khi nào cần proof reasoning?

Những thuật toán có bất biến chặt như binary search, parser length, giao dịch hoặc độ phức tạp có thể được giải thích bằng **chứng minh tiền đề → hậu đề**. Test giúp tìm lỗi, còn lập luận chứng minh giúp hiểu vì sao thuật toán đúng trong miền giả định. Hai loại bằng chứng bổ sung nhau.

## 23. Những ngộ nhận và sai lầm thường gặp

| Ngộ nhận | Điều đúng cần nhớ |
|---|---|
| “Code tốt không cần tài liệu” | Người dùng và maintainer vẫn cần contract, setup và lý do thiết kế |
| “Tài liệu chỉ viết khi dự án xong” | Quyết định và ví dụ cần cập nhật cùng code |
| “Tài liệu càng dài càng tốt” | Giá trị phụ thuộc đúng người đọc và tác vụ |
| “README là đủ cho mọi đối tượng” | User docs, architecture, reference và ops có mục đích khác |
| “Quick start phải giải thích toàn bộ kiến trúc” | Thành công đầu tiên nên xuất hiện sớm |
| “Design doc chỉ cần sơ đồ đẹp” | Cần bối cảnh, bất biến, lựa chọn, trade-off |
| “ADR chỉ cần ghi phương án chọn” | Thiếu lý do và phương án bị loại thì khó xem xét lại |
| “Đã viết ‘Implemented’ nghĩa đã kiểm code” | Cần đối chiếu nguồn hiện hành |
| “Một code block là bằng chứng code chạy” | Code block có thể không có import/fixtures |
| “Output trong Markdown chắc là output thật” | Phải có cách test hoặc ghi rõ minh họa |
| “Doctest pass nghĩa mọi input đều đúng” | Test chỉ kiểm những trường hợp đã nêu |
| “Unit test chứng minh không mất dữ liệu khi crash” | Cần test persistence/fault injection |
| “Mock trả kết quả đúng chứng minh API ngoài đúng” | Mock chỉ kiểm giả định hợp đồng, không thay integration |
| “Một successful HTTP request chứng minh API hoàn toàn đúng” | Cần lỗi, phân quyền, retry và contract tests |
| “Mọi response phải có ID giống ví dụ” | ID có thể phụ thuộc trạng thái; dùng invariant |
| “Chỉ fix expected output để CI xanh” | Có thể che regression; cần review semantics |
| “Tài liệu ‘đã kiểm chứng’ không cần phiên bản” | Bằng chứng gắn commit/env và có thể cũ |
| “API reference sinh tự động là đủ” | Ngữ nghĩa, side effect và trade-off vẫn cần diễn giải |
| “Hệ có status Proposed có thể dùng như runbook production” | Đề xuất không phải hiện trạng triển khai |
| “Diagrams luôn phản ánh code hiện tại” | Sơ đồ có thể lỗi thời, cần owner/version |
| “Title không rỗng nghĩa mọi Unicode đều có cùng độ dài” | Cần contract đơn vị và normalization |
| “ID=max+1 đủ cho mọi hệ nhiều người dùng” | Concurrency cần constraint/transaction khác |
| “Có idempotent boolean nghĩa mọi side effect idempotent” | Mỗi tác dụng cần contract riêng |
| “CI lint Markdown chứng minh nội dung đúng” | Lint hình thức không thay kiểm hành vi/nghiệp vụ |
| “Chạy mọi code block trong CI là tốt” | Có lệnh xóa dữ liệu, deploy, gọi API ngoài |
| “Lệnh dùng được Linux sẽ dùng được PowerShell” | Shell và môi trường có thể khác |
| “Seed random biến chương trình thành bảo mật” | Pseudorandom seed chỉ giúp tái lập test, không thay crypto |
| “Time trong output luôn cố định” | Cần fake clock hoặc assert thuộc tính |
| “Network test fail luôn do docs sai” | Có thể do dependency ngoài/cấu hình |
| “Chỉ viết happy path là đủ” | Error behavior là một phần contract |
| “Lỗi 500 nên nói người dùng chỉ retry vô hạn” | Cần deadline/idempotency/diagnostics |
| “Cứ dùng admin token trong ví dụ cho tiện” | Vi phạm least privilege và dễ copy vào production |
| “Placeholder token có thể là secret thật” | Dùng dữ liệu giả rõ, không commit secrets |
| “Chụp screenshot là đủ hướng dẫn” | Cần văn bản, version và accessibility |
| “Một dòng ‘see here’ là link dễ hiểu” | Link text nên mô tả đích |
| “Mọi bản dịch có thể đổi tên API fields” | Cú pháp contract cần giữ nguyên |
| “Viết tài liệu xong là không cần owner” | Tài liệu phải được bảo trì qua versions |
| “Dùng bản snapshot mới nhất để sửa mọi ví dụ” | Expected output phải được review, không chấp nhận regression |
| “Xóa ADR cũ thì hệ thống gọn hơn” | Có thể làm mất lịch sử quyết định; nên supersede |
| “Không có ticket hỗ trợ nghĩa tài liệu tốt” | Có thể người dùng bỏ cuộc; cần đo task completion |
| “Nhóm developer hiểu nhanh nghĩa người mới sẽ hiểu” | Cần thử với người đọc mục tiêu |
| “Đưa lệnh nguy hiểm vào docs không gây hậu quả” | Người đọc có thể copy trên hệ thật; phải cảnh báo và cô lập |
| “Một ví dụ không chạy có thể vẫn gọi là đã kiểm chứng” | Cần phân biệt minh họa, có thể chạy, đã chạy và proof |

## 24. Bài luyện tập có lời giải định hướng

Mỗi bài tập dùng một tình huống giao tiếp hoặc kiểm chứng phần mềm. Hãy tự trả lời trước khi xem hướng giải, ưu tiên **người đọc, contract, version, preconditions, evidence và giới hạn chưa được bảo đảm**.

### Bài 1 — Chọn đúng loại tài liệu

Một người dùng hỏi “làm sao xuất báo cáo CSV?”, còn người bảo trì hỏi “vì sao báo cáo được kết xuất bất đồng bộ?”.

**Yêu cầu:** Nên mở loại tài liệu nào cho mỗi người?

**Hướng giải:** Người dùng cần **how-to guide** xuất CSV gồm bước, quyền, output và lỗi. Người bảo trì cần **design/explanation/ADR** về queue, thời gian xử lý, trạng thái và trade-off. Có thể liên kết hai trang nhưng không trộn mọi nội dung trong một trang khó dùng.

### Bài 2 — Quick start quá dài

Trang bắt đầu bằng 12 trang mô tả kiến trúc trước khi có lệnh chạy đầu tiên.

**Yêu cầu:** Cải tiến thứ tự nội dung.

**Hướng giải:** Đưa **tiền điều kiện tối thiểu, lệnh tạo kết quả và phép kiểm** lên đầu; liên kết tới kiến trúc và ADR sau. Người mới cần thành công đầu tiên trước khi hiểu mọi thành phần.

### Bài 3 — Mục tiêu mơ hồ

Tài liệu mở đầu: “Sau bài này, bạn hiểu công cụ rất tốt.”

**Yêu cầu:** Viết mục tiêu đo được.

**Hướng giải:** Ví dụ “trên bản demo, bạn tạo một task, xem task trong danh sách và đánh dấu hoàn thành, đồng thời xác nhận trạng thái đổi từ false sang true”. Mục tiêu cho phép kiểm bằng quan sát.

### Bài 4 — Tiền điều kiện bị ẩn

Hướng dẫn có lệnh dùng Python 3.11 nhưng không ghi phiên bản, khi chạy Python cũ báo syntax error.

**Yêu cầu:** Tài liệu thiếu phần nào?

**Hướng giải:** Thiếu **môi trường hỗ trợ**. Nêu Python 3.11+ hoặc phiên bản tối thiểu thật sự được kiểm chứng; có cách kiểm phiên bản và hướng xử lý nếu không tương thích.

### Bài 5 — Lệnh có tác dụng phụ

Một trang hướng dẫn dùng lệnh xóa cả thư mục dữ liệu để “làm sạch” trước khi chạy.

**Yêu cầu:** Vì sao nguy hiểm và cách sửa?

**Hướng giải:** Người dùng có thể chạy trên dữ liệu thật, mất dữ liệu không phục hồi. Chỉ dùng **thư mục demo/tạm**, giải thích phạm vi và điều kiện, cung cấp backup/preview hoặc tránh lệnh phá dữ liệu khi không cần.

### Bài 6 — Lỗi CLI không thể hành động

Thông báo: “Failed (error 7)”.

**Yêu cầu:** Bổ sung hướng dẫn troubleshooting có ích.

**Hướng giải:** Nêu ngữ nghĩa error 7 theo contract thật, cách kiểm thư mục/quyền/input, log không chứa secret và bước tiếp theo an toàn. Không gán nguyên nhân cụ thể nếu error 7 chưa được xác nhận.

### Bài 7 — User docs hay design docs?

Tài liệu mô tả chi tiết hash map, index, transaction nhưng không có lệnh tạo task.

**Yêu cầu:** Có phù hợp làm user guide cho người mới không?

**Hướng giải:** Chưa. Nó có thể là design/explanation tốt nhưng thiếu **tác vụ, bước, đầu ra và xử lý lỗi**. Tạo một quick start riêng, liên kết khi người đọc muốn tìm hiểu nội bộ.

### Bài 8 — ADR chỉ có kết luận

Một ADR ghi: “Chọn SQLite vì đó là phương án tối ưu.”

**Yêu cầu:** Thiếu những phần gì?

**Hướng giải:** Context, phạm vi người dùng, lựa chọn khác, tiêu chí quyết định, trade-offs (đồng thời, deploy, backup), rủi ro, cách kiểm và thời điểm xem lại. Từ “tối ưu” thiếu mục tiêu đo được nên chưa thuyết phục.

### Bài 9 — Proposed bị nhầm là Implemented

Một trang thiết kế future-state được gắn link ở runbook production mà không có status.

**Yêu cầu:** Rủi ro và cách xử lý?

**Hướng giải:** Operator có thể dựa vào thành phần chưa tồn tại. Ghi **Proposed** và version rõ, liên kết hiện trạng Implemented riêng; chỉ dùng runbook đã kiểm với môi trường thực.

### Bài 10 — API reference thiếu error behavior

Một endpoint POST chỉ có ví dụ 201 Created, không ghi gì về input title rỗng và unauthorized request.

**Yêu cầu:** Bổ sung các trường quan trọng.

**Hướng giải:** Request schema (required, kiểu, min/max, normalization), auth/permission, error codes/body, idempotency/retry, side effects và version. Mã HTTP cụ thể phải xác nhận theo API thật, không tự suy.

### Bài 11 — ID trong ví dụ không xác định

Tài liệu ghi mọi POST tạo task đều trả `id: 7`.

**Yêu cầu:** Có nên giữ kỳ vọng literal này không?

**Hướng giải:** Chỉ khi fixture ban đầu và thuật toán ID được cố định. Nếu ID là generated value từ DB, dùng placeholder hoặc assertion **ID hợp lệ/duy nhất**, không hardcode ID cho mọi môi trường.

### Bài 12 — Timeout rồi retry

Client gửi POST, server có thể commit nhưng response bị mất. Docs nói “cứ gửi lại chắc không trùng”.

**Yêu cầu:** Điều gì chưa được chứng minh?

**Hướng giải:** Chưa có **idempotency semantics**. Cần key ổn định, uniqueness/transaction hoặc contract kiểm trạng thái sau timeout; nếu chưa hỗ trợ, không được hứa retry không tạo bản ghi trùng.

### Bài 13 — Reference không có đơn vị

Một API field tên `timeout=1200`.

**Yêu cầu:** Thiếu gì?

**Hướng giải:** Thiếu đơn vị, default, giới hạn, hành vi khi quá hạn và thời điểm bắt đầu đếm. 1.200 ms khác 1.200 giây; ambiguity có thể gây lỗi vận hành.

### Bài 14 — Mệnh đề không kiểm chứng

Design doc ghi: “Ứng dụng phản hồi rất nhanh trong mọi điều kiện.”

**Yêu cầu:** Viết lại thành yêu cầu có thể đo.

**Hướng giải:** Xác định workload, môi trường, percentile và ngưỡng thời gian được duyệt, ví dụ “với 1.000 task trên cấu hình X, p95 của list nhỏ hơn Y ms”. X/Y phải đến từ requirement/benchmark thật, không bịa.

### Bài 15 — Một test chỉ kiểm kết quả trả về

Code `add_task` có thể mutate input list, nhưng unit test chỉ kiểm danh sách trả về có task mới.

**Yêu cầu:** Thiếu assertion nào nếu contract hứa không mutate?

**Hướng giải:** Lưu input ban đầu và assert sau call input **không đổi**, ngoài test result. Ví dụ `original=[]; result=add_task(original,"A"); assert original==[]`.

### Bài 16 — Doctest không import đủ

Một Markdown snippet gọi `complete_task(...)` mà không có import hoặc không nói nằm trong module nào.

**Yêu cầu:** Làm sao để ví dụ tái lập?

**Hướng giải:** Cung cấp file nguồn hoặc import đúng, phiên bản Python, dữ liệu đầu vào, lệnh chạy và expected output. Nếu doctest nằm trong docstring module thì ghi rõ namespace; nếu trong Markdown thì cần runner/fixture riêng.

### Bài 17 — Kết quả có timestamp động

Một test so expected timestamp với thời gian cố định nhưng code gọi đồng hồ thực.

**Yêu cầu:** Sửa test bằng cách nào?

**Hướng giải:** Inject/freeze clock và dùng timezone xác định; hoặc assert timestamp thuộc phạm vi và format hợp lệ nếu real clock là một phần yêu cầu. Không hardcode ngày hôm nay làm expected cố định cho mọi lần chạy.

### Bài 18 — Random seed

Một ví dụ hướng dẫn tạo 4 số ngẫu nhiên rồi khẳng định đúng một list literal trên mọi Python/runtime.

**Yêu cầu:** Khi nào khẳng định này có thể quá mức?

**Hướng giải:** Nếu algorithm/implementation khác hoặc seed không được cố định, output có thể khác. Với mục đích dạy contract, assert số lượng và miền giá trị; với test deterministic cụ thể, pin version/seed và nêu phạm vi.

### Bài 19 — Mock và integration

Unit test dùng fake Email API trả thành công.

**Yêu cầu:** Có chứng minh email thật đã gửi không?

**Hướng giải:** Không. Nó chỉ kiểm consumer xử lý theo **giả định fake**. Cần integration/sandbox test với provider theo quyền, và kiểm status/idempotency theo contract khi có side effect ngoài.

### Bài 20 — Ghi dữ liệu bền

Code in-memory có unit tests pass; tài liệu ghi task vẫn tồn tại sau khi process restart.

**Yêu cầu:** Bằng chứng nào còn thiếu?

**Hướng giải:** Một storage implementation thật, integration test lưu–đóng–mở–đọc, xử lý lỗi I/O và nếu hứa crash durability thì fault injection theo OS/DBMS. Unit tests in-memory không chứng minh persistence.

### Bài 21 — Concurrency và khóa ID

Hai process cùng đọc max ID=100 rồi cùng tạo task mới với ID=101.

**Yêu cầu:** Vì sao design doc nên nêu concurrency scope?

**Hướng giải:** ID max+1 an toàn trong demo tuần tự nhưng không đủ cho multi-writer. Cần unique constraint/transaction/ID allocator phù hợp ở storage; design doc ghi **giả định và điểm kích hoạt xem lại**.

### Bài 22 — Markdown lint xanh

CI chạy Markdown linter, tất cả headings và code fences đều đúng.

**Yêu cầu:** Có thể tuyên bố snippets chạy đúng không?

**Hướng giải:** Không. Lint chỉ kiểm hình thức/cú pháp tài liệu. Cần doctest/snippet runner/unit/integration tests phù hợp để kiểm behavior, và review ngữ nghĩa.

### Bài 23 — Doctest pass nhưng nghiệp vụ sai

Doctest expected output được sửa để khớp behavior mới, dù behavior ấy phá yêu cầu cũ.

**Yêu cầu:** Vấn đề ở đâu?

**Hướng giải:** Expected result bị “điều chỉnh cho xanh” mà không review spec. Cần xác định contract/compatibility trước; chỉ đổi test nếu **yêu cầu hoặc quyết định đã thay hợp lệ**.

### Bài 24 — Snippet có lệnh deploy

Một hệ thống tự động thu tất cả code blocks trong Markdown rồi chạy trong CI, gồm cả lệnh xóa DB demo và lệnh deploy.

**Yêu cầu:** Thiết kế lại thế nào?

**Hướng giải:** Chỉ chạy **snippets được đánh dấu/allowlisted**, sandbox cô lập, không dùng credentials production, có quotas. Runbook nguy hiểm cần quy trình riêng, không đánh đồng snippet với test an toàn.

### Bài 25 — Code change làm docs lệch

PR đổi title limit từ 120 sang 200, unit tests được sửa nhưng reference vẫn nói tối đa 120.

**Yêu cầu:** Cần thay đổi gì trong quy trình?

**Hướng giải:** Gắn docs review với code PR; cập nhật validation, reference, examples và tests biên 200/201; nếu có breaking change hay migration, thêm release notes. Owner xác nhận nội dung trước merge.

### Bài 26 — Dịch thuật API field

Bản tiếng Việt đổi JSON field `completed` thành `hoan_tat` để “tự nhiên hơn” trong request mẫu, nhưng server chỉ chấp nhận `completed`.

**Yêu cầu:** Sửa ra sao?

**Hướng giải:** Giữ tên field/cú pháp API chính xác; dịch **phần mô tả**, không dịch token của contract nếu server không hỗ trợ. Nếu API thật có alias thì phải nêu version và kiểm bằng contract test.

### Bài 27 — Screenshot làm nguồn duy nhất

Một trang chỉ có ảnh chụp UI với nút xanh góc phải; trên điện thoại giao diện khác.

**Yêu cầu:** Nên bổ sung gì?

**Hướng giải:** Tên thao tác/nút bằng văn bản, thứ tự các bước, trạng thái mong đợi, caption/alt phù hợp, version UI và xử lý responsive. Không chỉ dùng màu/vị trí tuyệt đối để hướng dẫn.

### Bài 28 — ADR bị thay thế

TaskBox v2 chuyển từ JSON file sang SQLite, ADR cũ bị xóa.

**Yêu cầu:** Có nên xóa lịch sử đó không?

**Hướng giải:** Nên giữ ADR cũ với status **Superseded** và liên kết ADR mới, giải thích vì sao yêu cầu đồng thời/transaction thay đổi. Xóa bối cảnh cũ làm người mới khó hiểu lý do migration.

### Bài 29 — Security trong ví dụ

Hướng dẫn dùng token admin thật và bảo người dùng bỏ qua kiểm chứng TLS để call API dễ hơn.

**Yêu cầu:** Đề xuất sửa.

**Hướng giải:** Dùng sandbox token giả hoặc hướng dẫn lấy credentials an toàn, cấp quyền tối thiểu, không tắt xác thực TLS. Giải thích lỗi chứng chỉ và cách sửa trust/config đúng; không làm ví dụ “chạy được” bằng cách hạ an toàn mặc định.

### Bài 30 — Bài toán tổng hợp bộ tài liệu

Một đội phát triển TaskBox web với API, DB và worker nền. Người mới không chạy được quick start; reviewer không biết vì sao chọn queue; snippet API dùng field cũ; CI chỉ lint Markdown; support liên tục nhận lỗi timeout/retry.

**Yêu cầu:** Đề xuất kế hoạch cải tiến ít nhất tám mục và cách đánh giá thành công.

**Hướng giải:** (1) Phân nhóm user/developer/operator và tác vụ; (2) quick start có environment, input, bước và expected output; (3) reference API đúng schema/error/auth/retry/idempotency; (4) ADR về queue vs sync, phạm vi ordering và consistency; (5) design doc dữ liệu/giao dịch/failure modes; (6) examples executable với fixture, version, sandbox và assert; (7) CI chạy doctest/unit/contract/integration ở cấp phù hợp ngoài lint; (8) PR checklist yêu cầu cập nhật docs khi đổi behavior; (9) docs versioning/deprecation và owner; (10) review accessibility/security, không dùng secret thật; (11) đo task completion của người mới, lỗi link/snippet, tickets hỗ trợ; (12) kiểm chứng timeout/retry ở API bằng idempotency/reconciliation tests. Không gọi **đã hoàn thành** khi chỉ có kế hoạch; cần bằng chứng PR/tests và người đọc thử được hướng dẫn.

## 25. Tổng kết và checklist tài liệu có thể kiểm chứng

### 25.1. Cây quyết định khi bắt đầu viết

~~~text
                    Có một câu hỏi về phần mềm?
                                |
                  +-------------+-------------+
                  |             |             |
                  v             v             v
            Làm tác vụ X?  Vì sao như vậy?  Đúng theo hợp đồng?
                  |             |             |
                  v             v             v
              User docs     Design docs     Verifiable example
                  |             |             |
        Tiền điều kiện,   Context, ADR,     Setup, input,
        lệnh, output,     invariants,       expected result,
        lỗi và cách sửa   trade-offs        assertion/tests
                  |             |             |
                  +-------------+-------------+
                                |
                         Phiên bản, owner,
                         kiểm tra và bảo trì
~~~

Người đọc có thể cần nhiều nhánh. Ví dụ một developer hỏi cách gọi API cần reference và snippet; khi hỏi vì sao API trả 202 cần explanation/design; khi lo retry tạo trùng cần contract và integration evidence.

### 25.2. Checklist tài liệu sử dụng

- [ ] Trang có **đối tượng và mục tiêu rõ**, không chỉ giới thiệu chung?
- [ ] Ghi phiên bản sản phẩm/runtime/OS hoặc môi trường hỗ trợ?
- [ ] Nêu đủ tiền điều kiện, quyền và dữ liệu demo?
- [ ] Người mới có thể đạt **kết quả đầu tiên** mà không phải đọc toàn bộ kiến trúc?
- [ ] Các bước theo đúng thứ tự, lệnh có thể sao chép an toàn?
- [ ] Mỗi bước quan trọng có output hoặc trạng thái để đối chiếu?
- [ ] Có giải thích tham số, default, đơn vị và tùy chọn ảnh hưởng dữ liệu?
- [ ] Có hướng dẫn cho input sai, thiếu quyền hoặc lỗi thường gặp?
- [ ] Không có secret thật/lệnh phá dữ liệu không cảnh báo?
- [ ] Có liên kết tới reference/troubleshooting và đường phản hồi khi sai?
- [ ] Cú pháp shell/UI được kiểm trên môi trường được ghi?
- [ ] Trang có cấu trúc heading, link, bảng và hình dễ tiếp cận?

### 25.3. Checklist tài liệu thiết kế

- [ ] Vấn đề, mục tiêu và **non-goals** được nêu?
- [ ] Có status (Proposed/Accepted/Implemented/Superseded), owner và phiên bản?
- [ ] Các thành phần, ranh giới và trách nhiệm được mô tả?
- [ ] Mô hình dữ liệu, constraints, API và state transition rõ ràng?
- [ ] Những bất biến quan trọng có cách được enforce/kiểm chứng?
- [ ] Có đề cập khả năng lỗi, concurrency, security, privacy và resource limits theo phạm vi?
- [ ] Các phương án thay thế và tiêu chí lựa chọn được phân tích?
- [ ] ADR giải thích **vì sao chọn** chứ không chỉ ghi kết luận?
- [ ] Những giả định chưa kiểm chứng được ghi là giả định?
- [ ] Có kế hoạch migration, compatibility và rollback khi cần?
- [ ] Có tiêu chí chấp nhận và loại test phù hợp với từng lời hứa?
- [ ] Sơ đồ khớp implementation hoặc ghi rõ chỉ là phương án đề xuất?

### 25.4. Checklist ví dụ có thể kiểm chứng

- [ ] Đã nói rõ đây là **giả mã, ví dụ có thể chạy hay bằng chứng đã chạy**?
- [ ] Code có import/khai báo cần thiết và phiên bản phù hợp?
- [ ] Input/fixture và trạng thái ban đầu xác định?
- [ ] Có lệnh thực thi/test runner hoặc phương pháp quan sát cụ thể?
- [ ] Expected result hoặc property được diễn đạt rõ?
- [ ] Có assertions xác nhận hậu điều kiện, không chỉ in output?
- [ ] Test kiểm cả đường lỗi/biên quan trọng?
- [ ] Ví dụ không dùng dữ liệu production, secret hoặc external side effect không được phép?
- [ ] Randomness/clock/network/filesystem được cô lập hoặc mô tả điều kiện biến đổi?
- [ ] Code snippets quan trọng có thể được kiểm lại khi version thay đổi?
- [ ] Bằng chứng CI nếu có gắn commit, runtime và môi trường?
- [ ] Không dùng test đơn vị để hứa bảo đảm mạnh hơn như crash durability hoặc exactly-once ngoài hệ?

### 25.5. Checklist vận hành tài liệu

- [ ] Có owner chịu trách nhiệm khi nội dung lệch code?
- [ ] PR thay đổi API/CLI/schema có kiểm ảnh hưởng docs?
- [ ] Có lint/link check/build test phù hợp?
- [ ] Snippet runner chỉ chạy các ví dụ **được cho phép** trong sandbox?
- [ ] Có review kỹ thuật lẫn thử nghiệm người đọc mục tiêu?
- [ ] Docs version phù hợp release, có deprecation/migration notes?
- [ ] ADR lịch sử được supersede, không xóa bối cảnh quyết định cần giữ?
- [ ] Trang lỗi thời được cập nhật/đánh dấu/ẩn khỏi điều hướng đúng cách?
- [ ] Support tickets và feedback được dùng để tìm khoảng trống?
- [ ] Những lời hứa quan trọng có bảng truy vết tới test hoặc bằng chứng phù hợp?

### 25.6. Bảng kết nối ba loại tài liệu

| Khi thay đổi... | Tài liệu sử dụng cần xét | Tài liệu thiết kế cần xét | Ví dụ/tests cần xét |
|---|---|---|---|
| Cú pháp lệnh | Quick start, reference | Contract/backward compatibility | CLI smoke tests |
| Kiểu dữ liệu | Input/output, lỗi validation | Schema, constraints, migration | Unit/contract tests |
| Thuật toán | Hành vi và giới hạn nếu ảnh hưởng người dùng | Complexity, invariant, trade-off | Edge/property tests |
| Cách lưu dữ liệu | Backup, restore, data path | ADR storage, concurrency, durability | Persistence/crash tests |
| Quyền truy cập | Roles và thao tác bị cấm | Trust boundary, policy | Authorization tests |
| Timeout/retry | Khi nào retry an toàn | Idempotency, consistency | Integration/fault tests |
| Phiên bản API | Migration/how-to | Schema evolution, deprecation | Compatibility tests |
| UI/layout | Các bước và screenshot | Flow và semantics nếu đổi | Usability/accessibility checks |
| Dependency | Setup và lỗi cài đặt | Risk, version, ABI | Reproducible build/integration |

### 25.7. Mười điều cần nhớ

1. **Tài liệu phải trả lời đúng câu hỏi của đúng người đọc**, không chỉ diễn đạt điều tác giả muốn kể.
2. **Tài liệu sử dụng** hướng dẫn đạt mục tiêu và xử lý lỗi; **tài liệu thiết kế** giải thích cấu trúc, lý do, bất biến và đánh đổi.
3. **Ví dụ có thể kiểm chứng** cần input, môi trường, thao tác, expected result và cách xác nhận; một code block tự nó chưa là bằng chứng.
4. **Tutorial, how-to, reference và explanation** có mục tiêu khác nhau, nên tổ chức và liên kết thay vì nhồi tất cả vào một trang.
5. **Đặc tả, quyết định và hiện trạng** phải được phân biệt bằng status/version để người đọc không dùng giải pháp dự kiến như sản phẩm đã triển khai.
6. **Doctest, unit, integration, contract và end-to-end tests** kiểm những phạm vi khác nhau; không dùng test yếu để chứng minh lời hứa mạnh.
7. **Tính tái lập** đòi môi trường, fixtures, clock, randomness, encoding, quyền và các phụ thuộc được quản lý.
8. **Docs-as-code và CI** giúp phát hiện drift, nhưng lint/check tự động không thay review ngữ nghĩa, usability và security.
9. **Tài liệu có vòng đời**: owner, version, review, deprecation, migration và phản hồi là phần của chất lượng.
10. **Một tài liệu đáng tin cậy trung thực về giới hạn bằng chứng**, không tuyên bố đã kiểm chứng khi chỉ mới viết ví dụ hoặc dự định kiểm thử.

**Kết luận:** Phát triển phần mềm không kết thúc ở việc chương trình chạy trên máy tác giả. Một sản phẩm bền vững cần được **dùng đúng, sửa đúng và kiểm chứng đúng** bởi những người khác. Tài liệu sử dụng chuyển nhu cầu thành các bước có thể làm; tài liệu thiết kế chuyển quyết định thành bối cảnh và bất biến có thể bảo vệ; ví dụ có thể kiểm chứng chuyển một lời giải thích thành điều kiện quan sát và phép kiểm. Khi ba loại này cùng khớp code, phiên bản, môi trường và quy trình thay đổi, tài liệu không còn là phụ lục dễ lỗi thời mà trở thành **một phần thực chất của chất lượng và khả năng bảo trì phần mềm**.
