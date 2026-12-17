# Lập ma trận chênh lệch với bằng chứng và mức ảnh hưởng

Một danh sách “cần cải tiến” chưa đủ để quyết định phải thay đổi gì. BA cần chỉ ra trạng thái cần có, hiện trạng có bằng chứng, phần khác biệt và ảnh hưởng của phần khác biệt đó. Ma trận chênh lệch giúp tổ chức các thông tin này để bên nghiệp vụ và nhóm triển khai có thể kiểm tra, thảo luận ưu tiên và theo dõi cách khép chênh lệch.

Bài học dùng quy trình duyệt phiếu đề nghị chi làm tình huống xuyên suốt. Các nguồn quan sát, số liệu và đánh giá mức ảnh hưởng đều là dữ liệu giả lập của bài thực hành. Chúng không phải kết quả khảo sát thật hoặc một kết luận về toàn bộ hoạt động của doanh nghiệp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt chênh lệch được chứng minh với đề xuất tính năng hoặc câu hỏi còn mở.
- Viết một dòng ma trận có trạng thái đích, hiện trạng và bằng chứng liên kết.
- Đánh giá độ tin cậy theo chất lượng và phạm vi nguồn.
- Tách ảnh hưởng đã quan sát với rủi ro chưa xảy ra.
- Phân biệt mức ảnh hưởng, độ phổ biến và ưu tiên xử lý.
- Tính các chỉ số hỗ trợ mà không dùng sai mẫu số.
- Chuyển chênh lệch thành việc xác minh, yêu cầu và tiêu chí khép có thể đối chiếu.

## 2. Chênh lệch phải có hai vế so sánh

Một phát biểu chênh lệch có cấu trúc:

```text
Trong phạm vi xác định,
trạng thái cần có là X,
bằng chứng cho thấy hiện trạng là Y,
nên phần chưa đáp ứng là Z.
```

Ví dụ:

> Với phiếu đủ điều kiện có số tiền đúng 20.000.000 đồng, cấp phải được chọn là giám đốc. Trong bản ghi P02 của mẫu thực hành, lần phân công đầu là trưởng bộ phận. Chênh lệch là định tuyến sai tại đúng ngưỡng trong trường hợp đã quan sát.

Phát biểu này có thể kiểm tra lại. Nó không khẳng định mọi phiếu đúng 20 triệu đều sai, cũng chưa kết luận nguyên nhân là cấu hình điều kiện.

### 2.1. Những phát biểu chưa đủ thành một chênh lệch

| Phát biểu | Vấn đề | Cần bổ sung |
|---|---|---|
| “Cần dashboard” | Đang nêu một giải pháp | Thiếu thông tin gì, ảnh hưởng đến quyết định nào? |
| “Quy trình chậm” | Chưa có ranh giới hoặc tiêu chí đích | Mốc đo, dữ liệu, mục tiêu được xác nhận |
| “Không có lịch sử” | Có thể mới kiểm tra một màn hình | Nguồn đã kiểm tra và khả năng truy xuất ở nơi khác |
| “Nhân viên không làm đúng” | Đánh giá con người thay cho hành vi có bằng chứng | Trường hợp, dữ liệu, quy tắc và thao tác cụ thể |
| “Hệ thống không hỗ trợ” | Chưa rõ tính năng, cấu hình hay quyền sử dụng | Kịch bản, môi trường, vai trò và kết quả thử |

Ma trận không nên trở thành danh sách giải pháp mua sắm hoặc tính năng yêu thích. Cùng một chênh lệch có thể có nhiều cách xử lý sau khi đã hiểu nguyên nhân.

## 3. Xác định trạng thái đích có căn cứ

Trạng thái đích có thể đến từ quy tắc nghiệp vụ, kết quả kinh doanh đã chốt, yêu cầu đã được xác nhận hoặc thiết kế To-Be có phạm vi rõ. Mỗi loại cần được ghi đúng tình trạng.

| Loại căn cứ | Cách ghi |
|---|---|
| Quy tắc bắt buộc đã được cung cấp | Dùng trực tiếp để đối chiếu |
| Mục tiêu đề xuất chưa xác nhận | Ghi là đề xuất, chưa dùng để tuyên bố không đạt |
| Giả định mô hình hóa | Nêu rõ và xác minh khi ảnh hưởng đến kết luận |
| Mong muốn của một bên | Ghi người nêu và việc cần xác nhận |
| Nội dung chưa có dữ kiện | Giữ thành câu hỏi mở, không tự điền một chính sách |

### Quy tắc bắt buộc trong bài

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Số tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Phân công đúng cấp chưa đồng nghĩa khoản chi đã được chấp thuận. Dữ kiện không có SLA, danh mục chứng từ, quy tắc tự duyệt hoặc ủy quyền. Không tự dùng các nội dung đó làm tiêu chí chấm hiện trạng.

## 4. Thiết kế cấu trúc ma trận

Một ma trận thực hành có thể gồm:

| Nhóm thông tin | Trường đề xuất |
|---|---|
| Nhận biết | Mã chênh lệch, phạm vi, lĩnh vực |
| Căn cứ đích | Quy tắc/yêu cầu, trạng thái cần có |
| Hiện trạng | Hành vi hoặc dữ liệu đang được quan sát |
| Bằng chứng | Mã nguồn, thời điểm, môi trường/phiên bản, mẫu |
| Chênh lệch | Phần cụ thể chưa đáp ứng |
| Ảnh hưởng | Đã quan sát, rủi ro tiềm tàng, đối tượng bị tác động |
| Mức đánh giá | Mức ảnh hưởng, độ tin cậy, tình trạng kết luận |
| Theo dõi | Việc tiếp theo, người phụ trách, phụ thuộc, tiêu chí khép |

Không bắt buộc nhồi toàn bộ vào một bảng quá rộng. Có thể tách bảng lõi và bảng ảnh hưởng/theo dõi, giữ liên kết bằng mã chênh lệch.

Một dòng nên tập trung vào một vấn đề có thể xác minh và khép. Nếu ghi “kiểm tra đầu vào, định tuyến, báo cáo và giao diện đều chưa tốt” trong một dòng, người đọc khó biết cần bằng chứng nào và khi nào hoàn tất.

Cũng không tách một hiện tượng thành quá nhiều dòng trùng ý để làm số lượng chênh lệch có vẻ lớn. Các vấn đề liên quan nên được liên kết, không cộng dồn tác động máy móc.

## 5. Quản lý bằng chứng bằng mã và phạm vi

### 5.1. Bằng chứng cần cho phép người khác kiểm tra lại

Thông tin nguồn nên cho biết:

- Được thu thập bằng cách nào.
- Phạm vi đối tượng và thời gian.
- Môi trường hoặc phiên bản liên quan.
- Vai trò có quyền nhìn thấy dữ liệu.
- Điều quan sát được.
- Giới hạn hoặc phần chưa có.

Một ảnh chụp trạng thái cuối có thể chứng minh trạng thái đang hiển thị, chưa chứng minh toàn bộ lịch sử trước đó. Một lời phỏng vấn giúp hiểu cách làm và giả thuyết, nhưng chưa thay thế bản ghi thực hiện khi cần kết luận về một giao dịch.

### 5.2. Danh mục bằng chứng giả lập

Bài giả định phiên bản hiện hành trong môi trường học tập có mã **B0**. Các nguồn sau được cung cấp ngay trong bài, không cần tìm tài liệu bên ngoài.

| Mã | Nguồn và phạm vi | Kết quả quan sát | Giới hạn |
|---|---|---|---|
| EV-01 | Ba thử nghiệm có kiểm soát trên B0 | Các giá trị 0, -1.000 và 19.500.000,5 đồng đều được cho qua bước chọn cấp | Chứng minh ba đường thử sai; không xác định tần suất lỗi trong vận hành |
| EV-02 | Chuỗi sự kiện P06 trong mẫu | Phiếu 20 triệu thiếu chứng từ đã bị phân công giám đốc lúc 09:35 | Chỉ là một trường hợp trong mẫu, cần khảo sát cơ chế gây lỗi |
| EV-03 | Mẫu sáu phiếu và các mốc ở mục 6 | Có sai cấp lần đầu, phiếu đang chờ và thiếu mốc bắt đầu | Không đại diện toàn bộ doanh nghiệp; chưa có mục tiêu thời gian |
| EV-04 | Quan sát P02 trước/sau sửa và chức năng tra cứu đang được cung cấp | Sau sửa, màn hình tra cứu chỉ cho thấy cấp hiện tại; người phân tích chưa truy xuất được lần đầu từ chức năng đó | Chưa đủ để kết luận dữ liệu lịch sử đã bị xóa khỏi mọi nơi |
| EV-05 | Ý kiến trong buổi trao đổi giả lập | Một người đề nghị mọi phiếu nên chờ không quá 15 phút | Chưa được xác nhận là SLA hoặc mục tiêu chính thức; “mọi phiếu” khác chỉ tiêu trung bình |

EV-01 là thử nghiệm, EV-03 là một mẫu bản ghi. Không ghép số lần thử với số phiếu của mẫu rồi tính một tỷ lệ phổ biến chung.

Giá trị của bằng chứng không chỉ ở số lượng nguồn. Cần kiểm tra các nguồn có độc lập, cùng nói về một phiên bản và thật sự chứng minh điều đang kết luận không.

## 6. Dữ liệu để điền hiện trạng và chỉ số

Mọi thời điểm trong bảng cùng ngày, theo giờ lịch. Chốt lúc **10:00**. Số tiền và chứng từ được ghi theo thời điểm phân công lần đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp đầu | Phân công đầu | Bắt đầu xem xét |
|---|---:|---|---|---|---|
| P01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| P03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| P04 | 15.000.000 | Đủ | Trưởng bộ phận | 09:20 | Chưa bắt đầu tại 10:00 |
| P05 | 21.000.000 | Đủ | Giám đốc | 09:30 | Đã bắt đầu, thiếu thời điểm |
| P06 | 20.000.000 | Thiếu | Giám đốc | 09:35 | Chưa bắt đầu tại 10:00 |

P02 được sửa sang giám đốc lúc 09:15, trước khi người duyệt thực tế bắt đầu lúc 09:25. Bằng chứng về cấp đầu được ghi nhận ở thời điểm trước sửa; chức năng tra cứu hiện tại trong EV-04 chưa cho người phân tích truy lại được cấp đầu.

Các mã phiếu khác nhau là trường hợp độc lập. Phiếu gửi lại hoặc sửa phân công vẫn giữ cùng mã, không tạo đơn vị mới cho mẫu số.

### 6.1. Quy ước đo

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ. Sửa cấp sau đó không xóa lỗi lần đầu. Phiếu chưa đủ điều kiện đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số sai cấp này.

Phiếu chưa bắt đầu báo tuổi hàng đợi tại chốt, không dùng 0 làm khoảng chờ kết thúc. Đã bắt đầu nhưng thiếu mốc là thiếu dữ liệu. Mốc hoàn tất quyết định không thay mốc bắt đầu. Thời gian bổ sung chứng từ ngoài hàng đợi cần phép đo riêng nếu muốn phân tích.

Mẫu số bằng 0 khiến tỷ lệ chưa xác định, không tự ghi 0%.

### 6.2. Chỉ số từ mẫu

P01 đến P05 là năm phiếu đủ điều kiện đã phân công. P02 sai ở lần đầu:

```text
Tỷ lệ sai cấp trong nhóm đủ điều kiện của mẫu
  = 1 / 5 × 100% = 20%
```

P06 là lỗi đầu vào, không đưa vào tử số hoặc mẫu số trên.

Chờ có đủ hai mốc:

| Phiếu | Chờ |
|---|---:|
| P01 | 10 phút |
| P02 | 20 phút |
| P03 | 30 phút |

Trung bình trên ba phiếu là **20 phút**. P04 có tuổi hàng đợi **40 phút** tại 10:00. P05 đã bắt đầu nhưng thiếu mốc.

Trong bốn phiếu đủ điều kiện đã bắt đầu P01, P02, P03, P05, có ba phiếu đủ mốc để tính chờ: **3/4 = 75%**. Đây là độ đầy đủ dữ liệu trên nhóm đã bắt đầu của mẫu, không phải tỷ lệ sai cấp hoặc tỷ lệ hoàn thành.

Không có mục tiêu thời gian được xác nhận nên chưa thể kết luận trung bình 20 phút hoặc tuổi 40 phút là vi phạm SLA.

## 7. Ma trận chênh lệch minh họa

### 7.1. Bảng lõi

| Mã | Trạng thái cần có | Hiện trạng có bằng chứng | Chênh lệch cụ thể | Bằng chứng | Tình trạng kết luận |
|---|---|---|---|---|---|
| G01 | Số tiền phải nguyên dương và được kiểm tra trước khi chọn cấp | Ba giá trị không hợp lệ trong thử nghiệm vẫn được đi tiếp | Kiểm soát số tiền chưa chặn đúng các trường hợp đã thử | EV-01 | Đã chứng minh trong phạm vi thử |
| G02 | Phiếu thiếu chứng từ được bổ sung trước khi chọn/phân công cấp | P06 thiếu chứng từ đã phân công giám đốc | Đường đi cho phép vượt điều kiện chứng từ trong trường hợp đã quan sát | EV-02, EV-03 | Đã chứng minh trong mẫu |
| G03 | Phiếu đủ điều kiện từ 20 triệu thuộc giám đốc | P02 đúng 20 triệu được phân công đầu cho trưởng bộ phận | Định tuyến sai tại đúng ngưỡng ở P02 | EV-03 | Đã chứng minh trong mẫu |
| G04 | Có thể đo chờ bằng phân công và bắt đầu thực tế | P05 đã bắt đầu nhưng thiếu thời điểm | Thiếu dữ liệu để tính chờ cho một trường hợp đã bắt đầu | EV-03 | Đã chứng minh về dữ liệu mẫu |
| G05 | Có thể truy lại lần phân công đầu để đối chiếu sai cấp | Tra cứu được cung cấp chỉ hiện cấp mới của P02 | Khả năng truy xuất lần đầu qua chức năng đang có chưa đáp ứng nhu cầu phân tích | EV-04 | Đã thấy giới hạn truy xuất; nguồn lưu khác cần xác minh |

G05 không được đổi thành phát biểu “toàn bộ lịch sử bị xóa” vì EV-04 chưa chứng minh điều đó. Nếu sau này tìm được nguồn lịch sử phù hợp, chênh lệch có thể chuyển từ thiếu dữ liệu sang thiếu quyền truy cập, chức năng hoặc hướng dẫn khai thác.

Câu hỏi “chờ phải dưới 15 phút hay không” được giữ riêng, chưa thêm thành G06 về hiệu suất vì trạng thái đích chưa được xác nhận.

### 7.2. Bảng ảnh hưởng và việc tiếp theo

Các mức dưới đây là **đánh giá sơ bộ của bài thực hành**, cần hiệu chỉnh theo phạm vi và hệ quả thực tế.

| Mã | Ảnh hưởng đã quan sát | Rủi ro hoặc giới hạn | Mức ảnh hưởng đề xuất | Việc tiếp theo |
|---|---|---|---|---|
| G01 | Ba đầu vào không hợp lệ vượt kiểm tra trong thử | Có thể tạo phân công dựa trên dữ liệu không đạt; chưa có bằng chứng khoản chi đã được thực hiện | Cao về kiểm soát đầu vào | Xác minh cơ chế kiểm tra và mọi đường nhận đầu vào liên quan |
| G02 | Một phiếu chưa đủ điều kiện đã vào phân công | Có thể phát sinh việc duyệt quá sớm và chuyển trả; chưa định lượng tác động ngoài mẫu | Cao về thứ tự kiểm soát | Lần theo điểm tạo cấp và căn cứ chứng từ |
| G03 | Một phân công đầu sai, đã phải sửa | Có nguy cơ quyết định sai thẩm quyền nếu không phát hiện; chưa chứng minh quyết định sai đã xảy ra | Cao về thẩm quyền | Kiểm tra điều kiện ngưỡng, dữ liệu và nguồn phân công |
| G04 | Một trong bốn phiếu đủ điều kiện đã bắt đầu không tính được chờ | Phân tích thời gian có thể lệch nếu bỏ trường hợp thiếu dữ liệu | Vừa về khả năng quan sát trong mẫu | Xác định cách ghi nhận bắt đầu và nguồn có thể bổ sung |
| G05 | Người phân tích chưa truy lại cấp đầu qua chức năng đang có | Báo cáo sai cấp có thể bị thiếu nếu chỉ dùng trạng thái mới | Vừa, phụ thuộc khả năng nguồn khác | Khảo sát nguồn lịch sử, quyền truy xuất và quy trình sửa |

Mức “cao” không có nghĩa đã có thiệt hại tài chính lớn. Nó diễn đạt ảnh hưởng đến điều kiện bắt buộc trong phạm vi thiết kế. Báo cáo phải giữ nguyên giới hạn bằng chứng.

## 8. Đánh giá ảnh hưởng theo nhiều chiều

Có thể dùng các chiều sau khi phù hợp:

| Chiều ảnh hưởng | Câu hỏi |
|---|---|
| Kết quả nghiệp vụ | Có làm quyết định không đúng hoặc không thể hoàn thành không? |
| Kiểm soát và thẩm quyền | Có vượt điều kiện bắt buộc hoặc đến sai nơi quyết định không? |
| Thời gian và công sức | Có phát sinh chờ, kiểm tra lại hoặc điều phối không? |
| Người dùng | Có gây khó hiểu, gửi lại hoặc mất khả năng theo dõi không? |
| Dữ liệu và truy vết | Có thể giải thích kết quả và đo chỉ số không? |
| Phạm vi tác động | Một đường thử, một nhóm phiếu hay nhiều đơn vị bị ảnh hưởng? |

Tách **mức độ hệ quả** khỏi **tần suất**. Một sự kiện hiếm có thể có hệ quả quan trọng. Một lỗi phổ biến cũng không tự có cùng mức ảnh hưởng với lỗi sai thẩm quyền.

Nếu chỉ có một mẫu nhỏ hoặc thử nghiệm có chủ đích, độ phổ biến còn chưa biết. Không dùng 1/5 trong mẫu để dự báo chắc chắn 20% mọi phiếu của doanh nghiệp.

### 8.1. Phân biệt tác động đã thấy và tác động có thể xảy ra

Với P02, đã quan sát thấy phân công sai và sửa sau 10 phút. Chưa có đủ dữ liệu để nói toàn bộ 10 phút đó chắc chắn có thể tiết kiệm được nếu sửa thiết kế, hoặc quyết định cuối đã sai thẩm quyền.

Với G04, đã thấy một dấu thời gian thiếu. Có thể trung bình bị lệch khi chỉ dùng ba bản ghi đầy đủ, nhưng chưa biết chờ thật của P05 là bao nhiêu. Không tự thêm một giá trị để “bù” mẫu.

Không quy mọi rủi ro thành số tiền nếu chưa có căn cứ về sự kiện, xác suất và tác động. Bài không cung cấp dữ liệu để tính tổn thất tài chính.

### 8.2. Tránh đếm trùng ảnh hưởng

G03 và G05 cùng liên quan P02 nhưng nói về hai vấn đề: chọn sai và khó truy lại lịch sử. Nếu định lượng công sức sửa hoặc điều tra, phải xác định phần nào trùng nhau.

G01 và G02 có thể cùng xuất phát từ một cơ chế bỏ qua điều kiện, nhưng nguyên nhân chung mới là giả thuyết. Có thể giữ hai kiểm soát cần đạt, liên kết để điều tra chung, không mặc định là hai dự án độc lập.

## 9. Độ tin cậy và tình trạng của chênh lệch

Một cách phân loại thực hành:

| Mức | Điều kiện điển hình | Cách dùng |
|---|---|---|
| Có bằng chứng trực tiếp trong phạm vi rõ | Dữ liệu, sự kiện hoặc thử nghiệm tái hiện đúng trường hợp | Kết luận về phạm vi đó, giữ giới hạn khái quát |
| Có chỉ dấu nhưng cần kiểm chứng thêm | Phỏng vấn phù hợp một phần với quan sát, thiếu căn cứ quyết định | Ghi giả thuyết và việc xác minh |
| Chưa đủ căn cứ | Chưa có nguồn, nguồn mâu thuẫn hoặc chưa rõ trạng thái đích | Không khẳng định đã có chênh lệch |

Độ tin cậy không thay thế mức ảnh hưởng. Một rủi ro có thể nghiêm trọng nhưng bằng chứng hiện còn yếu; việc ưu tiên lúc đó có thể là xác minh nhanh, chưa phải quyết định ngay một giải pháp lớn.

Một dòng ma trận có thể chuyển qua các tình trạng: đề xuất, cần xác minh, đã xác nhận trong phạm vi, đang xử lý, chờ kiểm chứng lại, đã khép. Đây là quy ước theo dõi nội dung phân tích, không phải trạng thái kỹ thuật của tài liệu bài học.

Không đánh dấu khép chỉ vì đã có người nhận việc hoặc đã viết yêu cầu. Cần bằng chứng tiêu chí đích đã được đáp ứng trong phạm vi đã thống nhất.

## 10. Phân biệt ảnh hưởng và ưu tiên xử lý

Ưu tiên là quyết định làm gì trước, có thể xét:

- Mức ảnh hưởng đến điều kiện bắt buộc.
- Khả năng tiếp tục phát sinh.
- Phạm vi và độ khẩn của kết quả kinh doanh.
- Độ tin cậy của phát hiện.
- Phụ thuộc giữa các việc.
- Nỗ lực, nguồn lực và tính khả thi đã được ước lượng.
- Biện pháp đang có để phát hiện hoặc hạn chế tác động.

Chưa có ước lượng không nên tự điền “dễ” hoặc “khó”. Chưa có dữ liệu tần suất không nên tự chấm xác suất thấp.

Trong bài, có thể đề xuất ưu tiên xác minh và xử lý các kiểm soát G01–G03 vì gắn trực tiếp quy tắc bắt buộc. G04–G05 giúp đo và truy vết; cần xem phụ thuộc để thực hiện cùng phần sửa phù hợp. Đây là hướng thảo luận, chưa phải một lịch triển khai đã được phê duyệt.

Không nhất thiết chờ mọi dữ liệu hoàn hảo mới ghi nhận một sai lệch đã rõ. Cũng không dùng cảm giác cấp bách để bỏ qua việc xác định phạm vi và căn cứ.

## 11. Chuyển ma trận thành hành động có thể kiểm chứng

| Chênh lệch | Hướng hành động minh họa | Tiêu chí khép đề xuất |
|---|---|---|
| G01 | Làm rõ và sửa kiểm tra đầu vào | Số 0, âm và thập phân bị chặn trước chọn cấp, không làm tròn; số nguyên dương được xử lý tiếp đúng điều kiện |
| G02 | Giữ điều kiện chứng từ trước điểm chọn cấp | Phiếu số tiền hợp lệ nhưng thiếu chứng từ được bổ sung, chưa có cấp được chọn hoặc phân công |
| G03 | Kiểm tra ngưỡng và cách định tuyến | 19.999.999 đồng đủ chứng từ đến trưởng bộ phận; đúng 20 triệu đến giám đốc |
| G04 | Làm rõ nguồn ghi mốc bắt đầu | Phân biệt chưa bắt đầu và thiếu dữ liệu; có thể tính lại chờ từ mốc thực tế trong các ca kiểm tra |
| G05 | Cung cấp cách truy xuất lịch sử phù hợp | Sau sửa vẫn truy được cấp đầu, thời điểm, bản sửa và căn cứ, không chỉ thấy cấp hiện tại |

Các hướng trên chưa quyết định công nghệ cụ thể. Ví dụ, G05 có thể được giải quyết bằng khai thác nguồn đang có, điều chỉnh quyền hoặc thêm chức năng, tùy kết quả xác minh.

Sau sửa cần dùng lại trường hợp liên quan và các ca biên. Nếu sửa G03, kiểm tra cả dưới ngưỡng, đúng ngưỡng và hồ sơ thiếu chứng từ. Đúng ngưỡng không làm mất điều kiện trước đó.

### Câu hỏi mở cần giữ riêng

| Mã | Câu hỏi | Việc cần làm |
|---|---|---|
| Q01 | Mục tiêu thời gian chờ là gì, theo trung bình hay từng phiếu? | Người có thẩm quyền xác nhận chỉ số, phạm vi, lịch và mức mục tiêu |
| Q02 | Lịch sử P02 có ở nguồn khác không? | Người quản lý dữ liệu/nhóm triển khai xác minh nguồn và cách truy xuất |
| Q03 | EV-01 xảy ra qua những đường nhận dữ liệu nào? | Kiểm tra phạm vi đầu vào, cấu hình và phiên bản |
| Q04 | Tần suất các lỗi trong quần thể là bao nhiêu? | Thiết kế mẫu và dữ liệu phù hợp, không suy từ thử nghiệm có chủ đích |

## 12. Thực hành

Phần này chỉ chứa đề bài. Hãy tự hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Viết ba dòng ma trận

Dùng EV-01, EV-02 và P02 trong EV-03.

Với mỗi dòng, ghi:

1. Trạng thái đích và nguồn quy tắc.
2. Hiện trạng có bằng chứng.
3. Chênh lệch ngắn gọn, đúng phạm vi.
4. Ảnh hưởng đã quan sát và rủi ro cần phân biệt.
5. Việc xác minh hoặc xử lý tiếp.
6. Một tiêu chí khép.

Không viết sẵn “cần mua phần mềm” làm chênh lệch.

### Bài 2. Tính và diễn giải chỉ số

Dùng dữ liệu sáu phiếu:

1. Tính tỷ lệ sai cấp với đúng mẫu số.
2. Tính chờ trung bình trên nhóm đủ dữ liệu.
3. Báo tuổi hàng đợi và dữ liệu thiếu.
4. Tính độ đầy đủ mốc bắt đầu trong nhóm đủ điều kiện đã bắt đầu.
5. Nêu vì sao các mẫu số khác nhau.
6. Nêu có thể kết luận không đạt mục tiêu chờ từ EV-05 hay không.

### Bài 3. Đánh giá phát biểu

Đánh giá các câu sau, sửa lại theo bằng chứng:

- A: “20% mọi phiếu của doanh nghiệp bị sai cấp.”
- B: “P05 thiếu mốc nên chắc chưa bắt đầu.”
- C: “P02 sau sửa hiển thị giám đốc nên không còn chênh lệch.”
- D: “Không thấy lịch sử trên màn hình chứng minh dữ liệu đã bị xóa.”
- E: “Một người muốn chờ dưới 15 phút, hiện trung bình 20 phút nên gap là 5 phút.”
- F: “G03 và G05 liên quan cùng phiếu nên chỉ được giữ một dòng.”
- G: “G01 có ảnh hưởng cao nên đã chứng minh doanh nghiệp bị thiệt hại tài chính lớn.”

### Bài 4. Đề xuất ưu tiên có điều kiện

Chọn ba việc tiếp theo từ G01–G05 và Q01–Q04.

Với mỗi việc, nêu:

- Căn cứ ưu tiên.
- Người/vai trò cần tham gia.
- Dữ liệu còn thiếu.
- Phụ thuộc với việc khác.
- Kết quả cần có trước khi chuyển sang bước tiếp.

Không tự đặt chi phí, thời hạn hoặc xác suất khi chưa có dữ kiện.

## 13. Tự đối chiếu

### Đối chiếu Bài 1

Có thể dùng G01–G03 làm mẫu. Điểm quan trọng là giữ khác biệt giữa quan sát và khái quát:

- EV-01 chứng minh ba đầu vào không hợp lệ được đi tiếp trong các lần thử B0, chưa chứng minh tần suất chung.
- P06 chứng minh một trường hợp vượt điều kiện chứng từ, không chỉ là sai tên cấp.
- P02 chứng minh sai ở lần phân công đầu tại đúng ngưỡng, dù đã sửa.

Tiêu chí khép phải kiểm tra hành vi đích, không chỉ xác nhận “đã có tính năng”. Với G02, phiếu 20 triệu thiếu chứng từ vẫn chưa chọn cấp; với G03, đúng 20 triệu và đủ chứng từ mới đến giám đốc.

Ảnh hưởng đã thấy là đầu vào vượt kiểm soát, phân công sớm hoặc phải sửa cấp. Rủi ro là có thể đi tới xử lý không hợp lệ; chưa được trình bày như một thiệt hại đã xảy ra.

### Đối chiếu Bài 2

P01–P05 đủ điều kiện đã phân công, P02 sai lần đầu:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

P06 chưa đủ chứng từ nhưng đã phân công là lỗi đầu vào riêng. P05 vẫn thuộc mẫu số sai cấp vì đã có đủ dữ liệu về điều kiện và cấp đầu; thiếu mốc bắt đầu không làm mất những thông tin đó.

P01, P02, P03 có chờ lần lượt 10, 20, 30 phút:

```text
Chờ trung bình của nhóm đủ hai mốc = (10 + 20 + 30) / 3 = 20 phút
```

P04 đang chờ 40 phút tại chốt. P05 đã bắt đầu nhưng thiếu thời điểm, không tính bằng 0 hoặc coi là chưa bắt đầu.

Bốn phiếu đủ điều kiện đã bắt đầu là P01, P02, P03, P05; ba có mốc đủ:

```text
Độ đầy đủ dữ liệu tính chờ trong nhóm đã bắt đầu
  = 3 / 4 × 100% = 75%
```

Mẫu số 5 của sai cấp xét phiếu đủ điều kiện đã phân công. Mẫu số 3 của trung bình xét phiếu có đủ hai mốc. Mẫu số 4 của độ đầy đủ xét phiếu đã bắt đầu. Không dùng chung một mẫu số cho các câu hỏi khác nhau.

EV-05 chưa xác nhận mục tiêu. Hơn nữa, “mọi phiếu không quá 15 phút” là tiêu chí từng phiếu, khác “trung bình không quá 15 phút”. Chưa đủ căn cứ ghi chênh lệch hiệu suất 5 phút.

### Đối chiếu Bài 3

A khái quát quá phạm vi. Viết “20% trong năm phiếu đủ điều kiện đã phân công của mẫu có sai cấp lần đầu”.

B trái dữ kiện: P05 đã bắt đầu nhưng thiếu thời điểm. Đây là chênh lệch ghi nhận, chưa phải bằng chứng chưa xử lý.

C bỏ qua lần phân công đầu. Việc sửa là một phần khôi phục, không xóa sai lệch ban đầu hoặc tác động điều phối.

D vượt quá bằng chứng. Hiện chỉ biết người phân tích chưa truy xuất được lịch sử qua chức năng đã xem; cần xác minh nguồn khác.

E dùng đề xuất chưa xác nhận và so hai loại chỉ tiêu khác nhau. Giữ Q01 để làm rõ trước khi tính delta.

F không đúng. Hai dòng có thể phản ánh hai điều kiện khác nhau, nhưng phải liên kết và tránh đếm trùng ảnh hưởng.

G biến mức đánh giá rủi ro thành thiệt hại đã xảy ra. Mức cao trong bài gắn với kiểm soát đầu vào, không có dữ liệu tính thiệt hại tài chính.

### Đối chiếu Bài 4

Một phương án hợp lý là:

| Việc | Căn cứ | Kết quả cần có |
|---|---|---|
| Xác minh và xử lý G01/G02 tại điểm kiểm tra đầu vào | Đã có bằng chứng vượt điều kiện bắt buộc | Xác định các đường bị ảnh hưởng và hành vi sửa có thể kiểm chứng |
| Xác minh G03 và liên kết G05/Q02 | Có sai cấp, cần biết cơ chế và giữ lịch sử | Điều kiện ngưỡng đúng và cách truy lại lần đầu |
| Làm rõ G04 và Q01 | Cần dữ liệu đáng tin và mục tiêu hợp lệ để đánh giá hiệu suất | Nguồn mốc bắt đầu, định nghĩa chỉ số và mục tiêu được xác nhận |

Người có thẩm quyền nghiệp vụ xác nhận tiêu chí; nhóm triển khai và dữ liệu xác minh hành vi/nguồn; BA liên kết kết quả và bằng chứng. Thứ tự có thể khác nếu có thêm thông tin về phạm vi hoặc phụ thuộc. Cần trình bày lý do, không chỉ ghi một nhãn “ưu tiên cao”.

## 14. Duy trì ma trận khi thông tin thay đổi

Ma trận là hồ sơ phân tích có phiên bản. Khi thêm bằng chứng, sửa trạng thái đích hoặc khép một dòng, cần giữ nguồn và lý do thay đổi.

Nếu phát hiện nguyên nhân chung, có thể gom các hành động xử lý nhưng vẫn truy được từng điều kiện cần đáp ứng. Nếu chứng minh một giả định ban đầu sai, cập nhật hoặc đóng phát hiện với lý do, không giữ nó như một sự thật để bảo vệ đề xuất cũ.

Một ma trận hữu ích cho phép người đọc trả lời: chênh lệch nào đã có bằng chứng, ảnh hưởng nào đã thấy, phần nào còn chưa biết và cần làm gì để đi đến kết luận. Từ đó, phân tích chênh lệch trở thành căn cứ cho yêu cầu, ưu tiên và đánh giá sau thay đổi.
