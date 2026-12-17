# Thiết lập thuộc tính yêu cầu theo cách quản trị của tổ chức

Một yêu cầu có nội dung đúng vẫn khó quản lý nếu không biết nguồn, người phụ trách, trạng thái hoặc phiên bản đang áp dụng. Ngược lại, một hồ sơ điền đủ mọi ô có thể chứa hành vi sai hoặc một xác nhận không đúng thẩm quyền. Thuộc tính giúp tổ chức tìm, phân loại, truy vết và kiểm soát yêu cầu; chúng không thay thế chất lượng nội dung cùng bằng chứng.

BA cần thiết kế thuộc tính theo những quyết định mà tổ chức thực sự phải quản lý. Bộ trường cho một thay đổi nội bộ nhỏ có thể khác với một chương trình nhiều đơn vị, nhiều hệ thống và dữ liệu nhạy cảm. Không có lý do bắt mọi yêu cầu điền một bộ metadata thật lớn chỉ vì công cụ cho phép tạo nhiều cột.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn thuộc tính yêu cầu từ câu hỏi quản trị và trách nhiệm thực tế.
- Phân biệt nội dung, phân loại, mức bắt buộc, ưu tiên, trạng thái và bằng chứng xác nhận.
- Thiết kế bộ thuộc tính tối thiểu cùng trường bắt buộc có điều kiện.
- Định nghĩa giá trị, quyền sửa và điều kiện chuyển trạng thái rõ ràng.
- Kiểm tra hồ sơ theo ý nghĩa, không chỉ kiểm tra ô có trống hay không.

## 1. Bắt đầu từ câu hỏi tổ chức cần trả lời

| Câu hỏi quản trị | Thuộc tính hoặc liên kết có thể cần |
|---|---|
| Đây là yêu cầu nào, nói về hành vi gì? | Mã ổn định, tiêu đề, nội dung, phạm vi. |
| Vì sao phải có và dựa trên nguồn nào? | Nhu cầu/mục tiêu liên quan, nguồn, quy tắc, lý do. |
| Ai giữ nội dung và trả lời câu hỏi? | Người hoặc vai trò phụ trách. |
| Ai có quyền xác nhận phần này? | Vai trò xác nhận, quyết định, phạm vi quyền. |
| Nó đang được dùng ở trạng thái nào? | Trạng thái yêu cầu, phiên bản, hiệu lực, quan hệ thay thế. |
| Nội dung nào phải giữ trong phạm vi phát hành? | Mức bắt buộc, căn cứ và phạm vi áp dụng. |
| Làm phần nào trước? | Ưu tiên cùng lý do, phụ thuộc và quyết định danh mục. |
| Kiểm tra bằng cách nào? | Tiêu chí chấp nhận, ca kiểm tra, bằng chứng liên kết. |
| Đã xây, kiểm tra hoặc phát hành chưa? | Trạng thái thực hiện/kiểm tra/phát hành được liên kết riêng. |
| Nếu đổi, phần nào bị ảnh hưởng? | Quan hệ với yêu cầu, quy tắc, dữ liệu, hệ thống và quyết định khác. |

Không phải mọi câu hỏi đều cần một cột nhập tay. Một công cụ có thể lấy phiên bản từ lịch sử, liên kết người phụ trách từ vai trò hoặc giữ bằng chứng trong đối tượng kiểm tra riêng. Tránh nhập cùng dữ liệu ở nhiều nơi nếu không có cách giữ nhất quán.

Nếu một thuộc tính không giúp quyết định, không có người dùng hoặc không được duy trì, cần xem lại lý do tồn tại. Nếu một quyết định quan trọng chưa có thông tin hỗ trợ, đó là khoảng trống cần bổ sung.

## 2. Phân nhóm thuộc tính để không trộn ý nghĩa

### Nhận diện và nội dung

Mã ổn định giúp tham chiếu ngay cả khi tiêu đề hoặc thư mục đổi. Tiêu đề giúp đọc nhanh; nội dung phải diễn đạt điều kiện cùng hành vi/chất lượng cần có. Không dùng mã thay cho nội dung, cũng không tái sử dụng mã cũ cho một nghĩa không còn liên quan mà không ghi quan hệ thay thế.

### Phân loại và phạm vi

Có thể phân loại theo cấp mục tiêu/năng lực/tính năng/chi tiết, hoặc theo loại chức năng/phi chức năng/chuyển đổi, tùy cách tổ chức quản lý. Hai hệ phân loại trả lời câu hỏi khác nhau, không nhất thiết dùng chung một cột.

Phạm vi có thể gồm đơn vị, vai trò, loại giao dịch, kênh hoặc hệ thống. Cần mức chi tiết đủ để biết yêu cầu áp dụng ở đâu. Không dùng nhãn “toàn bộ” nếu chưa xác định toàn bộ gồm gì.

### Nguồn, trách nhiệm và quyết định

Nguồn có thể là quy tắc, khảo sát, phát hiện, quyết định hoặc yêu cầu cấp trên. Người phụ trách giữ nội dung không mặc nhiên là người có quyền xác nhận. Người có quyền xác nhận chính sách cũng không tự có quyền quyết định mọi thiết kế kỹ thuật hoặc ngân sách.

Một trường tên người xác nhận chưa đủ nếu không biết họ xác nhận phần nào, phiên bản nào và theo thẩm quyền nào. Mức ghi nhận cần phù hợp cơ chế quản trị đang áp dụng, không tự thêm thủ tục cho mọi thay đổi nhỏ.

### Mức bắt buộc và ưu tiên

- **Mức bắt buộc:** điều kiện phải giữ trong phạm vi áp dụng, với nguồn/căn cứ rõ.
- **Ưu tiên thực hiện:** thứ tự hoặc thời điểm làm trong kế hoạch, dựa trên giá trị, rủi ro, phụ thuộc và nguồn lực.

Một yêu cầu bắt buộc có thể được lập trình ở bước sau trong môi trường phát triển, nhưng khi phát hành luồng thuộc phạm vi áp dụng thì không được bỏ nó. Nhãn ưu tiên thấp không biến quy tắc bắt buộc thành tùy chọn.

Ngược lại, ưu tiên cao không chứng minh có nguồn bắt buộc hoặc quyền vượt quy định. Cần giữ hai chiều cùng phụ thuộc thay vì gộp vào một điểm.

### Trạng thái và bằng chứng

Trạng thái yêu cầu mô tả mức trưởng thành hoặc cách dùng nội dung. Trạng thái thực hiện mô tả giải pháp đã được xây đến đâu. Trạng thái kiểm tra mô tả bằng chứng và kết quả. Trạng thái phát hành mô tả phạm vi đưa vào vận hành.

Không nên dùng một chữ “Done” mà người này hiểu đã viết, người khác hiểu đã nghiệm thu và người thứ ba hiểu đã phát hành. Nếu công cụ cần một trạng thái tổng hợp, phải định nghĩa các điều kiện rõ và giữ liên kết bằng chứng cần thiết.

## 3. Thiết kế bộ tối thiểu và trường có điều kiện

Bộ sau là ví dụ để thảo luận, không phải chuẩn bắt buộc cho mọi tổ chức:

| Thuộc tính lõi | Ý nghĩa | Ví dụ giá trị |
|---|---|---|
| Mã | Định danh ổn định. | REQ-03. |
| Tiêu đề/nội dung | Hành vi hoặc điều kiện cần có. | Phân cấp theo ngưỡng sau kiểm tra đầu vào. |
| Loại/cấp | Hỗ trợ phân loại theo quy ước. | Yêu cầu chi tiết, chức năng. |
| Phạm vi | Đơn vị/kênh/loại giao dịch áp dụng. | Đợt thử nghiệm đơn vị A. |
| Nguồn/liên kết | Căn cứ và mục tiêu liên quan. | RULE-03, GOAL-01. |
| Người phụ trách | Vai trò giữ nội dung và xử lý câu hỏi. | BA phụ trách luồng phiếu. |
| Trạng thái yêu cầu | Cách dùng hiện tại của nội dung. | Đang soạn, đang rà soát, đã xác nhận, bị thay thế. |
| Phiên bản/lịch sử | Nhận diện nội dung cùng thay đổi. | 1.0 hoặc lịch sử do công cụ quản lý. |
| Bắt buộc/ưu tiên | Hai chiều được định nghĩa riêng. | Bắt buộc theo RULE-03; thứ tự thực hiện P2. |
| Cách xác minh | Tiêu chí hoặc liên kết kiểm tra. | Ca sát dưới và đúng ngưỡng. |

Các trường có điều kiện có thể gồm:

| Điều kiện trong cơ chế tổ chức | Thông tin bổ sung cần có |
|---|---|
| Nội dung được chuyển sang đã xác nhận. | Bằng chứng/nguồn xác nhận, người đúng quyền, phiên bản và phạm vi được xác nhận. |
| Yêu cầu có tác động tiền hoặc thẩm quyền. | Quy tắc, ví dụ biên, người xác nhận chính sách và kiểm tra liên quan. |
| Nội dung xử lý dữ liệu nhạy cảm. | Loại dữ liệu, quyền, nơi sử dụng và các ràng buộc áp dụng. |
| Yêu cầu có mục tiêu chất lượng định lượng. | Điều kiện đo, đơn vị, mức, nguồn và phương pháp kiểm tra. |
| Có thay đổi hiệu lực. | Quyết định, ngày/phạm vi áp dụng, quan hệ với bản trước. |
| Có dữ liệu cần chuyển đổi một lần. | Nguồn, tiêu chí đối soát, trách nhiệm và điều kiện kết thúc chuyển đổi. |

“Bắt buộc có điều kiện” không có nghĩa điền đại cho đủ trước hạn. Nếu chưa có thông tin, giữ trạng thái phù hợp cùng câu hỏi mở. Không tự tạo người xác nhận hoặc bằng chứng không tồn tại.

## 4. Định nghĩa thuộc tính như một phần của quy ước làm việc

Mỗi thuộc tính nên có mô tả:

```text
Tên và câu hỏi quản trị được hỗ trợ:
Định nghĩa, kiểu dữ liệu hoặc đối tượng liên kết:
Giá trị được dùng cùng ý nghĩa:
Khi nào bắt buộc, khi nào không áp dụng:
Ai tạo/sửa, ai xác nhận khi cần:
Quy tắc kiểm tra cùng thuộc tính khác:
Nguồn chính thức và cách tránh nhập trùng:
Cách cập nhật, giữ lịch sử và xử lý thiếu:
```

Ví dụ, cột “người xác nhận” có thể là một liên kết đến quyết định thay vì một chuỗi tên tự nhập. Như vậy có thể giữ phạm vi, phiên bản và lý do mà không chép ở từng hàng. Công cụ cụ thể tùy điều kiện tổ chức.

### Giá trị rỗng, chưa biết và không áp dụng khác nhau

Một bản nháp chưa được xác nhận có thể chưa có người xác nhận thực tế. Cần phân biệt với hồ sơ đã gắn “đã xác nhận” nhưng thiếu bằng chứng. “Không áp dụng” chỉ dùng khi có lý do phù hợp, không thay cho chưa tìm được thông tin.

Nếu dùng danh mục đóng, cần đường xử lý giá trị mới hoặc trường hợp chưa phân loại. Nếu cho nhập tự do mọi thứ, các giá trị gần nghĩa như “approved”, “ok”, “chốt” có thể làm báo cáo sai. Chọn mức chuẩn hóa tương xứng, không làm công cụ cản trở ghi nhận thực tế.

### Quyền sửa không đồng nghĩa quyền quyết định

BA được sửa nội dung để phản ánh quyết định không có nghĩa được tự đổi ngưỡng. Người quản trị công cụ có thể sửa trường trạng thái nhưng việc đó chưa chứng minh xác nhận nghiệp vụ hợp lệ. Phân quyền công cụ cần hỗ trợ cơ chế quản trị, không thay nó.

## 5. Thiết kế trạng thái theo bằng chứng và phạm vi

Một vòng đời nội dung minh họa:

```mermaid
flowchart LR
    A[Đang soạn] --> B[Đang rà soát]
    B --> A
    B --> C[Đã xác nhận trong phạm vi]
    C --> D[Bị thay thế khi có bản mới có hiệu lực]
    A --> E[Không tiếp tục, có lý do]
    B --> E
```

Đây là ví dụ, không áp cho mọi tổ chức. Một nhóm làm lặp có thể xác nhận từng phần nhỏ, không cần chờ toàn bộ tài liệu. Nếu có cơ chế cho phép thực hiện trước một số nội dung trong phạm vi đã được ủy quyền, quy ước phải phản ánh đúng điều đó thay vì tự tạo vòng phê duyệt mới.

Cần nêu điều kiện chuyển trạng thái. Chẳng hạn, tổ chức giả lập trong bài yêu cầu nội dung chính sách chỉ được gắn “đã xác nhận” khi có nguồn từ chủ quy trình đúng quyền. Trạng thái đó không khẳng định phần mềm đã thực hiện hoặc được phép phát hành.

### Khi thuộc tính thay đổi

Sửa người phụ trách do chuyển giao có thể không đổi ý nghĩa yêu cầu. Sửa ngưỡng, phạm vi hoặc điều kiện lại tác động nội dung. Cần quy ước mức thay đổi nào phải phân tích và xác nhận theo cơ chế hiện có, không bắt mọi sửa lỗi chính tả qua cùng thủ tục như đổi chính sách.

Giữ lịch sử đủ để biết phiên bản nào được dùng khi kiểm tra hoặc quyết định. Nếu một bản bị thay thế, không xóa quan hệ khiến các bằng chứng cũ mất căn cứ.

## 6. Áp dụng cho duyệt phiếu

### 6.1. Căn cứ giả lập

Số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ; 0 và số âm không hợp lệ. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc; phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Tự phân cấp không tự chấp thuận khoản chi.

### 6.2. Hồ sơ yêu cầu minh họa

```text
Mã: REQ-ROUTE-01
Nội dung: Chỉ phân cấp sau khi số tiền nguyên dương và đủ chứng từ;
  dưới 20 triệu đến trưởng bộ phận, từ 20 triệu đến giám đốc.
Loại/cấp: Chức năng, yêu cầu chi tiết.
Phạm vi: Đơn vị A, các kênh được đưa vào đợt thử đã chốt.
Nguồn: RULE-MONEY, RULE-DOC, RULE-LEVEL; mục tiêu xử lý đúng thẩm quyền.
Phụ trách nội dung: BA theo phân công.
Mức bắt buộc: Bắt buộc trong phạm vi, có nguồn quy tắc.
Ưu tiên thực hiện: Do cơ chế ưu tiên xác định; không cho phép phát hành bỏ quy tắc.
Trạng thái: Theo bằng chứng xác nhận hiện có, không tự mặc định đã chốt.
Cách kiểm tra: tiền 0/âm/phần lẻ; thiếu chứng từ; sát dưới và đúng ngưỡng.
Liên kết thực hiện/kiểm tra/phát hành: các đối tượng riêng, cập nhật theo bằng chứng.
```

Hồ sơ không tự cấp quyền hay xác nhận một người cụ thể. Tổ chức cần điền người cùng nguồn thực có. Một trường trạng thái đẹp không làm hành vi sai trở thành đúng.

### 6.3. Thuộc tính cho yêu cầu đo lường

Trong bài có thể dùng:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu; sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc có quyết định gồm xử lý, không thay cho bắt đầu xem xét.

Yêu cầu đo cần liên kết định nghĩa, nguồn, phiên bản, người phụ trách dữ liệu và cách xử lý thiếu. Nếu chỉ ghi “có báo cáo” với trạng thái hoàn thành, nhóm có thể không biết báo cáo dùng hai mốc nào hoặc mẫu số ra sao.

## 7. Kiểm tra hồ sơ ở hai lớp

### Lớp cấu trúc và nhất quán

- Mã có ổn định và không trùng đối tượng không?
- Giá trị thuộc danh mục, liên kết có mở được và đúng phạm vi không?
- Trạng thái có đủ bằng chứng theo quy ước tổ chức không?
- Trường có điều kiện đã được đáp ứng đúng lúc chưa?
- Phiên bản, hiệu lực và quan hệ thay thế có mâu thuẫn không?

Có thể tự động hóa một phần kiểm tra cấu trúc bằng công cụ được dùng. Không cần tự động mọi thứ ngay; chọn điều dễ sai, thường lặp và có ý nghĩa quản trị.

### Lớp nội dung và thẩm quyền

Cần người rà xem yêu cầu có đúng nguồn, đủ điều kiện, không mơ hồ và kiểm tra được không. Tên người trong ô không tự chứng minh quyền. Một liên kết đến tài liệu cũ không tự chứng minh nguồn hiện hành. Tất cả trường không rỗng không chứng minh yêu cầu đã tốt.

Ví dụ, yêu cầu ghi đúng 20 triệu đến trưởng bộ phận vẫn sai so với dữ kiện dù có mã, nguồn, người phụ trách và trạng thái. Cần sửa nội dung theo căn cứ cùng cơ chế quản trị, không chỉ sửa nhãn loại.

## 8. Triển khai bộ thuộc tính từng bước

1. Hỏi người dùng thông tin: ai cần lọc, quyết định hoặc bàn giao điều gì?
2. Kiểm tra cách quản trị thực tế và quyền đã được giao.
3. Chọn bộ lõi, trường có điều kiện, nguồn chính thức và giá trị.
4. Thử trên một nhóm yêu cầu có loại/phạm vi khác nhau.
5. Tìm trường khó điền, trùng dữ liệu, không dùng hoặc thiếu ý nghĩa.
6. Điều chỉnh, hướng dẫn bằng ví dụ và giao trách nhiệm duy trì.
7. Rà lại khi phạm vi, công cụ hoặc cơ chế quản trị thay đổi.

Không chuyển hàng loạt trạng thái cũ sang mới nếu nghĩa không tương đương. Ví dụ, “Done” cũ chỉ nghĩa đã viết thì không thể tự đổi thành “đã xác nhận và nghiệm thu”. Cần ánh xạ có căn cứ hoặc để nhóm hồ sơ cần rà soát.

Bộ thuộc tính có thể phát triển, nhưng chi phí duy trì phải được cân nhắc. Một cột không còn được dùng cần được xem lại; một quyết định mới phát sinh có thể cần thêm liên kết. Mục đích là thông tin có thể dùng, không phải tối đa số trường.

## 9. Bài thực hành: hồ sơ đủ ô vẫn có thể sai

### Đề bài và quy ước tổ chức giả lập

Dùng quy tắc duyệt phiếu mục 6. Tổ chức giả lập quy định:

- BA phụ trách nội dung; chị Thu là chủ quy trình có quyền xác nhận chính sách trong phạm vi A.
- Anh Minh được quyền ưu tiên công việc trong nguồn lực đã giao, không được đổi chính sách chi.
- Quang là phân tích viên hệ thống, có thể rà giải pháp và nguồn kỹ thuật trong phạm vi được giao; chưa được giao quyền xác nhận chính sách.
- Yêu cầu chính sách chỉ được gắn **đã xác nhận** khi có liên kết quyết định/nguồn từ người đúng quyền, đúng phiên bản và phạm vi. Bản **đang soạn** chưa cần có quyết định xác nhận thực tế.
- Mức bắt buộc và thứ tự thực hiện được quản lý riêng. P3 là làm sau P1/P2 trong kế hoạch; không có nghĩa bỏ khi phát hành một luồng chịu quy tắc.
- Việc thực hiện, kiểm tra và phát hành là các trạng thái/liên kết riêng. Một trường ghi “xong” nhưng không có bằng chứng không đủ để suy ra ba việc đều hoàn tất.

Các hồ sơ giả lập:

| Hồ sơ | Nội dung và thuộc tính đã ghi |
|---|---|
| REQ-01 | Kiểm tra số tiền nguyên dương trước; không hợp lệ chưa phân cấp. Đang soạn, có nguồn quy tắc, BA phụ trách, chưa có quyết định xác nhận. |
| REQ-02 | Đúng 20 triệu đủ chứng từ đến trưởng bộ phận. Đã xác nhận, trường người xác nhận để trống; nguồn ghi “nghe trong họp”, chưa có quyết định. |
| REQ-03 | Thiếu chứng từ trả bổ sung trước phân cấp. Đã xác nhận bởi Quang trong một bình luận kỹ thuật, chưa có nguồn xác nhận của Thu. |
| REQ-04 | Đúng ngưỡng và kiểm tra đầu vào theo căn cứ mục 6. Mức bắt buộc theo quy tắc; ưu tiên P3. Nhóm muốn bỏ khi phát hành vì thấy P3. |
| REQ-05 | “Báo cáo chờ”, trạng thái thực hiện ghi xong; nội dung dùng thời điểm có quyết định trừ thời điểm giao, chưa có kết quả kiểm tra hoặc phạm vi phát hành. |
| REQ-06 | “Phản hồi nhanh”, loại phi chức năng, đang soạn; chưa có thao tác áp dụng, mức, tải, cách đo và người xác nhận mục tiêu. |

Thực hiện:

1. Đánh giá từng hồ sơ: vấn đề cấu trúc, nội dung, quyền hoặc cách diễn giải trạng thái; chỉ ra trường chưa có nhưng hợp lệ ở giai đoạn nháp.
2. Đề xuất thuộc tính lõi/có điều kiện và ý nghĩa giá trị cần làm rõ cho nhóm này.
3. Sửa cách quản lý REQ-02, REQ-03; không tự tạo quyết định hoặc gán người xác nhận đã đồng ý.
4. Giải thích cách xử lý P3 của REQ-04 và phần đo/trạng thái của REQ-05.
5. Viết các câu hỏi giúp hoàn thiện REQ-06 thay vì điền một mức thời gian tùy ý.
6. Nêu hai kiểm tra có thể làm bằng cấu trúc và hai kiểm tra vẫn cần đánh giá nội dung/thẩm quyền.

Hãy tự rà hồ sơ trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Đánh giá theo giai đoạn và ý nghĩa**

REQ-01 không sai chỉ vì chưa có quyết định: đang soạn nên quy ước chưa yêu cầu bằng chứng xác nhận thực tế. Vẫn cần hoàn thiện cách kiểm tra và các liên kết khi chuyển trạng thái phù hợp.

REQ-02 vừa sai nội dung ngưỡng, vừa thiếu căn cứ để có trạng thái đã xác nhận. REQ-03 có nội dung đúng nhưng bằng chứng xác nhận chưa đúng nguồn thẩm quyền theo quy ước đã cho; một bình luận kỹ thuật không thay quyền chính sách.

REQ-04 không mâu thuẫn chỉ vì vừa bắt buộc vừa P3, nhưng cách hiểu bỏ khi phát hành là sai. REQ-05 dùng phép đo khác thời gian chờ đã chốt; “xong” thực hiện không chứng minh đã kiểm tra hoặc phát hành. REQ-06 là mong muốn chất lượng còn thiếu, có thể ghi ở bản nháp nhưng chưa đủ làm tiêu chí nghiệm thu cụ thể.

**2. Bộ thuộc tính phù hợp**

Giữ mã/nội dung, phạm vi, nguồn, loại/cấp, người phụ trách, trạng thái yêu cầu, phiên bản, mức bắt buộc cùng căn cứ, thứ tự ưu tiên và cách kiểm tra. Với yêu cầu chính sách đã xác nhận, liên kết người/nguồn đúng quyền, phiên bản và phạm vi. Với chất lượng định lượng, cần điều kiện đo, mức, mốc cùng nguồn xác minh trước dùng để kiểm tra.

Tách các trường thực hiện, kiểm tra và phát hành hoặc liên kết đối tượng tương ứng. Không cần người dùng nhập lại mọi thông tin nếu công cụ đã quản lý ở nguồn chính thức.

**3. REQ-02 và REQ-03**

REQ-02 cần đối chiếu và sửa nội dung đúng 20 triệu đủ chứng từ đến giám đốc; ghi phát hiện, nguồn và trạng thái cần rà/xác nhận theo quy ước. Chuyển nội dung đến Thu trong phạm vi được giao, lưu quyết định thật khi có; không tự điền “Thu đã xác nhận”.

REQ-03 giữ nội dung đúng, ghi bình luận Quang là rà kỹ thuật, chưa coi đó là xác nhận chính sách. Tìm hoặc lấy nguồn xác nhận phù hợp theo quy ước, cập nhật trạng thái phản ánh đúng bằng chứng. Không xóa lịch sử bình luận chỉ để hồ sơ trông sạch.

**4. Bắt buộc, ưu tiên và trạng thái**

P3 có thể ảnh hưởng thứ tự phát triển, không cho phép bỏ kiểm tra/ngưỡng khi đưa luồng vào dùng. Cần quản lý phụ thuộc và điều kiện phát hành, hoặc điều chỉnh phạm vi qua đúng quyền nếu có lựa chọn đáp ứng; chưa được làm sai quy tắc.

REQ-05 cần định nghĩa lại đúng thời gian hàng đợi hoặc đổi tên thành phép đo thực sự nếu đó là nhu cầu khác đã được xác nhận; không dùng hai cách như cùng chỉ số. Kiểm tra nguồn mốc, mẫu số và kết quả tính, bổ sung bằng chứng thực hiện/kiểm tra/phát hành theo trạng thái riêng. Chưa có bằng chứng thì giữ phần chưa rõ, không tự đánh dấu đã nghiệm thu.

**5. Làm rõ REQ-06**

Hỏi thao tác/đối tượng nào cần nhanh; giá trị có ý nghĩa với nhóm nào; tải, dữ liệu, môi trường và điều kiện sử dụng ra sao; mốc bắt đầu/kết thúc, tỷ lệ/mức mục tiêu, cách xử lý lỗi và phương pháp kiểm tra là gì; ai có quyền xác nhận mức cùng đánh đổi nguồn lực. Chưa có dữ kiện thì ghi câu hỏi mở, không điền hai giây chỉ vì đó là con số quen thuộc.

**6. Hai lớp kiểm tra**

Cấu trúc có thể kiểm tra mã trùng, giá trị trạng thái hợp lệ, liên kết tồn tại hoặc trường quyết định bắt buộc khi chuyển đã xác nhận theo quy ước. Vẫn phải xem người trong liên kết có đúng quyền và nội dung/quy tắc có đúng không; một liên kết mở được không bảo đảm nó là căn cứ hiện hành.

Cũng cần đánh giá yêu cầu có thể kiểm tra, phạm vi cùng mốc đo đúng nghĩa và mức chất lượng có căn cứ. Bộ thuộc tính tốt giúp tìm những câu hỏi này nhanh hơn; nó không tự trả lời thay người phân tích và người có trách nhiệm quyết định.