# Thiết kế thử nghiệm để kiểm chứng giá trị của sáng kiến dữ liệu

## 1. Mục tiêu và đầu ra của bài học

Một bảng điều khiển mới có nhiều người mở chưa chứng minh được quy trình vận hành tốt hơn. Thời gian xử lý giảm sau khi triển khai cũng có thể do ít hồ sơ hơn, thay đổi nhân sự hoặc mùa kinh doanh. BA cần thiết kế cách kiểm chứng trước khi tổ chức đầu tư mở rộng.

Sau bài này, bạn có thể:

- Chuyển một tuyên bố về lợi ích dữ liệu thành giả thuyết có thể bác bỏ.
- Chọn nhóm so sánh, đơn vị phân nhóm và cách đo phù hợp.
- Giữ nguyên quy tắc nghiệp vụ trong khi thử cách hỗ trợ ra quyết định.
- Đặc tả dữ liệu đo lường, ngưỡng an toàn và điều kiện ra quyết định.
- Phân biệt cải thiện chỉ số, bằng chứng về tác động và giá trị kinh tế thực sự.

Đầu ra thực hành là một **bản thiết kế thử nghiệm** đủ để chủ quy trình, nhóm dữ liệu, phát triển và vận hành thống nhất: thử điều gì, với ai, đo thế nào, khi nào dừng và ai được quyết định mở rộng.

## 2. Từ sáng kiến dữ liệu đến giả thuyết giá trị

Sáng kiến dữ liệu có thể là bảng theo dõi công việc, cảnh báo tồn đọng, báo cáo chất lượng dữ liệu hoặc gợi ý quyết định. Giá trị xuất hiện khi thông tin đó làm thay đổi hành động có ích.

Ví dụ chuỗi giả thuyết:

> Ghi nhận đúng trạng thái phiếu → phát hiện phiếu đang chờ và gợi ý đúng cấp duyệt → người điều phối xử lý sớm, ít chuyển nhầm → thời gian chờ giảm → đơn vị giải phóng công việc và giảm công sức sửa sai.

Mỗi mũi tên đều cần bằng chứng. Nếu dữ liệu đúng nhưng người điều phối không nhìn thấy cảnh báo, thử nghiệm chưa kiểm chứng được toàn bộ chuỗi. Nếu họ dùng cảnh báo mà kết quả không đổi, cơ chế tác động có thể không đúng hoặc lợi ích quá nhỏ.

| Thành phần | Câu hỏi BA cần trả lời | Ví dụ |
|---|---|---|
| Vấn đề | Điều gì đang gây tổn thất? | Phiếu đủ điều kiện nằm chờ lâu, có phiếu chuyển nhầm cấp |
| Can thiệp | Cái gì khác giữa hai nhóm? | Có bảng chờ, nhắc việc và gợi ý cấp duyệt |
| Hành vi trung gian | Ai sẽ làm khác đi? | Điều phối viên chuyển đúng và nhắc đúng người |
| Kết quả | Thay đổi nào có ý nghĩa? | Giảm thời gian chờ mà không tăng lỗi duyệt |
| Giá trị | Kết quả giúp tổ chức thế nào? | Giảm công sửa sai, cải thiện khả năng đáp ứng |
| Rủi ro | Có thể làm xấu điều gì? | Lộ thông tin phiếu, gây quá tải thông báo, duyệt sai thẩm quyền |

Không chọn lượt mở báo cáo làm chỉ số thành công duy nhất. Đây là chỉ số sử dụng, giúp giải thích cơ chế nhưng chưa phải lợi ích nghiệp vụ.

### Một giả thuyết có thể kiểm chứng

“Báo cáo giúp làm việc hiệu quả hơn” quá rộng. Có thể viết lại:

> Với các đơn vị tham gia và phiếu đủ điều kiện, gói hỗ trợ bằng dữ liệu làm giảm bình quân thời gian chờ ít nhất 4 giờ so với cách điều phối hiện tại, không làm tăng tỷ lệ chuyển sai cấp quá 0,5 điểm phần trăm và không phát sinh quyết định duyệt sai thẩm quyền.

Con số 4 giờ và 0,5 điểm phần trăm là **ngưỡng giả lập của bài học**, không phải chuẩn chung. Trong dự án, chủ quy trình phải giải thích vì sao mức thay đổi đó đáng để trả chi phí và chấp nhận rủi ro.

## 3. Tình huống xuyên suốt: phiếu đề nghị chi

Doanh nghiệp muốn thử một gói hỗ trợ điều phối gồm:

1. Bảng liệt kê phiếu đủ điều kiện đang chờ, kèm thời gian chờ.
2. Gợi ý cấp duyệt từ dữ liệu phiếu và quy tắc đã được phê duyệt.
3. Nhắc việc cho người phụ trách khi phiếu vượt ngưỡng chờ nội bộ.

Nhóm đối chứng tiếp tục điều phối theo cách hiện tại. Cả hai nhóm dùng cùng cơ chế kiểm tra đầu vào, cùng quyền hạn duyệt và cùng quy tắc. Gói hỗ trợ **không tự phê duyệt phiếu**.

### 3.1. Quy tắc nghiệp vụ phải được khóa trước thử nghiệm

Thứ tự kiểm tra là một phần của yêu cầu, không được thay bằng suy đoán từ số tiền:

| Thứ tự | Điều kiện | Kết quả bắt buộc |
|---|---|---|
| 1 | Số tiền không phải số nguyên dương | Báo đầu vào không hợp lệ; chưa chọn cấp duyệt |
| 2 | Số tiền hợp lệ nhưng thiếu chứng từ | Trả lại để bổ sung; chưa chọn cấp duyệt |
| 3 | Số tiền hợp lệ, đủ chứng từ và dưới 20.000.000 đồng | Trưởng bộ phận duyệt |
| 4 | Số tiền hợp lệ, đủ chứng từ và từ 20.000.000 đồng | Giám đốc duyệt |

Số tiền tính bằng đồng Việt Nam. Mốc đúng 20.000.000 đồng thuộc cấp giám đốc. “Đủ chứng từ” phải có danh mục kiểm tra được chủ quy trình thống nhất; trong dữ liệu bài học, dùng cờ đã được kiểm tra theo danh mục đó.

Các ca kiểm tra trước khi mở thử nghiệm:

- 0 đồng, số âm, số có phần lẻ hoặc trường trống: không hợp lệ.
- 12.000.000 đồng, thiếu chứng từ: trả bổ sung, không chuyển trưởng bộ phận.
- 25.000.000 đồng, thiếu chứng từ: trả bổ sung, không chuyển giám đốc.
- 19.999.999 đồng, đủ chứng từ: trưởng bộ phận.
- 20.000.000 đồng, đủ chứng từ: giám đốc.

Đây là kiểm tra tính đúng của sản phẩm. Thử nghiệm giá trị chỉ bắt đầu sau khi các ca đó đạt. Một sản phẩm tuân thủ quy tắc vẫn có thể không tạo ra lợi ích đủ lớn để triển khai.

### 3.2. Ranh giới thử nghiệm

Can thiệp chỉ bắt đầu **sau cổng đủ điều kiện** gồm kiểm tra số tiền và chứng từ. Cổng này hoạt động giống nhau ở cả hai nhóm. Nhờ vậy, việc một phiếu đi vào tập đo chính không phụ thuộc vào việc nó có nhận hỗ trợ hay không.

Theo dõi riêng các lần gửi không hợp lệ và trả bổ sung để không che mất gánh nặng ở đầu quy trình. Không đưa chúng vào mẫu số “chuyển sai cấp”, vì ở thời điểm đó hệ thống chưa được chọn cấp duyệt.

Nếu muốn thử cả hướng dẫn bổ sung chứng từ trước cổng này, phải thiết kế lại quần thể đo. Khi can thiệp làm thay đổi khả năng đạt điều kiện, chỉ so sánh những phiếu đã đạt điều kiện ở hai nhóm có thể tạo ra thiên lệch lựa chọn.

## 4. Chọn cách tạo ra phép so sánh đáng tin

Câu hỏi nhân quả là: kết quả của nhóm nhận hỗ trợ sẽ thế nào **nếu chính họ không nhận hỗ trợ**? Không quan sát đồng thời được hai trạng thái đó, nên cần nhóm so sánh hợp lý.

### 4.1. Thiết kế ưu tiên cho tình huống

Giả định có 12 đơn vị vận hành, mỗi đơn vị có người điều phối và bộ phận duyệt riêng, không luân chuyển nhân sự trong kỳ thử. Mỗi đơn vị vẫn có trưởng bộ phận và giám đốc theo đúng thẩm quyền.

Thiết kế đề xuất:

1. Thu thập dữ liệu nền trước thử nghiệm để hiểu khối lượng và biến động.
2. Ghép thành 6 cặp tương đồng về thời gian chờ nền, lượng phiếu và tỷ trọng phiếu từ 20 triệu đồng.
3. Trong từng cặp, phân ngẫu nhiên một đơn vị vào nhóm hỗ trợ, một đơn vị vào đối chứng.
4. Giữ cấu hình đó trong toàn kỳ nhận phiếu.
5. Không đồng thời thay quy chế duyệt, chỉ tiêu nhân sự hay cơ chế thưởng.

**Đơn vị phân nhóm là đơn vị vận hành**, không phải từng phiếu. Những người làm cùng nhau dễ học cách dùng cảnh báo hoặc chia sẻ cách điều phối; chia ngẫu nhiên từng phiếu có thể làm cách làm mới lan sang nhóm đối chứng.

Nếu các đơn vị thực tế dùng chung người duyệt hoặc chung hàng chờ, giả định độc lập không còn chắc chắn. BA phải lập bản đồ luồng công việc và xem lại cấp phân nhóm. Không chia nhóm trên giấy rồi bỏ qua việc một người đang xử lý cả hai nhóm.

### 4.2. Cỡ mẫu phải tính theo nơi được phân nhóm

1.200 phiếu nằm trong 12 đơn vị không tương đương với 1.200 quan sát độc lập. Phiếu trong cùng đơn vị chịu ảnh hưởng chung từ nhân sự, lịch làm việc và cách quản lý.

Trước khi thử, nhóm phân tích cần dùng dữ liệu nền để ước lượng:

- Biến động thời gian chờ giữa và trong các đơn vị.
- Mức tương đồng của phiếu trong cùng đơn vị.
- Tần suất lỗi chuyển cấp, nhất là khi lỗi hiếm.
- Mức cải thiện nhỏ nhất đáng phát hiện, ở đây là 4 giờ theo giả định.
- Số đơn vị và thời gian thu thập cần thiết cho độ bất định chấp nhận được.

Không khẳng định “thử một tháng là đủ” chỉ từ số phiếu. Sáu cặp trong bài là dữ liệu minh họa; chưa có tính toán lực kiểm định thì không bảo đảm đủ cỡ mẫu.

### 4.3. Nếu không thể phân ngẫu nhiên

| Phương án | Khi có thể dùng | Giới hạn cần công bố |
|---|---|---|
| Triển khai theo đợt, có thứ tự ngẫu nhiên | Cuối cùng mọi đơn vị đều phải nhận công cụ | Cần tách tác động theo thời gian và tác động học cách dùng |
| So sánh thay đổi của nhóm triển khai với nhóm chưa triển khai | Có nhóm tương đồng nhưng không được phân ngẫu nhiên | Cần xem xét giả định xu hướng song song; các thay đổi khác vẫn có thể gây nhiễu |
| Trước và sau tại một nhóm | Chỉ đủ điều kiện làm thăm dò ban đầu | Không tách chắc được tác động của công cụ khỏi mùa vụ, nhân sự, khối lượng |

Dữ liệu trước và sau có thể gợi ý lợi ích, nhưng không tự tạo ra bằng chứng nhân quả tương đương thử nghiệm có phân nhóm tốt.

## 5. Hợp đồng đo lường: thống nhất trước khi xem kết quả

BA nên viết định nghĩa chỉ số như viết yêu cầu nghiệm thu: rõ sự kiện, công thức, mẫu số, trường hợp ngoại lệ và chủ sở hữu.

### 5.1. Chỉ số chính: thời gian chờ

Trong bài này:

> Thời gian chờ của một phiếu là số giờ lịch từ lúc phiếu lần đầu đủ điều kiện đến lúc cấp duyệt đúng thực hiện hành động nghiệp vụ đầu tiên.

Cụ thể:

- Mở thông báo hoặc mở màn hình không được tính là hành động nghiệp vụ.
- Ghi nhận quyết định duyệt hoặc từ chối của người đúng thẩm quyền được tính.
- Hành động của người sai cấp không kết thúc thời gian chờ.
- Mốc đủ điều kiện không được đặt lại chỉ vì phiếu bị chuyển qua nhiều hàng chờ.
- Lưu thời điểm máy chủ theo một chuẩn thống nhất; quy đổi thời gian hiển thị không làm thay đổi phép trừ.

Công thức khi đã có đủ hai mốc:

~~~text
wait_hours = (first_correct_authority_action_at - eligible_at) / 1 giờ
~~~

Trong thiết kế theo cặp, tính bình quân của từng đơn vị rồi tính:

~~~text
d_i = mean_wait_control_i - mean_wait_treatment_i
estimated_reduction = tổng d_i / số cặp
~~~

Giá trị dương nghĩa là nhóm hỗ trợ chờ ít hơn. Phép tính này ước lượng hiệu quả bình quân trên đơn vị vận hành, cho mỗi cặp trọng số như nhau. Nếu mục tiêu là hiệu quả bình quân trên toàn bộ phiếu của doanh nghiệp, cần thống nhất cách lấy trọng số trước khi phân tích, không đổi trọng số sau khi thấy kết quả.

Báo cáo thêm trung vị và phân vị cao để phát hiện đuôi chờ dài. Không thay chỉ số chính bằng chỉ số có kết quả đẹp hơn sau khi thử.

### 5.2. Chỉ số chất lượng: tỷ lệ sai cấp

Định nghĩa cho bài học:

> Một phiếu sai cấp nếu ít nhất một lần được chuyển tới cấp không khớp quy tắc trong thời gian theo dõi.

~~~text
wrong_level_rate =
  số phiếu đủ điều kiện có ít nhất một lần chuyển sai cấp
  / tổng số phiếu đủ điều kiện thuộc lứa theo dõi
~~~

Một phiếu chuyển sai ba lần vẫn chỉ tính một phiếu sai trong tỷ lệ này. Có thể đo thêm số lượt chuyển sai để hiểu công sửa lỗi, nhưng phải đặt tên khác.

Tập mẫu số gồm cả phiếu chưa có hành động duyệt đúng. Theo dõi thêm tỷ lệ chưa được định tuyến và tỷ lệ còn mở, để hệ thống không có vẻ “ít sai” chỉ vì không chuyển phiếu đi.

**Chuyển sai cấp** khác **duyệt sai thẩm quyền**. Phiếu chuyển nhầm nhưng được chặn và sửa vẫn là lỗi định tuyến. Một quyết định được thực hiện bởi người không có quyền là sự cố an toàn, không được hòa tan vào tỷ lệ lỗi trung bình.

### 5.3. Chỉ số bảo vệ và chẩn đoán

| Loại | Chỉ số | Vì sao cần |
|---|---|---|
| Bảo vệ | Số quyết định duyệt sai thẩm quyền | Không đánh đổi kiểm soát để lấy tốc độ |
| Bảo vệ | Tỷ lệ phiếu còn mở tại cuối theo dõi | Tránh bỏ phiếu chờ lâu khỏi báo cáo |
| Bảo vệ | Sự cố truy cập hoặc lộ dữ liệu | Báo cáo không được mở rộng quyền xem phiếu |
| Bảo vệ | Công sức điều phối và số thông báo | Tránh giảm chờ bằng cách tăng việc thủ công quá mức |
| Chẩn đoán | Tỷ lệ phiếu có gợi ý đúng và kịp thời | Kiểm tra can thiệp có hoạt động |
| Chẩn đoán | Tỷ lệ người phụ trách nhận, xem và làm theo nhắc việc | Giải thích cơ chế tác động |
| Chẩn đoán | Cơ cấu số tiền, khối lượng và ca làm việc | Phát hiện chênh lệch giữa nhóm |
| Theo dõi đầu vào | Phiếu không hợp lệ, phiếu thiếu chứng từ | Hiểu phần việc ngoài tập đo chính |

Không dùng mức sử dụng công cụ để loại người “không chịu dùng” khỏi phân tích chính. Phân tích theo nhóm được phân ban đầu phản ánh hiệu quả của chính sách triển khai, bao gồm cả khó khăn trong việc sử dụng.

## 6. Dữ liệu tối thiểu để đo và đối soát

Một bảng tổng hợp cuối tháng không đủ giải thích vì sao chỉ số thay đổi. Cần dấu vết sự kiện và bản ghi phân nhóm.

| Trường | Ý nghĩa hoặc yêu cầu |
|---|---|
| request_id | Mã phiếu ổn định qua các lần chuyển |
| unit_id, pair_id | Đơn vị vận hành và cặp đã ghép |
| assigned_group | Nhóm được phân trước khi can thiệp |
| amount_vnd | Số tiền nguyên theo đồng |
| amount_valid, documents_complete | Kết quả kiểm tra và bằng chứng nguồn |
| eligible_at | Thời điểm đạt đủ điều kiện lần đầu |
| rule_version | Phiên bản quy tắc dùng để xác định thẩm quyền |
| event_id, event_type, occurred_at | Mã, loại và thời điểm phát sinh sự kiện |
| received_at | Thời điểm hệ thống đo nhận sự kiện |
| routed_level, actor_authority | Cấp được chuyển và quyền của người thực hiện |
| intervention_version | Phiên bản bảng chờ, gợi ý và nhắc việc |
| first_correct_authority_action_at | Mốc kết quả được suy ra bằng quy tắc đã chốt |
| data_quality_flag | Đánh dấu thiếu, trùng, mốc thời gian bất thường |

Yêu cầu đối soát:

- Khử sự kiện gửi lại theo mã sự kiện trước khi đếm; không xóa một hành động khác chỉ vì có cùng mã phiếu.
- Dựng diễn biến theo thời điểm phát sinh, không mặc định thứ tự nhận là thứ tự nghiệp vụ.
- Không thấy sự kiện không đồng nghĩa với không có hành động. Đối chiếu với nguồn nghiệp vụ trước khi kết luận.
- Phiếu chưa có mốc kết thúc không được gán thời gian chờ bằng 0.
- Báo cáo tỷ lệ thiếu dữ liệu theo từng nhóm. Nếu thiếu lệch giữa nhóm, kết quả có thể bị thiên lệch.
- Kiểm tra bản ghi phân nhóm không bị thay đổi khi nhân sự chuyển đơn vị hoặc gửi lại phiếu.

Phân định trách nhiệm giúp tránh tranh cãi khi dữ liệu lệch:

- Hệ thống phiếu sở hữu dữ kiện gốc và trạng thái nghiệp vụ.
- Hệ thống phân quyền sở hữu thẩm quyền người dùng.
- Lớp báo cáo tạo chỉ số từ nguồn đã đối soát, không tự sửa dữ kiện gốc.
- Chủ quy trình xác nhận định nghĩa nghiệp vụ.
- BA duy trì bảng truy vết từ giả thuyết đến chỉ số, trường dữ liệu và tiêu chí nghiệm thu.

Bảng phân tích chỉ cần mã giả danh và thông tin đủ để tính chỉ số. Không sao chép nội dung chứng từ vào bộ dữ liệu thử nghiệm nếu không cần.

## 7. Vận hành thử nghiệm mà không làm sai phép thử

### Trước khi mở

1. **Chốt bản thiết kế:** giả thuyết, quần thể, phân nhóm, chỉ số chính, cách phân tích và điều kiện quyết định.
2. **Kiểm tra quy tắc:** có ca số tiền không hợp lệ, thiếu chứng từ, sát và đúng mốc 20 triệu đồng.
3. **Chạy thử đo lường:** kiểm tra cùng một phiếu cho ra chỉ số giống nhau khi đối soát thủ công và tự động.
4. **Kiểm tra phân nhóm:** nhóm đã được tạo đúng theo thiết kế, chưa bị chọn lại vì “nhóm này dễ thành công hơn”.
5. **Kiểm tra an toàn:** quyền xem, quyền duyệt, nội dung nhắc việc và khả năng quay lại cách điều phối cũ.
6. **Ước lượng cỡ mẫu:** nếu không đủ số đơn vị, ghi rõ đây là thăm dò thay vì thử nghiệm xác nhận.

Có thể chạy một kỳ kiểm tra đo lường khi hai nhóm còn dùng cùng cách làm, thường gọi là A/A. Mục đích là phát hiện lỗi phân nhóm và ghi nhận, không phải chứng minh hai nhóm “giống hệt nhau”.

### Trong khi chạy

Ví dụ kế hoạch giả lập: nhận phiếu trong bốn tuần, theo dõi mỗi phiếu thêm tối đa 14 ngày lịch kể từ lúc đủ điều kiện. Chỉ khóa dữ liệu khi phiếu nhận cuối cùng đã có đủ cửa sổ theo dõi.

- Xem chỉ số an toàn hằng ngày.
- Ghi lại ngày nghỉ, thay người duyệt, gián đoạn hệ thống và sự kiện kinh doanh lớn.
- Không dừng sớm chỉ vì một vài ngày đầu cho kết quả thuận lợi.
- Không âm thầm chỉnh ngưỡng nhắc việc hoặc nội dung gợi ý giữa kỳ.
- Nếu buộc phải sửa lỗi, ghi phiên bản, phạm vi ảnh hưởng và quyết định thử lại hoặc phân tích theo giai đoạn.

Nếu có phiếu chưa được xử lý sau 14 ngày, đó là quan sát chưa biết thời gian kết thúc đầy đủ. Trước khi chạy, phải chọn cách xử lý, chẳng hạn phân tích thời gian đến sự kiện có kiểm duyệt phải, hoặc thước đo thời gian giới hạn ở 14 ngày. Không chỉ lấy phiếu đã xong để tính bình quân. Dữ liệu thực hành ở phần sau giả định tất cả phiếu đều có mốc kết thúc trong cửa sổ này.

### Dừng vì an toàn khác với kết luận không hiệu quả

Một quyết định duyệt sai thẩm quyền hoặc sự cố lộ dữ liệu có thể kích hoạt tạm dừng ngay theo thỏa thuận với chủ kiểm soát. Tạm dừng để sửa không chứng minh sáng kiến không có giá trị; nó cho thấy chưa đủ điều kiện vận hành an toàn.

Lưu nhật ký: ai yêu cầu dừng, bằng chứng gì, ảnh hưởng tới phiếu nào, phương án dự phòng và điều kiện khởi động lại.

## 8. Đọc kết quả: mức cải thiện, độ bất định và giới hạn

Bản kết luận cần trả lời ba câu hỏi khác nhau:

1. **Ước lượng tác động là bao nhiêu?** Ví dụ giảm 6 giờ.
2. **Ước lượng đó bất định đến đâu?** Cần khoảng tin cậy hoặc phân tích tương đương phù hợp thiết kế.
3. **Mức tác động có đáng để triển khai không?** Cần chi phí, rủi ro và năng lực vận hành.

Trong thiết kế theo cặp, phân tích phải giữ cấu trúc cặp và đơn vị phân nhóm. Có thể dùng kiểm định ngẫu nhiên hóa theo cách phân nhóm đã thực hiện, hoặc phương pháp ước lượng theo cụm phù hợp. Không tính độ chắc chắn như thể mọi phiếu là độc lập.

Một ngưỡng quyết định minh họa, cần chốt trước:

| Điều kiện | Yêu cầu |
|---|---|
| Hiệu quả chính | Ước lượng giảm ít nhất 4 giờ và bằng chứng bất định cho thấy tác động khác 0 theo kế hoạch phân tích |
| Sai cấp | Cận trên của mức tăng tỷ lệ sai cấp không vượt 0,5 điểm phần trăm |
| An toàn | Không có quyết định sai thẩm quyền; không có sự cố dữ liệu chưa được xử lý |
| Đo lường | Dữ liệu đạt yêu cầu đầy đủ và đối soát đã thỏa thuận |
| Kinh tế | Có phương án thu được lợi ích đủ bù chi phí và rủi ro |

Giảm từ 3% xuống 1% là giảm **2 điểm phần trăm**, tương đương giảm tương đối khoảng 66,7%. Hai cách diễn đạt không được thay thế tùy ý.

Một chỉ số có vẻ tốt hơn nhưng khoảng bất định còn rộng chưa đủ cho kết luận chắc chắn. “Chưa đủ bằng chứng” cũng không đồng nghĩa với “không có tác động”.

Phân tích riêng phiếu dưới và từ 20 triệu đồng có thể giúp hiểu cơ chế. Nếu chưa định trước và chưa đủ cỡ mẫu, coi đó là phân tích khám phá, không dùng để tuyên bố chắc chắn rằng công cụ chỉ hiệu quả với một cấp duyệt.

## 9. Chuyển kết quả vận hành thành giá trị

Giảm thời gian chờ không tự chuyển thành cùng số giờ lao động tiết kiệm. Một phiếu nằm chờ sáu giờ không có nghĩa là một nhân viên làm việc liên tục sáu giờ cho phiếu đó.

Cần đo riêng:

- **Thời gian chờ:** chất lượng dòng chảy công việc.
- **Thời gian thao tác thực tế:** công sức con người bỏ ra.
- **Lợi ích tài chính:** tiền thực sự giảm chi hoặc giá trị tăng thêm đã có cơ chế thu được.

Ví dụ mô hình giá trị giả lập:

~~~text
Số giờ năng lực giải phóng mỗi tháng
= số phiếu/tháng × số phút thao tác giảm/phiếu / 60
  × tỷ lệ áp dụng × tỷ lệ năng lực có thể sử dụng lại

Giá trị năng lực quy đổi
= số giờ giải phóng × đơn giá lao động quy đổi

Giá trị ròng quy đổi mỗi tháng
= giá trị năng lực quy đổi - chi phí vận hành tăng thêm
~~~

Chi phí cần gồm triển khai, tích hợp, duy trì dữ liệu, vận hành, hướng dẫn người dùng và xử lý cảnh báo. Không tính trùng công sửa sai đã nằm trong số phút thao tác giảm.

Nếu nhân sự vẫn được trả lương như cũ và phần thời gian giải phóng chưa dùng cho việc có ích, giá trị năng lực không phải tiền mặt tiết kiệm. Cách gọi phù hợp là “giá trị năng lực quy đổi”, kèm giả định, thay vì cam kết giảm ngân sách.

## 10. Bài thực hành

### 10.1. Đề bài

Bạn là BA chịu trách nhiệm chuẩn bị quyết định cho gói hỗ trợ điều phối ở trên.

Dữ liệu sau hoàn toàn giả lập, không thuộc bài lựa chọn CRM, nhà cung cấp hay bài đối soát hoàn tiền. Có 6 cặp đơn vị được phân ngẫu nhiên như thiết kế. Mỗi đơn vị có đúng 100 phiếu đủ điều kiện; tất cả đã có hành động đầu tiên của đúng cấp trong vòng 14 ngày. Không có dữ liệu thiếu và không có quyết định duyệt sai thẩm quyền.

Ngoài 100 phiếu đủ điều kiện của mỗi đơn vị, có 10 phiếu chưa qua cổng kiểm tra đầu vào. Các phiếu này được ghi nhận riêng, không vào tập đo chính. Can thiệp không tác động trước cổng đó.

| Cặp | Chờ bình quân đối chứng, giờ | Chờ bình quân hỗ trợ, giờ | Phiếu sai cấp đối chứng / 100 | Phiếu sai cấp hỗ trợ / 100 |
|---|---:|---:|---:|---:|
| 1 | 32 | 26 | 4 | 2 |
| 2 | 26 | 22 | 3 | 1 |
| 3 | 24 | 19 | 2 | 1 |
| 4 | 30 | 22 | 4 | 1 |
| 5 | 22 | 15 | 2 | 0 |
| 6 | 22 | 16 | 3 | 1 |

Giả định thêm để lập mô hình giá trị, **chưa được chứng minh bởi bảng kết quả**:

- Khi dùng công cụ, công sức thao tác giảm 3 phút trên một phiếu đủ điều kiện.
- Lượng phiếu đủ điều kiện toàn doanh nghiệp là 6.000 phiếu/tháng.
- Đơn giá lao động quy đổi là 120.000 đồng/giờ.
- Chi phí triển khai một lần là 132.000.000 đồng.
- Chi phí vận hành tăng thêm là 14.000.000 đồng/tháng.
- Kịch bản cơ sở: áp dụng 100%, toàn bộ năng lực giải phóng có thể dùng lại.
- Kịch bản thận trọng: áp dụng 70%, chỉ 50% năng lực giải phóng dùng lại được.

Thực hiện:

1. Viết giả thuyết và xác định đơn vị phân nhóm, đơn vị quan sát, chỉ số chính.
2. Tính mức giảm chờ theo từng cặp và bình quân.
3. Tính tỷ lệ sai cấp của mỗi nhóm và mức thay đổi theo điểm phần trăm.
4. Giải thích có được dùng tổng 1.320 phiếu làm mẫu số tỷ lệ sai cấp không.
5. Viết kết luận mà dữ liệu hiện có hỗ trợ; nêu điều còn thiếu trước khi mở rộng.
6. Tính giá trị ròng quy đổi mỗi tháng trong hai kịch bản. Có thể hứa tiết kiệm tiền mặt không?
7. Viết ba tiêu chí nghiệm thu cho lớp đo lường và một điều kiện dừng an toàn.

**Dừng ở đây để tự làm trước khi đọc phần đối chiếu.**

## 11. Tự đối chiếu

### 11.1. Thiết kế và phép tính

- Giả thuyết có thể dùng ngưỡng giảm ít nhất 4 giờ, đi kèm ràng buộc sai cấp và an toàn đã nêu.
- Đơn vị phân nhóm: đơn vị vận hành. Đơn vị quan sát: phiếu; hiệu quả chính được tổng hợp theo cặp đơn vị.
- Chỉ số chính: thời gian chờ từ đủ điều kiện đến hành động nghiệp vụ đầu tiên của đúng cấp.

Chênh lệch theo cặp:

~~~text
32 - 26 = 6 giờ
26 - 22 = 4 giờ
24 - 19 = 5 giờ
30 - 22 = 8 giờ
22 - 15 = 7 giờ
22 - 16 = 6 giờ

Bình quân giảm = (6 + 4 + 5 + 8 + 7 + 6) / 6 = 6 giờ
~~~

Do số phiếu ở mỗi đơn vị bằng nhau, bình quân theo nhóm cũng bằng:

- Đối chứng: 156 / 6 = 26 giờ.
- Hỗ trợ: 120 / 6 = 20 giờ.
- Giảm tương đối: 6 / 26 ≈ 23,1%.

Sai cấp:

~~~text
Đối chứng: (4 + 3 + 2 + 4 + 2 + 3) / 600 = 3%
Hỗ trợ:   (2 + 1 + 1 + 1 + 0 + 1) / 600 = 1%
Thay đổi hỗ trợ trừ đối chứng = 1% - 3% = -2 điểm phần trăm
~~~

Tổng có 1.200 phiếu đủ điều kiện và 120 phiếu chưa qua cổng, tức 1.320 phiếu ghi nhận. Không dùng 1.320 làm mẫu số chung để tính tỷ lệ sai cấp của một nhóm. Mẫu số mỗi nhóm là 600 phiếu đủ điều kiện của nhóm đó. Không chia các phiếu sai cấp cho số lượt chuyển, vì đó là một chỉ số khác.

### 11.2. Kết luận phù hợp với bằng chứng

Một kết luận ngắn có thể là:

> Trong dữ liệu giả lập của 6 cặp đơn vị, nhóm nhận gói hỗ trợ có thời gian chờ bình quân thấp hơn 6 giờ; tỷ lệ phiếu chuyển sai cấp là 1%, so với 3% ở đối chứng. Chưa ghi nhận quyết định sai thẩm quyền. Đây là kết quả mô tả thuận lợi. Trước quyết định mở rộng, cần hoàn tất phân tích độ bất định theo phân nhóm cụm, đánh giá ngưỡng sai cấp và kiểm chứng công sức thao tác thực tế.

Bảng tổng hợp chưa cung cấp trung vị hoặc phân vị cao nên không suy ra rằng “mọi phiếu đều nhanh hơn” hoặc “không còn phiếu chờ lâu”.

Cũng không thể biết thành phần nào trong gói hỗ trợ tạo ra tác động: bảng chờ, gợi ý cấp duyệt hay nhắc việc. Muốn tách tác động từng thành phần cần thiết kế thêm, không suy diễn từ thử nghiệm cả gói.

### 11.3. Giá trị kinh tế theo giả định

Kịch bản cơ sở:

~~~text
Giờ giải phóng = 6.000 × 3 / 60 = 300 giờ/tháng
Giá trị năng lực quy đổi = 300 × 120.000 = 36.000.000 đồng/tháng
Giá trị ròng quy đổi = 36.000.000 - 14.000.000
                    = 22.000.000 đồng/tháng

Thời gian bù chi phí đơn giản theo giá trị quy đổi
= 132.000.000 / 22.000.000 = 6 tháng
~~~

Kịch bản thận trọng:

~~~text
Giờ có thể dùng lại = 300 × 70% × 50% = 105 giờ/tháng
Giá trị năng lực quy đổi = 105 × 120.000 = 12.600.000 đồng/tháng
Giá trị ròng quy đổi = 12.600.000 - 14.000.000
                    = -1.400.000 đồng/tháng
~~~

Kịch bản thận trọng không có thời gian bù chi phí dương theo mô hình đơn giản này. Muốn mở rộng cần giảm chi phí, tăng khả năng dùng lại năng lực hoặc chứng minh lợi ích khác mà chưa tính trùng.

Mốc 6 tháng không phải cam kết hoàn vốn tiền mặt. Nó chưa xét giá trị thời gian của tiền, thời gian tăng dần mức áp dụng và nhiều rủi ro triển khai. Đặc biệt, giả định giảm 3 phút thao tác cần đo riêng; không lấy mức giảm chờ 6 giờ để thay thế.

### 11.4. Tiêu chí nghiệm thu và dừng

Ví dụ tiêu chí đo lường:

1. Với cùng mã phiếu và phiên bản quy tắc, lớp đo xác định đúng cấp ở 19.999.999 và 20.000.000 đồng; phiếu thiếu chứng từ không có sự kiện chọn cấp hợp lệ.
2. Gửi lại cùng mã sự kiện không làm tăng số phiếu sai cấp hoặc thay mốc đủ điều kiện; nhận sự kiện muộn vẫn tái dựng đúng diễn biến.
3. Phiếu chưa có hành động đúng cấp xuất hiện trong báo cáo phiếu còn mở, không bị gán chờ bằng 0 hoặc biến mất khỏi lứa theo dõi.

Ví dụ điều kiện dừng: phát hiện một quyết định duyệt sai thẩm quyền thì tạm dừng gói hỗ trợ tại phạm vi bị ảnh hưởng, bảo toàn dấu vết, chuyển về cách điều phối dự phòng và để chủ kiểm soát quyết định điều kiện mở lại.

## 12. Mẫu bản thiết kế một trang

~~~text
Tên sáng kiến và phiên bản:
Chủ quyết định / chủ quy trình / BA / chủ dữ liệu:

Vấn đề và bằng chứng nền:
Chuỗi tác động kỳ vọng:
Giả thuyết và mức cải thiện tối thiểu có ý nghĩa:

Quần thể và điều kiện vào:
Cách kiểm tra điều kiện độc lập với can thiệp:
Đơn vị phân nhóm / quan sát:
Cách tạo nhóm so sánh, kiểm soát lan truyền giữa nhóm:

Khác biệt duy nhất giữa các nhóm:
Quy tắc, quyền hạn và thay đổi bị khóa:

Chỉ số chính, mốc bắt đầu và kết thúc:
Chỉ số bảo vệ, mẫu số và ngưỡng:
Chỉ số chẩn đoán:

Nguồn dữ liệu / người sở hữu / cách đối soát:
Xử lý phiếu còn mở, dữ liệu thiếu, trùng và đến muộn:
Cỡ mẫu, kỳ nhận phiếu, kỳ theo dõi:
Kế hoạch phân tích theo thiết kế phân nhóm:

Điều kiện dừng và phương án dự phòng:
Điều kiện mở rộng / điều chỉnh / dừng:
Chi phí, lợi ích, giả định và cách kiểm chứng:
Người ký quyết định và ngày đánh giá lại:
~~~

## 13. Điểm cần nhớ

- Khóa giả thuyết, cách đo và quy tắc quyết định trước khi xem kết quả.
- Giữ nguyên tính đúng nghiệp vụ; thử cách hỗ trợ không cho phép bỏ kiểm soát.
- Nhóm so sánh và đơn vị phân nhóm quyết định mức đáng tin của kết luận.
- Đo thời gian chờ và tỷ lệ sai cấp bằng định nghĩa có thể đối soát, không bằng tên chỉ số mơ hồ.
- Báo cáo tác động cùng độ bất định và giới hạn áp dụng.
- Chỉ hứa giá trị khi đã nêu rõ cơ chế thu lợi ích, chi phí và giả định cần kiểm chứng.
