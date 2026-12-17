# Thiết lập quy ước tên gọi, ký pháp và mức chi tiết

## Mục tiêu bài học

Sau bài này, bạn có thể tạo một bộ quy ước đủ gọn để nhóm BA, nghiệp vụ, phát triển và kiểm thử cùng sử dụng. Bộ quy ước phải trả lời được ba câu hỏi:

- Cùng một đối tượng có đang được gọi bằng cùng một tên không?
- Người đọc có hiểu đúng ý nghĩa của ký hiệu và đường nối không?
- Tài liệu đã đủ chi tiết cho quyết định cần đưa ra, hay đang trộn nhiều tầng thông tin?

Trong BUSINESS_ANALYSIS, quy ước này nối các đầu ra khảo sát nhu cầu, BPMN, DMN, yêu cầu, tiêu chí nghiệm thu và dữ liệu đối soát. Nó không thay thế việc phân tích. Nó giúp kết quả phân tích không đổi nghĩa khi chuyển từ người này sang người khác.

## 1. Ba lớp cần thống nhất

| Lớp | Câu hỏi cần giải quyết | Ví dụ lỗi |
|---|---|---|
| Tên gọi | Đối tượng này là gì và có khác đối tượng kia không? | “Phiếu”, “đơn” và “yêu cầu” bị dùng thay thế dù có vòng đời khác nhau |
| Ký pháp | Hình, mũi tên, bảng và nhãn có ý nghĩa gì? | Mũi tên vừa chỉ thứ tự thực hiện, vừa chỉ dữ liệu mà không có chú giải |
| Mức chi tiết | Người đọc cần biết đến đâu để hoàn thành công việc? | Một sơ đồ vừa có toàn bộ quy trình vừa mô tả từng thao tác bấm nút |

Tên nhất quán nhưng định nghĩa sai vẫn gây hiểu nhầm. Sơ đồ đúng ký hiệu nhưng không thể hiện nhánh ngoại lệ quan trọng vẫn thiếu. Tài liệu rất chi tiết nhưng phục vụ sai người đọc vẫn không đạt mục đích.

Vì vậy, mỗi tài liệu nên ghi rõ: đối tượng đọc, câu hỏi cần trả lời, phạm vi, phiên bản và các tài liệu tham chiếu.

## 2. Bắt đầu từ mục đích sử dụng, không bắt đầu từ kiểu chữ

Trước khi chọn mẫu tên hoặc công cụ vẽ, hãy xác định sản phẩm cần tạo và người dùng của nó.

| Sản phẩm | Người đọc chính | Điều họ cần kiểm tra |
|---|---|---|
| Sơ đồ tổng quan | Chủ quy trình, lãnh đạo | Ranh giới, kết quả, bên chịu trách nhiệm |
| BPMN chi tiết nghiệp vụ | Người vận hành, BA, nhóm triển khai | Thứ tự công việc, bàn giao, điều kiện và ngoại lệ |
| Bảng quyết định | Chủ quy tắc, BA, kiểm thử | Tổ hợp điều kiện nào dẫn đến kết quả nào |
| Đặc tả dữ liệu/API | Phát triển, tích hợp, đối soát | Tên trường, kiểu, đơn vị, khóa và ý nghĩa trạng thái |
| Tiêu chí nghiệm thu | Nghiệp vụ, kiểm thử | Đầu vào nào phải tạo ra kết quả quan sát được nào |

Một bộ quy ước tốt không bắt tất cả sản phẩm dùng cùng cách trình bày. Nó giữ các khái niệm và liên kết nhất quán, nhưng cho phép mỗi sản phẩm diễn đạt đúng mục đích.

Ví dụ, trên màn hình có thể dùng nhãn “Số tiền đề nghị”. Trong hợp đồng dữ liệu, trường tương ứng có thể là `amount_vnd`. Hai tên không cần giống hệt nhau, nhưng phải có ánh xạ rõ ràng.

## 3. Quy ước tên gọi

### 3.1. Lập bảng thuật ngữ có ranh giới

Bảng thuật ngữ tối thiểu cần có tên chuẩn, định nghĩa, tên gọi khác và nơi sử dụng. Không chỉ lập danh sách từ viết tắt.

| Tên chuẩn | Định nghĩa trong tình huống này | Tên gọi khác cần kiểm soát |
|---|---|---|
| Phiếu đề nghị chi | Hồ sơ đề nghị phê duyệt một khoản chi bằng VND | “Phiếu chi” chỉ được coi là tên khác nếu không bị nhầm với chứng từ đã thực chi |
| Đủ chứng từ | Hồ sơ đã được xác nhận đáp ứng danh mục chứng từ áp dụng cho loại chi | Không đồng nhất với “đã tải lên một tệp” |
| Cấp duyệt | Vai trò có thẩm quyền xử lý phiếu đủ điều kiện theo số tiền | Không phải tên của một cá nhân đang giữ chức vụ |
| Trả lại để bổ sung | Kết quả kiểm tra hồ sơ yêu cầu người lập bổ sung chứng từ | Khác từ chối phê duyệt nội dung khoản chi |
| Phân cấp duyệt | Xác định vai trò cần duyệt | Khác hành động chấp thuận hoặc từ chối của người duyệt |

Nếu hai phòng dùng cùng một từ với hai nghĩa, thêm phạm vi hoặc chọn hai tên riêng. Chẳng hạn, “khách hàng đang hoạt động” trong CRM có thể khác trong hệ thống kế toán. BA phải làm rõ nghĩa trước khi chuẩn hóa tên.

### 3.2. Đặt tên theo loại đối tượng

Các mẫu dưới đây là quy ước minh họa của nhóm, không phải yêu cầu mọi tổ chức phải dùng đúng mẫu này.

| Loại đối tượng | Mẫu tên | Ví dụ |
|---|---|---|
| Quy trình | Động từ + đối tượng, thể hiện kết quả chính | Xử lý phiếu đề nghị chi |
| Công việc | Động từ cụ thể + đối tượng | Kiểm tra số tiền; Xác nhận đủ chứng từ |
| Sự kiện | Sự việc đã xảy ra hoặc điều kiện kích hoạt | Đã nhận phiếu; Đã nhận chứng từ bổ sung |
| Điểm rẽ nhánh | Câu hỏi có đáp án rõ | Số tiền hợp lệ? |
| Nhánh ra | Điều kiện hoặc kết quả, không đặt tên mơ hồ | Hợp lệ; Không hợp lệ |
| Quyết định | Kết quả cần xác định | Xác định cấp duyệt |
| Vai trò | Chức năng hoặc vị trí chịu trách nhiệm | Người lập phiếu; Trưởng bộ phận; Giám đốc |
| Quy tắc | Phát biểu điều kiện và kết quả | Phiếu đủ điều kiện từ 20 triệu đồng thuộc cấp giám đốc |

Tránh tên “Xử lý”, “Kiểm tra”, “OK”, “Khác” nếu người đọc phải hỏi thêm mới hiểu. “Kiểm tra hồ sơ” cũng có thể quá rộng: kiểm tra định dạng tiền, sự đầy đủ chứng từ và thẩm quyền là ba việc khác nhau.

Không nhét mọi điều kiện vào tên công việc. Tên “Xác định cấp duyệt” được giữ ngắn; ngưỡng tiền nằm trong quy tắc có mã và phiên bản.

### 3.3. Tách mã định danh khỏi nhãn hiển thị

Một mã ổn định giúp theo dõi đối tượng khi tên hiển thị thay đổi:

| Mã | Đối tượng | Nhãn hiển thị |
|---|---|---|
| PROC-AP-001 | Quy trình | Xử lý phiếu đề nghị chi |
| DEC-AP-001 | Quyết định | Xác định cấp duyệt |
| BR-AP-003 | Quy tắc | Phân cấp trưởng bộ phận |
| AC-AP-005 | Tiêu chí nghiệm thu | Phiếu tại ngưỡng 20 triệu đồng |

Đổi “Phân luồng duyệt” thành “Xác định cấp duyệt” không nhất thiết tạo đối tượng mới. Nếu ý nghĩa hoặc phạm vi thay đổi, phải đánh giá tác động và cập nhật phiên bản, không chỉ sửa nhãn. Không tái sử dụng mã đã ngừng dùng cho một đối tượng khác.

Không đưa người phụ trách hoặc một ngưỡng dễ thay đổi vào mã. Mã `BR-20TR-ANH-NAM` sẽ nhanh chóng mất ý nghĩa khi đổi ngưỡng hoặc đổi nhân sự.

### 3.4. Quy ước dữ liệu phải bao gồm ý nghĩa

Một trường có tên đẹp nhưng thiếu đơn vị vẫn không đủ để triển khai.

| Trường minh họa | Ý nghĩa và ràng buộc |
|---|---|
| `request_id` | Mã phiếu ổn định, dùng liên kết yêu cầu, quyết định và kết quả kiểm thử |
| `amount_vnd` | Số tiền bằng VND; đầu vào hợp lệ phải là số nguyên dương |
| `documents_complete` | Giá trị logic cho biết đã xác nhận đủ chứng từ; không suy ra chỉ từ số tệp |
| `expected_approver_role` | Vai trò theo quy tắc; chỉ xác định khi tiền hợp lệ và chứng từ đầy đủ |
| `assigned_approver_role` | Vai trò thực tế được hệ thống gán, dùng đối chiếu với vai trò kỳ vọng |
| `ready_at` | Thời điểm phiếu hợp lệ và đủ chứng từ được đưa vào bước chờ duyệt |
| `approval_started_at` | Thời điểm bắt đầu thao tác duyệt, không phải thời điểm duyệt xong |

Quy ước bổ sung cho bài này:

- Dữ liệu máy dùng số nguyên đầy đủ, ví dụ `20000000`; nhãn cho người đọc có thể hiển thị “20.000.000 đồng”.
- Không truyền giá trị `20` rồi ngầm hiểu là “triệu đồng”.
- Thời điểm có ngày, giờ và độ lệch múi giờ, ví dụ `2026-05-10T09:00:00+07:00`.
- Phân biệt giá trị sai, giá trị chưa biết và trường không áp dụng. Không dùng số `0` để thay cho “chưa có số tiền”.
- Nếu hệ thống nguồn gửi chuỗi định dạng tiền, đặc tả riêng cách chuyển đổi trước kiểm tra. Không để mỗi hệ thống tự đoán dấu chấm là phân cách hàng nghìn hay phần thập phân.

## 4. Quy ước ký pháp

### 4.1. Chọn ký pháp theo câu hỏi

- Dùng BPMN để thể hiện công việc, sự kiện, rẽ nhánh và bàn giao trong quy trình.
- Dùng bảng quyết định hoặc DMN để làm rõ quan hệ giữa đầu vào, điều kiện và kết quả quyết định.
- Dùng bảng thuật ngữ và từ điển dữ liệu để định nghĩa khái niệm, trường, đơn vị.
- Dùng bảng truy vết để nối nhu cầu, quy tắc, yêu cầu và kiểm thử.

Không ép sơ đồ quy trình chứa tất cả công thức, cấu trúc API và tiêu chí nghiệm thu. Khi một chi tiết đã có nơi quản lý chính, sơ đồ chỉ cần dẫn tới mã tương ứng.

### 4.2. Thỏa thuận một tập ký hiệu đủ dùng

Với BPMN, nhóm có thể bắt đầu từ tập ký hiệu nhỏ nhưng phải dùng đúng nghĩa:

| Thành phần | Cách dùng trong quy ước của nhóm |
|---|---|
| Sự kiện bắt đầu/kết thúc | Xác định điều gì khởi động và kết quả nào kết thúc phạm vi đang mô tả |
| Công việc | Một đơn vị công việc có đầu vào và kết quả rõ |
| Cổng loại trừ | Chọn một nhánh theo điều kiện; các nhánh phải rõ để tránh hiểu là chạy đồng thời |
| Luồng tuần tự | Thể hiện thứ tự thực hiện trong một pool |
| Luồng thông điệp | Thể hiện trao đổi giữa các bên tham gia được mô hình hóa bằng các pool khác nhau |
| Lane | Phân chia trách nhiệm trong pool theo vai trò đã định nghĩa |
| Quy trình con | Gom chi tiết có thể mở sang một sơ đồ riêng |

Không dùng luồng tuần tự để nối xuyên hai pool. Không dùng mũi tên dữ liệu thay cho thứ tự thực hiện. Nếu cần yếu tố ngoài tập ký hiệu đang áp dụng, bổ sung hướng dẫn trước khi sử dụng.

Đối với bảng quyết định, cần công bố rõ:

1. Đầu vào và miền giá trị được phép.
2. Đầu ra và ý nghĩa từng kết quả.
3. Ký hiệu “không áp dụng” hoặc “không cần xét”.
4. Cách xử lý khi không có hoặc có nhiều quy tắc khớp.
5. Điều kiện nào phải được kiểm tra trước.

Nếu công cụ hỗ trợ DMN, chính sách chọn quy tắc phải được cấu hình phù hợp với bảng. Không gọi một bảng là mô hình DMN hoàn chỉnh chỉ vì nó được trình bày theo hàng và cột.

### 4.3. Không để màu sắc trở thành ngôn ngữ duy nhất

Màu có thể phân biệt hệ thống hoặc nhóm thông tin, nhưng kết quả quan trọng vẫn cần nhãn. Một nhánh “Trả lại để bổ sung” không nên chỉ được nhận diện bằng màu đỏ.

Mỗi sơ đồ phải có chú giải cho quy ước riêng. Nếu dùng một lưu đồ đơn giản để thảo luận, ghi rõ đó là lưu đồ minh họa, không tuyên bố nó là BPMN hợp lệ chỉ vì có ô và mũi tên.

## 5. Quy ước mức chi tiết

Mức chi tiết phụ thuộc vào quyết định cần đưa ra, không phụ thuộc việc sơ đồ có vừa một trang hay không. Có thể dùng bốn mức nội bộ sau; đây là cách phân tầng của bài học, không phải hệ đánh số bắt buộc của BPMN.

| Mức | Nội dung | Ví dụ |
|---|---|---|
| L0: Bối cảnh | Phạm vi, bên tham gia, đầu vào và kết quả | Ai gửi phiếu, ai chịu trách nhiệm, quy trình kết thúc ở đâu |
| L1: Quy trình nghiệp vụ | Các bước chính, vai trò và đường đi quan trọng | Kiểm tra tiền → kiểm tra chứng từ → xác định cấp duyệt |
| L2: Chi tiết một bước | Điều kiện, ngoại lệ, quyết định hoặc bàn giao cụ thể | Cách xử lý thiếu chứng từ trước phân cấp |
| L3: Đặc tả triển khai/kiểm thử | Trường dữ liệu, sự kiện, tiêu chí nghiệm thu, kiểm tra biên | `amount_vnd = 20000000` phải trả cấp giám đốc khi đủ chứng từ |

Giữ các công việc trên cùng sơ đồ ở mức tương đối đồng đều. “Quản lý tài chính” và “Bấm nút Gửi” thường không nên đứng cạnh nhau như hai công việc cùng cấp.

Khi tách một quy trình con, ghi rõ:

- Mã và tên bước cha.
- Đầu vào, đầu ra và điều kiện bắt đầu.
- Vai trò chịu trách nhiệm.
- Kết quả bình thường và ngoại lệ trả về bước cha.
- Tài liệu chi tiết và phiên bản đang áp dụng.

Một sơ đồ L1 có thể dẫn tới bảng quyết định L2 mà không cần sao chép toàn bộ quy tắc. Khi thay đổi bảng quyết định, nhóm kiểm tra liên kết này thay vì sửa nhiều bản sao không đồng bộ.

**Điểm dừng hợp lý:** dừng phân rã khi người đọc mục tiêu có thể đưa ra quyết định cần thiết và kiểm chứng kết quả. Nếu còn câu hỏi có thể làm hai người triển khai ra hai hành vi khác nhau, cần bổ sung chi tiết hoặc dẫn tới đặc tả liên quan.

## 6. Ví dụ xuyên suốt: phiếu đề nghị chi

### 6.1. Dữ kiện và thứ tự bắt buộc

Tình huống giả lập có bốn quy tắc:

| Mã | Quy tắc |
|---|---|
| BR-AP-001 | Kiểm tra số tiền trước; số tiền phải là số nguyên dương |
| BR-AP-002 | Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| BR-AP-003 | Phiếu hợp lệ, đủ chứng từ và dưới 20.000.000 đồng thuộc cấp trưởng bộ phận |
| BR-AP-004 | Phiếu hợp lệ, đủ chứng từ và từ 20.000.000 đồng thuộc cấp giám đốc |

Kết quả “cấp giám đốc” chỉ xác định nơi cần duyệt. Nó không có nghĩa giám đốc đã chấp thuận khoản chi.

Ở mức L1, có thể diễn đạt bằng lưu đồ văn bản dưới đây. Đây là minh họa logic, không phải sơ đồ BPMN:

```text
Nhận phiếu
  → Kiểm tra số tiền
      Không hợp lệ → Thông báo lỗi số tiền; chưa chọn cấp duyệt
      Hợp lệ → Kiểm tra chứng từ
          Thiếu → Trả lại để bổ sung; chưa chọn cấp duyệt
          Đủ → Xác định cấp duyệt [DEC-AP-001]
              Dưới 20.000.000 đồng → Trưởng bộ phận
              Từ 20.000.000 đồng → Giám đốc
```

Ở mức L2, quyết định DEC-AP-001 chỉ nhận phiếu đã qua hai kiểm tra đầu. Đầu vào là số tiền hợp lệ bằng VND. Hai dải `0 < amount_vnd < 20000000` và `amount_vnd >= 20000000` không chồng lấn và bao phủ mọi giá trị trong miền đầu vào đó.

Nếu chọn biểu diễn cả kiểm tra tiền và chứng từ trong một bảng lớn, phải thể hiện rõ mức ưu tiên của hai kiểm tra. Không đặt một hàng “từ 20 triệu → giám đốc” áp dụng cho cả phiếu thiếu chứng từ.

### 6.2. Chuẩn hóa cách gọi chỉ số

Đề bài yêu cầu đo thời gian chờ và tỷ lệ sai cấp. Hai nhãn này chưa đủ để làm báo cáo. Bộ quy ước của ví dụ chọn đơn vị đo như sau:

| Chỉ số | Định nghĩa |
|---|---|
| Thời gian chờ duyệt | Với một lượt trình duyệt, khoảng thời gian liên tục từ `ready_at` đến `approval_started_at`, tính bằng phút |
| Tỷ lệ sai cấp | Số lượt đủ điều kiện có vai trò được gán lần đầu khác vai trò kỳ vọng, chia tổng số lượt đủ điều kiện đã được gán cấp trong kỳ, nhân 100% |

Một “lượt trình duyệt” có mã riêng. Gửi bổ sung rồi trình lại tạo lượt mới. Việc sửa cấp trong cùng lượt không được tính thành một lượt mới để làm giảm tỷ lệ sai.

Các điểm cần ghi rõ cùng chỉ số:

- Thời gian chờ không bao gồm khoảng bổ sung chứng từ trước `ready_at`, nhưng bao gồm chậm trễ sửa sai cấp sau mốc đó.
- Lượt chưa bắt đầu duyệt chưa có thời gian chờ hoàn tất. Báo riêng số lượt đang chờ và tuổi chờ hiện tại, không ghi thành 0 phút.
- Phiếu sai tiền hoặc thiếu chứng từ không thuộc mẫu phân cấp. Nếu chúng vẫn bị gán cấp, ghi riêng lỗi “phân cấp khi chưa đủ điều kiện”, không để lọt khỏi báo cáo chất lượng.
- Với tỷ lệ sai cấp, chọn kỳ theo thời điểm gán cấp lần đầu. Nếu mẫu số bằng 0, báo “không có dữ liệu”, không báo 0% như một thành tích.
- Các lượt bị hủy sau khi đã đủ điều kiện cần có số lượng và cách xử lý riêng trong báo cáo, không âm thầm bỏ khỏi dữ liệu.

Ví dụ hai lượt đã bắt đầu duyệt có thời gian chờ 30 và 50 phút thì trung bình của hai lượt hoàn tất này là 40 phút. Nếu một trong hai bị gán sai cấp lần đầu, tỷ lệ sai cấp là 1/2 = 50%. Không suy rộng kết quả đó sang những lượt còn đang chờ chưa được nêu trong mẫu.

Mục đích của ví dụ là cho thấy định nghĩa chỉ số cũng thuộc quy ước. Cùng tên “thời gian chờ” nhưng khác mốc bắt đầu sẽ tạo ra kết luận khác nhau về giá trị sau thay đổi.

## 7. Đưa quy ước vào cách làm việc

Một bộ quy ước có thể bắt đầu bằng một trang với các mục:

1. Phạm vi áp dụng và người sử dụng.
2. Bảng thuật ngữ ưu tiên, từ đồng nghĩa và từ cần tránh.
3. Mẫu tên, mã định danh và tên trường.
4. Tập ký pháp, chú giải và cách dẫn tài liệu chi tiết.
5. Phân tầng mức chi tiết, điều kiện tách sơ đồ.
6. Ví dụ đạt yêu cầu và ví dụ dễ hiểu sai.
7. Người phê duyệt, phiên bản, ngày áp dụng và cách ghi ngoại lệ.

Phân định trách nhiệm cũng cần rõ:

- BA quản lý tính nhất quán của thuật ngữ, mã và liên kết.
- Chủ quy trình xác nhận nghĩa nghiệp vụ và phạm vi trách nhiệm.
- Chủ quy tắc xác nhận điều kiện, ngưỡng và kết quả.
- Nhóm phát triển xác nhận ánh xạ sang trường dữ liệu và hợp đồng tích hợp.
- Nhóm kiểm thử dùng cùng thuật ngữ và mã quy tắc trong tiêu chí nghiệm thu.

Nếu công cụ chỉ hỗ trợ tên không dấu hoặc hệ thống cũ có trường `total`, không nhất thiết đổi ngay trường kỹ thuật. Ghi ánh xạ từ tên cũ sang nghĩa chuẩn, chỉ rõ nơi chuyển đổi và hạn chế áp dụng. Không giả vờ hai tên là cùng nghĩa nếu chưa kiểm tra dữ liệu.

Khi sửa quy ước, phân biệt thay đổi cách trình bày với thay đổi ý nghĩa. Đổi màu không nên làm thay đổi quy tắc. Đổi nghĩa “đủ chứng từ” phải kéo theo xem xét yêu cầu, bảng quyết định, kiểm thử và báo cáo liên quan.

## 8. Bài thực hành

### Đề bài

Một bản nháp ghi:

> User gửi đơn → Check → Nếu OK thì Boss duyệt. Tổng tiền = 20. Chỉ số: thời gian xử lý và lỗi duyệt.

Bản nháp chưa có đơn vị tiền, định nghĩa “OK”, vai trò “Boss”, thứ tự kiểm tra hay mốc đo thời gian. Dùng bốn quy tắc ở mục 6 để sửa.

Sản phẩm cần nộp:

1. Bảng thuật ngữ gồm ít nhất năm khái niệm, trong đó phân biệt trả bổ sung, phân cấp và phê duyệt.
2. Bộ tên cho ba bước kiểm tra số tiền, kiểm tra chứng từ và xác định cấp; đặt mã cho quyết định phân cấp.
3. Lưu đồ văn bản L1 cùng mô tả nơi lưu quy tắc L2. Ghi rõ ký pháp đang dùng.
4. Từ điển cho số tiền, trạng thái đủ chứng từ và vai trò kỳ vọng.
5. Định nghĩa hai chỉ số thời gian chờ và tỷ lệ sai cấp, gồm mẫu số, đơn vị và cách xử lý thiếu mốc thời gian.
6. Kết quả mong đợi cho sáu ca sau.

| Ca | Số tiền bằng VND | Đủ chứng từ |
|---|---:|---|
| T01 | 0 | Không |
| T02 | -1 | Có |
| T03 | 19.999.999,5 | Có |
| T04 | 19.999.999 | Có |
| T05 | 20.000.000 | Không |
| T06 | 20.000.000 | Có |

Trong bảng trên, cách viết số dành cho người đọc: dấu chấm phân cách hàng nghìn, dấu phẩy chỉ phần thập phân. Khi tạo dữ liệu máy, phải biểu diễn theo hợp đồng dữ liệu đã chọn.

### Tự đối chiếu

| Ca | Kết quả đúng | Điểm kiểm tra quy ước |
|---|---|---|
| T01 | Lỗi số tiền; chưa chọn cấp | Kiểm tra tiền trước, không ưu tiên thông báo thiếu chứng từ |
| T02 | Lỗi số tiền; chưa chọn cấp | Số âm không thuộc miền hợp lệ |
| T03 | Lỗi số tiền; chưa chọn cấp | Số dương nhưng không nguyên vẫn không hợp lệ |
| T04 | Cấp trưởng bộ phận | Dưới ngưỡng và đủ chứng từ |
| T05 | Trả lại để bổ sung; chưa chọn cấp | Không chọn giám đốc chỉ vì đạt ngưỡng tiền |
| T06 | Cấp giám đốc | Đúng biên 20.000.000 đồng thuộc nhánh “từ” |

Bài đạt yêu cầu khi một người không tham gia buổi thảo luận ban đầu vẫn có thể đọc, đặt tên đúng, xác định đúng đường đi và viết tiêu chí nghiệm thu cho sáu ca mà không phải tự đoán thêm.

## 9. Checklist sử dụng trước khi chia sẻ

- Mỗi thuật ngữ quan trọng có một nghĩa trong phạm vi đã công bố.
- Mỗi bước có tên nói rõ hành động và đối tượng.
- Mã định danh ổn định, không phụ thuộc người giữ vai trò.
- Kiểu dữ liệu, đơn vị tiền và múi giờ được ghi rõ.
- Sơ đồ có ký pháp và chú giải phù hợp, không dùng màu làm dấu hiệu duy nhất.
- Các phần tử cùng sơ đồ có mức chi tiết tương đối đồng đều.
- Chi tiết tách ra có liên kết tới bước cha và đầu vào, đầu ra rõ ràng.
- Trình tự kiểm tra không làm thay đổi quy tắc nghiệp vụ.
- Chỉ số có đơn vị quan sát, mốc đo và cách xử lý dữ liệu chưa hoàn tất.
- Phiên bản và người chịu trách nhiệm xác nhận đã được ghi nhận.

**Điểm cốt lõi:** quy ước có giá trị khi giảm những chỗ người đọc phải đoán. Ưu tiên những quy ước bảo vệ ý nghĩa nghiệp vụ, ranh giới trách nhiệm và khả năng kiểm chứng trước những quy định thuần hình thức.
