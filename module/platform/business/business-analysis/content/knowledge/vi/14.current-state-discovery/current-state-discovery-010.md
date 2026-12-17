# Thiết lập đường cơ sở về thời gian, chi phí, lỗi và khối lượng

Một nhóm nói quy trình đã nhanh hơn sau thay đổi, nhưng trước đó chưa thống nhất “nhanh” tính từ đâu đến đâu. Nhóm khác báo ít lỗi hơn nhưng kỳ sau có ít phiếu và cách đếm khác. Nếu không có mốc so sánh cùng định nghĩa, kết quả dễ phản ánh cách lấy dữ liệu hơn là cải thiện hoạt động.

Đường cơ sở, thường gọi là baseline, là bộ kết quả hiện trạng trong phạm vi, kỳ và điều kiện được xác định để làm mốc đánh giá. Nó cần cả số liệu, định nghĩa, nguồn, cách tính cùng giới hạn. Baseline không phải một con số đẹp được chọn để chứng minh phương án đã muốn, cũng không tự là mục tiêu tổ chức phải giữ nguyên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định phạm vi, kỳ, nhóm giao dịch và đơn vị đếm cho một baseline.
- Viết định nghĩa về thời gian, chi phí, lỗi và khối lượng có thể kiểm tra lại.
- Xử lý phiếu đang chờ, dữ liệu thiếu, gửi lại và sửa lỗi mà không làm sai kết quả.
- Tính chi phí theo phạm vi đã nêu, phân biệt công sức xử lý với thời gian lịch/chờ.
- Chuẩn bị so sánh trước/sau có bối cảnh, mức chắc chắn và trách nhiệm cập nhật.

## 1. Baseline cần gắn với quyết định cần hỗ trợ

Trước khi tính, hỏi: nhóm muốn biết vấn đề nào, dự kiến thay đổi phần nào và dùng mốc nào để xem lại? Nếu mục tiêu là giảm chờ cấp duyệt, chỉ đo tốc độ nhập biểu mẫu chưa đủ. Nếu mục tiêu giảm công sức, cần thời gian làm việc thực tế và phần làm lại, không lấy toàn bộ thời gian phiếu nằm trong hàng đợi làm giờ công.

Một bản xác định baseline:

```text
Quy trình, mục đích và quyết định sử dụng:
Đơn vị, loại giao dịch, kênh, vai trò, phiên bản:
Kỳ dữ liệu, lịch làm việc, múi giờ và mốc chốt:
Đơn vị đếm cùng cách chọn nhóm:
Chỉ số, công thức, nguồn và quy tắc áp dụng:
Loại trừ có lý do, dữ liệu thiếu, việc chưa xong:
Điều kiện tải, nhân sự hoặc sự kiện ảnh hưởng:
Người cung cấp, tính, xác minh và chịu trách nhiệm kết quả:
Phiên bản baseline, giới hạn và điều kiện xem lại:
```

Một tuần nhỏ có thể đủ để thử cách lấy dữ liệu, chưa đại diện mùa cao điểm hoặc toàn tổ chức. Cần nói rõ trước khi dùng làm cam kết hoặc suy rộng. Không tự chọn tuần ít việc để mốc nhìn tốt, hoặc tuần bất thường để lợi ích thay đổi trông lớn hơn.

### Phân biệt bốn loại kết quả

| Loại | Ý nghĩa |
|---|---|
| Số liệu khảo sát sơ bộ | Dùng tìm vấn đề và kiểm tra khả năng đo, có thể còn khoảng trống. |
| Baseline được dùng trong phạm vi | Định nghĩa, nguồn và giới hạn đủ rõ cho quyết định đã nêu. |
| Mục tiêu | Mức kết quả mong muốn cần được xác nhận cùng điều kiện. |
| Kết quả sau thay đổi | Dữ liệu kỳ sau được đo đủ nhất quán để đối chiếu, có bối cảnh. |

Không lấy mục tiêu ghi đè baseline, không gọi dữ liệu giả lập là mức nền vận hành thật. Các số trong phần thực hành của bài đều là giả lập để người học luyện cách tính và diễn giải.

## 2. Chốt đơn vị đếm và nhóm giao dịch

Một phiếu có thể được gửi lại, sửa hoặc phân nhiều lần. Một người có thể tạo nhiều phiếu. Một sự kiện API có thể nhận nhiều bản. Cần biết đang đếm đối tượng nào.

| Đơn vị | Câu hỏi có thể trả lời | Điểm cần tránh |
|---|---|---|
| Phiếu/giao dịch nghiệp vụ độc lập | Có bao nhiêu công việc cần xử lý? | Cộng mọi lần gửi thành phiếu mới. |
| Lần gửi/lần nhận | Kênh tiếp nhận chịu bao nhiêu lượt truyền? | Gọi đây là sản lượng nghiệp vụ độc lập. |
| Lần phân công/vòng | Có bao nhiêu lượt giao hoặc làm lại? | Đếm nhiều vòng như nhiều phiếu khi chỉ số theo phiếu. |
| Người | Có bao nhiêu người tham gia/bị ảnh hưởng? | Dùng số phiếu thay số người. |
| Khoản tiền thành công/sự kiện nghiệp vụ | Có bao nhiêu kết quả độc lập đã được xác nhận? | Cộng bản gửi lại hoặc bản tóm tắt thành kết quả mới. |

### Chọn nhóm theo mốc nào?

Có thể theo phiếu gửi lần đầu trong kỳ, phiếu được phân trong kỳ hoặc phiếu kết thúc trong kỳ. Các nhóm có thể khác nhau. Nếu chỉ xem phiếu đã xong, những phiếu bị kẹt lâu có thể biến mất khỏi trung bình.

Ghi cách chọn cùng mốc chốt. Một phiếu vào trước kỳ nhưng xong trong kỳ có thể thuộc nhóm hoàn tất, chưa thuộc nhóm gửi trong kỳ. Không lấy tử số của nhóm này chia mẫu số của nhóm khác mà không có ý nghĩa rõ.

Đối với nhiều vòng, cần mã phiếu/phiên bản/vòng cùng quy ước trước khi tổng hợp. Không đổi cách đếm giữa hai kỳ chỉ để giữ một bảng cũ.

## 3. Thời gian: tách mốc và phần công việc

| Chỉ số | Định nghĩa cần làm rõ | Nguồn cần có |
|---|---|---|
| Tổng thời gian trong phạm vi | Từ mốc khởi đầu đến mốc kết thúc nào? | Sự kiện đầu/cuối đúng nghĩa, cùng đối tượng. |
| Chờ tại một hàng đợi | Vào hàng đợi đến bắt đầu xử lý. | Mốc giao/tiếp nhận và bắt đầu thực sự. |
| Chờ bàn giao | Gửi đến khi bên nhận tiếp nhận theo định nghĩa. | Hai mốc có ý nghĩa riêng, không chỉ log đã gửi. |
| Công sức xử lý | Thời gian người/thành phần thực sự làm việc theo cách ghi. | Khoảng hoạt động, vai trò, dừng/đồng thời nếu liên quan. |
| Làm lại | Công sức hoặc lượt thực hiện thêm theo loại nguyên nhân đã thống nhất. | Mã liên kết, nguyên nhân, cách tránh tính trùng. |
| Tuổi công việc còn mở | Từ mốc đầu phù hợp đến mốc chốt khi chưa kết thúc. | Danh sách còn mở và mốc chốt, không phải thời gian hoàn tất cuối. |

Trung bình chưa đủ mô tả mọi tình huống. Khi dữ liệu cho phép, có thể thêm phân bố, nhóm thời gian hoặc phân vị theo phương pháp đã chốt. Không suy giá trị phân vị chính xác từ vài khoảng tổng hợp nếu chưa đủ dữ liệu.

Không cộng các đoạn chồng lấn vào tổng lịch. Hai người làm song song mười phút tạo 20 phút-người nhưng không nhất thiết 20 phút lịch. Một khoảng tổng đã chứa chờ/xử lý không được cộng thêm các phần một lần nữa.

### Chưa xong khác thiếu dữ liệu

Phiếu chưa bắt đầu xem xét cần theo dõi số lượng và tuổi tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu. Không gán cả hai bằng 0 hoặc gọi chung “không áp dụng” rồi bỏ khỏi nhận xét.

Có thể tính trên nhóm đủ dữ liệu và báo rõ mẫu số/giới hạn. Chưa được coi trung bình nhóm đó là của mọi phiếu, vì dữ liệu thiếu có thể tập trung ở trường hợp chậm hoặc một kênh khác.

## 4. Chi phí: giữ phạm vi và căn cứ phân bổ

Trong phân tích nghiệp vụ, chi phí hiện trạng có thể gồm công sức lao động và những khoản được phân bổ phù hợp cho phạm vi. Cần xác định đang tính chi phí trực tiếp, chi phí có phân bổ hay một phần riêng; không dùng tên “tổng” nếu còn bỏ nhiều nhóm chưa biết.

```text
Chi phí lao động trong phạm vi =
  tổng (giờ công thực tế theo nhóm × đơn giá nội bộ được xác nhận)

Chi phí theo phạm vi đã chọn =
  chi phí lao động + các khoản khác được phân bổ theo căn cứ đã nêu

Chi phí bình quân/phiếu =
  chi phí cùng phạm vi / số phiếu theo định nghĩa được chọn
```

Các công thức phục vụ tính toán trên dữ liệu đã xác nhận, không tự quyết chính sách tài chính của tổ chức. Đơn giá và cách phân bổ cần nguồn cùng người có trách nhiệm xác nhận. Không tự lấy lương hoặc giá thị trường không cùng điều kiện để điền một bảng thật.

### Tránh tính trùng

Nếu giờ xử lý đã gồm làm lại thì không cộng toàn bộ giờ làm lại lần nữa. Nếu đơn giá đã chứa một khoản chi phí, kiểm tra trước khi thêm khoản đó ở dòng khác. Nếu một chi phí dùng chung nhiều quy trình, cần căn cứ phân bổ, không gán toàn bộ cho từng quy trình.

Chi phí cho phiếu không hợp lệ vẫn có thể thuộc toàn bộ công việc tiếp nhận. Không chỉ giữ chi phí của phiếu thuận lợi rồi gọi đó là bình quân mọi phiếu. Ngược lại, nếu mục đích chỉ tính một đoạn đủ điều kiện, cần nguồn công sức cùng đoạn tương ứng, chưa dùng tổng chi phí toàn luồng để so trực tiếp.

### Giảm giờ công chưa tự là tiền tiết kiệm có thể thu hồi

Thay đổi có thể giải phóng năng lực, giảm làm lại hoặc giúp phục vụ thêm công việc mà chi phí trả thực tế chưa giảm. Cần tách lợi ích về công sức/năng lực với khoản chi thật sự giảm, cùng chi phí đầu tư và vận hành mới. Không nhân mọi phút chờ với đơn giá rồi gọi là khoản tiết kiệm tiền.

Một baseline chi phí là mốc mô tả, chưa là bằng chứng hoàn vốn hoặc lợi ích ròng. Nếu cần quyết định tiền, phải có phạm vi, giả định, tránh tính trùng cùng nguồn được xác nhận cho việc đó.

## 5. Lỗi: định nghĩa tử số, mẫu số và mức tác động

Lỗi hoặc sai lệch phải được đối chiếu với một căn cứ: quy tắc, yêu cầu, giao tiếp hoặc tiêu chí đã xác nhận. Một câu “xử lý sai” cần tách theo loại.

| Loại | Ví dụ trong duyệt phiếu | Cách đo cần làm rõ |
|---|---|---|
| Đầu vào không hợp lệ khi gửi. | Tiền 0 hoặc phần lẻ. | Tỷ lệ phiếu có loại đầu vào đó ở lần gửi đầu; không tự gọi hệ thống lỗi nếu đã chặn đúng. |
| Lọt kiểm soát đầu vào. | Phiếu thiếu chứng từ vẫn có phân công. | Số ca chưa đủ điều kiện vẫn vào hàng duyệt; báo loại và mẫu số phù hợp. |
| Phân sai cấp. | Đúng 20 triệu đủ chứng từ đến trưởng bộ phận. | Phiếu đủ điều kiện, lần phân đầu, quy tắc đúng phạm vi. |
| Thiếu dữ liệu đo. | Đã bắt đầu xem xét nhưng thiếu mốc. | Số phiếu thiếu trong nhóm lẽ ra phải có mốc. |
| Thực hiện trùng. | Một yêu cầu hoàn tạo thêm tiền ra. | Phân biệt số yêu cầu bị ảnh hưởng, số khoản tiền và các lần gửi. |

Một phiếu có thể có nhiều loại sai lệch; không cộng số lỗi theo loại rồi gọi là số phiếu duy nhất có lỗi khi chưa khử trùng. Tỷ lệ lỗi thấp cũng chưa phản ánh mức nghiêm trọng: một ca tiền trùng hoặc sai thẩm quyền vẫn có thể cần xử lý trước phát hành.

Không xóa lỗi vì đã sửa sau đó nếu chỉ số đang đo lần đầu. Cũng không gọi đầu vào người gửi sai là lỗi BA hoặc hệ thống khi chưa xét trách nhiệm kiểm tra và nguyên nhân.

## 6. Khối lượng: nhìn đầu vào, đầu ra và tồn

Khối lượng cần đơn vị, kỳ và phạm vi. Số phiếu gửi, số đã phân, số bắt đầu, số hoàn tất và số tồn là những nhóm khác nhau. Nêu rõ đường đi và cách xử lý phần ngoài điều kiện.

Nếu mọi nhóm cùng đơn vị và không có hủy/mất/chuyển phạm vi chưa tính:

```text
Tồn cuối = tồn đầu + số vào − số ra
```

Không dùng 120 lần gửi làm đầu vào rồi 100 phiếu độc lập làm đầu ra của cùng phương trình nếu chưa ánh xạ bản gửi lại. Không xem tổng một tuần chia ngày là tải cao điểm; một ngày hoặc giờ có thể cao hơn nhiều.

Có thể báo theo ngày, loại việc, kênh hoặc đơn vị nếu nguồn đủ. So nhóm cần cùng định nghĩa và bối cảnh, không tự gán nguyên nhân chênh lệch cho một chiều. Số lượng nhỏ hoặc mẫu có chủ đích chưa đại diện mọi hoạt động.

## 7. Căn cứ và phép đo của luồng duyệt phiếu

Dữ liệu giả lập của mô-đun, số tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ hoặc đổi 0. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công chưa có nghĩa chấp thuận khoản chi.

Trong bài:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu trong phạm vi, sửa lại không xóa sai. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng, không gọi là đúng cấp theo số tiền.

Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét. Phiếu còn chờ cần số lượng/tuổi tại mốc chốt; đã bắt đầu nhưng thiếu mốc là vấn đề khác. Chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình.

Nếu dùng baseline để so sau thay đổi, phải giữ cách chọn nhóm và định nghĩa, hoặc công bố thay đổi/cách tính lại có căn cứ. Không lấy tiền/chứng từ hiện tại sau sửa để đánh giá điều kiện lúc phân đầu; cần lịch sử cùng phiên bản quy tắc.

## 8. Lập hồ sơ baseline có thể kiểm tra lại

Có thể lưu:

| Thành phần | Nội dung |
|---|---|
| Danh mục chỉ số. | Tên, mục đích, công thức, đơn vị, mốc, nhóm và cách xử lý thiếu/chưa xong. |
| Hồ sơ nguồn. | Kỳ/phạm vi trích xuất, ý nghĩa trường, mã, phiên bản, quyền và giới hạn. |
| Các bước xử lý. | Cách lọc, nhận diện trùng, ánh xạ, tổng hợp và sửa dữ liệu có căn cứ. |
| Kết quả. | Tử số/mẫu số, số lượng, độ đầy đủ, phân nhóm phù hợp, chi phí theo phạm vi. |
| Bối cảnh. | Tải, nhân sự, lịch, gián đoạn và những điều chưa biết. |
| Trách nhiệm/quyết định. | Người xác minh, người sử dụng, mức được phép suy luận và mốc xem lại. |

Giữ nguồn gốc và dữ liệu phân tích tách biệt theo cách quản lý phù hợp. Không sửa âm thầm bản nguồn rồi làm như chưa từng có thiếu sót. Nếu phát hiện lỗi, xác minh, ghi căn cứ và cập nhật kết quả liên quan; quyền sửa phải rõ.

Báo cáo tổng hợp không cần lộ danh tính hoặc toàn bộ chứng từ. Chỉ thu, lưu và chia sẻ phần cần cho mục đích trong quyền được phép. Bản giả lập giúp kiểm tra công thức, chưa thay dữ liệu hiện trạng thật.

### Trước khi so sánh sau thay đổi

Kiểm tra kỳ, nhóm, loại việc, kênh, tải, nhân sự và mức áp dụng. Chênh lệch quan sát được chưa tự chứng minh toàn bộ do giải pháp mới. Có thể cần phân tích nhóm hoặc thử nghiệm phù hợp hơn tùy quyết định.

Một baseline thiếu một phần vẫn có thể dùng cho câu hỏi hẹp, nhưng phải nêu giới hạn. Nếu chỉ số trọng yếu không đủ dữ liệu, ưu tiên bổ sung cách ghi đo trước khi cam kết một mức cải thiện mà không thể kiểm chứng.

## 9. Định danh giúp tránh baseline sai ở tích hợp

Bối cảnh độc lập: đơn giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập thành công một lần và bản gửi lại không tạo khoản mới, tổng hoàn đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Có ba lần gửi nhưng hai yêu cầu/khoản hoàn độc lập. Không dùng tổng tiền trên mọi thông điệp để tạo baseline 700.000 đồng hoàn; không khử trùng bằng số tiền vì các yêu cầu độc lập có thể cùng giá trị. Cùng mã khác nội dung, đồng thời và kết quả chưa rõ cần nguồn/quy tắc cùng đối soát riêng.

Với API giao hàng, đối soát theo mã vận đơn và mã sự kiện khi thông báo sai thứ tự, trùng hoặc thất lạc. Tách số lần nhận, số sự kiện khác nhau, phần thiếu so nguồn tham chiếu và các mốc xảy ra/nhận. Không lùi trạng thái chỉ theo bản đến sau hoặc tạo sự kiện giả để báo đủ.

Các ví dụ dùng chung cách chốt đơn vị/nguồn, không cộng dữ liệu hoặc áp ngưỡng duyệt phiếu sang luồng khác. Một baseline hợp lệ phải giữ ý nghĩa giao dịch trước khi tính các tỷ lệ.

## 10. Bài thực hành: một tuần có bao nhiêu việc và bao nhiêu lỗi?

### Đề bài và phạm vi giả lập

Đơn vị A khảo sát năm ngày làm việc D1–D5, cùng quy tắc/phiên bản trong tuần. Mẫu gồm **100 phiếu nghiệp vụ độc lập gửi lần đầu trong tuần**, đã xác minh đúng mã. Số phiếu từng ngày là **20, 20, 25, 15, 20**. Có thêm **20 lần gửi lại** của chính các phiếu này, cùng mã/cùng nội dung, không tạo phiếu mới hoặc thêm phân công trong dữ liệu bài. Tổng nhật ký tiếp nhận có 120 lần gửi.

Tại lần gửi/đánh giá đầu:

- Mười phiếu có tiền không nguyên dương. Trong mười phiếu, một phiếu vẫn được phân công, chín phiếu bị chặn đúng ở bước tiền.
- Mười lăm phiếu khác có tiền nguyên dương nhưng thiếu chứng từ. Hai phiếu vẫn bị phân công, 13 phiếu được trả bổ sung trước chọn cấp.
- Bảy mươi lăm phiếu còn lại có tiền nguyên dương, đủ chứng từ và đều được phân cấp lần đầu trong tuần.
- Trong 75 phiếu đủ điều kiện đã phân, ba phiếu sai cấp lần đầu; hai trong ba đã được sửa về đúng trước mốc chốt. Không có lỗi phân cấp khác trong phạm vi đã đối chiếu.

Các nhóm 10, 15, 75 không trùng phiếu. Tổng phân công lần đầu là **78**: 75 đủ điều kiện cùng ba chưa đủ điều kiện lọt vào. Đầu vào/chứng từ là tại phân đầu, không thay bằng giá trị sau sửa/bổ sung.

Mốc chốt cuối D5:

- Trong 75 phiếu đủ điều kiện đã giao, **60 phiếu đã bắt đầu xem xét**, **15 phiếu còn chưa bắt đầu**.
- Trong 60 đã bắt đầu, **54 phiếu có đủ hai mốc đúng nghĩa**, tổng chờ **8.100 phút**; sáu phiếu thiếu mốc bắt đầu trong tệp báo cáo dù đã xác nhận thực sự bắt đầu. Chưa có nguồn bổ sung cho sáu phiếu tại mốc chốt.
- Chưa có tuổi cụ thể của 15 phiếu đang chờ, thời gian chờ cuối của chúng, thời gian đến quyết định hoặc chờ của ba phiếu chưa đủ điều kiện lọt vào hàng duyệt.

Chi phí/công sức theo dõi **toàn bộ 100 phiếu** trong tuần, không cộng thêm công sức từ số lần gửi lại ngoài các giờ đã ghi. Các nhóm hoạt động không trùng, giờ đã gồm mọi công sức thuộc chính nhóm đó:

| Nhóm hoạt động | Công sức | Đơn giá nội bộ giả lập đã chốt cho bài |
|---|---:|---:|
| Tiếp nhận và kiểm tra. | 10 giờ-người | 100.000 đồng/giờ-người. |
| Xem xét thông thường. | 15 giờ-người | 160.000 đồng/giờ-người. |
| Làm lại/đối soát riêng, chưa nằm trong hai dòng trên. | 5 giờ-người | 120.000 đồng/giờ-người. |

Có 700.000 đồng công cụ và 300.000 đồng hỗ trợ được phân bổ cho đúng phạm vi tuần theo căn cứ giả lập đã xác nhận, **không nằm trong các đơn giá lao động**. Bài không cung cấp mọi loại chi phí khác, đầu tư thay đổi hoặc khả năng giảm khoản chi thật sau cải tiến.

Thực hiện:

1. Xác định khối lượng phiếu, lần gửi, phân công đầu, đã bắt đầu, còn chờ và tốc độ bình quân theo ngày; không gọi bình quân là cao điểm giờ.
2. Tính tỷ lệ sai cấp đúng định nghĩa, tỷ lệ phiếu có đầu vào không đủ và số lỗi lọt kiểm soát. Giữ riêng số lỗi đầu với số đã sửa.
3. Tính chờ trung bình dùng được và độ đầy đủ mốc; báo sáu phiếu thiếu khác 15 phiếu chưa bắt đầu.
4. Tính công sức, chi phí lao động, chi phí theo phạm vi đã chọn và bình quân trên 100 phiếu; nêu phần làm lại không bị cộng trùng.
5. Phản biện: “100% dữ liệu thời gian đủ vì thiếu coi 0; sai cấp chỉ một vì đã sửa hai; chờ giảm 150 phút sẽ tiết kiệm ngay bằng đơn giá; tổng chi phí 5 triệu là mọi chi phí tổ chức”.
6. Viết một hồ sơ baseline rút gọn cùng câu hỏi cần bổ sung trước so kỳ sau hoặc cam kết lợi ích.

Hãy tự tính trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Khối lượng với đúng đơn vị**

```text
Phiếu độc lập = 100
Lần gửi = 100 + 20 = 120
Phiếu bình quân/ngày = 100/5 = 20
Ngày có nhiều phiếu nhất trong mẫu = D3, 25 phiếu
Phân công lần đầu = 75 đủ điều kiện + 3 lọt đầu vào = 78
Trong nhóm 75 đủ điều kiện: 60 đã bắt đầu, 15 còn chờ
Kiểm tra: 60 + 15 = 75
```

Không lấy 120 làm số phiếu hoặc 78 làm nhóm đủ điều kiện. Chưa biết tải cao điểm theo giờ, số người hay năng lực tối đa từ các số này. D3 nhiều nhất trong năm ngày của mẫu, chưa chắc là cao điểm theo mùa hoặc toàn tổ chức.

**2. Lỗi cùng mức mẫu số**

```text
Sai cấp lần đầu = 3/75 × 100 = 4%
Phiếu có đầu vào không đủ tại lần đầu = (10 + 15)/100 = 25%
Lọt kiểm soát đầu vào = 1 phiếu tiền sai + 2 phiếu thiếu chứng từ = 3 phiếu
Nếu báo theo toàn bộ 100 phiếu: 3/100 = 3%, cần ghi đúng tên/phạm vi
Nếu báo trên nhóm 25 chưa đủ điều kiện: 3/25 = 12%, cần ghi đúng mẫu số
```

Hai tỷ lệ cuối trả lời hai câu hỏi khác nhau, không dùng cùng tên mà thay mẫu số. Đầu vào không đủ 25% không đồng nghĩa hệ thống làm sai 25%: có chín phiếu tiền sai bị chặn và 13 phiếu thiếu chứng từ trả đúng. Các lỗi lọt cần được giữ, dù số tiền có thể gợi một cấp.

Hai phiếu được sửa sau không làm sai cấp lần đầu còn một. Một lỗi còn chưa sửa là thông tin tình trạng xử lý khác, cần theo dõi riêng; không đổi định nghĩa chỉ số.

**3. Thời gian và độ đầy đủ**

```text
Chờ trung bình của 54 phiếu đủ dữ liệu = 8.100/54 = 150 phút
Độ đầy đủ mốc trong nhóm 60 đã bắt đầu = 54/60 × 100 = 90%
Nhóm đủ dữ liệu chờ chiếm 54/75 × 100 = 72% nhóm đủ điều kiện đã giao
```

90% và 72% có mẫu số khác, phải nói rõ. Không gọi 150 phút là trung bình chắc chắn của 60 hoặc 75; sáu phiếu thiếu mốc có thể khác nhóm có đủ, 15 phiếu còn chờ chưa có thời gian cuối. Báo riêng sáu đã bắt đầu nhưng thiếu mốc và 15 chưa bắt đầu, bổ sung tuổi hàng chờ khi có nguồn.

Không gán các phiếu thiếu/chưa xong bằng 0 rồi chia 75 hoặc 100. Chưa có dữ liệu thời gian đến quyết định hoặc tổng hành trình để suy từ con số hàng đợi này.

**4. Công sức và chi phí theo phạm vi**

```text
Công sức = 10 + 15 + 5 = 30 giờ-người

Lao động:
  tiếp nhận = 10 × 100.000 = 1.000.000 đồng
  xem xét = 15 × 160.000 = 2.400.000 đồng
  làm lại/đối soát = 5 × 120.000 = 600.000 đồng
  tổng = 4.000.000 đồng

Công cụ + hỗ trợ phân bổ = 700.000 + 300.000 = 1.000.000 đồng
Chi phí theo phạm vi đã chọn = 5.000.000 đồng
Bình quân trên 100 phiếu = 5.000.000/100 = 50.000 đồng/phiếu
```

Đơn giá và giờ đã có phạm vi giả lập rõ, không trùng hoạt động hoặc khoản phân bổ. Không cộng thêm 600.000 đồng làm lại lần nữa. Không dùng 120 lần gửi làm mẫu số cho chi phí/phiếu; nếu muốn chỉ số theo lần gửi, phải đặt tên cùng mục đích riêng.

30 giờ-người là công sức, không bằng thời gian chờ của các phiếu hoặc thời gian lịch của tuần. Nhiều vai trò có thể làm song song. Chưa có mọi nhóm chi phí nên chỉ gọi là chi phí theo phạm vi đã nêu, không phải toàn bộ chi phí tổ chức.

**5. Giới hạn lợi ích và điều cần bổ sung**

Giảm 150 phút chờ không tự giải phóng 150 phút lao động trên mỗi phiếu; người duyệt có thể làm việc khác trong lúc phiếu chờ. Giảm giờ công cũng chưa bảo đảm khoản chi thật giảm, có thể tạo năng lực xử lý thêm. Cần công sức tiết kiệm có căn cứ, chi phí thay đổi/vận hành mới và khả năng giảm chi hoặc sử dụng năng lực trước tuyên bố lợi ích tiền tệ.

Chưa có dữ liệu nguyên nhân chờ, phạm vi đại diện nhiều kỳ, tải/nhân sự, loại phiếu/kênh hoặc hiệu quả sau thay đổi. Không kết luận mọi chậm trễ do ba lỗi sai cấp hoặc cam kết giảm xuống một mức tùy ý.

**6. Hồ sơ baseline minh họa**

> Baseline giả lập của 100 phiếu độc lập gửi lần đầu ở A trong D1–D5 có 120 lần gửi và 78 phân công đầu, gồm 75 đủ điều kiện cùng ba lọt đầu vào. Sai cấp lần đầu là 3/75, tương ứng 4%; không xóa hai lỗi đã sửa. Trong 60 phiếu đủ điều kiện đã bắt đầu xem xét, 54 đủ mốc có chờ trung bình 150 phút, độ đầy đủ 90%; sáu thiếu mốc và 15 phiếu còn chờ cần theo dõi riêng. Công sức toàn phạm vi là 30 giờ-người; chi phí đã xác định là 5 triệu đồng, bình quân 50.000 đồng/phiếu. Các số chỉ mô tả mẫu và phạm vi chi phí nêu trong đề, chưa đại diện toàn tổ chức hoặc chứng minh lợi ích sau cải tiến.

Trước so kỳ sau, giữ hoặc làm rõ cách chọn nhóm, định nghĩa, nguồn, mốc chốt, cách xử lý gửi lại/thiếu/chưa xong và căn cứ phân bổ. Bổ sung tuổi hàng chờ, dữ liệu sáu phiếu, cơ cấu/tải/nhân sự cùng nguyên nhân cần kiểm chứng; giao người phụ trách và mốc xem lại. Baseline có ích khi người khác tính lại được và hiểu giới hạn của mốc so sánh, thay vì chỉ ghi một bảng số để làm nền cho lời hứa cải thiện.