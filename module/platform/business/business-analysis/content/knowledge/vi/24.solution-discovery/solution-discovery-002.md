# Xem xét phương án giữ nguyên hiện trạng và thay đổi tối thiểu

Một nhu cầu cải tiến không tự động dẫn đến việc mua công cụ mới, thay nền tảng hay thiết kế lại toàn bộ quy trình. Trước khi chọn giải pháp, BA cần mô tả điều gì xảy ra nếu tiếp tục vận hành như hiện nay, xác định phần nhỏ nhất cần thay đổi để đạt kết quả cần thiết và kiểm tra liệu lợi ích dự kiến có đủ căn cứ hay chưa.

Phương án giữ nguyên hiện trạng là một mốc so sánh có giá trị. Nó giúp nhìn rõ chi phí vận hành, lỗi đang tồn tại và những điều chưa biết. Thay đổi tối thiểu là một phương án có phạm vi chủ đích: chỉ tác động đến những phần cần thiết, nhưng vẫn phải đáp ứng quy tắc và có thể kiểm chứng. Ít thay đổi không đồng nghĩa với chấp nhận sai hoặc chuyển gánh nặng sang người khác.

Bài học thuộc nội dung khám phá giải pháp trong Business Analysis. Ví dụ chính là quy trình duyệt phiếu; các dữ liệu quan sát, mã phương án, ước lượng công sức và năng lực hệ thống bổ sung đều là giả lập. Chúng không khẳng định hiện trạng của một tổ chức, không đặt thêm SLA, danh sách chứng từ hay thẩm quyền thực tế.

## 1. Tách vấn đề khỏi giải pháp được đề nghị

Một yêu cầu như “cần thay hệ thống duyệt” đã hàm chứa một lựa chọn giải pháp. BA nên chuyển về những câu hỏi có thể kiểm chứng:

- Điều gì đang xảy ra: sai cấp, thiếu bước kiểm tra, mất dấu vết hay chờ lâu?
- Ai bị ảnh hưởng, ở khâu nào và trên những loại phiếu nào?
- Dữ liệu nào chứng minh vấn đề, dữ liệu nào chỉ là nhận xét?
- Kết quả cần có là tuân thủ quy tắc, giảm thao tác hay rút ngắn một khoảng chờ đã định nghĩa?
- Phần nào bắt buộc, phần nào là mong muốn và phần nào chưa rõ?

Trong tình huống duyệt phiếu, các quy tắc được cung cấp là:

| Mã | Quy tắc đã xác nhận |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng |
| R4 | Với phiếu hợp lệ và đủ chứng từ, giám đốc duyệt từ 20.000.000 đồng |

Đồng thời cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mục tiêu giảm bao nhiêu, thời hạn xử lý, khối lượng phiếu thực tế hoặc danh sách chứng từ. Không tự thêm những con số hay chính sách đó vào tiêu chí lựa chọn.

Một phát biểu vấn đề có thể là:

> Cần kiểm tra việc tuân thủ R1–R4 và xác định thời gian chờ từ lúc giao lần đầu đến lúc người nhận lần đầu bắt đầu. Chưa đủ dữ liệu để kết luận nguyên nhân nằm ở mô hình quyết định, tích hợp, thao tác hay năng lực xử lý.

Phát biểu này mở đường cho nhiều phương án. Nó không mặc định rằng thay hệ thống là cách duy nhất hoặc rằng hướng dẫn người dùng là đã đủ.

## 2. Hiểu đúng phương án giữ nguyên hiện trạng

“Giữ nguyên hiện trạng” cần được mô tả cụ thể. Nếu không, mỗi người có thể hình dung một phương án khác nhau.

### 2.1. Mô tả những gì tiếp tục diễn ra

Một hồ sơ phương án hiện trạng nên ghi:

| Thành phần | Nội dung cần biết |
|---|---|
| Phạm vi | Những bước, kênh tiếp nhận, hệ thống và nhóm người đang tham gia |
| Quy tắc thực tế | Hệ thống và con người đang xử lý ra sao, có khác quy tắc đã xác nhận không |
| Công sức duy trì | Thao tác, đối soát, hỗ trợ, sửa lỗi và vận hành thường xuyên |
| Chất lượng đầu ra | Loại lỗi, mức độ đã xác minh, dữ liệu còn thiếu |
| Khoảng chờ | Mốc bắt đầu/kết thúc, hồ sơ đang mở và nguồn thời gian |
| Hệ quả dự kiến | Những vấn đề có thể tiếp tục nếu không thay đổi |
| Giới hạn bằng chứng | Khoảng quan sát, số hồ sơ, phiên bản và phạm vi chưa kiểm tra |

Chi phí duy trì không bằng 0 chỉ vì không phát sinh dự án mới. Nó có thể gồm thời gian làm lại và hỗ trợ. Tuy vậy, không gán tiền cho mọi tác động khi chưa có dữ liệu; có thể báo giờ công, số lượt sửa hoặc số hồ sơ bị ảnh hưởng trước.

### 2.2. Phân biệt ba lựa chọn dễ bị gọi chung là “không làm gì”

1. **Tiếp tục như hiện nay:** không thêm hoạt động mới ngoài những việc vốn đang được thực hiện.
2. **Tạm hoãn quyết định để thu bằng chứng:** có kế hoạch quan sát, câu hỏi cần giải đáp và thời điểm xem xét lại.
3. **Chỉ bổ sung giám sát hoặc kiểm tra:** thay đổi cách phát hiện vấn đề, dù chưa đổi luồng nghiệp vụ.

Lựa chọn thứ hai và thứ ba vẫn có công sức, trách nhiệm và phạm vi thay đổi. Không giấu chúng trong phương án “giữ nguyên” rồi đem so với một phương án có tính đầy đủ chi phí.

Trong tài liệu, có thể dùng tên rõ nghĩa như “hiện trạng nguyên trạng”, “giữ luồng hiện tại và bổ sung quan sát” hoặc “kiểm soát tạm thời”. Tên gọi chỉ hữu ích khi phần mô tả cho thấy thực sự làm gì.

### 2.3. Mốc so sánh không đồng nghĩa với phương án có thể chấp nhận

Nếu đã có bằng chứng hiện trạng vi phạm quy tắc bắt buộc, vẫn cần dùng nó làm đường cơ sở để đo tác động. Tuy nhiên, không vì rẻ hơn mà coi việc tiếp tục sai là đáp ứng yêu cầu.

Ví dụ, nếu phiếu đủ chứng từ đúng 20 triệu bị giao cho trưởng bộ phận, hành vi đó không đáp ứng R4. Một phương án chỉ giữ nguyên hành vi này và bổ sung báo cáo vẫn chưa khắc phục yêu cầu.

Có thể cần cơ chế tạm thời để xử lý giai đoạn chờ thay đổi. Cơ chế đó phải được xác định, có người chịu trách nhiệm và nằm trong quyền được giao. Không tự đặt ra một quyền duyệt tạm hay ngoại lệ cho ngưỡng 20 triệu.

## 3. Hiểu đúng thay đổi tối thiểu

Thay đổi tối thiểu là phạm vi nhỏ nhất có cơ sở để đạt kết quả cần thiết trong điều kiện đã biết. Nó cần đủ các phần phụ thuộc để hoạt động từ đầu đến cuối.

Một điều chỉnh “chỉ đổi dấu so sánh” có thể sửa cấp tại đúng ngưỡng, nhưng không giải quyết số tiền có phần lẻ hoặc phiếu thiếu chứng từ. Ngược lại, thay toàn bộ giao diện có thể tốn nhiều công sức mà không chạm nguyên nhân sai.

Có thể tìm phương án ở một số lớp:

| Lớp | Ví dụ phương án cần kiểm chứng | Điều không được mặc định |
|---|---|---|
| Quy trình và hướng dẫn | Làm rõ bước kiểm tra đầu vào trước khi tạo yêu cầu duyệt | Hướng dẫn luôn ngăn được lỗi ở mọi kênh |
| Cấu hình hiện có | Điều chỉnh quy tắc hoặc trường bắt buộc nếu nền tảng hỗ trợ | Tính năng đã có hoặc chỉ mất vài phút |
| Mô hình quyết định | Sửa điều kiện số tiền, thứ tự kiểm tra và ranh giới ngưỡng | Sửa mô hình là đủ nếu lỗi nằm ở bộ tích hợp |
| Tích hợp | Sửa ánh xạ đơn vị, trạng thái hoặc cấp duyệt | Đầu vào tại mọi kênh đã giống nhau |
| Quan sát và đối soát | Thêm bằng chứng để biết đầu ra và tác động thực tế | Phát hiện lỗi đồng nghĩa ngăn lỗi xảy ra |
| Hỗ trợ người xử lý | Hiển thị căn cứ và điểm cần xác minh | Người xem có quyền đổi quy tắc hoặc thẩm quyền duyệt |

Mỗi phương án chỉ là giả thuyết cho đến khi kiểm tra năng lực hiện có và nguyên nhân. Không gọi một thay đổi là “nhỏ” chỉ dựa trên số dòng cấu hình hoặc số màn hình bị sửa.

### Tối thiểu phải tính trên toàn bộ luồng

Cần nhìn cả công việc bị chuyển sang chỗ khác:

- Giảm một thao tác của người gửi nhưng thêm nhiều lần đối soát cho người duyệt có thật sự giảm tổng công sức?
- Chặn lỗi ở giao diện nhưng API vẫn đi vòng qua có đáp ứng quy tắc không?
- Bắt người dùng tự kiểm tra chứng từ có làm tăng thời gian chờ hoặc tỷ lệ nhập thiếu?
- Sửa đầu ra mô hình nhưng giữ bộ ánh xạ cấp sai có tạo khác biệt ở công việc thực tế không?

Phạm vi nhỏ nhưng không khép kín có thể tạo cảm giác đã giải quyết xong trong khi lỗi vẫn xuất hiện ở kênh khác.

## 4. Lập các phương án đủ khác nhau để so sánh

Không cần tạo nhiều phương án chỉ khác tên. Mỗi phương án phải có cơ chế tác động, phạm vi và điều kiện khả thi riêng.

Các phương án giả lập cho tình huống duyệt phiếu:

| Mã | Mô tả | Điều kiện cần kiểm chứng |
|---|---|---|
| P0 | Giữ nguyên cách vận hành đang quan sát | Hiện trạng có đáp ứng R1–R4 hay không; vấn đề nào tiếp tục tồn tại |
| P1 | Dùng một bước kiểm tra và hướng dẫn bổ sung trước khi gửi vào luồng hiện có | Có kiểm soát được mọi kênh và thực sự chặn việc chọn cấp sai không; công sức lặp lại là bao nhiêu |
| P2 | Giữ nền tảng, sửa thành phần chịu trách nhiệm kiểm tra/định tuyến và bổ sung bằng chứng cần thiết | Có xác định được nguyên nhân; thành phần có thể sửa, thử nghiệm và triển khai trong phạm vi cho phép không |
| P3 | Xem xét thay đổi rộng hơn về quy trình hoặc nền tảng | Các phương án nhỏ có giới hạn gì; có lý do và bằng chứng đủ để mở phạm vi không |

P1 không mặc nhiên là “chỉ đào tạo”. Nếu giải pháp yêu cầu một cổng kiểm tra trước khi tự động chọn cấp, phải chứng minh cổng đó có hiệu lực ở tất cả các điểm vào liên quan. Một tờ hướng dẫn không chứng minh được điều này.

P2 không mặc nhiên là “chỉ cấu hình”. Có thể cần sửa mô hình, bộ tích hợp hoặc luồng tạo công việc. Phải xác minh thành phần thực sự gây lỗi trước khi chốt phạm vi.

P3 là phương án để kiểm tra ranh giới của lựa chọn nhỏ. Chưa có lý do để coi thay nền tảng là cần thiết chỉ vì nó xuất hiện trong bảng. Cũng không loại nó chỉ vì phạm vi lớn; cần xem liệu các phương án nhỏ có đáp ứng được yêu cầu hay không.

### Một thẻ phương án có thể dùng trong khám phá

```text
Tên và mã phương án:
Kết quả cần đạt:
Cơ chế tạo ra thay đổi:
Phạm vi áp dụng và kênh được bao phủ:
Phần việc mới phát sinh:
Điều kiện bắt buộc phải đáp ứng:
Năng lực hiện có đã xác minh:
Giả định và điểm chưa biết:
Bằng chứng cần thu tiếp:
Công sức một lần và công sức định kỳ:
Tác động lên dữ liệu, hệ thống và người sử dụng:
Cách thử giới hạn, cách dừng và cách quay lại nếu cần:
Điều kiện để tiếp tục, sửa phương án hoặc loại bỏ:
```

Chỉ ghi “tận dụng hệ thống hiện có” là chưa đủ. Cần nêu tận dụng thành phần nào, được bằng chứng nào hỗ trợ và có phụ thuộc vào quyền cấu hình, tích hợp hay hợp đồng chưa được xác minh không.

## 5. So sánh theo hai bước: đáp ứng yêu cầu rồi mới đánh đổi

Một cách làm rõ ràng là tách điều kiện bắt buộc với những tiêu chí có thể đánh đổi.

### 5.1. Điều kiện bắt buộc của ví dụ

Đối với tình huống này, các phương án phải có căn cứ đáp ứng:

- Số tiền được kiểm tra là số nguyên dương trước các quyết định tiếp theo.
- Phiếu hợp lệ nhưng thiếu chứng từ được trả lại trước khi chọn cấp.
- Phiếu hợp lệ, đủ chứng từ, dưới 20 triệu được chuyển đúng cấp trưởng bộ phận.
- Phiếu hợp lệ, đủ chứng từ, từ 20 triệu được chuyển đúng cấp giám đốc.
- Có đủ dữ liệu để đo thời gian chờ và tỷ lệ sai cấp theo định nghĩa đã thống nhất.

Một phương án chưa chứng minh được điều kiện thì ghi “chưa xác minh”, không tự đánh dấu đạt. Một phương án đã có bằng chứng trái quy tắc thì ghi không đáp ứng. Cần bổ sung hoặc thiết kế lại trước khi coi nó là lựa chọn thực hiện.

Không lấy điểm chi phí hoặc mức thuận tiện để bù cho việc chọn sai cấp. Điều kiện bắt buộc không phải một tiêu chí có thể mất vài điểm nhưng vẫn thắng nhờ tổng điểm cao.

### 5.2. Tiêu chí dùng để đánh đổi giữa các phương án phù hợp

Khi có các phương án đã có căn cứ đáp ứng điều kiện, có thể so sánh:

| Tiêu chí | Câu hỏi cụ thể |
|---|---|
| Công sức thiết lập | Cần phân tích, sửa, kiểm thử và hướng dẫn bao nhiêu? |
| Công sức lặp lại | Sau thay đổi, còn bao nhiêu thao tác, đối soát và hỗ trợ? |
| Khả năng quan sát | Có truy được dữ kiện, đầu ra, cấp thực tế và khoảng chờ không? |
| Phụ thuộc | Cần thay đổi ở bao nhiêu thành phần hoặc nhóm trách nhiệm? |
| Khả năng thử và quay lại | Có giới hạn phạm vi, theo dõi và dừng tác động khi cần không? |
| Khả năng duy trì | Quy tắc mới sau này sẽ được cập nhật và kiểm tra thế nào? |
| Tác động chuyển đổi | Có làm gián đoạn công việc, mất lịch sử hoặc tạo thao tác kép không? |
| Độ chắc của bằng chứng | Ước lượng dựa trên đo thực tế, thử nhỏ hay chỉ là giả định? |

Có thể dùng thang định tính hoặc số liệu khi có căn cứ. Không cần tạo bảng chấm điểm nếu dữ liệu quá ít hoặc các giả định quyết định chưa được xác minh.

Nếu dùng trọng số, cần nêu ai thống nhất, cho quyết định nào và kiểm tra độ nhạy khi trọng số thay đổi. Một con số tổng không thay cho việc trình bày giới hạn của phương án.

## 6. Xây đường cơ sở đúng trước khi hứa cải thiện

Đường cơ sở phải mô tả cùng đối tượng mà phương án định thay đổi. Nếu muốn giảm thời gian chờ sau giao việc, không dùng thời gian chạy mô hình vài mili giây làm đại diện.

### 6.1. Tỷ lệ sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số = số phiếu có số tiền nguyên dương, đủ chứng từ,
         đã xác minh được cấp thực tế giao lần đầu.

Tử số = số phiếu trong mẫu số được giao lần đầu
        khác cấp theo R3 hoặc R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Nếu sau đó sửa cấp, lỗi giao lần đầu vẫn được giữ. Có thể đo chất lượng sau khắc phục bằng chỉ số khác, nhưng không xóa lịch sử ban đầu.

Phiếu thiếu chứng từ hoặc số tiền không hợp lệ bị phân cấp là vi phạm cần báo riêng. Chúng không thuộc mẫu số đủ điều kiện ở trên, song không được biến mất khỏi đánh giá phương án.

Nếu không có quan sát đủ điều kiện, không báo 0% như bằng chứng không có lỗi. Cần ghi rõ chưa có mẫu số để tính.

### 6.2. Thời gian chờ

Định nghĩa giả lập dùng trong bài:

```text
Khoảng chờ đã hoàn tất của lần giao đầu
    = lúc người nhận lần đầu bắt đầu xử lý
      - lúc giao lần đầu.
```

Báo riêng ba nhóm:

| Nhóm | Cách báo |
|---|---|
| Có đủ hai mốc giao và bắt đầu | Khoảng chờ đã hoàn tất |
| Xác nhận chưa bắt đầu tại mốc chốt | Tuổi chờ đang mở, chưa coi là khoảng chờ hoàn tất |
| Chưa xác minh được mốc bắt đầu | Dữ liệu chưa rõ, cần đối soát |

Đừng gán thiếu dữ liệu bằng 0. Đừng dùng mốc chốt thay thời điểm bắt đầu rồi tính chung vào trung bình hoàn tất.

Khoảng chờ của người nhận sai cấp không phải thời gian đến khi người có đúng thẩm quyền bắt đầu. Nếu muốn đo khoảng thứ hai, cần thêm mốc sửa và bắt đầu ở cấp đúng.

### 6.3. Phân biệt chờ với công sức lao động

Hai giờ một phiếu nằm trong hàng đợi không đồng nghĩa hai giờ một người liên tục làm việc với phiếu đó. Vì vậy:

- Dùng khoảng chờ để hiểu luồng, trải nghiệm và điểm nghẽn.
- Dùng thời gian thao tác thực tế để ước lượng công sức lặp lại.
- Chỉ quy đổi tiền hoặc lợi ích khi có cách quy đổi và dữ liệu được xác nhận.

Giảm chờ chưa chắc giảm giờ công; giảm thao tác chưa chắc làm người nhận bắt đầu sớm hơn. Phương án phải nêu đang kỳ vọng cải thiện đại lượng nào.

## 7. Kiểm chứng nguyên nhân trước khi chốt thay đổi nhỏ

Có thể đặt các giả thuyết cạnh nhau:

| Dấu hiệu | Giả thuyết có thể kiểm tra | Bằng chứng cần xem |
|---|---|---|
| Chỉ sai ở đúng 20 triệu | Dấu so sánh ranh giới sai | Quy tắc thực thi và ca 19.999.999 / 20.000.000 / 20.000.001 |
| Số tiền có phần lẻ vẫn được định tuyến | Chỉ kiểm tra dương, thiếu kiểm tra nguyên | Dữ kiện đi vào quyết định và kết quả kiểm tra đầu vào |
| Thiếu chứng từ nhưng đã có công việc duyệt | Bước chọn cấp chạy trước điều kiện chứng từ | Dấu vết thứ tự và tác động tạo công việc |
| Mô hình chọn đúng nhưng giao sai người | Lỗi ánh xạ kết quả sang công việc | Kết quả thô và cấp thực tế ở hệ thống đích |
| Mô hình chạy nhanh nhưng chờ lâu | Điểm nghẽn nằm sau lúc giao việc | Mốc giao, mốc bắt đầu và trạng thái hàng chờ |
| Kênh này đúng, kênh khác sai | Quy tắc kiểm tra không dùng chung hoặc bị bỏ qua | Luồng tiếp nhận của từng kênh trong phạm vi |

Đây là giả thuyết, chưa phải kết luận nguyên nhân. Nhiều lỗi có thể cùng tồn tại.

Nếu chưa xác định nguyên nhân, phương án tối thiểu hợp lý ở giai đoạn khám phá có thể là một hoạt động thu bằng chứng có giới hạn. Nhưng cần ghi rõ đó là bước làm rõ để quyết định tiếp, chưa phải giải pháp đã khắc phục quy tắc.

## 8. Dùng thử giới hạn để giảm điều chưa biết

Thử giới hạn là cách kiểm tra một giả thuyết mà chưa phải cam kết thay đổi rộng. Nó cần câu hỏi cụ thể và bằng chứng đủ để quyết định bước tiếp.

Với P2, có thể đề xuất một phép thử trong môi trường phù hợp:

| Nội dung | Thiết kế thử giả lập |
|---|---|
| Câu hỏi | Thành phần dự kiến sửa có thực thi được đầy đủ R1–R4 và để lại dữ liệu đo không? |
| Phạm vi | Những kênh và kiểu phiếu đã được xác định trong kế hoạch thử |
| Dữ liệu | Dữ liệu giả lập, không tạo công việc hoặc giao dịch thật ngoài phạm vi được phép |
| Đáp án | Dựa trên R1–R4, không lấy kết quả hiện tại làm đáp án |
| Quan sát | Kết quả thô, thứ tự kiểm tra, công việc mô phỏng và các mốc thời gian |
| Kết luận | Tiếp tục nếu có bằng chứng phù hợp; sửa phạm vi hoặc loại phương án nếu điều kiện không đáp ứng |

Các ca nền nên gồm:

| Số tiền, đồng | Chứng từ | Kỳ vọng |
|---:|---|---|
| -1 | Thiếu | Dừng vì số tiền, chưa chọn cấp |
| 0 | Đủ | Dừng vì số tiền, chưa chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng vì số tiền không nguyên, chưa chọn cấp |
| 19.999.999 | Thiếu | Trả lại bổ sung trước khi chọn cấp |
| 25.000.000 | Thiếu | Trả lại bổ sung trước khi chọn cấp |

Các giá trị số trong dữ liệu tự động phải theo định dạng và đơn vị đã thống nhất; ví dụ số phần lẻ trong JSON dùng dấu chấm. Bảng trên trình bày số theo cách đọc tiếng Việt.

Với ca thiếu chứng từ, phản hồi cuối “cần bổ sung” chưa đủ. Phải xác nhận chưa chọn cấp và chưa tạo công việc trước khi trả lại. Nếu đã tạo rồi hủy công việc, phương án vẫn chưa chứng minh được R2.

Nếu P1 dựa vào một cổng kiểm tra của con người, phép thử phải xác minh cả việc cổng có bị bỏ qua ở các kênh khác hay không. Không chỉ thử một màn hình thuận tiện rồi suy rộng sang mọi luồng.

### Từ phép thử đến vận hành có kiểm soát

Một phép thử đúng trên dữ liệu giả lập không chứng minh ngay thời gian chờ thực tế sẽ giảm. Nếu nguyên nhân chờ nằm ở phân bổ công việc hoặc lịch nhận xử lý, cần quan sát thêm đúng phần đó.

Khi đề xuất áp dụng giới hạn trong vận hành, cần làm rõ:

- Phạm vi phiếu, kênh và phiên bản được dùng.
- Trách nhiệm theo dõi và xử lý vấn đề.
- Cách nhận biết tác động sai, công việc đang mở và dữ liệu chưa đủ.
- Cách dừng mở rộng hoặc trở về cơ chế đã được xác nhận phù hợp.
- Cách đối soát những phiếu đã xử lý trước khi đổi lại.

Nếu hiện trạng đã có lỗi, “quay lại hiện trạng” không tự trở thành biện pháp an toàn đáp ứng quy tắc. Phương án chuyển tiếp cần được xác định riêng thay vì chỉ có một nút hoàn tác.

## 9. Ước lượng công sức mà không biến giả định thành lợi ích chắc chắn

Một so sánh nên dùng cùng thời gian và phạm vi. Tách công sức một lần với công sức lặp lại; tính cả phân tích, kiểm thử, hướng dẫn và đối soát mà phương án cần.

### Ví dụ ước lượng hoàn toàn giả lập

Giả định cho bài tính, không suy ra từ số phút chờ:

- Thời gian so sánh là 4 tuần.
- Cùng một phạm vi công việc và khối lượng giả định.
- Hiện trạng cần 6 giờ/tuần cho nhóm thao tác và đối soát đang được xem xét.
- P1 cần 4 giờ thiết lập và còn 4 giờ/tuần.
- P2 cần 24 giờ thiết lập và còn 1 giờ/tuần.
- Các số trên chưa được đo trong một tổ chức; chưa quy đổi thành tiền.

| Phương án | Công sức một lần | Công sức lặp lại trong 4 tuần | Tổng công sức mô hình hóa |
|---|---:|---:|---:|
| P0 | 0 giờ | 6 × 4 = 24 giờ | 24 giờ |
| P1 | 4 giờ | 4 × 4 = 16 giờ | 20 giờ |
| P2 | 24 giờ | 1 × 4 = 4 giờ | 28 giờ |

Theo đúng giả định, P1 ít hơn P0 4 giờ trong giai đoạn đầu; P2 nhiều hơn P0 4 giờ. Nhưng bảng này chưa trả lời phương án nào đáp ứng R1–R4.

Nếu P1 không ngăn được việc phân cấp trước khi kiểm tra ở một kênh, 20 giờ không khiến nó trở thành lựa chọn phù hợp. Nếu P2 đáp ứng yêu cầu, 28 giờ là công sức cần cân nhắc cùng chất lượng, khả năng duy trì và lợi ích về sau; không được trình bày nó như đã tiết kiệm ngay 20 giờ trong giai đoạn đầu.

Ở một giai đoạn 4 tuần tiếp theo, nếu không có thêm công sức thiết lập và các giả định giữ nguyên, công sức lặp lại của P0 là 24 giờ, P1 là 16 giờ, P2 là 4 giờ. Phần chênh này vẫn chỉ là dự kiến. Cần đo xem 1 giờ/tuần của P2 có thực tế không, có bỏ sót hỗ trợ hoặc công việc chuyển sang nhóm khác không.

### Kiểm tra độ nhạy vào giả định quyết định

Có thể hỏi:

- Nếu công sức thiết lập P2 tăng vì cần sửa tích hợp, lựa chọn có đổi không?
- Nếu cổng kiểm tra P1 phát sinh nhiều lần liên hệ bổ sung, công sức lặp lại còn là 4 giờ không?
- Nếu lưu lượng hoặc loại phiếu thay đổi, có thể dùng tỷ lệ công sức cũ không?
- Nếu phương án chỉ giảm thao tác nhưng không giảm sai cấp, nó có đáp ứng mục đích không?
- Nếu chất lượng đã đạt nhưng dữ liệu đo chưa đủ, cần bổ sung phần quan sát nào?

Không cần mô hình tính toán cầu kỳ để nhìn thấy những điều chưa biết. Điều quan trọng là nêu giả định nào có thể làm thay đổi lựa chọn và thu bằng chứng cho giả định đó trước.

## 10. Hai minh họa độc lập về phạm vi thay đổi tối thiểu

### 10.1. Bản gửi lại của yêu cầu hoàn tiền

Dữ kiện độc lập: đơn hàng 900.000 đồng, hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

Nếu hai lần hoàn được thực hiện đúng một lần mỗi yêu cầu, tổng hoàn là 500.000 đồng, giá trị còn lại sau hai lần hoàn là 400.000 đồng. Không coi bản gửi lại là một yêu cầu hoàn mới để ra tổng 700.000 đồng.

Một giả thuyết thay đổi tối thiểu là tận dụng cơ chế nhận diện yêu cầu đã xử lý nếu hệ thống hiện có hỗ trợ. Nhưng phải kiểm tra:

- Khóa nào nhận diện cùng yêu cầu nghiệp vụ; không dùng riêng số tiền làm khóa.
- Khóa có được giữ qua bản gửi lại không.
- Việc kiểm tra trùng có thực sự ngăn tạo thêm bút toán hay chỉ đổi phản hồi API.
- Khi trạng thái thực hiện chưa rõ hoặc cùng khóa nhưng nội dung khác, hợp đồng xử lý là gì.

Đây là câu hỏi khám phá, không khẳng định hệ thống đã có cơ chế đó hoặc chỉ cần bật cấu hình. Phương án “nhắc người dùng không bấm lại” không tự giải quyết các lần gửi lại từ tích hợp.

Không thực hiện lặp giao dịch thật chỉ để so sánh phương án. Dùng dữ liệu hoặc môi trường thử phù hợp và đối soát tác động theo phạm vi được xác định.

### 10.2. Sự kiện API giao hàng đến không tin cậy

Dữ kiện độc lập: sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Một phương án nhỏ có thể chỉ tác động lớp tiếp nhận và đối soát sự kiện, nếu bằng chứng cho thấy đó là nơi cần thay đổi. Tuy nhiên, không thể chỉ “lấy bản nhận sau cùng” rồi kết luận đã xử lý sai thứ tự.

Cần kiểm tra quy tắc thứ tự nghiệp vụ, nhận diện trùng bằng cặp mã vận đơn + mã sự kiện và cách đối soát khi thiếu sự kiện. Thiếu bản ghi chưa chứng minh hoạt động chưa xảy ra.

Nếu chưa có hợp đồng trạng thái hoặc nguồn đối soát, đó là khoảng trống phải làm rõ. Không tự đặt thời hạn chờ sự kiện, trạng thái giao hàng hay chính sách bồi thường.

Hai ví dụ cho thấy thay đổi tối thiểu phải chạm đúng cơ chế gây sai. Một lời nhắc hoặc báo cáo bổ sung có thể hữu ích nhưng không tự chứng minh tác động đã được ngăn chặn.

## 11. Thực hành: chọn bước tiếp theo với bằng chứng còn hạn chế

### 11.1. Dữ liệu hiện trạng giả lập

Tất cả thời điểm dưới đây cùng ngày 15/12/2026, múi giờ `+07:00`. Mốc chốt là 10:00. Bộ dữ liệu này độc lập với hai ví dụ hoàn tiền và API giao hàng.

| Phiếu | Số tiền, đồng | Chứng từ | Hành vi quan sát được | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| B01 | 19.000.000 | Đủ | Giao trưởng bộ phận | 09:00 | 09:10 |
| B02 | 20.000.000 | Đủ | Giao trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| B03 | 25.000.000 | Đủ | Giao giám đốc | 09:10 | 09:40 |
| B04 | 18.000.000 | Đủ | Giao trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| B05 | 19.000.000 | Đủ | Giao trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| B06 | 25.000.000 | Thiếu | Đã chọn giám đốc và tạo công việc, sau đó mới trả lại bổ sung | — | — |
| B07 | 0 | Thiếu | Kiểm tra chứng từ trước, trả lại bổ sung; chưa chọn cấp | — | — |
| B08 | 20.000.000,5 | Đủ | Giao giám đốc | — | — |

Bằng chứng bổ sung:

- Số tiền, tình trạng chứng từ và cấp đầu của B01–B08 đã được xác minh như bảng.
- Với B01–B05, thứ tự kiểm tra số tiền, chứng từ và chọn cấp đã được xác minh. Lỗi cấp ở B02 vẫn tồn tại trong lịch sử lần giao đầu.
- Chưa có thời điểm người nhận ở cấp đúng bắt đầu sau khi sửa B02; chưa có thời điểm phê duyệt cuối.
- B06 đã có công việc duyệt thực tế trước khi trả lại. Việc trả lại không xóa bằng chứng này.
- Dấu gạch ở các mốc B06–B08 không có nghĩa khoảng chờ bằng 0; những phiếu này không thuộc tập đo chờ của phiếu đủ điều kiện trong bài.
- Không có dữ liệu công sức thao tác thực tế để suy ra từ bảng này. Các ước lượng giờ công ở phần 9 là bộ giả định riêng.
- Chưa có SLA, mục tiêu tỷ lệ sai cấp, danh sách chứng từ hoặc giới hạn số tiền tối đa.

### 11.2. Thông tin phương án để thảo luận

Tiếp tục dùng P0–P3 và các ước lượng giả lập ở phần 9.

Để tập ra quyết định, bổ sung các dữ kiện học tập sau:

| Phương án | Thông tin giả lập hiện có |
|---|---|
| P0 | Giữ nguyên hành vi trong bảng B01–B08, không có kiểm soát mới |
| P1 | Có thể bổ sung hướng dẫn và một bước kiểm tra trước gửi; chưa chứng minh được mọi kênh đều phải đi qua bước này |
| P2 | Có một thiết kế sửa thành phần kiểm tra/định tuyến trên nền tảng hiện tại; bộ mô phỏng tình huống học tập mô tả đáp án phù hợp cho chín ca ở phần 8; chưa kiểm chứng trên môi trường tích hợp thực tế |
| P3 | Chưa có bằng chứng rằng phải thay nền tảng; chưa có ước lượng hoặc thử nghiệm đầy đủ |

Thông tin P2 là dữ liệu giả lập để luyện phân tích, không phải kết quả thực thi trên một mô hình hay engine cụ thể. Nó chỉ hỗ trợ việc chọn bước xác minh tiếp theo, chưa chứng minh khả năng triển khai.

### 11.3. Nhiệm vụ

1. Mô tả đường cơ sở, phân biệt lỗi cấp, lỗi điều kiện và lỗi thứ tự.
2. Tính tỷ lệ sai cấp lần đầu và trung bình chờ đã hoàn tất theo định nghĩa của bài.
3. Nêu cách báo B04 và B05.
4. Đánh giá P0 và P1 đối với các quy tắc bắt buộc.
5. Dùng ước lượng 4 tuần để giải thích vì sao ít giờ công hơn chưa đủ để chọn phương án.
6. Đề xuất bước xác minh tiếp theo cho P2 và điều kiện khiến phải mở rộng khám phá sang P3.
7. Viết một khuyến nghị ngắn, tách điều đã biết, giả định và quyết định còn chờ.

### 11.4. Tự đối chiếu: đường cơ sở

B02 sai cấp lần đầu. Phiếu đúng 20.000.000 đồng, hợp lệ và đủ chứng từ, thuộc cấp giám đốc.

B06 vi phạm R2: đã chọn cấp và tạo công việc trước khi trả lại bổ sung. Không được coi là đạt chỉ vì kết quả cuối có hành động trả lại.

B07 vi phạm thứ tự của R1. Số tiền 0 phải được xử lý là không hợp lệ trước; không được lấy tình trạng thiếu chứng từ làm kết quả xử lý đầu tiên.

B08 vi phạm điều kiện số nguyên. Không được dùng ngưỡng từ 20 triệu để phân cấp một số tiền chưa hợp lệ.

Như vậy, có bốn phiếu có sai lệch được xác định trong phạm vi dữ liệu: B02, B06, B07 và B08. Không gọi `4/8` là tỷ lệ sai cấp theo định nghĩa của bài. Bốn sai lệch thuộc những nhóm khác nhau; phạm vi và đáp án được xác minh đến đâu phải được nói rõ.

### 11.5. Tự đối chiếu: chỉ số

Mẫu số sai cấp gồm B01–B05: 5 phiếu hợp lệ, đủ chứng từ và có cấp đầu đã xác minh. B02 là phiếu sai cấp trong tập.

```text
Tỷ lệ sai cấp lần đầu = 1 / 5 × 100% = 20%.
```

Ba khoảng chờ đã hoàn tất:

```text
B01: 09:10 - 09:00 = 10 phút.
B02: 09:25 - 09:05 = 20 phút.
B03: 09:40 - 09:10 = 30 phút.

Trung bình của 3 khoảng chờ đã hoàn tất
= (10 + 20 + 30) / 3
= 20 phút.
```

B02 nằm trong chỉ số chờ của lần giao đầu, nhưng 20 phút không phải thời gian đến lúc giám đốc bắt đầu.

B04 đang mở với tuổi chờ được xác nhận là `10:00 - 09:20 = 40 phút`. Báo riêng, không thêm vào trung bình của ba khoảng đã hoàn tất.

B05 chưa xác minh được mốc bắt đầu. Không gán 0 và không khẳng định đang mở 30 phút. Cấp đầu của B05 vẫn có bằng chứng, nên B05 vẫn thuộc mẫu số sai cấp.

Chưa có căn cứ kết luận tuân thủ SLA hoặc thời gian phê duyệt cuối. Những số liệu trên chỉ mô tả bộ dữ liệu học tập, không đại diện mặc nhiên cho toàn bộ vận hành.

### 11.6. Tự đối chiếu: phương án và bước tiếp theo

**P0:** Có giá trị làm đường cơ sở. Nhưng nếu giữ nguyên những hành vi đã xác minh, nó không đáp ứng R1–R4 trong các trường hợp nêu trên. Công sức thiết lập bằng 0 trong mô hình tính không làm phương án trở thành phù hợp.

**P1:** Chưa chứng minh được khả năng bao phủ mọi kênh. Có thể là ứng viên kiểm soát hoặc cải thiện thao tác, nhưng chưa đủ căn cứ khẳng định đã ngăn việc chọn cấp trước kiểm tra. Cần xác minh cơ chế chặn và công sức mới phát sinh. Một hướng dẫn thuần túy không đủ để kết luận các lỗi tự động đã được sửa.

**P2:** Là ứng viên đáng xác minh tiếp vì nhắm vào thành phần kiểm tra/định tuyến và giữ nền tảng. Bằng chứng mô phỏng chưa đủ cho triển khai. Cần thử tích hợp với dữ liệu đúng đơn vị, mọi kênh trong phạm vi, kết quả thô, cấp thực tế và thứ tự tạo công việc. Cũng cần xác minh khả năng lưu dữ liệu đo và công sức vận hành.

**P3:** Cần mở rộng khám phá nếu phương án trên nền tảng hiện tại không thể thực thi đầy đủ quy tắc, không bao phủ được các kênh bắt buộc hoặc có phụ thuộc khiến phạm vi nhỏ không còn khả thi. Phải nêu bằng chứng cụ thể cho giới hạn đó. Chưa có bằng chứng thì chưa thể kết luận cần thay nền tảng.

Theo bộ ước lượng phần 9, P1 dùng 20 giờ và P2 dùng 28 giờ trong 4 tuần đầu, so với 24 giờ của P0. Những con số chỉ hỗ trợ trao đổi công sức, không xác nhận chất lượng hoặc tính khả thi. Không chọn P1 chỉ vì 20 nhỏ nhất; cũng không khẳng định P2 đã tiết kiệm trong giai đoạn đầu.

Một khuyến nghị phù hợp có thể là:

> Giữ dữ liệu hiện trạng làm đường cơ sở vì đã xác minh được sai cấp tại 20 triệu và ba sai lệch về điều kiện/thứ tự. Chưa coi P0 là phương án đáp ứng yêu cầu, và P1 còn thiếu bằng chứng kiểm soát mọi kênh. Ưu tiên kiểm chứng tích hợp có giới hạn cho P2 trước khi chốt triển khai; đo lại đầu ra, tác động thực tế, khoảng chờ và công sức lặp lại. Nếu nền tảng hiện tại không đáp ứng được điều kiện bắt buộc, dùng kết quả thử để mở rộng khám phá P3. Ước lượng giờ công hiện tại là giả định, chưa phải lợi ích đã đạt.

Khuyến nghị này chọn bước tiếp theo có cơ sở, không tự tuyên bố một phương án đã thắng khi dữ liệu quan trọng vẫn chưa có.

## 12. Ghi lại quyết định để tránh mở rộng phạm vi thiếu căn cứ

Sau khi xem xét các phương án, hồ sơ nên cho người khác biết vì sao chọn tiếp tục, tạm hoãn hoặc loại một phương án.

Có thể dùng mẫu:

```text
Vấn đề và kết quả cần đạt:
Quy tắc bắt buộc:
Đường cơ sở và giới hạn dữ liệu:
Các phương án đã xem xét:
Điều kiện đã đáp ứng / chưa xác minh / không đáp ứng:
Ước lượng cùng phạm vi và thời gian:
Giả định có thể làm thay đổi lựa chọn:
Bằng chứng cần bổ sung:
Quyết định hiện tại và trách nhiệm thực hiện:
Điều kiện xem xét lại:
Cách đo kết quả sau thay đổi:
```

Điều kiện xem xét lại có thể là phát hiện kênh chưa được bao phủ, một giả định năng lực bị bác bỏ hoặc bằng chứng thử cho thấy phương án nhỏ không đạt yêu cầu. Cần chốt trách nhiệm và mốc xem xét trong dự án thực tế; bài học không đặt sẵn một thời hạn hoặc SLA.

Sau thay đổi, so sánh với đường cơ sở bằng cùng định nghĩa và công bố khác biệt về phạm vi, loại phiếu, phiên bản hoặc dữ liệu thiếu. Nếu chỉ quan sát những lượt đã hoàn tất nhanh hơn trong khi hồ sơ lâu vẫn mở, chưa đủ để kết luận cả quy trình cải thiện.

Việc xem xét hiện trạng và thay đổi tối thiểu giúp BA chọn được mức can thiệp có căn cứ. Kết quả cần là một lựa chọn có điều kiện rõ, biết phần nào đã được chứng minh và biết bằng chứng nào có thể làm thay đổi quyết định.
