# Lựa chọn công cụ mô hình hóa quy trình, quyết định và thông tin

Một nhóm BA có thể vẽ quy trình rất nhanh nhưng vẫn không trả lời được ba câu hỏi: quy tắc nào quyết định người duyệt, trường dữ liệu nào làm đầu vào, và bản nào đã được nghiệp vụ chấp thuận. Chọn công cụ vì giao diện đẹp thường không giải quyết được khoảng trống đó.

Trong BUSINESS_ANALYSIS, công cụ phải giúp biến nhu cầu thành mô hình có thể trao đổi, kiểm tra và liên kết với đặc tả, kiểm thử, nghiệm thu. Bài này hướng dẫn chọn **nhóm năng lực và bộ công cụ tối thiểu**, không giới thiệu sản phẩm hay đánh giá nhà cung cấp cụ thể.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt nhu cầu mô hình hóa quy trình, quyết định và thông tin.
- Chuyển nhu cầu sử dụng thành điều kiện bắt buộc và tiêu chí chấm điểm.
- Thiết kế một thử nghiệm ngắn bằng dữ liệu giả lập để kiểm chứng năng lực công cụ.
- Chọn một công cụ hoặc một bộ công cụ có phân định trách nhiệm rõ ràng.
- Lập hồ sơ quyết định gồm bằng chứng, giới hạn, chi phí vận hành và cách rời công cụ.

## 1. Chọn theo sản phẩm bàn giao và người sử dụng

Trước khi mở bản dùng thử, hãy xác định mô hình được tạo để làm gì. Bản dùng để thảo luận trong một buổi khảo sát không cần cùng mức quản trị với bản dùng để triển khai và nghiệm thu.

| Đối tượng cần mô hình hóa | Câu hỏi nghiệp vụ | Sản phẩm bàn giao điển hình | Năng lực công cụ cần kiểm chứng |
|---|---|---|---|
| Quy trình | Ai làm gì, theo thứ tự nào, có ngoại lệ nào? | Sơ đồ BPMN, mô tả hoạt động, vai trò, đầu vào và đầu ra | Phần tử BPMN phù hợp, kiểm tra cấu trúc, quản lý phiên bản, xuất mô hình có cấu trúc |
| Quyết định | Với dữ kiện này, kết quả phải là gì? | Mô hình quyết định DMN, bảng quyết định, bộ ví dụ kiểm tra | Kiểu dữ liệu, biểu thức điều kiện, chính sách khớp, phát hiện khoảng trống hoặc chồng lấn, chạy ca kiểm tra nếu cần |
| Thông tin | Khái niệm nào tồn tại, liên hệ ra sao, dữ liệu có nghĩa gì? | Mô hình khái niệm hoặc logic, ERD, từ điển dữ liệu | Thực thể, thuộc tính, quan hệ, lực lượng quan hệ, định danh, ràng buộc và xuất dữ liệu |
| Quan hệ giữa các sản phẩm | Quy tắc này phục vụ bước nào, dùng trường nào, được kiểm chứng ở đâu? | Liên kết truy vết từ yêu cầu đến mô hình và ca kiểm thử | Mã ổn định, liên kết đến phiên bản cụ thể, tìm kiếm và báo cáo tác động thay đổi |

**ERD** là sơ đồ thực thể và quan hệ. Ví dụ, một phiếu đề nghị có nhiều phiên bản nộp; mỗi phiên bản có bộ chứng từ và kết quả kiểm tra riêng. Nếu chỉ lưu một dòng hiện trạng, nhóm có thể mất dấu lần nộp nào bị trả lại và lần nào đã đủ điều kiện duyệt.

Ba loại mô hình bổ sung cho nhau:

- BPMN đặt một bước “Xác định cấp duyệt” trong luồng công việc.
- DMN diễn đạt cách suy ra cấp duyệt từ dữ kiện đã hợp lệ.
- Mô hình thông tin định nghĩa “số tiền”, “đủ chứng từ”, “phiên bản nộp” và các mốc thời gian.

Không nên nhét mọi quy tắc vào nhãn mũi tên trên sơ đồ quy trình. Cũng không nên xem các ô dữ liệu trên sơ đồ BPMN là một từ điển dữ liệu hoàn chỉnh.

### Ba mức sử dụng cần phân biệt

1. **Thảo luận:** cần sửa nhanh, dễ đọc, dễ góp ý. Có thể chấp nhận phác thảo chưa đầy đủ ký pháp nếu ghi rõ trạng thái.
2. **Đặc tả và nghiệm thu:** cần ngữ nghĩa rõ, kiểm tra được, truy vết được và có bản được duyệt.
3. **Thực thi:** cần thêm sự tương thích với bộ máy chạy, kiểu dữ liệu, biểu thức và phần mở rộng triển khai.

Xuất được hình ảnh không chứng minh công cụ đạt mức đặc tả. Xuất được tệp mô hình theo chuẩn cũng chưa chứng minh mô hình sẽ chạy đúng trong mọi hệ thống.

## 2. Các nhóm công cụ và giới hạn thường gặp

Bảng dưới mô tả các lớp năng lực. Không mặc định mọi công cụ thuộc một lớp đều có đủ tính năng được nêu; từng khả năng phải được thử.

| Nhóm công cụ | Phù hợp khi | Điểm cần kiểm tra |
|---|---|---|
| Bảng cộng tác và công cụ vẽ tổng quát | Khảo sát, phác thảo, trao đổi với nhiều vai trò | Hình vẽ có ngữ nghĩa máy đọc được hay chỉ là hình khối; có chuyển được sang mô hình chính thức mà không mất nội dung không |
| Trình biên tập BPMN hoặc DMN theo chuẩn | Cần đặc tả rõ và trao đổi mô hình với công cụ khác | Phạm vi phần tử hỗ trợ, khả năng kiểm tra, nhập lại tệp, phần mở rộng riêng |
| Công cụ mô hình dữ liệu và từ điển thông tin | Cần thống nhất thực thể, trường, quan hệ, định nghĩa | Phân biệt mô hình khái niệm, logic, vật lý; xuất danh mục; quản lý định danh và ràng buộc |
| Kho mô hình có quản trị | Nhiều nhóm cùng dùng, nhiều bản cần phê duyệt, yêu cầu truy vết cao | Quyền truy cập, lịch sử, bản chuẩn đã duyệt, liên kết giữa loại mô hình, khả năng lấy dữ liệu ra |
| Bộ máy chạy quy trình hoặc quyết định | Có yêu cầu triển khai tự động đã xác định | Khả năng tương thích thực tế, giám sát, triển khai phiên bản, xử lý lỗi; không mua chỉ vì cần vẽ sơ đồ |
| Công cụ văn bản, bảng tính và quản lý công việc | Ghi từ điển, bộ ví dụ, bình luận, liên kết yêu cầu | Quy tắc kiểm tra dữ liệu, kiểm soát phiên bản, liên kết bị hỏng, trách nhiệm duy trì |

Một nhóm có thể dùng trình biên tập BPMN, trình biên tập DMN và từ điển dữ liệu riêng. Cách này hợp lý nếu mỗi sản phẩm có nơi lưu chuẩn và có liên kết ổn định. Một công cụ tích hợp cũng có thể phù hợp, nhưng cần chứng minh việc liên kết và xuất dữ liệu, thay vì chỉ nhìn màn hình trình diễn.

**Bộ tối thiểu nên đủ dùng, không nhất thiết chỉ có một ứng dụng.**

## 3. Viết hồ sơ nhu cầu trước khi so sánh

Một hồ sơ ngắn có thể gồm sáu dòng:

- **Người dùng:** BA tạo mô hình, nghiệp vụ góp ý, kiểm thử dùng làm căn cứ, kỹ thuật đọc hoặc nhập mô hình.
- **Đầu ra:** BPMN, DMN, từ điển dữ liệu và liên kết đến yêu cầu.
- **Mức sử dụng:** đặc tả và nghiệm thu; thực thi tự động có thể nằm ngoài phạm vi.
- **Môi trường:** số người sửa đồng thời, cách đăng nhập, nơi được phép lưu dữ liệu, yêu cầu làm việc ngoại tuyến.
- **Tần suất thay đổi:** bao nhiêu bản cần đối chiếu, ai duyệt, ai được sửa bản đã duyệt.
- **Ràng buộc:** ngân sách, thời hạn triển khai, định dạng trao đổi, yêu cầu bảo mật và phương án lấy dữ liệu ra.

Đừng bắt đầu bằng “cần công cụ mạnh”. Hãy viết điều quan sát được:

> Hai BA có thể góp ý trên cùng một bản; người được quyền phê duyệt tạo được bản chốt; người chỉ có quyền xem không sửa được bản đó; bản chốt giữ được liên kết tới bảng quyết định và từ điển dữ liệu.

Một tiêu chí như vậy vừa giúp lựa chọn vừa trở thành ca nghiệm thu khi triển khai công cụ.

## 4. Lọc điều kiện bắt buộc trước khi chấm điểm

Điều kiện bắt buộc là ràng buộc không được bù bằng điểm mạnh khác. Chẳng hạn, giao diện dễ dùng không bù được việc không lấy được mô hình ra khỏi hệ thống.

Ví dụ cho nhóm cần đặc tả và nghiệm thu liên phòng ban:

| Mã | Điều kiện bắt buộc | Bằng chứng chấp nhận |
|---|---|---|
| M1 | Lưu và xuất được mô hình BPMN ở dạng có cấu trúc, giữ các phần tử đang dùng | Xuất, nhập lại bằng công cụ đích đã thống nhất; đối chiếu luồng, điều kiện và mã phần tử |
| M2 | Lưu và trao đổi được mô hình DMN; kiểm chứng được các ca quy tắc trong phạm vi | Tệp mô hình và kết quả chạy bộ kiểm tra bằng công cụ hoặc bộ máy tương thích đã chỉ định |
| M3 | Có từ điển thông tin và mã ổn định để nối với quy trình, quyết định, yêu cầu | Xuất được mã, tên, kiểu, định nghĩa và quan hệ; kiểm tra liên kết không chỉ dựa vào nhãn hiển thị |
| M4 | Phân biệt quyền xem và sửa; giữ được lịch sử và bản được chấp thuận | Thử bằng các tài khoản có quyền khác nhau; khôi phục được một bản thử |
| M5 | Đáp ứng nơi lưu, truy cập và cách lấy dữ liệu ra đã được tổ chức chấp thuận | Kết quả kiểm tra với bộ phận phụ trách; gói xuất và quy trình bàn giao thử |

Các điều kiện này là **của tình huống**, không phải yêu cầu mặc định cho mọi nhóm BA. Nhóm chỉ khảo sát ngắn hạn có thể không cần M1 và M2. Nhóm cần thực thi tự động có thể phải thêm kiểm tra tương thích triển khai.

Trạng thái mỗi điều kiện nên là:

- **Đạt:** có bằng chứng và người xác nhận.
- **Không đạt:** thử nghiệm cho kết quả không đáp ứng.
- **Chưa chứng minh:** thiếu bằng chứng, chưa được coi là đạt.

Chỉ các phương án đã chứng minh đủ điều kiện mới đi vào bảng điểm. Nếu tất cả bị loại, hãy làm rõ nhu cầu hoặc tìm phương án khác; không âm thầm hạ điều kiện để chọn ra một bên.

## 5. Dùng một lát cắt nghiệp vụ làm phép thử

Thử nghiệm nên nhỏ nhưng có trường hợp bình thường, biên, dữ liệu lỗi và ngoại lệ. Một sơ đồ “đẹp và đi thẳng” không đủ để phân biệt năng lực công cụ.

### 5.1. Tình huống giả lập

Nhóm BA cần đặc tả quy trình duyệt phiếu đề nghị với các quy tắc:

1. Trước tiên, số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ bắt buộc, trả lại để bổ sung. Chưa chọn cấp duyệt.
3. Nếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.
4. Cần đo thời gian chờ bắt đầu duyệt và tỷ lệ chọn sai cấp duyệt.

Đây là bài kiểm chứng công cụ mô hình hóa, không phải đánh giá hồ sơ nhà cung cấp hay so sánh giải pháp CRM.

### 5.2. Sản phẩm cần tạo trong buổi thử

**Mô hình quy trình**

Luồng tối thiểu phải thể hiện được:

```text
Nhận phiếu
  -> Kiểm tra số tiền
     -> Không hợp lệ: trả lỗi dữ liệu, chưa kiểm tra cấp duyệt
     -> Hợp lệ: kiểm tra chứng từ
        -> Thiếu: trả lại bổ sung, chưa chọn cấp duyệt
        -> Đủ: xác định cấp duyệt
           -> Trưởng bộ phận hoặc giám đốc
           -> Chờ và bắt đầu duyệt
```

Đây là mô tả luồng để dựng BPMN, không phải bản thân một sơ đồ BPMN. Trong bản chính thức, cần dùng phần tử đúng nghĩa, ghi điều kiện nhánh rõ và phân biệt trách nhiệm con người với xử lý của hệ thống.

**Mô hình quyết định**

Nên tách thành ba kết quả có quan hệ phụ thuộc:

- Kết quả kiểm tra số tiền.
- Kết quả kiểm tra khả năng đưa phiếu vào duyệt.
- Cấp duyệt, chỉ được xác định khi hai kiểm tra trước đã đạt.

Thứ tự phụ thuộc này cần được thể hiện trong đặc tả và tích hợp. Thứ tự hiển thị các hàng trong một bảng quyết định không tự bảo đảm hệ thống sẽ thực hiện đúng ba bước.

Bảng quy tắc dưới đây dùng để đối chiếu kết quả:

| Số tiền hợp lệ? | Đủ chứng từ? | Điều kiện số tiền | Kết quả xử lý | Cấp duyệt |
|---|---|---|---|---|
| Không | Không xét | Không xét | Trả lỗi dữ liệu | Không có |
| Có | Không | Bất kỳ số tiền hợp lệ | Trả lại bổ sung | Không có |
| Có | Có | Nhỏ hơn 20.000.000 | Chuyển duyệt | Trưởng bộ phận |
| Có | Có | Lớn hơn hoặc bằng 20.000.000 | Chuyển duyệt | Giám đốc |

“Không xét” mô tả bước chưa cần đánh giá; khi đưa vào công cụ DMN, phải chọn biểu thức, kiểu dữ liệu và chính sách khớp phù hợp. Không coi bảng trong tài liệu này là tệp DMN thực thi sẵn.

**Mô hình thông tin**

Ít nhất cần định nghĩa:

| Trường | Ý nghĩa và ràng buộc trong bài |
|---|---|
| request_id | Mã phiếu ổn định |
| submission_version | Số phiên bản nộp; cùng mã phiếu có thể được nộp lại |
| amount_vnd | Số tiền theo đồng; đầu vào phải vượt kiểm tra số nguyên dương |
| has_required_documents | Đủ bộ chứng từ bắt buộc hay chưa; tập ca thử dưới đây đã cho giá trị rõ |
| validation_result | Kết quả kiểm tra dữ liệu và chứng từ của phiên bản nộp |
| expected_approver_role | Cấp đúng suy ra từ phiên bản quy tắc đã chấp thuận |
| assigned_approver_role | Cấp được hệ thống phân công thực tế |
| ready_at | Thời điểm phiếu đã hợp lệ, đủ chứng từ và sẵn sàng vào duyệt |
| approval_started_at | Thời điểm người duyệt thực tế bắt đầu xử lý |
| rule_version | Phiên bản quy tắc dùng để đối chiếu |

Trong thiết kế thực, phải bổ sung quy định cho trường thiếu, giá trị không xác định và việc xác minh chứng từ. Bài thử chỉ dùng cờ chứng từ để tập trung vào lựa chọn công cụ. Không giả định hệ thống biết chứng từ đủ chỉ vì người nộp đánh dấu một ô.

Mô hình dữ liệu có thể dùng kiểu số nguyên cho số tiền đã được xác thực. Lớp tiếp nhận vẫn phải có quy tắc từ chối đầu vào không hợp lệ; không làm tròn 1,5 thành số nguyên rồi cho qua.

### 5.3. Bộ ca kiểm tra tối thiểu

Tất cả giá trị là dữ liệu giả lập. Mỗi dòng là một lần nộp độc lập.

| Ca | Số tiền đầu vào, đồng | Đủ chứng từ? | Kết quả mong đợi |
|---|---:|---|---|
| T01 | 0 | Có | Trả lỗi dữ liệu; không chọn cấp duyệt |
| T02 | -1 | Không | Trả lỗi dữ liệu trước; không trả theo nhánh thiếu chứng từ |
| T03 | 1,5 | Có | Trả lỗi dữ liệu; không làm tròn, không chọn cấp duyệt |
| T04 | 25.000.000 | Không | Trả lại bổ sung; không chọn giám đốc |
| T05 | 19.999.999 | Có | Trưởng bộ phận |
| T06 | 20.000.000 | Có | Giám đốc |
| T07 | 20.000.001 | Có | Giám đốc |

Trong T03, “1,5” là giá trị một phẩy năm theo cách viết tiếng Việt, không phải chuỗi để tự diễn giải thành 15. Khi nhập vào công cụ, sử dụng cách biểu diễn số thập phân phù hợp với bộ máy đang thử.

Bộ thử cần ghi cả kết quả kỳ vọng và kết quả thực tế. Nếu công cụ chỉ cho vẽ bảng mà không chạy được ca kiểm tra, hãy ghi đúng giới hạn đó. Nhóm có thể dùng bộ kiểm tra bên ngoài, nhưng phải xác định rõ thành phần nào chịu trách nhiệm và lưu bằng chứng ở đâu.

### 5.4. Kiểm tra mô hình có hỗ trợ đo lường không

Bốn bản ghi sau đều hợp lệ, đủ chứng từ và đã bắt đầu duyệt. Thời gian giả lập cùng ngày **05/01/2026, múi giờ UTC+07:00**. Mỗi dòng là lần phân công đầu tiên của một phiên bản nộp.

| Phiếu/phiên bản | Số tiền, đồng | Cấp được phân công | Sẵn sàng duyệt | Bắt đầu duyệt |
|---|---:|---|---|---|
| P11/1 | 15.000.000 | Trưởng bộ phận | 09:00 | 09:10 |
| P12/1 | 20.000.000 | Trưởng bộ phận | 09:00 | 09:20 |
| P13/1 | 19.999.999 | Giám đốc | 09:00 | 09:30 |
| P14/1 | 25.000.000 | Giám đốc | 09:00 | 09:20 |

Định nghĩa chỉ số cho tập thử:

```text
Thời gian chờ bắt đầu duyệt
= approval_started_at - ready_at

Tỷ lệ sai cấp lần phân công đầu
= Số phiên bản nộp được phân công lần đầu khác cấp đúng
  / Tổng số phiên bản nộp hợp lệ, đủ chứng từ đã được phân công lần đầu
  × 100%
```

Không đưa phiếu lỗi hoặc đang bổ sung chứng từ vào mẫu số sai cấp. Một phiếu nộp lại cần phân biệt bằng phiên bản nộp để không làm mất lịch sử. Với thời gian chờ, tách các trường hợp chưa bắt đầu duyệt hoặc thiếu mốc thời gian; không tự gán thời gian chờ bằng 0. Thời gian âm cần được điều tra như lỗi dữ liệu hoặc lỗi định nghĩa mốc.

Công cụ mô hình không nhất thiết phải tự tính báo cáo. Điều cần chứng minh là mô hình định nghĩa được mốc, trường và liên kết để nhóm dữ liệu có thể đối soát bằng SQL hoặc công cụ báo cáo, không phải diễn giải lại từ một bức ảnh.

## 6. Thực hiện thử nghiệm có kiểm soát

Một buổi thử nên có kịch bản và người quan sát, không chỉ xem người bán thao tác.

### Trình tự gợi ý

1. **Tạo mới:** một BA dựng lát cắt quy trình, quyết định và từ điển thông tin.
2. **Liên kết:** gắn mã cho bước quy trình, quyết định, trường và ca kiểm tra; thử đổi tên nhưng giữ mã.
3. **Kiểm tra:** chạy hoặc đối chiếu T01–T07; lưu báo cáo lỗi cấu trúc và kết quả nghiệp vụ riêng.
4. **Góp ý:** một người nghiệp vụ chỉ có quyền xem hoặc bình luận góp ý vào đúng phiên bản.
5. **Chốt bản:** người được phép chấp thuận tạo bản chuẩn; kiểm tra người không có quyền không sửa được.
6. **Thay đổi thử:** sửa một nhãn mô tả trong bản nháp, xem so sánh với bản chốt; thử khôi phục.
7. **Xuất và nhập lại:** lấy mô hình, từ điển và liên kết ra; nhập vào nơi đích đã thống nhất.
8. **Bàn giao:** nhờ một người không dự buổi thử tìm đúng quy tắc và ca kiểm tra từ mã yêu cầu.

### Bốn lớp kiểm chứng cần tách

| Lớp | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Cấu trúc và ký pháp | Mô hình có hợp lệ về cấu trúc trong phạm vi dùng không? | Báo cáo kiểm tra BPMN hoặc DMN |
| Nội dung nghiệp vụ | Mô hình có đúng quy tắc và tình huống không? | T01–T07 đạt kết quả kỳ vọng |
| Trao đổi | Nội dung cần dùng có được giữ khi chuyển công cụ không? | Đối chiếu trước và sau xuất, nhập |
| Quản trị | Nhóm có biết bản nào được duyệt và ai sửa gì không? | Lịch sử, quyền truy cập, bản chốt và liên kết |

Một bộ kiểm tra ký pháp có thể báo hợp lệ dù ranh giới 20 triệu bị mô hình hóa sai. Ngược lại, một bảng tính có thể cho đúng kết quả bảy ca nhưng chưa đáp ứng yêu cầu trao đổi DMN. Cần bằng chứng ở từng lớp.

**Xuất rồi nhập lại** phải kiểm tra cả ý nghĩa, mã và quan hệ, không chỉ bố cục. Hãy ghi rõ phần tử hoặc phần mở rộng nào bị mất, biểu thức nào không tương thích, bình luận nào không đi theo tệp. Ảnh và PDF hữu ích cho người đọc nhưng không thay thế gói mô hình có cấu trúc khi đó là điều kiện bắt buộc.

## 7. Chấm điểm các phương án đã qua vòng bắt buộc

Chỉ đặt trọng số sau khi hiểu nhu cầu và trước khi xem kết quả từng phương án. Tránh thay trọng số để hợp thức hóa lựa chọn đã thích.

### Ví dụ cấu hình giả lập

- **A:** chỉ lưu hình vẽ và tệp trình bày. Dễ phác thảo nhưng không đáp ứng M1 và M2.
- **B:** bộ trình biên tập theo chuẩn kết hợp từ điển dữ liệu và kho tài liệu nhẹ; đã chứng minh liên kết bằng mã, phân quyền và xuất dữ liệu.
- **C:** kho mô hình có quản trị tích hợp; đã chứng minh đủ điều kiện, có quy trình chấp thuận và báo cáo tác động thay đổi sâu hơn, nhưng tốn công quản trị hơn.

Đây là ba cấu hình năng lực được đặt riêng cho ví dụ. Không suy ra mọi công cụ vẽ đều giống A, hay mọi kho mô hình đều giống C.

A bị loại trước bảng điểm. Giả sử B và C đã có biên bản thử nghiệm chứng minh M1–M5. Điểm 1–5 dưới đây là dữ liệu giả lập: 5 là đáp ứng tốt nhất trong tiêu chí; với chi phí, điểm cao nghĩa là tổng chi phí và công vận hành thấp hơn.

| Tiêu chí | Trọng số | B | C | Căn cứ cần có trong đánh giá thực |
|---|---:|---:|---:|---|
| Độ phù hợp mô hình và khả năng kiểm tra | 30% | 4 | 5 | Kết quả bộ ca và kiểm tra phần tử đang dùng |
| Quản trị phiên bản và truy vết | 25% | 3 | 5 | Bản chốt, lịch sử, liên kết tác động |
| Khả năng sử dụng và cộng tác | 20% | 4 | 4 | Người dùng đích hoàn thành cùng tác vụ |
| Khả năng trao đổi và rời công cụ | 15% | 5 | 4 | Gói xuất, nhập lại, mã và quan hệ được giữ |
| Tổng chi phí và công vận hành | 10% | 4 | 2 | Giấy phép, thiết lập, học, quản trị, tích hợp, di chuyển |
| **Tổng trọng số** | **100%** | | | |

Công thức quy đổi về thang 100, với trọng số viết dưới dạng số phần trăm như 30, 25:

```text
Điểm tổng = Tổng(trọng số × điểm từ 1 đến 5) / 5

B = (30×4 + 25×3 + 20×4 + 15×5 + 10×4) / 5 = 78
C = (30×5 + 25×5 + 20×4 + 15×4 + 10×2) / 5 = 87
```

Với bộ ưu tiên này, C đứng đầu vì nhóm coi quản trị và kiểm tra mô hình là trọng tâm. Đây chưa phải kết luận mua: cần kiểm tra điều kiện triển khai, ngân sách được duyệt và các điểm còn chưa chắc chắn.

Không lấy trung bình để che thiếu bằng chứng. Nếu C chưa chứng minh được M2 thì C chưa đủ điều kiện chấm điểm, dù dự kiến được 87 điểm.

### Kiểm tra độ nhạy

Hỏi: nếu nhóm nhỏ, ít thay đổi và chi phí vận hành quan trọng hơn, lựa chọn có đổi không?

Ví dụ đổi trọng số theo thứ tự năm tiêu chí thành **25%, 5%, 15%, 20%, 35%**, vẫn tổng 100%. Giữ nguyên điểm giả lập:

- B đạt 83/100.
- C đạt 72/100.

Kết quả đảo chiều cho thấy lựa chọn phụ thuộc ưu tiên. Việc đổi trọng số phải có lý do từ nhu cầu, không phải từ mong muốn làm một phương án thắng.

Trong đánh giá thật, nên định nghĩa thang điểm trước buổi thử, đo thời gian người dùng hoàn thành cùng tác vụ và lưu bằng chứng. Một điểm số không có căn cứ chỉ tạo cảm giác chính xác.

## 8. Thiết kế bộ công cụ để không tạo nhiều “bản đúng”

Khi dùng nhiều công cụ, BA cần phân định nơi nào quản lý nội dung gốc:

| Sản phẩm | Nơi chịu trách nhiệm chính | Nơi khác sử dụng thế nào |
|---|---|---|
| Luồng quy trình | Kho mô hình BPMN | Đặc tả dẫn liên kết đến mã và phiên bản |
| Logic quyết định | Kho mô hình hoặc bảng quy tắc DMN | BPMN tham chiếu quyết định, không sao chép toàn bộ logic |
| Định nghĩa thông tin | Từ điển dữ liệu có quản trị | Quy trình, quyết định và đặc tả dùng chung mã trường |
| Ca kiểm tra và bằng chứng nghiệm thu | Kho kiểm thử hoặc hồ sơ nghiệm thu | Dẫn tới phiên bản yêu cầu và mô hình đã kiểm tra |
| Dữ liệu vận hành và chỉ số | Hệ thống nghiệp vụ, kho dữ liệu hoặc báo cáo | Dùng định nghĩa trong mô hình và từ điển để đối soát |

Ví dụ chuỗi truy vết:

```text
REQ-APP-01: Chọn đúng cấp duyệt
  -> PROC-APP-01: Bước xác định cấp duyệt trong quy trình
  -> DEC-APP-01: Quyết định cấp duyệt
  -> DATA-AMOUNT-01: Số tiền theo đồng
  -> DATA-DOCS-01: Trạng thái đủ chứng từ
  -> TEST-APP-T04 / T05 / T06 / T07
```

Các mã trên là minh họa, không phải cú pháp chuẩn của BPMN hoặc DMN. Chúng cần ổn định khi đổi tên hiển thị. Khi dùng liên kết web, cần biết liên kết trỏ đến bản hiện tại hay bản đã được nghiệm thu.

Đừng sao chép quy tắc sang ba chỗ rồi chỉ cập nhật một chỗ. Nếu phải xuất bản cho người đọc, ghi rõ phiên bản nguồn, ngày xuất và cách phản hồi.

## 9. Chi phí, dữ liệu và kế hoạch rời công cụ

Giá giấy phép chỉ là một phần của lựa chọn. Hãy tính trong cùng số người dùng và khoảng thời gian:

- Thiết lập quyền, cấu hình mô hình và mẫu tài liệu.
- Đào tạo BA, nghiệp vụ, kiểm thử và người quản trị.
- Duy trì liên kết, đồng bộ và phần tích hợp.
- Chuyển mô hình cũ, sửa phần không tương thích.
- Kiểm tra sau nâng cấp.
- Xuất dữ liệu và bàn giao khi dừng sử dụng.

Không đưa dữ liệu khách hàng hoặc chứng từ thật vào thử nghiệm khi chưa được phép. Dữ liệu giả lập trong bài đủ để kiểm chứng luồng và quy tắc.

Trước khi chốt, yêu cầu nhóm tự hoàn thành một bài thử rời công cụ: xuất mô hình, từ điển, mã, liên kết và các phiên bản cần giữ; mở gói xuất ở nơi khác; kiểm tra người nhận có thể tiếp tục làm việc. Nếu chỉ lấy được ảnh, cần ghi rõ giới hạn và đánh giá lại điều kiện trao đổi.

## 10. Bài thực hành: lập hồ sơ lựa chọn một trang

### Đề bài

Bạn là BA phụ trách chọn bộ công cụ cho nhóm đặc tả và nghiệm thu quy trình duyệt phiếu tại mục 5. Nhóm có nhiều người góp ý và cần giữ bản đã chấp thuận. Các cấu hình A, B, C và điểm giả lập đã được cung cấp tại mục 7.

Hãy lập hồ sơ gồm:

1. Mục đích sử dụng và ba sản phẩm cần quản lý: quy trình, quyết định, thông tin.
2. Kết quả lọc A, B, C theo M1–M5; không suy diễn phần chưa được chứng minh.
3. Bảng điểm theo bộ trọng số ban đầu và đề xuất có điều kiện.
4. Danh sách kiểm tra T01–T07 và ba điều phải giữ khi xuất, nhập lại mô hình.
5. Cấp đúng, thời gian chờ của P11–P14, thời gian chờ trung bình và tỷ lệ sai cấp.
6. Nơi quản lý nội dung gốc cho từng sản phẩm, một rủi ro và một cách giảm rủi ro.
7. Điều kiện cần đạt trước khi đưa công cụ vào sử dụng rộng.

Nếu có môi trường thử được phép sử dụng, hãy thực hiện kịch bản ở mục 6 bằng dữ liệu giả lập và đính kèm bằng chứng. Nếu không, nộp kế hoạch kiểm chứng; không ghi “đã đạt” cho thao tác chưa thực hiện.

### Tự đối chiếu sau khi làm

**Lọc và chấm điểm**

- A không đủ M1 và M2 nên bị loại, không chấm điểm bù.
- Trong dữ kiện giả lập, B và C đã chứng minh đủ M1–M5.
- Điểm B là 78, C là 87 theo trọng số ban đầu. Đề xuất C phù hợp với ưu tiên quản trị, kèm điều kiện xác nhận ngân sách, triển khai và bàn giao.
- Nếu dùng bộ trọng số ưu tiên công vận hành, B đạt 83 và C đạt 72. Cần ghi rõ bộ trọng số nào phản ánh nhu cầu thực.

**Quy tắc và đo lường**

| Phiếu/phiên bản | Cấp đúng | Thời gian chờ | Phân công đầu có sai cấp? |
|---|---|---:|---|
| P11/1 | Trưởng bộ phận | 10 phút | Không |
| P12/1 | Giám đốc | 20 phút | Có |
| P13/1 | Trưởng bộ phận | 30 phút | Có |
| P14/1 | Giám đốc | 20 phút | Không |

- Thời gian chờ trung bình: (10 + 20 + 30 + 20) / 4 = **20 phút**.
- Tỷ lệ sai cấp: 2 / 4 × 100% = **50%**.
- T04 phải trả lại bổ sung, không chọn giám đốc dù số tiền là 25 triệu.
- T06 phải chọn giám đốc vì ranh giới “từ 20 triệu” bao gồm đúng 20 triệu.
- T02 phải báo lỗi số tiền trước; không dùng thiếu chứng từ để che lỗi số tiền.

**Bằng chứng trao đổi tối thiểu**

Ba nhóm nội dung cần giữ là: luồng và điều kiện của quy trình; đầu vào, điều kiện, kết quả của quyết định; mã, định nghĩa, quan hệ và liên kết thông tin. Bố cục giống nhau nhưng mất một trong các nội dung này vẫn là vấn đề.

**Điều kiện đưa vào sử dụng**

Một hồ sơ đạt cần chỉ ra: ai quản trị, ai duyệt bản chuẩn, cách lưu ca kiểm tra, cách theo dõi liên kết, quyền truy cập phù hợp và gói xuất đã kiểm tra. Khi triển khai từng bước, nên bắt đầu bằng một quy trình đại diện, rà lại kết quả rồi mới mở rộng.

## 11. Các sai lầm cần tránh

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chọn theo số lượng mẫu và hình đẹp | Dễ trình bày nhưng khó kiểm tra nội dung | Thử bằng quy tắc, dữ liệu và ngoại lệ thật của phạm vi |
| Đánh đồng “có biểu tượng BPMN/DMN” với hỗ trợ đầy đủ | Mô hình khó trao đổi hoặc mất ý nghĩa | Kiểm tra phần tử cần dùng, kiểu dữ liệu và xuất, nhập thực tế |
| Mua khả năng thực thi khi chỉ cần đặc tả | Tăng chi phí và công quản trị | Ghi rõ mức sử dụng và phần ngoài phạm vi |
| Chấm điểm cả phương án chưa đủ điều kiện | Điểm đẹp che rủi ro không chấp nhận được | Lọc điều kiện bắt buộc trước |
| Lưu nhiều bản quy tắc không liên kết | Đặc tả, sơ đồ và kiểm thử mâu thuẫn | Một nơi quản lý nội dung gốc, các nơi khác tham chiếu |
| Chỉ thử tài khoản quản trị | Bỏ sót khó khăn của nghiệp vụ và người chỉ xem | Thử theo vai trò và tác vụ cụ thể |
| Không thử lấy dữ liệu ra | Lệ thuộc công cụ khi cần chuyển đổi | Kiểm tra gói xuất và khả năng tiếp tục làm việc từ gói đó |

## Kết luận

Công cụ tốt cho BA là công cụ giúp nhóm tạo đúng mô hình, kiểm chứng được quy tắc, hiểu thống nhất dữ liệu và biết bản nào đang được dùng. Hãy bắt đầu bằng sản phẩm bàn giao, lọc điều kiện bắt buộc, thử một lát cắt có ngoại lệ rồi mới chấm điểm. Giữ bằng chứng và kế hoạch rời công cụ ngay từ đầu để lựa chọn có thể được giải thích và kiểm tra lại.

