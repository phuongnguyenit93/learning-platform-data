# Xác định nguồn thẩm quyền, chủ sở hữu và phạm vi áp dụng

Một quy tắc có thể được viết rất rõ nhưng vẫn chưa đủ để sử dụng: ai xác nhận nội dung, nó áp dụng cho nghiệp vụ nào và phiên bản nào có hiệu lực? Nếu không trả lời các câu hỏi đó, nhóm triển khai dễ dùng một bản nháp, một lời hướng dẫn cục bộ hoặc một cấu hình cũ như quy tắc chính thức.

BA cần xác định nguồn có thẩm quyền, trách nhiệm quản lý và phạm vi trước khi đưa quy tắc vào yêu cầu hoặc dùng để kết luận sai lệch. Bài học sử dụng duyệt phiếu đề nghị chi. Các mã nguồn, hồ sơ và tình huống quản trị là quy ước minh họa; phần chưa có dữ kiện được ghi rõ thay vì tự tạo thông tin xác nhận.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt nguồn cung cấp thông tin với nguồn có quyền xác nhận quy tắc.
- Phân biệt quyền quyết định một trường hợp với quyền ban hành hoặc thay đổi quy tắc.
- Tách chủ sở hữu nghiệp vụ, người quản lý tài liệu và người triển khai.
- Xác định phạm vi đối tượng, dữ liệu, tổ chức, thời gian và kênh áp dụng.
- Ghi hồ sơ nguồn và phiên bản đủ để truy vết.
- Xử lý nội dung mâu thuẫn mà không mặc định bản mới nhất hoặc người nói sau cùng luôn đúng.
- Đánh giá quyết định quá khứ bằng đúng dữ liệu và quy tắc liên quan.

## 2. Nguồn thông tin và nguồn thẩm quyền khác nhau

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Nguồn thông tin | Nội dung này được nghe, đọc hoặc quan sát từ đâu? | Phỏng vấn, hướng dẫn vận hành, bảng cấu hình, bản nháp |
| Nguồn thẩm quyền | Ai hoặc căn cứ nào có quyền xác nhận nội dung trong phạm vi đó? | Vai trò được tổ chức giao quyền xác nhận chính sách/quy tắc |
| Bản hiện thực | Nội dung đang được chuyển thành cách thực hiện ra sao? | Biểu thức, bảng quyết định, hướng dẫn thao tác |
| Bằng chứng thực hiện | Trong một trường hợp, điều gì đã xảy ra? | Phiếu, phân công, người quyết định, dấu thời gian |

Một cấu hình cho biết phần mềm đang làm gì, chưa chứng minh đó là nội dung nghiệp vụ phải làm. Một người vận hành hiểu rất rõ thực tế có thể giúp tìm vấn đề, nhưng chưa chắc được quyền đổi ngưỡng.

Ngược lại, hình thức thông tin không tự quyết định thẩm quyền. Một lời xác nhận từ đúng vai trò vẫn cần được ghi nhận và quản lý phù hợp; một tài liệu trình bày đẹp chưa tự trở thành nguồn chính thức.

Cần biết thẩm quyền được giao cho ai và trong phạm vi nào, thay vì chỉ xếp hạng theo tên người hoặc loại tệp.

## 3. Căn cứ được cung cấp trong bài

Để truy vết, bài đặt mã **CTX-01** cho nhóm dữ kiện nghiệp vụ đã được giao. Mã này chỉ là nhãn học tập, không phải tên một văn bản chính sách thật.

CTX-01 gồm:

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Số tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đây là căn cứ dùng để giải bài. Chưa có toàn văn chính sách, tên người ký, chủ sở hữu tổ chức, ngày hiệu lực hoặc cơ chế ngoại lệ. Không tự tạo các thông tin đó.

### 3.1. Điều có thể kết luận ngay

- Số 0 và thập phân không được coi là số tiền hợp lệ.
- Đúng 20 triệu đủ chứng từ thuộc giám đốc.
- Đúng 20 triệu nhưng thiếu chứng từ chưa được chọn cấp.
- Phân công không đồng nghĩa chấp thuận khoản chi.

### 3.2. Điều chưa được suy ra

- Giám đốc duyệt phiếu cũng là người có quyền đổi ngưỡng.
- Kế toán có quyền miễn chứng từ.
- Người có cấp bậc cao hơn luôn được quyết định thay.
- Một quy tắc tự duyệt hoặc ủy quyền đã tồn tại.
- Phải lưu nhật ký trong một số năm cụ thể.
- Có một SLA đã được chốt.

Nếu áp dụng ngoài bài thực hành, cần xác nhận cơ chế quản trị thực tế. Trong bài, các quy tắc CTX-01 đã đủ để đối chiếu những trường hợp thuộc phạm vi được nêu.

## 4. Phân biệt các trách nhiệm liên quan

### 4.1. Các vai trò không mặc nhiên là một

| Vai trò | Trách nhiệm cần làm rõ |
|---|---|
| Người/bên có thẩm quyền xác nhận | Xác nhận hoặc thay đổi nội dung trong phạm vi được giao |
| Chủ sở hữu quy tắc nghiệp vụ | Theo dõi nghĩa, phạm vi, tính nhất quán và vòng đời của quy tắc |
| Chủ sở hữu quy trình | Theo dõi kết quả và việc áp dụng trong quy trình |
| Người quản lý/biên tập nội dung | Giữ mã, phiên bản, nguồn, liên kết và tài liệu |
| Người triển khai kỹ thuật | Chuyển nội dung đã chốt thành cấu hình hoặc phần mềm |
| Người thực hiện nghiệp vụ | Áp dụng quy tắc trên trường hợp cụ thể |
| Chủ thể quản lý dữ liệu | Làm rõ ý nghĩa, nguồn và khả năng cung cấp dữ liệu liên quan |

Một người có thể giữ nhiều trách nhiệm nếu tổ chức xác nhận. Không tự giả định chúng phải luôn khác người hoặc luôn cùng người.

BA thường hỗ trợ trích xuất, diễn đạt, truy vết và phân tích tác động. Công việc đó chưa mặc nhiên trao quyền đổi chính sách.

### 4.2. Quyền duyệt phiếu khác quyền đổi quy tắc

Dữ kiện nói giám đốc duyệt phiếu đủ điều kiện từ 20 triệu. Nó xác định vai trò thực hiện quyết định cho một nhóm phiếu.

Quyền đổi ngưỡng là vấn đề quản trị quy tắc. Cần căn cứ riêng về ai được đề xuất, ai xác nhận, phạm vi và thời điểm áp dụng.

Tương tự, người được sửa cấu hình không tự có quyền chọn một ngưỡng mới. Người nhận việc điều phối cũng không mặc nhiên được ra quyết định thay cấp duyệt.

### 4.3. Bảng trách nhiệm đề xuất để xác nhận

| Công việc quản trị | Vai trò cần xác định trong tổ chức |
|---|---|
| Xác nhận nghĩa và phạm vi | Chủ thể có thẩm quyền nghiệp vụ |
| Chịu trách nhiệm theo dõi nội dung | Chủ sở hữu quy tắc |
| Phân tích ảnh hưởng | BA cùng chủ quy trình, dữ liệu và triển khai |
| Cập nhật hồ sơ | Người được giao quản lý tài liệu |
| Hiện thực và kiểm tra hành vi | Nhóm triển khai cùng vai trò nghiệm thu |
| Xử lý mâu thuẫn nguồn | Chủ sở hữu quy tắc đưa đến đúng chủ thể xác nhận |
| Theo dõi kết quả áp dụng | Chủ quy trình và người phân tích được giao |

Bảng là đề xuất về câu hỏi trách nhiệm, chưa gán tên cá nhân hoặc quyền mới.

## 5. Xác định phạm vi theo nhiều chiều

Một câu “từ 20 triệu thuộc giám đốc” chưa đủ nếu thiếu đối tượng và điều kiện.

| Chiều phạm vi | Câu hỏi cần trả lời | Cách dùng trong bài |
|---|---|---|
| Nghiệp vụ/đối tượng | Áp dụng cho việc gì? | Phiếu đề nghị chi |
| Đơn vị dữ liệu | Mã phiếu, lần gửi hay giao dịch nào? | Dữ liệu của lần gửi liên quan |
| Điều kiện đầu vào | Khi nào được áp dụng? | Số tiền nguyên dương và chứng từ đủ |
| Đơn vị tiền | Ngưỡng tính theo đơn vị nào? | Đồng Việt Nam |
| Tổ chức/vai trò | Cấp nào và ánh xạ đến ai? | Trưởng bộ phận/giám đốc; người cụ thể chưa được cung cấp |
| Kênh thực hiện | Thủ công, giao diện hay API có cùng phạm vi không? | Không có ngoại lệ kênh được cung cấp |
| Thời gian/phiên bản | Áp dụng từ lúc nào, cho sự kiện nào? | Chưa có lịch hiệu lực ngoài căn cứ bài |
| Ngoại lệ | Trường hợp nào được xử lý khác? | Chưa có ngoại lệ được cung cấp |

### 5.1. Điều kiện đầu vào là một phần của phạm vi

Phiếu 20 triệu thiếu chứng từ chưa thuộc tập được chọn cấp. Không gọi quy tắc ngưỡng trước rồi giữ kết quả “dự kiến giám đốc”.

Số tiền 0 không thuộc miền số tiền hợp lệ. Không áp dụng nhánh dưới 20 triệu cho nó chỉ vì phép so sánh số học cho kết quả đúng.

Nếu chứng từ chưa được xác nhận, chưa có căn cứ coi là đủ. Không suy “không thấy kết quả thiếu” thành “đủ”.

### 5.2. Vai trò chưa phải người thực tế

Biết cấp phải là giám đốc chưa chỉ ra tài khoản hoặc người nào sẽ nhận nếu chưa có dữ liệu tổ chức. Cần ánh xạ vai trò theo phạm vi và thời điểm phù hợp.

Đánh giá một quyết định cũ cũng không nên chỉ nhìn vai trò hiện tại của người đó. Cần vai trò tại sự kiện liên quan khi thẩm quyền thực tế là nội dung cần kiểm tra.

### 5.3. Kênh khác không tự tạo ngoại lệ

Nếu cùng một nghiệp vụ có đường giao diện và API, không tự cho API bỏ qua điều kiện vì tài liệu chỉ minh họa màn hình.

Muốn giới hạn một quy tắc theo kênh, cần căn cứ xác nhận rõ. Trong bài, các điều kiện số tiền, chứng từ và ngưỡng vẫn phải giữ khi thay cách thực hiện.

## 6. Lập hồ sơ nguồn và phạm vi

### 6.1. Mẫu hồ sơ

| Trường | Nội dung cần ghi |
|---|---|
| Mã quy tắc | Nhận biết ổn định |
| Phát biểu | Nội dung dùng để áp dụng |
| Nguồn trực tiếp | Nơi trích hoặc xác nhận |
| Trạng thái nguồn | Đã xác nhận, bản nháp, ý kiến hoặc cần xác minh |
| Chủ thể có thẩm quyền | Vai trò và phạm vi quyền, nếu được cung cấp |
| Chủ sở hữu nội dung | Người/vai trò quản lý vòng đời |
| Phạm vi | Đối tượng, đơn vị, điều kiện, tổ chức, kênh |
| Phiên bản và hiệu lực | Nội dung và thời điểm áp dụng, nếu đã chốt |
| Nơi sử dụng | Quy trình, quyết định, yêu cầu, cấu hình, báo cáo |
| Bằng chứng thay đổi | Đề xuất, xác nhận, lý do và quan hệ phiên bản |
| Câu hỏi mở | Điều còn thiếu và nơi cần làm rõ |

Không dùng ô trống theo cách khiến người đọc hiểu “không giới hạn”. Nếu chưa biết thời gian hiệu lực, ghi chưa được cung cấp; không tự hiểu áp dụng vô thời hạn hoặc hồi tố.

### 6.2. Hồ sơ minh họa cho quy tắc giám đốc

| Trường | Giá trị thực hành |
|---|---|
| Mã | BR-TIER-02 |
| Phát biểu | Với phiếu đủ điều kiện có số tiền từ 20.000.000 đồng, cấp theo quy tắc là giám đốc |
| Nguồn | CTX-01 — dữ kiện được cung cấp cho bài |
| Trạng thái nội dung | Đã xác định trong phạm vi bài thực hành |
| Chủ thể/chủ sở hữu trong doanh nghiệp | Chưa được cung cấp, cần xác nhận nếu áp dụng thật |
| Đối tượng | Phiếu đề nghị chi |
| Điều kiện | Số tiền nguyên dương và chứng từ đủ của lần gửi liên quan |
| Đơn vị | Đồng Việt Nam |
| Vai trò | Giám đốc; chưa gán người cụ thể |
| Ngoại lệ | Không có ngoại lệ được cung cấp |
| Hiệu lực tổ chức | Chưa có thông tin ngoài phạm vi bài |
| Nơi dùng | Xác định cấp, phân công và đối chiếu sai cấp |

Hồ sơ không cần bịa thông tin để trông hoàn chỉnh. Nêu đúng phần chưa có giúp người tiếp nhận biết giới hạn.

## 7. Đối chiếu các nguồn khác nhau

Xét các nguồn giả lập sau:

| Mã | Nội dung | Tình trạng |
|---|---|---|
| S1 | CTX-01: đủ điều kiện từ 20 triệu thuộc giám đốc | Căn cứ của bài |
| S2 | Bản diễn giải của BA ghi cùng nội dung với S1 | Tài liệu dẫn lại; cần giữ liên kết S1 |
| S3 | Cấu hình dùng “> 20 triệu thì giám đốc, còn lại trưởng bộ phận” | Bằng chứng cách hiện thực, có khác biệt tại bằng ngưỡng |
| S4 | Ý kiến vận hành “đưa tất cả sang giám đốc cho tiện” | Đề xuất chưa được xác nhận |
| S5 | Bản nháp đề xuất đổi ngưỡng, chưa được xác nhận | Chưa có hiệu lực trong bài |
| S6 | Giả định thiết kế: kế toán tiếp nhận kiểm tra và phân công | Lựa chọn tổ chức ví dụ, không phải nguồn ban hành ngưỡng |

S3 không thay S1 chỉ vì là nội dung máy đang chạy. S4 không thay S1 vì người đề nghị thấy thuận tiện. S5 không thay S1 chỉ vì được soạn sau.

S2 có thể giúp đọc nhưng không trở thành một nguồn độc lập có quyền sửa nghĩa. Nếu S2 bỏ chữ “đủ điều kiện”, cần đối chiếu S1 và sửa diễn giải.

Không cần giả định một thứ bậc tài liệu chung cho mọi tổ chức. Cơ chế ưu tiên nguồn phải do tổ chức xác định. Trong bài, S1 là căn cứ được giao và các nguồn còn lại được đánh giá theo quan hệ đó.

## 8. Xử lý mâu thuẫn có cấu trúc

Một cách làm:

1. Trích đúng phát biểu và giữ nguồn, thời điểm, phiên bản.
2. Xác định hai nguồn có cùng phạm vi không.
3. Tách khác biệt về thuật ngữ, điều kiện, ngưỡng hoặc cách thực hiện.
4. Xác định nguồn đang mô tả điều phải làm hay điều đang xảy ra.
5. Đưa nội dung chưa rõ đến đúng chủ thể có quyền xác nhận.
6. Ghi kết quả, lý do và những nơi cần cập nhật.
7. Kiểm chứng lại các trường hợp bị ảnh hưởng.

### 8.1. Mâu thuẫn thật và khác phạm vi

Hai phát biểu có thể khác vì một phát biểu nói phiếu chi, phát biểu kia nói nghiệp vụ khác. Không ghép chúng thành một quy tắc có ngoại lệ trước khi biết phạm vi.

Ngược lại, “từ 20 triệu” và “trên 20 triệu” trên cùng tập phiếu đủ điều kiện khác nhau tại đúng 20 triệu. Đây là khác biệt có thể kiểm chứng.

### 8.2. Không giải quyết bằng cách tự chọn nguồn thuận tiện

Các cách chưa đủ căn cứ:

- Chọn bản mới nhất mà không biết tình trạng xác nhận.
- Chọn người có chức danh cao nhất nhưng chưa rõ quyền trong phạm vi này.
- Chọn cách đang chạy vì “hệ thống không thể sai”.
- Chọn cách ít tốn công triển khai hơn.
- Chọn kết quả người dùng thích hơn.

Với CTX-01 đã rõ, tiếp tục đối chiếu theo điều kiện được giao. Phần mới chưa được xác nhận không được dùng để đổi kết quả của bài.

### 8.3. Khi chưa đủ căn cứ

Nếu chưa biết trường hợp có thuộc phạm vi hay không, cần ghi chưa đủ bằng chứng và tìm nguồn. Không tự áp dụng một nhánh mặc định hoặc tạo quyền thay thế.

Điều này khác với trì hoãn mọi việc khi quy tắc đã rõ. Có thể xử lý phát hiện đã được chứng minh, đồng thời làm rõ phần quản trị hoặc nguồn còn thiếu trong phạm vi liên quan.

## 9. Phiên bản, thời điểm và quyết định quá khứ

Cần phân biệt:

| Nội dung | Ý nghĩa |
|---|---|
| Phiên bản nội dung | Quy tắc đang nói điều gì |
| Ngày/điểm hiệu lực | Từ khi nào nội dung được phép áp dụng |
| Thời điểm ghi nhận | Khi tài liệu hoặc hệ thống lưu thông tin |
| Sự kiện làm căn cứ áp dụng | Ngày gửi, ngày phân công hay ngày quyết định theo chính sách đã xác nhận |

Một bản được tải lên hôm nay chưa tự có hiệu lực từ hôm nay hoặc áp dụng cho mọi phiếu đang mở.

Nếu tổ chức thay đổi ngưỡng trong tương lai, cần xác nhận cách áp dụng cho phiếu mới và phiếu đang xử lý. Không tự chọn theo ngày gửi hoặc ngày quyết định. Trong bài hiện tại, ngưỡng vẫn là 20 triệu.

### 9.1. Tái hiện một lần áp dụng

Để giải thích lần phân công đầu, cần:

- Phiếu và phiên bản đầu vào.
- Số tiền và kết quả chứng từ tại lúc đó.
- Quy tắc/phiên bản liên quan.
- Cấp theo quy tắc.
- Cấp thực nhận và thời điểm.
- Lịch sử sửa nếu có.

Không dùng bản dữ liệu mới nhất để đánh giá quá khứ mà bỏ lịch sử. Không đổi nhãn quy tắc của một sự kiện cũ để báo cáo nhìn như đã tuân thủ.

### 9.2. Quản lý trạng thái nội dung

Có thể dùng các trạng thái như đề xuất, đang xác nhận, đã xác nhận, bị thay thế hoặc ngừng áp dụng. Tổ chức cần định nghĩa ý nghĩa và người có quyền chuyển trạng thái.

“Đã xác nhận” phải gắn với phạm vi và nguồn; không chỉ là một chữ được người biên tập điền vào. Một nội dung đã xác nhận trong bài thực hành cũng không tự trở thành chính sách của mọi doanh nghiệp.

## 10. Không mở rộng quy tắc sang nghiệp vụ khác

Ca độc lập để kiểm tra phạm vi:

- Đơn hàng 900.000 đồng.
- Có R1 hoàn 300.000 đồng và R2 hoàn 200.000 đồng.
- R2 được gửi trùng.
- Nếu có xác nhận mỗi yêu cầu thành công một lần, tổng đã hoàn là 500.000 đồng, phần còn lại 400.000 đồng.

Các dữ kiện này không cho biết ai có quyền duyệt hoàn tiền. Không dùng quy tắc phiếu chi dưới 20 triệu để tự kết luận trưởng bộ phận duyệt R1/R2 chỉ vì các số tiền đều nhỏ.

Cũng không đếm hai lần truyền R2 thành hai yêu cầu nghiệp vụ. Nhưng cách tổ chức quyền duyệt hoàn tiền, điều kiện được hoàn và tích hợp là các quy tắc/phạm vi khác cần nguồn riêng.

Ví dụ cho thấy biết dữ liệu và tính được tổng chưa đồng nghĩa đã có mọi quy tắc thẩm quyền liên quan.

## 11. Gắn phép đo với nguồn và phạm vi

Yêu cầu đo trong CTX-01 cần định nghĩa vận hành. Bài sử dụng các quy ước sau, với tư cách quy ước thực hành:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa phiếu vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp này. Mẫu số bằng 0 thì chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi tại chốt, không dùng 0 làm chờ kết thúc. Phiếu đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Mốc hoàn tất quyết định không thay bắt đầu. Thời gian chuẩn bị/bổ sung ngoài hàng đợi cần phép đo riêng.

Khi áp dụng thật, cần xác nhận người quản lý định nghĩa chỉ số, dữ liệu nguồn và phạm vi báo cáo. Không để mỗi báo cáo dùng “lần đầu” hoặc “đủ điều kiện” theo một nghĩa khác.

Công thức đo không tạo SLA hoặc quyền chuyển cấp. Một phiếu chờ lâu không tự cho phép đổi người có thẩm quyền.

## 12. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Lập hồ sơ quy tắc

Lập hồ sơ cho quy tắc:

> Phiếu đủ điều kiện dưới 20.000.000 đồng có cấp theo quy tắc là trưởng bộ phận.

Yêu cầu:

1. Ghi nguồn dùng trong bài.
2. Nêu phạm vi đối tượng, đơn vị, điều kiện và vai trò.
3. Phân biệt chủ thể được duyệt phiếu với chủ thể được đổi quy tắc.
4. Ghi các trường chưa được cung cấp đúng tình trạng.
5. Nêu hai nơi sử dụng cần truy vết.

Không tự tạo tên người ký, văn bản hoặc ngày hiệu lực.

### Bài 2. Đánh giá nguồn

Dùng S1–S6:

1. Nguồn nào là căn cứ cho kết quả bài?
2. Nguồn nào chỉ là bằng chứng hiện thực?
3. Nguồn nào là đề xuất hoặc giả định?
4. Với số tiền đúng 20 triệu đủ chứng từ, xử lý khác biệt S1/S3 thế nào?
5. Vì sao bản nháp mới hơn hoặc ý kiến cấp quản lý chưa tự thay quy tắc?
6. Cần thêm gì để áp dụng một thay đổi thật trong tổ chức?

### Bài 3. Kiểm tra phạm vi qua ca hoàn tiền

Dùng mục 10:

1. Tính tổng hoàn và phần còn lại khi R1/R2 đã thành công một lần.
2. Giải thích vì sao R2 gửi trùng không tạo yêu cầu hoàn thứ ba.
3. Có đủ căn cứ xác định ai duyệt hoàn tiền không?
4. Nêu một câu hỏi về nguồn thẩm quyền và một câu hỏi về phạm vi cần làm rõ.
5. Giải thích vì sao không tự áp dụng ngưỡng phiếu chi.

### Bài 4. Đối chiếu dữ liệu thực hiện

Các thời điểm cùng ngày, theo giờ lịch; chốt 10:00. Số tiền và chứng từ là dữ liệu tại phân công đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp đầu | Phân công | Bắt đầu xem xét |
|---|---:|---|---|---|---|
| H01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:20 | Chưa bắt đầu |
| H04 | 20.000.000 | Thiếu | Giám đốc | 09:30 | Chưa bắt đầu |
| H05 | 21.000.000 | Đủ | Giám đốc | 09:35 | Đã bắt đầu, thiếu mốc |

H02 sửa sang giám đốc 09:15, chưa có ai xem xét trước 09:25.

Yêu cầu:

1. Tính sai cấp và chờ theo quy ước.
2. Báo riêng H03–H05.
3. Nêu dữ liệu/quy tắc cần giữ để đánh giá H02 về sau.
4. Có thể vì H03 chưa bắt đầu mà tự cho trưởng bộ phận quyết định thay không?
5. Nếu chỉ có vai trò hiện tại của người quyết định, cần gì thêm để đối chiếu thẩm quyền quá khứ?

## 13. Tự đối chiếu

### Đối chiếu Bài 1

Nguồn trong bài là CTX-01. Phạm vi là phiếu đề nghị chi, số tiền tính bằng đồng Việt Nam, đã xác nhận nguyên dương và chứng từ đủ của lần gửi liên quan.

Cấp theo quy tắc là trưởng bộ phận với số tiền dưới 20 triệu. Đây là vai trò xử lý trường hợp, không chứng minh người đó có quyền thay đổi ngưỡng.

Chủ thể ban hành, chủ sở hữu trong doanh nghiệp, ngày hiệu lực và ánh xạ người cụ thể chưa được cung cấp. Ghi cần xác nhận, không tự điền.

Nơi dùng có thể gồm quyết định xác định cấp, hoạt động phân công, tiêu chí nghiệm thu và báo cáo sai cấp.

### Đối chiếu Bài 2

S1 là căn cứ. S2 dẫn lại nội dung, cần giữ nguồn. S3 mô tả cấu hình đang làm, không thay căn cứ. S4/S5 là đề xuất/bản nháp chưa được xác nhận. S6 là giả định tổ chức thực hành.

Với đúng 20 triệu đủ chứng từ, S1 yêu cầu giám đốc, S3 có thể chọn trưởng bộ phận vì bỏ bằng ngưỡng. Cần ghi khác biệt hiện thực, kiểm tra phạm vi cấu hình và sửa theo căn cứ đã có.

Mới hơn không đồng nghĩa đã có hiệu lực. Chức danh quản lý không tự chứng minh quyền đổi quy tắc trong mọi phạm vi. Cần xác nhận thẩm quyền, nội dung, phạm vi, hiệu lực, cách áp dụng cho phiếu đang mở và các nơi cần cập nhật.

### Đối chiếu Bài 3

Khi đã xác nhận mỗi yêu cầu thành công một lần:

```text
Tổng hoàn = 300.000 + 200.000 = 500.000 đồng
Còn lại = 900.000 − 500.000 = 400.000 đồng
```

R2 gửi trùng là thêm lần truyền của cùng yêu cầu nếu giữ đúng định danh và căn cứ, không tự thành R3.

Chưa có quy tắc thẩm quyền hoàn tiền. Có thể hỏi “vai trò nào có quyền xác nhận quy tắc duyệt hoàn?” và “quy tắc đó áp dụng cho loại yêu cầu, trạng thái và đơn vị tiền nào?”.

Ngưỡng đã cho thuộc phiếu đề nghị chi. Cùng có số tiền không làm hai nghiệp vụ có cùng thẩm quyền.

### Đối chiếu Bài 4

H01, H02, H03, H05 đủ điều kiện đã phân công; H02 sai cấp đầu:

```text
Tỷ lệ sai cấp = 1 / 4 × 100% = 25%
```

H04 thiếu chứng từ mà đã phân công là lỗi đầu vào riêng, không đưa vào mẫu số. H05 vẫn thuộc mẫu số sai cấp vì dữ liệu điều kiện/cấp có, dù thiếu mốc bắt đầu.

H01 chờ 10 phút; H02 chờ 20 phút từ lần đầu 09:05. Trung bình trên hai phiếu đủ mốc là 15 phút. Sửa H02 không xóa lỗi đầu hoặc đoạn chờ trước sửa.

H03 đang chờ 40 phút tại chốt. H04 báo lỗi phân công sớm. H05 báo thiếu dấu thời gian, không coi là đang chờ và không gán bằng 0.

Để đánh giá H02 về sau, giữ phiên bản phiếu, số tiền, chứng từ, quy tắc liên quan, cấp đầu, thời điểm, lần sửa và mốc bắt đầu. Không chỉ lưu cấp hiện tại.

H03 thuộc giám đốc theo số tiền và điều kiện; chưa có quy tắc thay thế nên không tự cho trưởng bộ phận quyết định. Khi đánh giá người thực tế quá khứ, cần vai trò/thẩm quyền tại sự kiện, không chỉ hồ sơ vai trò hiện tại.

## 14. Duy trì quyền sở hữu và phạm vi khi thay đổi

Một thay đổi nên chỉ rõ nội dung nào được đề xuất, ai xác nhận, phạm vi nào đổi và thời điểm áp dụng. Sau đó kiểm tra các quyết định, quy trình, dữ liệu, cấu hình và báo cáo có liên quan.

Chủ sở hữu giúp phát hiện các bản diễn giải lệch và đưa mâu thuẫn đến đúng nơi. Người triển khai giữ liên kết giữa bản thực thi với nội dung đã xác nhận. Người vận hành cung cấp bằng chứng về cách quy tắc được áp dụng. BA nối các thông tin này để yêu cầu và kết luận có thể truy vết.

Một hồ sơ tốt không giả vờ biết mọi thông tin. Nó cho biết căn cứ nào đang đủ dùng, quyền nào đã được xác nhận và phạm vi nào còn cần làm rõ. Nhờ đó, quy tắc được áp dụng đúng nơi và có thể giải thích khi dữ liệu, tổ chức hoặc phiên bản thay đổi.
