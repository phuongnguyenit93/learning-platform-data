# So sánh tự xây dựng, mua, thuê dịch vụ và tái sử dụng

Một nhu cầu nghiệp vụ có thể được đáp ứng bằng phần mềm tự xây, sản phẩm có sẵn, dịch vụ được thuê hoặc năng lực đã tồn tại trong tổ chức. Bốn cách này không chỉ khác ở khoản chi ban đầu. Chúng phân bổ khác nhau trách nhiệm phát triển, vận hành, cập nhật quy tắc, xử lý dữ liệu, tích hợp và chuyển đổi khi không còn sử dụng.

BA cần làm rõ năng lực cần có trước khi so sánh cách có được năng lực đó. Nếu bắt đầu bằng tên sản phẩm hoặc mô hình thanh toán, nhóm dễ chọn một phương án có vẻ thuận tiện nhưng thiếu điều kiện nghiệp vụ bắt buộc. Nếu chỉ so số tiền mua hoặc phí thuê, nhóm dễ bỏ sót công sức tích hợp, vận hành và rời khỏi giải pháp.

Bài học dùng quy trình duyệt phiếu giả lập làm ví dụ chính. Các mã phương án, cấu trúc chi phí, năng lực giả định và dữ liệu thực hành bổ sung đều phục vụ học tập; không phải báo giá thị trường, khuyến nghị sản phẩm hay chính sách của một tổ chức. Chưa có SLA, danh sách chứng từ, điều kiện hợp đồng hoặc thẩm quyền bổ sung được cung cấp.

## 1. Bắt đầu từ năng lực và kết quả cần đạt

Quy tắc đã xác nhận cho tình huống duyệt phiếu:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ, đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng.
4. Với phiếu hợp lệ, đủ chứng từ, giám đốc duyệt từ 20.000.000 đồng.

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mục tiêu cụ thể cho hai chỉ số; cần xác định cách đo trước khi hứa mức cải thiện.

Từ đó, có thể mô tả các năng lực cần xem xét:

| Năng lực | Kết quả cần kiểm tra |
|---|---|
| Kiểm tra số tiền | Phân biệt số nguyên dương với 0, số âm và số có phần lẻ |
| Kiểm tra tình trạng chứng từ | Phân biệt đủ, thiếu và trạng thái chưa xác minh nếu có |
| Điều phối thứ tự | Không chọn cấp trước khi hoàn tất các điều kiện tiên quyết |
| Chọn cấp | Đúng hai nhánh tại ngưỡng 20 triệu với miền đầu vào hợp lệ |
| Áp dụng kết quả | Công việc thực tế được giao đúng cấp, không chỉ đúng trong phản hồi mô hình |
| Quan sát và đối soát | Có dữ liệu đầu vào, phiên bản, kết quả và các mốc phục vụ đo lường |
| Duy trì thay đổi | Có cách cập nhật và kiểm chứng quy tắc khi được xác nhận thay đổi |

Năng lực không đồng nghĩa với tên một công cụ. Có thể một tổ hợp gồm phần tiếp nhận, bảng quyết định, bộ tích hợp và hệ thống công việc mới đáp ứng đầy đủ yêu cầu.

Không yêu cầu mọi thành phần riêng lẻ phải làm tất cả. Nhưng phương án tổng thể phải chỉ ra phần nào chịu trách nhiệm cho từng nghĩa vụ và chứng minh không có khoảng trống giữa các phần.

## 2. Hiểu bốn cách có được giải pháp

Các từ “mua”, “thuê” và “tái sử dụng” có thể được dùng khác nhau giữa các tổ chức. Trước khi so sánh, cần mô tả quyền sử dụng, cách tính phí và bên vận hành thay vì chỉ ghi nhãn.

### 2.1. Tự xây dựng

Tổ chức tổ chức việc phát triển giải pháp theo nhu cầu, có thể bằng đội ngũ nội bộ hoặc bên thực hiện được thuê. Tự xây không nhất thiết có nghĩa mọi dòng mã do nhân sự nội bộ viết.

Những câu hỏi chính:

- Tổ chức chịu trách nhiệm làm rõ yêu cầu, kiểm thử và duy trì ở mức nào?
- Ai giữ khả năng sửa đổi, phát hành và vận hành sau khi bàn giao?
- Có đội ngũ và năng lực tiếp tục hỗ trợ khi người phát triển ban đầu thay đổi không?
- Những thư viện, nền tảng và dịch vụ bên ngoài nào vẫn là phụ thuộc?
- Thời gian có năng lực sử dụng được và bằng chứng khả thi là gì?

Tự xây có thể cho phép chủ động thiết kế quy tắc và tích hợp. Tuy nhiên, sự chủ động chỉ có giá trị khi tổ chức có năng lực thực hiện và duy trì. Tự xây không tự bảo đảm đúng nghiệp vụ hoặc không có phụ thuộc.

### 2.2. Mua sản phẩm có sẵn

Trong bài, “mua” chỉ phương án lấy một sản phẩm sẵn có theo quyền sử dụng và cách triển khai được thỏa thuận. Không mặc định rằng trả tiền mua đồng nghĩa sở hữu mã nguồn hoặc được sửa mọi phần.

Cần làm rõ:

- Sản phẩm được triển khai và vận hành ở đâu?
- Quyền sử dụng được tính theo người dùng, máy chủ, chức năng hoặc cách nào?
- Phần nào cấu hình được, phần nào cần mở rộng, phần nào không được thay đổi?
- Nâng cấp có ảnh hưởng đến phần mở rộng và dữ liệu không?
- Bảo trì, hỗ trợ, nâng cấp và tích hợp đã nằm trong chi phí nào?

Sản phẩm có sẵn có thể rút ngắn một phần công việc phát triển. Nó vẫn cần kiểm tra độ phù hợp, dữ liệu, tích hợp, vận hành và nghiệm thu.

### 2.3. Thuê dịch vụ

Trong bài, đây là phương án sử dụng một năng lực do bên cung cấp vận hành theo phạm vi đã thỏa thuận. Cách tính phí có thể định kỳ, theo mức dùng hoặc kết hợp.

Cần xác định:

- Bên cung cấp thực hiện những việc gì, tổ chức vẫn phải làm những việc gì?
- Dữ liệu vào, dữ liệu ra, nhật ký và cấu hình được truy cập ra sao?
- Lượt nào bị tính phí; có tính lần gọi lỗi, bản gửi lại hoặc chạy thử không?
- Khi dịch vụ thay đổi phiên bản hoặc không sẵn có, giải pháp tổng thể xử lý thế nào?
- Có xuất được dữ liệu, cấu hình và bằng chứng cần thiết khi chuyển đi không?

Thuê dịch vụ không có nghĩa chuyển toàn bộ trách nhiệm nghiệp vụ cho bên cung cấp. Tổ chức vẫn cần xác định quy tắc, xác minh kết quả và quản lý tác động trong hệ thống của mình.

### 2.4. Tái sử dụng năng lực hiện có

Có thể tận dụng một thành phần, dịch vụ nội bộ, nền tảng dùng chung hoặc quy trình đã tồn tại, rồi cấu hình hoặc điều chỉnh để đáp ứng nhu cầu.

Cần kiểm tra:

- Năng lực hiện có thực sự làm được gì và đang được dùng cho mục đích nào?
- Có quyền và cơ chế cho phép sử dụng ở phạm vi mới không?
- Chủ sở hữu hoặc nhóm duy trì có nhận trách nhiệm cho nhu cầu mới không?
- Có đủ khả năng đáp ứng khối lượng, thay đổi quy tắc và cung cấp bằng chứng không?
- Có phụ thuộc vào dữ liệu, lịch phát hành hoặc ưu tiên của nhóm khác không?

Tái sử dụng không phải miễn phí. Có thể phát sinh khảo sát, thích nghi, kiểm thử, nâng khả năng đáp ứng, hỗ trợ và chi phí cơ hội của nhóm duy trì.

### Các nhãn có thể giao nhau

Một giấy phép trả định kỳ vẫn có thể dành cho phần mềm do tổ chức tự vận hành. Một dịch vụ thuê có thể được tích hợp với thành phần tự xây. Một nền tảng mua từ trước có thể trở thành năng lực được tái sử dụng.

Vì vậy, nên mô tả thêm bốn trục:

| Trục | Câu hỏi |
|---|---|
| Nguồn gốc năng lực | Xây mới, lấy sản phẩm sẵn có hay dùng thành phần đã tồn tại? |
| Quyền sử dụng và thay đổi | Được làm gì theo phạm vi đã thỏa thuận? |
| Cơ chế chi phí | Một lần, định kỳ, theo mức dùng hay kết hợp? |
| Trách nhiệm vận hành | Ai triển khai, giám sát, sửa lỗi, nâng cấp và xử lý sự cố? |

Một bảng so sánh tốt làm rõ bốn trục này, thay vì cố ép mọi trường hợp vào một nhãn duy nhất.

## 3. Tạo phương án ở cùng một ranh giới

Một sai lệch phổ biến là so chi phí “chỉ phần mềm” của phương án mua với chi phí “toàn bộ hệ thống” của phương án tự xây. Cần đặt cùng một phạm vi trước khi so.

Ví dụ, cả bốn phương án đều phải tính đến:

```text
Nhận phiếu
    -> kiểm tra số tiền
    -> kiểm tra chứng từ
    -> chọn cấp nếu đủ điều kiện
    -> tạo công việc đúng nơi
    -> ghi bằng chứng và các mốc theo dõi.
```

Chưa có đủ quy tắc cho trạng thái chứng từ chưa xác minh thì ghi thành điểm cần làm rõ. Không tự đẩy vào nhánh đủ chứng từ chỉ để một phương án có vẻ hoàn chỉnh.

Bốn phương án giả lập:

| Mã | Cấu trúc dự kiến | Phần tổ chức vẫn cần thực hiện |
|---|---|---|
| X | Xây thành phần kiểm tra/định tuyến và kết nối với hệ thống công việc hiện có | Phát triển, kiểm thử, vận hành và quản lý thay đổi theo phân công |
| M | Dùng sản phẩm có sẵn, cấu hình quy tắc và kết nối hệ thống công việc | Xác minh độ phù hợp, triển khai theo mô hình chọn, tích hợp và duy trì cấu hình |
| D | Gọi dịch vụ được vận hành bên ngoài, dùng lớp tiếp nhận/tích hợp của tổ chức | Đảm bảo dữ liệu, thứ tự điều phối, đối soát kết quả, công việc và phụ thuộc dịch vụ |
| T | Tái sử dụng nền tảng quyết định hoặc luồng dùng chung trong tổ chức | Xác minh năng lực, điều chỉnh, phối hợp nhóm duy trì và chịu phần vận hành được giao |

Đây là cấu trúc giả định để khám phá, không khẳng định có sản phẩm hoặc nền tảng cụ thể đáp ứng.

### Chỉ rõ hệ thống nào chịu trách nhiệm cho sự thật nào

Có thể lập bảng trách nhiệm dữ liệu và tác động:

| Đối tượng | Câu hỏi cần chốt cho từng phương án |
|---|---|
| Số tiền của phiếu | Nguồn nào xác nhận giá trị và đơn vị đã dùng khi quyết định? |
| Tình trạng chứng từ | Nguồn nào xác nhận đủ/thiếu và thời điểm xác minh? |
| Phiên bản quy tắc | Thành phần nào chọn phiên bản hiệu lực cho lần đánh giá? |
| Kết quả quyết định | Nơi nào giữ kết quả thô và căn cứ? |
| Công việc duyệt | Nơi nào thực sự tạo và giao công việc? |
| Dữ liệu theo dõi | Nguồn nào ghi lúc giao, bắt đầu, sửa cấp và trạng thái đang mở? |

Nếu hai hệ thống cùng tự chọn cấp theo những quy tắc khác nhau, có thể phát sinh mâu thuẫn. Nếu mọi bên đều cho rằng bên khác ghi thời điểm bắt đầu, chỉ số chờ sẽ thiếu dữ liệu.

Một sơ đồ có nhiều thành phần không tự chứng minh ranh giới đã rõ. Phải mô tả dữ liệu đi qua, trách nhiệm áp dụng và bằng chứng đối soát.

## 4. Kiểm tra điều kiện bắt buộc trước khi đánh đổi

Không nên dùng điểm giá rẻ hoặc thuận tiện để bù cho việc không thực hiện đúng quy tắc.

Với bài này, trước khi xếp hạng cần có căn cứ cho:

1. Kiểm tra số tiền nguyên dương trước các quyết định tiếp theo.
2. Phiếu hợp lệ nhưng thiếu chứng từ được trả lại trước khi chọn cấp.
3. Hai nhánh phân cấp đúng tại ngưỡng 20 triệu.
4. Kết quả được áp dụng đúng vào công việc thực tế.
5. Có dữ liệu đủ để đo thời gian chờ và tỷ lệ sai cấp theo định nghĩa đã thống nhất.

Những yêu cầu về mức phục vụ, khả năng đáp ứng tải, dữ liệu hoặc quyền sử dụng nếu chưa được cung cấp thì cần làm rõ; không tự đặt số lượng người dùng, thời gian đáp ứng hoặc điều kiện hợp đồng thành sự thật của bài.

### Ghi trạng thái bằng chứng

| Trạng thái | Cách dùng |
|---|---|
| Đã có bằng chứng phù hợp trong phạm vi thử | Nêu rõ môi trường, phiên bản, dữ liệu và giới hạn |
| Có điểm không phù hợp | Nêu quy tắc, đầu vào và sai lệch cụ thể |
| Chưa xác minh | Cần khảo sát hoặc thử; không tự tính như đạt |
| Có phương án khắc phục đề xuất | Cần tính thêm phạm vi, chi phí và thử lại; chưa phải đã khắc phục |

Một bản trình diễn đi qua các ca thuận lợi không chứng minh đáp ứng đầy đủ điều kiện. Tuyên bố “có bảng quyết định” không chứng minh được thứ tự xử lý hoặc việc tạo công việc đúng cấp.

Nếu một thành phần thiếu khả năng kiểm tra chứng từ nhưng lớp tiếp nhận có thể thực hiện đầy đủ điều kiện trước khi gọi, phương án tổng thể vẫn có thể phù hợp. Khi đó phải đưa lớp tiếp nhận vào phạm vi, chi phí, trách nhiệm và kiểm thử. Không đánh giá mỗi thành phần rời rồi bỏ qua cách ghép chúng.

Ngược lại, nếu dịch vụ đã tự chọn cấp và tạo tác động trước khi lớp tích hợp phát hiện thiếu chứng từ, việc xóa cấp ở phản hồi cuối không đáp ứng R2.

### Bộ ca cần dùng chung cho các phương án

| Số tiền, đồng | Chứng từ | Kỳ vọng |
|---:|---|---|
| -1 | Thiếu | Dừng do số tiền; chưa chọn cấp |
| 0 | Đủ | Dừng do số tiền; chưa chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng do số tiền không nguyên; chưa chọn cấp |
| 19.999.999 | Thiếu | Trả lại bổ sung trước khi chọn cấp |
| 25.000.000 | Thiếu | Trả lại bổ sung trước khi chọn cấp |

Bộ ca này minh họa các nghĩa vụ cốt lõi, không phải tuyên bố bao phủ toàn bộ tích hợp hay vận hành. Cần thêm ca dữ liệu không đúng hợp đồng, nguồn chưa xác minh, lỗi kỹ thuật và các kênh tiếp nhận thực tế sau khi xác định được đáp án cho chúng.

Thử cùng đầu vào và cùng kỳ vọng giúp so sánh. Vẫn phải ghi cấu hình, phiên bản và cách ánh xạ đầu vào/đầu ra của từng phương án.

## 5. So sánh khả năng thay đổi, vận hành và phụ thuộc

Sau khi làm rõ điều kiện bắt buộc, đánh giá các tiêu chí có thể đánh đổi:

| Tiêu chí | Tự xây X | Mua M | Thuê D | Tái sử dụng T |
|---|---|---|---|---|
| Thay đổi quy tắc | Phụ thuộc thiết kế và năng lực đội duy trì | Phụ thuộc cấu hình, mở rộng và quyền được thỏa thuận | Phụ thuộc giao diện và cơ chế cấu hình/phiên bản dịch vụ | Phụ thuộc khả năng nền tảng và lịch nhóm dùng chung |
| Triển khai | Cần phát triển năng lực chưa có | Cần cài đặt/cấu hình theo mô hình chọn | Cần tích hợp và thiết lập sử dụng | Cần điều chỉnh và phối hợp với hệ sinh thái hiện có |
| Vận hành | Tổ chức phải bố trí phần trách nhiệm tương ứng | Phân công theo cách triển khai và hỗ trợ | Bên cung cấp vận hành phần dịch vụ; tổ chức vẫn vận hành phần tích hợp và tác động nội bộ | Phải rõ phần dùng chung và phần của nhóm sử dụng |
| Bằng chứng | Có thể thiết kế, nhưng cần thực sự làm và duy trì | Cần xác minh quyền truy cập nhật ký/dữ liệu cần thiết | Cần xác minh dữ liệu có thể lấy và đối soát | Cần xác minh dữ liệu dùng chung đủ cho nhu cầu mới |
| Phụ thuộc dài hạn | Nhân sự, kiến trúc, thư viện, hạ tầng | Sản phẩm, cơ chế nâng cấp, hỗ trợ, phần mở rộng | Dịch vụ, kết nối, cách tính phí, phiên bản và xuất dữ liệu | Nhóm sở hữu, ưu tiên chung, khối lượng và lịch thay đổi |
| Chuyển đi | Cần tài liệu, dữ liệu và khả năng chuyển giao | Cần kiểm tra quyền và khả năng xuất/thay thế | Cần kiểm tra dữ liệu, cấu hình, lịch sử và cách chuyển đổi | Cần xử lý phụ thuộc nội bộ và các nhóm khác bị ảnh hưởng |

Bảng không xếp hạng cố định. Một dịch vụ thuê có thể cung cấp bằng chứng tốt hơn một hệ thống tự xây thiếu nhật ký; một nền tảng tái sử dụng có thể sẵn sàng hơn một sản phẩm mua mới. Kết luận phải dựa trên thông tin phương án cụ thể.

Không coi “đã có đội nội bộ” là bằng chứng đội còn đủ khả năng nhận công việc. Không coi “bên cung cấp hỗ trợ” là bằng chứng phần tích hợp nội bộ đã có người chịu trách nhiệm.

### Những câu hỏi cần xác minh với bên liên quan

- Ai xác nhận quy tắc và đáp án nghiệm thu?
- Ai sửa mô hình, cấu hình và bộ tích hợp khi có thay đổi?
- Ai theo dõi đầu ra sai, dữ liệu thiếu và công việc đang mở?
- Bên nào có thể truy lại dữ liệu tại thời điểm quyết định?
- Khi một thành phần lỗi, ai xác minh đã tạo tác động hay chưa?
- Nếu đổi phương án, phần dữ liệu và công việc chưa hoàn tất được xử lý thế nào?

Đây là câu hỏi phân định trách nhiệm, không tự giao quyền duyệt cho đội phát triển hoặc bên cung cấp.

## 6. So tổng chi phí trong cùng một khoảng thời gian

Tổng chi phí vòng đời không chỉ là phí mua hoặc phí thuê. Cần xác định thời gian so sánh, phạm vi công việc, khối lượng giả định và phần chi phí chưa có dữ liệu.

Những nhóm thường cần khảo sát:

| Nhóm | Ví dụ khoản cần đưa vào phạm vi khi có liên quan |
|---|---|
| Khởi tạo | Phân tích, thiết kế, phát triển hoặc cấu hình, quyền sử dụng ban đầu |
| Tích hợp và dữ liệu | Ánh xạ trường, kết nối, chuyển dữ liệu, đối soát |
| Kiểm chứng và chuyển đổi | Kiểm thử, hướng dẫn, áp dụng giới hạn, xử lý công việc đang mở |
| Vận hành định kỳ | Hạ tầng, theo dõi, hỗ trợ, bảo trì, quản lý cấu hình |
| Thay đổi | Cập nhật quy tắc, nâng cấp, kiểm thử lại, điều chỉnh tích hợp |
| Mức dùng | Người dùng, lượt gọi, dữ liệu lưu hoặc đơn vị tính phí theo phương án |
| Chuyển đi | Xuất và kiểm tra dữ liệu, thay tích hợp, chuyển giao, ngừng phần cũ |

Không cộng trùng một khoản đã nằm trong phí dịch vụ và một khoản vận hành khác nếu chúng thực sự là cùng phạm vi. Cũng không bỏ công sức nội bộ chỉ vì hóa đơn bên ngoài đã bao gồm một phần hỗ trợ.

Nếu một khoản chưa được ước lượng, ghi chưa biết hoặc khoảng ước lượng. Ghi 0 chỉ khi có căn cứ khoản đó không phát sinh trong phạm vi giả định, không dùng 0 để lấp ô trống.

### Ví dụ số học giả lập trong ba năm

Đơn vị trong bảng là **triệu đồng**. Các số được tạo riêng để học cách so sánh, không phải giá hiện hành. Giả định:

- Các phương án phục vụ cùng một phạm vi năng lực sau khi xử lý đầy đủ các khoảng trống.
- Khoảng so sánh là ba năm, không phải thời hạn hợp đồng đã xác nhận.
- Chi phí một lần đã gồm phần khởi tạo/tích hợp/kiểm chứng được giả định.
- Chi phí định kỳ ngoài mức dùng đã gồm phần vận hành và hỗ trợ tương ứng trong mô hình tính.
- D có phí theo mức dùng giả lập 6.000 đồng cho một đơn vị tính phí; mức cơ sở là 12.000 đơn vị/năm.
- Khả năng đáp ứng và chi phí định kỳ của X, M, T được giả định giữ nguyên trong các kịch bản mức dùng dưới đây; phải xác minh giả định này ở dự án thực tế.
- Chi phí chuyển đi được tính một lần cuối giai đoạn cho cả bốn phương án.
- Chưa tính thuế, biến động giá, chiết khấu hoặc những khoản ngoài phạm vi; cần ghi chúng như giới hạn trước khi dùng số liệu cho quyết định thực tế.

| Phương án | Một lần | Định kỳ ngoài mức dùng/năm | Phí theo mức dùng/năm ở mức cơ sở | Chuyển đi | Tổng ba năm |
|---|---:|---:|---:|---:|---:|
| X: tự xây | 180 | 60 | 0 trong phạm vi giả định | 20 | 380 |
| M: mua | 110 | 50 | 0 trong phạm vi giả định | 25 | 285 |
| D: thuê | 35 | 36 | 72 | 15 | 374 |
| T: tái sử dụng | 70 | 45 | 0 trong phạm vi giả định | 20 | 225 |

Cách tính:

```text
X = 180 + 3 × 60 + 20 = 380 triệu đồng.
M = 110 + 3 × 50 + 25 = 285 triệu đồng.

D:
  12000 × 6000 = 72000000 đồng/năm = 72 triệu đồng/năm.
  35 + 3 × (36 + 72) + 15 = 374 triệu đồng.

T = 70 + 3 × 45 + 20 = 225 triệu đồng.
```

D có khoản một lần thấp nhất trong mô hình, nhưng không có tổng ba năm thấp nhất ở mức dùng cơ sở. T có tổng dự kiến thấp nhất, nhưng chỉ là ứng viên để kiểm chứng; chưa chứng minh đủ khả năng, trách nhiệm duy trì hoặc phạm vi chi phí.

Các số chi phí không biến một phương án chưa đáp ứng điều kiện thành phương án phù hợp. Nếu phát hiện cần thêm tích hợp hoặc thay đổi lớn, phải cập nhật phạm vi và ước lượng trước khi so tiếp.

### Độ nhạy theo mức dùng của D

Giữ nguyên các giả định còn lại:

| Đơn vị tính phí/năm | Phí theo mức dùng/năm | Tổng ba năm của D |
|---:|---:|---:|
| 6.000 | 36 triệu | 35 + 3 × (36 + 36) + 15 = 266 triệu |
| 12.000 | 72 triệu | 35 + 3 × (36 + 72) + 15 = 374 triệu |
| 24.000 | 144 triệu | 35 + 3 × (36 + 144) + 15 = 590 triệu |

“Đơn vị tính phí” không mặc nhiên là số phiếu. Một phiếu có thể tạo nhiều lượt đánh giá, thử lại hoặc gọi tích hợp; cách tính phụ thuộc hợp đồng cụ thể. Trước khi ước lượng, phải xác minh đơn vị và cách đếm, tránh nhân giá mỗi lượt với số phiếu rồi bỏ sót các lần gọi khác.

Bảng nhạy cảm không khẳng định các phương án khác không tăng chi phí ở mức dùng lớn. Nó chỉ cho thấy lựa chọn có thể thay đổi khi một giả định quan trọng đổi. Nếu phải tăng năng lực X, M hoặc T, cần cập nhật cùng lúc.

## 7. Kiểm chứng bằng kết quả và tác động từ đầu đến cuối

Dù có được giải pháp theo cách nào, cần phân biệt:

1. Dữ liệu đã đưa vào quyết định.
2. Kết quả quyết định trả về.
3. Công việc hoặc giao dịch thực tế đã tạo.
4. Các mốc và bằng chứng được lưu.

Ví dụ, mô hình chọn giám đốc đúng nhưng công việc được tạo cho trưởng bộ phận là lỗi áp dụng. Sản phẩm hiển thị “cần bổ sung” nhưng đã chọn cấp trước đó là lỗi thứ tự.

Nên yêu cầu cùng một loại bằng chứng cho các phương án, ở mức phù hợp với kiến trúc:

| Bằng chứng | Điều cần trả lời |
|---|---|
| Dữ liệu và đơn vị | Có đúng số tiền theo đồng, trạng thái chứng từ và giá trị tại thời điểm đánh giá không? |
| Phiên bản | Đã dùng quy tắc, mô hình, cấu hình và bộ ánh xạ nào? |
| Kết quả thô | Thành phần quyết định thực sự trả gì trước khi chuyển đổi? |
| Dấu vết nghiệp vụ | Số tiền được kiểm tra trước, chứng từ được xử lý trước khi chọn cấp không? |
| Tác động | Công việc nào đã tạo, giao cấp nào và có lặp không? |
| Mốc vận hành | Giao lúc nào, người nhận bắt đầu lúc nào, nguồn nào xác nhận? |
| Lỗi hoặc dữ liệu thiếu | Có phân biệt chưa thực hiện, đã thực hiện và chưa xác minh được không? |

Không nhất thiết phải có cùng định dạng nhật ký. Điều cần nhất quán là câu hỏi nghiệp vụ và mức đủ của bằng chứng.

### Định nghĩa hai chỉ số để so sau thay đổi

Tỷ lệ sai cấp lần đầu trong bài:

```text
Mẫu số:
  phiếu có số tiền nguyên dương, đủ chứng từ,
  và cấp thực tế giao lần đầu đã được xác minh.

Tử số:
  phiếu trong mẫu số được giao lần đầu khác cấp theo quy tắc.

Tỷ lệ = tử số / mẫu số × 100%.
```

Nếu có phiếu đủ điều kiện nhưng chưa xác minh được cấp, báo số lượng đó riêng. Không tính thiếu dữ liệu là đúng, không ghi 0% khi không có mẫu số đủ điều kiện.

Theo dõi riêng phiếu không hợp lệ hoặc thiếu chứng từ nhưng đã bị phân cấp. Chúng không thuộc mẫu số trên nhưng vẫn là sai lệch cần đánh giá.

Khoảng chờ đã hoàn tất của lần giao đầu:

```text
Thời điểm người nhận lần đầu bắt đầu xử lý
    - thời điểm giao lần đầu.
```

Phiếu xác nhận chưa bắt đầu ở mốc chốt được báo tuổi chờ đang mở riêng. Phiếu chưa xác minh được mốc bắt đầu là nhóm chưa rõ; không tự gán bằng 0 hoặc coi là đang mở.

Với phiếu giao sai rồi sửa, giữ lỗi và các mốc lần đầu. Muốn đo thời gian đến cấp đúng phải có thêm mốc người nhận đúng cấp bắt đầu. Chưa có SLA thì không kết luận đạt hoặc vi phạm SLA.

Các chỉ số này không chứng minh phương án nào tốt hơn nếu phạm vi, loại phiếu hoặc độ đầy đủ dữ liệu khác nhau mà chưa được giải thích.

## 8. Kiểm tra khả năng rời khỏi phương án

Chi phí chuyển đi là một phần của lựa chọn ban đầu, không phải câu hỏi chỉ đặt khi ngừng sử dụng.

Cần kiểm tra:

- Có lấy lại được dữ liệu nguồn, kết quả quyết định, phiên bản và các mốc cần đối soát không?
- Cấu hình quy tắc có thể xuất, đọc hiểu và tái tạo ở nơi khác đến mức nào?
- Công việc đang mở tiếp tục ở đâu, làm sao tránh tạo hai công việc cho cùng một lần xử lý?
- Phần tích hợp nào phụ thuộc định dạng hoặc chức năng riêng?
- Ai còn khả năng giải thích lịch sử sau khi chuyển đi?
- Cần những bước nào để xác minh dữ liệu chuyển đầy đủ và đúng nghĩa?

Tự xây vẫn có thể khó chuyển giao nếu thiếu tài liệu hoặc phụ thuộc kiến thức cá nhân. Tái sử dụng vẫn có thể tạo phụ thuộc vào nhóm duy trì. Thuê hoặc mua không tự đồng nghĩa bị khóa; cần kiểm chứng quyền, dữ liệu và thao tác xuất/chuyển thực tế.

Một tệp xuất có thể mở được chưa chứng minh mang đủ nghĩa. Ví dụ, nếu chỉ có cấp hiện tại mà mất cấp giao lần đầu, chỉ số sai cấp lần đầu không còn tái dựng được.

Có thể đưa một phép thử xuất và đối soát vào đánh giá giới hạn. Không cần đợi hoàn tất triển khai rộng mới biết dữ liệu cần thiết không thể lấy ra.

## 9. Dùng các ngoại lệ thực tế để kiểm tra phạm vi phương án

Hai tình huống dưới đây độc lập với duyệt phiếu. Chúng minh họa rằng so sánh cách có giải pháp phải nhìn đến tác động, không chỉ chức năng được quảng bá.

### 9.1. Hoàn tiền có yêu cầu gửi trùng

Dữ kiện: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu mỗi yêu cầu được thực hiện đúng một lần, tổng hoàn là 500.000 đồng và giá trị còn lại sau hai lần hoàn là 400.000 đồng. Không cộng bản gửi lại thành một lần hoàn mới để được 700.000 đồng.

Khi xem X, M, D hoặc T, cần hỏi:

- Khóa nào nhận diện một yêu cầu nghiệp vụ và khóa đó có được giữ khi gửi lại không?
- Nơi nào chịu trách nhiệm ngăn lặp tác động?
- Phản hồi báo đã xử lý trước đó có được đối soát với bút toán thực tế không?
- Khi không xác định được đã hoàn hay chưa, cần bằng chứng nào và chuyển ai xác minh theo cơ chế đã thống nhất?

Không dùng riêng số tiền làm khóa chống trùng. Hai yêu cầu độc lập có thể có cùng số tiền. Cách xử lý cùng khóa nhưng khác nội dung phải được hợp đồng thực tế quy định.

Một dịch vụ thuê có khả năng nhận diện bản gửi lại vẫn cần được tích hợp đúng khóa. Một thành phần tự xây có kiểm tra trùng vẫn cần chứng minh không tạo hai bút toán khi nhận lại. Nhãn phương án không thay cho bằng chứng.

### 9.2. API giao hàng sai thứ tự, trùng hoặc thiếu

Dữ kiện: sự kiện giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Nghĩa vụ cần làm rõ cho từng phương án:

| Vấn đề | Điều cần kiểm chứng |
|---|---|
| Trùng sự kiện | Cặp mã vận đơn + mã sự kiện có được nhận diện và tránh áp dụng lặp không? |
| Sai thứ tự | Có phân biệt thứ tự nhận với thứ tự nghiệp vụ theo hợp đồng không? |
| Thiếu sự kiện | Có nguồn và cách đối soát hay chỉ suy đoán từ bản ghi không có? |
| Trách nhiệm | Nơi nào giữ bản nhận thô, trạng thái sau xử lý và kết luận đối soát? |
| Chuyển đổi | Có giữ đủ khóa và lịch sử khi đổi giải pháp không? |

Không mặc định bản nhận sau cùng là trạng thái nghiệp vụ mới nhất. Không có sự kiện chưa chứng minh hoạt động chưa xảy ra. Chưa có hợp đồng trạng thái hoặc thời hạn chờ thì không tự thêm chúng.

Đây có thể là những ca quan trọng trong thử tích hợp. Không chạy lặp giao dịch thật hoặc tạo tác động thật không cần thiết chỉ để so cách có giải pháp.

## 10. Thực hành A: đọc bằng chứng trước khi chọn theo chi phí

### Đề bài

Dùng các phương án X, M, D, T và bảng chi phí giả lập ở phần 6. Dữ kiện bổ sung sau là **kết quả mô phỏng của tình huống học tập**, không phải kết quả chạy trên một sản phẩm hoặc engine cụ thể.

| Phương án | Bằng chứng mô phỏng hiện có | Điểm còn thiếu |
|---|---|---|
| X | Có thiết kế cho R1–R4 và phạm vi tích hợp dự kiến | Chưa có phiên bản chạy được để đối chiếu bộ ca; chưa xác minh công sức duy trì |
| M | Trình diễn đúng các ca dưới ngưỡng và trên ngưỡng; tại đúng 20 triệu, đủ chứng từ, lại chọn trưởng bộ phận | Có đề xuất sửa cấu hình nhưng chưa có kết quả thử lại; cần xác minh phần mở rộng/tích hợp |
| D | Phản hồi cuối của chín ca nền có giá trị mong đợi | Chưa có bằng chứng thứ tự chọn cấp/tạo công việc cho ca thiếu chứng từ; chưa xác minh xuất đủ dữ liệu theo dõi |
| T | Bộ mô phỏng nội bộ thể hiện đúng chín ca nền, có dấu vết thứ tự và công việc mô phỏng | Chưa xác minh khả năng đáp ứng phạm vi dùng mới, trách nhiệm nhóm duy trì và tích hợp thực tế |

Mọi ước lượng chi phí đều tạm dựa trên phạm vi dự kiến hoàn chỉnh. Nếu việc xác minh phát hiện thêm công việc, phải cập nhật ước lượng; không coi số trong bảng là cam kết.

Hãy thực hiện:

1. Phân biệt điều đã có bằng chứng, điểm không phù hợp và điểm chưa xác minh.
2. Chỉ ra vì sao chưa thể chọn triển khai chỉ từ tổng ba năm.
3. Nêu phép thử tiếp theo quan trọng nhất cho mỗi phương án.
4. Tính lại tổng của D ở 6.000 và 24.000 đơn vị tính phí/năm.
5. Viết khuyến nghị về bước tiếp theo, tách khỏi quyết định triển khai.
6. Nếu muốn kết hợp các phương án, mô tả rõ ranh giới thay vì ghi chung “giải pháp lai”.

### Tự đối chiếu

**X:** Chưa có bằng chứng thực thi. Thiết kế phù hợp trên giấy không đồng nghĩa một phiên bản chạy được đã đáp ứng. Cần một phần triển khai có thể đối chiếu ca, dữ liệu tích hợp và bằng chứng vận hành.

**M:** Bản mô phỏng hiện tại có điểm không phù hợp ở ngưỡng 20 triệu. Cần xác minh khả năng sửa, thử lại đúng ngưỡng và các ca liên quan. Không vì một cấu hình sai mà kết luận mọi phương án mua đều không phù hợp; cũng không coi lời hứa sửa là đã đạt.

**D:** Kết quả cuối phù hợp là bằng chứng có giá trị trong phạm vi phản hồi. Nhưng chưa đủ chứng minh R2: hệ thống có thể đã chọn cấp rồi mới trả lại. Cần bằng chứng thứ tự và tác động, đồng thời kiểm tra nguồn dữ liệu cho chỉ số.

**T:** Có bằng chứng mô phỏng sâu hơn về quy tắc và thứ tự trong phạm vi ca đã cho. Tuy nhiên, đây chưa phải bằng chứng tích hợp thực tế hoặc khả năng tiếp nhận thêm nhu cầu. Cần xác minh cả năng lực và trách nhiệm vận hành.

Tổng D ở mức dùng thấp là 266 triệu đồng, ở mức cao là 590 triệu đồng theo đúng các giả định phần 6. Không được giữ 374 triệu cho mọi mức dùng.

T là ứng viên có thể được ưu tiên xác minh tiếp vì chi phí dự kiến thấp và bằng chứng mô phỏng phù hợp hơn trong tình huống này. Đó là lựa chọn hoạt động khám phá tiếp theo, chưa phải kết luận triển khai. Nếu không đáp ứng phạm vi mới hoặc không có trách nhiệm duy trì rõ, cần điều chỉnh phương án hoặc so các phương án còn lại.

Một kết hợp có nghĩa có thể là tái sử dụng thành phần quyết định, tự xây phần tích hợp cần thiết và dùng hệ thống công việc hiện có. Khi đó phải:

- Chỉ rõ ai kiểm tra số tiền, ai xác minh chứng từ và ai chọn cấp.
- Đảm bảo bước chọn cấp chỉ được thực hiện sau các điều kiện tiên quyết.
- Chỉ rõ nơi tạo công việc, lưu kết quả thô và cung cấp các mốc.
- Tính chi phí của toàn bộ tổ hợp, tránh cộng thiếu hoặc cộng trùng.
- Kiểm thử cả luồng, không chỉ từng thành phần riêng.

Không thêm một thành phần chỉ để giữ đủ bốn nhãn trong phương án. Mỗi thành phần phải có trách nhiệm cụ thể.

Một khuyến nghị ngắn phù hợp:

> Chưa có phương án đủ bằng chứng để chốt triển khai. Ưu tiên xác minh tích hợp, khả năng đáp ứng và trách nhiệm duy trì của T; đồng thời làm rõ điểm sai ngưỡng của M và bằng chứng thứ tự/xuất dữ liệu của D. X cần bằng chứng từ một phần triển khai chạy được nếu tiếp tục xem xét. Các tổng chi phí là giả định cùng phạm vi ba năm; lựa chọn phải được cập nhật khi phạm vi hoặc mức dùng thay đổi.

## 11. Thực hành B: dùng cùng một định nghĩa đo sau triển khai

### Đề bài

Giả sử một phương án đang được quan sát giới hạn bằng bộ dữ liệu giả lập sau. Đây không phải dữ liệu chứng minh phương án cụ thể nào đã triển khai thành công.

Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp thực tế giao lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| K01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:06 |
| K02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa cấp | 09:05 | 09:23 |
| K03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| K04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| K05 | 19.000.000 | Đủ | Trưởng bộ phận | 09:30 | Nguồn bắt đầu chưa xác minh |

Cấp đầu và tình trạng đủ chứng từ của cả năm phiếu đã được xác minh. Chưa có mốc bắt đầu ở cấp đúng sau khi sửa K02, chưa có phê duyệt cuối và không có SLA.

Hãy tính tỷ lệ sai cấp, trung bình chờ đã hoàn tất và tuổi chờ đang mở đã xác nhận. Nêu cách trình bày K05 và những điều chưa thể kết luận.

### Tự đối chiếu

K02 phải được giao giám đốc tại đúng 20 triệu, nên sai cấp lần đầu. Tập đủ điều kiện có 5 phiếu.

```text
Tỷ lệ sai cấp lần đầu = 1 / 5 × 100% = 20%.

K01 chờ 6 phút.
K02 chờ 18 phút.
K03 chờ 30 phút.

Trung bình của 3 khoảng chờ đã hoàn tất
= (6 + 18 + 30) / 3
= 18 phút.
```

K04 có tuổi chờ đang mở được xác nhận là `10:00 - 09:20 = 40 phút`, báo riêng.

K05 chưa xác minh được mốc bắt đầu. Không ghi 0 và không khẳng định đang mở 30 phút chỉ vì thiếu bản ghi. K05 vẫn thuộc mẫu số sai cấp vì cấp đầu của nó đã được xác minh.

Khoảng chờ 18 phút của K02 thuộc người nhận lần đầu, không phải thời gian đến khi người có đúng thẩm quyền bắt đầu. Việc sửa cấp không xóa lỗi giao lần đầu.

Chưa đủ căn cứ tính thời gian phê duyệt cuối hoặc tuân thủ SLA. Muốn so với đường cơ sở hoặc một phương án khác, phải kiểm tra sự tương đương về phạm vi, loại phiếu và mức đủ của dữ liệu; không so hai số trung bình rồi kết luận nguyên nhân là cách mua hay tự xây.

## 12. Ghi quyết định và điều kiện xem xét lại

Một hồ sơ quyết định nên giữ:

| Nội dung | Điều người đọc cần truy được |
|---|---|
| Nhu cầu và quy tắc | Vì sao cần năng lực và điều kiện nào bắt buộc |
| Phương án | Nguồn năng lực, quyền sử dụng, cơ chế chi phí và bên vận hành |
| Phạm vi | Thành phần, dữ liệu, kênh và tác động được tính vào |
| Bằng chứng | Điều đã thử, điều không phù hợp, điều còn chưa biết |
| Chi phí | Cùng khoảng thời gian, mức dùng và giới hạn ước lượng |
| Trách nhiệm | Ai làm rõ, xây/cấu hình, vận hành, đo lường và xử lý vấn đề |
| Chuyển đổi | Cách tiếp nhận và chuyển đi, dữ liệu cùng công việc đang mở |
| Quyết định hiện tại | Tiếp tục xác minh, điều chỉnh, loại phương án cụ thể hay triển khai theo phạm vi đã chốt |
| Xem xét lại | Giả định hoặc bằng chứng nào thay đổi thì phải đánh giá lại |

Điều kiện xem xét lại có thể là mức dùng vượt giả định, phát hiện kênh chưa được bao phủ, không lấy đủ dữ liệu theo dõi hoặc nhóm duy trì không đáp ứng được trách nhiệm đã dự kiến. Những điều kiện cụ thể cần được thống nhất trong dự án; không tự đặt mục tiêu hoặc SLA trong bài học.

Giá trị của so sánh tự xây, mua, thuê dịch vụ và tái sử dụng nằm ở việc làm rõ cách có năng lực cùng trách nhiệm đi kèm. Lựa chọn có cơ sở phải đáp ứng quy tắc, có bằng chứng từ đầu đến cuối và vẫn hợp lý khi tính các chi phí, phụ thuộc cùng điều kiện chuyển đổi đã biết.
