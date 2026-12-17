# Quản lý phiên bản, ngày hiệu lực và lịch sử thay đổi quy tắc

Một quy tắc được sửa trong tài liệu không có nghĩa phần đang chạy đã đổi. Một mô hình đã được triển khai cũng chưa chắc đã đến thời điểm được phép áp dụng. Khi cần giải thích một quyết định cũ, dùng “bản mới nhất” có thể tạo kết quả khác với căn cứ và dữ liệu của lần thực hiện đó.

BA cần phân biệt phiên bản nội dung nghiệp vụ, phiên bản mô hình, thời điểm có hiệu lực, thời điểm triển khai và phiên bản dữ liệu đầu vào. Quản lý những thông tin này giúp thay đổi có phạm vi rõ, truy lại quyết định và tránh ghi đè lịch sử.

Bài học sử dụng duyệt phiếu đề nghị chi. Tên phiên bản, mốc thời gian và cơ chế lựa chọn là **dữ liệu giả lập để thực hành**, không phải lịch triển khai hoặc chính sách đã có của doanh nghiệp. Ngưỡng duyệt trong mọi phiên bản minh họa vẫn là 20.000.000 đồng.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt các loại phiên bản và thời điểm liên quan.
- Mô tả phạm vi hiệu lực không chồng lấn hoặc bỏ trống ngoài ý định.
- Xác định sự kiện làm căn cứ chọn phiên bản.
- Thiết kế xử lý phiếu đang mở, yêu cầu đến muộn và đánh giá lại.
- Giữ lịch sử thay đổi và liên kết đến dữ liệu của từng lần quyết định.
- Phân biệt phát lại lịch sử, tính thử theo bản mới và tạo quyết định mới.
- Đánh giá quay lại phiên bản trước mà không tự sửa các tác động đã xảy ra.
- Giữ phép đo thời gian chờ và sai cấp nhất quán khi có sửa phân công.

## 2. Căn cứ nghiệp vụ của bài

### 2.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc phân công không đồng nghĩa chấp thuận khoản chi. Bài chưa có SLA, danh mục chứng từ, ủy quyền hoặc chính sách tự duyệt.

Không tự thay ngưỡng để tạo một ví dụ phiên bản mới. Những thay đổi có thể có trong tương lai phải được người có thẩm quyền xác nhận; bài này chưa ban hành thay đổi như vậy.

### 2.2. Giả định tổ chức

- Người đề nghị sửa/bổ sung; kế toán xác nhận đầu vào và điều phối.
- Hệ thống có thể hỗ trợ đánh giá và phân công.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Mỗi phiếu, lần gửi và lần đánh giá có định danh liên kết.
- Phạm vi kết thúc ở quyết định của cấp phù hợp, chưa gồm thanh toán.

Các giả định làm rõ mô hình thực hành. Khi áp dụng thật, cần xác nhận vai trò quản trị và cơ chế phiên bản của tổ chức.

## 3. Những phiên bản khác nhau không nên dùng chung một tên

| Loại | Ví dụ giả lập | Ý nghĩa |
|---|---|---|
| Nội dung quy tắc nghiệp vụ | BR-TIER, revision 1 | Phát biểu được dùng làm căn cứ về điều kiện và ngưỡng |
| Mô hình quyết định | TIER-1.0, TIER-1.1 | Logic, cấu trúc và metadata của mô hình |
| Bản triển khai | DEP-101, DEP-102 | Bản được đưa vào môi trường cụ thể |
| Hợp đồng dữ liệu | CONTRACT-1 | Tên, kiểu, đơn vị và nghĩa đầu vào/đầu ra |
| Phiên bản phiếu | PC-20, lần gửi 1 hoặc 2 | Dữ liệu cụ thể được đánh giá |
| Lần đánh giá | EVAL-001, EVAL-002 | Một lần dùng mô hình trên dữ liệu |
| Lần phân công | ASSIGN-001 và các lần sửa | Tác động đưa công việc đến vai trò nhận |

Một mô hình có thể được triển khai nhiều lần hoặc ở nhiều môi trường. Một phiếu có thể được đánh giá nhiều lần. Không dùng một số “version = 2” mà không biết đang nói đến loại nào.

### 3.1. Phiên bản kỹ thuật không tự là thay đổi chính sách

TIER-1.1 có thể cải thiện cách ghi nhận định danh rule, nguồn và phiên bản, trong khi ngưỡng, điều kiện và đầu ra nghiệp vụ vẫn giữ nguyên.

Ngược lại, một sửa đổi nhỏ trong biểu thức từ > thành >= có thể tạo khác biệt ở đúng 20 triệu. Nếu căn cứ từ đầu đã là “từ 20 triệu”, đó là sửa lỗi hiện thực để khớp căn cứ, không phải tự động tạo một chính sách mới.

Cần ghi rõ nội dung thay đổi và lý do, không suy nghĩa từ cách đánh số major/minor nếu tổ chức chưa định nghĩa quy ước.

### 3.2. Kết quả giống nhau chưa xác định được phiên bản

Hai bản đều trả giám đốc cho 25 triệu. Chỉ nhìn đầu ra không biết bản nào đã chạy.

Muốn tái hiện cần định danh mô hình, bản triển khai và dữ liệu. Không đoán phiên bản từ vai trò cuối cùng.

## 4. Phân biệt các thời điểm

| Thời điểm | Câu hỏi trả lời |
|---|---|
| Soạn/cập nhật | Nội dung được ghi vào hồ sơ khi nào? |
| Xác nhận nội dung | Chủ thể có thẩm quyền xác nhận trong phạm vi nào, khi nào? |
| Công bố/cung cấp | Bản được đưa đến người hoặc hệ thống sử dụng khi nào? |
| Triển khai | Artifact/cấu hình được đưa vào môi trường khi nào? |
| Bắt đầu/kết thúc hiệu lực | Bản được phép áp dụng cho trường hợp thuộc phạm vi từ lúc nào? |
| Sự kiện chọn phiên bản | Ngày gửi, yêu cầu đánh giá hay sự kiện khác theo cơ chế đã xác nhận? |
| Thực tế xử lý | Thành phần đánh giá thực hiện lúc nào? |
| Ghi nhận | Kết quả hoặc sự kiện được lưu lúc nào? |

Ngày sửa tệp không tự là ngày có hiệu lực. Ngày triển khai cũng không tự là mốc lựa chọn nghiệp vụ.

Nếu tổ chức chỉ nói “áp dụng từ ngày 15” mà hệ thống cần chọn theo thời điểm trong ngày, phải làm rõ giờ, múi giờ và sự kiện làm căn cứ. Không tự chọn đầu ngày hoặc lúc triển khai.

### 4.1. Không cần biến tất cả thành một cột trạng thái

Một bản có thể:

- Đã xác nhận về nội dung.
- Đã triển khai để kiểm tra sẵn sàng.
- Chưa đến thời điểm hiệu lực cho các yêu cầu nghiệp vụ.

Một bản khác có thể hết hiệu lực với yêu cầu mới nhưng vẫn cần giữ để giải thích lịch sử.

Có thể quản lý riêng tình trạng nội dung, tình trạng phân phối và khoảng hiệu lực. Gọi chung “đang hoạt động” dễ che sự khác nhau giữa môi trường thử, môi trường vận hành và phạm vi thời gian.

## 5. Định nghĩa phạm vi hiệu lực

Một bản ghi hiệu lực cần gắn:

- Quyết định/quy tắc nào.
- Phạm vi nghiệp vụ và đối tượng.
- Điều kiện đầu vào.
- Khoảng thời gian.
- Sự kiện dùng để chọn thời gian đó.
- Mô hình/artifact tương ứng.
- Nguồn xác nhận và lịch sử sửa.

Trong bài, phạm vi là phiếu đề nghị chi theo đồng Việt Nam, sau khi số tiền nguyên dương và chứng từ đủ. Không tự áp dụng sang hoàn tiền, mua hàng hoặc nghiệp vụ khác chỉ vì cùng có số tiền.

### 5.1. Dùng khoảng có quy ước biên rõ

Một cách tổ chức đề xuất là khoảng nửa mở:

```text
[effectiveFrom, effectiveTo)

Gồm mốc bắt đầu.
Không gồm mốc kết thúc.
```

Nếu bản A kết thúc đúng lúc bản B bắt đầu, một sự kiện ở đúng mốc sẽ thuộc B. Không có hai bản cùng được chọn do cả hai đầu mút đều được tính.

Quy ước khoảng là lựa chọn thiết kế của bài, không phải yêu cầu mọi hệ thống phải dùng đúng tên trường hoặc cách lưu này.

### 5.2. Khoảng trống và giao nhau

| Cấu hình giả lập | Vấn đề |
|---|---|
| A kết thúc 08:59, B bắt đầu 09:00 | Có thể có khoảng không có bản phù hợp nếu hệ thống xử lý thời điểm chi tiết hơn phút |
| A và B đều có hiệu lực trên cùng phạm vi 09:00–10:00 | Có nhiều ứng viên, cần điều kiện lựa chọn đã được xác nhận |
| A kết thúc 09:00 không bao gồm, B bắt đầu 09:00 có bao gồm | Ranh giới rõ theo quy ước nửa mở |
| B có phạm vi chưa rõ, cơ chế mặc định chọn bản lớn nhất | Có nguy cơ dùng nhầm bản |

Không lấp khoảng trống bằng “bản mới nhất” khi chưa có quy tắc lựa chọn. Không giải quyết giao nhau bằng sắp xếp ngẫu nhiên.

Các bản có thể cùng tồn tại nếu có phạm vi khác nhau đã xác nhận, nhưng cần chứng minh cách phân định. Trong bài không có ngoại lệ kênh, bộ phận hoặc đơn vị khác được cung cấp.

## 6. Timeline phiên bản giả lập

### 6.1. Hai bản cùng giữ quy tắc 20 triệu

- TIER-1.0 xác định cấp theo quy tắc đã cho.
- TIER-1.1 giữ cùng điều kiện và đầu ra vai trò, bổ sung khả năng ghi nhận liên kết rule/phiên bản rõ hơn.
- Cả hai phải giữ số tiền nguyên dương, chứng từ đủ trước chọn cấp.
- Hợp đồng đầu ra nghiệp vụ vẫn là vai trò; metadata bổ sung phục vụ truy vết.

Lịch minh họa:

| Bản | Công bố | Triển khai | Hiệu lực chọn cho yêu cầu mới theo giả định |
|---|---|---|---|
| TIER-1.0 | Trước mốc đầu của bài | Đã sẵn sàng | Từ 01/12/2026 00:00 đến trước 15/12/2026 09:00 |
| TIER-1.1 | 14/12/2026 16:00 | 15/12/2026 08:30 | Từ 15/12/2026 09:00, chưa xác định mốc kết thúc |

Tất cả thời điểm dùng UTC+07:00. Các ngày giờ là dữ liệu giả lập, không mô tả một thay đổi thực tế.

TIER-1.1 có thể đã có trong môi trường lúc 08:30 nhưng chưa được chọn cho yêu cầu trước 09:00 theo lịch trên.

### 6.2. Sự kiện lựa chọn được giả định rõ

Bài chọn quy ước:

> Đối với một lần đánh giá mới, dùng thời điểm yêu cầu đánh giá đã được ghi nhận làm căn cứ chọn bản trong khoảng hiệu lực.

Tên trường đề xuất: evaluationRequestedAt.

Thời điểm thành phần bắt đầu xử lý hoặc thời điểm nhận phản hồi muộn không thay trường này. Khi đã chọn, lần đánh giá giữ định danh bản cụ thể để xử lý có thể tái hiện.

Đây là giả định thực hành. Tổ chức thực tế có thể chọn ngày gửi hoặc một sự kiện khác, nhưng phải xác nhận trước. Không áp dụng ngầm quy ước của bài cho mọi hệ thống.

### 6.3. Bảng chọn phiên bản

| evaluationRequestedAt | Bản theo quy ước |
|---|---|
| 15/12/2026 08:59:59 | TIER-1.0 |
| 15/12/2026 09:00:00 | TIER-1.1 |
| 15/12/2026 09:00:01 | TIER-1.1 |
| Chưa có/không đáng tin | Chưa đủ căn cứ chọn; cần làm rõ |

Không suy ngược thời điểm yêu cầu từ thời điểm hoàn tất. Không điền mốc hiện tại vào dữ liệu quá khứ bị thiếu.

Một biểu thức hoặc cơ chế lựa chọn cần kiểm tra cả phạm vi và biên, không chỉ so tên phiên bản.

## 7. Phiếu đang mở và yêu cầu đến muộn

### 7.1. Đang mở không có nghĩa tự đổi bản

Một phiếu đã được đánh giá bằng TIER-1.0 trước 09:00 có thể vẫn đang chờ xem xét lúc 09:10.

Theo quy ước bài, kết quả của lần đánh giá đó vẫn gắn TIER-1.0. Lịch hiệu lực mới chưa tự tạo lần đánh giá mới hoặc sửa phân công đã có.

Nếu nghiệp vụ muốn đánh giá lại phiếu đang mở, cần phạm vi, điều kiện và tác động được xác nhận. Không để cơ chế tải “bản mới nhất” âm thầm đổi kết quả giữa một lần xử lý.

### 7.2. Yêu cầu được xử lý muộn

Giả sử:

```text
Yêu cầu đánh giá: 08:59:58
Thành phần bắt đầu xử lý: 09:00:10
Kết quả ghi nhận: 09:00:12
```

Theo giả định evaluationRequestedAt, chọn TIER-1.0. Không lấy 09:00:10 để chuyển sang bản mới chỉ vì hàng đợi đã kéo dài.

Cần tin cậy nguồn thời điểm và giữ dấu vết. Nếu timestamp thiếu hoặc mâu thuẫn, làm rõ thay vì tự đoán theo bản thuận tiện.

### 7.3. Gửi lại dữ liệu khác với truyền lại cùng yêu cầu

- Người đề nghị sửa/bổ sung và gửi bản phiếu mới: có thể tạo một lần đánh giá mới sau kiểm tra đầu vào.
- Cùng yêu cầu đánh giá bị gửi lại do giao tiếp: cần liên kết với lần đánh giá cũ để tránh tự tạo một kết quả và tác động độc lập.
- Một yêu cầu đánh giá lại có chủ đích: cần định danh mới, lý do và quan hệ với kết quả trước.

Không gọi mọi lần nhận lại là một “phiên bản nghiệp vụ mới”. Cần phân biệt dữ liệu thay đổi, lần truyền và ý định đánh giá.

## 8. Thiết kế lịch sử thay đổi có thể giải thích

### 8.1. Bản ghi thay đổi

| Trường | Nội dung |
|---|---|
| changeId | Nhận biết thay đổi |
| ruleId/modelId | Nội dung bị ảnh hưởng |
| Bản trước/bản sau | Định danh cụ thể |
| Lý do | Thay nội dung, sửa hiện thực, chỉnh tài liệu hoặc bổ sung truy vết |
| Khác biệt | Điều kiện, đầu ra, hợp đồng, metadata và nơi dùng |
| Nguồn xác nhận | Chủ thể/căn cứ có thẩm quyền trong thực tế |
| Phạm vi và hiệu lực | Đối tượng, khoảng thời gian, sự kiện chọn |
| Phụ thuộc | Input, BPMN, báo cáo, quyền và cấu hình liên quan |
| Kiểm chứng | Ca mong đợi và bằng chứng khi thực sự chạy |
| Triển khai | Bản nào ở môi trường nào, từ khi nào |
| Theo dõi | Người phụ trách và phần còn lại |

Các tên trường là đề xuất. Chưa có người xác nhận cụ thể trong dữ kiện, nên không tự gán.

“Thay ngưỡng” khác “sửa toán tử để khớp ngưỡng đã có”. “Đổi nhãn” có thể khác “đổi tên biến dùng trong biểu thức”. Phải đọc nghĩa và nơi dùng, không chỉ số dòng được sửa.

### 8.2. Tránh ghi đè cùng mã bản

Nếu nội dung thay nhưng vẫn dùng cùng mã phiên bản, dữ liệu lịch sử có thể nói đã dùng TIER-1.0 mà không biết đó là nội dung trước hay sau.

Một cách quản trị đề xuất là giữ artifact đã phát hành có định danh ổn định và tạo bản mới khi nội dung đổi. Có thể dùng thông tin kiểm tra nội dung như mã băm nếu giải pháp chọn, nhưng mã băm không tự xác nhận thẩm quyền nghiệp vụ.

Không cần công nghệ phức tạp để bắt đầu; cần đủ thông tin để tìm đúng nội dung đã sử dụng.

### 8.3. Sửa lỗi hồ sơ cũng cần dấu vết

Nếu ngày hiệu lực bị nhập nhầm, cần giữ:

- Giá trị trước.
- Giá trị sau.
- Lý do sửa.
- Nguồn xác nhận.
- Thời điểm ghi nhận điều chỉnh.
- Những lần lựa chọn có thể bị ảnh hưởng.

Không sửa một mốc rồi coi lịch sử luôn như vậy. Cần đánh giá kết quả nào đã được tạo dựa trên thông tin sai và xử lý theo căn cứ.

Thời điểm nghiệp vụ được phép áp dụng và thời điểm tổ chức ghi nhận thông tin có thể khác nhau. Giữ cả hai giúp giải thích việc điều chỉnh, không tự cho phép hồi tố mọi thay đổi.

## 9. Hồ sơ của một lần áp dụng

Để giải thích quyết định, cần liên kết tối thiểu:

| Nhóm | Dữ liệu đề xuất |
|---|---|
| Đơn vị nghiệp vụ | Mã phiếu, lần gửi |
| Đầu vào | Số tiền, kết quả số tiền, chứng từ cùng phiên bản |
| Yêu cầu đánh giá | Mã lần, evaluationRequestedAt và nguồn |
| Lựa chọn bản | Quy tắc chọn, phạm vi, model/version được chọn |
| Thực thi | Bản triển khai, môi trường, thời điểm xử lý nếu cần |
| Kết quả | Trạng thái, cấp được trả, rule/căn cứ liên quan |
| Tác động | Phân công đầu, các lần sửa, người thực hiện |
| Quan hệ | Lần đánh giá lại hoặc bản ghi điều chỉnh liên quan |

Nếu logic dùng bảng tham chiếu ngoài, cần biết dữ liệu tham chiếu nào đã được dùng. Cùng artifact nhưng danh mục ngoài thay đổi có thể tạo kết quả khác.

Không nhất thiết lưu mọi tài liệu đầy đủ vào một bản ghi; có thể giữ tham chiếu đủ để truy lại theo thiết kế. Yêu cầu lưu trữ và quyền truy cập phải được tổ chức xác nhận.

### 9.1. Đầu vào cùng phiên bản

Một phiếu bản 1 có 19 triệu, bản 2 có 20 triệu. Kết quả chứng từ của bản 1 không tự chứng minh bản 2 đã đủ điều kiện.

Cần cơ chế xác nhận kết quả còn áp dụng hoặc kiểm tra lại theo hợp đồng. Trong bài, sau gửi lại kiểm tra bản hiện tại từ số tiền trước.

Không ghép amountVnd của bản 2 với cờ DU bản 1 rồi đánh giá cấp chỉ vì tên trường giống nhau.

### 9.2. Kết quả không đủ để suy nguồn

Đầu ra GIAM_DOC chưa cho biết TIER-1.0 hay TIER-1.1 đã được dùng, vì cả hai giữ ngưỡng 20 triệu.

Nếu lịch sử thiếu định danh bản, có thể tìm bằng chứng ở nguồn triển khai hoặc sự kiện liên quan. Nếu chưa tìm được, báo chưa đủ bằng chứng. Không tự gán phiên bản theo trạng thái hiện tại.

## 10. Phát lại, tính thử và đánh giá lại khác nhau

| Hoạt động | Dữ liệu/quy tắc | Mục đích | Tác động cần giữ rõ |
|---|---|---|---|
| Phát lại lịch sử | Đầu vào và bản đã dùng, cùng căn cứ tham chiếu cần thiết | Tái hiện kết quả cũ | Không tự tạo công việc mới |
| Tính thử theo bản khác | Snapshot cũ và một bản được chỉ định | So sánh tác động giả định | Kết quả thử, không thay lịch sử |
| Đánh giá lại nghiệp vụ | Dữ liệu được xác nhận và bản được phép dùng cho lần mới | Tạo kết quả mới theo yêu cầu | Có định danh, lý do và tác động được quản lý |
| Sửa ghi nhận | Bằng chứng về điều đã xảy ra | Điều chỉnh dữ liệu sai | Giữ bản trước và căn cứ sửa |

Không dùng kết quả tính thử hôm nay để tuyên bố một quyết định cũ đã sử dụng bản hôm nay.

Nếu phát lại khác kết quả lịch sử, cần điều tra dữ liệu, bản artifact, bảng tham chiếu, cấu hình và môi trường. Chưa thể kết luận ngay ai đã làm sai.

Nếu đầu vào hoặc bản cũ không tái hiện được, ghi giới hạn. Không tự tạo snapshot từ dữ liệu hiện tại rồi gọi là phát lại lịch sử.

### 10.1. Đánh giá lại không tự xóa quyết định trước

Một lần mới có thể xác định cấp khác vì dữ liệu đã đổi, dù quy tắc 20 triệu không đổi. Cần giữ:

- Kết quả cũ và căn cứ.
- Lý do đánh giá lại.
- Dữ liệu/lần gửi mới.
- Kết quả mới.
- Cách xử lý công việc đã tạo.

Không mặc định được hủy một công việc đang xem xét hoặc sửa quyết định đã hoàn tất. Những hành vi đó cần quy tắc và quyền phù hợp, chưa được cung cấp trong bài.

### 10.2. Sửa hiện thực không hợp thức hóa sai lệch cũ

Nếu bản lỗi dùng > 20 triệu còn nguồn từ đầu là >= 20 triệu, phiếu đúng ngưỡng từng đến trưởng bộ phận là sai theo căn cứ khi đó.

Phát hành một bản sửa không làm sự kiện cũ thành đúng. Cần giữ phát hiện, phạm vi ảnh hưởng và cách xử lý phù hợp. Không đổi ngày hiệu lực hoặc tên bản để báo cáo không còn lỗi.

## 11. Quay lại bản trước cần xem cả hiệu lực và tác động

Quay lại artifact trước có thể giúp khôi phục khả năng tính toán, nhưng cần hỏi:

- Bản đó có còn đúng căn cứ nghiệp vụ đang áp dụng không?
- Hợp đồng dữ liệu/đầu ra có còn tương thích không?
- Quy tắc chọn phiên bản có bị mâu thuẫn với artifact đang có không?
- Các công việc đã tạo bởi bản mới được xử lý thế nào?
- Có giữ được bằng chứng các lần chạy không?
- Nếu bản cũ thiếu metadata mới, ảnh hưởng truy vết là gì?

Không chỉ đổi tên TIER-1.0 thành TIER-1.1 để qua cơ chế chọn bản. Không coi triển khai lại bản cũ là đảo ngược các quyết định, thông báo hoặc tác động bên ngoài đã xảy ra.

Một phương án xử lý tạm thời bằng con người, nếu được xác nhận, vẫn phải giữ số tiền hợp lệ, chứng từ đủ trước chọn cấp và đúng ngưỡng. Không vì hệ thống gián đoạn mà tự duyệt thay hoặc bỏ kiểm tra.

Bài không thực hiện triển khai hoặc quay lại phiên bản nào. Đây là các câu hỏi thiết kế để tổ chức xác nhận phương án.

## 12. Bộ ca biên thời gian và phiên bản

Theo timeline và quy ước evaluationRequestedAt ở mục 6:

| Ca | Dữ kiện | Kỳ vọng |
|---|---|---|
| V01 | Yêu cầu 08:59:59, xử lý trước 09:00 | TIER-1.0 |
| V02 | Yêu cầu đúng 09:00:00 | TIER-1.1 |
| V03 | Yêu cầu 09:00:01 | TIER-1.1 |
| V04 | Yêu cầu 08:59:58, xử lý 09:00:10 | TIER-1.0 |
| V05 | Cùng yêu cầu cũ được truyền lại sau 09:00 | Liên kết lần cũ, không tự coi là đánh giá mới |
| V06 | Đánh giá lại có chủ đích 09:10 trên bản phiếu đã xác nhận | Lần mới dùng TIER-1.1, giữ kết quả cũ |
| V07 | Phát lại lịch sử một lần TIER-1.0 sau 09:00 | Dùng bản lịch sử được chỉ định, không tạo tác động mới |
| V08 | Thiếu thời điểm yêu cầu | Chưa đủ căn cứ theo quy ước, cần làm rõ |
| V09 | Cùng phạm vi có hai bản hiệu lực chồng nhau, không có quy tắc phân định | Phát hiện mâu thuẫn, không tùy ý chọn bản lớn nhất |

Tất cả thời điểm trong bảng thuộc 15/12/2026, UTC+07:00. V06 chỉ giả định đã có yêu cầu đánh giá lại đúng phạm vi, không tạo quyền đánh giá lại tùy ý mọi phiếu.

Các ca chưa được chạy trên công cụ. Chúng là đáp án cho hợp đồng giả định của bài, không phải quy tắc mặc định của mọi engine.

### 12.1. Kiểm tra nghiệp vụ cùng phiên bản

Cả TIER-1.0 và TIER-1.1 đều phải giữ:

- 19.999.999 đồng, đủ chứng từ → trưởng bộ phận.
- 20.000.000 đồng, đủ chứng từ → giám đốc.
- Số tiền hợp lệ nhưng thiếu chứng từ → bổ sung, chưa chọn cấp.
- Số 0, âm, thập phân → không hợp lệ, không làm tròn.

Đúng bản nhưng sai đầu vào vẫn có thể cho kết quả sai. Đúng ngưỡng nhưng dùng sai hiệu lực vẫn là chênh lệch quản trị cần xử lý.

### 12.2. Hồ sơ kết quả kiểm chứng

Cần lưu ca, dữ liệu, timeline, cơ chế chọn, bản được kỳ vọng, bản thực tế, kết quả và chẩn đoán khi có thực thi.

Không chỉ ghi “cùng trả giám đốc” rồi coi việc chọn phiên bản đúng. Với hai bản cùng ngưỡng, cần quan sát định danh bản đã chọn.

## 13. Giữ chỉ số nhất quán qua các bản

Quy ước thực hành:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì tỷ lệ chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi tại chốt, không gán bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất không thay mốc bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần đo riêng.

### 13.1. Mẫu độc lập về lịch sử phân công

Thời điểm cùng ngày, theo giờ lịch; chốt 10:00. Các số tiền/chứng từ là tại lần phân công đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp đầu | Phân công đầu | Bắt đầu |
|---|---:|---|---|---|---|
| M01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| M03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| M04 | 12.000.000 | Đủ | Trưởng bộ phận | 09:20 | Chưa bắt đầu |
| M05 | 21.000.000 | Đủ | Giám đốc | 09:30 | Đã bắt đầu, thiếu mốc |
| M06 | 20.000.000 | Thiếu | Giám đốc | 09:35 | Chưa bắt đầu |

M02 sửa giám đốc 09:15, chưa ai xem xét trước 09:25.

M01–M05 đủ điều kiện, một sai cấp đầu: **20%**. M06 là lỗi đầu vào riêng. Chờ đủ mốc là 10, 20, 30 phút, trung bình **20 phút** trên ba phiếu. M04 đang chờ tuổi **40 phút**; M05 thiếu dữ liệu.

Nếu triển khai bản mới lúc 09:15, không đặt lại phân công đầu của M02 thành 09:15 để làm mất 10 phút trước sửa. Ngưỡng của căn cứ vẫn là 20 triệu, nên sự kiện đầu sai vẫn phải được giữ.

### 13.2. So sánh trước/sau có căn cứ

Cần giữ cùng định nghĩa, đơn vị phiếu, cách chọn nhóm và mốc chốt. Có thể phân tích theo bản đã thực sự đánh giá, nhưng không gán bản theo ngày xem báo cáo.

Nếu bản mới ghi nhận đầy đủ hơn, số lỗi được phát hiện có thể tăng do khả năng quan sát. Cần phân biệt với hành vi thật sự xấu đi.

Không lấy số lần đánh giá lại làm số phiếu. Một phiếu có nhiều phiên bản và nhiều lần chạy vẫn là một đơn vị khi chỉ số được định nghĩa theo phiếu.

## 14. Trách nhiệm quản trị cần xác nhận

| Công việc | Vai trò cần xác định |
|---|---|
| Xác nhận nội dung và hiệu lực | Chủ thể có thẩm quyền nghiệp vụ |
| Quản lý danh mục/quy tắc | Chủ sở hữu nội dung |
| Phân tích ảnh hưởng | BA cùng chủ quy trình, dữ liệu và triển khai |
| Chuẩn bị/triển khai artifact | Nhóm kỹ thuật được giao |
| Xác minh bản thực tế được dùng | Người kiểm chứng và nguồn vận hành phù hợp |
| Theo dõi sai lệch và phiếu đang mở | Chủ quy trình/đầu mối điều phối |
| Giữ lịch sử và cung cấp bằng chứng | Vai trò quản lý dữ liệu/vận hành được giao |

Một người có thể giữ nhiều vai trò nếu tổ chức xác nhận. Không tự đặt một quy trình phê chuẩn cứng cho mọi trường hợp.

Người triển khai không tự có quyền thay ngày hiệu lực nghiệp vụ. Người duyệt một phiếu không tự có quyền đổi ngưỡng. BA chuẩn bị nội dung và bằng chứng, không tự thay quyền xác nhận của tổ chức.

## 15. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Phân biệt phiên bản và thời điểm

Với mỗi nội dung, nêu ý nghĩa và điều không được suy ra:

1. TIER-1.1 đã triển khai lúc 08:30.
2. TIER-1.1 bắt đầu hiệu lực lúc 09:00.
3. Phiếu có submissionVersion = 2.
4. Cùng phiếu có hai evaluationId.
5. Sau sửa, vai trò hiện tại là giám đốc.
6. Tệp mô hình được sửa hôm nay.
7. Bản mới trả cùng vai trò với bản cũ.

### Bài 2. Chọn bản theo timeline

Dùng V01–V09:

1. Nêu bản được chọn cho ba mốc ngay trước/đúng/ngay sau 09:00.
2. Giải thích yêu cầu xử lý muộn.
3. Phân biệt truyền lại yêu cầu với đánh giá lại.
4. Nêu cách xử lý timestamp thiếu.
5. Nêu vì sao bản mới nhất không tự giải quyết vùng hiệu lực giao nhau.

### Bài 3. Lập hồ sơ thay đổi

TIER-1.1 giữ ngưỡng 20 triệu, bổ sung metadata truy vết và cùng hợp đồng đầu ra nghiệp vụ.

Yêu cầu:

1. Ghi nội dung thay đổi và phần giữ nguyên.
2. Tách nguồn xác nhận, công bố, triển khai và hiệu lực.
3. Ghi quy ước lựa chọn của bài.
4. Nêu các nơi cần kiểm tra tương thích.
5. Viết ca chứng minh chọn đúng bản ngay tại 09:00.
6. Nêu phần chưa có dữ kiện không được tự điền.

### Bài 4. Phát lại và tính thử

Một phiếu đã được đánh giá bởi TIER-1.0. Sau 09:00, người phân tích muốn:

- A: Tái hiện kết quả lịch sử.
- B: Tính thử cùng dữ liệu theo TIER-1.1.
- C: Tạo lần đánh giá lại nghiệp vụ trên bản phiếu mới.
- D: Sửa dữ liệu lịch sử bị ghi sai.

Với từng hoạt động, nêu dữ liệu/quy tắc, định danh, mục đích và giới hạn tác động. Giải thích vì sao không thay lịch sử bằng đầu ra B.

### Bài 5. Đánh giá phát biểu

1. “Đã triển khai nghĩa là mọi phiếu đang mở tự dùng bản mới.”
2. “Bản cũ dùng sai > 20 triệu nên đổi tên nó thành chính sách cũ là hợp lệ.”
3. “Chỉ cần biết kết quả giám đốc là đủ đoán phiên bản.”
4. “Quay lại artifact cũ sẽ tự đảo công việc đã tạo.”
5. “Sửa ngày hiệu lực không cần giữ giá trị cũ vì chỉ là nhập nhầm.”
6. “Đúng bản nhưng chứng từ thiếu vẫn có thể tính trước giám đốc.”
7. “Một lần đánh giá mới phải giữ liên kết với dữ liệu và kết quả trước nếu là đánh giá lại.”

### Bài 6. Giữ phép đo qua thay đổi

Dùng M01–M06:

1. Tính sai cấp và chờ trung bình.
2. Báo M04–M06.
3. Giải thích việc sửa M02 không đặt lại mốc đầu.
4. Nêu dữ liệu phiên bản cần thêm để phân tích theo mô hình.
5. Có được dùng ngày chạy báo cáo để gán phiên bản cho phiếu không?

## 16. Tự đối chiếu

### Đối chiếu Bài 1

Triển khai là bản đã có trong môi trường, chưa tự là hiệu lực. Hiệu lực cần phạm vi và sự kiện lựa chọn.

submissionVersion = 2 là dữ liệu phiếu, không phải mô hình phiên bản 2. Hai evaluationId là hai lần đánh giá, chưa tự nói đã có hai phiếu hoặc hai quyết định chấp thuận.

Vai trò hiện tại không cho biết cấp đầu. Ngày sửa tệp không tự là ngày được áp dụng. Cùng vai trò giữa hai bản không xác định được bản thực tế đã dùng.

### Đối chiếu Bài 2

Theo giả định evaluationRequestedAt:

- 08:59:59 → TIER-1.0.
- 09:00:00 → TIER-1.1.
- 09:00:01 → TIER-1.1.
- Yêu cầu trước mốc nhưng xử lý sau mốc → giữ bản được chọn theo thời điểm yêu cầu.

Truyền lại cùng yêu cầu giữ liên kết lần cũ; đánh giá lại có chủ đích có lần mới và căn cứ được xác nhận.

Thiếu timestamp thì chưa đủ căn cứ theo cơ chế đã chọn. Không tự điền thời điểm hiện tại.

Hiệu lực giao nhau cần phạm vi/quy tắc lựa chọn rõ. Tên lớn hơn hoặc bản mới nhất không tự giải quyết thẩm quyền và ý định nghiệp vụ.

### Đối chiếu Bài 3

Phần giữ nguyên là điều kiện số tiền, chứng từ, ngưỡng và đầu ra vai trò. Phần thay đổi là metadata/truy vết theo phạm vi đề xuất.

Cần tách người/nguồn xác nhận với các mốc công bố, triển khai, hiệu lực và hệ quy chiếu thời gian. Quy ước bài chọn theo evaluationRequestedAt, biên đầu gồm và biên cuối không gồm.

Kiểm tra nơi gọi, cách ghi/log, nguồn dữ liệu, báo cáo và khả năng đọc bản cũ. Ca đúng 09:00 cần quan sát định danh TIER-1.1 thật sự được dùng, không chỉ đầu ra giám đốc.

Chưa có tên người phê chuẩn hoặc cơ chế tổ chức thật, không tự tạo. Các mốc của bài chỉ là dữ liệu giả lập.

### Đối chiếu Bài 4

A dùng snapshot lịch sử, mô hình/bản và dữ liệu tham chiếu tương ứng, không tạo công việc mới.

B dùng snapshot cũ với bản được chỉ định để so sánh; đánh dấu kết quả thử và giữ riêng với lịch sử thật.

C có dữ liệu đã xác nhận cho bản mới, evaluationId mới, lý do và bản được phép áp dụng theo cơ chế chọn. Tác động lên công việc cũ cần quy tắc được xác nhận, không tự hủy hoặc sửa.

D cần bằng chứng dữ liệu đã ghi sai, giữ giá trị trước/sau, lý do và thời điểm điều chỉnh. Không tự suy ra bằng dữ liệu hiện tại.

B không phải bằng chứng mô hình cũ đã dùng bản mới. Kết quả thử không thay được một sự kiện đã xảy ra.

### Đối chiếu Bài 5

1. Không có căn cứ tự động di chuyển mọi phiếu đang mở.
2. Sai hiện thực không tự trở thành một chính sách hợp lệ. Căn cứ từ đầu vẫn bao gồm đúng 20 triệu.
3. Hai bản có thể cùng đầu ra; cần định danh và bằng chứng.
4. Artifact không tự đảo tác động đã tạo.
5. Điều chỉnh mốc có thể ảnh hưởng lựa chọn và kết luận, phải giữ lịch sử.
6. Chứng từ thiếu vẫn phải bổ sung trước chọn cấp, dù chọn đúng phiên bản.
7. Phù hợp với truy vết đánh giá lại, nhưng vẫn cần phạm vi và hành vi được xác nhận.

### Đối chiếu Bài 6

M01–M05 đủ điều kiện, M02 sai đầu:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

Chờ M01–M03 là 10, 20, 30 phút; trung bình **20 phút** trên ba phiếu đủ mốc.

M04 đang chờ tuổi **40 phút**. M05 đã bắt đầu thiếu mốc. M06 thiếu chứng từ bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp.

M02 tính từ 09:05 đến 09:25, không chỉ sau sửa 09:15. Sửa phân công hoặc triển khai mới không xóa lịch sử.

Cần mã lần đánh giá, phiên bản dữ liệu, quy tắc chọn, bản mô hình/artifact thật đã dùng và sự kiện phân công. Không dùng ngày xem báo cáo để gán lại bản cho quá khứ.

## 17. Hoàn thiện quản trị thay đổi theo thời gian

Một hồ sơ có thể sử dụng phải cho biết nội dung nào, bản nào, phạm vi nào và thời điểm nào đã được áp dụng cho một trường hợp. Các mốc xác nhận, triển khai và hiệu lực cần được giữ đúng nghĩa.

Khi có thay đổi, xem cả phiếu đang mở, dữ liệu gửi lại, yêu cầu đến muộn và các tác động đã tạo. Giữ lịch sử giúp đánh giá đúng sai lệch và không biến khôi phục thành xóa bằng chứng.

Quản lý phiên bản tốt không chỉ là đặt tên tệp. Nó nối căn cứ, artifact, dữ liệu, kết quả và hành động để quyết định có thể được giải thích lại, trong khi thay đổi mới được áp dụng đúng phạm vi.
