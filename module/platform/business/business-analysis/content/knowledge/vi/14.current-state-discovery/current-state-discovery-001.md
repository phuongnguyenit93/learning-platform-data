# Xác định điểm bắt đầu, kết thúc và ranh giới quy trình hiện tại

“Quy trình phiếu chi” có thể được hiểu là từ lúc nhân viên chuẩn bị hồ sơ, từ lúc họ bấm gửi, hoặc từ lúc bộ phận tiếp nhận kiểm tra. Điểm kết thúc cũng có thể là giao việc, có quyết định duyệt, chuyển tiền hay hạch toán xong. Nếu các bên đang nói về những đoạn khác nhau, sơ đồ và số liệu có thể không so sánh được dù dùng cùng tên quy trình.

BA cần xác định **đối tượng được theo dõi, sự kiện bắt đầu, kết quả kết thúc và phần giao tiếp qua ranh giới**, dựa trên mục đích khảo sát và bằng chứng. Trong module BUSINESS_ANALYSIS, đây là nền tảng cho BPMN hiện trạng, phân tích chênh lệch, quy tắc DMN, đặc tả, SQL đối soát và đo giá trị sau thay đổi.

Sau bài học, bạn có thể:

- Viết điểm bắt đầu/kết thúc có đối tượng, sự kiện và nguồn xác nhận.
- Phân biệt kết thúc một lần tương tác, một lượt xử lý và toàn bộ hồ sơ.
- Khoanh ranh giới quy trình, hệ thống, tổ chức và kỳ quan sát mà không gộp chúng.
- Giữ các nhánh trả lại, làm lại và hồ sơ đang mở trong bức tranh hiện trạng.
- Tách cách làm thực tế khỏi quy tắc phải theo, không sửa hiện trạng thành quy trình mong muốn.

## 1. Bắt đầu từ mục tiêu khảo sát

Trước khi vẽ luồng, hỏi người sử dụng kết quả cần quyết định gì:

- Chậm ở khâu chuẩn bị hồ sơ hay sau khi đã gửi?
- Điều kiện trước chuyển duyệt có được áp dụng đúng không?
- Ai đang giao công việc và cấp/người nhận có đúng không?
- Hành trình của người đề nghị kéo dài ở đâu?
- Có đủ dấu vết để đo thời gian hoặc kiểm chứng việc giao không?

Những câu hỏi này dẫn tới các ranh giới khác nhau. Nếu chỉ khảo sát giao cấp lần đầu, chưa thể kết luận về thanh toán. Nếu muốn hiểu toàn hành trình người đề nghị, chỉ nhìn từ lúc phiếu đã đủ chứng từ sẽ bỏ phần chuẩn bị và bổ sung.

Một ranh giới không cần rộng nhất để có ích. Nó cần đủ cho câu hỏi và phải chỉ ra phần chưa bao phủ. Khi phát hiện tác động hoặc phụ thuộc ngoài ranh giới, ghi câu hỏi và đánh giá có cần điều chỉnh theo thẩm quyền.

## 2. Phân biệt bốn loại ranh giới

| Ranh giới | Câu hỏi | Ví dụ |
|---|---|---|
| Quy trình được khảo sát | Đoạn công việc nào cần hiểu? | Từ gửi phiếu lần đầu đến kết quả kiểm tra hoặc giao cấp lần đầu |
| Tổ chức/vai trò | Ai tham gia, phần nào nằm ngoài trách nhiệm đơn vị? | Người đề nghị, tiếp nhận, người duyệt, chủ dữ liệu |
| Hệ thống/giao tiếp | Dữ liệu và công việc đi qua công cụ nào? | Biểu mẫu, nguồn chứng từ, ứng dụng giao việc |
| Kỳ quan sát | Bằng chứng được xem đến thời điểm nào? | Tập hồ sơ và sự kiện đến 10:30 trong ngày giả lập |

Kết thúc kỳ quan sát không tự là kết thúc quy trình. Một phiếu còn chờ lúc 10:30 vẫn đang mở, không phải “hoàn tất lúc 10:30”. Một chức năng kết thúc bằng gửi bản tin cũng chưa chứng minh hệ thống ngoài đã hoàn tất nghiệp vụ.

Quy trình có thể đi qua nhiều hệ thống và phòng ban. Đừng dừng sơ đồ ở ranh giới ứng dụng chỉ vì ngoài đó khó lấy dữ liệu, nếu chính câu hỏi đang cần hiểu phần tiếp theo. Có thể ghi phần chưa có bằng chứng và phụ thuộc thay vì tự đoán.

## 3. Xác định đơn vị hồ sơ và sự kiện bắt đầu

### 3.1. Một hồ sơ có thể có nhiều lần tương tác

Cần phân biệt:

- **Hồ sơ/phiếu:** đối tượng nghiệp vụ được theo dõi xuyên hành trình.
- **Lần gửi:** sự kiện người hoặc hệ thống gửi dữ kiện.
- **Lượt xử lý:** một phần công việc được giao và thực hiện.
- **Sự kiện:** dấu mốc như tiếp nhận, kiểm tra, trả lại hoặc bắt đầu.

Một phiếu trả lại rồi bổ sung có thể vẫn cùng một hồ sơ với nhiều lần gửi. Điều đó phải được xác nhận theo nguồn. Nếu mỗi lần gửi tạo mã mới, cần quan hệ nối với hồ sơ gốc; không tự đếm thành nhiều nhu cầu độc lập.

Định danh quyết định khả năng tái lập luồng và chỉ số. Thiếu mã liên hệ có thể làm phần làm lại biến mất hoặc bị đếm như phiếu mới.

### 3.2. Viết điểm bắt đầu bằng sự kiện quan sát được

| Cách ghi mơ hồ | Hướng làm rõ |
|---|---|
| Khi có nhu cầu chi | Ai nhận biết nhu cầu; bằng chứng nào, có nằm trong mục tiêu khảo sát không? |
| Khi tạo phiếu | Tạo nháp hay đã gửi, nguồn nào ghi sự kiện? |
| Khi bộ phận tiếp nhận có hồ sơ | Được nhận qua kênh nào, khi nào, có khác thời điểm gửi không? |
| Khi hệ thống chạy | Do yêu cầu, lịch hay sự kiện nào; đối tượng nào được chọn? |

Một phát biểu dùng được có thể là:

> Quy trình trong phạm vi khảo sát bắt đầu khi nguồn tiếp nhận ghi nhận lần gửi đầu của một phiếu với mã hồ sơ liên hệ được, chưa bao gồm thời gian chuẩn bị bản nháp trước đó.

Đây là lựa chọn phạm vi phải được thống nhất, không phải chân lý về mọi quy trình phiếu chi. Nếu nhu cầu là đo hành trình từ lúc nhân viên chuẩn bị, cần nguồn và điểm bắt đầu khác.

### 3.3. Không đặt đầu vào đã hợp lệ làm điều kiện bắt đầu sai

Nếu mục tiêu là khảo sát việc kiểm tra đầu vào, không chỉ lấy phiếu đủ điều kiện làm điểm bắt đầu. Cách đó loại mất số tiền sai và thiếu chứng từ ngay từ định nghĩa, khiến nhóm không còn nhìn được nhánh trả lại.

Có thể phân tích riêng tập phiếu đủ điều kiện để đo một chỉ số, nhưng phải nói rõ đó là tập con của quy trình. Không dùng phạm vi chỉ số thay cho ranh giới khám phá hiện trạng.

## 4. Xác định các kết quả kết thúc

### 4.1. Một quy trình có thể có nhiều điểm kết thúc

Tùy mục tiêu, kết thúc có thể là hồ sơ không tiếp tục do đầu vào không hợp lệ, đã giao công việc lần đầu, đã có quyết định hoặc đã thanh toán. Cần nêu kết quả của từng nhánh và nguồn xác nhận.

| Cách ghi | Câu hỏi cần trả lời |
|---|---|
| Xong | Xong tiếp nhận, giao, duyệt hay thanh toán? |
| Thành công | Đối tượng ở trạng thái nào; bằng chứng nào? |
| Trả lại | Kết thúc lần tiếp nhận hay tạm chờ bổ sung của cùng hồ sơ? |
| Đã gửi | Bên nhận đã tiếp nhận/được giao hay chỉ nguồn đã truyền? |
| Đã lưu | Dữ liệu được lưu có phải kết quả nghiệp vụ cuối không? |

Không coi thông báo trên giao diện là bằng chứng duy nhất nếu cần xác nhận hành động phía sau. “Cần bổ sung” chưa chứng minh chưa chọn cấp; “đã giao” cần nghĩa và nguồn giao được xác nhận.

### 4.2. Chọn mức kết thúc theo đơn vị phân tích

- Với **một lần tiếp nhận**, trả lại có thể là kết thúc lần đó.
- Với **một hồ sơ đến giao lần đầu**, trả lại và bổ sung có thể là vòng lặp trung gian.
- Với **toàn bộ đề nghị chi**, giao việc chưa là kết thúc duyệt hoặc thanh toán.

Các mức đều có thể hữu ích. Phải chọn và đặt tên, tránh một bảng thời gian trộn kết thúc của lần tương tác với kết thúc toàn hồ sơ.

### 4.3. Hồ sơ đang mở phải có trạng thái quan sát

Nếu chưa tới điểm kết thúc tại mốc chốt, ghi đang ở bước nào theo bằng chứng, tuổi chờ hoặc dữ kiện còn thiếu. Không điền thời gian hoàn tất bằng 0; không gán mốc chốt làm kết thúc nghiệp vụ.

Thiếu bản ghi kết thúc có thể do chưa xảy ra hoặc nguồn chưa ghi/đã thiếu. Cần phân biệt bằng trạng thái và nguồn. Chưa biết không tự bằng đang chờ, cũng không tự bằng đã hoàn tất.

## 5. Khảo sát hiện trạng bằng nhiều nguồn

Có thể kết hợp:

| Nguồn/kỹ thuật | Điều giúp xác định | Giới hạn |
|---|---|---|
| Phỏng vấn theo hồ sơ | Vai trò, bàn giao, cách hiểu điểm đầu/cuối | Lời nhớ lại cần đối chiếu |
| Quan sát | Thao tác, chuyển công cụ, công việc không ghi trong hướng dẫn | Một thời điểm có thể không gặp mọi nhánh |
| Biểu mẫu/hướng dẫn | Dữ liệu và bước được hướng dẫn | Chưa chứng minh thực tế đã làm đúng |
| Nhật ký/sự kiện | Mốc, mã và kết quả được ghi nhận | Cần ý nghĩa nguồn, tính đầy đủ và thời gian |
| Dữ liệu từ bước ngoài ranh giới | Bằng chứng nhận đầu ra hoặc điểm bàn giao | Có thể cần đầu mối/giao tiếp để liên hệ đúng |

Đừng chỉ lấy một hồ sơ thuận lợi. Nên có số tiền không hợp lệ, thiếu chứng từ, gửi lại, giao sai hoặc còn chờ nếu chúng liên quan câu hỏi. Cách chọn mẫu và giới hạn phải được nêu; vài trường hợp chưa đủ xác định tỷ lệ toàn tổ chức.

### Bản ghi ranh giới tối thiểu

| Thành phần | Nội dung cần giữ |
|---|---|
| Tên và mục tiêu | Đang tìm hiểu phần việc nào, để quyết định gì? |
| Đơn vị | Phiếu, lần gửi hay lượt xử lý? |
| Bắt đầu | Sự kiện, điều kiện, mã và nguồn |
| Kết thúc theo nhánh | Kết quả, mốc xác nhận và phạm vi trách nhiệm |
| Bên tham gia | Vai trò, đầu vào/đầu ra và đầu mối cần xác nhận |
| Phần giao tiếp | Dữ kiện/kết quả cần nhận hoặc cung cấp qua ranh giới |
| Ngoài phần khảo sát hiện tại | Ranh giới cùng lý do, không tự phủ nhận giá trị của phần khác |
| Kỳ và nguồn | Phạm vi dữ liệu, thời điểm chốt, phiên bản |
| Câu hỏi mở | Phần thiếu, tác động và người cần trả lời |

## 6. Tách quy tắc phải theo khỏi cách đang làm

### Dữ kiện bắt buộc của bài

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ phải trả lại, chưa chọn cấp. Không làm tròn ngầm số không nguyên để cho đi tiếp.

Bài chưa cung cấp danh mục chứng từ, vai trò kiểm tra, nguồn người giữ chức danh, ủy quyền hoặc đầy đủ hành vi sửa/gửi lại. Các chi tiết mới trong thực hành là bằng chứng giả lập của một cách đang vận hành, không tự tạo quy tắc phổ quát.

### Hiện trạng có thể chứa vi phạm

Nếu nhật ký xác nhận đã giao phiếu khi thiếu chứng từ, phải thể hiện hoặc chú thích hành vi thực tế đó trong mô hình hiện trạng, rồi đối chiếu là trái quy tắc. Không xóa nhánh sai để sơ đồ giống quy trình mong muốn; cũng không hợp thức hóa nó thành ngoại lệ.

Một khung đối chiếu có thể gồm:

| Nội dung | Hiện trạng có bằng chứng | Quy tắc cần giữ | Phát hiện |
|---|---|---|---|
| Phiếu thiếu chứng từ | Có trường hợp vẫn giao cấp | Trả lại trước chọn cấp | Vi phạm cần kiểm tra phạm vi/nguyên nhân |
| Điểm kết thúc | Nhật ký xác nhận đã giao lần đầu | Giao không đồng nghĩa đã duyệt | Không gọi toàn đề nghị chi đã hoàn tất |
| Vòng bổ sung | Một hồ sơ có nhiều lần gửi cùng mã | Bài chưa cho toàn bộ quy tắc gửi lại | Giữ dữ kiện trường hợp và câu hỏi làm rõ |

Trạng thái của mô hình cần rõ: hiện trạng từ nguồn nào, phần nào mới là lời kể, phần nào còn giả thuyết. BPMN có thể diễn đạt trách nhiệm và nhánh, còn bảng dữ kiện giữ chi tiết mà hình tổng quan không thể hiện hết.

## 7. Thực hành: xác định ranh giới từ hồ sơ và nhật ký

### Đề bài và quy ước

Dữ liệu dưới đây **giả lập riêng cho bài**. Mục tiêu là hiểu từ **lần gửi đầu của phiếu** đến **thông báo tiền không hợp lệ kết thúc lần tiếp nhận đó hoặc sự kiện giao cấp lần đầu**, đồng thời giữ vòng bổ sung liên quan để phát hiện điểm bàn giao.

Trong phạm vi thực hành:

- Phiếu có mã ổn định; lần gửi lại P02 sau bổ sung vẫn cùng hồ sơ.
- Với hồ sơ đang bổ sung, lần trả lại kết thúc tương tác đó nhưng **chưa kết thúc hành trình đến giao lần đầu** nếu còn được theo dõi.
- Một thông báo tiền không hợp lệ được coi là điểm cuối của lượt tiếp nhận trong mô hình bài. Nếu sau đó có sửa/gửi lại, cần quan hệ và quy tắc bổ sung; mẫu chưa có trường hợp đó.
- Kỳ quan sát đến **10:30 cùng ngày**, các mốc cùng múi giờ. Nguồn đã xác nhận những sự kiện liệt kê; “chưa có sự kiện” ở các ca được nói rõ là còn mở, không phải chỉ do thiếu trích xuất.
- Phần người duyệt bắt đầu được cung cấp để tính chỉ số liên quan; quyết định duyệt, thanh toán và hạch toán chưa nằm trong phạm vi khảo sát này.

| Phiếu | Tiền, đồng | Dòng thời gian đã ghi nhận |
|---|---:|---|
| P01 | 19.000.000 | Tạo nháp 08:50; gửi 09:00; tiền hợp lệ 09:02; đủ chứng từ 09:04; giao trưởng bộ phận 09:05; bắt đầu lượt đó 09:20 |
| P02 | 20.000.000 | Gửi đầu 09:10; tiền hợp lệ 09:11; thiếu chứng từ 09:12; trả lại 09:13; gửi lại sau bổ sung 10:00; đủ chứng từ 10:02; giao giám đốc 10:05; bắt đầu 10:25 |
| P03 | 25.000.000 | Gửi 09:15; tiền hợp lệ 09:16; thiếu chứng từ 09:17; vẫn giao giám đốc 09:18. Nguồn xác nhận chưa có bổ sung trước lần giao |
| P04 | 0 | Gửi 09:25; kiểm tra không hợp lệ 09:26; thông báo tiền sai 09:27; chưa chọn/giao cấp |
| P05 | 18.000.000 | Gửi 10:00; tiền hợp lệ 10:01; đủ chứng từ 10:02; đến 10:30 xác nhận vẫn chưa giao |
| P06 | 10.000.000 | Tạo nháp 10:10; đến 10:30 chưa gửi |

Bảng không cung cấp lời giải nguyên nhân P03 hoặc lý do P05 chưa giao. Không tự suy ra thiếu nhân lực, công cụ lỗi hay một ngoại lệ được phép.

### Nhiệm vụ

1. Viết phát biểu ranh giới: mục tiêu, đơn vị, sự kiện đầu, các điểm cuối và phần giao tiếp cần xem.
2. Chọn những phiếu đã bắt đầu trong phạm vi; phân loại đã tới điểm cuối, còn mở hoặc chưa vào quy trình.
3. Với P02, phân biệt thời gian của lần tiếp nhận đầu, khoảng bổ sung và toàn hành trình đến giao; không gọi tất cả là cùng một chỉ số chờ.
4. Mô tả nhánh thực tế của P03 và đối chiếu quy tắc. Giải thích vì sao không sửa sơ đồ hiện trạng thành trả lại như thể việc đó đã xảy ra.
5. Tính các khoảng từ gửi đầu đến giao của P01/P02 và tuổi hành trình đang mở của P05 tại 10:30.
6. Tính chờ lượt giao đầu và tỷ lệ sai cấp cho **phiếu hợp lệ, đủ chứng từ đã giao** có đủ dữ kiện; báo riêng vi phạm P03.
7. Nêu câu hỏi và nguồn cần bổ sung trước khi mở khảo sát đến quyết định duyệt/thanh toán hoặc đánh giá cả tổ chức.

## 8. Tự đối chiếu: đầu, cuối và hồ sơ đang mở

Một phát biểu phù hợp:

> Phạm vi theo dõi các phiếu từ khi nguồn tiếp nhận ghi nhận lần gửi đầu, gồm kiểm tra và vòng trả lại/bổ sung trong mẫu, đến thông báo tiền không hợp lệ của lượt hoặc giao cấp lần đầu. Việc bắt đầu xử lý sau giao chỉ được liên hệ làm nguồn đo chờ; quyết định duyệt và thanh toán chưa được khảo sát. Kỳ chốt 10:30, dùng mã phiếu để nối các lần gửi và sự kiện.

Phát biểu này giữ khác biệt giữa điểm cuối lượt tiếp nhận không hợp lệ và điểm cuối hành trình đến giao. Nếu mục tiêu nhiệm vụ thật đòi hỏi toàn bộ sửa/gửi lại sau báo tiền sai, cần điều chỉnh ranh giới và lấy thêm nguồn, không tự nói mẫu đã bao phủ.

| Phiếu | Trạng thái trong phạm vi khảo sát | Điểm cần giữ |
|---|---|---|
| P01 | Đã bắt đầu 09:00, tới giao lần đầu 09:05 | Bản nháp 08:50 nằm trước điểm đầu đã chọn |
| P02 | Đã bắt đầu 09:10, trả lại là bước trung gian, giao lần đầu 10:05 | Hai lần gửi vẫn một hồ sơ trong giả định bài |
| P03 | Đã bắt đầu 09:15, nguồn ghi giao lần đầu 09:18 | Điểm giao thực tế đạt ranh giới quan sát nhưng hành vi không đúng điều kiện |
| P04 | Đã bắt đầu 09:25, kết thúc lượt tiếp nhận bằng thông báo sai 09:27 | Không coi phiếu đã được duyệt/thanh toán |
| P05 | Đã bắt đầu 10:00, vẫn mở lúc 10:30 | Chưa có kết thúc giao; không điền mốc chốt làm mốc giao |
| P06 | Chưa bắt đầu theo ranh giới lấy lần gửi | Nháp chưa gửi không thuộc tập đã tiếp nhận |

Việc P03 tới một điểm sự kiện không có nghĩa kết quả được chấp nhận đúng nghiệp vụ. Mô hình hiện trạng phải giữ hành vi thực và đánh dấu sai lệch.

## 9. Tự đối chiếu: các khoảng thời gian

### 9.1. Từ gửi đến kết quả trong phạm vi

```text
P01 từ gửi đến giao đầu = 09:05 − 09:00 = 5 phút
P02 từ gửi đầu đến giao đầu = 10:05 − 09:10 = 55 phút
P04 từ gửi đến thông báo tiền sai = 09:27 − 09:25 = 2 phút
P05 tuổi hành trình đang mở = 10:30 − 10:00 = 30 phút
```

P02 còn có:

```text
Lần tiếp nhận đầu đến trả lại = 09:13 − 09:10 = 3 phút
Từ trả lại đến gửi lại = 10:00 − 09:13 = 47 phút
Từ gửi lại đến giao = 10:05 − 10:00 = 5 phút
Tổng kiểm tra theo mốc = 3 + 47 + 5 = 55 phút
```

47 phút là khoảng trôi qua giữa trả lại và gửi lại, chưa phải 47 phút công người đề nghị thực sự làm. 55 phút không phải thời gian chờ người duyệt. Không lấy trung bình chung 5, 55, 2 và 30 rồi gọi là thời gian hoàn tất phiếu, vì chúng kết thúc bằng các sự kiện khác và có một hồ sơ còn mở.

Đo từ lúc bản nháp P01 được tạo sẽ cho một khoảng khác. Nếu cần đại lượng đó, đặt tên, mục đích và tập nguồn riêng, không đổi điểm đầu im lặng khi so các phiếu/kỳ.

### 9.2. Chờ lượt giao đầu và sai cấp

Định nghĩa làm việc:

- **Chờ lượt giao đầu:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại mốc chốt.
- **Tỷ lệ sai cấp giao đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu khác cấp chuẩn, chia tổng phiếu hợp lệ, đủ chứng từ đã giao đầu trong cùng tập đo, nhân 100%.

Phiếu tiền sai hoặc thiếu chứng từ chưa giao không thuộc mẫu số này. Nếu mẫu số 0, báo chưa có dữ liệu để tính. Một phiếu tính một lần; giao lại hoặc lần gửi lại không tự thành phiếu mới.

Với dữ liệu bài, tập đủ điều kiện đã giao là P01 và P02:

```text
P01 chờ = 09:20 − 09:05 = 15 phút
P02 chờ = 10:25 − 10:05 = 20 phút
Chờ trung bình nhóm này = (15 + 20) / 2 = 17,5 phút
Sai cấp giao đầu = 0 / 2 × 100% = 0%
```

P05 đủ hồ sơ nhưng chưa giao, nên chưa bắt đầu **chờ sau giao** và không thuộc mẫu số đã giao; vẫn phải báo đang mở trước giao. P04 không hợp lệ. P03 được giao khi thiếu chứng từ, không được âm thầm tính như một phiếu đủ điều kiện: báo riêng **một trường hợp giao khi chưa đủ điều kiện**.

Kết quả sai cấp 0% trong tập hai phiếu không có nghĩa toàn hiện trạng tuân thủ. P03 vi phạm điều kiện tiên quyết dù được giao cấp giám đốc phù hợp ngưỡng nếu xét một phiếu đủ hồ sơ. Không bỏ sai lệch đó vì chỉ số có mẫu số hẹp cho kết quả đẹp.

## 10. Tự đối chiếu: nhánh hiện trạng và câu hỏi tiếp theo

Một mô tả có căn cứ của P03 là:

> Sau kiểm tra tiền hợp lệ và ghi nhận thiếu chứng từ, nguồn vẫn ghi giao giám đốc, chưa có bổ sung trước giao. Hành vi này trái quy tắc trả lại trước chọn cấp. Chưa có bằng chứng nguyên nhân hoặc phạm vi các trường hợp tương tự.

Không thay nhánh đó bằng “trả lại bổ sung” trong hình hiện trạng. Có thể tạo mô hình mong muốn riêng hoặc chú thích chuẩn cần giữ; phải phân biệt hai loại. Cũng không gọi “phiếu gấp” là nguyên nhân/ngoại lệ khi đề không cho.

Các câu hỏi bổ sung có thể gồm:

- Sự kiện giao ở nguồn chứng minh đã bàn giao tới cấp/người nào; có nguồn nhận xác nhận không?
- Ai thực hiện hành động P03, có kiểm soát hoặc điều kiện nào bị bỏ và vì sao?
- Những phiếu tương tự có xuất hiện ở kỳ/nhóm khác không, nguồn có đủ lịch sử không?
- P05 đang chờ bước nào, ai chịu trách nhiệm và có thiếu dữ kiện ngoài bảng không?
- Khi trả lại/gửi lại, mã và trạng thái liên hệ theo quy tắc nào ngoài mẫu P02?
- Để mở đến quyết định duyệt, đâu là sự kiện và kết quả có thẩm quyền; cần nguồn nào?
- Để mở đến thanh toán, giao tiếp, trạng thái tài chính và trách nhiệm nào phải khảo sát?
- Mẫu đã chọn có đại diện cho nhóm, kênh và kỳ cần kết luận không?

Các câu hỏi phải gắn với quyết định cần làm tiếp. Không tự mở rộng toàn bộ nghiệp vụ chỉ vì phát hiện một nhánh liên quan; chuẩn bị tác động và lựa chọn phạm vi cho người có thẩm quyền.

## 11. Kiểm tra ranh giới ở giao tiếp khác

Nguyên tắc tương tự áp dụng tình huống hoàn tiền độc lập: đơn 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Điểm “đã nhận yêu cầu” không phải “đã hoàn tiền”. Cần phân biệt lần nhận, yêu cầu và giao dịch cùng nguồn trạng thái.

Nếu sổ đã đối soát đầy đủ xác nhận đúng hai giao dịch thành công, không có khoản/điều chỉnh khác, tổng hoàn là 500.000 đồng, phần giá trị đơn chưa hoàn theo phép trừ là 400.000 đồng. Nếu chỉ có nhật ký ba lần nhận, chưa đủ để kết luận tiền đã chuyển. Đổi điểm kết thúc từ nhận sang hoàn cần bằng chứng kết quả và trách nhiệm tương ứng.

Trong API giao hàng, cần giữ mã vận đơn–mã sự kiện và phân biệt thời điểm nghiệp vụ với nhận. Thiếu ở đích đến mốc chốt chưa tự là đã thất lạc; nhận lại không tự tạo sự kiện mới. Quy trình khảo sát cần chỉ rõ đang xem nguồn, truyền, nhận hay hành trình nghiệp vụ, tránh kết luận qua một ranh giới chưa có dữ liệu.

Các tình huống này độc lập với phép tính phiếu chi. Không cộng số liệu hoặc dùng cùng chữ “thành công” để gộp các kết quả khác nghĩa.

## 12. Bàn giao mô tả ranh giới hiện trạng

Một gói kết quả gọn có thể gồm:

- Phát biểu mục tiêu và ranh giới, cùng đơn vị hồ sơ.
- Điểm đầu và các điểm cuối có nguồn sự kiện.
- Luồng hiện trạng ở mức phù hợp, gồm trả lại, làm lại và sai lệch có bằng chứng.
- Bảng hồ sơ mẫu và quan hệ mã/lượt/sự kiện.
- Chỉ số có định nghĩa, tập đo, mốc chốt và nhóm đang mở.
- Phần giao tiếp, nguồn còn thiếu và câu hỏi cần xác nhận.
- Điểm nào là quy tắc phải theo, điểm nào là cách đang làm và giả thuyết.

Không cần nhiều tệp nếu một cấu trúc chung đã dùng được. Điều kiện chất lượng là người đọc biết đã khảo sát đoạn nào, bằng chứng cho các nhánh đến đâu và chưa thể kết luận gì ngoài đoạn đó.

### Tự kiểm tra

- Điểm đầu có thật sự là sự kiện, hay chỉ một trạng thái/tên bước mơ hồ?
- Điểm cuối có kết quả cụ thể, tránh chữ “xong” hoặc “thành công” không định nghĩa?
- Có đang nhầm cuối kỳ quan sát với cuối quy trình không?
- Phiếu, lần gửi và lượt xử lý có định danh/quan hệ rõ không?
- Nhánh không hợp lệ, thiếu hồ sơ và đang mở có được giữ trong bức tranh không?
- Ranh giới hệ thống/phòng ban có làm cắt mất phần cần cho câu hỏi không?
- Quy tắc và hiện trạng có được tách để không che vi phạm hoặc hợp thức hóa nó không?
- Chỉ số có cùng điểm đầu/cuối và tập đo trước khi được so sánh không?
- Phần mở rộng và câu hỏi còn thiếu có tác động, nguồn cùng quyền quyết định phù hợp không?

Ranh giới hiện trạng rõ giúp mọi người khảo sát cùng một đoạn công việc và hiểu các con số đúng phạm vi. Từ đó BA có thể mô hình hóa, kiểm chứng sai lệch và đề xuất thay đổi dựa trên điều thực sự đã được quan sát, thay vì một quy trình được viết lại theo kỳ vọng.