# Xây dựng danh mục quy tắc và liên kết với thuật ngữ nghiệp vụ

Một quy tắc viết rõ điều kiện vẫn có thể bị hiểu sai nếu các bên dùng từ khác nghĩa. “Phiếu”, “lượt gửi”, “hồ sơ đủ” hoặc “đã duyệt” nghe quen nhưng có thể chỉ các đối tượng và trạng thái khác nhau. Khi quy tắc được sao chép vào yêu cầu, BPMN, DMN và ca nghiệm thu mà không có định danh hay thuật ngữ chung, thay đổi nhỏ rất dễ tạo ra nhiều cách hiểu.

Danh mục quy tắc giúp BA quản lý phát biểu, phạm vi, nguồn, phiên bản và quan hệ sử dụng. Bảng thuật ngữ giúp xác định các khái niệm mà điều kiện và kết quả dựa vào. Hai phần cần liên kết để người đọc biết một quy tắc đang nói về đối tượng nào và những nơi nào bị ảnh hưởng khi ý nghĩa thay đổi.

Bài học dùng tình huống phân luồng phiếu giả lập. Mã thuật ngữ, mã quy tắc và cấu trúc danh mục là quy ước học tập, không phải dữ liệu hoặc chính sách có sẵn của một tổ chức thực tế.

## 1. Danh mục quy tắc cần giải quyết vấn đề gì?

Một danh sách câu chữ chưa đủ nếu không biết câu nào còn hiệu lực, áp dụng ở đâu và dựa vào nguồn nào. Danh mục có ích khi trả lời được:

- Quy tắc này có định danh nào và nói về điều gì?
- Điều kiện trước và phạm vi áp dụng là gì?
- Thuật ngữ trong điều kiện/kết quả được định nghĩa ở đâu?
- Nguồn nào xác nhận, phiên bản và thời điểm áp dụng thế nào?
- Quy tắc đang là ứng viên, đã xác nhận trong phạm vi hay còn mâu thuẫn?
- Quy trình, quyết định, yêu cầu và ca kiểm chứng nào sử dụng nó?
- Nếu sửa hoặc thay thế, cần xem lại những gì?

Danh mục không nhất thiết là một công cụ phức tạp. Có thể bắt đầu bằng bảng có cấu trúc và liên kết ổn định. Điều quan trọng là quản lý ý nghĩa và bằng chứng, không phải số cột hoặc tên phần mềm.

Không dùng một kho quy tắc để thay toàn bộ mô hình quy trình. Quy tắc nêu điều kiện/ràng buộc/kết luận; BPMN cho thấy công việc và thời điểm gọi quyết định; DMN có thể diễn đạt logic quyết định phù hợp; các tài liệu cần cùng cách hiểu.

## 2. Phân biệt thuật ngữ, dữ liệu, quy tắc và chỉ số

| Nội dung | Ví dụ | Vai trò |
|---|---|---|
| Thuật ngữ | Lượt gửi phiếu | Định nghĩa một khái niệm và ranh giới |
| Trường dữ liệu | Mã lượt gửi | Nhận diện hoặc mô tả một đối tượng theo thiết kế dữ liệu |
| Quy tắc | Tiền hợp lệ, đủ chứng từ từ 20 triệu tới giám đốc | Ràng buộc hoặc kết luận trong điều kiện cụ thể |
| Định nghĩa chỉ số | Chờ sau phân công = lúc bắt đầu − lúc phân công | Cách tính một đại lượng theo phạm vi |
| Cách triển khai | Cấu hình gateway hoặc bảng quyết định | Cách thực hiện quy tắc trong mô hình/hệ thống |

Không đưa ngưỡng 20 triệu vào nghĩa của thuật ngữ “số tiền”. Đó là điều kiện của quy tắc phân cấp. Khi ngưỡng thay đổi, không nên phải sửa định nghĩa chung của số tiền ở mọi nghiệp vụ.

Ngược lại, nếu định nghĩa “lượt gửi” thay đổi thì số đếm và mẫu số có thể đổi dù ngưỡng vẫn giữ nguyên. Bảng thuật ngữ vì vậy ảnh hưởng cả quy tắc và đo lường.

## 3. Bắt đầu bằng các thuật ngữ quan trọng nhất

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Bảng thuật ngữ không được tự bổ sung các chính sách này.

### Bảng thuật ngữ mẫu

| Mã | Thuật ngữ | Định nghĩa dùng trong bài | Giới hạn/điều cần làm rõ |
|---|---|---|---|
| T01 | Phiếu | Đối tượng nghiệp vụ được nhận diện xuyên các lượt gửi và bổ sung | Không tự đồng nghĩa mỗi lần nhận thông điệp |
| T02 | Lượt gửi phiếu | Một lần gửi nội dung để xử lý, có thể liên kết cùng phiếu với lượt trước | Bài tập phân biệt lượt mới với gửi lại cùng lượt do truyền lặp |
| T03 | Lần phân công | Một lần giao lượt cho cấp/người nhận, được phân biệt với lần sửa/chuyển sau | Cần định danh và lịch sử theo thiết kế thực tế |
| T04 | Số tiền | Giá trị tiền của phiếu tại phiên bản dữ liệu được dùng, đơn vị đồng trong bài | Cách nhập chuỗi/đơn vị khác chưa được quy định |
| T05 | Tiền hợp lệ | Số tiền là số nguyên dương theo điều kiện bài tập | Không phải mọi số dương đều đạt; 1,5 đồng không nguyên |
| T06 | Đủ chứng từ | Kết quả xác minh đáp ứng danh mục áp dụng đã được xác nhận | Danh mục cụ thể chưa được cung cấp, không tự tạo |
| T07 | Thiếu chứng từ | Kết quả xác minh có thành phần cần bổ sung theo danh mục áp dụng | Khác với chưa tra cứu/xác minh được |
| T08 | Chưa xác minh được chứng từ | Chưa có căn cứ kết luận đủ hay thiếu trong phạm vi kiểm tra | Không mặc định thành đủ hoặc thiếu |
| T09 | Cấp duyệt yêu cầu | Vai trò/cấp được xác định theo quy tắc cho lượt đủ điều kiện | Khác tài khoản cụ thể và khác kết quả chấp thuận |
| T10 | Đã phân công | Đã tạo lần giao việc tới cấp/người nhận theo phạm vi | Chưa đồng nghĩa đã bắt đầu, đã duyệt hoặc đã thanh toán |
| T11 | Chờ sau phân công | Khoảng từ phân công tới lúc người nhận của cùng lần đó bắt đầu | Chỉ hoàn tất khi có mốc bắt đầu thật |
| T12 | Tuổi chờ mở | Khoảng từ phân công tới mốc chốt khi còn chưa bắt đầu | Không dùng thay thời gian chờ đã hoàn tất |

Các định nghĩa T01–T03 là lựa chọn đơn vị cho bài học. Khi làm thực tế, cần xác nhận cách nhận diện và vòng đời thay vì áp dụng nguyên xi tên mã.

## 4. Quản lý từ đồng nghĩa và từ dễ nhầm

“Người duyệt” có thể được dùng để nói cấp có thẩm quyền, người được phân công hoặc người đã thực sự thao tác. Nếu không tách, một báo cáo có thể lấy chức danh dự kiến thay cho bằng chứng ai đã duyệt.

“Yêu cầu” cũng có thể chỉ phiếu nghiệp vụ, lệnh API hoặc thông điệp gửi lại. Cần xác định ngữ cảnh. Không buộc mọi hệ thống đổi hết tên trường ngay, nhưng phải có ánh xạ khái niệm rõ.

Có thể thêm vào bảng thuật ngữ:

- Tên chuẩn trong phạm vi.
- Từ đồng nghĩa được chấp nhận và cách dùng.
- Từ dễ nhầm hoặc nên tránh trong tài liệu đó.
- Ví dụ và phản ví dụ.
- Khái niệm liên quan.
- Nguồn, người có thể xác nhận và trạng thái định nghĩa.

Ví dụ với T10 “Đã phân công”, phản ví dụ là “người nhận đã hoàn thành duyệt”. Hai trạng thái không tương đương chỉ vì giao diện cũ cùng dùng chữ “xong”.

Một thuật ngữ không nhất thiết có một nghĩa duy nhất cho mọi miền nghiệp vụ. Nếu hai miền có cách dùng hợp lệ khác nhau, ghi phạm vi và quan hệ, tránh ép gộp rồi làm sai cả hai.

## 5. Cấu trúc một mục quy tắc trong danh mục

| Trường | Mục đích |
|---|---|
| Mã ổn định | Liên kết quy tắc dù tên hoặc cách trình bày thay đổi |
| Tên ngắn | Giúp tìm và trao đổi |
| Phát biểu chuẩn hóa | Điều kiện, ràng buộc hoặc kết quả có thể kiểm chứng |
| Loại | Ví dụ điều kiện hợp lệ, trình tự, phân cấp hoặc suy luận theo phạm vi |
| Đối tượng/phạm vi | Áp dụng cho đối tượng nào, ở điều kiện nào |
| Điều kiện trước | Điều gì phải được xác nhận trước đánh giá |
| Đầu vào/đầu ra | Khái niệm và đơn vị được sử dụng |
| Thuật ngữ liên quan | Mã hoặc liên kết định nghĩa |
| Nguồn/căn cứ | Nơi phát biểu được cung cấp hoặc xác nhận |
| Phiên bản/hiệu lực | Bản nào áp dụng khi nào; phần chưa biết không tự điền |
| Trạng thái | Ứng viên, đã xác nhận trong phạm vi, mâu thuẫn, thay thế theo quy ước đã thống nhất |
| Ngoại lệ/câu hỏi | Ngoại lệ có căn cứ và nội dung còn mở |
| Quan hệ sử dụng | BPMN, DMN, yêu cầu, dữ liệu và ca kiểm chứng |

Không tự gán người duyệt danh mục hoặc ngày hiệu lực trong tổ chức khi chưa có dữ liệu. Với bài tập, nguồn là quy tắc giả lập đã cung cấp; quyền xác nhận/hiệu lực thực tế chưa được nêu.

Quy tắc nên đủ nhỏ để một phát biểu có một ý nghĩa chính và dễ kiểm chứng, nhưng không xé nhỏ đến mức mất điều kiện trước. Khi tách ngưỡng thành hai quy tắc, cả hai vẫn cần tiền hợp lệ và chứng từ đủ.

## 6. Danh mục quy tắc mẫu cho bài tập

| Mã | Tên | Phát biểu trong phạm vi | Thuật ngữ chính |
|---|---|---|---|
| BR01 | Điều kiện tiền hợp lệ | Số tiền đạt điều kiện khi là số nguyên dương | T04, T05 |
| BR02 | Kiểm tra tiền trước | Việc kiểm tra tiền phải xảy ra trước khi đi tiếp tới kiểm tra chứng từ và chọn cấp | T02, T04, T05 |
| BR03 | Trả bổ sung trước chọn cấp | Nếu tiền hợp lệ và kết quả chứng từ thiếu, phải trả bổ sung trước khi chọn cấp duyệt | T02, T05, T07, T09 |
| BR04 | Cấp dưới ngưỡng | Khi tiền hợp lệ, chứng từ đủ và tiền dưới 20.000.000 đồng, cấp yêu cầu là trưởng bộ phận | T04, T05, T06, T09 |
| BR05 | Cấp từ ngưỡng | Khi tiền hợp lệ, chứng từ đủ và tiền từ 20.000.000 đồng, cấp yêu cầu là giám đốc | T04, T05, T06, T09 |

BR01 là điều kiện giá trị; BR02 là ràng buộc thứ tự. BR04/BR05 chỉ đánh giá trong miền đã hợp lệ, đủ chứng từ. Không để số tiền 0 hoặc trạng thái chưa xác minh rơi vào nhánh ngưỡng như thể đã đạt điều kiện.

Các phát biểu trên chưa quy định cách thông báo/trả/giữ khi tiền sai, cũng chưa quy định danh mục chứng từ hoặc người dùng cụ thể. “Chưa có ngoại lệ được cung cấp” không có nghĩa BA đã chứng minh không bao giờ có ngoại lệ trong tổ chức.

### Một mục chi tiết minh họa: BR05

| Trường | Nội dung bài tập |
|---|---|
| Mã | BR05 |
| Tên | Cấp từ ngưỡng |
| Điều kiện trước | T05 tiền hợp lệ; T06 chứng từ đủ được xác minh |
| Điều kiện | T04 số tiền ≥20.000.000 đồng |
| Kết quả | T09 cấp yêu cầu = giám đốc |
| Phạm vi | Xác định cấp cho lượt đủ điều kiện, chưa phải quyết định chấp thuận cuối |
| Nguồn | Quy tắc giả lập được cung cấp trong bài |
| Trạng thái trong bài | Có căn cứ để tự đối chiếu ca học tập |
| Phiên bản/hiệu lực tổ chức | Chưa được cung cấp; cần xác nhận nếu áp dụng thực tế |
| Ví dụ đạt | 20.000.000 đồng, hợp lệ, đủ chứng từ → giám đốc |
| Phản ví dụ về miền áp dụng | 25.000.000 đồng thiếu chứng từ → trả bổ sung trước chọn cấp, chưa đánh giá BR05 để phân công |
| Câu hỏi mở | Ánh xạ người dùng, phạm vi quyền và duyệt thay nếu có |

Kết quả BR05 không được đổi thành “tự động duyệt”. Chọn cấp, phân công người và quyết định duyệt cuối là các hành vi khác nhau.

## 7. Liên kết quy tắc với thuật ngữ và hiện vật sử dụng

Một quan hệ đơn giản có thể là:

```text
Thuật ngữ T04/T05/T06/T09
  → BR04/BR05
      → Điểm chọn cấp trong BPMN
      → Bảng quyết định hoặc DMN nếu sử dụng
      → Yêu cầu phân luồng
      → Ca biên 19.999.999 / 20.000.000 / 20.000.001
      → Dữ liệu đối soát cấp thực tế
```

Đây là sơ đồ quan hệ bằng văn bản, không phải mô hình BPMN hoặc DMN hoàn chỉnh.

Bảng liên kết có thể dùng các định danh học tập:

| Quy tắc | Nơi dùng trong quy trình/quyết định | Ca kiểm chứng | Dữ liệu cần |
|---|---|---|---|
| BR01/BR02 | Kiểm tra tiền trước các bước sau | 0, số âm, số dương không nguyên | Giá trị, kết quả và mốc kiểm tra |
| BR03 | Nhánh thiếu chứng từ | 25 triệu thiếu, trả trước chọn cấp | Kết quả chứng từ và thứ tự hành vi |
| BR04 | Chọn cấp dưới 20 triệu | 19.999.999 đồng đủ | Tiền, chứng từ, cấp yêu cầu/thực tế |
| BR05 | Chọn cấp từ 20 triệu | 20.000.000 và 20.000.001 đồng đủ | Tiền, chứng từ, cấp yêu cầu/thực tế |

Một quy tắc có thể được dùng ở nhiều nơi. Một ca cũng có thể kiểm chứng nhiều quy tắc, chẳng hạn tiền sai vừa kiểm tra điều kiện BR01 vừa kiểm tra không đi tiếp theo BR02. Không ép quan hệ luôn một–một.

Không sao chép câu chữ ở từng nơi mà không quản lý liên kết. Nếu đổi ngưỡng hoặc định nghĩa tiền hợp lệ, cần biết các mô hình, cấu hình, dữ liệu và ca nào phải được xem lại.

## 8. Quản lý phiên bản và thay đổi ý nghĩa

Mã quy tắc ổn định giúp giữ lịch sử, nhưng phải phân biệt phiên bản. Một quyết định cũ cần truy được quy tắc và dữ liệu đã dùng, không chỉ tên hiện tại trong danh mục.

Một quy trình thay đổi có thể gồm:

1. Ghi đề xuất và lý do, nguồn xác nhận cần thiết.
2. Xác định quy tắc/thuật ngữ bị ảnh hưởng và quan hệ sử dụng.
3. Phân biệt sửa cách diễn đạt với đổi ý nghĩa nghiệp vụ.
4. Kiểm chứng ca cũ, ca mới và trường hợp đang xử lý có liên quan.
5. Ghi phiên bản/hiệu lực và kết luận theo thẩm quyền thực tế.
6. Cập nhật nơi sử dụng và giữ lịch sử bản cũ.

Sửa lỗi chính tả có thể không đổi ý nghĩa. Đổi “dưới 20 triệu” thành “không quá 20 triệu” thay đổi miền áp dụng, phải được nhận diện là thay đổi quy tắc. Đổi định nghĩa lượt gửi có thể thay mẫu số chỉ số dù không đổi ngưỡng.

Không tự áp ngưỡng hiện tại để viết lại mọi kết quả lịch sử. Với việc đang mở hoặc dữ liệu thay đổi, cần chính sách áp dụng đã xác nhận; danh mục giúp nhìn thấy câu hỏi chứ không tự tạo câu trả lời.

## 9. Giữ định nghĩa chỉ số liên kết nhưng tách ý nghĩa

Trong bài, dùng hai định nghĩa đo:

> M01 — Sai cấp lần đầu: số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

> M02 — Chờ sau phân công: lúc người nhận của lần phân công đó bắt đầu − lúc phân công; chỉ hoàn tất khi đã có mốc bắt đầu.

M01 liên quan T02/T03/T05/T06/T09 và BR04/BR05. M02 liên quan T03/T10/T11/T12. Đây là quy ước đo của bài tập, không tự là một SLA hoặc tiêu chí tỷ lệ cho phép.

Phiếu thiếu chứng từ chưa được chọn cấp không thuộc mẫu số M01. Nếu đã chọn trước khi trả, đó là vi phạm BR03 riêng, không được che vì nằm ngoài mẫu số sai cấp. Lượt chưa xác minh chứng từ không tự được coi là đủ.

Nếu còn chưa bắt đầu tại mốc chốt, báo T12 tuổi chờ mở. Không dùng 0 hoặc mốc chốt như một thời gian chờ hoàn tất. Nếu sai cấp rồi sửa, thời điểm người sai cấp bắt đầu không cho biết lúc đúng cấp bắt đầu.

Định nghĩa chỉ số cần cùng đơn vị với dữ liệu. Không lấy số phiếu độc nhất ở mẫu số trong khi tử số đếm lượt gửi hoặc lần phân công mà không định nghĩa khác phù hợp.

## 10. Ví dụ độc lập về thuật ngữ và khóa nhận diện

### Yêu cầu hoàn và lần nhận thông điệp

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. “Đơn hàng”, “yêu cầu hoàn” và “lần nhận thông điệp” cần là ba khái niệm phân biệt.

Giả định hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác, tổng hoàn là 500.000 đồng, còn 400.000 đồng. Có thể có ba lần nhận nhưng không phải ba yêu cầu hoàn nghiệp vụ. Không dùng mã đơn hàng đơn độc để coi mọi lần hoàn là trùng; không xóa mọi event cùng yêu cầu vì còn các mốc vòng đời hợp lệ.

### Vận đơn và sự kiện giao hàng

Sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Trong tình huống này, khóa đối soát là mã vận đơn + mã sự kiện. Hai vận đơn khác nhau không bị gộp chỉ vì cùng mã sự kiện; cùng cặp khóa khác nội dung cần đối soát.

Mã sự kiện là định danh, không tự là thứ tự thời gian. Thời điểm nhận khác thời điểm nghiệp vụ xảy ra. Thiếu một bản tin chưa chứng minh bước nghiệp vụ không có. Những định nghĩa này cần được giữ khi tạo quy tắc dữ liệu hoặc phân tích log.

Hai ví dụ độc lập với phiếu phân luồng. Không cộng đơn hàng, thông điệp hoặc sự kiện vào mẫu số M01/M02.

## 11. Bài thực hành với phiếu và lượt

### Đề bài

Có sáu lượt giả lập thuộc năm phiếu. P04 có lượt đầu thiếu chứng từ và lượt sau đủ. Số tiền có đơn vị đồng. Các thời điểm cùng ngày, cùng múi giờ; mốc chốt 11:00. Dữ liệu lần phân công đầu tiên của lượt đủ điều kiện được giả định đầy đủ.

| Phiếu/lượt | Số tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| P01/L1 | 19.000.000 | Đủ | Trưởng bộ phận | 10:00 | 10:10 |
| P02/L1 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 10:05 | 10:25 |
| P03/L1 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| P04/L1 | 25.000.000 | Thiếu; trả bổ sung lúc 09:50, trước chọn cấp | Chưa chọn | — | — |
| P04/L2 | 25.000.000 | Lượt bổ sung, đã kiểm tra tiền và đủ chứng từ trước phân công | Giám đốc | 10:10 | 10:40 |
| P05/L1 | 18.000.000 | Đủ; còn chưa bắt đầu tại 11:00 | Trưởng bộ phận | 10:20 | — |

Không có thời điểm đúng cấp bắt đầu sau chuyển lại của P02/L1. Dấu “—” không phải 0; bảng chưa cung cấp ai đã duyệt cuối cùng.

Thực hiện:

1. Chọn mã thuật ngữ cho phiếu, lượt, lần phân công, cấp và trạng thái đang chờ trong ví dụ.
2. Đếm phiếu/lượt và giải thích vì sao P04/L1 với P04/L2 không bị gộp trong phép đo theo lượt.
3. Lập mục BR05 với điều kiện trước, phát biểu, thuật ngữ, nguồn, ca và câu hỏi mở.
4. Chỉ ra lỗi trong câu “mọi phiếu không quá 20 triệu được tự động duyệt bởi trưởng bộ phận”.
5. Viết liên kết từ BR03 tới quy trình, dữ liệu và ca chấp nhận.
6. Tính M01/M02 theo định nghĩa, báo tuổi chờ mở và nêu điều chưa tính được.
7. Nếu đổi định nghĩa “lượt gửi”, những hiện vật/chỉ số nào cần xem lại?
8. Nếu chỉ đổi nhãn hiển thị “đã giao việc” thành “đã phân công” nhưng ý nghĩa không đổi, cần làm gì để tránh đứt liên kết?
9. Nêu phần chưa đủ dữ kiện trong thuật ngữ “đủ chứng từ”, quyền duyệt thay và hiệu lực quy tắc thực tế.

### Gợi ý tự đối chiếu

**Đơn vị.** Có năm phiếu và sáu lượt. T01/T02/T03 phân biệt các đối tượng; T09 là cấp yêu cầu; T10/T11/T12 giúp phân biệt đã phân công, chờ hoàn tất và tuổi chờ mở. P04/L1 chưa đủ điều kiện và đã trả, P04/L2 là lượt bổ sung đủ điều kiện; không coi là cùng một lần phân công hoặc hai phiếu mới.

**Quy tắc.** BR05 cần tiền nguyên dương, chứng từ đủ và số tiền ≥20.000.000 đồng, kết quả giám đốc. Nguồn là căn cứ giả lập của bài; hiệu lực/người xác nhận thực tế chưa được cung cấp. Câu “không quá 20 triệu tự động duyệt” làm sai biên, bỏ điều kiện tiền/chứng từ và nhầm chọn cấp với chấp thuận cuối cùng.

**Truy vết.** BR03 nối với nhánh kiểm tra chứng từ/trả bổ sung, dữ liệu kết quả và thứ tự hành vi, ca 25 triệu thiếu. Ca phải chứng minh không có chọn cấp trước trả, không chỉ kiểm tra trạng thái cuối. Cách triển khai có thể khác nhưng kết quả và điều kiện phải giữ.

**Chỉ số.** Mẫu số M01 gồm P01/L1, P02/L1, P04/L2, P05/L1: bốn lượt hợp lệ, đủ chứng từ đã có phân công đầu tiên. P02/L1 sai, tỷ lệ 1/4 = 25%. Không dùng tổng năm phiếu hoặc sáu lượt làm mẫu số định nghĩa này. Chờ hoàn tất là 10, 20, 30 phút, trung bình 20 phút. P05/L1 có tuổi chờ mở 40 phút tại 11:00, báo riêng; không đưa 0 hoặc 40 vào trung bình hoàn tất. Chưa tính được chờ tới đúng cấp bắt đầu của P02/L1 và chưa có dữ liệu phê duyệt cuối cùng.

**Thay đổi thuật ngữ.** Nếu nghĩa lượt đổi, xem lại khóa, vòng đời, quy tắc có phạm vi theo lượt, BPMN/DMN/yêu cầu/ca và mẫu số chỉ số. Nếu chỉ đổi nhãn cùng nghĩa, giữ mã và lịch sử/đồng nghĩa để liên kết không đứt; xác nhận không vô tình đổi cách hiểu.

**Phần còn mở.** Danh mục chứng từ, người dùng/phạm vi quyền, duyệt thay và hiệu lực/người xác nhận thực tế chưa được cung cấp. Không tự tạo danh sách giấy tờ, quyền thay thế hoặc ngày hiệu lực để danh mục trông hoàn chỉnh.

## 12. Kiểm tra chất lượng danh mục trước khi sử dụng

Một danh mục đủ dùng trong phạm vi nên giúp người khác:

- Tìm được quy tắc bằng mã ổn định và biết bản nào đang được nói tới.
- Hiểu đúng thuật ngữ, đơn vị, điều kiện trước và kết quả.
- Phân biệt quy tắc, cách triển khai và định nghĩa chỉ số.
- Truy được nguồn, trạng thái xác nhận và phần chưa biết.
- Lần theo quy trình/quyết định/yêu cầu/ca liên quan.
- Nhận diện biên chồng lấn, khoảng bỏ sót hoặc điều kiện bị mất khi sao chép.
- Đánh giá ảnh hưởng khi thuật ngữ hoặc quy tắc thay đổi.

Không cần điền mọi ô bằng một giá trị đoán. Một trường “chưa được cung cấp, cần xác nhận” rõ ràng tốt hơn một căn cứ hoặc quyền hạn được tự tạo.

Danh mục quy tắc và bảng thuật ngữ tạo nền chung để BA mô hình hóa và đặc tả nhất quán. Khi câu chữ, đối tượng, nguồn và quan hệ sử dụng được nối rõ, thay đổi có thể được kiểm tra bằng đúng nghĩa nghiệp vụ thay vì chỉ bằng tên trường hay vị trí trên một sơ đồ.