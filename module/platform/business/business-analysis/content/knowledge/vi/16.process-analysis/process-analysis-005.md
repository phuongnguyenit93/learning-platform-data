# Phân tích chất lượng, nguyên nhân sai sót và điểm mất kiểm soát

Một quy trình có thể hoàn thành nhanh nhưng đưa phiếu tới sai cấp, bỏ qua kiểm tra hoặc không lưu được bằng chứng xử lý. Khi đó, giảm thời gian không đồng nghĩa tăng giá trị. BA cần nhìn chất lượng qua kết quả đúng, thứ tự xử lý đúng và khả năng chứng minh điều đã xảy ra.

Phân tích chất lượng bắt đầu bằng việc định nghĩa thế nào là sai, xác định sai ở đâu và phân biệt sự kiện đã biết với giả thuyết nguyên nhân. Sau đó mới đánh giá điểm kiểm soát: kiểm soát có được thiết kế đúng không, có thực sự hoạt động không và có tạo tác động phụ nào cần theo dõi không.

Bài học sử dụng tình huống kiểm tra và phân luồng phiếu giả lập. Những dữ kiện về thời gian, nhật ký và kiểm tra nguyên nhân được nêu là dữ liệu học tập; chúng không mô tả chính sách hoặc sự cố của một tổ chức thực tế.

## 1. Định nghĩa chất lượng theo kết quả và quy tắc

Không nên bắt đầu bằng câu “quy trình có nhiều lỗi” khi chưa thống nhất đơn vị và tiêu chí. Một lỗi nhập liệu, một lần kiểm tra phát hiện thiếu chứng từ và một lần bỏ qua điều kiện để chọn cấp là ba việc khác nhau.

| Góc nhìn chất lượng | Câu hỏi | Ví dụ |
|---|---|---|
| Đầu vào | Thông tin có đáp ứng điều kiện để xử lý tiếp không? | Số tiền có phải số nguyên dương không? |
| Cách xử lý | Công việc có thực hiện đúng thứ tự và điều kiện không? | Thiếu chứng từ có được trả trước khi chọn cấp không? |
| Kết quả | Đầu ra có đúng quy tắc áp dụng không? | Phiếu đủ điều kiện 20 triệu có tới giám đốc không? |
| Dữ liệu và bằng chứng | Có thể xác minh điều đã xảy ra không? | Có số tiền, trạng thái chứng từ và cấp thực tế tại lúc phân công không? |
| Khả năng duy trì | Kiểm soát có tiếp tục đúng khi dữ liệu, người làm hoặc phiên bản thay đổi không? | Quy tắc mới có được áp dụng nhất quán và kiểm tra lại không? |

Chất lượng cần gắn với mục đích. Nếu phạm vi mới tới lúc phân công, kết quả cần xác nhận là phân công đúng điều kiện và đúng cấp. Không tự kết luận phiếu đã được duyệt, thanh toán hoặc hạch toán.

Một điểm kiểm soát hoạt động đúng có thể làm một phiếu dừng lại. Vì vậy số phiếu bị trả không tự chứng minh quy trình kém chất lượng. Cần biết phiếu bị trả đúng vì đầu vào thiếu hay bị trả sai khi đã đủ điều kiện.

## 2. Dùng đúng căn cứ của tình huống

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, thời hạn, quyền duyệt thay, cơ chế ngoại lệ hoặc cách xử lý cụ thể khi tiền không hợp lệ. Không tự tạo các quy định này để đánh giá người thực hiện.

Có thể chuyển quy tắc thành các câu kiểm tra:

| Mã kiểm tra | Điều kiện áp dụng | Điều phải chứng minh |
|---|---|---|
| C1 | Một lượt được tiếp nhận để xử lý | Số tiền được kiểm tra trước khi đi tiếp; chỉ số nguyên dương đạt điều kiện |
| C2 | Tiền hợp lệ | Kết quả chứng từ được xác định trước chọn cấp; nếu thiếu thì trả bổ sung |
| C3 | Tiền hợp lệ và đủ chứng từ | Dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc |
| C4 | Có lần phân công cần đo | Có định danh và dấu thời gian phù hợp để tính chờ, đối chiếu cấp thực tế |

C4 là yêu cầu dữ liệu phục vụ đo, không tự tạo SLA. Thiếu dấu thời gian có thể làm chỉ số chưa tính được, nhưng không đủ chứng minh người xử lý đã chờ lâu hoặc phân sai.

## 3. Tách lỗi đầu vào, vi phạm xử lý và thiếu bằng chứng

### 3.1. Lỗi đầu vào được chặn đúng

Số tiền 0, âm hoặc không nguyên không đạt điều kiện. Nếu quy trình nhận diện và không cho chọn cấp, đó là bằng chứng kiểm soát đầu vào đang hoạt động đối với trường hợp đó. Không tính trường hợp này thành “phân sai cấp” khi chưa có lần phân công.

Cách thông báo, trả hay giữ phiếu tiền sai còn cần xác nhận. Không suy ra rằng số tiền sai phải dẫn tới từ chối vĩnh viễn hoặc khóa người gửi.

### 3.2. Kết quả nghiệp vụ dự kiến

Tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp. Đây là một nhánh dự kiến, không mặc định là lỗi của nhân viên kiểm tra. Nếu muốn phân tích chất lượng đầu vào, có thể đo số lượt thiếu; nếu muốn phân tích tuân thủ quy trình, cần xem việc trả có đúng thứ tự và căn cứ không.

Hai chỉ số có thể liên quan nhưng không dùng chung tên hoặc mẫu số một cách tùy tiện.

### 3.3. Vi phạm xử lý đã xác nhận

Ví dụ phiếu 20 triệu, hợp lệ và đủ chứng từ bị phân cho trưởng bộ phận. Cấp thực tế không đúng quy tắc, nên có vi phạm phân cấp. Một phiếu 25 triệu thiếu chứng từ nhưng đã được chọn giám đốc trước khi trả lại là vi phạm thứ tự, dù cấp đó có vẻ phù hợp với số tiền.

Sửa sau không xóa sự kiện sai ban đầu nếu chỉ số đang đo lần đầu. Cần giữ lịch sử và tách kết quả sau khắc phục khỏi chất lượng lần xử lý đầu tiên.

### 3.4. Chưa đủ bằng chứng

Nếu không biết trạng thái chứng từ tại thời điểm phân công, chưa thể kết luận việc phân công là đúng điều kiện. Nhưng cũng không được tự kết luận thiếu chứng từ chỉ vì nhật ký thiếu trường.

Nên có trạng thái riêng như “chưa xác minh được trong phạm vi rà soát”. Khi báo cáo tỷ lệ, phải nêu số trường hợp chưa đủ bằng chứng thay vì âm thầm coi chúng là đạt hoặc bỏ khỏi báo cáo.

## 4. Xác định đơn vị lỗi và mẫu số

Một phiếu có thể có nhiều lượt gửi, mỗi lượt có nhiều lần phân công và mỗi lần có nhiều sai sót. Trước khi tính, phải xác định đang đếm đối tượng nào.

| Chỉ số | Một định nghĩa có thể dùng | Lưu ý |
|---|---|---|
| Tỷ lệ sai cấp lần đầu | Lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên | Không đưa phiếu chưa đủ điều kiện vào mẫu số này |
| Lượt có vi phạm đã xác nhận | Lượt có ít nhất một vi phạm / lượt đủ bằng chứng để đánh giá các quy tắc áp dụng | Một lượt nhiều lỗi vẫn đếm một ở tử số; báo riêng trường hợp chưa đủ bằng chứng |
| Số lỗi theo loại | Số phát hiện thuộc từng loại | Có thể nhiều lỗi trên cùng lượt; tổng không nhất thiết bằng số lượt có lỗi |
| Chất lượng lần đầu | Lượt đạt các điều kiện đã định ngay lần xử lý đầu / lượt đủ điều kiện đánh giá theo định nghĩa đó | Phải nói rõ “lần đầu” và các điều kiện nào |
| Tỷ lệ chưa đủ bằng chứng | Lượt chưa đủ dữ liệu đánh giá / tổng lượt được rà soát | Không đồng nghĩa tỷ lệ vi phạm thực tế |

Không cộng các tỷ lệ có mẫu số khác nhau. Không cộng phần trăm sai cấp với phần trăm thiếu chứng từ rồi gọi là “tỷ lệ lỗi tổng”. Nếu một lượt mang nhiều nhãn, cần nói rõ nhóm phân loại có loại trừ nhau hay không.

Nếu dùng biểu đồ Pareto để ưu tiên loại lỗi, hãy công bố đang đếm lượt hay phát hiện. Loại có nhiều phát hiện chưa chắc có tác động lớn nhất; cần xem hậu quả, thời gian làm lại và các ràng buộc nghiệp vụ.

## 5. Từ phát hiện tới giả thuyết nguyên nhân

Một chuỗi phân tích hữu ích là:

> Triệu chứng → hành vi sai có bằng chứng → điều kiện dẫn tới hành vi → cơ chế nguyên nhân được kiểm chứng → điểm kiểm soát cần thay đổi.

Ví dụ:

- Triệu chứng: một phiếu đúng 20 triệu bị đưa tới trưởng bộ phận.
- Hành vi xác nhận: lần phân công đầu tiên không đúng cấp theo ngưỡng.
- Giả thuyết: biểu thức ngưỡng dùng `<= 20.000.000` cho trưởng bộ phận.
- Kiểm chứng cần làm: xem phiên bản quy tắc thật sự được dùng, tái hiện ở giá trị biên và đối chiếu dấu vết thực thi.

Chỉ nhìn một phiếu chưa đủ kết luận biểu thức sai. Có thể có phiên bản cũ, lựa chọn thủ công, dữ liệu bị thay đổi hoặc bằng chứng không khớp thời điểm. Mỗi giả thuyết cần có dữ liệu có khả năng phân biệt nó với giả thuyết khác.

### Bảng giả thuyết minh họa

| Giả thuyết | Bằng chứng cần tìm | Điều có thể làm giả thuyết không phù hợp |
|---|---|---|
| Điều kiện ngưỡng bị viết sai | Biểu thức đang có hiệu lực, kiểm tra giá trị 19.999.999 / 20.000.000 / 20.000.001, dấu vết nhánh | Biểu thức và dấu vết đúng nhưng có can thiệp sau đó |
| Một thành phần vẫn dùng phiên bản cũ | Phiên bản trên từng thành phần, thời điểm triển khai, bản ghi áp dụng | Tất cả cùng dùng phiên bản đã xác nhận và lỗi vẫn tái hiện |
| Người dùng chọn cấp khác kết quả đề xuất | Nhật ký thay đổi và thao tác, chức năng thực tế cho phép gì | Không có cơ chế chọn khác hoặc dấu vết cho thấy kết quả tự động |
| Trạng thái dữ liệu thay đổi sau kiểm tra | Lịch sử số tiền/chứng từ theo phiên bản và thời điểm | Dữ liệu bất biến trong phạm vi hoặc đã có ảnh chụp trạng thái đúng |
| Sự kiện được đọc sai thứ tự | Thời điểm nghiệp vụ, thứ tự nguồn và thời điểm nhận log | Thứ tự nguồn đáng tin cậy xác nhận hành vi thực sự xảy ra ngược |

Các phương pháp như “hỏi vì sao” nhiều lần hoặc phân nhóm nguyên nhân theo con người, quy trình, công cụ, dữ liệu có thể giúp sinh giả thuyết. Chúng không tự tạo bằng chứng. Không điền một chuỗi nguyên nhân cho đủ số lần rồi coi đó là kết luận.

Câu “nhân viên bất cẩn” thường chưa mô tả cơ chế có thể kiểm chứng hoặc thay đổi. Cần hỏi thao tác nào, thông tin nào, điều kiện nào cho phép sai đi qua, và hệ thống kiểm soát đã hoặc chưa làm gì. Nếu giả thuyết liên quan kiến thức hay hướng dẫn, cũng cần bằng chứng thay vì mặc định đào tạo là đáp án.

## 6. Nhận diện điểm mất kiểm soát trên hành trình

Điểm mất kiểm soát là nơi một điều kiện quan trọng không được bảo đảm hoặc không thể chứng minh trước khi công việc đi tiếp. Nó không chỉ là nơi có nhân viên thao tác; có thể nằm ở dữ liệu, ranh giới tích hợp, cấu hình hoặc giao việc.

| Điểm cần kiểm soát | Cách mất kiểm soát có thể xảy ra | Câu hỏi phân tích |
|---|---|---|
| Tiếp nhận số tiền | Chỉ kiểm tra dương mà không kiểm tra nguyên; bỏ qua dữ liệu không đọc được | Điều kiện được thực hiện ở đâu và áp dụng cho mọi đường vào không? |
| Kiểm tra chứng từ | Chọn cấp trước khi có kết quả; mặc định “đủ” khi tra cứu thất bại | Kết quả đủ, thiếu và chưa xác minh có được phân biệt không? |
| Chọn ngưỡng | Sai biên; các thành phần dùng quy tắc khác nhau | Phiên bản và dữ liệu nào được dùng trong lần quyết định? |
| Chuyển việc | Phân công lại làm mất dấu lần đầu hoặc không rõ người đang chịu trách nhiệm | Lịch sử và trạng thái hiện tại có liên kết được không? |
| Thay đổi dữ liệu | Số tiền hoặc hồ sơ đổi sau kiểm tra nhưng quyết định cũ vẫn được áp dụng | Cần kiểm tra lại trong điều kiện nào? Quy tắc đó đã được xác nhận chưa? |
| Trao đổi thông điệp | Nhận trùng tạo thêm xử lý; phản hồi cũ gắn vào lần mới | Khóa định danh và tương quan có rõ không? |
| Nhật ký | Thiếu trạng thái tại thời điểm quyết định hoặc chỉ lưu bản cuối | Có đủ bằng chứng để đối chiếu từng lần không? |

Không phải mọi khả năng trong bảng đều đã xảy ra. Đây là danh sách hướng khảo sát để tìm điểm kiểm soát liên quan, không phải kết luận về hệ thống chưa được xem xét.

Đặc biệt, thời điểm hệ thống nhận log không luôn là thời điểm hành động nghiệp vụ xảy ra. Nếu sự kiện tới sai thứ tự, gửi trùng hoặc thất lạc, cần đối soát định danh, nguồn thời gian và thứ tự tin cậy. Không kết luận kiểm tra diễn ra sau phân công chỉ vì dòng log kiểm tra được nhận sau, khi chưa xác nhận ý nghĩa mốc thời gian.

## 7. Thiết kế điểm kiểm soát có thể kiểm chứng

Có thể chia mục đích kiểm soát thành ba nhóm thực hành:

- **Ngăn ngừa:** chặn điều kiện không đạt trước khi tạo tác động không phù hợp.
- **Phát hiện:** nhận diện vi phạm hoặc bất nhất đã xuất hiện.
- **Khắc phục:** xử lý hậu quả, khôi phục trạng thái và giữ dấu vết.

Các nhóm có thể cùng tồn tại. Một báo cáo đối soát phát hiện sai cấp không thay thế hoàn toàn việc chặn phân cấp sai trước đó; một cơ chế ngăn ngừa vẫn cần bằng chứng hoạt động.

### Ma trận kiểm soát đề xuất cho bài tập

| Rủi ro | Điểm kiểm soát đề xuất | Bằng chứng cần có | Điều cần xác nhận khi triển khai |
|---|---|---|---|
| Tiền không hợp lệ vẫn đi tiếp | Xác thực số nguyên dương trước các bước sau | Giá trị đầu vào, kết quả và thời điểm/phiên bản kiểm tra | Mọi đường tiếp nhận có dùng cùng điều kiện không? |
| Thiếu chứng từ nhưng đã chọn cấp | Chỉ cho phép quyết định cấp sau kết quả đủ | Kết quả chứng từ tại lúc chọn cấp và dấu vết đường đi | Danh mục chứng từ và cách xác minh do ai xác nhận? |
| Sai mốc 20 triệu | Một định nghĩa ngưỡng nhất quán, kiểm tra giá trị biên | Phiên bản quy tắc, kết quả các ca biên và quyết định thực tế | Các thành phần có áp dụng cùng phiên bản không? |
| Không biết sai lần đầu | Giữ lịch sử phân công thay vì ghi đè bản cuối | Định danh từng lần, cấp cũ/mới và thời điểm | Cách quản lý lịch sử và dữ liệu sẵn có là gì? |
| Chưa xác minh bị coi là đủ | Trạng thái chưa xác minh riêng, không đi qua điều kiện đủ | Lý do chưa xác minh, đường xử lý tiếp theo | Hành vi xử lý sự cố còn cần quyết định gì? |
| Không thể đo chờ | Liên kết phân công với lúc người nhận bắt đầu | Mã lượt/lần phân công và hai mốc thời gian | Nguồn mốc bắt đầu có đáng tin cậy và đầy đủ không? |

Đây là đề xuất phân tích cần đối chiếu với khả năng hệ thống và trách nhiệm thực tế. Không mặc định đã có chức năng, không tự gán thẩm quyền phê duyệt ngoại lệ và không đặt thời hạn mới khi đề bài chưa cung cấp.

Nếu có chức năng can thiệp thủ công, phải khảo sát quyền và cách lưu lý do đã được xác nhận. Không suy ra chức năng đó tồn tại chỉ vì mô hình muốn có một nhánh “ngoại lệ”.

## 8. Kiểm soát được thiết kế đúng chưa có nghĩa đang hoạt động đúng

Cần tách ít nhất hai câu hỏi:

1. **Thiết kế:** nếu thực hiện đúng như mô tả, kiểm soát có chặn/phát hiện được rủi ro cần xử lý không?
2. **Vận hành:** trong các trường hợp thực tế được xem xét, kiểm soát có được thực hiện đúng và để lại bằng chứng không?

Ví dụ tài liệu nói phải kiểm tra tiền trước nhưng một đường nhập khác bỏ qua kiểm tra. Thiết kế trên giấy chưa chứng minh mọi đường vận hành đều được kiểm soát. Ngược lại, không thấy vi phạm trong một tập nhỏ không chứng minh không còn khả năng vi phạm.

### Kiểm tra bằng trường hợp cụ thể

Một bộ ca cho quy tắc tiền và cấp có thể gồm:

| Dữ liệu | Kết quả cần kiểm chứng |
|---|---|
| 0; số âm; số dương không nguyên | Không đi tới chọn cấp như phiếu hợp lệ |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Giám đốc |
| 20.000.001 đồng, đủ chứng từ | Giám đốc |
| 25.000.000 đồng, thiếu chứng từ | Trả bổ sung trước chọn cấp |
| Tiền hợp lệ, chưa xác minh được chứng từ | Không mặc định đủ; hành vi xử lý cần căn cứ đã xác nhận |

Ngoài đường đúng, cần kiểm tra phản ứng khi dữ liệu thiếu, khi gửi lại cùng định danh hoặc khi trạng thái thay đổi trong phạm vi có liên quan. Các ca cụ thể phải đi theo yêu cầu và thiết kế thực tế, không tạo thêm chính sách chỉ để đủ danh sách kiểm thử.

Đánh giá hiệu quả cũng cần nhìn tác động phụ: kiểm soát có chặn nhầm hồ sơ hợp lệ, tăng việc làm lại, đẩy chờ ra ngoài hệ thống hoặc làm mất bằng chứng không? Một tỷ lệ lỗi giảm nhưng tỷ lệ chưa đủ dữ liệu tăng không đủ chứng minh chất lượng đã tốt hơn.

## 9. Bài thực hành: phân loại chất lượng và lập giả thuyết

### Đề bài

Dùng quy tắc tại phần 2. Bảng dưới là tám lượt giả lập khác nhau. Số tiền có đơn vị đồng; thời điểm cùng ngày và múi giờ; mốc chốt là 10:00. Đối với K01–K07, bằng chứng được giả định đầy đủ cho các quy tắc áp dụng và thứ tự kiểm tra tiền. Riêng K08 thiếu bằng chứng trạng thái chứng từ tại lúc phân công.

| Lượt | Số tiền | Chứng từ/diễn biến được xác nhận | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| K01 | 19.000.000 | Đủ trước chọn cấp | Trưởng bộ phận | 09:00 | 09:08 |
| K02 | 20.000.000 | Đủ trước chọn cấp; sau sai cấp đã có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| K03 | 25.000.000 | Đủ trước chọn cấp | Giám đốc | 09:10 | 09:35 |
| K04 | 0 | Dừng trước kiểm tra chứng từ/chọn cấp | Chưa chọn | — | — |
| K05 | 25.000.000 | Thiếu tại lúc chọn cấp; chọn giám đốc trước rồi mới trả bổ sung lúc 09:20 | Giám đốc | 09:15 | — |
| K06 | 18.000.000 | Đủ trước chọn cấp; xác nhận còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |
| K07 | 1,5 | Dừng vì số tiền không nguyên | Chưa chọn | — | — |
| K08 | 25.000.000 | Không đủ bằng chứng để biết đủ/thiếu tại lúc phân công | Giám đốc | 09:25 | 09:45 |

Ở K07, 1,5 là giá trị số thập phân, không phải quy định định dạng chuỗi. Không có mốc đúng cấp bắt đầu sau chuyển lại của K02. Dấu “—” không phải 0.

Thực hiện:

1. Phân loại từng lượt thành: tuân thủ trong phạm vi bằng chứng, vi phạm đã xác nhận hoặc chưa đủ bằng chứng. Với K04/K07, giải thích sự khác nhau giữa đầu vào không hợp lệ và kiểm soát xử lý sai.
2. Tính tỷ lệ sai cấp lần đầu trên các lượt hợp lệ, đủ chứng từ và có phân công đầu tiên đã xác minh.
3. Tính tỷ lệ lượt có vi phạm trong nhóm đủ bằng chứng để đánh giá toàn bộ quy tắc áp dụng; báo riêng số lượt chưa đủ bằng chứng.
4. Trong nhóm hợp lệ, đủ chứng từ đã xác minh, tính chờ trung bình của các lần đã bắt đầu và tuổi chờ mở của K06.
5. Nêu ít nhất ba giả thuyết giải thích K02 và bằng chứng phân biệt chúng.
6. Viết một phát hiện về K05 có vị trí, căn cứ, ảnh hưởng và hướng kiểm chứng nguyên nhân.
7. Đề xuất kiểm soát ngăn ngừa và phát hiện cho K02/K05; nêu điều chưa đủ dữ kiện để triển khai.
8. Vì sao chưa thể kết luận K08 tuân thủ chỉ vì cấp thực tế là giám đốc?

### Gợi ý tự đối chiếu: phân loại

| Lượt | Kết luận trong phạm vi bài tập | Lý do |
|---|---|---|
| K01 | Tuân thủ | Tiền hợp lệ, đủ chứng từ, dưới 20 triệu tới trưởng bộ phận |
| K02 | Vi phạm đã xác nhận | Đúng 20 triệu, đủ chứng từ nhưng phân trưởng bộ phận |
| K03 | Tuân thủ | Tiền hợp lệ, đủ chứng từ, từ 20 triệu tới giám đốc |
| K04 | Kiểm soát đầu vào hoạt động đúng trong ca này | Tiền không hợp lệ bị dừng trước đi tiếp |
| K05 | Vi phạm đã xác nhận | Đã chọn cấp trước khi trả bổ sung dù chứng từ thiếu |
| K06 | Tuân thủ về các quy tắc được đánh giá; còn chờ | Phân công đúng cấp; chưa có SLA để kết luận vi phạm thời hạn |
| K07 | Kiểm soát đầu vào hoạt động đúng trong ca này | Số dương nhưng không nguyên bị chặn |
| K08 | Chưa đủ bằng chứng | Chưa xác minh điều kiện chứng từ tại lúc chọn cấp |

Không coi K05 là đạt chỉ vì 25 triệu tương ứng giám đốc khi đủ điều kiện. Việc chưa đủ chứng từ làm quyết định chọn cấp xảy ra quá sớm. Không coi K06 vi phạm chỉ vì đang chờ nếu chưa có quy tắc thời hạn.

### Gợi ý tự đối chiếu: tỷ lệ và thời gian

Nhóm hợp lệ, đủ chứng từ và có lần phân công đầu tiên đã xác minh gồm K01, K02, K03, K06. K02 sai cấp, nên tỷ lệ sai cấp lần đầu là 1/4 = 25%. K05 thiếu chứng từ không thuộc mẫu số định nghĩa này; K08 chưa xác minh được điều kiện cũng không được coi là đủ. Phải báo riêng vi phạm K05 và tình trạng thiếu bằng chứng K08, tránh để chỉ số sai cấp che hai vấn đề đó.

Trong K01–K07 có đủ bằng chứng, hai lượt có vi phạm là K02 và K05. Tỷ lệ lượt có vi phạm trong nhóm đánh giá được là 2/7, xấp xỉ 28,57%. Có một lượt chưa đủ bằng chứng trên tổng tám lượt rà soát, tương ứng 1/8 = 12,5%. Hai tỷ lệ này có mẫu số khác nhau, không cộng chúng thành một tỷ lệ lỗi tổng.

Đối với nhóm hợp lệ, đủ chứng từ đã xác minh: K01 chờ 8 phút, K02 chờ 20 phút ở người nhận lần đầu, K03 chờ 25 phút. Trung bình ba lần đã bắt đầu là (8 + 20 + 25)/3 = 53/3, xấp xỉ 17,67 phút. K06 có tuổi chờ mở 40 phút, từ 09:20 tới 10:00, báo riêng. Không đưa 0 hoặc 40 vào trung bình chờ hoàn tất. Chưa tính được chờ tới khi đúng cấp bắt đầu của K02 vì thiếu mốc đó.

K08 có hai mốc thời gian, nhưng không thuộc nhóm đủ điều kiện đã xác minh của phép tính trên. Không lén thêm vào mẫu số hoặc loại ra mà không nói rõ phạm vi.

### Gợi ý tự đối chiếu: nguyên nhân và kiểm soát

Với K02, có thể xét điều kiện ngưỡng viết sai, dùng phiên bản cũ hoặc có thao tác đổi cấp sau quyết định tự động. Cần xem biểu thức thực sự có hiệu lực, phiên bản, dấu vết nhánh và lịch sử thao tác. Một ca sai ở mốc biên hỗ trợ việc đặt giả thuyết về ngưỡng nhưng chưa tự chứng minh nguyên nhân đó.

Một phát hiện về K05 có thể viết:

> Trong lượt K05, tại lần phân công 09:15, chứng từ được xác nhận còn thiếu nhưng cấp giám đốc đã được chọn; đến 09:20 mới trả bổ sung. Quy tắc yêu cầu trả bổ sung trước chọn cấp. Vì vậy có vi phạm thứ tự và nguy cơ tạo phân công không đủ điều kiện. Cần kiểm tra đường đi, kết quả kiểm tra được sử dụng và điểm cho phép chọn cấp; chưa kết luận do thao tác cá nhân hoặc do thiết kế khi chưa có bằng chứng.

Kiểm soát ngăn ngừa có thể là áp dụng điều kiện tiền/chứng từ trước phân luồng và dùng ngưỡng nhất quán. Kiểm soát phát hiện có thể là đối soát lịch sử phân công với trạng thái tại lúc quyết định, kèm kiểm tra giá trị biên. Cần xác nhận danh mục chứng từ, nguồn trạng thái, quyền thao tác, khả năng lưu phiên bản và cách xử lý chưa xác minh; không tự đặt chính sách ngoại lệ.

K08 chưa được coi là tuân thủ vì cấp giám đốc chỉ đúng khi phiếu hợp lệ và đủ chứng từ. Số tiền đúng và cấp có vẻ đúng không thay thế bằng chứng về điều kiện còn lại.

## 10. Theo dõi sau thay đổi để tránh kết luận quá sớm

Sau khi thay đổi kiểm soát, nên xác định trước phạm vi đánh giá và những gì cần so sánh:

- Cùng định nghĩa lượt, lần phân công và thời điểm đo.
- Cơ cấu số tiền, trạng thái chứng từ và lượng việc tương ứng.
- Tỷ lệ sai cấp cùng số đếm và mẫu số.
- Vi phạm thứ tự, trường hợp chưa xác minh và lỗi dữ liệu còn mở.
- Chờ đã hoàn tất, tuổi chờ mở và tải làm lại.
- Trường hợp bị chặn nhầm hoặc bị đẩy ra ngoài phạm vi quan sát.

Một tỷ lệ từ 25% về 0% trên vài trường hợp không tự chứng minh kiểm soát sẽ luôn đúng. Nếu kỳ sau có ít phiếu ở mốc 20 triệu hoặc mất log của các trường hợp khó, kết quả không thể so trực tiếp mà không giải thích.

BA nên trình bày kết quả với số lượng, điều kiện dữ liệu, giới hạn và những giả thuyết đã/ chưa được kiểm chứng. Khi có nhiều thay đổi đồng thời, cần thận trọng về việc gán toàn bộ tác động cho một thay đổi cụ thể.

## 11. Mẫu kết luận phân tích có căn cứ

Một kết luận phù hợp với dữ liệu bài tập có thể là:

> Trong tám lượt giả lập được rà soát, bảy lượt đủ bằng chứng để đánh giá quy tắc áp dụng; hai lượt có vi phạm đã xác nhận và một lượt còn thiếu bằng chứng chứng từ. Trong bốn lượt hợp lệ, đủ chứng từ có phân công đầu tiên đã xác minh, một lượt sai cấp. Cần kiểm chứng cơ chế ngưỡng của K02 và điểm cho phép chọn cấp trước trả bổ sung ở K05. Chưa có căn cứ kết luận nguyên nhân do cá nhân, chưa có dữ liệu để đánh giá SLA và chưa xác nhận cách xử lý K08.

Cách viết này tách phát hiện, mẫu số, giả thuyết và giới hạn. Nó giúp người quyết định biết điều gì đã đủ căn cứ để sửa, điều gì cần khảo sát thêm và dữ liệu nào cần giữ để nghiệm thu hiệu quả kiểm soát.

Phân tích chất lượng có giá trị khi làm rõ cơ chế tạo sai sót và khả năng để sai sót đi qua, thay vì chỉ tìm nơi quy trách nhiệm. Khi quy tắc, bằng chứng, nguyên nhân và điểm kiểm soát được nối với nhau, BA có thể đề xuất thay đổi cụ thể và đánh giá kết quả sau thay đổi bằng cùng một cách đo.