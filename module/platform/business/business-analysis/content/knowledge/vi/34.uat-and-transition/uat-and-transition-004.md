# Chuẩn bị người tham gia, môi trường và dữ liệu kiểm thử

Một phiên UAT có thể mất giá trị dù người dùng đã có mặt đúng giờ. Họ không mở được đúng phiếu, môi trường chạy bản cũ, dữ liệu đã bị ca trước thay đổi hoặc tích hợp đang trả kết quả dựng sẵn mà không ai biết. Khi đó, nhóm dễ nhầm một vấn đề chuẩn bị thành lỗi sản phẩm, hoặc nhầm một lần trình diễn thuận lợi thành bằng chứng đáp ứng nghiệp vụ.

Chuẩn bị UAT là nối **người phù hợp, điều kiện thực hiện phù hợp và dữ liệu đủ nghĩa** với từng nhiệm vụ kiểm chứng. Không chỉ kiểm tra ba danh sách riêng “đã mời người”, “đã có môi trường”, “đã nạp dữ liệu”. Cần biết người nào có thể thực hiện ca nào, trên đối tượng nào, ở phiên bản nào và thu được bằng chứng gì.

Bài học sử dụng dữ liệu và phân vai giả lập. Không có việc tạo tài khoản, nạp dữ liệu hoặc thao tác hệ thống thật được thực hiện trong bài. Các bảng là mẫu làm việc cần được điền bằng nguồn và trách nhiệm của bối cảnh thực tế.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Chọn người tham gia theo công việc và câu hỏi nghiệp vụ cần kiểm chứng.
- Phân biệt người thực hiện, người hỗ trợ, người xác nhận kết quả và người quyết định nghiệm thu.
- Kiểm tra bản dựng, cấu hình, tích hợp, quyền và công cụ thu bằng chứng theo phạm vi ca.
- Chuẩn bị dữ liệu giả lập hoặc dữ liệu được cung cấp có kiểm soát, giữ đúng hạt và quan hệ.
- Tạo đủ trường hợp hợp lệ, thiếu, sai, biên và chưa xác minh.
- Quản lý dữ liệu ban đầu, dữ liệu sau chạy và điều kiện chạy lại.
- Ghi rõ phần mô phỏng, phần bị chặn và giới hạn của kết luận UAT.

ISTQB nêu người, công cụ, môi trường, dữ liệu và tài liệu kiểm thử là các tiền đề điển hình cần xét khi bắt đầu hoạt động. Bài áp dụng ý này vào việc chuẩn bị từng nhóm ca UAT, với bằng chứng tương xứng mục tiêu thay vì chỉ xác nhận tài nguyên đã tồn tại. [ISTQB CTFL 4.0.1 — Entry Criteria and Exit Criteria](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf#page=49)

## 2. Bắt đầu từ nhiệm vụ kiểm chứng

### 2.1. Nêu rõ muốn người dùng chứng minh điều gì

Một mục tiêu như “người dùng thử hệ thống” chưa đủ để biết cần chuẩn bị ai và dữ liệu nào. Có thể cụ thể hóa:

> Trong phạm vi kiểm tra phiếu chi phí trước chọn cấp, người tham gia thực hiện các tình huống hợp lệ, thiếu chứng từ và tiền không hợp lệ; đối chiếu kết quả thực tế với quy tắc đã xác nhận.

Câu này chưa bao phủ phê duyệt cuối, thanh toán hoặc mọi quyền sửa phiếu. Nếu các phần đó thuộc UAT, phải bổ sung nguồn và ca tương ứng.

Trước khi chuẩn bị, xác định:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Mục tiêu | Nhu cầu hoặc kết quả nghiệp vụ nào cần bằng chứng? |
| Phạm vi | Bắt đầu ở đâu, kết thúc ở đâu, phần nào ngoài phạm vi? |
| Căn cứ | Quy tắc, To-Be, yêu cầu và tiêu chí nào; phiên bản nào? |
| Người thực hiện | Ai có kiến thức và thực tế làm phần việc cần kiểm chứng? |
| Điều kiện | Quyền, trạng thái, dữ liệu và phụ thuộc nào cần có? |
| Quan sát | Màn hình, dữ liệu hay sự kiện nào chứng minh kết quả? |
| Giới hạn | Phần nào mô phỏng, chưa có nguồn hoặc chưa thể kiểm tra? |

### 2.2. Chuẩn bị theo ca, không chỉ theo phòng ban

Một phòng ban có thể có nhiều vai trò hoặc phạm vi dữ liệu. Một môi trường có thể đáp ứng ca giao diện nhưng chưa đáp ứng ca tích hợp. Một bộ dữ liệu có thể đủ tính ngưỡng nhưng thiếu bằng chứng lịch sử để đo sai cấp lần đầu.

Vì vậy, đơn vị quản lý hữu ích là:

**Ca/nhóm ca → vai trò → đối tượng dữ liệu → môi trường/phiên bản → phụ thuộc → bằng chứng.**

Không bắt buộc một dòng cho từng thao tác nhỏ. Chọn mức đủ để không bỏ lỡ điều kiện làm kết quả không thể tin cậy.

### 2.3. Nhận diện bộ phiên bản làm căn cứ

Nên biết:

- Phiên bản quy tắc/yêu cầu.
- Phiên bản kịch bản và tiêu chí.
- Bản dựng, cấu hình hoặc mô hình quyết định được dùng.
- Phiên bản hợp đồng tích hợp nếu liên quan.
- Bộ dữ liệu và trạng thái ban đầu.
- Nguồn bằng chứng, mốc chốt nếu có.

Các số phiên bản không cần giống nhau. Điều cần là biết chúng được dùng cùng nhau trong phạm vi nào. “Bản mới nhất” có thể thay đổi trong khi UAT đang chạy, nên không đủ để tái dựng kết quả.

## 3. Chuẩn bị người tham gia

### 3.1. Chọn người theo năng lực xác nhận công việc

Người tham gia nên biết công việc, dữ kiện và hệ quả của kết quả. Không chỉ chọn người có thời gian hoặc người đã dự nhiều cuộc họp.

| Nhóm trách nhiệm | Giá trị trong UAT | Phần cần chuẩn bị |
|---|---|---|
| Người trực tiếp làm nghiệp vụ | Phát hiện thao tác hoặc thông tin không phù hợp công việc | Nhiệm vụ, ngữ cảnh, ca và quyền phù hợp |
| Đại diện nguồn quy tắc | Giải thích điều kiện và trường hợp chưa rõ | Căn cứ và cách tiếp nhận câu hỏi |
| Điều phối UAT/BA | Giữ phạm vi, truy vết, dữ kiện và câu hỏi | Kế hoạch, tài liệu nguồn và nơi ghi kết quả |
| Kiểm thử | Hỗ trợ ca, bằng chứng và quản lý phát hiện | Tiêu chí, bản dựng và cách phân loại |
| Kỹ thuật/môi trường | Chẩn đoán điều kiện thực hiện, cấu hình và lỗi kỹ thuật | Danh mục thành phần, đầu mối và bằng chứng |
| Dữ liệu/tích hợp | Xác nhận nghĩa, quan hệ, nguồn và chặng xử lý | Từ điển, ánh xạ, tập mẫu và nguồn quan sát |
| Người quyết định nghiệm thu | Xem mức đáp ứng trong phạm vi được giao | Hồ sơ kết quả, giới hạn và căn cứ quyền |

Bảng mô tả loại trách nhiệm, không gán thẩm quyền thật cho chức danh. Một người có thể làm nhiều phần, nhưng phải biết họ đang xác nhận điều gì.

### 3.2. Đại diện phải có phạm vi

Cần ghi người tham gia đại diện cho:

- Công việc hoặc nhóm người dùng nào.
- Đơn vị hoặc loại đối tượng nào.
- Phạm vi trường hợp họ có thể xác nhận.
- Những phần cần người khác bổ sung.
- Cơ chế đưa câu hỏi về nhóm nếu họ là đại diện.

Một người giải đúng ba ca chưa tự chứng minh mọi đơn vị đã được đại diện. Ngược lại, không cần mời toàn bộ người dùng nếu có cơ chế đại diện phù hợp và giới hạn được hiểu rõ.

### 3.3. Phân biệt thực hiện với quyết định

Người thực hiện có thể xác nhận kết quả họ quan sát. Người hỗ trợ có thể xác nhận một cấu hình hoặc dữ kiện. Quyền nghiệm thu và quyền chấp nhận rủi ro phải được xác định riêng theo cơ chế thực tế.

Không mặc định BA, tester hoặc người có chức danh cao nhất trong buổi thử được ký toàn bộ. Việc chuẩn bị cần biết ai trả lời câu hỏi nghiệp vụ, ai nhận phát hiện và ai quyết định điều nằm ngoài phạm vi người thực hiện.

Nếu chưa rõ quyền ký, vẫn có thể chuẩn bị dữ liệu và bằng chứng độc lập. Không tạo một quyền tạm thời chỉ để lịch UAT đủ tên.

### 3.4. Lịch tham gia gắn với phụ thuộc

Cần phối hợp thời gian người thực hiện với:

- Khoảng môi trường và bản dựng sẵn dùng theo kế hoạch thực tế.
- Bên tích hợp hoặc người cung cấp dữ kiện cần có mặt.
- Dữ liệu sẵn ở trạng thái ban đầu.
- Người tiếp nhận khi có ca bị chặn.
- Cách xử lý khi người đại diện vắng.

Không tự đặt số ngày, thời lượng buổi hoặc tỷ lệ tham gia. Thời gian cần được thống nhất theo nhiệm vụ, tải công việc và khả năng chuẩn bị, không chỉ theo ngày dự kiến nghiệm thu.

### 3.5. Hướng dẫn đủ để thực hiện, không dạy thuộc đáp án

Người tham gia cần biết:

1. Mục đích và phạm vi của phiên.
2. Cách truy cập và nhận diện đúng môi trường.
3. Cách tìm dữ liệu được phân công.
4. Nhiệm vụ và nguồn tra cứu hợp lệ.
5. Cách lưu kết quả, nêu lỗi và hỏi khi chưa rõ.
6. Phần mô phỏng và điều không được kết luận từ phiên.
7. Cách dừng ca khi tiền đề không còn phù hợp.

Khi thẩm định cách hiểu hoặc khả năng làm việc, tránh chỉ dẫn từng nút rồi báo người dùng tự hoàn thành. Nếu có hỗ trợ, ghi mức hỗ trợ. Được hướng dẫn không làm kết quả vô ích, nhưng phải hiểu nó chứng minh điều gì.

### 3.6. Kiểm tra hiểu bằng một tình huống chuẩn bị

Trước khi dùng nhiều ca, có thể nhờ người tham gia giải thích:

- Họ đang thử phần việc nào.
- Dữ liệu nào được dùng.
- Tiêu chí nào làm kết quả đạt.
- Nếu không mở được đúng phiếu thì ghi bị chặn hay không đạt.
- Nếu tài liệu và hệ thống khác nhau thì hỏi ở đâu.

Đây là cách kiểm tra điều kiện làm việc, không phải một kỳ thi năng lực nhân sự. Chưa rõ nhiệm vụ thì làm rõ trước khi thu kết quả khó diễn giải.

## 4. Chuẩn bị môi trường kiểm thử

### 4.1. Môi trường phải đáp ứng mục tiêu, không chỉ truy cập được

Một URL mở được mới chứng minh một phần khả năng truy cập. Cần kiểm tra các thành phần mà ca thực sự sử dụng.

| Thành phần | Nội dung cần nhận diện/xác minh |
|---|---|
| Bản dựng | Đúng phiên bản ứng viên và phần thay đổi liên quan |
| Cấu hình | Những tham số, mô hình quyết định hoặc tính năng có thể đổi hành vi |
| Giao diện | Luồng và thiết bị/cách sử dụng nằm trong phạm vi UAT |
| Dịch vụ xử lý | Điểm nhận yêu cầu và hành vi cần kiểm chứng |
| Tích hợp | Đầu gửi/nhận, hợp đồng, bên trung gian và thành phần thật/mô phỏng |
| Dữ liệu | Bộ mẫu, mã đối tượng, trạng thái ban đầu và nguồn tham chiếu |
| Quyền | Chủ thể, hành động, đối tượng và trạng thái phù hợp |
| Quan sát | Log, sự kiện, dữ liệu đối soát hoặc kết quả có thể truy xuất |
| Công cụ ghi nhận | Ca, phát hiện, ảnh/tệp minh chứng và liên kết phiên bản |
| Phụ thuộc vận hành | Lịch khả dụng, người tiếp nhận và thay đổi có thể làm gián đoạn |

Không cần sao chép toàn bộ môi trường vận hành để kiểm chứng một phần hẹp. Nhưng những khác biệt ảnh hưởng kết luận phải được ghi và có cách xử lý.

### 4.2. Ghi khác biệt so với bối cảnh sử dụng

Mẫu bảng:

| Khác biệt | Phạm vi ca ảnh hưởng | Có thể kiểm chứng điều gì? | Chưa thể kết luận điều gì? |
|---|---|---|---|
| Nguồn chứng từ được dựng bằng dữ kiện mẫu | Logic điều kiện và chọn cấp | Đường đi với trạng thái đã cho | Nguồn thực tế xác nhận đầy đủ hoạt động đúng |
| Dịch vụ thông báo là mô phỏng | Tạo yêu cầu thông báo | Nội dung và điều kiện phát yêu cầu nếu có bằng chứng | Tin thật được phát hoặc nhận cuối đã đọc |
| Dữ liệu nhỏ hơn vận hành | Ca chức năng | Kết quả các tình huống được dựng | Hiệu năng/khả năng tải chưa được đo |
| Tài khoản thử có phạm vi rộng hơn vai trò thực | Ca truy cập/phân quyền | Một số thao tác trong bối cảnh quyền rộng | Quyền thật theo vai trò đã đúng |
| Báo cáo dùng tệp mẫu | Diễn giải công thức | Tính và trình bày theo dữ liệu mẫu | Dòng sự kiện vận hành ghi đủ và đúng nghĩa |

Các hàng là ví dụ giả lập. Không mặc định mọi UAT có những khác biệt này. Hãy ghi đúng điều đang có thay vì điền theo mẫu.

### 4.3. Bản mô phỏng cần có nhãn và hợp đồng

Nếu dùng stub, mock hoặc dữ liệu dựng sẵn, cần biết:

- Mô phỏng phần nào và ai quản lý.
- Đầu vào nào được chấp nhận.
- Kết quả trả theo kịch bản nào.
- Có tình huống thiếu, lỗi, trùng hoặc muộn phù hợp không.
- Bằng chứng nào là thật và bằng chứng nào do mô phỏng tạo.
- Phần nào phải kiểm chứng tiếp với thành phần thực tế.

Một mock luôn trả “đầy đủ” sẽ không giúp kiểm tra nhánh thiếu chứng từ. Một nguồn chỉ trả sự kiện theo thứ tự đẹp chưa bao phủ yêu cầu xử lý sai thứ tự.

Thực thi tốt với mock có thể là bằng chứng có ích trong phạm vi, nhưng không được đổi nhãn thành đã kiểm chứng toàn bộ tích hợp thật.

### 4.4. Tài khoản theo vai trò và đối tượng

Để kiểm tra một hành động, cần biết:

- Tài khoản thuộc vai trò hoặc thuộc tính nào.
- Có quan hệ gì với đối tượng dữ liệu.
- Được phép xem, tạo, sửa hoặc xử lý trong trạng thái nào.
- Những hành động không được phép.
- Nguồn xác nhận chính sách.

Không dùng một tài khoản quản trị rộng cho mọi ca rồi kết luận phân quyền đúng. Cũng không tự cấp thêm quyền chỉ để tránh ca bị chặn khi chưa biết quyền cần có.

Mã tài khoản trong kế hoạch có thể là mã nhận diện, không phải mật khẩu. Thông tin đăng nhập phải được cấp và sử dụng theo cơ chế phù hợp; không đưa mật khẩu hoặc token thật vào ca/tệp kết quả dùng chung.

Người kiểm thử có thể có quyền đọc bằng chứng ở công cụ khác. Quyền đọc đó không tự cho phép sửa dữ liệu hoặc thực hiện nghiệp vụ trên mọi đối tượng.

### 4.5. Tách hành động thử khỏi tác động ngoài phạm vi

Trong môi trường thử, cần xác minh nơi nhận của các hành động có tác động như gửi tin, gọi đối tác hoặc tạo yêu cầu xử lý. Nếu ca dùng dịch vụ thực có khả năng phát thông báo ra ngoài, phải biết phạm vi được phép và đối tượng thử đã được xác nhận.

Một phương án môi trường có thể dùng nơi nhận thử hoặc mô phỏng cho phần không cần tác động thật, với giới hạn được ghi. Không mặc định mọi kết nối trong môi trường có tên UAT đều vô hại.

Bài không chỉ định địa chỉ nhận, tài khoản đối tác hoặc hành động thử thật. Việc chuẩn bị cần dựa vào mục tiêu và cấu hình thực tế, không cần thêm tác động chỉ để chứng minh một luồng đã chạy.

### 4.6. Dữ liệu và trạng thái có thể đổi trong môi trường dùng chung

Một người có thể dùng cùng phiếu với người khác, tác vụ nền có thể cập nhật trạng thái hoặc một nhóm triển khai bản sửa giữa buổi.

Cần thống nhất:

- Phân vùng bộ dữ liệu cho người/nhóm nếu cần.
- Ca nào cần chạy theo thứ tự vì có phụ thuộc.
- Ca nào cần một đối tượng mới.
- Cách nhận diện thay đổi ngoài ca.
- Ai thông báo khi bản dựng/cấu hình hoặc dữ liệu nền đổi.
- Khi nào kết quả cần xem lại.

Không dựa vào việc “lúc đầu có dữ liệu” để kết luận mọi người sẽ có đúng trạng thái lúc chạy. Cần kiểm tra ngay trước nhóm ca có phụ thuộc quan trọng.

### 4.7. Đi thử điều kiện trước phiên chính

Có thể dùng một lượt kiểm tra chuẩn bị để xác nhận:

1. Đăng nhập đúng môi trường bằng vai trò cần dùng.
2. Tìm đúng đối tượng mẫu.
3. Mở luồng liên quan.
4. Đọc hoặc gửi dữ kiện trong phạm vi được phép.
5. Quan sát được kết quả và bằng chứng cần thu.
6. Ghi được một phát hiện mẫu và liên kết ca.
7. Biết nơi tiếp nhận khi tiền đề thiếu.

Nếu lượt này làm đổi dữ liệu, cần dùng đối tượng riêng hoặc xác định cách chuẩn bị lại. Không vô tình dùng hết trạng thái cần cho ca chính rồi ghi ca chính thất bại.

Lượt chuẩn bị không tự thay UAT nghiệp vụ. Nó cung cấp bằng chứng rằng điều kiện thực hiện trong phạm vi đã xét có thể dùng được.

## 5. Chuẩn bị dữ liệu theo quy tắc và nhiệm vụ

### 5.1. Dữ liệu giả lập, dữ liệu thay định danh và dữ liệu đã xác nhận sử dụng

Có những nguồn khác nhau:

| Loại | Điểm hữu ích | Giới hạn cần biết |
|---|---|---|
| Dữ liệu giả lập hoàn toàn | Dựng được điều kiện và ca biên rõ, không cần lấy từ giao dịch thật | Có thể chưa đại diện mọi cấu trúc hoặc vấn đề vận hành |
| Dữ liệu mẫu được chuẩn bị từ nguồn thật | Có thể phản ánh quan hệ/cấu trúc thực tế | Phải xác nhận phạm vi sử dụng, cách chuẩn bị và yếu tố nhận diện còn lại |
| Dữ liệu công khai/được cung cấp cho thử | Có nguồn và mục đích riêng | Không tự phù hợp quy tắc, quyền hoặc phạm vi UAT |
| Bằng chứng quá khứ | Giúp tái dựng một tình huống đã xảy ra | Không tự là dữ liệu dùng để tạo tác động mới hoặc đại diện hiện tại |

Bài dùng dữ liệu giả lập hoàn toàn. Không có tập dữ liệu thật nào được tuyên bố đã ẩn danh.

Thay tên bằng mã không tự loại thông tin có thể nhận diện. Trường tự do, tệp đính kèm, ảnh, thời điểm hoặc các liên hệ đặc biệt vẫn cần được xem xét trong quy trình chuẩn bị của tổ chức. Không chép giao dịch thật rồi coi việc đổi một cột là đã đủ.

### 5.2. Giữ quan hệ khi chuẩn bị dữ liệu

Một phiếu có thể liên quan vai trò, chứng từ, phân công và sự kiện. Nếu chỉ thay mã ở một bảng, ca có thể không nối được dữ liệu.

Cần giữ hoặc dựng đúng:

- Khóa và quan hệ giữa các tập.
- Đơn vị và miền giá trị.
- Thứ tự sự kiện khi câu hỏi cần.
- Trạng thái ban đầu.
- Nguồn của dữ kiện xác nhận.
- Phạm vi người tham gia được thấy/sử dụng.
- Đối tượng nghiệp vụ khác với lần truyền hoặc dòng lịch sử.

Giữ quan hệ không có nghĩa phải giữ mã thật. Có thể dùng ánh xạ giả lập nhất quán, với cách quản lý phù hợp, mà không đưa thông tin nguồn không cần thiết vào bộ UAT.

### 5.3. Dữ liệu cố ý sai khác với dữ liệu mẫu bị hỏng

| Trường hợp | Nghĩa trong UAT |
|---|---|
| Tiền 0 được dựng để kiểm tra từ chối đầu vào | Dữ liệu thử có chủ đích, kỳ vọng rõ |
| Phiếu ghi đủ chứng từ nhưng nguồn dùng để xác nhận không tồn tại | Có thể là tiền đề thiếu nếu ca đòi nguồn thật |
| Một mã vận đơn sai quan hệ do nạp mẫu nhầm | Lỗi chuẩn bị có thể chặn ca |
| Truyền lặp yêu cầu hoàn tiền theo đề | Dữ kiện ngoại lệ cần hệ thống xử lý đúng |
| Bản ghi bị người khác sửa không được ghi nhận | Trạng thái ban đầu không còn kiểm soát được |

Không làm sạch hết giá trị không hợp lệ trước UAT rồi chỉ thử luồng thuận lợi. Cũng không coi mọi dữ liệu hỏng tình cờ là một ca ngoại lệ đã được thiết kế.

### 5.4. Một dòng dữ liệu cần biết nó biểu thị gì

Có thể là:

- Một phiếu nghiệp vụ.
- Một khoản hoàn.
- Một lần gửi yêu cầu.
- Một sự kiện nguồn.
- Một lần tiếp nhận sự kiện.
- Một lần phân công.
- Một mẫu kết quả báo cáo.

Nếu ca muốn chứng minh tổng hoàn duy nhất, dùng số lần nhận làm số khoản sẽ sai. Nếu ca muốn đo sai cấp lần đầu, một dòng chỉ giữ cấp hiện tại có thể thiếu bằng chứng.

Chuẩn bị dữ liệu phải dựa vào đơn vị kiểm chứng, không chỉ số dòng đủ lớn để lấp trang.

### 5.5. Kỳ vọng độc lập với hành vi ứng viên

Kết quả mong đợi phải có nguồn quy tắc hoặc tiêu chí đã được xác nhận. Không lấy kết quả phần mềm ứng viên đang trả rồi ghi lại làm kỳ vọng để ca luôn đạt.

Có thể dựng một tập dữ kiện độc lập và tính trước kỳ vọng bằng bảng quyết định, phép tính hoặc nguồn đã xác nhận. Nếu dùng công cụ tạo dữ liệu tự động, cần kiểm tra nó giữ đúng điều kiện và không tự đồng nhất kỳ vọng với mã đang được kiểm chứng.

Một giá trị chưa rõ phải được gắn nhãn cần làm rõ, không được tự chọn để bảng dữ liệu kín.

## 6. Quản lý trạng thái dữ liệu trước, trong và sau ca

### 6.1. Phiếu dữ liệu mẫu

Một bộ dữ liệu nên có nhận diện và hướng sử dụng:

| Trường quản lý | Nội dung cần ghi |
|---|---|
| Mã bộ/phiên bản | Nhận diện để người chạy và người xem kết quả dùng cùng căn cứ |
| Nguồn và cách chuẩn bị | Giả lập, được cung cấp hay chuẩn bị từ nguồn khác |
| Hạt và quan hệ | Một dòng là gì; khóa và quan hệ cần giữ |
| Mục đích | Những nhóm ca bộ mẫu phục vụ |
| Trạng thái ban đầu | Điều kiện phải có trước khi thực hiện |
| Người/nhóm dùng | Phạm vi phân công và quyền đã xác nhận |
| Dữ liệu kỳ vọng | Kết quả theo nguồn, phần chưa xác định |
| Cách tạo/chuẩn bị lại | Cơ chế được phép dùng, người phụ trách và bằng chứng |
| Sau chạy | Trạng thái hoặc dấu nhận diện kết quả để đối chiếu |
| Phụ thuộc | Ca nào dùng đầu ra từ ca trước, phần nào cần độc lập |
| Giới hạn | Điều không đại diện hoặc chưa có bằng chứng |
| Xử lý sau đợt | Theo cơ chế và căn cứ lưu giữ của bối cảnh thực tế |

Không tự đặt số ngày giữ dữ liệu hoặc quyền xóa. Nếu cần chuẩn bị lại, phải có cách làm phù hợp đã được xác nhận; không mặc định mọi người được sửa trực tiếp dữ liệu nền.

### 6.2. Ba cách chạy lại khác nhau

| Cách | Khi có thể phù hợp | Điểm phải ghi |
|---|---|---|
| Dùng một đối tượng mới có cùng điều kiện | Cần tránh tác động từ lần chạy trước | Mã mới, cùng quy tắc và sự khác biệt |
| Khôi phục dữ liệu ban đầu bằng cơ chế thử được phép | Cần tái lập cùng tình huống | Bộ trước/sau, phạm vi tác động và bên thực hiện |
| Tiếp tục từ kết quả ca trước | Ca là một chuỗi nghiệp vụ có chủ đích | Phụ thuộc, điểm bắt đầu mới và kỳ vọng tương ứng |

Gửi lại cùng nhận diện để kiểm tra truyền lặp không phải một lần chạy độc lập với dữ liệu mới. Nếu mỗi lần đổi mã để “làm sạch”, người học có thể bỏ mất chính điều kiện lặp cần kiểm chứng.

Khôi phục dữ liệu mà làm mất bằng chứng của lần lỗi cũ cũng không phù hợp mục tiêu truy vết. Cần giữ phần kết quả cần thiết trước khi chuẩn bị lại.

### 6.3. Đặt tên để không lẫn đối tượng

Mã có thể chứa nhóm/ca/lần chạy theo quy ước được chọn, nhưng đừng dựa riêng vào tên dễ đọc để nhận diện kết quả. Hồ sơ cần liên hệ rõ:

**Ca → dữ liệu đầu vào → lần chạy → bản dựng → kết quả/bằng chứng.**

Không dùng cùng một mã cho hai đối tượng không liên quan. Nếu cần giữ cùng mã để kiểm tra truyền lặp, ghi rõ đó là cùng ý định nghiệp vụ.

### 6.4. Theo dõi dữ kiện không thay đổi trong lúc đo

Nếu đo thời gian chờ hoặc kiểm tra một trạng thái tại mốc chốt, cần giữ được dữ liệu và bằng chứng đúng mốc. Trạng thái hiện tại sau phiên có thể khác.

Không sửa cấp giao đầu thành cấp cuối hoặc sửa thời điểm lỗi để kết quả trông hợp lý. Nếu dữ liệu bị chuẩn bị sai, ghi sai lệch và tạo/khôi phục đúng mẫu qua cơ chế phù hợp, rồi chạy lại; lịch sử kết quả vẫn cần giải thích được.

## 7. Ví dụ chính: chuẩn bị UAT phê duyệt chi phí

### 7.1. Quy tắc nguồn được cho

Tình huống giả lập:

1. **Số tiền phải là số nguyên dương, được kiểm tra trước tiên.**
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng**, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có danh mục chứng từ, nguồn xác nhận đầy đủ, quyền nhập/sửa/xem, ánh xạ người nhận, SLA, mục tiêu hoặc ngày hiệu lực được cung cấp. Bài không tự thêm.

Các mã mẫu, bản dựng B1, bộ quy tắc R1 và bộ dữ liệu DATA-EXP-01 dưới đây chỉ là nhãn giảng dạy, không phải một hệ thống thật đã triển khai.

### 7.2. Lập nhóm nhiệm vụ và người cần tham gia

| Nhóm ca giả lập | Câu hỏi cần kiểm chứng | Người cần kiến thức | Điều không được suy từ dữ kiện |
|---|---|---|---|
| Tiền đầu vào | Giá trị không nguyên dương có bị chặn trước xử lý tiếp không? | Người dùng thực hiện tác vụ, BA/kiểm thử hỗ trợ căn cứ | Ai được sửa tiền sau gửi |
| Chứng từ | Tiền hợp lệ nhưng thiếu có được trả bổ sung trước chọn cấp không? | Vận hành và bên xác nhận nghĩa chứng từ | Danh mục tài liệu hoặc quyền tự đánh dấu đầy đủ |
| Ngưỡng cấp | Đủ điều kiện có chọn đúng cấp, gồm bằng 20 triệu không? | Đại diện nghiệp vụ và người hiểu phân công | Mọi người mang chức danh đó được xử lý mọi phiếu |
| Trạng thái/kết quả | Chọn cấp có bị trình bày thành đã duyệt không? | Người dùng, thiết kế, kiểm thử | Quy tắc phê duyệt cuối chưa được mô tả |
| Phép đo | Dữ kiện có tính đúng và giải thích đúng nhóm chưa biết không? | Vận hành, dữ liệu và kiểm thử | Sự kiện thực tế đã có đủ chỉ vì mẫu có cột |

Người tham gia không cần biết mọi chi tiết kỹ thuật. Họ cần làm phần việc phù hợp và có người tiếp nhận câu hỏi vượt phạm vi.

### 7.3. Chuẩn bị tài khoản mà không tự đặt quyền

Danh sách chuẩn bị nên ghi **nhu cầu kiểm tra quyền**, chẳng hạn:

| Nhu cầu | Thông tin cần xác nhận trước ca thực thi |
|---|---|
| Nhập hoặc gửi một phiếu mẫu | Chủ thể, đối tượng, hành động và trạng thái được phép |
| Kiểm tra/bổ sung chứng từ | Ai được thao tác, nguồn nào xác nhận đầy đủ |
| Nhận hoặc xem công việc của cấp được chọn | Phạm vi đơn vị/đối tượng và nguồn ánh xạ người nhận |
| Xem lịch sử phân công/bắt đầu | Người dùng hoặc người cung cấp bằng chứng được phép xem gì |
| Thử hành động không được phép | Tài khoản và dữ liệu thử có chính sách làm căn cứ |

Tài khoản minh họa A1/A2 chỉ có thể được gán chính sách sau khi nguồn đã xác nhận. Không tạo một ma trận “người nộp sửa mọi phiếu” hoặc “quản trị viên bỏ kiểm tra” vì đề không cho.

Nếu nguồn quyền chưa có, có thể đi thử logic bằng dữ liệu giả lập trong phạm vi phù hợp. Chưa được dùng kết quả đó để kết luận chính sách truy cập thật đã đúng.

### 7.4. Bộ dữ liệu đầu vào có mục đích

Trong bảng, tiền là **giá trị số đã được xác định**. Cách nhập dấu phân cách, chuỗi tiền và hiển thị cần được chốt riêng; 1,5 trong bảng là giá trị không nguyên, không quyết định mọi hệ thống phải chấp nhận chuỗi có dấu phẩy.

| Mã mẫu | Tiền VND | Tình trạng chứng từ của ví dụ | Kết quả theo nguồn | Mục đích |
|---|---:|---|---|---|
| D01 | 19.999.999 | Đầy đủ đã xác nhận trong mẫu | Trưởng bộ phận | Ngay dưới ngưỡng |
| D02 | 20.000.000 | Đầy đủ đã xác nhận trong mẫu | Giám đốc | Đúng ngưỡng |
| D03 | 20.000.001 | Đầy đủ đã xác nhận trong mẫu | Giám đốc | Ngay trên ngưỡng |
| D04 | 20.000.000 | Thiếu | Trả bổ sung trước chọn cấp | Điều kiện tiên quyết |
| D05 | 0 | Đầy đủ trong mẫu | Không đạt kiểm tra tiền; chưa chọn cấp | Không dương |
| D06 | −1 | Thiếu | Không đạt kiểm tra tiền trước; chưa chọn cấp | Giữ thứ tự |
| D07 | 1,5 | Đầy đủ trong mẫu | Không đạt số nguyên dương | Không nguyên |
| D08 | Chưa có giá trị | Đầy đủ trong mẫu | Chưa đủ dữ kiện cho kiểm tra tiền | Trường thiếu cần làm rõ theo hành động |
| D09 | 5.000.000 | Chưa xác minh | Chưa đủ căn cứ chọn nhánh theo dữ kiện bài | Giữ điều chưa biết |

D08/D09 là ca làm rõ hoặc kiểm tra thiết kế với phần còn mở, không phải quy tắc xử lý mới đã được cho. Không tự gán tiền thiếu thành 0 hoặc chứng từ chưa xác minh thành đầy đủ.

“Đầy đủ trong mẫu” cho phép kiểm tra nhánh logic đã cho. Nếu nhóm ca yêu cầu kết nối nguồn thực, trạng thái dựng sẵn này chưa là bằng chứng nguồn đó đã xác nhận và được đọc đúng.

### 7.5. Chuẩn bị nguồn chứng từ theo hai mục đích khác nhau

| Mục đích ca | Cách chuẩn bị | Kết luận được hỗ trợ |
|---|---|---|
| Kiểm tra nhánh khi đầu vào đã cho là thiếu/đủ | Dữ kiện dựng sẵn có nhãn, nguồn mẫu và kỳ vọng rõ | Logic với dữ kiện đầu vào đó trong phạm vi |
| Kiểm tra nguồn xác nhận chứng từ thực tế | Bộ mẫu, nguồn, quyền truy cập và điều kiện xác nhận đã được làm rõ | Hệ thống nhận đúng nghĩa dữ kiện từ nguồn trong ca đã kiểm chứng |

Không tự tạo danh sách hóa đơn, phiếu hoặc tài liệu để điền vào phần còn thiếu. Có thể ghi “cần nguồn danh mục và người/bên xác nhận” cùng ca bị ảnh hưởng.

Nếu mục đích thứ hai chưa đủ điều kiện, phải báo ca bị chặn hoặc chưa thể thực hiện theo cơ chế đang dùng. Không ghi đạt nhờ mục đích thứ nhất đã chạy.

### 7.6. Danh mục môi trường cho ví dụ

| Nội dung | Cần ghi trong hồ sơ chuẩn bị |
|---|---|
| Bản dựng ứng viên | Nhận diện B1 thực tế nếu có, phần thay đổi và nguồn xác minh |
| Quy tắc chọn cấp | Phiên bản R1 được dùng, đơn vị tiền, ranh giới và điều kiện tiên quyết |
| Điểm kiểm tra | Nơi kiểm tra tiền, nơi xác nhận chứng từ, nơi chọn cấp |
| Nguồn dữ kiện | Phần nào dựng sẵn, phần nào kết nối thật |
| Phân công | Cách quan sát cấp giao thực tế nếu thuộc phạm vi |
| Trạng thái màn hình | Nhãn chọn cấp khác đã giao/đã bắt đầu/đã phê duyệt |
| Bằng chứng | Mã phiếu, lần chạy, kết quả và nguồn log/dữ liệu phù hợp |
| Quyền | Tài khoản đúng đối tượng/hành động theo nguồn đã xác nhận |
| Chuẩn bị lại | Bộ nào dùng lại, bộ nào cần mới/khôi phục theo cơ chế được phép |

Những dòng này chưa có giá trị thực tế trong bài. Người học dùng chúng để chuẩn bị câu hỏi và hồ sơ, không giả vờ B1 đã được cài hay có log truy xuất được.

### 7.7. Ma trận sẵn sàng theo nhóm ca

**Tình huống chuẩn bị giả lập:** logic tiền/ngưỡng có thể đi thử với dữ kiện dựng, còn nguồn chứng từ và sự kiện thật chưa được xác minh.

| Nhóm ca | Người và nhiệm vụ | Môi trường/dữ liệu | Kết luận sẵn sàng phù hợp |
|---|---|---|---|
| Đi thử tiền và ngưỡng | Có người hiểu nguồn và nhiệm vụ | Bản mẫu/môi trường được xác định, D01–D07 | Có thể thực hiện trong phạm vi logic/mô phỏng nếu tiền đề đã được kiểm tra |
| Tích hợp xác nhận chứng từ | Cần đại diện nguồn và người thực hiện | Chưa xác minh nguồn thật | Chưa đủ cho kết luận tích hợp thực tế |
| Quyền theo đối tượng | Chưa có chính sách đầy đủ trong dữ kiện bài | Chưa có tài khoản/phạm vi được xác nhận | Chưa thể chốt ca phân quyền thật |
| Công thức và diễn giải chỉ số | Có nhóm hiểu định nghĩa | Tập sự kiện mẫu độc lập | Có thể đối chiếu trên mẫu, không đại diện nguồn vận hành |
| Ghi dữ liệu đo từ xử lý thật | Cần nguồn sự kiện và bên cung cấp bằng chứng | Chưa được xác minh | Chưa đủ bằng chứng sẵn sàng nhóm ca đó |

Bảng không tự cho phép triển khai hoặc ký nghiệm thu. Nó giúp biết phần nào có thể chuẩn bị/thực hiện đúng mục đích, phần nào cần hoàn tất tiền đề.

## 8. Chuẩn bị dữ liệu cho phép đo

Một bảng có cột “ngày cập nhật” chưa đủ để đo thời gian chờ. Một phiếu có cấp hiện tại chưa đủ để kiểm tra sai cấp lần đầu. Dữ liệu chuẩn bị phải giữ đúng sự kiện và điều kiện của phép đo.

### 8.1. Định nghĩa tỷ lệ sai cấp lần đầu

Trong tình huống này:

- **Mẫu số:** phiếu có tiền là số nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù sau đó chuyển đúng.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp là vi phạm điều kiện định tuyến, báo riêng.
- Mẫu số bằng 0 không phải 0% sai.

Cần chuẩn bị nguồn cho cả **cấp đúng theo quy tắc** và **cấp thực tế được giao lần đầu**. Không dùng một kết quả tính dự kiến thay hai loại dữ kiện này.

### 8.2. Định nghĩa thời gian chờ

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

Có ba nhóm cần được dựng trong dữ liệu:

| Nhóm | Bằng chứng cần có | Cách sử dụng |
|---|---|---|
| Đã bắt đầu | Hai mốc đã xác minh, đúng người nhận đầu | Tính khoảng chờ hoàn tất |
| Đang mở | Mốc giao và xác nhận chưa bắt đầu tại mốc chốt | Tính tuổi chờ đang mở |
| Chưa xác định | Chưa đủ bằng chứng biết đã bắt đầu hay chưa | Báo chưa xác định, không gán 0 và không tự xếp đang mở |

Người nhận sai cấp bắt đầu vẫn là mốc người nhận đầu. Thời điểm đúng cấp bắt đầu sau chuyển lại là một mốc khác, không tự thay thế.

### 8.3. Tập mẫu độc lập cho đối chiếu phép đo

**Giả lập:** các giờ cùng ngày, cùng quy ước; mốc chốt là **10:00**. Để phép đo dễ đối chiếu, báo chờ cho cùng nhóm phiếu đủ điều kiện đo sai cấp ở trên.

| Mã mẫu | Tiền VND | Chứng từ | Cấp đầu thực tế đã xác minh | Giao đầu | Bằng chứng bắt đầu người nhận đầu |
|---|---:|---|---|---|---|
| M01 | 19.999.999 | Đầy đủ | Trưởng bộ phận | 09:00 | Bắt đầu 09:06 |
| M02 | 20.000.000 | Đầy đủ | Trưởng bộ phận | 09:00 | Bắt đầu 09:04 |
| M03 | 30.000.000 | Đầy đủ | Giám đốc | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| M04 | 5.000.000 | Đầy đủ | Trưởng bộ phận | 09:30 | Chưa xác minh tình trạng |
| M05 | 25.000.000 | Thiếu | Giám đốc | 09:10 | Bắt đầu 09:15 |
| M06 | 0 | Đầy đủ | Trưởng bộ phận | 09:15 | Bắt đầu 09:20 |

M02 sau đó được giao lại giám đốc lúc 09:10, giám đốc bắt đầu 09:18. Lịch sử vẫn giữ cấp đầu và mốc bắt đầu của người nhận đầu.

Tập này là mẫu kết quả dựng sẵn để kiểm tra công thức và cách diễn giải. Nó không phải bằng chứng một hệ thống đã thực sự phân công sai hoặc ghi đầy đủ các sự kiện đó.

### 8.4. Kết quả mong đợi để kiểm tra công cụ báo cáo

- Mẫu số sai cấp: M01, M02, M03, M04 = **4**.
- M02 sai vì đúng 20 triệu đủ điều kiện phải tới giám đốc.
- Tử số **1**, tỷ lệ **25%**.
- M05 báo riêng vì thiếu chứng từ nhưng đã chọn cấp.
- M06 báo riêng vì tiền 0 không đạt điều kiện.
- Chờ hoàn tất M01 = **6 phút**, M02 = **4 phút**.
- Trung bình của hai khoảng chờ hoàn tất = **5 phút**.
- M03 có tuổi chờ đang mở **40 phút** tại 10:00.
- M04 chưa xác định; không điền 0.

Với M02, **4 phút** là chờ người nhận đầu. **18 phút** là từ giao đầu tới đúng cấp bắt đầu; **8 phút** là từ giao lại tới đúng cấp bắt đầu. Nếu dùng các phép đo khác, cần tên, mốc và nghĩa riêng.

Không có SLA, mục tiêu hoặc kết quả duyệt cuối. Không kết luận đạt SLA, mọi phiếu đã xong hoặc một thay đổi đã cải thiện vận hành từ tập mẫu này.

### 8.5. Bằng chứng về dữ liệu mẫu khác bằng chứng về nguồn đo

Có hai nhiệm vụ chuẩn bị khác nhau:

1. Dựng mẫu M01–M06 để người dùng kiểm tra và diễn giải đúng công thức.
2. Xác minh hệ thống thật ghi và cung cấp được các dữ kiện tương ứng trong phạm vi UAT.

Hoàn tất nhiệm vụ 1 không tự hoàn tất nhiệm vụ 2. Nếu ca 2 bị chặn, ghi đúng trạng thái; không dùng cột trong tệp mẫu để chứng minh log thực tế tồn tại.

## 9. Chuẩn bị các tình huống độc lập

### 9.1. Hoàn tiền: giữ cùng nhận diện khi thử truyền lặp

Dữ kiện giả lập riêng:

- Đơn hàng **900.000 đồng**.
- Hai khoản hoàn **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai gửi trùng.

Kết quả phải là tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần gửi lại không tạo khoản thứ ba.

Chuẩn bị cần phân biệt:

| Nội dung | Mục đích |
|---|---|
| Đơn hàng mẫu | Giữ giá trị và quan hệ với hai khoản hoàn |
| Hai yêu cầu nghiệp vụ | Không gộp khoản 300.000 với khoản 200.000 |
| Lần truyền lại thứ hai | Cùng ý định, không tạo một yêu cầu mới chỉ để chạy lại |
| Nguồn kết quả | Chứng minh tổng hoàn thực tế, không chỉ số dòng tiếp nhận |
| Điều kiện chạy lại | Tái lập ca mà không che việc có lặp tác động hay không |

Dữ kiện chưa có cơ chế/khóa kỹ thuật nhận diện hoàn tiền trùng. Cần làm rõ trong thiết kế thật; không lấy khóa giao hàng để điền.

Nếu người chuẩn bị đổi nhận diện nghiệp vụ mỗi lần gửi, ca không còn kiểm tra gửi trùng. Nếu sau thử xóa một dòng log mà không kiểm tra kết quả hoàn, cũng chưa có bằng chứng nghiệp vụ đúng.

### 9.2. API giao hàng: cần dữ kiện ngoài luồng thuận lợi

Dữ kiện giả lập riêng: sự kiện có thể **đến sai thứ tự, gửi trùng hoặc thất lạc**; đối soát theo **mã vận đơn + mã sự kiện**.

Bộ mẫu nên giữ:

- Cặp mã đầy đủ để ghép đúng sự kiện.
- Nhiều lần nhận của cùng cặp mã.
- Thứ tự nhận khác với căn cứ thứ tự nghiệp vụ nếu đã có nguồn xác nhận.
- Dữ kiện chưa thấy ở bên nhận.
- Nguồn đối chiếu, phạm vi và mốc chốt nếu muốn kết luận thiếu.
- Bằng chứng từng chặng và kết quả được sử dụng.

Bài hiện tại không có dãy số thứ tự, danh sách trạng thái, điều kiện thông báo hoặc nguồn truy vấn lại được cung cấp thêm. Không tự dựng chúng thành quy tắc chung. Có thể ghi các câu hỏi cần làm rõ trước khi hoàn thiện ca có mong đợi cụ thể.

Một bộ mock luôn trả đầy đủ theo đúng thứ tự chưa đủ cho mục tiêu này. Cũng không thể dùng sự kiện nhận cuối để tự kết luận trạng thái nghiệp vụ cuối.

### 9.3. Fit-Gap và nhà cung cấp dùng hai bộ riêng

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước chấm điểm**.

Khi chuẩn bị dữ liệu, cần mã bộ hồ sơ, tiêu chí/phiên bản và nguồn bằng chứng riêng. Không nhập ba nhà cung cấp như ba CRM hoặc dùng kết quả CRM làm điểm nhà cung cấp.

Hồ sơ chưa chứng minh đủ điều kiện phải có dữ kiện thể hiện tình trạng đó và ca chứng minh không được đưa vào bước chấm ở vòng hiện tại. Không điền mặc định “đạt” để ca thuận lợi.

Chưa có tính năng CRM thật, nội dung điều kiện bắt buộc, trọng số hoặc điểm hồ sơ trong đề. Không tự thêm những dữ kiện đó như thông tin đã xác nhận.

Các tình huống này độc lập với phê duyệt chi phí và độc lập với nhau. Chỉ dùng dữ liệu tương ứng khi xây ca, không cộng số tiền hoặc chuyển quy tắc giữa các bài.

## 10. Ghép người, môi trường và dữ liệu thành kế hoạch thực hiện

### 10.1. Một dòng kế hoạch đủ nghĩa

| Thành phần | Cần ghi |
|---|---|
| Nhóm ca/nhiệm vụ | Mục tiêu và tiêu chí theo nguồn |
| Người thực hiện | Vai trò, phạm vi đại diện và người hỗ trợ |
| Tài khoản/đối tượng | Định danh dùng trong ca, quyền đã xác nhận |
| Môi trường | URL/nhận diện thích hợp, bản dựng và cấu hình |
| Dữ liệu | Bộ mẫu, phiên bản, mã đối tượng và trạng thái đầu |
| Tích hợp | Thành phần thật/mô phỏng, phụ thuộc và giới hạn |
| Thứ tự chạy | Ca độc lập hay dùng đầu ra ca trước |
| Bằng chứng | Nơi quan sát và ghi kết quả |
| Chạy lại | Đối tượng mới, khôi phục hay tiếp tục có chủ đích |
| Sẵn sàng | Kết quả xác minh tiền đề, không chỉ kế hoạch đã ghi |
| Vấn đề mở | Điều còn thiếu, ca bị ảnh hưởng và bên tiếp nhận |

Kế hoạch có thể được quản lý trong công cụ ca kiểm thử, bảng làm việc hoặc hình thức phù hợp. Không cần tạo một hồ sơ mới nếu nguồn hiện có đã nối được các nội dung.

### 10.2. Luồng chuẩn bị gợi ý

```mermaid
flowchart TD
    A["Chốt nhiệm vụ, phạm vi và nguồn tiêu chí"] --> B["Xác định người, quyền và dữ liệu cần"]
    B --> C["Nhận diện bản dựng, tích hợp và nguồn bằng chứng"]
    C --> D["Chuẩn bị mẫu cùng trạng thái ban đầu"]
    D --> E["Đi thử điều kiện theo nhóm ca"]
    E --> F{"Đủ tiền đề cho phạm vi nào?"}
    F -->|"Chưa đủ"| G["Ghi phần cản và xử lý đúng trách nhiệm"]
    G --> E
    F -->|"Một phần hoặc toàn bộ đã xác minh"| H["Ghi phạm vi sẵn sàng và giới hạn"]
    H --> I["Thực hiện UAT theo bộ căn cứ"]
    I --> J["Giữ kết quả; chuẩn bị lại theo cơ chế phù hợp"]
```

Sơ đồ là cách tổ chức công việc, không tạo một cổng ký mới cho mọi tác vụ. Nếu đã có quyền và cơ chế phù hợp, tiếp tục các việc trong phạm vi đó; chỉ cần làm rõ khi điều kiện hoặc hành động vượt phạm vi.

### 10.3. Khi một tiền đề bị thiếu

Phân biệt:

- Thiếu người có kiến thức: chưa thể kết luận phù hợp công việc từ chỉ nhóm kỹ thuật.
- Thiếu quyền đúng: có thể chặn ca, không tự là lỗi chức năng.
- Môi trường sai phiên bản: kết quả không tự áp cho bản ứng viên.
- Dữ liệu sai trạng thái: cần chuẩn bị lại, không tự đổi mong đợi.
- Nguồn tích hợp được mô phỏng: giới hạn kết luận ở mô phỏng.
- Thiếu cách quan sát: có thể thực hiện nhưng chưa đủ bằng chứng để xác định đạt.

Có thể tiếp tục những nhóm ca độc lập đủ tiền đề. Phần bị cản cần ghi rõ, không đổi thành “không áp dụng” chỉ vì khó chuẩn bị.

### 10.4. Khi có thay đổi giữa đợt

Nếu người tham gia đổi, tài khoản đổi quyền, bản dựng đổi hoặc dữ liệu được nạp lại, hãy xác định nhóm ca và kết quả nào bị ảnh hưởng.

Không mặc định phải làm lại mọi thứ. Cũng không giữ mọi xác nhận sẵn sàng cũ khi điều kiện quan trọng đã đổi. Dựa vào quan hệ của từng ca và bằng chứng cần có để xác định phần cần kiểm tra lại.

### 10.5. Giữ bằng chứng của việc chuẩn bị

Bằng chứng có thể là kết quả kiểm tra bản dựng, đối chiếu quyền, bảng mẫu đã xác minh hoặc một lượt đi thử theo nhiệm vụ. Nó cần có phạm vi và phiên bản.

Một thông báo “đã nạp dữ liệu” chưa nói dữ liệu có đúng trạng thái và quyền dùng không. Một danh sách người được mời chưa nói họ tham gia hoặc hiểu nhiệm vụ. Một địa chỉ môi trường chưa nói đúng cấu hình.

Báo cáo chuẩn bị nên nêu điều đã có bằng chứng, phần đang chờ và ảnh hưởng tới ca, thay vì chỉ đánh dấu tất cả tài nguyên “xong”.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Mời đủ phòng ban là coi đủ người | Thiếu người hiểu một nhiệm vụ hoặc nguồn | Chọn theo công việc, câu hỏi và phạm vi đại diện |
| Người dùng có mặt nhưng chưa hiểu mục tiêu | Kết quả phản ánh làm theo hướng dẫn hơn là kiểm chứng | Chuẩn bị nhiệm vụ, nguồn và cách ghi bằng chứng |
| Dùng tài khoản quản trị cho mọi ca | Không chứng minh quyền thật | Tài khoản và đối tượng theo chính sách đã xác nhận |
| Mở được URL là môi trường sẵn sàng | Sai bản dựng, cấu hình hoặc tích hợp chưa lộ | Đi thử đúng nhóm ca và nguồn quan sát |
| Mock không được ghi nhãn | Báo kết quả mô phỏng thành tích hợp thật | Ghi phần thật/mô phỏng và giới hạn |
| Mẫu chỉ có đầu vào đẹp | Không thấy lỗi biên, thiếu hoặc sai | Chọn theo điều kiện và rủi ro |
| Có một tệp là coi đủ chứng từ | Dữ liệu chuẩn bị làm đổi quy tắc | Xác nhận nguồn định nghĩa đầy đủ |
| Đổi tên/mã là coi dữ liệu thật đã ẩn danh | Bỏ yếu tố nhận diện trong phần khác | Dùng cách chuẩn bị và xác nhận phù hợp |
| Một phiếu dùng chung không kiểm soát | Người sau không còn trạng thái đầu | Phân công dữ liệu và quản lý phụ thuộc |
| Nạp lại làm mất bằng chứng lỗi | Không tái dựng được lần chạy | Giữ kết quả cần thiết trước chuẩn bị lại |
| Mỗi lần gửi lại đều đổi mã | Không còn kiểm tra truyền lặp | Giữ cùng ý định theo ca và hợp đồng |
| Kỳ vọng lấy từ chính hệ thống ứng viên | Ca tự chứng minh mình đúng | Kỳ vọng có nguồn độc lập |
| Dữ liệu mẫu có cột là coi nguồn thật có | Sai kết luận sẵn sàng đo lường | Xác minh nguồn sự kiện riêng |
| Ca bị chặn bị gọi là không đạt | Nhầm thiếu tiền đề với kết quả sai | Ghi lý do, quan sát và trạng thái đúng |
| Ca không mở được bị loại khỏi phạm vi tùy ý | Che thiếu bằng chứng | Thay phạm vi cần có căn cứ và giới hạn |
| Chuẩn bị xong là coi UAT đã đạt | Lẫn tiền đề với kết quả | Thực hiện ca và thu bằng chứng tương ứng |

## 12. Bài tập tự thực hành

Các tình huống sau là giả lập. Làm đề trước khi xem phần tự đối chiếu. Không tự đặt danh mục chứng từ, quyền, SLA, thời hạn giữ dữ liệu hoặc cấu hình hệ thống chưa được cho.

### Bài 1. Chuẩn bị người theo nhiệm vụ

Nhóm muốn UAT phần kiểm tra phiếu chi phí trước chọn cấp. Người được mời gồm một BA và hai lập trình viên; chưa có đại diện công việc hoặc bên xác nhận quy tắc. Nhóm dự kiến để lập trình viên làm mẫu từng bước rồi ghi “người dùng đã kiểm chứng”.

Hãy nêu:

1. Khoảng trống về người và bằng chứng.
2. Những loại trách nhiệm cần làm rõ.
3. Người tham gia cần được hướng dẫn điều gì.
4. Nếu chỉ có thể tổ chức phiên kỹ thuật lúc này, phiên đó có thể mang lại kết quả gì và chưa được kết luận gì.
5. Hai câu hỏi kiểm tra người tham gia hiểu nhiệm vụ, không gợi sẵn đáp án nghiệp vụ.

### Bài 2. Lập bộ dữ liệu điều kiện và ranh giới

Nguồn:

- Kiểm tra tiền nguyên dương trước tiên.
- Tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Bộ mẫu ban đầu chỉ có phiếu 10 triệu và 30 triệu, đều đủ chứng từ.

Hãy bổ sung ít nhất năm dòng có mục đích khác nhau, ghi kết quả theo nguồn và câu hỏi còn cần làm rõ. Nêu vì sao không tự tạo danh mục chứng từ hoặc làm tròn giá trị tiền không nguyên.

### Bài 3. Môi trường có mock

Môi trường B1 mở được màn hình và đọc được dữ liệu mẫu. Nguồn chứng từ là mock luôn trả đầy đủ; dịch vụ phân công thật chưa kết nối. Màn hình hiển thị “Giám đốc” cho phiếu 20 triệu.

Hãy phân biệt:

- Phần có thể chuẩn bị và kiểm chứng trong phạm vi.
- Nhóm ca chưa đủ tiền đề.
- Cách chỉnh bộ mock để có dữ kiện cần thiết cho nhánh còn thiếu.
- Bằng chứng nào chưa có để nói đã giao thực tế.
- Cách ghi nhận tình trạng sẵn sàng mà không tuyên bố toàn bộ UAT đã có điều kiện.

Không tự khẳng định B1 thật sự chạy đúng mọi điều kiện chỉ từ một dòng hiển thị.

### Bài 4. Dữ liệu dùng chung đã đổi

Người A dùng P01 để gửi và chuyển một phiếu. Sau đó người B dùng lại P01 cho ca “phiếu chưa gửi”, nhưng không kiểm tra trạng thái đầu. Người B thấy không sửa được và ghi lỗi chức năng. Nhóm đề nghị sửa trực tiếp trạng thái nền thành chưa gửi rồi xóa lịch sử để chạy lại cho nhanh.

Hãy nêu:

1. Vì sao kết quả chưa đủ để kết luận lỗi sản phẩm.
2. Những dữ kiện cần kiểm tra.
3. Các cách chuẩn bị lại có thể xem xét theo cơ chế được phép.
4. Bằng chứng cần giữ trước khi chuẩn bị lại.
5. Vì sao không tự cho phép sửa nền/xóa lịch sử từ yêu cầu UAT.

### Bài 5. Chuẩn bị dữ liệu phép đo

Mốc chốt 10:00, các giờ cùng ngày/cùng quy ước.

| Phiếu | Tiền VND | Chứng từ | Cấp đầu đã xác minh | Giao đầu | Bắt đầu người nhận đầu |
|---|---:|---|---|---|---|
| M01 | 19.999.999 | Đủ | Trưởng bộ phận | 09:00 | 09:06 |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:04 |
| M03 | 30.000.000 | Đủ | Giám đốc | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| M04 | 5.000.000 | Đủ | Trưởng bộ phận | 09:30 | Chưa xác minh |
| M05 | 25.000.000 | Thiếu | Giám đốc | 09:10 | 09:15 |
| M06 | 0 | Đủ | Trưởng bộ phận | 09:15 | 09:20 |

M02 được giao lại giám đốc 09:10 và giám đốc bắt đầu 09:18.

Yêu cầu:

1. Tính mẫu số, tử số và tỷ lệ sai cấp lần đầu.
2. Phân loại M05/M06.
3. Tính các khoảng chờ hoàn tất trong nhóm đo, trung bình và tuổi chờ đang mở.
4. Xử lý M04 thế nào?
5. Nêu các nguồn cần chuẩn bị nếu chuyển từ mẫu dựng sang kiểm chứng ghi nhận thực tế.
6. Nêu những kết luận không có căn cứ từ dữ liệu trên.

### Bài 6. Các bộ mẫu độc lập

**A. Hoàn tiền:** đơn 900.000 đồng; hai khoản 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Người chuẩn bị mỗi lần gửi lại tạo nhận diện nghiệp vụ mới.

**B. Giao hàng:** sự kiện sai thứ tự, trùng hoặc thiếu; đối soát bằng mã vận đơn + mã sự kiện. Bộ mock luôn trả đủ, đúng thứ tự, mỗi sự kiện đúng một lần.

**C. Lựa chọn:** Fit-Gap có hai CRM; nhà cung cấp có ba hồ sơ riêng. Người chuẩn bị nhập cả năm vào một bảng rồi đặt mọi điều kiện mặc định đạt.

Với từng bộ, nêu lỗi chuẩn bị, điều cần giữ và phần thông tin chưa được đề cung cấp. Không chuyển mã, số lượng hay quy tắc giữa các ca.

### Bài 7. Lập một dòng kế hoạch có thể sử dụng

Chọn ca đúng 20 triệu thiếu chứng từ của bài phê duyệt. Viết một dòng kế hoạch dạng bảng gồm:

- Mục tiêu.
- Vai trò và nguồn quyền cần có.
- Bộ dữ liệu/trạng thái ban đầu.
- Bản dựng và thành phần thật/mô phỏng.
- Kết quả mong đợi và cách quan sát.
- Cách giữ bằng chứng/chạy lại.
- Phần còn mở và giới hạn.

Không tự điền tên một người có quyền hoặc tuyên bố một bản dựng đã triển khai khi chưa có bằng chứng.

## 13. Gợi ý tự đối chiếu

### Bài 1

BA và lập trình viên có thể kiểm tra cách mô tả, luồng và điều kiện kỹ thuật, nhưng chưa tự thay đại diện công việc trong kết luận UAT. Thiếu người hiểu nhu cầu thực hiện và bên xác nhận những câu hỏi nghiệp vụ còn mở.

Cần làm rõ người thực hiện, phạm vi đại diện, nguồn quy tắc, người hỗ trợ và người quyết định. Không gán quyền nghiệm thu chỉ theo chức danh.

Người tham gia cần biết mục tiêu, môi trường, dữ liệu, nhiệm vụ, nguồn tra cứu và cách ghi lỗi/bị chặn. Nếu có hỗ trợ từng bước, ghi mức hỗ trợ thay vì nói tự hoàn thành.

Câu hỏi có thể là: “Anh/chị đang thử phần việc nào và dựa vào nguồn nào để kết luận?”; “Nếu không mở được đúng dữ liệu, anh/chị sẽ ghi kết quả và hỏi ở đâu?”. Phiên kỹ thuật có thể tạo bằng chứng trong phạm vi của nó, chưa đủ để gọi toàn bộ nhu cầu người dùng đã được nghiệm thu.

### Bài 2

Các dòng có thể dùng:

| Tiền/dữ kiện | Kết quả | Mục đích |
|---|---|---|
| 19.999.999 đồng, đủ | Trưởng bộ phận | Ngay dưới ngưỡng |
| 20.000.000 đồng, đủ | Giám đốc | Bằng ngưỡng |
| 20.000.001 đồng, đủ | Giám đốc | Ngay trên ngưỡng |
| 20 triệu, thiếu | Trả bổ sung trước chọn cấp | Điều kiện tiên quyết |
| 0 | Không đạt kiểm tra tiền | Không dương |
| Số âm | Không đạt kiểm tra tiền | Giữ kiểm tra đầu tiên |
| Giá trị không nguyên 1,5 | Không đạt số nguyên dương | Không nguyên |

Nguồn chứng từ, định dạng chuỗi tiền, phản hồi chi tiết và quyền còn cần làm rõ theo mục đích. Tự tạo danh mục làm phát sinh quy tắc không có căn cứ. Tự làm tròn đổi dữ kiện thay vì kiểm tra điều kiện được cho.

### Bài 3

Có thể chuẩn bị ca logic với đầu vào dựng rõ nghĩa và đối chiếu cách hiểu/hiển thị trong phạm vi B1. Chưa có bằng chứng nguồn chứng từ thật hoặc phân công thực tế.

Mock cần có dữ kiện thiếu và, nếu thuộc phạm vi, chưa xác minh để không chỉ đi luồng thuận lợi. Kỳ vọng vẫn theo nguồn; không để mock tự định nghĩa quy tắc.

Hiển thị giám đốc chỉ là một quan sát. Muốn nói đã giao, cần hành động và bằng chứng cấp giao thực tế. Báo sẵn sàng theo nhóm: logic/mô phỏng có thể thực hiện sau khi kiểm tra tiền đề; tích hợp thật và phân công chưa đủ, không đánh dấu toàn bộ đạt.

### Bài 4

P01 không còn ở trạng thái ban đầu mà ca của B yêu cầu. Không sửa được có thể phù hợp trạng thái hiện tại, hoặc có thể là lỗi; cần nguồn về quyền/trạng thái và lịch sử trước khi kết luận.

Cần biết ca, bản dựng, tài khoản, đối tượng, trạng thái đầu thật và kết quả A đã tạo. Có thể dùng một đối tượng mới tương đương, khôi phục bằng cơ chế thử được phép hoặc thiết kế ca tiếp tục từ trạng thái sau A, với mong đợi có căn cứ.

Giữ bằng chứng lần chạy trước và sự khác biệt của tiền đề. Yêu cầu chuẩn bị UAT không tự cho quyền sửa nền/xóa lịch sử; cách làm phải theo cơ chế thực tế và không làm mất khả năng giải thích kết quả.

### Bài 5

- Mẫu số: M01/M02/M03/M04 = **4**.
- Tử số: M02 = **1**.
- Tỷ lệ sai cấp đầu: **25%**.
- M05 báo riêng vì thiếu chứng từ nhưng đã chọn cấp.
- M06 báo riêng vì tiền không đạt số nguyên dương.
- Chờ hoàn tất M01 = **6 phút**, M02 = **4 phút**.
- Trung bình riêng hai khoảng hoàn tất = **5 phút**.
- M03 tuổi chờ mở = **40 phút** tại 10:00.
- M04 chưa xác định, không gán 0 hoặc tự coi đang mở.

M02 vẫn sai đầu dù chuyển đúng. 09:18 không thay 09:04 trong phép đo người nhận đầu. Từ giao đầu tới đúng cấp bắt đầu là 18 phút; từ giao lại tới đúng cấp bắt đầu là 8 phút, là các phép đo khác.

Muốn kiểm chứng thực tế cần nguồn tiền/chứng từ, quy tắc cấp đúng, lịch sử cấp giao đầu, mốc giao/bắt đầu người nhận đầu, bằng chứng chưa bắt đầu tại mốc chốt và quan hệ đúng phiếu. Tệp mẫu có các cột đó chưa chứng minh nguồn thực tế có đủ.

Không có SLA, mục tiêu hoặc kết quả duyệt cuối để kết luận đạt SLA, mọi phiếu đã xong hoặc thay đổi đã tạo lợi ích. Trung bình chỉ mô tả hai khoảng hoàn tất.

### Bài 6

**A. Hoàn tiền:** đổi nhận diện thành ý định mới làm ca mất điều kiện gửi trùng. Cần giữ hai khoản nghiệp vụ, với lần truyền lại của yêu cầu thứ hai; tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Cơ chế/khóa kỹ thuật chưa được đề cho, cần xác nhận riêng.

**B. Giao hàng:** bộ mock chưa bao phủ rủi ro mục tiêu. Cần dữ kiện truyền lặp, đến khác thứ tự và thiếu quan sát, giữ cặp mã vận đơn + mã sự kiện và nguồn đối chiếu có phạm vi. Chưa có thứ tự trạng thái, nguồn truy vấn lại hoặc điều kiện thông báo cụ thể để tự đặt.

**C. Lựa chọn:** hai CRM và ba hồ sơ nhà cung cấp phải có phạm vi/bộ dữ liệu riêng. Không mặc định điều kiện đạt khi chưa có bằng chứng; bên chưa chứng minh đủ trong bài nhà cung cấp phải bị loại trước chấm. Chưa có tính năng sản phẩm, điều kiện chi tiết, điểm/trọng số để tự điền.

### Bài 7

Một dòng có thể trình bày:

| Nội dung | Mẫu điền có giới hạn |
|---|---|
| Mục tiêu | Kiểm chứng tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung trước chọn cấp |
| Người/quyền | Vai trò thực hiện và quyền trên phiếu cần được nguồn thực tế xác nhận |
| Dữ liệu | Mã giả lập, tiền 20.000.000 VND, tình trạng thiếu được xác định rõ trong mẫu |
| Môi trường | Bản dựng được nhận diện; nếu nguồn chứng từ mô phỏng, ghi rõ |
| Mong đợi | Trả bổ sung; chưa chọn/tạo phân công cấp trái điều kiện trong phạm vi xét |
| Bằng chứng | Ca/lần chạy, dữ kiện đầu, phản hồi và hành động quan sát ở nơi phù hợp |
| Chạy lại | Đối tượng riêng hoặc chuẩn bị lại bằng cơ chế được phép, giữ kết quả cũ |
| Giới hạn | Chưa có nguồn danh mục chứng từ, quyền thật hoặc kết nối thực thì chưa kết luận các phần đó |

Không cần dùng nguyên câu chữ. Cần giữ mục tiêu, tiền đề, nguồn và giới hạn để người khác thực hiện hoặc biết vì sao ca đang bị chặn.

## 14. Bảng kiểm trước khi bắt đầu nhóm ca

### Người tham gia

- Đã biết nhiệm vụ và phạm vi đại diện.
- Có kiến thức công việc hoặc người hỗ trợ đúng câu hỏi.
- Biết nguồn tiêu chí, cách ghi kết quả và nơi hỏi.
- Tài khoản/đối tượng phù hợp hành động và quyền đã xác nhận.
- Vai trò thực hiện khác với quyền quyết định nghiệm thu.
- Mức hỗ trợ hoặc phần mô phỏng sẽ được ghi trong bằng chứng.

### Môi trường

- Bản dựng, cấu hình và bộ căn cứ được nhận diện.
- Luồng trong phạm vi truy cập và thực hiện được.
- Tích hợp thật/mô phỏng được gắn nhãn.
- Khác biệt có tác động tới kết luận được ghi.
- Nguồn quan sát đủ cho loại kết quả đang kiểm chứng.
- Nơi nhận của tác động thử và cơ chế sử dụng đã rõ.
- Thay đổi dùng chung, phụ thuộc và đầu mối tiếp nhận được biết.

### Dữ liệu

- Nguồn, bộ/phiên bản, hạt và quan hệ được xác định.
- Dữ liệu giả lập hoặc phạm vi sử dụng thực tế được ghi đúng.
- Có đầu vào hợp lệ, thiếu, sai, biên và chưa xác minh khi liên quan.
- Kỳ vọng độc lập với kết quả ứng viên.
- Trạng thái ban đầu đúng, không bị ca trước dùng mất ngoài kế hoạch.
- Phân biệt lần truyền với nghiệp vụ duy nhất.
- Chạy lại có cơ chế phù hợp và không làm mất bằng chứng.
- Không tự thêm danh mục chứng từ, quyền, SLA hoặc thời hạn lưu giữ.

### Kết luận sẵn sàng

- Nêu rõ nhóm ca nào đã đủ tiền đề có bằng chứng.
- Nhóm bị chặn hoặc chưa xác minh có lý do và nơi tiếp nhận.
- Kết quả trên mẫu/mô phỏng không bị gọi là tích hợp thật đã đạt.
- Chuẩn bị sẵn sàng không bị coi là kết quả UAT đã đạt.
- Thay đổi người, quyền, dữ liệu hoặc bản dựng có phần cần kiểm tra lại.

Chuẩn bị tốt giúp người tham gia tập trung kiểm chứng nhu cầu và hành vi thay vì xử lý những tiền đề thiếu. Hồ sơ cần cho thấy đúng ai, đúng dữ liệu và đúng môi trường đã sẵn sàng cho từng câu hỏi; phần chưa đủ phải được nhìn thấy để kết quả UAT có thể tin cậy.

## Tài liệu tham khảo

- [ISTQB Certified Tester Foundation Level Syllabus 4.0.1, mục 5.1.3 — Entry Criteria and Exit Criteria](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf#page=49): tham chiếu về tiền đề người, công cụ, môi trường, dữ liệu và tài liệu kiểm thử.

Các mã, bộ dữ liệu, bản dựng và kế hoạch trong bài là giả lập. Khi áp dụng, cần thay bằng người, quyền, cấu hình, nguồn dữ liệu và bằng chứng đã được xác nhận trong bối cảnh thực tế.
