# Sử dụng process mining khi có nhật ký sự kiện phù hợp

Phỏng vấn và walkthrough giúp BA hiểu cách người thực hiện mô tả công việc. Nhật ký sự kiện có thể bổ sung bằng chứng về những đường đi đã được hệ thống ghi nhận: hoạt động nào xuất hiện, thứ tự ra sao, trường hợp nào quay lại và thời gian giữa các mốc là bao lâu. Process mining khai thác loại dữ liệu đó để hỗ trợ phân tích quy trình.

Giá trị của phương pháp phụ thuộc trước hết vào dữ liệu và câu hỏi phân tích. Một hình quy trình được tạo tự động từ log thiếu sự kiện có thể rất rõ ràng nhưng vẫn không phản ánh đầy đủ công việc thực tế. BA cần xác định đơn vị trường hợp, ý nghĩa hoạt động, thời điểm và phạm vi thu thập trước khi diễn giải mô hình.

Bài học dùng nhật ký giả lập của quy trình kiểm tra, phân luồng phiếu. Các ví dụ hoàn tiền và API giao hàng là tình huống độc lập để làm rõ định danh, gửi trùng và thứ tự sự kiện. Không cộng các tập dữ liệu đó vào chỉ số của quy trình phiếu.

## 1. Process mining có thể hỗ trợ những câu hỏi nào?

Ba hướng sử dụng thường gặp là:

| Hướng sử dụng | Câu hỏi nghiệp vụ | Kết quả BA cần diễn giải |
|---|---|---|
| Khám phá hành vi từ log | Những đường đi nào đã được ghi nhận và xuất hiện bao nhiêu lần? | Luồng quan sát, biến thể, vòng quay lại và điểm bàn giao |
| Đối chiếu với mô hình/quy tắc | Dấu vết có phù hợp thứ tự và điều kiện mong đợi không? | Trường hợp phù hợp, sai lệch hoặc chưa đủ dữ liệu kết luận |
| Bổ sung phân tích hiệu suất | Trường hợp chờ ở đâu, biến thể nào lâu, nhóm nào còn tồn? | Thời gian, lượng việc và lát cắt liên quan tới mục đích cải tiến |

Process mining không tự xác định quy tắc đúng, không thay người nghiệp vụ xác nhận trách nhiệm và không chứng minh nguyên nhân chỉ bằng một đường nối có tần suất cao.

Một mô hình khám phá cho thấy phiếu 20 triệu thường tới trưởng bộ phận không có nghĩa đó là thẩm quyền đúng. Nếu quy tắc nói từ 20 triệu phải tới giám đốc, dấu vết đó có thể là bằng chứng sai lệch cần kiểm tra, không phải lý do sửa quy tắc theo tần suất.

Cũng không nên dùng process mining chỉ vì có một bảng tên `history`. Bảng có thể chỉ lưu bản cuối, các lần cập nhật kỹ thuật hoặc dữ liệu không đủ để nối thành hành trình nghiệp vụ.

## 2. Chốt câu hỏi và phạm vi trước khi lấy log

Ví dụ một câu hỏi phù hợp là:

> Trong các lượt gửi phiếu được ghi nhận trong kỳ, việc kiểm tra tiền và chứng từ có diễn ra trước chọn cấp không; các lượt đủ điều kiện bị phân sai cấp lần đầu bao nhiêu và chờ bao lâu trước khi người nhận bắt đầu?

Câu hỏi này giúp xác định cần những mốc nào, thuộc tính nào và đơn vị đếm nào. Nó khác câu “dựng toàn bộ quy trình từ dữ liệu”.

Cần ghi rõ:

- Bắt đầu và kết thúc phạm vi quan sát ở đâu.
- Một trường hợp là phiếu xuyên suốt, lượt gửi hay lần phân công.
- Kỳ dữ liệu và mốc chốt được xác định thế nào.
- Những nguồn hệ thống nào được bao phủ và những hoạt động nào chưa được ghi.
- Các trường hợp đang mở được xử lý thế nào.
- Mô hình đối chiếu là As-Is đã xác nhận hay quy tắc/To-Be.

Nếu mô hình kết thúc tại phân công nhưng câu hỏi cần đo tới lúc bắt đầu xử lý, phải lấy thêm mốc bắt đầu từ phần việc tiếp theo. Không suy ra mốc đó từ nhãn end “Đã phân công”.

## 3. Các thành phần của một event log

Một dạng log theo trường hợp thường cần ít nhất mã trường hợp, tên hoạt động và thời điểm. Để phân tích đáng tin cậy hơn, cần định danh sự kiện cùng các thuộc tính phù hợp.

| Thành phần | Vai trò | Câu hỏi kiểm tra |
|---|---|---|
| Case ID | Gom sự kiện vào cùng một trường hợp phân tích | Có đúng đơn vị nghiệp vụ cần theo dõi không? |
| Activity | Cho biết hoạt động hoặc mốc nghiệp vụ | Tên có nhất quán, cùng mức chi tiết và đúng ý nghĩa không? |
| Timestamp | Đặt sự kiện trong thời gian | Là lúc xảy ra, lúc ghi nhận hay lúc hệ thống khác nhận được? |
| Event ID | Nhận diện bản ghi/sự kiện theo hợp đồng nguồn | Phạm vi duy nhất là toàn nguồn hay chỉ trong một đối tượng? |
| Lifecycle | Phân biệt bắt đầu, hoàn tất hoặc trạng thái khác | Có thể tính thời gian phục vụ hay chỉ có một mốc? |
| Thuộc tính nghiệp vụ | Đối chiếu điều kiện và phân nhóm | Có số tiền, chứng từ và cấp thực tế tại lúc quyết định không? |
| Nguồn/phiên bản | Giải thích xuất xứ và thay đổi cách ghi | Có thay đổi logging hoặc quy tắc giữa kỳ không? |

Tên trường như `case_id`, `event_id`, `occurred_at` hoặc `received_at` trong bài là ví dụ, không phải cấu trúc một hệ thống có sẵn.

Một event ghi “AmountChecked” tại 09:01 có thể biểu diễn thời điểm hoàn tất kiểm tra tiền. Nếu không có mốc bắt đầu, không được lấy 09:01 trừ thời điểm nhận rồi gọi toàn bộ khoảng đó là thời gian thao tác kiểm tra. Khoảng ấy có thể chứa cả chờ.

## 4. Chọn Case ID đúng với câu hỏi

### 4.1. Phiếu và lượt gửi

Một phiếu có thể được gửi thiếu chứng từ rồi bổ sung. Nếu phân tích từng lượt kiểm tra, có thể dùng cặp mã phiếu + mã lượt làm case. Nếu phân tích hành trình xuyên suốt phiếu, có thể dùng mã phiếu, nhưng phải giữ thuộc tính lượt để giải thích vòng quay lại.

Hai cách có thể đều hữu ích nhưng cho số case và biến thể khác nhau. Không chọn cách nào chỉ vì công cụ yêu cầu một cột khóa. Cần viết rõ lựa chọn và tránh so sánh chỉ số của hai đơn vị như thể cùng một mẫu số.

### 4.2. Một nghiệp vụ liên quan nhiều đối tượng

Đơn hàng, yêu cầu hoàn, lần thanh toán và thông điệp là những đối tượng khác nhau. Ép tất cả vào một mã đơn hàng có thể trộn các hành trình song song và tạo ra thứ tự giả giữa hai yêu cầu độc lập.

Ví dụ độc lập giả lập: đơn hàng 900.000 đồng có hai yêu cầu hoàn riêng, lần lượt 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng. Nếu câu hỏi là hành trình mỗi yêu cầu hoàn, mã yêu cầu hoàn là ứng viên case phù hợp, còn mã đơn hàng là thuộc tính liên kết.

Giả định hai yêu cầu duy nhất đã được thực hiện thành công và không có giao dịch khác:

- Có hai yêu cầu hoàn nghiệp vụ duy nhất, không phải ba.
- Tổng hoàn duy nhất là 500.000 đồng; giá trị còn lại là 400.000 đồng.
- Lần gửi lại của yêu cầu 200.000 đồng không được tạo một khoản hoàn mới.

Không xóa mọi event có cùng mã yêu cầu hoàn: một yêu cầu có thể hợp lệ có các event nhận, bắt đầu và hoàn tất. Cần phân biệt **trùng một event**, **gửi lại cùng yêu cầu** và **nhiều event vòng đời của một yêu cầu**. Chúng cần các khóa và cách xử lý khác nhau.

Khi quan hệ nhiều đối tượng là trọng tâm, BA có thể cần cách mô hình hóa dữ liệu giữ được các quan hệ ấy thay vì cố ép một case đơn giản. Chỉ triển khai cách phân tích phức tạp hơn khi câu hỏi và dữ liệu thực sự cần.

## 5. Kiểm tra độ phù hợp của log trước khi khai phá

### 5.1. Đủ sự kiện cho câu hỏi chưa?

Để kiểm tra thứ tự tiền → chứng từ → chọn cấp, cần bằng chứng của các mốc tương ứng. Một bảng chỉ có trạng thái cuối “Đã phân công” không đủ cho câu hỏi thứ tự.

Để đo chờ sau phân công, cần lúc phân công và lúc người nhận bắt đầu, liên kết cùng lần phân công. Nếu chỉ có lúc hoàn tất, chưa tách được chờ khỏi thời gian làm việc.

Nếu thiếu một event kiểm tra, có ít nhất hai khả năng: công việc không xảy ra hoặc công việc xảy ra nhưng không được ghi/không có trong dữ liệu trích xuất. Chưa phân biệt được thì phải giữ kết luận chưa xác minh, không tự coi là vi phạm hoặc tuân thủ.

### 5.2. Thứ tự có đáng tin không?

Cần phân biệt:

- Thời điểm hành động nghiệp vụ xảy ra ở nguồn.
- Thời điểm hệ thống nguồn lưu bản ghi.
- Thời điểm nền tảng phân tích nhận dữ liệu.

Sắp xếp theo thời điểm nhận có thể làm phản hồi đến muộn trông như xảy ra sau một hoạt động thực tế diễn ra muộn hơn. Đồng hồ lệch giữa hệ thống hoặc timestamp làm tròn cũng có thể tạo thứ tự không chắc chắn.

Nếu hai event cùng thời điểm và không có bằng chứng thứ tự, không tùy tiện đặt một thứ tự rồi coi là sự thật. Có thể cần thứ tự nguồn đáng tin cậy, quan hệ nhân quả hoặc ghi rõ giới hạn. Không sửa timestamp để ép log khớp mô hình mong muốn.

### 5.3. Trùng và bất nhất được xử lý thế nào?

Giữ dữ liệu nguồn và tạo tập phân tích có quy tắc xử lý được ghi lại. Nếu `event_id` chỉ duy nhất trong từng case, không dùng nó đơn độc để xóa event của case khác. Nếu cùng khóa mà nội dung khác, đó là bất nhất cần đối soát.

Không khử trùng chỉ vì cùng tên hoạt động và gần thời gian. Hai lần kiểm tra chứng từ có thể là công việc làm lại thật. Không khử trùng mọi event của một case vì điều đó xóa toàn bộ hành trình.

### 5.4. Các trường hợp đang mở có nhìn thấy không?

Một case được tiếp nhận trước kỳ có thể vẫn đang xử lý trong kỳ. Một case nhận gần cuối kỳ chưa có đủ thời gian hoàn tất. Nếu chỉ trích những case đã đóng, phân tích chờ có thể bỏ các trường hợp lâu nhất.

Cần ghi mốc chốt, cách chọn case theo kỳ, phần lịch sử trước kỳ được lấy hay thiếu và trạng thái còn mở. “Không thấy ReviewStarted” chỉ được coi là còn chưa bắt đầu khi phạm vi nguồn và bằng chứng hỗ trợ kết luận đó.

### 5.5. Khi nào nên bổ sung dữ liệu thay vì khai phá ngay?

Nếu không có mã nối đáng tin cậy, thiếu mốc quyết định hoặc không biết timestamp nghĩa gì, việc dựng mô hình có thể tạo độ chính xác bề ngoài. Khi ấy nên khảo sát, đối soát và cải thiện log trước. Có thể dùng mô hình thủ công cùng bằng chứng từng phần, nêu rõ giới hạn thay vì trình bày hình tự động như toàn bộ hiện trạng.

Không cần một ngưỡng “đủ 95% dữ liệu” áp dụng chung. Mức phù hợp phụ thuộc câu hỏi: thiếu event của một nhánh kiểm soát quan trọng có thể làm mất khả năng kết luận dù tổng số bản ghi còn lại rất lớn.

## 6. Ví dụ độc lập: sự kiện API giao hàng

Tình huống giả lập: sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc. Đối soát theo **mã vận đơn + mã sự kiện**.

| Lần nhận | Mã vận đơn | Mã sự kiện | Nội dung minh họa | Nhận xét |
|---|---|---|---|---|
| 1 | VD-01 | E-03 | Đã giao | Được nhận trước một số sự kiện trước đó |
| 2 | VD-01 | E-02 | Đang giao | Đến muộn |
| 3 | VD-01 | E-03 | Đã giao | Bản gửi lại |
| 4 | VD-02 | E-02 | Đang giao | Vận đơn khác |

Cặp VD-01/E-03 nhận hai lần không tự thành hai sự kiện nghiệp vụ duy nhất. VD-02/E-02 không trùng VD-01/E-02 vì khác vận đơn. Nếu cùng cặp khóa nhưng khác payload, giữ dấu bất nhất để đối soát.

Không dùng thứ tự số E-02/E-03 làm thứ tự thời gian nếu mã chỉ là định danh. Không lấy lần nhận cuối làm trạng thái mới nhất. Muốn xác định hành trình cần ngữ nghĩa sự kiện, thông tin thứ tự đáng tin cậy và quy tắc chuyển trạng thái đã xác nhận.

Nếu thiếu một mốc “Đang giao” nhưng đã thấy “Đã giao”, log không tự chứng minh bên giao hàng bỏ qua công việc. Có thể bản tin bị thất lạc hoặc phạm vi trích xuất chưa đủ. Cần đối soát với nguồn theo khả năng thực tế; không tự giả định luôn có API truy vấn hay chức năng gửi lại.

Ví dụ này cho thấy tại sao phát hiện một cạnh trực tiếp “Tiếp nhận → Đã giao” chưa đủ kết luận quy trình thực tế không có các chặng ở giữa.

## 7. Chuẩn bị một tập dữ liệu phân tích có thể truy vết

Một quy trình chuẩn bị dữ liệu có thể gồm:

1. **Chốt câu hỏi và định nghĩa case.** Ghi rõ phạm vi, mốc chốt và quy tắc áp dụng.
2. **Hiểu nguồn.** Xác định event nào được ghi, timestamp nào được dùng và phần chưa có.
3. **Đối soát số lượng.** So số case/event nguồn với tập trích theo cùng điều kiện, ghi lý do chênh lệch.
4. **Chuẩn hóa có căn cứ.** Ánh xạ tên activity, đơn vị thời gian và thuộc tính mà không xóa khác biệt nghiệp vụ cần phân tích.
5. **Xử lý trùng/bất nhất.** Dùng khóa đúng phạm vi, giữ dấu xử lý và các trường hợp chưa giải quyết.
6. **Đánh dấu chất lượng.** Ghi thiếu event, thứ tự chưa chắc chắn, case mở hoặc thuộc tính chưa xác minh.
7. **Tạo tập dùng cho từng câu hỏi.** Có thể câu hỏi chờ dùng được một nhóm, câu hỏi tuân thủ cần nhóm khác; phải công bố điều kiện chọn.
8. **Kiểm tra bằng vài case.** Đọc dấu vết với người hiểu nghiệp vụ để xác nhận ánh xạ và ý nghĩa trước khi tổng hợp.

Không xóa các đường đi hiếm chỉ vì làm hình rối. Một nhánh vi phạm quan trọng có thể ít xuất hiện. Nếu dùng bộ lọc khi trình bày, ghi rõ điều kiện lọc và giữ khả năng truy ngược dữ liệu.

## 8. Nhật ký thực hành về kiểm tra và phân luồng phiếu

### 8.1. Quy tắc và giả định

Quy tắc giả lập:

1. Số tiền phải được kiểm tra trước và phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo chờ và tỷ lệ sai cấp.

Chưa có SLA, danh mục chứng từ, quyền duyệt thay hoặc quy tắc quyết định duyệt cuối cùng.

Giả định dữ liệu của bài thực hành:

- Case là cặp mã phiếu + mã lượt gửi. Có năm phiếu, sáu lượt; F04 có hai lượt.
- Phạm vi phân tích từ nhận lượt đến dừng trước đi tiếp, trả bổ sung hoặc người nhận bắt đầu xử lý. Không mô hình hóa quyết định duyệt cuối cùng.
- Các activity `AmountChecked` và `DocsChecked` là mốc hoàn tất kiểm tra, không có mốc bắt đầu riêng.
- Thời điểm trong cùng ngày, cùng múi giờ và thứ tự nêu trong log đáng tin cậy.
- Các event trong phạm vi đã được xác nhận đầy đủ tới mốc chốt 10:30. Riêng F05/S1 được xác nhận còn chưa bắt đầu lúc chốt.
- Mỗi case có tối đa một lần phân công trong phần log này. Không suy ra thông tin về các lần sau ngoài phạm vi.

### 8.2. Thuộc tính theo lượt

Số tiền có đơn vị đồng. Trạng thái chứng từ trong bảng là kết quả tại lần kiểm tra tương ứng, không phải lấy trạng thái cuối rồi gán ngược cho mọi thời điểm.

| Case | Số tiền | Kết quả chứng từ trong lượt |
|---|---:|---|
| F01/S1 | 19.000.000 | Đủ |
| F02/S1 | 20.000.000 | Đủ |
| F03/S1 | 0 | Không kiểm tra vì tiền không hợp lệ |
| F04/S1 | 25.000.000 | Thiếu |
| F04/S2 | 25.000.000 | Đủ sau bổ sung |
| F05/S1 | 18.000.000 | Đủ |

### 8.3. Event log sau chuẩn hóa

Định danh event dưới đây duy nhất trong tập dữ liệu giả lập. `Head` nghĩa là trưởng bộ phận; `Director` nghĩa là giám đốc.

| Case | Event ID | Activity | Thời điểm xảy ra | Kết quả/thuộc tính |
|---|---|---|---|---|
| F01/S1 | L01 | Received | 09:00 | Nhận lượt |
| F01/S1 | L02 | AmountChecked | 09:01 | Hợp lệ |
| F01/S1 | L03 | DocsChecked | 09:02 | Đủ |
| F01/S1 | L04 | Assigned | 09:03 | Head |
| F01/S1 | L05 | ReviewStarted | 09:13 | Head |
| F02/S1 | L06 | Received | 09:05 | Nhận lượt |
| F02/S1 | L07 | AmountChecked | 09:06 | Hợp lệ |
| F02/S1 | L08 | DocsChecked | 09:07 | Đủ |
| F02/S1 | L09 | Assigned | 09:08 | Head |
| F02/S1 | L10 | ReviewStarted | 09:28 | Head |
| F03/S1 | L11 | Received | 09:10 | Nhận lượt |
| F03/S1 | L12 | AmountChecked | 09:11 | Không hợp lệ; dừng trước đi tiếp |
| F04/S1 | L13 | Received | 09:15 | Nhận lượt |
| F04/S1 | L14 | AmountChecked | 09:16 | Hợp lệ |
| F04/S1 | L15 | DocsChecked | 09:17 | Thiếu |
| F04/S1 | L16 | SupplementRequested | 09:18 | Trả bổ sung; chưa chọn cấp |
| F04/S2 | L17 | Received | 09:35 | Nhận lượt bổ sung |
| F04/S2 | L18 | AmountChecked | 09:36 | Hợp lệ |
| F04/S2 | L19 | DocsChecked | 09:37 | Đủ |
| F04/S2 | L20 | Assigned | 09:38 | Director |
| F04/S2 | L21 | ReviewStarted | 09:58 | Director |
| F05/S1 | L22 | Received | 09:45 | Nhận lượt |
| F05/S1 | L23 | AmountChecked | 09:46 | Hợp lệ |
| F05/S1 | L24 | DocsChecked | 09:47 | Đủ |
| F05/S1 | L25 | Assigned | 09:48 | Head; còn chưa bắt đầu tại 10:30 |

Không tạo một event `ReviewStarted` lúc 10:30 cho F05/S1. Đó chỉ là mốc chốt báo cáo, không phải sự kiện bắt đầu thật.

## 9. Đọc biến thể và đối chiếu quy tắc

Nếu bỏ thuộc tính và chỉ nhìn tên activity, có thể thấy các dấu vết:

| Dấu vết activity | Case tương ứng | Ý nghĩa trong phạm vi |
|---|---|---|
| Received → AmountChecked → DocsChecked → Assigned → ReviewStarted | F01/S1, F02/S1, F04/S2 | Cùng thứ tự activity nhưng không chắc cùng chất lượng quyết định |
| Received → AmountChecked | F03/S1 | Dừng do tiền không hợp lệ theo bằng chứng đã xác nhận |
| Received → AmountChecked → DocsChecked → SupplementRequested | F04/S1 | Thiếu chứng từ, trả trước chọn cấp |
| Received → AmountChecked → DocsChecked → Assigned | F05/S1 | Case còn mở ở phần chờ trước ReviewStarted |

F02/S1 có cùng chuỗi activity với F01/S1 nhưng sai cấp: đúng 20 triệu, hợp lệ và đủ chứng từ phải tới giám đốc. Chỉ kiểm tra thứ tự activity sẽ bỏ sót lỗi dữ liệu/điều kiện này. Cần liên kết thuộc tính với quyết định tại thời điểm áp dụng.

F05/S1 chưa có activity cuối không có nghĩa chắc chắn bỏ bước. Với mốc chốt và xác nhận đã cho, đây là trường hợp còn chờ. Nếu nguồn không đầy đủ, phải cân nhắc khả năng thiếu log trước khi kết luận.

Nếu dùng mã phiếu thay cho mã lượt, F04 có hành trình qua trả bổ sung rồi nhận lại. Điều đó có thể là một vòng quay lại có ý nghĩa ở cấp phiếu, nhưng không được trình bày như cùng một định nghĩa case với bảng biến thể theo lượt mà không nói rõ thay đổi.

Mô hình khám phá từ log là mô hình của hành vi được ghi nhận trong phạm vi đó. Khi chuyển thành BPMN để trao đổi, cần xác nhận phần tử, trách nhiệm, điều kiện và phần chưa quan sát; không mặc định mọi cạnh trực tiếp trên hình khai phá đều là một sequence flow nghiệp vụ đã được xác nhận.

## 10. Tính chỉ số với mẫu số và trường hợp mở rõ ràng

### 10.1. Tỷ lệ sai cấp lần đầu

Định nghĩa dùng trong bài:

> Số lượt hợp lệ, đủ chứng từ được phân công lần đầu sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

Mẫu số gồm F01/S1, F02/S1, F04/S2, F05/S1: bốn lượt. F02/S1 sai cấp, nên tỷ lệ là 1/4 = 25%.

F03/S1 không có tiền hợp lệ; F04/S1 thiếu chứng từ và chưa chọn cấp. Không đưa chúng vào mẫu số này. Chúng vẫn có giá trị khi phân tích kiểm soát đầu vào, bổ sung và tải làm lại.

### 10.2. Chờ sau phân công

Với cùng lần phân công:

> Chờ = thời điểm ReviewStarted − thời điểm Assigned.

- F01/S1: 09:13 − 09:03 = 10 phút.
- F02/S1: 09:28 − 09:08 = 20 phút ở người nhận lần đầu, dù phân công sai.
- F04/S2: 09:58 − 09:38 = 20 phút.

Trung bình ba lần đã bắt đầu là (10 + 20 + 20)/3 = 50/3, xấp xỉ 16,67 phút. Đây không phải trung bình của mọi lượt nhận và không phải chờ tới khi đúng cấp bắt đầu cho mọi trường hợp.

F05/S1 còn chờ tại 10:30, có tuổi chờ mở 42 phút từ 09:48. Báo riêng; không đưa 0 hoặc 42 vào trung bình chờ đã hoàn tất.

Không tính được thời gian phục vụ của tác vụ duyệt từ dữ liệu chỉ có `ReviewStarted`. Cũng không tính được thời gian thao tác kiểm tra tiền chỉ từ `Received` và `AmountChecked` vì khoảng đó có thể gồm chờ.

## 11. Bài thực hành

### Đề bài

Sử dụng bộ dữ liệu tại phần 8, giữ nguyên định nghĩa case và mốc chốt. Trả lời:

1. Có bao nhiêu mã phiếu, bao nhiêu lượt và bao nhiêu event duy nhất trong bảng?
2. Nếu chỉ nhóm theo mã phiếu, F04 thay đổi dấu vết thế nào? Vì sao không được so trực tiếp số biến thể với cách nhóm theo lượt mà không giải thích?
3. Phát hiện sai cấp nào không thể tìm chỉ bằng chuỗi tên activity?
4. Vì sao F03/S1 và F05/S1 đều có dấu vết ngắn nhưng không được gán cùng một kết luận?
5. Tính tỷ lệ sai cấp và các chỉ số chờ theo phần 10.
6. Giả sử dữ liệu nhận thô có thêm một bản sao nguyên vẹn của event L09 với cùng khóa nguồn và nội dung. Số bản ghi thô, số event duy nhất và số lượt nghiệp vụ thay đổi thế nào?
7. Giả sử L08 được hệ thống phân tích nhận lúc 09:30, sau L10, nhưng thời điểm xảy ra 09:07 đã được xác nhận đáng tin cậy. Vì sao không sắp dấu vết bằng thời điểm nhận rồi kết luận kiểm tra chứng từ xảy ra sau phân công?
8. Nếu L08 hoàn toàn vắng khỏi bản trích, cần kiểm tra gì trước khi kết luận F02/S1 bỏ kiểm tra chứng từ?
9. Trong ví dụ hoàn tiền, vì sao không khử trùng toàn bộ event theo mã yêu cầu hoàn?
10. Trong ví dụ giao hàng, nêu khóa đối soát, cách xử lý cùng khóa khác nội dung và giới hạn kết luận khi nghi thiếu sự kiện.

### Gợi ý tự đối chiếu

**Đơn vị đếm.** Có năm mã phiếu F01–F05, sáu lượt và 25 event duy nhất. F04/S1 và F04/S2 là hai case theo lựa chọn bài tập, có liên kết cùng phiếu. Nếu gộp thành F04, có đoạn trả bổ sung rồi nhận lại; đó là góc nhìn khác của hành trình, không phải dữ liệu tự mâu thuẫn.

**Đối chiếu điều kiện.** F02/S1 sai cấp tại mốc 20 triệu. Thứ tự activity của nó giống các lượt phân luồng khác nên cần kiểm tra thuộc tính và quy tắc. F03/S1 dừng do kiểm tra tiền không đạt theo bằng chứng; F05/S1 đã phân công và còn chờ. Dấu vết ngắn không có một ý nghĩa duy nhất.

**Chỉ số.** Sai cấp lần đầu là 1/4 = 25%. Chờ đã hoàn tất là 10, 20, 20 phút; trung bình khoảng 16,67 phút. Tuổi chờ mở của F05/S1 là 42 phút. Không dùng mốc chốt làm `ReviewStarted`, không đưa các lượt không đủ điều kiện vào mẫu số sai cấp.

**Trùng L09.** Có thêm một bản sao thì số bản ghi nhận thô tăng từ 25 lên 26, nhưng vẫn 25 event duy nhất và sáu lượt theo giả định cùng khóa/nội dung. Cần giữ dấu đối soát và quy tắc khử trùng; không chỉ xóa theo tên activity. Nếu cùng khóa khác nội dung, phải đánh dấu bất nhất.

**Đến muộn và thiếu.** Với giả định thời điểm xảy ra đáng tin cậy, L08 thuộc 09:07 dù nhận lúc 09:30. Thời điểm nhận phản ánh luồng dữ liệu, không tự thay thế thứ tự nghiệp vụ. Nếu L08 vắng, cần kiểm tra nguồn, điều kiện trích, cơ chế logging, định danh và khả năng thất lạc trước khi kết luận hoạt động không xảy ra. Không tự chèn một event giả để làm dấu vết hợp lệ.

**Hoàn tiền.** Một yêu cầu có nhiều event vòng đời hợp lệ. Xóa mọi event cùng mã yêu cầu làm mất hành trình. Cần khóa event để nhận diện bản ghi trùng và khóa yêu cầu để kiểm soát tác động nghiệp vụ lặp. Hai yêu cầu duy nhất 300.000 và 200.000 đồng tạo tổng hoàn 500.000 theo giả định đã nêu; lần gửi lại thứ hai không tạo khoản thứ ba.

**Giao hàng.** Đối soát theo mã vận đơn + mã sự kiện. Khác vận đơn không gộp dù cùng mã sự kiện; cùng cặp khóa khác nội dung cần đối soát. Thiếu một bản tin chưa chứng minh bên vận hành bỏ qua bước; trạng thái hiện tại cũng không được suy ra chỉ từ thứ tự nhận hoặc số trong mã.

## 12. Trình bày kết quả để tránh chính xác bề ngoài

Một báo cáo process mining nên nêu đủ:

- Câu hỏi, phạm vi, kỳ quan sát và mốc chốt.
- Định nghĩa case, activity, timestamp và các thuộc tính chính.
- Nguồn dữ liệu, chất lượng, phần thiếu và quy tắc biến đổi.
- Biến thể hoặc sai lệch quan trọng, kèm đường truy ngược về case.
- Chỉ số có số đếm, mẫu số và cách xử lý trường hợp mở.
- Phân biệt quan sát, diễn giải, giả thuyết nguyên nhân và đề xuất.
- Cách xác nhận với người thực hiện và dữ liệu cần bổ sung.

Nếu công cụ cung cấp chỉ số mức phù hợp giữa log và mô hình, cần hiểu cách tính và giới hạn của công cụ đó. Điểm phù hợp cao không thay thế kiểm tra quy tắc dữ liệu; một mô hình cho phép rất nhiều đường đi có thể khớp log nhưng ít giúp làm rõ hành vi cần kiểm soát.

Ví dụ kết luận phù hợp với bài tập:

> Trong sáu lượt giả lập có đủ bằng chứng cho phạm vi đã nêu, bốn lượt hợp lệ, đủ chứng từ có phân công đầu tiên; một lượt sai cấp tại mốc 20 triệu. Ba lần phân công đã bắt đầu có chờ trung bình khoảng 16,67 phút; một lần còn chờ 42 phút tại mốc chốt. Cần kiểm chứng cơ chế phân cấp gây sai ở F02/S1, chưa thể suy ra nguyên nhân chỉ từ log và chưa có dữ liệu thời gian phục vụ duyệt.

Process mining hữu ích khi nhật ký đủ phù hợp để trả lời câu hỏi cụ thể và mọi phép biến đổi đều có thể truy vết. Kết hợp log với khảo sát, mô hình BPMN, quy tắc quyết định và xác nhận của người thực hiện giúp BA phân biệt điều đã được ghi nhận với điều thực sự có thể kết luận.