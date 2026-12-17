# Ưu tiên yêu cầu cùng các bên liên quan và xử lý bất đồng

Những người cùng tham gia một quy trình có thể nhìn thấy các vấn đề khác nhau. Người gửi muốn ít thao tác, người nhận muốn hồ sơ đủ căn cứ, nhóm vận hành cần truy nguyên và đội triển khai cần biết sửa thành phần nào. Nếu chỉ hỏi “việc nào quan trọng nhất?”, mỗi người có thể trả lời theo một phạm vi khác.

BA giúp tạo một cơ sở trao đổi chung: yêu cầu nào đang được xét, quy tắc nào phải giữ, dữ kiện nào đã biết, lợi ích và tác động nằm ở đâu, ai cung cấp bằng chứng và ai có quyền quyết định. Mục đích không phải làm mọi người có cùng sở thích, mà làm cho lựa chọn có thể giải thích và những ý kiến còn khác được giữ đúng nghĩa.

Bài dùng quy trình duyệt phiếu giả lập làm ví dụ chính. Các vai trò tham gia trao đổi, hạng mục, câu thoại và dữ liệu bổ sung là thiết kế học tập, không mô tả người hay quyết định thực tế. Không có SLA, hạn giao, danh sách chứng từ, cơ cấu quyền ưu tiên hoặc ngân sách được cung cấp; không tự đặt ra để kết thúc một bất đồng.

## 1. Thống nhất đang quyết định điều gì

Trước buổi ưu tiên, ghi một câu hỏi đủ rõ:

> Trong phạm vi quy trình đang xem xét, cần làm rõ hoặc thực hiện yêu cầu nào trước, dựa trên giá trị, sai lệch, rủi ro, phụ thuộc và khả năng thực hiện đã có bằng chứng?

Cần xác định kết quả của buổi trao đổi:

| Kết quả có thể cần | Điều chưa được tự suy ra |
|---|---|
| Chọn câu hỏi cần khảo sát trước | Chưa phải chọn giải pháp cuối cùng |
| Đề nghị nhóm yêu cầu cần sửa | Chưa tự có lịch hoặc người thực hiện được cam kết |
| Chọn phạm vi thử có điều kiện | Chưa phải cho phép áp dụng rộng |
| Đề nghị thứ tự triển khai | Chưa thay quyền phê duyệt hoặc trách nhiệm thực tế |
| Ghi vấn đề cần người có quyền quyết định | Chưa phải mọi người đã đồng thuận |

Không chấm một mục tiêu rộng như “giảm sai cấp” cạnh một yêu cầu cụ thể như “đổi nhãn nút” mà chưa làm rõ cấp độ. Có thể tách kết quả cần đạt, các yêu cầu hỗ trợ và phương án đáp ứng, rồi ưu tiên ở đúng lớp.

Cũng không gọi một phương án được nhắc nhiều là “yêu cầu bắt buộc” nếu chưa truy được về nhu cầu hoặc ràng buộc đã xác nhận.

### Tham gia không đồng nghĩa có cùng quyền quyết định

Người chịu tác động cần được lắng nghe, người giữ dữ liệu cần cung cấp căn cứ, người thực hiện cần làm rõ công sức. Quyền quyết định ưu tiên có thể thuộc một cơ chế khác, cần được tổ chức xác nhận.

BA không mặc nhiên có quyền chấp nhận vi phạm quy tắc. Một người có quyền duyệt phiếu cũng không tự có quyền thay đổi ngưỡng hoặc quyết định toàn bộ danh sách công việc.

Nếu chưa biết cơ chế quyết định, vẫn có thể làm rõ yêu cầu, dữ kiện và phương án thỏa hiệp; ghi phần cần xác nhận trước khi gọi kết quả là quyết định chính thức.

## 2. Giữ nền nghiệp vụ không thay đổi theo số phiếu đồng ý

Quy tắc đã xác nhận của tình huống:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mức giảm mục tiêu, SLA hoặc lịch triển khai.

Các quy tắc này khác với ưu tiên của các nhóm. Không dùng biểu quyết để cho rằng đúng 20 triệu có thể thuộc trưởng bộ phận. Không thỏa hiệp bằng cách chọn cấp trước cho phiếu thiếu chứng từ rồi trả lại sau.

Có thể trao đổi cách thực hiện và thứ tự công việc để đáp ứng quy tắc. Không được dùng một tổng điểm thuận tiện hoặc chi phí thấp để coi một kết quả sai nghĩa vụ là phù hợp.

### Tách điều kiện hoàn thành khỏi thứ tự làm

Một nhóm sửa có thể gồm kiểm tra tiền, xử lý chứng từ, ngưỡng và ánh xạ sang công việc. Các phần có thể được phân tích hoặc phát triển theo phụ thuộc, nhưng chỉ coi phạm vi đáp ứng khi đủ bằng chứng cho mọi nghĩa vụ liên quan.

Thứ tự runtime là tiền trước, chứng từ tiếp theo, rồi chọn cấp khi đủ điều kiện. Điều đó không tự quy định thứ tự lập trình hoặc phân tích của các thành viên.

Nếu quy tắc thật cần đổi, phải có quá trình xác nhận thay đổi theo thẩm quyền. Không thay trong một buổi ưu tiên chỉ để phương án dễ làm hơn. Trong bài, không có yêu cầu hay quyền đổi R1–R4.

## 3. Chuẩn bị để các bên đang nói về cùng một yêu cầu

Mỗi yêu cầu cần một thẻ ngắn:

```text
Mã và tên:
Vấn đề hoặc cơ hội:
Nhóm chịu tác động:
Kết quả mong muốn:
Phạm vi và ngoài phạm vi:
Quy tắc/ràng buộc:
Bằng chứng hiện có:
Điểm chưa biết:
Giá trị và tác động phụ dự kiến:
Phụ thuộc:
Cách kiểm chứng:
Quyết định cần đưa ra:
```

Không cần viết đặc tả dài cho mọi mục trước khi trao đổi. Cần đủ để mọi người hiểu cùng nghĩa và biết chỗ nào chỉ là giả định.

Ví dụ, “cần kiểm tra chứng từ” còn thiếu. Có thể viết:

> Với tiền hợp lệ, nếu chứng từ thiếu thì trả lại trước khi chọn cấp và tạo công việc. Cần kiểm tra kết quả cuối cùng cùng dấu vết và công việc thực tế. Danh sách chứng từ chưa được cung cấp, nên phép thử định tuyến dùng trạng thái đủ/thiếu đã xác minh.

Cách mô tả này giữ R2 nhưng không bịa một danh sách hồ sơ.

### Chuẩn bị dữ kiện, không chỉ ý kiến

Có thể cung cấp cùng một bản thông tin cho các bên:

- Quy tắc đã xác nhận và phạm vi quyết định.
- Dữ liệu quan sát cùng nguồn/phiên bản.
- Sai lệch đã xác nhận.
- Điều chưa được chứng minh.
- Các chỉ số và cách tính.
- Phụ thuộc, công sức và phần chưa đủ căn cứ.
- Những câu hỏi cần người khác làm rõ.

Một bản trình bày chỉ ghi “người dùng phàn nàn nhiều” chưa cho thấy vấn đề, tần suất, nhiệm vụ hay phạm vi. Ghi ý kiến như một tín hiệu cần tìm hiểu, không tự coi đó là bằng chứng đủ cho mọi kết luận.

### Tách quan sát khỏi suy luận

“Phiếu 20 triệu bị giao trưởng bộ phận” có thể là quan sát đã đối soát. “Dấu so sánh trong mô hình bị sai” vẫn là giả thuyết nguyên nhân cho đến khi kiểm tra; ánh xạ cấp hoặc đơn vị cũng có thể liên quan.

Nếu các bên dùng quan sát và suy luận lẫn nhau, cuộc trao đổi dễ chuyển thành tranh luận đội nào có lỗi. Giữ sự phân biệt để ưu tiên đúng việc cần xác minh hoặc sửa.


## 4. Xác định người tham gia theo thông tin và tác động

Không chỉ mời những người có chức danh cao hoặc quen với sản phẩm. Cần biết vai trò nào có thông tin cần thiết và ai sẽ chịu công việc sau thay đổi.

| Nhóm cần xem xét | Đóng góp vào trao đổi | Điều không được tự gán |
|---|---|---|
| Người xác nhận nghiệp vụ | Làm rõ nhu cầu, quy tắc và kết quả đúng | Không mặc định một cá nhân cụ thể có quyền đổi mọi quy tắc |
| Người gửi phiếu | Nêu nhiệm vụ, dữ liệu có/không có và điểm khó dùng | Không mặc định họ có thể tự xác nhận mọi điều kiện |
| Người nhận xử lý | Nêu công việc làm lại, tác động khi giao sai và điểm chờ | Không tự có quyền thay đổi ngưỡng |
| Nhóm dữ liệu | Giải thích nguồn, định danh, mốc và giới hạn dữ liệu | Không vì có dữ liệu mà tự có quyền phê duyệt nghiệp vụ |
| Nhóm kỹ thuật/tích hợp | Làm rõ khả thi, phụ thuộc và công sức cần khảo sát | Không tự xác nhận một nhu cầu đã được đáp ứng chỉ từ kết nối thành công |
| Nhóm vận hành/hỗ trợ | Nêu trách nhiệm, cảnh báo, hồ sơ chưa rõ và cách khắc phục | Không mặc định đủ người hoặc thời gian nhận mọi việc mới |
| Vai trò quyết định ưu tiên | Cân nhắc đánh đổi trong thẩm quyền được xác nhận | Không thay nghĩa vụ bắt buộc bằng điểm tổng |

Đây là bản đồ trách nhiệm cần thảo luận, không phải cơ cấu nhân sự được cung cấp trong đề. Một người hoặc nhóm có thể thực hiện nhiều vai trò nếu được xác nhận.

Nếu một bên không tham gia được, có thể thu ý kiến hoặc bằng chứng qua cách phù hợp và ghi giới hạn. Không ghi họ đã đồng ý khi chưa có xác nhận. Cũng không để việc họ vắng mặt làm biến mất ảnh hưởng đến công việc của họ.

### Giảm ảnh hưởng của thứ bậc và người nói nhiều

Có thể để các bên đọc cùng thẻ yêu cầu và ghi nhận xét riêng trước phần trao đổi chung. Sau đó hỏi lý do, bằng chứng và điều có thể làm họ đổi đánh giá.

Mục đích là thu được khác biệt, không dùng một vòng đánh giá im lặng để tạo ra “kết quả khách quan” chưa có căn cứ. Người tham gia vẫn có phạm vi và giả định riêng cần làm rõ.

Nếu dùng bỏ phiếu để thăm dò ưu tiên, công bố mục đích và giới hạn. Số phiếu là dữ liệu về quan tâm, không phải bằng chứng quy tắc đúng hay quyền quyết định đã được thực hiện.

## 5. Phân loại bất đồng trước khi tìm cách giải quyết

| Loại bất đồng | Dấu hiệu | Cách xử lý phù hợp |
|---|---|---|
| Về dữ kiện | Các bên nói khác nhau về điều đã xảy ra | Đối soát định danh, nguồn, thời điểm và phiên bản |
| Về ý nghĩa quy tắc | Hiểu khác điều kiện hoặc ngưỡng | Đối chiếu quy tắc đã xác nhận; nếu thật sự thiếu thì chuyển câu hỏi cho vai trò có quyền |
| Về phạm vi | Một bên xét màn hình, bên khác xét cả API hoặc công việc thực tế | Viết rõ phạm vi quyết định và đánh giá lại theo cùng phạm vi |
| Về nguyên nhân | Đồng ý có lỗi nhưng đề nghị sửa các thành phần khác nhau | Giữ các giả thuyết, chọn phép kiểm tra có thể phân biệt |
| Về mức bằng chứng | Một bên coi phản hồi cuối là đủ, bên khác yêu cầu thứ tự | Liên kết với nghĩa vụ cần chứng minh, thống nhất điểm quan sát |
| Về giá trị/ưu tiên | Các bên đều hiểu dữ kiện nhưng muốn bảo vệ kết quả khác nhau | Trình bày tác động, đánh đổi và dùng cơ chế quyết định được xác nhận |
| Về công sức/khả thi | Ước lượng hoặc phụ thuộc khác nhau | Phân rã phần việc, giả định và bằng chứng cần bổ sung |
| Về thời điểm | Một bên nói cần ngay nhưng chưa rõ mốc | Xác minh nguồn hạn, hệ quả chậm trễ và quyết định bị phụ thuộc |

Không xử lý mọi loại bằng một cuộc thương lượng điểm số. Một bên nói “thiếu chứng từ nhưng đã chọn cấp” và bên kia nói “phản hồi cuối là bổ sung” có thể đều đang mô tả đúng những bước khác nhau. Cần xem toàn dấu vết, rồi kết luận theo R2.

### Những điều không cần thỏa hiệp theo trung bình

- Không lấy giữa “dưới 20 triệu” và “từ 20 triệu” để tạo một ngưỡng mới.
- Không coi việc chọn cấp trước rồi xóa là thỏa hiệp đáp ứng R2.
- Không gán một nửa thời gian chờ cho trường mốc bắt đầu chưa biết.
- Không để số người ủng hộ thay cho bằng chứng một tác động có xảy ra.

Ghi nhận trung tính không có nghĩa coi phát biểu trái quy tắc và phát biểu có căn cứ là hai lựa chọn ngang nhau.

### Khi quy tắc thật sự chưa đủ

Số tiền hợp lệ nhưng nguồn chứng từ chưa xác minh được là một tình huống cần làm rõ. Không tự coi đủ để chọn cấp hoặc ghi thành thiếu để có đáp án.

Có thể đề nghị xác minh nguồn và thiết kế trạng thái chưa biết. Phương án giữ việc áp dụng quyết định chờ xác minh là một đề xuất cần được thống nhất, không phải chính sách được bài tự thêm.

Cần ghi câu hỏi, tác động của việc chưa có đáp án và quyết định nào chưa thể đưa ra. Đừng giữ một dòng “cần làm rõ” mà không biết ai hoặc bước nào cần xử lý.

## 6. Điều phối từ vị trí tranh luận về nhu cầu phía sau

Một vị trí có thể là “phải sửa màn hình trước”. Nhu cầu phía sau có thể là người gửi nhận phản hồi quá muộn và phải làm lại. Một vị trí khác là “phải sửa định tuyến trước”; nhu cầu có thể là không tiếp tục tạo công việc sai.

Có thể hỏi:

- Kết quả nào anh/chị đang muốn bảo vệ?
- Dữ liệu hoặc trường hợp nào cho thấy ảnh hưởng?
- Điều gì xảy ra nếu phần việc chậm lại?
- Phạm vi nào cần có để kết quả đạt được?
- Bằng chứng nào có thể làm thay đổi nhận định?
- Có cách đáp ứng nhu cầu mà không vi phạm điều kiện của bên khác không?

Các câu là gợi ý điều phối, không phải yêu cầu người học phải dùng nguyên văn.

### Tạo phương án thay vì chỉ chọn một trong hai đề nghị

Có thể xem:

| Cách tổ chức | Điều phải kiểm tra |
|---|---|
| Gom thành nhóm nghĩa vụ | Có cần nhiều yêu cầu cùng đáp ứng mới tạo một kết quả đúng không? |
| Chia phần có ích | Mỗi phần có kết quả kiểm chứng được, không giả vờ đã hoàn thành toàn nhu cầu? |
| Làm phép thử trước | Câu hỏi gì được trả lời, quyết định nào sẽ thay đổi theo kết quả? |
| Làm song song có điều kiện | Có năng lực, trách nhiệm và dữ liệu không xung đột không? |
| Hoãn một phần có lý do | Ảnh hưởng còn lại, điều kiện xem xét lại và người quyết định có rõ không? |

Không tự hứa làm song song để mọi người hài lòng khi chưa có năng lực. Không chia nhóm sửa thành nhiều mảnh rồi đưa một phiên bản còn sai thẩm quyền vào sử dụng dưới nhãn “tối thiểu”.

Một phép thử cần kết quả cụ thể. “Tìm hiểu thêm cả hệ thống” có thể kéo dài tranh luận; “đối soát kết quả thô với cấp công việc cho ca đúng 20 triệu” trực tiếp giúp phân biệt một số nguyên nhân.

### Giữ dữ liệu và người tách biệt

Ghi “chưa có bằng chứng API đi qua bước kiểm tra” khác “đội kỹ thuật không hợp tác”. Ghi “ước lượng chưa tính phần đối soát” khác “người vận hành đòi hỏi quá nhiều”.

Nếu có bất đồng gay gắt, có thể dừng việc xếp thứ tự để tách dữ kiện, giả định và câu hỏi cần quyết định. Không cần ép kết luận trong cùng một cuộc trao đổi nếu điều kiện quan trọng chưa được xác minh.


## 7. Dùng tiêu chí chung nhưng giữ mức bằng chứng riêng

Giá trị, rủi ro và cấp thiết là những câu hỏi dùng chung, không phải ba nhãn để mọi người tự điền theo cảm nhận.

| Tiêu chí | Câu hỏi dùng chung | Giới hạn cần ghi |
|---|---|---|
| Giá trị | Hạng mục làm kết quả nào tốt hơn hoặc bảo vệ nghĩa vụ nào, cho ai? | Cơ chế có thể còn là giả thuyết; không tự quy tiền |
| Rủi ro khi chưa xử lý | Vấn đề nào tiếp tục hoặc sự kiện nào có thể ảnh hưởng kết quả? | Phân biệt lỗi đã thấy với khả năng chưa được xác minh |
| Cấp thiết | Vì sao chậm lại làm mất giá trị, tăng ảnh hưởng hoặc chặn bước tiếp? | Chưa có hạn thì không tự đặt một hạn |
| Phụ thuộc | Phải có dữ liệu, quyết định hoặc phần việc gì trước? | Một việc có thể mở đường dù không tạo lợi ích cuối trực tiếp |
| Công sức và khả thi | Cần làm, thử và duy trì những gì? | Ước lượng chưa đủ không là 0 hoặc lịch cam kết |
| Rủi ro thay đổi | Có thể tạo tác động mới gì, cần thử thế nào? | Không tự dùng nó để trì hoãn mãi một vấn đề đã xác nhận |

Trước khi dùng thang điểm, cần định nghĩa mức và hướng. “Rủi ro cao” của việc chưa làm thường khác vai trò với “rủi ro cao” của việc thay đổi. Không cộng hai cột cùng chiều nếu chưa giải thích chúng đang dẫn tới quyết định nào.

Trọng số phải có lý do được các bên có trách nhiệm xác nhận. Không đổi trọng số sau khi biết kết quả để tạo ra người thắng.

### Chưa biết không phải mức thấp

Có thể ghi ba trạng thái bằng chứng:

- Có quan sát hoặc nguồn hỗ trợ trong phạm vi đã nêu.
- Có bằng chứng không phù hợp hoặc bác bỏ giả định.
- Chưa đủ căn cứ để kết luận.

Nếu một nghĩa vụ bắt buộc chưa được chứng minh, không cho điểm thấp rồi để ưu điểm khác bù. Nếu một tiêu chí đánh đổi còn thiếu dữ liệu, có thể cần thêm bằng chứng hoặc giữ khuyến nghị có điều kiện; không tự điền điểm giữa cho đầy bảng.

Không cần tổng điểm khi căn cứ chưa đủ. Một bảng lý do, phụ thuộc và phần còn mở có thể giúp chọn bước tiếp rõ hơn một thứ hạng giả chính xác.

## 8. Đo đúng để bất đồng không bắt nguồn từ hai công thức khác nhau

Tình huống cần đo sai cấp và chờ. Trước khi đưa chỉ số vào trao đổi, thống nhất định nghĩa.

### Sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  Phiếu có số tiền nguyên dương, đủ chứng từ,
  và cấp thực tế giao lần đầu đã xác minh.

Tử số:
  Phiếu trong mẫu số có cấp giao lần đầu
  khác cấp theo R3/R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Giữ cấp đầu dù đã sửa. Có thể đo thêm cấp hiện tại, nhưng không dùng nó để xóa lỗi lịch sử của chỉ số lần đầu.

Phiếu tiền sai hoặc thiếu chứng từ mà đã bị phân cấp là vi phạm cần báo riêng. Không đưa tùy tiện vào mẫu số trên, cũng không bỏ qua vì nằm ngoài chỉ số. Phiếu đủ điều kiện chưa xác minh được cấp phải báo nhóm chưa rõ.

Nếu mẫu số bằng 0, ghi chưa tính được theo tập quan sát; không dùng 0% như bằng chứng không có lỗi.

### Thời gian chờ

Định nghĩa học tập:

```text
Khoảng chờ đã hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu xử lý
    - lúc giao lần đầu.
```

Phân biệt:

| Tình trạng | Cách báo |
|---|---|
| Có đủ mốc giao và bắt đầu | Khoảng chờ đã hoàn tất |
| Xác nhận chưa bắt đầu tại mốc chốt | Tuổi chờ đang mở, báo riêng |
| Chưa xác minh được bắt đầu | Dữ liệu chưa rõ, cần đối soát |
| Mốc mâu thuẫn | Vấn đề dữ liệu; không lấy trị tuyệt đối hoặc tự sửa |

Thiếu mốc không có nghĩa chờ 0 hoặc chắc chắn đang chờ. Không dùng mốc chốt như lúc đã bắt đầu để tính chung.

Chờ ở người nhận sai cấp khác thời gian đến người có đúng thẩm quyền sau sửa; cần thêm dữ liệu cho chỉ số sau. Chưa có SLA nên không kết luận đạt/vi phạm SLA. Thời gian chờ không tự là giờ lao động có thể quy đổi tiền.

Khi các bên đưa hai số khác nhau, kiểm tra tử số, mẫu số, mốc, phạm vi và dữ liệu thiếu trước khi tranh luận ý nghĩa. Đôi khi cả hai đều tính đúng một câu hỏi khác nhau.

## 9. Ghi quyết định và ý kiến còn khác mà không làm mất điều kiện

Một bản ghi nên giữ:

```text
Mã, ngày và phạm vi trao đổi:
Câu hỏi cần quyết định:
Người/vai trò tham gia và thông tin còn thiếu:
Yêu cầu cùng quy tắc liên quan:
Tiêu chí và phiên bản bằng chứng:
Các cách sắp thứ tự hoặc bước tiếp đã xem:
Điểm thống nhất:
Điểm còn khác, lý do và nguồn:
Phần đã có quyết định theo thẩm quyền:
Phần mới là đề xuất hoặc còn chờ:
Hành động, trách nhiệm và bằng chứng cần thu:
Điều kiện hoàn thành:
Điều kiện xem xét lại:
```

Không cần chép nguyên mọi phát biểu. Cần giữ đúng lý do và phạm vi. Nếu tóm tắt một ý kiến, không đổi “đồng ý thử” thành “đồng ý triển khai”.

Có thể có ba kết quả:

| Kết quả | Cách ghi |
|---|---|
| Có lựa chọn được người có quyền xác nhận | Ghi lựa chọn, lý do, điều kiện và ý kiến còn giữ |
| Chưa đủ dữ kiện | Ghi câu hỏi, phép kiểm chứng và bước quyết định còn chờ |
| Có khác biệt ưu tiên chưa giải quyết | Ghi đánh đổi và cơ chế/vai trò cần quyết định |

Chưa giải quyết hết ý kiến không tự có nghĩa mọi công việc phải dừng. Có thể tiếp tục hoạt động độc lập đã được xác nhận, như đọc và đối soát bằng chứng, mà không coi đó là chấp thuận phương án còn tranh luận. Phải phân biệt phần nào thật sự phụ thuộc.

### Chuyển vấn đề đến đúng cấp quyết định

Cần chuyển một câu hỏi cụ thể, không chỉ thông báo “các bên không thống nhất”. Ví dụ:

> Đã thống nhất ngưỡng đúng là từ 20 triệu. Còn hai giả thuyết về nguyên nhân sai cấp và chưa có kết quả đối soát. Cần chốt trách nhiệm cùng phạm vi thử để phân biệt trước khi chọn cách sửa.

Một vấn đề về quy tắc chưa đủ cần vai trò xác nhận quy tắc. Một vấn đề về ưu tiên nguồn lực cần vai trò có quyền phân bổ tương ứng. Không mặc định mọi bất đồng đều cần cấp cao nhất hoặc BA tự quyết.

Nếu một quyết định được đưa ra khác với ý kiến của một nhóm, giữ lý do, ý kiến còn được bảo lưu và điều kiện xem xét lại. Không chỉnh biên bản thành đồng thuận chưa từng xảy ra.


## 10. Thực hành: điều phối một buổi ưu tiên đang có bất đồng

### 10.1. Dữ liệu giả lập

Để luyện phân tích, giả định quy trình vẫn tiếp nhận phiếu trong thời gian xem xét. Chưa có lưu lượng toàn kỳ, lịch triển khai, năng lực đội thực hiện hoặc vai trò có quyền quyết định ưu tiên được xác nhận.

Các lượt độc lập, cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00. Đây là dữ liệu học tập, không phải bằng chứng từ một hệ thống thật.

| Phiếu | Tiền, đồng | Chứng từ | Hành vi lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| H01 | 19.000.000 | Đủ | Giao trưởng bộ phận | 09:00 | 09:08 |
| H02 | 20.000.000 | Đủ | Giao trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| H03 | 25.000.000 | Đủ | Giao giám đốc | 09:10 | 09:42 |
| H04 | 18.000.000 | Đủ | Giao trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| H05 | 19.000.000 | Đủ | Giao trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| H06 | 25.000.000 | Thiếu | Phản hồi cuối cần bổ sung; chưa có bằng chứng về bước chọn cấp/công việc trước đó | — | — |
| H07 | 0 | Thiếu | Kiểm tra chứng từ trước, trả lại ngay; chưa chọn cấp | — | — |
| H08 | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | — | — |

Giới hạn và bằng chứng bổ sung:

- Số tiền, tình trạng chứng từ và cấp đầu của H01–H05 đã được xác minh. Năm phiếu này kiểm tra tiền, chứng từ trước chọn cấp.
- H05 có đủ bằng chứng cấp đầu dù nguồn bắt đầu còn chưa rõ.
- H06 chỉ chứng minh phản hồi cuối. Chưa đủ căn cứ nói đã hoặc chưa chọn cấp trước khi trả lại.
- H07 có dấu vết sai thứ tự đã xác minh; H08 đã thực sự tạo công việc.
- Chưa có mốc người nhận đúng cấp bắt đầu sau sửa H02, chưa có phê duyệt cuối hoặc SLA.
- Dấu gạch không phải thời gian chờ bằng 0.
- Không có kế hoạch lấy mẫu để suy rộng tỷ lệ ra mọi phiếu hoặc dữ liệu tiền/công sức làm lại.

### 10.2. Các yêu cầu đang được đề nghị

| Mã | Nội dung |
|---|---|
| Y01 | Bảo đảm kiểm tra số nguyên dương trước các quyết định tiếp theo |
| Y02 | Bảo đảm thiếu chứng từ được trả trước chọn cấp và tạo công việc |
| Y03 | Sửa việc áp dụng ngưỡng/ánh xạ công việc tại 20 triệu |
| Y04 | Giữ cấp đầu, xác minh mốc và phân biệt dữ liệu đang mở/chưa rõ trên báo cáo |
| Y05 | Cải thiện thông báo trên màn hình gửi để người gửi biết cần sửa gì |
| Y06 | Thay bố cục bảng theo dõi theo đề nghị hình thức mới |

Y05 chưa có quan sát nhiệm vụ để xác định nguyên nhân vướng mắc. Y06 chưa có bằng chứng bố cục làm sai nhiệm vụ. Không mặc định hai mục vô giá trị; cần làm rõ trước khi so với phần đã có căn cứ.

### 10.3. Các phát biểu trong buổi trao đổi

Tất cả câu sau là giả lập, không phải trích dẫn người thật.

| Mã | Vai trò đang nêu ý kiến | Phát biểu |
|---|---|---|
| P01 | Đại diện người gửi | Muốn Y05 trước vì người gửi cần biết vấn đề sớm, thay vì nhận lại sau |
| P02 | Đại diện người nhận | Muốn xem xét Y03 sớm vì H02 đã giao sai cấp; sửa xong một phiếu chưa bảo đảm các phiếu sau đúng |
| P03 | Đại diện triển khai | Muốn kiểm tra kết quả thô và công việc trước khi chọn sửa mô hình hay bộ ánh xạ |
| P04 | Đại diện vận hành | H06 đã báo bổ sung, vậy Y02 không cần kiểm tra nữa |
| P05 | Đại diện dữ liệu | H06 chưa đủ bằng chứng thứ tự; H05 chưa biết bắt đầu, nên không được tính 0 |
| P06 | Một người tham gia | Hãy lấy đa số để cho rằng 20 triệu có thể giao trưởng bộ phận, như vậy khỏi cần Y03 |
| P07 | Đại diện triển khai | Có thể thực hiện một phép thử có phạm vi rõ để thu bằng chứng cho H06; chưa xác nhận sẵn sàng áp dụng |
| P08 | Đại diện người gửi | Nếu Y01–Y03 phải làm, đề nghị xem Y05 có thể hỗ trợ cùng nhóm đó không; cần thử nhiệm vụ |
| P09 | Một người tham gia | H02 đã sửa, hãy bỏ nó khỏi chỉ số sai cấp lần đầu để giảm căng thẳng |
| P10 | Đại diện vận hành | Muốn xác định ai tiếp nhận và xử lý các công việc sai trước khi gọi nhóm sửa là đã hoàn tất |

Đề không cung cấp một quyết định cuối cùng, lời xác nhận công sức hay thẩm quyền của những người phát biểu. Không tự chuyển các ý kiến thành cam kết.

### 10.4. Nhiệm vụ

1. Phân loại các phát biểu theo dữ kiện, quy tắc, phạm vi, nguyên nhân, bằng chứng hoặc ưu tiên.
2. Chỉ ra câu nào cần được bác bỏ theo quy tắc/định nghĩa, câu nào cần kiểm chứng và câu nào là đề nghị có điều kiện.
3. Tính chỉ số trên dữ liệu đã xác minh, giữ riêng khoảng chờ mở và chưa rõ.
4. Viết câu hỏi điều phối cho P01, P02 và P03 để làm rõ nhu cầu, tránh tranh luận đội nào được làm trước.
5. Đề nghị nhóm việc và hoạt động kiểm chứng tiếp theo; chỉ rõ phần chưa đủ cơ sở lập lịch.
6. Viết một biên bản ngắn giữ cả điểm thống nhất và ý kiến còn chờ, không tạo đồng thuận giả.
7. Nêu cách nghiệm thu nhóm sửa và điều kiện xem xét lại ưu tiên.

## 11. Tự đối chiếu: phân loại và làm rõ

### 11.1. Ý kiến, quy tắc và bằng chứng

| Mã | Cách hiểu phù hợp | Cách xử lý |
|---|---|---|
| P01 | Ưu tiên dựa trên nhu cầu phản hồi sớm, cơ chế giá trị cần kiểm chứng | Hỏi nhiệm vụ, loại lỗi và phạm vi; không tự coi Y05 sửa được định tuyến |
| P02 | Ưu tiên có căn cứ sai cấp đã xác minh | Giữ bằng chứng H02, xác định phạm vi và cách sửa |
| P03 | Đề xuất kiểm tra giả thuyết nguyên nhân | Xác định ca, điểm quan sát và đầu ra của phép thử |
| P04 | Kết luận vượt bằng chứng | Phản hồi cuối chưa chứng minh R2; cần thứ tự/tác động |
| P05 | Nhận xét về giới hạn dữ liệu phù hợp với đề | Ghi câu hỏi cần đối soát, giữ trạng thái chưa rõ |
| P06 | Đề nghị trái quy tắc đã xác nhận | Đối chiếu R4; không dùng đa số để đổi thẩm quyền |
| P07 | Đề xuất thử có điều kiện | Ghi phạm vi cần chốt; chưa coi là đồng ý triển khai |
| P08 | Đề nghị kết hợp có điều kiện | Kiểm tra phụ thuộc, giá trị và công sức; không hứa song song khi chưa biết năng lực |
| P09 | Trái định nghĩa chỉ số lần đầu | Giữ lỗi H02; có thể đo kết quả sau sửa bằng chỉ số khác |
| P10 | Điều kiện vận hành cần làm rõ | Xác định trách nhiệm và bằng chứng xử lý tác động, không tự gán quyền |

P01 và P02 không nhất thiết loại trừ nhau. Một bên muốn giảm làm lại của người gửi, bên kia muốn giữ đúng cấp. Cần xem Y05 hỗ trợ ở đâu và nhóm sửa bắt buộc cần những phần nào.

P03 không phải phủ nhận lỗi H02. Nó phân biệt lỗi đã thấy với nguyên nhân cần xác minh. P05 không chứng minh H06 đã sai thứ tự; nó nói chưa có đủ căn cứ để kết luận.

P06, P09 không được giữ như hai phương án hợp lệ ngang nhau với quy tắc/định nghĩa. Có thể ghi đã được nêu và lý do không chấp nhận, không cần tạo một thỏa hiệp làm sai nghĩa.

### 11.2. Những câu hỏi điều phối có ích

Với P01:

> Người gửi cần phản hồi cho loại vấn đề nào? Có ca nhiệm vụ để quan sát việc sửa không? Nếu chỉ đổi màn hình, phần nào của Y01–Y03 vẫn phải được bảo vệ phía sau?

Với P02:

> Sai lệch H02 đã có bằng chứng nào, còn chưa biết điều gì về phạm vi? Sửa cấp của phiếu đó và ngăn lặp lại là hai phần việc nào?

Với P03:

> Phép kiểm tra nào sẽ phân biệt lỗi quyết định với lỗi ánh xạ? Cần dữ liệu, kết quả thô và công việc nào, và kết quả sẽ làm cách sửa thay đổi thế nào?

Các câu hỏi không hàm ý đội nào có lỗi hay ý kiến nào không đáng nghe. Chúng chuyển trao đổi từ vị trí “làm việc của tôi trước” sang kết quả và bằng chứng.

### 11.3. Chỉ số để các bên dùng cùng nghĩa

Mẫu số sai cấp lần đầu là H01–H05: năm phiếu tiền nguyên dương, đủ chứng từ và cấp đầu đã xác minh. H02 sai tại 20 triệu.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.
```

Không xóa H02 sau sửa. H06 thiếu chứng từ, H07 tiền 0, H08 tiền có phần lẻ không thuộc mẫu số này. H07 và H08 có sai lệch đã xác nhận về điều kiện/thứ tự phải báo riêng. H06 còn nghĩa vụ chưa đủ bằng chứng, không tự đánh đạt hoặc lỗi.

Ba khoảng chờ đã hoàn tất:

```text
H01: 09:08 - 09:00 = 8 phút.
H02: 09:25 - 09:05 = 20 phút.
H03: 09:42 - 09:10 = 32 phút.

Trung bình = (8 + 20 + 32)/3 = 20 phút.
```

H04 đang mở 40 phút tại mốc chốt theo xác nhận, báo riêng. H05 chưa rõ nguồn bắt đầu; không gán 0, không tự coi đang mở 30 phút. H05 vẫn trong mẫu số sai cấp vì cấp đầu đã rõ.

Khoảng 20 phút của H02 không phải thời gian đến khi người có đúng thẩm quyền bắt đầu. Chưa đủ dữ liệu cho chỉ số sau, phê duyệt cuối, SLA hoặc chi phí làm lại.

Đây là tỷ lệ của bộ quan sát, chưa đại diện toàn bộ vận hành và chưa chứng minh một phương án cải thiện đã tạo ra lợi ích.

### 11.4. Đề xuất tổ chức việc tiếp theo

Một đề xuất phù hợp có thể gồm:

1. Xác định phạm vi tác động và trách nhiệm với các sai lệch đã xác nhận H02, H07, H08; giữ lịch sử và công việc liên quan.
2. Kiểm tra nguyên nhân/điểm áp dụng ở Y01, Y03, cùng nghĩa vụ thứ tự của Y02. H06 cần phép đối soát riêng, không dự đoán kết quả.
3. Xem Y01–Y03 như nhóm cần chứng minh toàn luồng đáp ứng R1–R4. Thứ tự thực hiện nội bộ phụ thuộc kiến trúc và kết quả kiểm tra.
4. Gắn phần Y04 cần thiết vào xác minh và đo, giữ cấp đầu cùng trạng thái chưa rõ; không chờ làm xong toàn báo cáo mới bảo toàn bằng chứng.
5. Thử nhiệm vụ cho Y05 để biết nó hỗ trợ nhóm sửa hoặc nhu cầu nào; xác minh công sức trước khi đề nghị làm cùng.
6. Làm rõ tác động nhiệm vụ của Y06 trước khi đặt nó trên các phần đã có căn cứ, nhưng không tự xóa nhu cầu hình thức nếu sau này có bằng chứng khác.

Đề xuất không có ngày hoặc tuần cam kết vì chưa có năng lực, công sức và người quyết định. Không tự giao quyền sửa công việc hoặc chấp nhận rủi ro cho người phát biểu P10.

Nếu hiện trạng còn gây tác động sai, cần đưa câu hỏi về biện pháp chuyển tiếp đến vai trò có quyền theo cơ chế tổ chức. Bài không tự cho phép bỏ bước hoặc chuyển tất cả phiếu sang một cấp khác.

### 11.5. Mẫu biên bản giữ đúng mức đồng thuận

> **Phạm vi:** xem xét yêu cầu để bảo vệ R1–R4 và đo sai cấp/chờ; chưa chốt lịch hay triển khai.  
> **Dữ kiện:** H02, H07, H08 có sai lệch đã xác nhận. H06 chưa đủ bằng chứng thứ tự; H05 chưa rõ nguồn bắt đầu.  
> **Điểm chung có thể rút từ trao đổi:** cần bảo vệ quy tắc, phân biệt nguyên nhân và dùng dữ liệu đúng nghĩa. Các đề xuất sửa cụ thể còn cần xác nhận.  
> **Ý kiến:** phía gửi muốn phản hồi sớm qua Y05; phía nhận nêu nhu cầu ngăn lặp sai cấp; triển khai đề nghị đối soát nguyên nhân; vận hành cần trách nhiệm xử lý tác động.  
> **Bước được đề nghị:** xác minh các điểm áp dụng, thu bằng chứng H06/H05, tổ chức nhóm sửa và thử nhiệm vụ Y05. Đây chưa phải quyết định đã được người có thẩm quyền phê duyệt.  
> **Còn chờ:** quyền quyết định ưu tiên, trách nhiệm, công sức, phạm vi thử và điều kiện áp dụng thực tế.

Không ghi “tất cả đồng ý” chỉ từ các phát biểu trong đề. Cụm “điểm chung có thể rút” là tổng hợp cho bài học, không phải xác nhận đồng thuận thực tế. Trong hồ sơ thật, các kết luận cần được xác nhận theo cách tổ chức sử dụng.

Một ý kiến bị bác bỏ như P06 vẫn có thể được ghi trong phần vấn đề đã làm rõ: ngưỡng không thay đổi vì R4 đã xác nhận. Không cần giữ nó như một ngoại lệ được phép.

### 11.6. Bằng chứng công nhận nhóm sửa

Thiết kế ca tối thiểu cho:

- Tiền -1, 0 và 20.000.000,5: dừng ở kiểm tra tiền, chưa chọn cấp.
- Tiền 1 và 19.999.999, đủ chứng từ: trưởng bộ phận.
- Tiền 20.000.000 và 20.000.001, đủ chứng từ: giám đốc.
- Tiền hợp lệ dưới và trên ngưỡng, thiếu chứng từ: trả lại trước chọn cấp và trước tạo công việc.
- Kết quả thô đúng nhưng công việc có thể ánh xạ khác: đối soát cấp thực tế.
- Sửa cấp sau lỗi: cấp đầu vẫn còn cho chỉ số.
- Mốc bắt đầu chưa xác minh: không bị chuyển thành 0 hoặc đang mở thiếu căn cứ.

Đây là ca dự kiến, không phải kết quả đã thực thi. Mỗi ca phải có đầu vào, phiên bản, kết quả gốc, ánh xạ và tác động phù hợp. Dữ liệu số tự động cần theo hợp đồng; số phần lẻ JSON dùng dấu chấm, không có dấu phân cách hàng nghìn.

Nếu phát hiện yêu cầu hoặc quy tắc chưa đủ, ghi câu hỏi cần xác nhận thay vì để nhóm tự đoán đáp án. Khi bằng chứng mới đổi phạm vi hoặc công sức, cập nhật thứ tự được đề nghị và lý do.


## 12. Hai ví dụ độc lập về giới hạn của thỏa hiệp

### Hoàn tiền có yêu cầu gửi trùng

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu hai yêu cầu được thực hiện đúng một lần mỗi yêu cầu, tổng hoàn là 500.000 đồng và giá trị còn lại là 400.000 đồng. Không coi bản gửi lại là yêu cầu mới để có tổng 700.000 đồng.

Trong một buổi ưu tiên, có thể có ý kiến muốn làm thao tác gửi lại thuận tiện và ý kiến muốn đối soát trạng thái thực hiện trước. Cần phân biệt:

- Nhu cầu tiếp tục công việc khi phản hồi không rõ.
- Bằng chứng yêu cầu đã được thực hiện hay chưa.
- Cơ chế nhận diện cùng yêu cầu.
- Quyền xử lý tác động đã xảy ra.

Không thỏa hiệp bằng cách cho phép hoàn lặp. Cũng không tự khẳng định đã hoàn thừa 200.000 đồng chỉ vì có ba lần nhận thông điệp; cần đối soát bút toán.

Không dùng riêng số tiền làm khóa trùng vì hai yêu cầu độc lập có thể cùng số tiền. Cách nhận diện, thử lại và xử lý trạng thái chưa biết cần hợp đồng thực tế; bài không đặt chính sách hoàn hoặc quyền hủy/bù giao dịch.

Một yêu cầu thuận tiện có thể được đáp ứng bằng cách khác sau khi làm rõ nhu cầu, nhưng không được bù qua nghĩa vụ không tạo tác động trùng bằng điểm số hoặc đa số.

### API giao hàng đến sai thứ tự, trùng hoặc thất lạc

Dữ kiện độc lập: đối soát theo mã vận đơn và mã sự kiện. Nếu có ý kiến đề nghị lấy bản nhận cuối làm trạng thái hiện tại cho đơn giản, cần đối chiếu hợp đồng thứ tự nghiệp vụ trước.

Không coi thứ tự nhận là thứ tự nghiệp vụ. Không thấy bản ghi chưa chứng minh hoạt động chưa xảy ra. Cùng mã sự kiện ở hai vận đơn không mặc nhiên là cùng một bản trùng; khóa đối soát là cặp mã vận đơn + mã sự kiện.

Bất đồng về trạng thái đúng cần bằng chứng nguồn và quy tắc. Bất đồng về việc nên làm báo cáo hay hỗ trợ đối soát trước cần phân tích giá trị, phụ thuộc và thời điểm. Không dùng cùng một cách biểu quyết cho cả hai.

Chưa có hợp đồng trạng thái, thời hạn chờ hay chính sách giao hàng thì ghi câu hỏi cần làm rõ, không tạo số phút để làm một bên có vẻ cấp thiết hơn. Nếu có bằng chứng thông báo lặp, cần sửa và thử lại đúng ca, không chấp nhận sai sót vì tổng điểm của phương án cao.

Hai ví dụ độc lập này không cộng vào chỉ số của duyệt phiếu. Chúng minh họa rằng nhu cầu của các bên có thể được thương lượng về cách đáp ứng, còn kết quả nghiệp vụ không được làm sai để tạo đồng thuận.

## 13. Duy trì ưu tiên sau cuộc trao đổi

Thứ tự ưu tiên cần một cơ chế xem xét lại khi căn cứ đổi, chẳng hạn:

| Thông tin mới | Điều cần kiểm tra lại |
|---|---|
| Sai lệch mới hoặc phạm vi ảnh hưởng lớn hơn | Giá trị/rủi ro và nhóm nghĩa vụ cần bảo vệ |
| Kết quả thử bác bỏ giả định | Phương án, phạm vi và công việc mở đường |
| Công sức hoặc năng lực được xác nhận khác trước | Thứ tự khả thi và phần có thể làm đồng thời |
| Một mốc có căn cứ mới được xác nhận | Cấp thiết và phụ thuộc theo thời gian |
| Dữ liệu chỉ số đầy đủ hơn | Cách diễn giải chất lượng, không mặc định lỗi mới do thay đổi |
| Người chịu tác động nêu bằng chứng nhiệm vụ mới | Giá trị và tác động phụ cần được đưa vào |

Không đảo thứ tự theo mọi phát biểu mới, nhưng cũng không giữ quyết định cũ chỉ vì đã đưa lên lộ trình. Ghi thông tin nào làm căn cứ thay đổi, ai xác nhận và phần công việc nào chịu ảnh hưởng.

Sau khi có thứ tự, vẫn cần điều kiện công nhận kết quả, người chịu trách nhiệm và bằng chứng. Một yêu cầu đứng đầu chưa có nghĩa đã hứa ngày hoàn thành. Một yêu cầu hoãn lại cần lý do cùng điều kiện xem xét lại, không bị biến mất khỏi trao đổi.

Ưu tiên cùng các bên liên quan có ích khi mỗi người thấy nhu cầu của mình được hiểu đúng, dữ kiện được xử lý đúng loại và quyết định có lý do có thể truy lại. Bất đồng không cần bị xóa khỏi hồ sơ; nó cần được làm rõ, giải quyết theo đúng căn cứ và giữ lại phần điều kiện còn quan trọng cho bước tiếp.
