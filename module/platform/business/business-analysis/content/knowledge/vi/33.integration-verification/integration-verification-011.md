# Đặt tiêu chí nghiệm thu tích hợp về kết quả, độ trễ và tính đầy đủ

Một API phản hồi nhanh chưa chứng minh dữ liệu đã đến đủ hoặc công việc nghiệp vụ đã hoàn tất đúng. Một báo cáo có đủ số dòng cũng có thể chứa bản trùng che khuất một sự kiện còn thiếu. Khi nghiệm thu tích hợp, BA cần giúp các bên thống nhất **kết quả nào phải đúng, thời gian được tính từ đâu đến đâu và tập dữ liệu nào phải được đối chiếu đầy đủ**.

Ba mặt này liên quan nhưng không thay thế nhau. Không thể lấy độ trễ thấp để bù một giao dịch sai, hoặc lấy đủ dữ liệu nhận để kết luận mọi tác động đã được áp dụng. Bài học trình bày cách viết tiêu chí, chọn nguồn bằng chứng và ra kết luận có phạm vi qua một bộ sự kiện giao hàng giả lập.

Nội dung thuộc chương **Kiểm chứng tích hợp** của BUSINESS_ANALYSIS, nối yêu cầu, hợp đồng API, đối soát và nghiệm thu. Tên hệ thống, mốc thời gian, ngưỡng, dữ liệu, trạng thái và kết quả bổ sung đều là **giả lập phục vụ học tập**. Chúng không mô tả một API thật, không phải ngưỡng khuyến nghị dùng chung và không ghi nhận một đợt nghiệm thu đã diễn ra trong thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Viết tiêu chí kết quả gắn với tác động nghiệp vụ và những tác động không được phép xảy ra.
- Định nghĩa độ trễ bằng mốc, nguồn đồng hồ, đối tượng đếm và điều kiện đo rõ ràng.
- Xác định tập kỳ vọng độc lập để kiểm tra tính đầy đủ, thay vì chỉ đếm dữ liệu đã nhận.
- Xử lý bản trùng, sự kiện đến muộn, lỗi sau tiếp nhận và dữ liệu đo thiếu mà không làm đẹp mẫu số.
- Phân biệt tiêu chí nghiệm thu, kế hoạch kiểm thử, kết quả quan sát và quyết định chấp nhận.
- Báo kết luận đúng phiên bản, thời điểm chốt và phạm vi bằng chứng.

## 2. Nghiệm thu điều gì, ở cấp độ nào?

Trước khi chọn chỉ số, xác định đối tượng được xem xét. Có thể là một giao tiếp, một chuỗi xử lý hoặc một hành trình gồm nhiều hệ thống. Phần nào thuộc phạm vi quyết định thì tiêu chí và bằng chứng cần bao phủ phần đó.

| Lớp | Câu hỏi | Bằng chứng không đủ nếu đứng một mình |
|---|---|---|
| Truyền/tiếp nhận | Yêu cầu hoặc sự kiện có đến và được nhận theo hợp đồng không? | Bên gửi ghi “đã gửi” |
| Kiểm tra/lưu | Dữ liệu có hợp lệ, đúng quyền và đã lưu đúng nghĩa cam kết không? | Một mã phản hồi được gọi là thành công nhưng chưa giải thích cam kết |
| Xử lý nghiệp vụ | Quy tắc và tác động có đúng không? | Bản ghi tồn tại trong nơi tiếp nhận |
| Tác động tại đích | Trạng thái, số tiền, lịch sử hoặc công việc sau đó có đúng phạm vi không? | Một dòng log ở thành phần trung gian |
| Đối soát | Tập kỳ vọng có được nhận/xử lý đủ và có bản ngoài phạm vi không? | Tổng số bản nhận bằng tổng số kỳ vọng |
| Chất lượng theo điều kiện | Kết quả đúng có được tạo trong thời gian và điều kiện đã chốt không? | Thời gian trung bình chỉ của các trường hợp thuận lợi |

Một thông báo tiếp nhận có thể trả trước khi xử lý. Cần đọc đúng hợp đồng để biết “đã nhận”, “đã lưu”, “đã áp dụng” hoặc “đã hoàn tất” nghĩa gì. Bài không gán một mã HTTP cụ thể thành bảo đảm nghiệp vụ dùng chung.

Một tiêu chí có thể được chứng minh trong môi trường kiểm tra có kiểm soát; một chỉ số vận hành lại cần cửa sổ quan sát thực tế. Một lần chạy ngắn không tự bảo đảm mọi giờ trong tháng. Khi ra kết luận, nêu loại bằng chứng và giới hạn thay vì gọi chung là “tích hợp đã đạt”.

## 3. Tình huống xuyên suốt và cơ sở nghiệp vụ

Giả định **Carrier-A** gửi sự kiện giao hàng đến **Order-App**. Order-App tiếp nhận, kiểm tra, lưu sự kiện và áp dụng vào hành trình vận đơn. Có ba nhu cầu:

- **G1 — kết quả đúng:** mỗi sự kiện hợp lệ được áp dụng theo đúng nội dung; bản gửi lại không tạo thêm tác động thuộc phạm vi.
- **G2 — thông tin kịp thời:** người dùng có được kết quả đúng trong thời hạn có ý nghĩa với công việc.
- **G3 — dữ liệu đầy đủ và giải thích được:** biết sự kiện nào đã đến, còn thiếu, chưa áp dụng hoặc có sai lệch.

Phạm vi tác động của bài là **ghi nhận sự kiện vào hành trình và xác định trạng thái hành trình**. Không mặc định nó gồm gửi thông báo khách hàng, thu tiền, hoàn tiền hoặc xác nhận toàn đơn hàng. Nếu dự án cần những phần đó, phải thêm tiêu chí và nguồn xác nhận tương ứng.

### 3.1. Giả định học tập về hợp đồng

1. Chỉ có một nguồn Carrier-A trong ca; mã đã được chuẩn hóa.
2. eventId duy nhất trong một vận đơn và ổn định khi gửi lại. Khóa sự kiện là cặp **trackingNumber + eventId**.
3. sequenceNo do nguồn cấp là thứ tự nghiệp vụ đáng tin cậy trong phạm vi chuỗi không có đính chính của bài. Không lấy thứ tự nhận làm thứ tự nghiệp vụ.
4. Sự kiện hợp lệ có thể đến khác thứ tự, gửi lại hoặc chưa đến lúc chốt. Cùng khóa/cùng nội dung không tạo thêm tác động hành trình. Cùng khóa/khác nội dung là xung đột cần được phát hiện.
5. Việc xác nhận tiếp nhận chỉ nói về tiếp nhận theo hợp đồng; trạng thái áp dụng được theo dõi riêng.
6. Với chuỗi RECEIVED rồi DELIVERED của ca, trạng thái mới nhất được xác định từ sự kiện có sequenceNo cao nhất đã áp dụng đúng. Sự kiện thứ tự thấp đến muộn bổ sung lịch sử mà không làm lùi trạng thái.
7. Có danh mục kỳ vọng độc lập từ nguồn để biết sự kiện nào thuộc cửa sổ nghiệm thu. Các mốc trong ví dụ cùng ngày, UTC, nguồn đồng hồ được giả định đồng bộ đủ độ chính xác cho phép tính giây.

Những giả định này giúp bài có thể tự giải. Với hệ thống thật, cần xác nhận namespace, khóa, quyền, thứ tự, nguồn thời gian và quy tắc đính chính. Không lấy quy tắc đơn giản ở đây áp dụng cho mọi giao tiếp có hủy, hoàn hàng, nhiều lần giao hoặc đồng hồ không đáng tin.

### 3.2. Thống nhất cấp hạt

Trong bài, một **sự kiện nghiệp vụ duy nhất** có thể có nhiều bản gửi/nhận. Tính đầy đủ và kết quả đúng được đếm theo cặp vận đơn/eventId, còn số lần truyền là chỉ số riêng. Một mã lần nhận không thay cho eventId; cùng eventId ở hai vận đơn không tự là cùng sự kiện.

Nếu có nhiều tác động hợp lệ cho một sự kiện, phải xác định loại/đích tác động. Bài giả định một bản ghi áp dụng vào hành trình cho mỗi sự kiện, nên có thể kiểm tra một tác động thuộc phạm vi. Không gọi mọi dòng thứ hai ở một thiết kế khác là tác động trùng khi cấp hạt của nó có nhiều đích hợp lệ.

## 4. Viết bộ tiêu chí thay vì một câu “đồng bộ nhanh và đủ”

Bảng sau là **bộ tiêu chí giả lập AC-INT 0.1** cho một lượt quan sát của ca. Các ngưỡng được chọn để thực hành phép tính, không suy ra từ nghiên cứu hay nhu cầu của một doanh nghiệp thật.

| Mã | Tiêu chí | Mẫu số/phạm vi | Điều kiện đạt trong lượt mẫu |
|---|---|---|---|
| C-RESULT | Tác động đúng của từng sự kiện kỳ vọng | Danh mục sự kiện độc lập trong cửa sổ | Mỗi sự kiện có một kết quả áp dụng đúng nội dung trong phạm vi; không thiếu kết quả bắt buộc |
| C-NODUP | Không tạo thêm tác động vì bản gửi lại | Các tình huống cùng khóa/cùng nội dung, kể cả đồng thời thuộc kế hoạch | Không có tác động hành trình lặp ngoài cam kết; các lần nhận vẫn truy lại được |
| C-RECEIVE | Nhận đủ sự kiện kỳ vọng ở thời điểm chốt | Số cặp khóa kỳ vọng | 100% cặp kỳ vọng được nhận hợp lệ; bản trùng không làm tăng tử số |
| C-TIME | Kết quả đúng trong tối đa 60 giây từ khi sự kiện xảy ra | Toàn bộ cặp kỳ vọng của tập đã chốt | Ít nhất 90% có bằng chứng áp dụng đúng không quá 60 giây; lỗi/pending/thiếu bằng chứng không bị loại khỏi mẫu số |
| C-EXTRA | Không áp dụng sự kiện ngoài phạm vi được phép | Tập đã nhận đối chiếu ngược với phạm vi/quyền và danh mục | Bản ngoài phạm vi trong ca được tách để xử lý, không tạo tác động không được phép |
| C-ORDER | Đúng nghĩa khi nhận khác thứ tự | Kịch bản thứ tự nguồn khác thứ tự nhận | Giữ lịch sử, không làm lùi trạng thái trái quy tắc giả lập |
| C-EVIDENCE | Kết quả có thể tính lại và theo dấu | Dữ liệu/phiên bản/kịch bản thuộc quyết định | Có nguồn, khóa, mốc, trạng thái từng lớp và bằng chứng đủ cho các kết luận |

Các tiêu chí phải đồng thời được xem xét theo phạm vi. C-TIME đạt không bù cho một tác động sai hoặc một sự kiện ngoài quyền bị áp dụng. C-RESULT không làm thời gian trở nên không quan trọng; nếu kết quả đúng quá muộn so với tiêu chí đã chốt thì phần thời gian vẫn chưa đạt.

Đạt ngưỡng của một lượt dữ liệu không có nghĩa mọi kịch bản bắt buộc đã được thực hiện. Ví dụ tập dữ liệu có một bản gửi lại tuần tự chưa chứng minh hành vi khi hai bản cùng đến đồng thời. Cần quản lý cả kết quả theo tập và mức bao phủ kịch bản.

## 5. Định nghĩa tính đầy đủ bằng một tập kỳ vọng

### 5.1. Tính đầy đủ ở tiếp nhận và ở kết quả

Gọi E là tập các khóa sự kiện kỳ vọng, R là các khóa đã được nhận hợp lệ và A là các khóa có kết quả áp dụng đúng, cùng trong phạm vi và mốc đã xác định.

    Bao phủ nhận = số khóa thuộc cả E và R / số khóa trong E

    Bao phủ kết quả đúng = số khóa thuộc cả E và A / số khóa trong E

Hai tỷ lệ trả lời hai câu hỏi khác nhau. Một sự kiện có trong R nhưng chưa có trong A có thể đang chờ, lỗi xử lý hoặc thiếu bằng chứng đích. Không gọi cả hai là “tỷ lệ đồng bộ” mà không nêu định nghĩa.

Ngoài các phần giao, cần kiểm tra:

- **E chưa có trong R:** kỳ vọng nhưng chưa tìm thấy ở bên nhận tại mốc chốt.
- **E đã nhận nhưng chưa có kết quả đúng:** cần phân loại pending, lỗi, sai kết quả hoặc thiếu bằng chứng.
- **R ngoài E:** dữ liệu ngoài danh mục cần được kiểm tra nguồn/phạm vi; chưa tự chứng minh mọi bản ngoài danh mục đều sai nếu danh mục thực tế chưa đầy đủ.
- **Nhiều bản nhận cùng khóa:** gửi lại hoặc xung đột nội dung, phải phân biệt trước khi xử lý.

Trong ca, danh mục được giả định đầy đủ và phạm vi được chốt, nên bản ngoài danh mục được tách rõ. Với dữ liệu thật, trước khi kết luận cần kiểm tra cách lấy đủ trang, bộ lọc, độ trễ nguồn và namespace.

### 5.2. Không dùng chính dữ liệu đã nhận làm toàn bộ cái phải có

Nếu chỉ lấy bảng nhận rồi báo “tất cả bản nhận đều có mã”, các sự kiện chưa hề đến sẽ không xuất hiện để bị phát hiện. Danh mục kỳ vọng phải có căn cứ độc lập, chẳng hạn sổ nguồn hoặc danh mục sự kiện được nguồn xác nhận.

Một khoảng trống sequenceNo có thể là dấu hiệu điều tra nếu hợp đồng có quy tắc tương ứng. Nó chưa đủ chứng minh thiếu khi số thứ tự được cấp không liên tục hoặc dùng cho loại sự kiện khác. Nguồn kỳ vọng và nghĩa của sequenceNo phải được làm rõ.

### 5.3. Mẫu số bằng không

Nếu E rỗng, tỷ lệ trên không xác định trong lượt đó. Ghi không có sự kiện thuộc phạm vi và áp dụng quy tắc đánh giá đã thống nhất; không báo 100% như thể đã chứng minh xử lý đầy đủ trên một nhóm có giao dịch. Một tập không có dữ liệu cũng chưa cung cấp bằng chứng cho các kịch bản chức năng.

## 6. Độ trễ cần có mốc và mẫu số rõ ràng

### 6.1. Ba phép đo khác nhau

| Chỉ số | Mốc đầu → mốc cuối | Câu hỏi được trả lời |
|---|---|---|
| Thời gian phản hồi lời gọi | Bên gọi bắt đầu gửi → nhận đủ phản hồi | Bên gọi chờ phản hồi bao lâu trong phép đo đó? |
| Độ trễ tiếp nhận | Sự kiện xảy ra tại nguồn → nhận hợp lệ ở đích | Thông tin đi đến nơi nhận mất bao lâu? |
| Độ trễ đến kết quả đúng | Sự kiện xảy ra tại nguồn → tác động đúng đã áp dụng ở đích | Người dùng/hệ thống đích có kết quả đúng sau bao lâu? |

C-TIME trong bài dùng **độ trễ đến kết quả đúng**, không dùng thời gian phản hồi API. Bên nhận có thể phản hồi rất nhanh rồi còn chờ xử lý lâu. Nếu mục tiêu còn bao gồm màn hình hiển thị hoặc thông báo đến khách hàng, phải bổ sung mốc cuối và phép đo phù hợp; appliedAt của một dịch vụ không tự đại diện cho các bước đó.

    Độ trễ đến kết quả đúng = correctAppliedAt − occurredAt

correctAppliedAt phải là mốc có bằng chứng tác động đúng thuộc phạm vi đã chốt, không phải mốc đưa vào hàng đợi hoặc thời điểm một lần xử lý sai đã kết thúc. Khi có sửa/phục hồi, giữ các mốc cũ và dùng mốc kết quả đúng thực sự; không sửa lùi thời điểm để biến kết quả muộn thành đúng hạn.

### 6.2. Cửa sổ phát sinh và thời điểm chốt

Cửa sổ phát sinh xác định sự kiện nào thuộc tập E, thường theo occurredAt hoặc quy tắc nghiệp vụ đã thống nhất. Thời điểm chốt xác định bên nhận đã có gì và đã áp dụng đến đâu khi quan sát. Không chọn tập E theo các sự kiện đã nhận xong, vì cách đó loại chính các trường hợp chậm/mất đang cần đánh giá.

Muốn kết luận một sự kiện có đáp ứng thời hạn 60 giây, phải có đủ thời gian quan sát đến hạn của nó hoặc có bằng chứng đã hoàn tất. Nếu chốt khi một sự kiện mới xảy ra mười giây, chưa thể kết luận nó vi phạm hạn 60 giây. Hồ sơ cần quy tắc cho các trường hợp chưa đến hạn và kế hoạch quan sát tiếp, không đổi mẫu số âm thầm.

Trong bộ mẫu dưới đây, mọi sự kiện kỳ vọng xảy ra không muộn hơn 08:10 và chốt lúc 08:20, nên mọi hạn 60 giây đã qua. Không có trường hợp chưa đủ thời gian quan sát để xét C-TIME.

### 6.3. Chỉ số đúng hạn trên toàn tập kỳ vọng

    Tỷ lệ kết quả đúng hạn = số khóa kỳ vọng có kết quả đúng với độ trễ ≤ 60 giây
                              / số khóa kỳ vọng

Trong C-TIME, sự kiện lỗi, chưa nhận, chưa áp dụng hoặc chưa có bằng chứng không được bỏ khỏi mẫu số. Chúng chưa đóng góp vào tử số đúng hạn. Nếu thực tế có sự kiện đã hoàn tất nhưng mất mốc, kết luận phù hợp là chưa đủ bằng chứng cho điều kiện thời gian của sự kiện đó; không tự gán không giây hoặc suy đoán một giá trị thuận lợi.

Đây là tiêu chí nghiệm thu theo bằng chứng. Nó không khẳng định mọi trường hợp thiếu bằng chứng chắc chắn có độ trễ lớn hơn 60 giây trong thực tế. Báo rõ số trường hợp và lý do để người quyết định hiểu giới hạn.

### 6.4. Trung bình và phân vị dùng để mô tả điều gì?

Có thể báo trung bình hoặc p95 của nhóm đã có kết quả đúng và đủ mốc, nhưng phải đặt tên đúng nhóm. Không gọi p95 của nhóm hoàn tất là p95 toàn tập nếu còn sự kiện không có độ trễ hoàn chỉnh.

Trong bài, cách tính p95 minh họa là sắp các độ trễ tăng dần và lấy phần tử ở vị trí làm tròn lên của 0,95 × N, đánh số từ một. Phương pháp phân vị cần được chốt trước; các công cụ khác có thể nội suy và trả giá trị khác.

C-TIME dùng tỷ lệ trên toàn E; p95 là chỉ số bổ sung mô tả nhóm đo được, không phải điều kiện thay thế trong mẫu này. Nếu dự án chọn p95 làm ngưỡng nghiệm thu chính, phải định nghĩa mẫu số, xử lý timeout/pending, phương pháp và mức bao phủ dữ liệu. Không đổi phương pháp sau khi thấy kết quả.

### 6.5. Đồng hồ và chất lượng mốc

Khi lấy hiệu thời điểm từ hai hệ thống, cần độ tin cậy đồng hồ, múi giờ, độ chính xác và nguồn ghi. Nếu thời gian lệch gây độ trễ âm, không tự đổi số âm thành không và tiếp tục báo đạt. Ghi lỗi chất lượng dữ liệu và xử lý trước hoặc nêu phần chưa thể kết luận.

Khi phép đo gần sát ngưỡng và độ không chắc chắn của đồng hồ có thể làm đổi kết luận, cần quy tắc xử lý đã thống nhất hoặc phép đo đủ chính xác hơn. Một giá trị nhiều chữ số không tự chứng minh độ chính xác tương ứng.

## 7. Chuẩn bị tập kỳ vọng và dữ liệu thực hành

### 7.1. Phạm vi của TEST-INT-01

Giả định phiên dữ liệu có:

- Nguồn Carrier-A và Order-App, phiên bản yêu cầu AC-INT 0.1, phiên bản sản phẩm thử được lưu trong hồ sơ khi thực hiện thật.
- Sáu vận đơn VN-01 đến VN-06. Mỗi vận đơn có S1, sequenceNo 1, loại RECEIVED xảy ra 08:00:00; S2, sequenceNo 2, loại DELIVERED xảy ra 08:10:00.
- Danh mục nguồn xác nhận đủ **12 cặp khóa kỳ vọng**, độc lập với bảng tiếp nhận.
- Cửa sổ phát sinh gồm 08:00:00 đến hết 08:10:00 ngày giả lập 10/05/2027 UTC. Chốt lượt đầu lúc **08:20:00** cùng ngày.
- Không có đính chính, đổi mã hoặc xung đột nội dung trong dữ liệu gốc. Mỗi kết quả đúng được xác nhận bằng nội dung/lịch sử ở đích, không chỉ một nhãn trạng thái.
- Đồng hồ và độ chính xác mốc được giả định đủ cho các phép tính giây dưới đây. Nếu hệ thống thật chưa chứng minh được điều này, phải giữ điểm mở về phép đo.

Đây là tập kiểm tra chức năng và diễn giải chỉ số có quy mô nhỏ. Chưa có hồ sơ tải vận hành, dung lượng nền hoặc mức sử dụng thực tế, nên không suy kết quả này là bằng chứng hiệu năng ở mọi tải. Khi nghiệm thu hiệu năng, cần chốt thêm điều kiện và kế hoạch riêng phù hợp.

### 7.2. Dữ liệu nguồn, tiếp nhận và kết quả ở 08:20

| Khóa | occurredAt | firstReceivedAt | correctAppliedAt | Tình trạng tại 08:20 |
|---|---|---|---|---|
| VN-01/S1 | 08:00:00 | 08:00:01 | 08:00:04 | Áp dụng đúng, một tác động |
| VN-01/S2 | 08:10:00 | 08:10:02 | 08:10:06 | Áp dụng đúng, một tác động |
| VN-02/S1 | 08:00:00 | 08:00:02 | 08:00:08 | Áp dụng đúng, một tác động |
| VN-02/S2 | 08:10:00 | 08:10:03 | 08:10:10 | Áp dụng đúng, một tác động |
| VN-03/S1 | 08:00:00 | 08:00:03 | 08:00:12 | Áp dụng đúng, một tác động |
| VN-03/S2 | 08:10:00 | 08:10:04 | 08:10:15 | Áp dụng đúng, một tác động |
| VN-04/S1 | 08:00:00 | 08:00:04 | 08:00:18 | Áp dụng đúng, một tác động |
| VN-04/S2 | 08:10:00 | 08:10:05 | 08:10:20 | Áp dụng đúng, một tác động |
| VN-05/S1 | 08:00:00 | 08:00:05 | 08:00:45 | Áp dụng đúng, một tác động |
| VN-05/S2 | 08:10:00 | 08:10:06 | Chưa có | Đã nhận hợp lệ, xử lý lỗi, chưa có tác động đúng |
| VN-06/S1 | 08:00:00 | 08:00:06 | 08:01:15 | Áp dụng đúng, một tác động |
| VN-06/S2 | 08:10:00 | Chưa thấy | Chưa có | Chưa tìm thấy ở bên nhận theo dữ liệu chốt |

Có thêm hai bản nhận kỹ thuật:

| Bản nhận thêm | Thời điểm nhận | Nội dung và kết quả |
|---|---|---|
| Nhận lại VN-04/S2 | 08:10:25 | Cùng nội dung bản đầu; nối cùng sự kiện, không thêm tác động |
| VN-99/S9 | 08:12:00 | Được xác nhận ngoài phạm vi nguồn/đối tượng được phép của ca; bị tách xử lý, không áp dụng |

VN-99/S9 không được tính vào số sự kiện kỳ vọng hoặc nhận hợp lệ của tập E. Tuy nhiên, phải được nhìn thấy trong kiểm tra dữ liệu ngoài phạm vi. Không bỏ dòng này khỏi hồ sơ chỉ vì nó không có trong danh mục.

### 7.3. Phân biệt bản nhận với sự kiện được chấp nhận

Ở 08:20:

- Có 11 cặp kỳ vọng đã nhận, một bản nhận lại và một bản ngoài phạm vi: **13 bản nhận kỹ thuật**.
- Nếu chỉ nhóm tất cả cặp khóa nhận được, có **12 cặp khác nhau**, nhưng một cặp là VN-99/S9 ngoài phạm vi. Vì vậy không thể nói đã đủ 12 cặp kỳ vọng.
- Tập kỳ vọng đã nhận hợp lệ chỉ có **11/12**; VN-06/S2 còn thiếu.
- Có **10/12** sự kiện kỳ vọng đã có kết quả đúng, một đã nhận nhưng xử lý lỗi và một chưa thấy.

Đếm đủ số dòng không thay được đối chiếu danh tính và phạm vi. Cũng không gộp chỉ theo eventId: S1 hoặc S2 của sáu vận đơn là các sự kiện khác nhau.

## 8. Tính chỉ số và đánh giá lượt 08:20

### 8.1. Kết quả và tính đầy đủ

Bao phủ tiếp nhận hợp lệ = **11/12 ≈ 91,67%**: chưa đạt C-RECEIVE yêu cầu 100% ở thời điểm chốt.

Bao phủ kết quả đúng = **10/12 ≈ 83,33%**: chưa đạt C-RESULT yêu cầu mỗi sự kiện kỳ vọng có kết quả đúng. Với dữ kiện đã cho, không có tác động sai ở 10 sự kiện đã áp dụng; vẫn còn hai sự kiện chưa có kết quả bắt buộc.

Bản nhận lại VN-04/S2 không thêm tác động theo nguồn bằng chứng của ca, nên kịch bản gửi lại cụ thể này đáp ứng phần quan sát của C-NODUP. Chưa thực hiện kịch bản đồng thời hoặc gửi lại sau sự cố, nên chưa kết luận toàn bộ C-NODUP đã được kiểm chứng.

VN-99/S9 bị tách và không áp dụng, đáp ứng phần kịch bản ngoài phạm vi cụ thể đã được đưa vào dữ liệu. Điều này chưa thay kiểm chứng mọi loại quyền hoặc mọi bản ngoài phạm vi có thể có.

### 8.2. Độ trễ của nhóm có kết quả đúng

Mười độ trễ, đơn vị giây, tăng dần:

    4; 6; 8; 10; 12; 15; 18; 20; 45; 75

Tổng = **213 giây**; trung bình của **10 sự kiện kỳ vọng đã áp dụng đúng và đủ mốc** = **21,3 giây**.

p95 theo quy tắc đã chốt: vị trí làm tròn lên của 0,95 × 10 = 10, nên **p95 = 75 giây** cho đúng nhóm 10 sự kiện này. Hai sự kiện còn lại chưa có độ trễ hoàn tất, nên không gọi đây là p95 của toàn bộ 12 sự kiện kỳ vọng.

Số trung bình 21,3 giây nhỏ hơn 60 giây không chứng minh C-TIME đạt. C-TIME không đặt ngưỡng cho số trung bình, và mẫu số của nó là toàn E.

### 8.3. Tỷ lệ đúng hạn theo tiêu chí

Có **chín** sự kiện có kết quả đúng trong không quá 60 giây. VN-06/S1 mất 75 giây, quá hạn; VN-05/S2 và VN-06/S2 chưa có kết quả đúng khi mọi hạn đã qua.

    Tỷ lệ kết quả đúng hạn = 9/12 = 75%

C-TIME yêu cầu ít nhất 90%, nên **chưa đạt**. Với N = 12, cần ít nhất làm tròn lên của 0,90 × 12 = **11 sự kiện đúng hạn**; chín chưa đủ.

Nếu chỉ dùng chín trên 10 sự kiện đã hoàn tất để báo 90%, đã đổi mẫu số so với tiêu chí. Có thể báo riêng 9/10 như một mô tả có tên đúng, nhưng không dùng nó thay kết quả 9/12 khi nghiệm thu C-TIME.

Không có dữ kiện để xác định nguyên nhân độ trễ 75 giây, lỗi xử lý hoặc sự kiện chưa thấy. Kết quả tính đủ để đánh giá các tiêu chí trên, chưa đủ quy nguyên nhân cho mạng, mã ứng dụng hoặc một bên cụ thể.

## 9. Nhận muộn hoặc phục hồi không xóa vi phạm thời hạn

Giả định lượt tiếp theo có thêm dữ kiện:

- VN-05/S2 được phục hồi và áp dụng đúng lúc **08:21:30**; không có bản gửi nghiệp vụ mới cho sự kiện này.
- VN-06/S2 nhận hợp lệ lúc **08:22:00**, áp dụng đúng lúc **08:22:30**.
- Không có thay đổi hay bản nhận khác. VN-99/S9 vẫn không áp dụng; bản trùng vẫn không tạo thêm tác động.
- Thời điểm chốt mới là **08:25:00**.

Lượt mới có 14 bản nhận kỹ thuật: 13 bản cũ và một bản VN-06/S2. Có 12 cặp kỳ vọng đã nhận và áp dụng đúng, nên bao phủ nhận/kết quả đúng của tập E đều **100%**.

Nhưng độ trễ hai sự kiện phục hồi/nhận muộn là:

- VN-05/S2: 08:21:30 − 08:10:00 = **690 giây**.
- VN-06/S2: 08:22:30 − 08:10:00 = **750 giây**.

Cả hai vẫn quá 60 giây. Số đúng hạn của tập gốc vẫn **chín/12 = 75%**. Không thay occurredAt bằng thời điểm thử lại/nhận muộn, và không đổi correctAppliedAt thành một mốc trước khi có kết quả đúng.

Nếu mô tả toàn bộ 12 độ trễ ở lượt mới, tổng là 213 + 690 + 750 = **1.653 giây**, trung bình **137,75 giây**. p95 lấy vị trí làm tròn lên của 0,95 × 12 = 12, bằng **750 giây**. Phương pháp phân vị với mẫu nhỏ đặt p95 tại giá trị lớn nhất trong ca này; không suy rộng đó là đặc điểm của mọi quy mô mẫu.

Giữ kết quả 08:20 cùng lịch sử thiếu/lỗi và kết quả 08:25. Việc phục hồi hoàn tất làm rõ tình trạng hiện tại; nó không biến lượt trước thành đủ hoặc đúng hạn. Muốn chứng minh bản sửa đáp ứng thời hạn, cần một phép kiểm chứng mới với tiêu chí, điều kiện và tập dữ liệu phù hợp, không sửa kết quả cũ.

## 10. Bao phủ kịch bản trước khi kết luận về toàn tích hợp

Một tập số liệu chỉ có giá trị trong điều kiện của nó. Để nghiệm thu phạm vi tích hợp, cần kiểm tra các nhánh chức năng, lỗi và dữ liệu theo rủi ro và nghĩa vụ đã chốt.

| Nhóm kịch bản | Điều cần bảo vệ | Loại bằng chứng cần có |
|---|---|---|
| Sự kiện hợp lệ mới | Dữ liệu đúng được nhận và áp dụng đúng đối tượng | Đầu vào, quyền, bản nhận, trạng thái xử lý và kết quả đích |
| Bản gửi lại cùng nội dung | Không tạo thêm tác động nghiệp vụ vì gửi lại | Nhiều lần nhận nối cùng sự kiện; số tác động đúng phạm vi |
| Hai bản đến đồng thời | Bảo vệ kết quả khi không còn thứ tự tuần tự thuận lợi | Dấu vết các lần đồng thời, sự kiện nội bộ và tác động cuối |
| Cùng khóa khác nội dung | Phát hiện xung đột, giữ lịch sử, không âm thầm ghi đè | Hai nội dung, phản hồi/luồng ngoại lệ và người xử lý |
| Nhận khác thứ tự nguồn | Lịch sử đủ, trạng thái đúng nghĩa đã xác nhận | sequenceNo, thời điểm nhận/áp dụng và trạng thái trước/sau |
| Bản chưa nhận ở mốc chốt | Phát hiện từ nguồn kỳ vọng và có đầu mối đối soát | Danh mục nguồn độc lập, phạm vi truy vấn và khóa còn thiếu |
| Đã nhận nhưng lỗi áp dụng | Không nhầm đủ tiếp nhận với đủ kết quả | Trạng thái lỗi, dấu vết xử lý và bằng chứng phục hồi |
| Mất phản hồi | Không tự tạo ý định/sự kiện mới vì chưa biết kết quả | Mã gốc, các lần truyền/tra cứu và tác động cuối |
| Ngoài quyền/phạm vi | Không tạo tác động không được phép, không tiết lộ vượt quyền | Chính sách đã xác nhận, dữ liệu ca và tác động thực |
| Thiếu hoặc sai dữ liệu/mốc | Không dùng giá trị giả để báo đủ/đúng hạn | Lỗi kiểm tra dữ liệu, nhóm thiếu bằng chứng và cách xử lý |
| Quanh hạn thời gian | Dùng đúng dấu so sánh và độ chính xác | Ca 59, 60, 61 giây trong phép đo kiểm soát phù hợp |
| Phục hồi sau gián đoạn | Tiếp tục phần thiếu, giữ kết quả/lịch sử và không lặp tác động | Trạng thái trước/sau, khóa, kết quả và đối soát |

Những dòng này là kế hoạch, chưa phải tuyên bố đã chạy. TEST-INT-01 có một bản nhận lại và một lỗi xử lý, nhưng không bao phủ mọi hàng. Cần bảng theo dõi ca và bằng chứng trước khi ra quyết định về phạm vi rộng hơn.

Ca đúng 60 giây đáp ứng điều kiện **không quá** 60 nếu phương pháp đo đủ chính xác; 61 không đáp ứng. Khi đồng hồ hoặc phép đo có độ không chắc chắn gần ngưỡng, không tự quyết định bằng cách làm tròn thuận lợi. Chốt quy tắc và cải thiện đo khi cần.

### Trường hợp nhận khác thứ tự

Có thể chuẩn bị một ca độc lập: S2, sequenceNo 2, đến trước S1, sequenceNo 1 của cùng vận đơn. Kiểm tra cả hai được giữ trong lịch sử và sau khi áp dụng theo quy tắc mẫu, S1 đến muộn không làm lùi trạng thái đã biết từ S2.

Đừng tự sửa ngày nghiệp vụ hoặc loại S1 để làm chuỗi nhận có vẻ đúng thứ tự. Một ca kiểm tra phải làm lộ hành vi cần bảo vệ, không biến dữ liệu khó thành luồng thuận lợi trước khi chạy.

Nếu hợp đồng có sự kiện điều chỉnh hoặc nhiều vòng hành trình, cần kịch bản và quy tắc riêng. Việc ca đơn giản trên đạt chỉ chứng minh phạm vi được kiểm tra.

## 11. Chốt điều kiện thực hiện để kết quả có thể đánh giá

Tiêu chí định lượng chỉ có ý nghĩa khi các bên biết đo trong điều kiện nào. Hồ sơ thực hiện cần đủ thông tin để đội khác tính lại hoặc hiểu giới hạn của kết quả.

### 11.1. Trước khi thực hiện

1. Nhận diện phiên bản yêu cầu, hợp đồng, phần mềm, cấu hình và quy tắc.
2. Chốt tập kỳ vọng, namespace, khóa, dữ liệu hợp lệ/không hợp lệ và cách chứng minh danh mục đầy đủ.
3. Xác định nguồn của từng mốc và khả năng đo/đối chiếu đồng hồ.
4. Chốt cửa sổ phát sinh, thời điểm chốt và cách xử lý sự kiện sát cuối cửa sổ.
5. Chốt tải gửi, mẫu phân bố, dung lượng nền, trạng thái phụ thuộc và môi trường khi dùng kết quả cho chất lượng ở điều kiện đó.
6. Chuẩn bị cách quan sát tiếp nhận, lưu, xử lý và tác động đích; xác định tín hiệu hoàn tất và các tác động có thể đến muộn.
7. Chốt công thức, phương pháp phân vị, làm tròn hiển thị và quy tắc dữ liệu thiếu.
8. Xác định người cung cấp bằng chứng, người kiểm chứng và người có quyền quyết định.

Một cấu hình chưa được cung cấp phải được ghi còn thiếu. Không gọi hồ sơ “sẵn sàng chạy” nếu nguồn mốc hoặc cách kiểm tra tác động bắt buộc chưa có. Có thể tiếp tục phần chuẩn bị độc lập; phần kết luận phụ thuộc đầu vào đó còn bị chặn hoặc cần làm rõ.

### 11.2. Trong khi thực hiện

Giữ mọi bản gửi/nhận thuộc phạm vi với khóa và mã từng lần, kể cả lỗi/timeout/bản gửi lại. Theo dõi số nguồn kỳ vọng và các nhánh bị từ chối để không lẫn bản nhận kỹ thuật với sự kiện được chấp nhận.

Nếu có gián đoạn của công cụ quan sát, ghi thời điểm và phần dữ liệu bị ảnh hưởng. Không chỉ chạy lại nhóm thuận lợi rồi gộp với phần khác thành một lượt có vẻ hoàn chỉnh mà thiếu quy tắc. Một lần chạy mới cần có định danh và phạm vi rõ.

Khi đối soát tác động, kiểm tra nội dung, đối tượng và số lần trong phạm vi, không chỉ có một cờ thành công. Một bản APPLIED nhầm vận đơn hoặc dùng nội dung sai không được tính vào tử số kết quả đúng.

### 11.3. Sau khi thực hiện

Chốt dữ liệu theo mốc, tính chỉ số từ nguồn đã giữ và đối chiếu các tổng theo cấp hạt. Báo nhóm chưa nhận, đã nhận nhưng lỗi/chờ, sai kết quả, thiếu mốc và ngoài phạm vi riêng khi có.

Kết quả cần liên kết tiêu chí, ca, dữ liệu và phiên bản. Nếu dùng bảng trạng thái hiện tại, phải có ảnh chụp hoặc lịch sử đủ để tái lập mốc cũ. Một trạng thái được sửa sau đó không tự chứng minh nó đã đúng ở lúc nghiệm thu.

Nếu sửa sản phẩm, xác định phần cần kiểm chứng lại và hồi quy theo ảnh hưởng. Giữ kết quả cũ; không thay tham số hoặc thời điểm chỉ để lần cũ trở thành đạt.

## 12. Trách nhiệm về phép đo và quyết định

| Vai trò | Đầu vào/trách nhiệm chính | Điều không tự có quyền làm |
|---|---|---|
| Chủ quy trình/người sử dụng đại diện | Xác nhận kết quả cần có, hậu quả của dữ liệu muộn/thiếu và tác vụ | Mặc định quyết định mọi cơ chế kỹ thuật |
| Chủ dữ liệu nguồn | Xác nhận danh mục kỳ vọng, nghĩa mã/mốc và dữ kiện nguồn | Tự coi mọi dữ liệu không khớp là lỗi bên nhận |
| Bên sở hữu tích hợp/kỹ thuật | Giải thích cơ chế, phạm vi cam kết, môi trường và dấu vết | Âm thầm đổi kết quả bắt buộc hoặc mẫu số để hợp thiết kế |
| Kiểm thử/người kiểm chứng | Thiết kế/kiểm tra ca, chất lượng bằng chứng và phép tính | Tự miễn trừ nghĩa vụ hoặc ký chấp nhận thay người có quyền |
| Dữ liệu/vận hành | Cung cấp nguồn mốc, lịch sử, đối soát và đầu mối xử lý sau nhận | Sửa mất lịch sử để làm báo cáo sạch |
| BA | Làm rõ tiêu chí, giữ truy vết, phân tích mâu thuẫn và điều phối điểm mở | Tự đặt ngưỡng đã được phê duyệt hoặc suy phê duyệt từ im lặng |
| Người có thẩm quyền nghiệm thu | Xem xét kết luận/giới hạn và quyết định đúng phạm vi được giao | Mặc định chấp thuận mọi phạm vi khác ngoài quyền |

Hồ sơ thật cần người/đầu mối đã nhận trách nhiệm và thời hạn, không chỉ tên nhóm. Các câu hỏi chưa được quyết định phải nhìn thấy được, với ảnh hưởng đến hoạt động tiếp theo.

Nếu một tiêu chí cần thay vì nhu cầu thay đổi, phải ghi phiên bản, lý do, phân tích ảnh hưởng và xác nhận đúng thẩm quyền. Không giảm ngưỡng sau khi nhìn kết quả rồi dùng ngưỡng mới để tuyên bố lần thử cũ đạt, mà không nêu đó là một quyết định khác và giữ kết quả theo cơ sở cũ.

## 13. Ca độc lập: nghiệm thu kết quả hoàn tiền

### 13.1. Dữ kiện và giả định

Đơn hàng **900.000 đồng**, có hai lần hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai được gửi trùng.

Bổ sung các **giả định học tập**:

- RF-01 là một ý định hoàn hợp lệ 300.000 đồng; RF-02 là một ý định hoàn hợp lệ 200.000 đồng.
- Bản gửi trùng là cùng RF-02/cùng nội dung, không phải ý định thứ ba.
- Hai ý định hợp lệ thực sự hoàn tất thành công đúng một lần, được xác nhận bởi hai giao dịch cuối PAY-01 và PAY-02 theo nguồn có thẩm quyền giả lập.
- Không có phí, đổi tiền hoặc điều chỉnh khác. Không cung cấp các mốc để tính độ trễ hoặc ngưỡng thời gian của ca hoàn.

Kết quả đúng là tổng hoàn **500.000 đồng**, giá trị còn lại **400.000 đồng**. Nếu tính thêm bản trùng RF-02, tổng sai **700.000 đồng**, còn lại **200.000 đồng**. Tổng sai vẫn dưới giá trị đơn 900.000 đồng, nên chỉ kiểm tra không vượt tổng chưa đủ ngăn trùng.

Ca này độc lập với TEST-INT-01; không đưa ba lần gửi hoàn vào mẫu số 12 sự kiện giao hàng. Cũng không mang ngưỡng 60 giây/90% của giao hàng sang ca hoàn khi chưa có quyết định và nhu cầu riêng.

### 13.2. Tiêu chí theo ba mặt

| Mặt nghiệm thu | Điều phải làm rõ/kiểm chứng trong ca hoàn |
|---|---|
| Kết quả | RF-01/RF-02 là hai ý định riêng; cùng RF-02 không tạo thêm tác động; tiền/đơn vị/đối tượng và giao dịch cuối khớp |
| Tính đầy đủ | Mọi ý định thuộc tập đã chốt nối được đến kết quả cuối và ghi nhận nội bộ theo phạm vi; không bỏ ý định timeout khỏi tập kỳ vọng |
| Độ trễ | Xác định mốc từ đâu đến đâu, nguồn xác nhận hoàn tất, thời hạn và cách xử lý kết quả chưa biết; dữ kiện hiện tại chưa đủ để tính hoặc kết luận |

Ba lần nhận hoặc ba phản hồi tốt không được đếm thành ba ý định hoàn. Nếu bảng nối lặp PAY-02 qua hai lần gửi, phải phân biệt đếm lặp báo cáo với hai tác động tài chính thực sự khác nhau.

Một phản hồi tiếp nhận nhanh chưa chứng minh đã hoàn tiền xong. Timeout cũng chưa chứng minh chưa hoàn. Cần năng lực tra cứu/đối soát/nhận dạng được các bên xác nhận; không tự tạo mã ý định mới để gửi lại khi kết quả cũ chưa rõ.

### 13.3. Phạm vi bằng chứng còn thiếu

Dữ kiện giả định hai kết quả cuối cho phép tính tiền đúng và mô tả kỳ vọng không hoàn trùng. Nó chưa chứng minh phần mềm thực thi nhận dạng tốt với đồng thời, mất phản hồi hoặc phục hồi sau lỗi. Cần các ca và nguồn bằng chứng phù hợp để nghiệm thu hệ thống thực.

Chưa có mốc và tiêu chí thời gian, nên không gắn nhãn đúng hạn hoặc chậm. Không lấy thời gian trả phản hồi ở một API khác làm thay cho kết quả tài chính của ca này.

Quy tắc phiếu nguyên dương, thiếu chứng từ trước chọn cấp và ngưỡng 20.000.000 đồng thuộc tình huống phiếu duyệt. Nếu tích hợp chính quy trình đó, phải kiểm tra đúng thứ tự: tiền nguyên dương, bổ sung trước chọn cấp khi thiếu chứng từ, rồi mới chọn trưởng bộ phận dưới ngưỡng/giám đốc từ ngưỡng với phiếu đủ điều kiện. Không tự áp dụng các cấp đó cho ca hoàn tiền. Fit-Gap hai CRM và lựa chọn ba hồ sơ nhà cung cấp cũng là các ca độc lập, không bổ sung mẫu số hoặc ngưỡng nghiệm thu ở đây.

## 14. Ghi kết luận nghiệm thu có phạm vi

Một báo cáo nên chỉ ra kết quả theo từng tiêu chí và mức bao phủ kịch bản, sau đó người có quyền mới quyết định trong phạm vi được giao.

### 14.1. Kết luận mẫu cho TEST-INT-01 lúc 08:20

> Với danh mục 12 cặp kỳ vọng của TEST-INT-01 và mốc chốt 08:20, có 11 cặp được nhận hợp lệ, 10 cặp đã áp dụng đúng và chín cặp có kết quả đúng trong 60 giây. C-RECEIVE, C-RESULT và C-TIME chưa đạt các điều kiện đã chốt. Bản nhận lại VN-04/S2 không tạo thêm tác động trong kịch bản đã quan sát; VN-99/S9 bị tách và không áp dụng. Chưa có đủ bằng chứng cho mọi kịch bản đồng thời, khác thứ tự, phục hồi hoặc quyền ngoài ca cụ thể. Cần xử lý sai lệch, bổ sung bằng chứng và kiểm chứng lại phạm vi liên quan trước quyết định nghiệm thu đầy đủ.

Đây là kết luận phân tích của dữ liệu giả lập, không phải phê duyệt hoặc từ chối thực tế từ một người có thẩm quyền. Không tự thêm tên người đã ký khi đề chưa cung cấp.

### 14.2. Kết luận mẫu ở 08:25

> Tập gốc đã nhận và có kết quả đúng đủ 12 cặp ở mốc 08:25. Hai kết quả đến sau hạn nên tỷ lệ đúng hạn của tập gốc vẫn 9/12 = 75%; C-TIME của lượt này vẫn chưa đạt. Giữ kết quả 08:20 và lịch sử phục hồi/nhận muộn. Việc hoàn tất hiện tại chưa thay bằng chứng cho các kịch bản chưa thực hiện hoặc cho hiệu năng ở tải vận hành chưa được xác định.

### 14.3. Phân biệt trạng thái đánh giá

- **Chưa đạt:** có đủ dữ kiện để thấy tiêu chí không đáp ứng, như 9/12 nhỏ hơn 90%.
- **Chưa đủ bằng chứng:** thiếu nguồn quan sát hoặc chưa thực hiện kịch bản cần thiết; không tự coi là đạt vì chưa thấy lỗi.
- **Bị chặn:** chưa thể thực hiện do thiếu môi trường, dữ liệu hoặc phụ thuộc; ghi đầu vào cần có và người xử lý.
- **Đạt trong phạm vi kiểm chứng:** bằng chứng đáp ứng tiêu chí cho phiên bản/điều kiện cụ thể; không đồng nghĩa bảo đảm mọi trường hợp tương lai.

Nếu cơ chế quản trị cho phép chấp thuận có điều kiện, cần ghi hoạt động nào được phép, điều kiện đóng, bằng chứng, chủ xử lý và người xác nhận. Không dùng nhãn đó để xóa một vi phạm hoặc che việc chưa có quyền quyết định. Việc đã gửi báo cáo, có mặt trong cuộc họp hay không phản hồi không tự là phê duyệt.

## 15. Những lỗi khiến tiêu chí có số nhưng vẫn không dùng được

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| “API thành công ít nhất 99%” nhưng chưa định nghĩa thành công | Một bên đếm phản hồi, bên kia đếm tác động | Xác định kết quả/tầng, đối tượng đếm, mẫu số và nguồn xác nhận |
| Đo độ trễ từ lúc nhận dù mục tiêu từ lúc nghiệp vụ xảy ra | Bỏ mất độ trễ trước tiếp nhận | Chốt mốc và đặt tên đúng phạm vi |
| Chỉ đo nhóm hoàn tất rồi gọi là toàn tập | Giấu lỗi, pending và mất dữ liệu | Giữ toàn tập kỳ vọng cho tiêu chí; mô tả nhóm con riêng |
| Đếm bản nhận thay sự kiện | Bản trùng che sự kiện thiếu | Đối chiếu khóa và nguồn kỳ vọng độc lập |
| Dùng trạng thái hiện tại để chứng minh mốc cũ | Mất lịch sử thiếu/lỗi/quá hạn | Giữ snapshot/lịch sử, phiên bản và thời điểm |
| Làm tròn trước khi so ngưỡng | Kết luận có thể đổi ở ranh giới | So theo giá trị gốc/quy tắc đã chốt, định dạng sau |
| Không kiểm tra dữ liệu ngoài danh mục | Bỏ sót tác động không được phép | Đối soát cả chiều từ nhận về kỳ vọng/phạm vi |
| Thêm nhiều phép đo rồi lấy trung bình một điểm tổng | Nghĩa vụ bắt buộc bị bù trừ | Báo từng tiêu chí và điều kiện phải đồng thời đáp ứng |
| Đổi ngưỡng hoặc cửa sổ sau khi biết kết quả | Không còn đánh giá theo cơ sở đã thống nhất | Quản lý thay đổi, giữ kết quả cũ và quyết định mới |
| Gọi một lần chạy nhỏ là bằng chứng mọi tải | Kết luận vượt điều kiện thử | Ghi giới hạn và bổ sung kế hoạch phù hợp với phạm vi cần quyết định |

Không phải chỉ số nào cũng cần đặt một tỷ lệ chung. Một điều kiện “không có tác động ngoài quyền trong tập ca bắt buộc” cần được giữ như nghĩa vụ của các ca đó, không làm yếu đi thành một số trung bình với các phép đo khác.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 17. Dùng đúng TEST-INT-01 và ca hoàn tiền đã trình bày; chúng độc lập về đối tượng và phép tính. Các nhánh thay đổi giả lập dưới đây không tự sửa dữ liệu gốc.

### A. Viết lại các tiêu chí mơ hồ

Với mỗi câu, chỉ ra thông tin còn thiếu và viết một khung tiêu chí có thể kiểm chứng. Các giá trị/nguồn chưa được cung cấp phải ghi chờ xác nhận, không trình bày như đã có người phê duyệt.

1. “API phải nhanh, không quá một giây.”
2. “Dữ liệu đồng bộ đầy đủ 100%.”
3. “Tất cả giao dịch thành công.”
4. “Không được gửi trùng.”
5. “Khi xử lý lỗi, thử lại cho đến khi xong.”

Yêu cầu thêm: phân biệt những nội dung có thể soạn ngay từ dữ kiện giao hàng và những nội dung cần người dùng/chủ quy trình, bên sở hữu giao tiếp, kỹ thuật hoặc vận hành làm rõ. Không chỉ thêm một số phần trăm vào các câu rồi coi đã hoàn thiện.

### B. Tính và kết luận TEST-INT-01 tại 08:20

Dùng danh mục 12 cặp, bảng dữ liệu, bản nhận lại VN-04/S2 và bản ngoài phạm vi VN-99/S9.

1. Đếm bản nhận kỹ thuật, cặp khóa khác nhau trong tất cả bản nhận và cặp kỳ vọng được nhận hợp lệ. Vì sao ba số này không giống nhau?
2. Tính bao phủ nhận và bao phủ kết quả đúng trên danh mục kỳ vọng.
3. Tính độ trễ từng sự kiện đã có kết quả đúng, số trung bình và p95 của đúng nhóm đo được.
4. Tính tỷ lệ đúng hạn C-TIME trên toàn tập và số sự kiện tối thiểu cần đúng hạn để đạt 90% khi N = 12.
5. Phân loại C-RECEIVE, C-RESULT, C-TIME; nêu phần đã quan sát và giới hạn của C-NODUP/C-EXTRA/C-ORDER.
6. Viết kết luận ngắn có phạm vi, nêu phần cần xử lý/kiểm chứng tiếp mà không tự ký nghiệm thu.

### C. Sửa cách đọc số liệu

Đánh giá từng đề xuất và nêu cách sửa:

- C1: “Trung bình 21,3 giây dưới 60 nên đạt độ trễ.”
- C2: “Trong 10 sự kiện đã hoàn tất, chín đúng hạn, tức 90%; không cần hai sự kiện chưa hoàn tất trong mẫu số.”
- C3: “Có 12 cặp khác nhau trong bảng nhận, bằng 12 kỳ vọng nên đầy đủ.”
- C4: “Tại 08:25 đã đủ 12 kết quả; cập nhật báo cáo 08:20 thành đủ và đúng hạn.”
- C5: “Lấy thời điểm nhận muộn 08:22 làm mốc đầu của VN-06/S2 thì chỉ mất 30 giây, vậy đạt C-TIME.”
- C6: “Có một ca gửi lại không lặp tác động, nên mọi lần gửi lại đồng thời hoặc sau khởi động lại đều đã được chứng minh.”
- C7: “Không có nguồn mốc cho một sự kiện thì điền trung bình của các sự kiện khác để tính phân vị.”

Sau đó tính các chỉ số ở **08:25**: số bản nhận, bao phủ nhận/kết quả đúng, tỷ lệ đúng hạn của tập gốc, trung bình và p95 toàn bộ 12 độ trễ. Chỉ rõ kết quả nào đã thay đổi và kết quả nào không được sửa hồi tố.

### D. Chọn bằng chứng cho một ca ngoại lệ

Chọn một trong các nhánh độc lập sau:

1. Hai bản VN-04/S2 cùng nội dung đến gần như đồng thời; chưa thực hiện ca.
2. Một bản nhận cùng VN-04/S2 nhưng eventType khác, chưa có quyết định đính chính.
3. Order-App ghi APPLIED nhưng chưa có đủ dấu vết để xác nhận nội dung tại đích.
4. Đã biết một sự kiện áp dụng đúng nhưng mất correctAppliedAt và không có nguồn thời gian đáng tin khác.

Viết: tiêu chí liên quan, dữ liệu/điều kiện cần có, kết quả kỳ vọng, nguồn quan sát, người cần cung cấp/kiểm chứng và giới hạn kết luận hiện tại. Không bịa kết quả đã đạt hoặc nguyên nhân khi đề chưa cung cấp.

Nêu thêm: nếu bản cuối của một lượt xảy ra lúc 08:19:50 nhưng chốt lúc 08:20:00, có thể ngay lập tức kết luận bản đó vi phạm hạn 60 giây vì chưa thấy áp dụng không? Cần làm rõ điều gì về cửa sổ và thời gian quan sát?

### E. Tiêu chí cho ca hoàn tiền độc lập

Dùng dữ kiện đơn 900.000 đồng, RF-01 300.000 đồng, RF-02 200.000 đồng và RF-02 gửi trùng, với hai ý định đã hoàn thành đúng một lần theo giả định.

1. Tính tổng hoàn và giá trị còn lại đúng; tính số sai nếu cộng bản trùng.
2. Một báo cáo có ba lần gọi được phản hồi nhanh rồi kết luận “đủ ba khoản hoàn, hiệu năng tốt” sai ở đâu?
3. Viết tiêu chí kết quả và đầy đủ dựa trên hai ý định, gồm việc nối về giao dịch cuối và kiểm tra tác động không lặp.
4. Với dữ kiện hiện có, có thể tính hoặc phê duyệt ngưỡng thời gian hoàn không? Cần bổ sung mốc, nguồn, phạm vi và thẩm quyền nào?
5. Nếu một lời gọi timeout, có được loại ý định khỏi tập kỳ vọng hoặc tạo ý định mới cho cùng công việc để tính lại không?

### F. Chuẩn bị hồ sơ trình quyết định

Giả định người phụ trách muốn đưa TEST-INT-01 vào báo cáo nghiệm thu, nhưng chưa có hồ sơ tải, chưa chạy khác thứ tự/đồng thời và chưa có người có thẩm quyền xác nhận ngoại lệ. Viết một đoạn bàn giao gồm:

- Cơ sở, tiêu chí và kết quả đã có thể tính từ dữ liệu mẫu.
- Các tiêu chí chưa đạt, kịch bản chưa có bằng chứng và điều kiện chưa được chốt.
- Đầu ra cần bổ sung, vai trò cần tham gia và cách ghi khi người nhận/thời hạn chưa được phân công.
- Phạm vi kết luận được phép và điều không thể suy ra từ việc đã gửi báo cáo hoặc không ai phản hồi.

## 17. Gợi ý tự đối chiếu

### A. Khung tiêu chí cần có nghĩa và điều kiện

**Câu 1 — API không quá một giây:** cần thao tác/kênh, mốc đầu/cuối, tải, dữ liệu, môi trường, chỉ số tổng hợp hay giới hạn từng lần, timeout và nguồn đo. Nếu mục tiêu là kết quả ở đích, một giây phản hồi chỉ là phép đo khác; phải nối đúng tác vụ cần bảo vệ. Một giây trong câu đề xuất chưa được xác nhận là ngưỡng phù hợp của ca giao hàng.

**Câu 2 — đầy đủ 100%:** cần tập kỳ vọng độc lập, khóa, namespace, cửa sổ, thời điểm chốt và tầng nhận hay kết quả. Từ dữ kiện bài có thể nêu C-RECEIVE theo 12 cặp và 08:20; phần nguồn danh mục trong hệ thống thật cần được xác nhận cùng cách lấy đủ dữ liệu.

**Câu 3 — tất cả thành công:** định nghĩa tác động đúng, đối tượng và trạng thái cuối. Không chỉ đếm mã phản hồi. Trong ca, cần 12 kết quả hành trình đúng nội dung/phạm vi, không thiếu hoặc thêm tác động vì bản nhận lại; các ngoại lệ khác cần bộ ca.

**Câu 4 — không gửi trùng:** cần phân biệt truyền lại được phép với tác động không được lặp. Mạng hoặc bên gửi có thể gửi lại; yêu cầu của ca bảo vệ một kết quả cho cùng khóa/cùng nội dung, trong phạm vi được chốt. Không mặc định cấm mọi lần truyền lại là cách duy nhất đáp ứng nghiệp vụ.

**Câu 5 — thử lại đến khi xong:** cần mức chắc chắn của kết quả, bước được phép xử lý lại, nhận dạng ổn định, chủ điều phối, giới hạn, năng lực đối tác và đầu mối ngoại lệ. Đã nhận nhưng lỗi nội bộ khác với chưa thấy tiếp nhận; timeout không tự chứng minh chưa xảy ra tác động. Không tự đặt cơ chế gửi vô hạn hoặc tạo mã mới để bỏ qua kết quả cũ.

Có thể soạn khung từ quy tắc/khóa/phạm vi giả lập đã cho, nhưng tải, tham số vận hành, vòng đời nhận dạng, nguồn đồng hồ thật và quyền quyết định cần đúng người xác nhận. Phần chưa xác nhận được ghi là điểm mở, không trở thành nghĩa vụ đã phê duyệt chỉ vì BA điền vào biểu mẫu.

### B. Các số ở 08:20

Có **13 bản nhận kỹ thuật**, **12 cặp khóa khác nhau trong tất cả bản nhận**, nhưng chỉ **11 cặp kỳ vọng nhận hợp lệ**. Một bản là nhận lại VN-04/S2, một cặp là VN-99/S9 ngoài phạm vi; VN-06/S2 vẫn chưa thấy.

Bao phủ nhận **11/12 ≈ 91,67%**; bao phủ kết quả đúng **10/12 ≈ 83,33%**. Chưa đạt hai điều kiện 100% đã đặt. Mười kết quả hiện có được xác nhận đúng không làm biến mất hai kết quả bắt buộc còn thiếu ở mốc này.

Mười độ trễ là **4, 6, 8, 10, 12, 15, 18, 20, 45, 75 giây**. Tổng **213**, trung bình nhóm đo được **21,3 giây**. p95 theo vị trí làm tròn lên là phần tử thứ **10**, bằng **75 giây**, của nhóm 10 có kết quả đúng/đủ mốc.

Chín sự kiện đúng hạn, nên C-TIME **9/12 = 75%**, chưa đạt ít nhất 90%. Cần tối thiểu **11/12** đúng hạn vì 10/12 chỉ khoảng 83,33% và số sự kiện là số nguyên.

C-NODUP có bằng chứng cho một bản gửi lại tuần tự cụ thể; chưa bao phủ mọi kịch bản. C-EXTRA có bằng chứng bản ngoài phạm vi mẫu không áp dụng, chưa thay mọi kiểm tra quyền. C-ORDER chưa được chứng minh bởi tập này vì dữ liệu gốc không có ca khác thứ tự cần quan sát. Không tự suy có đủ bằng chứng từ việc hợp đồng đã mô tả quy tắc.

Kết luận có thể dùng cấu trúc ở mục 14.1, giữ rõ tiêu chí chưa đạt và phạm vi chưa kiểm chứng. Không tự thêm người đã chấp thuận hoặc một quyền triển khai khi đề không cung cấp.

### C. Giữ đúng chỉ số và lịch sử

**C1:** C-TIME đo tỷ lệ kết quả đúng trong hạn trên toàn E, không đo trung bình. Trung bình của nhóm hoàn tất dưới ngưỡng không thay điều kiện đã chốt.

**C2:** 9/10 mô tả nhóm đã hoàn tất, khác mẫu số 12 của tiêu chí. Hai sự kiện thiếu/lỗi là chính các trường hợp không được loại để làm tỷ lệ đẹp hơn.

**C3:** một trong 12 cặp nhận là ngoài phạm vi, không thay được VN-06/S2 còn thiếu. Phải nối danh tính khóa với danh mục, không chỉ so số lượng tổng.

**C4:** giữ mốc 08:20 và cập nhật một lượt mới. Hoàn tất hiện tại không chứng minh quá khứ đã đủ/đúng hạn.

**C5:** 30 giây từ tiếp nhận đến áp dụng là một chỉ số khác. C-TIME tính từ occurredAt 08:10:00 nên VN-06/S2 mất 750 giây. Không đổi mốc đầu mà vẫn giữ tên/ngưỡng cũ.

**C6:** một ca tuần tự không chứng minh đồng thời, phục hồi hoặc bản gửi lại ngoài cửa sổ đã thử. Cần kế hoạch và bằng chứng cho phạm vi rộng hơn.

**C7:** không tạo mốc giả từ trung bình của người khác. Báo thiếu bằng chứng thời gian và tìm nguồn khôi phục đáng tin cậy nếu có; nếu không có, giữ giới hạn kết luận. Tỷ lệ theo bằng chứng không được coi trường hợp đó là đúng hạn chỉ vì muốn tính đủ.

Ở **08:25** có **14 bản nhận kỹ thuật**. Nhận hợp lệ và kết quả đúng trong tập E đều **12/12 = 100%**. Tỷ lệ đúng hạn của tập gốc vẫn **9/12 = 75%**. Hai độ trễ thêm là 690 và 750 giây; tổng toàn bộ **1.653 giây**, trung bình **137,75 giây**; p95 lấy phần tử thứ **12**, bằng **750 giây**.

Các thay đổi mô tả tình trạng hiện tại và kết quả cuối của tập. Chưa có cơ sở nói phiên bản sửa đạt thời hạn trên một lượt dữ liệu mới hoặc hiệu năng ở tải thực tế. Việc cần kiểm chứng sau sửa được lập riêng, giữ kết quả cũ.

### D. Bằng chứng cho nhánh ngoại lệ

**Hai bản đồng thời:** liên quan C-NODUP/C-RESULT. Cần chuẩn bị cùng khóa/cùng nội dung, kích hoạt điều kiện đồng thời có thể kiểm chứng và quan sát cả bản nhận, sự kiện nội bộ, lịch sử và tác động đích. Kỳ vọng không tạo thêm tác động thuộc phạm vi. Chưa chạy thì ghi cần kiểm chứng, không gắn đạt từ ca tuần tự.

**Cùng khóa khác eventType:** cần xác nhận quy tắc xung đột/đính chính, giữ các nội dung và kiểm tra không ghi đè hoặc áp dụng thay đổi ngoài quyền. Chủ nguồn/chủ nghiệp vụ và bên sở hữu giao tiếp cần tham gia; chưa có quyết định đính chính thì không tự biến bản mới thành hợp lệ.

**APPLIED chưa có bằng chứng nội dung đích:** chưa đủ để tính vào kết quả đúng chỉ dựa nhãn. Cần chủ hệ thống/đích cung cấp bản ghi, nội dung, đối tượng và lịch sử theo mốc; kiểm tra nghĩa APPLIED cùng độ trễ nguồn quan sát. Không tự khẳng định tác động chắc chắn mất hoặc chắc chắn đúng.

**Áp dụng đúng nhưng mất mốc:** có thể đủ bằng chứng về nội dung/kết quả nhưng chưa đủ để đánh giá thời gian của sự kiện. Không tự gán không giây hoặc lấy mốc khác nghĩa. Nêu giới hạn và quy tắc theo bằng chứng cho C-TIME; người có quyền quyết định xem xét đúng phần chưa chứng minh.

Sự kiện xảy ra **08:19:50**, chốt **08:20:00** mới có mười giây quan sát. Chưa thấy hoàn tất không đủ kết luận vi phạm hạn 60 giây. Cần quy tắc tập kỳ vọng/cửa sổ, theo dõi ít nhất đến hạn thích hợp hoặc ghi chưa đến hạn/chưa đủ thời gian quan sát; không lặng lẽ bỏ khỏi mẫu số. Tình huống này là nhánh riêng, không thuộc tập gốc nơi mọi sự kiện xảy ra không muộn hơn 08:10.

### E. Kết quả tài chính khác số lần gọi

Tổng hoàn đúng **500.000 đồng**, còn lại **400.000 đồng**. Nếu cộng bản trùng, tổng sai **700.000 đồng**, còn lại **200.000 đồng**. Kiểm soát không vượt đơn không phát hiện được trường hợp đó.

Ba lần gọi không phải ba ý định/khoản hoàn hợp lệ. Phản hồi nhanh chưa chứng minh hai tác động cuối đã hoàn tất hoặc nội bộ đã ghi đủ. Theo giả định có hai ý định và hai giao dịch cuối PAY-01/PAY-02; cần theo dấu và tính ở đúng cấp đó.

Tiêu chí kết quả có thể bảo vệ tiền, đối tượng, đơn vị và một tác động cho cùng RF-02; tiêu chí đầy đủ nối cả RF-01/RF-02 trong tập kỳ vọng đến kết quả cuối và bản ghi nội bộ thuộc phạm vi. Phải kiểm tra thêm tác động ngoài mong muốn hoặc ý định chưa có kết quả, không chỉ đếm bản đã nhận.

Dữ kiện chưa có mốc/ngưỡng nên **chưa tính hoặc kết luận độ trễ hoàn tiền**. Cần xác định bắt đầu khi người dùng yêu cầu, khi ý định hợp lệ được tạo hay một mốc khác; kết thúc khi tiếp nhận, hoàn tài chính hay hiển thị; nguồn đồng hồ, trạng thái cuối, điều kiện tải/phụ thuộc, hạn và người có quyền xác nhận tiêu chí. Không mang 60 giây/90% từ giao hàng sang.

Timeout không cho phép tự loại ý định khỏi tập hoặc đổi mã để tính như công việc mới. Cần xác định kết quả và cơ chế gửi lại theo hợp đồng, giữ nhận dạng cùng trách nhiệm theo dõi đến kết quả. Ca hoàn tiền và ca phiếu duyệt có phạm vi quy tắc khác nhau; không tự áp dụng cấp duyệt từ ngưỡng tiền ở tình huống khác.

### F. Hồ sơ trình quyết định phải giữ phần còn thiếu

Một đoạn có thể viết:

> Dữ liệu TEST-INT-01 cho phép tính kết quả tại 08:20 và 08:25 theo AC-INT 0.1. Lượt đầu chưa đạt nhận đủ, kết quả đủ và tỷ lệ đúng hạn; lượt sau đủ kết quả nhưng thời hạn của tập gốc vẫn chưa đạt. Chưa có hồ sơ tải và bằng chứng các kịch bản khác thứ tự/đồng thời/phục hồi liên quan, nên chưa kết luận toàn bộ phạm vi tích hợp hoặc hiệu năng vận hành. Cần các bên sở hữu nguồn/nhận, kiểm thử và vận hành bổ sung kế hoạch, dữ liệu, bằng chứng và xử lý sai lệch; chủ trách nhiệm/thời hạn cụ thể còn chờ phân công nếu chưa được xác nhận. Người có thẩm quyền xem xét quyết định theo phạm vi sau khi có hồ sơ đủ; việc đã gửi báo cáo hoặc chưa phản hồi không tự là phê duyệt.

Không cần xin một quyền đã được cung cấp trong dự án, nhưng phải biết quyền nào đang được áp dụng. Nếu có đề nghị chấp thuận ngoại lệ, cần người có quyền, căn cứ, phạm vi, thời hạn/điều kiện và lịch sử quyết định theo cơ chế thực tế; bài không tự tạo ngoại lệ để các tiêu chí chưa đạt trở thành đạt.

## 18. Mẫu tiêu chí nghiệm thu tích hợp có thể tái sử dụng

| Trường | Nội dung cần ghi |
|---|---|
| Mã/phiên bản | Tiêu chí, yêu cầu và hợp đồng đang có hiệu lực |
| Mục tiêu/kết quả | Tác vụ hoặc quyết định nghiệp vụ cần được hỗ trợ |
| Phạm vi | Hệ thống, hành trình, nguồn, đối tượng, quyền và loại tác động |
| Cấp hạt/khóa | Đơn, ý định, vận đơn, sự kiện, lần truyền hoặc kết quả; namespace và ánh xạ |
| Tập kỳ vọng | Nguồn độc lập, cách lấy đủ, cửa sổ phát sinh và điều kiện thuộc tập |
| Điều kiện đúng | Nội dung, đối tượng, quy tắc, trạng thái và tác động không được lặp |
| Chỉ số/công thức | Tử số, mẫu số, đơn vị, phân vị/tổng hợp và cách xử lý nhóm không có phần tử |
| Mốc thời gian | Nguồn đồng hồ, mốc đầu/cuối, độ chính xác, thời điểm chốt và sự kiện chưa đến hạn |
| Ngưỡng | Dấu so sánh, tỷ lệ/giá trị, cửa sổ và căn cứ được người có quyền xác nhận |
| Điều kiện đo | Tải, dữ liệu nền, môi trường, phiên bản và trạng thái phụ thuộc |
| Ngoại lệ | Trùng, khác thứ tự, chưa nhận, lỗi xử lý, timeout, xung đột, ngoài phạm vi và thiếu mốc |
| Phương pháp/bằng chứng | Ca, dữ liệu, nguồn tiếp nhận/đích, lịch sử/snapshot và cách tính lại |
| Trách nhiệm | Người cung cấp, xử lý, kiểm chứng, xác nhận và hạn có múi giờ |
| Kết luận/giới hạn | Đạt/chưa đạt/chưa đủ bằng chứng/bị chặn theo phạm vi, kịch bản chưa kiểm tra |
| Lịch sử/thay đổi | Kết quả từng mốc, sửa/phục hồi, phiên bản và quyết định thay thế |

Một tiêu chí dùng được cho phép người đọc biết phải tạo kết quả nào, đo theo cách nào và khi nào đủ cơ sở để quyết định. Giữ ba mặt kết quả, độ trễ và tính đầy đủ giúp các bên nhìn thấy cả dữ liệu đã đúng lẫn phần còn thiếu, thay vì để một chỉ số thuận lợi che khuất những nghĩa vụ chưa đáp ứng.
