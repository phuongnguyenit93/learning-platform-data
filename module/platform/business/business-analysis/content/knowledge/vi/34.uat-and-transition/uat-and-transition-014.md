# Xác định thời điểm chuyển đổi, điều kiện triển khai và tiêu chí tạm hoãn

Một ngày đã được ghi trong kế hoạch chưa chứng minh hệ thống sẵn sàng chuyển đổi. Ngược lại, UAT có kết quả tốt cũng chưa tự chứng minh dữ liệu, tích hợp, nhân sự hỗ trợ và phương án khôi phục đã đủ cho thời điểm dự kiến. BA cần giúp nhóm biến câu hỏi “đến ngày thì triển khai chứ?” thành **quyết định có phạm vi, điều kiện và bằng chứng rõ ràng**.

Trong bài, **chuyển đổi** là thời điểm hoặc chuỗi bước đưa một phạm vi công việc thật sang cách vận hành đích, có thể gồm thay đường tiếp nhận, trách nhiệm xử lý và nguồn dữ liệu. **Triển khai phần mềm** có thể xảy ra trước thời điểm đó mà chưa cho phép nhận giao dịch thật. Hai việc cần được xác định riêng nếu thiết kế dự án tách chúng.

Các lịch, mã điều kiện, bản dựng và quan sát bổ sung trong bài đều là **giả lập để học**. Bài không cung cấp lịch vận hành thật, SLA, ngưỡng chấp nhận lỗi, thời gian gián đoạn được phép, thời hạn lưu hoặc thẩm quyền quyết định của một tổ chức cụ thể. Các ví dụ về điều kiện chuyển đổi là lựa chọn minh họa, cần được thống nhất theo dự án trước khi áp dụng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt thời điểm ứng viên, lịch dự kiến và quyết định cho phép chuyển đổi.
- Xác định các ràng buộc khi chọn cửa sổ chuyển đổi.
- Viết điều kiện triển khai có thể đối chiếu bằng chứng.
- Phân loại điều kiện đã đáp ứng, chưa đáp ứng, chưa xác minh hoặc không còn áp dụng cho bản đang xét.
- Xây dựng tiêu chí tạm hoãn gắn với tác động và việc cần hoàn tất.
- Phân biệt tạm hoãn trước chuyển với dừng, quay lại hoặc khắc phục khi đã chuyển một phần.
- Lập hồ sơ go/no-go không che các điểm còn thiếu bằng một tỷ lệ hoàn thành chung.
- Giữ đúng dữ kiện nghiệp vụ, lịch sử và phép đo khi đánh giá sẵn sàng.

## 2. Ba câu hỏi cần trả lời riêng

### 2.1. Khi nào ít ảnh hưởng và có thể thực hiện?

Đây là câu hỏi chọn **thời điểm ứng viên**. Cần xem hoạt động nghiệp vụ, tải, phụ thuộc, dữ liệu, người hỗ trợ và thời gian thực hiện/khắc phục. Một khung giờ có vẻ thuận tiện chưa phải khung giờ đã được chấp thuận.

### 2.2. Phạm vi đang xét đã đủ điều kiện chưa?

Đây là câu hỏi **sẵn sàng**. Cần biết đúng bản, đúng cấu hình, đúng dữ liệu, đúng điểm nối và công việc vận hành có bằng chứng tới đâu.

“Đã kiểm thử 95%” chưa trả lời được nếu phần chưa kiểm tra chính là phân công công việc thật hoặc chống tạo tác động trùng. Tỷ lệ chỉ có nghĩa khi mẫu số, phạm vi và cách đếm được xác định; nó không tự thay thế các điều kiện bắt buộc.

### 2.3. Ai được quyết định tiến hành trong phạm vi nào?

Đây là câu hỏi **quyền và hồ sơ quyết định**. BA có thể tổng hợp căn cứ, nêu rủi ro, chỉ rõ điều chưa biết và kiến nghị. Quyết định thuộc người có thẩm quyền theo cơ chế thực tế.

Một cuộc họp có đông người tham dự chưa tự chứng minh quyết định hợp lệ. Cũng không mặc định BA, quản lý dự án hoặc người chạy ca UAT luôn có quyền cho triển khai.

| Trạng thái kế hoạch | Ý nghĩa | Chưa tự chứng minh |
|---|---|---|
| Có khung giờ ứng viên | Có lựa chọn để phân tích | Đã đủ điều kiện hoặc được phép thực hiện |
| Đã có lịch dự kiến | Các bên đang chuẩn bị cho lịch đó | Sẽ tự chuyển dù điều kiện không đáp ứng |
| Có kiến nghị triển khai | Hồ sơ đề xuất cho phạm vi đã nêu | Đã có quyết định đúng thẩm quyền |
| Có quyết định cho phép | Được tiến hành theo phạm vi và điều kiện ghi nhận | Mọi bước đã thành công hoặc mọi thay đổi sau đó đều được bao phủ |
| Đã chuyển và kiểm chứng | Có kết quả cho những bước/phạm vi đã thực hiện | Được ngừng mọi nguồn cũ ngay lập tức |

## 3. Chọn cửa sổ chuyển đổi theo ràng buộc

### 3.1. Cửa sổ chuyển đổi rộng hơn thời gian đổi cấu hình

Cần tính cả các phần liên quan theo thiết kế:

- Kiểm soát tiếp nhận hoặc ghi dữ liệu trong phạm vi chuyển.
- Chốt phần phát sinh và đối soát dữ liệu.
- Thực hiện thay đổi kỹ thuật và chuyển trách nhiệm xử lý.
- Kiểm chứng công việc thật, quyền, tích hợp và dữ liệu sau chuyển.
- Xử lý tình huống phát hiện vấn đề.
- Phần thời gian còn cần để khôi phục/quay lại nếu phương án yêu cầu.
- Bàn giao theo dõi và hỗ trợ.

Các bước có thể có quan hệ trước/sau hoặc thực hiện đồng thời. Không cộng mọi ước lượng một cách máy móc; cũng không chỉ lấy thời gian triển khai gói phần mềm để cam kết cửa sổ chuyển đổi. Đội thực hiện phải xác minh trình tự và ước lượng, tốt hơn khi có bằng chứng diễn tập phù hợp.

### 3.2. Thu thập ràng buộc từ nghiệp vụ và vận hành

| Nhóm | Câu hỏi cần làm rõ |
|---|---|
| Chu kỳ nghiệp vụ | Có kỳ chốt, thanh toán, báo cáo, sự kiện hoặc thời điểm nhạy cảm nào trong phạm vi? |
| Người dùng | Lúc nào ít giao dịch; ai vẫn đang làm việc; họ được tiếp tục công việc thế nào? |
| Hệ phụ thuộc | Bên gửi/nhận dữ liệu và nhà cung cấp có sẵn sàng trong cùng cửa sổ? |
| Dữ liệu | Có thể chốt tới mốc nào; phần phát sinh/đang dở được xử lý ra sao? |
| Nhân sự | Người thực hiện, kiểm chứng, quyết định và hỗ trợ có được xác nhận? |
| Năng lực thực hiện | Các công việc bắt buộc có khả thi trong thời gian dự kiến? |
| Khôi phục | Nếu có vấn đề, cần thời gian và dữ kiện gì để đưa vận hành về trạng thái được phép? |
| Truyền thông | Người bị ảnh hưởng đã biết làm ở đâu và nhận thông tin thay đổi thế nào? |
| Thay đổi liên quan | Có thay đổi khác cùng chạm cấu hình, dữ liệu hoặc điểm nối? |

Đây là danh sách câu hỏi, không phải khẳng định dự án nào cũng có kỳ chốt hoặc lịch cấm thay đổi. Nếu ràng buộc được nêu, cần ghi nguồn xác nhận và phạm vi hiệu lực.

AWS nêu việc chọn lúc ít người dùng cần được cân bằng với khả năng có đội hỗ trợ và sự sẵn sàng của các bên. Điều này giúp giải thích vì sao chỉ nhìn tải thấp chưa đủ để chọn cửa sổ. [AWS Prescriptive Guidance — Cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/cutover-stage.html).

### 3.3. Sàng lọc tính khả thi trước khi xếp ưu tiên

**Ví dụ giả lập:** nhóm học tập giả định đã thống nhất cần có hỗ trợ tích hợp và cửa sổ không xung đột với một phụ thuộc bắt buộc của phạm vi chuyển. Các mức ảnh hưởng dưới đây chỉ là mô tả tương đối trong ví dụ, không phải số liệu đo thật.

| Ứng viên | Ảnh hưởng nghiệp vụ dự kiến | Hỗ trợ bắt buộc | Phụ thuộc bắt buộc | Cách xem xét |
|---|---|---|---|---|
| A | Thấp nhất trong ba lựa chọn | Chưa xác nhận tham gia | Đã xác nhận phù hợp | Chưa chứng minh đủ điều kiện để chọn |
| B | Cao hơn A nhưng đã phân tích | Đã xác nhận | Đã xác nhận phù hợp | Có thể tiếp tục đánh giá các điều kiện khác |
| C | Thấp | Đã xác nhận | Đang có xung đột chưa giải quyết | Chưa đủ điều kiện cho phạm vi hiện tại |

Không lấy điểm “ít ảnh hưởng” của A để bù việc chưa xác nhận hỗ trợ bắt buộc. Không gọi B là đã được phép triển khai chỉ vì nó vượt bước sàng lọc này: còn cần bằng chứng sẵn sàng, phương án và quyết định.

Nếu không ứng viên nào đủ, có thể tìm cửa sổ khác, thay đổi phạm vi hoặc giải quyết ràng buộc theo cơ chế thực tế. Không tự hạ điều kiện sau khi đã biết lựa chọn mình muốn.

### 3.4. Thời điểm phải có phạm vi và cách hiểu thống nhất

Khi lập lịch thực tế, cần ghi ngày/giờ, quy ước múi giờ nếu có nhiều bên, phần bị ảnh hưởng, mốc bắt đầu dự kiến, điểm kiểm tra và người xác nhận. Không dùng “tối thứ Sáu” hoặc “sau giờ làm” làm thông tin đủ cho các đội ở địa điểm khác nhau.

Bài không đặt một lịch thật. Các mốc T0, T1 trong ví dụ chỉ là mốc logic; không biến chúng thành số ngày bắt buộc cho mọi dự án.

## 4. Viết điều kiện triển khai có thể kiểm chứng

### 4.1. Một điều kiện cần trả lời những gì?

Điều kiện tốt phải giúp hai người đọc cùng một hồ sơ đi tới cùng cách hiểu, kể cả khi kết quả chưa thuận lợi.

| Thành phần | Nội dung |
|---|---|
| Phát biểu điều kiện | Điều gì phải đúng? |
| Phạm vi | Áp dụng cho chức năng, dữ liệu, nhóm đối tượng hay điểm nối nào? |
| Căn cứ | Yêu cầu/quy tắc hoặc quyết định nào đặt điều kiện này? |
| Cách kiểm chứng | Dùng quan sát, kiểm tra, đối soát hoặc xác nhận nào? |
| Bằng chứng | Kết quả, nguồn và nhận diện lần kiểm tra |
| Bộ đang xét | Bản dựng, cấu hình, môi trường và dữ liệu liên quan |
| Trách nhiệm | Ai cung cấp, xác minh và ra quyết định theo cơ chế thực tế? |
| Thời điểm áp dụng | Khi nào cần hoàn tất; thay đổi gì làm bằng chứng cần xem lại? |
| Khi chưa đáp ứng | Tạm hoãn phần nào, việc cần làm và căn cứ để đánh giá lại |

Các nhóm có thể dùng mẫu đơn giản hơn, nhưng không nên bỏ mối nối giữa điều kiện và bằng chứng.

### 4.2. Ví dụ chuyển từ câu mơ hồ sang câu kiểm chứng được

| Câu còn mơ hồ | Cách làm rõ trong hồ sơ |
|---|---|
| “UAT xong” | Nêu phạm vi yêu cầu, bộ phiên bản, kết quả ca, phát hiện còn mở và quyết định liên quan |
| “Dữ liệu đã chuyển” | Nêu tập đối tượng, khóa nối, phần nạp đầu/phát sinh, mốc chốt và kết quả đối soát |
| “Tích hợp ổn” | Nêu các điểm nối và hành vi cần kiểm chứng, gồm tác động khi thử lại nếu thuộc phạm vi |
| “Có backup” | Nêu bằng chứng bản sao/điểm khôi phục và khả năng dùng trong phương án dự kiến, không chỉ có tên tệp |
| “Có người hỗ trợ” | Nêu vai trò cần có, người/đầu mối xác nhận, phạm vi thời gian và cách tiếp nhận vấn đề |
| “Không có lỗi lớn” | Cần định nghĩa mức tác động, danh sách phát hiện và tiêu chí đã có nguồn; không tự gán nhãn để cho qua |

Không nhất thiết mọi điều kiện đều là một con số. Một quyền đã được kiểm chứng đúng hoặc một nguồn dữ liệu đã được chỉ định rõ có thể là điều kiện dạng có/không với bằng chứng phù hợp. Nếu dùng ngưỡng số, ngưỡng phải có nguồn và đơn vị đo.

### 4.3. Phân biệt mức bắt buộc và phần được xem xét rủi ro

Tùy cơ chế thực tế, một điều kiện có thể:

- Bắt buộc phải đáp ứng cho phạm vi hiện tại.
- Chỉ áp dụng khi một thành phần hoặc loại giao dịch có trong phạm vi.
- Là phần rủi ro còn lại được phép trình xem xét theo thẩm quyền đã có.

Phải xác định cách áp dụng trước khi kết luận. Một mục bị chặn không tự chuyển thành “không áp dụng”; một điều kiện bắt buộc không tự chuyển thành rủi ro được chấp nhận chỉ vì sắp tới lịch.

Bài không đề xuất miễn trừ một nghĩa vụ hoặc điều kiện không được phép miễn. Nếu cơ chế thực tế cho phép điều chỉnh phạm vi/điều kiện, cần quyết định có căn cứ và đánh giá lại tác động, thay vì chỉ sửa ô trạng thái.

### 4.4. Các trạng thái bằng chứng

| Trạng thái sử dụng trong bài | Ý nghĩa | Cách trình bày |
|---|---|---|
| Đáp ứng | Có bằng chứng phù hợp cho phạm vi/bộ đang xét | Liên kết kết quả và giới hạn |
| Chưa đáp ứng | Có quan sát trái điều kiện hoặc việc bắt buộc chưa xong | Nêu tác động và việc cần hoàn tất |
| Chưa xác minh | Thiếu bằng chứng; ca bị chặn hoặc chưa thực hiện | Không đổi thành đạt |
| Cần xem lại | Bản dựng/cấu hình/phạm vi đã đổi liên quan sau khi có bằng chứng | Nêu phần ảnh hưởng và kiểm chứng lại |
| Không áp dụng có căn cứ | Điều kiện không thuộc phạm vi theo căn cứ đã xác nhận | Ghi lý do và nguồn |

“Chưa xác minh” và “chưa đáp ứng” khác nhau về hiểu biết, nhưng cả hai đều chưa chứng minh một điều kiện bắt buộc đã được đáp ứng. Không cần bịa kết quả sai để giải thích vì sao chưa thể cho đi tiếp.

### 4.5. Bằng chứng cần còn phù hợp khi quyết định

UAT ở bản B1 chưa tự bao phủ B2 nếu B2 đổi quy tắc, điểm nối hoặc cấu hình liên quan. Không cần tuyên bố toàn bộ bằng chứng cũ vô dụng: phân tích phần đổi để biết phần nào còn tham chiếu được và phần nào cần kiểm chứng lại.

Tương tự:

- Xác nhận nhân sự cho cửa sổ cũ chưa tự bao phủ lịch mới.
- Đối soát dữ liệu ở mốc trước chưa bao phủ phần phát sinh sau mốc đó.
- Kiểm tra quyền ở môi trường thử chưa tự chứng minh quyền vận hành.
- Một lần diễn tập chưa bao phủ dữ liệu hoặc phụ thuộc đã thay đổi có ý nghĩa.

Bài không đặt thời hạn hiệu lực kiểu “kết quả chỉ dùng trong 48 giờ”. Sự phù hợp phải được đánh giá theo thay đổi, phạm vi và cơ chế thực tế.

## 5. Từ dữ kiện nghiệp vụ tới điều kiện chuyển đổi

### 5.1. Quy tắc của tình huống phê duyệt

Dữ kiện được cung cấp:

1. **Kiểm tra trước tiên: số tiền là số nguyên dương.**
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Tiền hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng**: trưởng bộ phận.
   - Từ **20.000.000 đồng**, gồm bằng ngưỡng: giám đốc.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có danh mục chứng từ, cách ánh xạ người nhận thật, SLA hoặc quyền sửa chính sách. Khi cần các dữ kiện đó để xác định mong đợi, phải làm rõ với nguồn phù hợp.

Quy tắc nguồn là căn cứ xác định cấp đúng. Không tự gọi hệ đang vận hành là chuẩn cho mọi kỳ vọng; nếu hệ chọn trưởng bộ phận tại đúng 20 triệu, hành vi đó trái dữ kiện đã cho.

### 5.2. Ca quan trọng cần có bằng chứng tương ứng

| Nhóm dữ kiện | Mong đợi từ nguồn | Câu hỏi về bằng chứng sẵn sàng |
|---|---|---|
| Tiền 0 hoặc âm | Không đạt số nguyên dương trước khi đi tiếp | Có quan sát đúng thứ tự, không chỉ thông báo ở cuối? |
| Giá trị số không nguyên | Không đạt số nguyên dương | Có kiểm tra tính nguyên, không chỉ kiểm tra lớn hơn 0? |
| Tiền hợp lệ, thiếu chứng từ | Trả bổ sung trước chọn cấp | Có bằng chứng chưa thực hiện chọn/giao cấp trái thứ tự? |
| 19.999.999 VND, đủ chứng từ | Trưởng bộ phận | Nhánh dưới có được bảo vệ? |
| 20.000.000 VND, đủ chứng từ | Giám đốc | Đã bao phủ đúng bằng ngưỡng? |
| 20.000.001 VND, đủ chứng từ | Giám đốc | Nhánh trên có phù hợp? |

Đây là nhóm dữ kiện mẫu, không phải toàn bộ bộ kiểm thử của một hệ thống thật. Phạm vi còn tùy các đường sử dụng, quyền, dữ liệu và điểm nối được xác minh.

Nếu lỗi gốc chỉ là kết quả chọn cấp sai, ca đó đạt chưa tự chứng minh phân công thật đã đúng. Khi phạm vi triển khai bao gồm bước phân công, bằng chứng cần đáp ứng cả câu hỏi phân công trong phạm vi tương ứng.

### 5.3. Ma trận sẵn sàng mẫu

**Giả định riêng cho ví dụ:** nhóm ra quyết định học tập đã xác định G1–G6 dưới đây là điều kiện bắt buộc của phạm vi chuyển hiện tại. Đây không phải tiêu chuẩn áp dụng sẵn cho mọi tổ chức.

**Các quan sát là giả lập, chưa phải kết quả ca đã chạy:**

| Mã | Điều kiện trong ví dụ | Bằng chứng/quan sát giả lập | Trạng thái |
|---|---|---|---|
| G1 | Các nhánh ngưỡng đã nêu phù hợp trên bản ứng viên B2 | Dưới/bằng/trên đều cho cấp đúng trong mẫu | Đáp ứng trong phạm vi mẫu |
| G2 | Thứ tự kiểm tra tiền/chứng từ được bảo vệ | Ca tiền hợp lệ thiếu chứng từ vẫn chọn giám đốc | Chưa đáp ứng |
| G3 | Đường API dùng chung và bước phân công liên quan có bằng chứng phù hợp | API bị chặn môi trường; chưa xác minh cấp phân công thật | Chưa xác minh |
| G4 | Dữ liệu nhóm chuyển được đối soát tới mốc chốt đã định nghĩa | Nạp đầu đã đối soát; phần phát sinh chưa xác định mức bao phủ | Chưa xác minh đủ |
| G5 | Đầu mối thực hiện/hỗ trợ của cửa sổ đã được xác nhận | Có xác nhận phù hợp cho cửa sổ đang xét | Đáp ứng theo xác nhận |
| G6 | Phương án xử lý sự cố có tính dữ liệu mới phát sinh | Tài liệu chỉ nêu đổi đường về Cũ; chưa xử lý phần Mới đã ghi | Chưa đáp ứng |

Có thể kiến nghị **tạm hoãn phạm vi hiện tại** vì G2/G6 chưa đáp ứng và G3/G4 chưa đủ bằng chứng. Không dùng G1/G5 để bù các điều kiện bắt buộc còn lại. Kiến nghị phải được đưa tới người quyết định theo cơ chế thực tế.

Ở G2, có bằng chứng hành vi trái nguồn. Ở G3, chưa có bằng chứng để kết luận đường đó đúng hoặc sai; việc bị chặn chưa tự là lỗi phần mềm. Cách trình bày cần giữ khác biệt này.

Nếu có đề xuất thu hẹp phạm vi, phải chứng minh ranh giới mới khả thi: chức năng chưa đủ có bị gọi gián tiếp không, dữ liệu/công việc nào bị ảnh hưởng, và người dùng có thực sự tránh được nhánh đó không? Không chỉ đổi tên phạm vi để biến điều kiện bắt buộc thành không áp dụng.

### 5.4. Mẫu đoạn kiến nghị

Đoạn này diễn giải bảng giả lập:

> Chưa có đủ căn cứ đề nghị triển khai phạm vi đang xét trên B2 tại cửa sổ dự kiến. Các ca ngưỡng trong mẫu phù hợp, nhưng ca tiền hợp lệ thiếu chứng từ còn chọn cấp trái thứ tự nghiệp vụ. Đường API và phân công thật chưa được xác minh; phần dữ liệu phát sinh chưa có bằng chứng bao phủ tới mốc chốt. Phương án sự cố chưa giải quyết dữ liệu mới nếu phải quay lại. Đề nghị tiếp nhận các điểm này, cập nhật bằng chứng và đánh giá lại trước một quyết định cho triển khai.

Đoạn kiến nghị không tự xác lập một ngày mới, không gọi mọi phần đều thất bại và không khẳng định nguyên nhân của lỗi thiếu chứng từ. Nó nêu đúng phần đã biết và phần cần hoàn tất.

## 6. Viết tiêu chí tạm hoãn có thể hành động

### 6.1. Tạm hoãn cần rõ điều gì đang bị dừng

Cần phân biệt:

- Tạm hoãn toàn bộ cửa sổ.
- Tạm hoãn một nhóm đối tượng hoặc một phần phạm vi có thể tách.
- Chưa cho phép một bước gây tác động, trong khi vẫn tiếp tục chuẩn bị hoặc kiểm tra độc lập.
- Đánh giá lại lịch vì ràng buộc thời gian/nhân sự thay đổi.

Không tự cho phép chạy một phần chỉ vì một số ca đạt. Khả năng tách phạm vi phải có căn cứ và quyết định phù hợp.

### 6.2. Mẫu tiêu chí tạm hoãn

| Thành phần | Ví dụ minh họa |
|---|---|
| Điều kiện kích hoạt | Có quan sát tiền hợp lệ thiếu chứng từ vẫn được chọn cấp trong bộ ứng viên |
| Căn cứ | Quy tắc trả bổ sung trước chọn cấp; điều kiện G2 của ví dụ |
| Phạm vi bị ảnh hưởng | Nhóm chuyển có thể đi qua nhánh chứng từ trong luồng đang xét |
| Trạng thái quyết định | Kiến nghị chưa cho phép chuyển phạm vi đó; cần quyết định theo cơ chế thực tế |
| Việc cần hoàn tất | Xử lý hành vi, xác nhận trên đúng bản và kiểm tra phần chịu tác động |
| Bằng chứng đánh giá lại | Kết quả, bộ phiên bản, điều kiện đầu và các giới hạn còn lại |
| Người tiếp nhận | Theo phân công thực tế của hồ sơ; không tự gán trong bài |
| Lịch đánh giá lại | Xác định theo khả năng có bằng chứng và cửa sổ phù hợp, không tự hứa một ngày |

Tiêu chí tương tự có thể áp dụng cho dữ liệu chưa đối soát đủ, hỗ trợ chưa xác nhận, phụ thuộc chưa sẵn sàng hoặc phương án sự cố chưa chứng minh khả thi, nếu chúng là điều kiện của phạm vi.

### 6.3. Các lý do có căn cứ để xem xét tạm hoãn

| Tình huống | Tại sao ảnh hưởng quyết định? | Không nên làm gì? |
|---|---|---|
| Điều kiện nghiệp vụ bắt buộc không đáp ứng | Hành vi dự kiến trái căn cứ | Đổi mong đợi để khớp hệ |
| Bằng chứng bắt buộc chưa có | Chưa chứng minh sẵn sàng | Điền đạt vì chưa thấy lỗi |
| Bản ứng viên thay đổi liên quan | Kết quả cũ có thể chưa bao phủ | Gắn nhãn UAT đạt của bản trước cho mọi bản |
| Dữ liệu chưa bao phủ tới mốc cần chốt | Có thể bỏ hoặc làm lại công việc | Coi tổng số dòng bằng nhau là đã xong |
| Hỗ trợ/phụ thuộc bắt buộc không còn sẵn | Không đủ khả năng thực hiện/khắc phục | Giữ lịch chỉ vì đã thông báo |
| Cửa sổ không còn đủ cho phần việc đã xác minh | Có thể vượt phạm vi vận hành được phép | Bỏ bước kiểm chứng để kịp giờ |
| Chưa có người quyết định đúng trách nhiệm | Chưa có căn cứ cho phép tiến hành | Coi im lặng là đồng ý |
| Không kiểm soát được tác động trùng | Có thể phân công/hoàn/gửi nhiều lần | Chạy thật ở cả hai bên để so kết quả |

Các tình huống là ví dụ để thiết kế tiêu chí. Không có nghĩa BA tự được dừng một hệ thống thật hoặc mọi vấn đề đều dẫn tới cùng cách xử lý.

### 6.4. “Cho phép có điều kiện” phải chỉ rõ trước bước nào

Cụm từ này dễ bị hiểu thành đã được chuyển ngay rồi hoàn tất bằng chứng sau. Nếu cơ chế dự án dùng quyết định theo từng bước, cần ghi:

- Được làm công việc nào.
- Công việc nào chưa được phép.
- Điều kiện còn lại phải đáp ứng trước điểm gây tác động nào.
- Ai xác minh và ai quyết định cho qua điểm đó.
- Điều gì xảy ra nếu không có bằng chứng đúng lúc.

Ví dụ, được tiếp tục chuẩn bị dữ liệu không tự là được chuyển quyền xử lý thật. Nếu việc đối soát cuối chỉ làm sau khi chốt ghi, có thể cần một điểm quyết định tiếp theo trước mở tiếp nhận ở Mới. Quyết định trước đó không biến kết quả đối soát chưa biết thành đạt.

Không dùng cơ chế này để lách một điều kiện bắt buộc: nếu chưa được phép cho qua bước tiếp theo, phải giữ nguyên giới hạn đó.

### 6.5. Không thay “tạm hoãn” bằng lời hứa sửa

“Đội sẽ sửa trong đêm” là thông tin kế hoạch, chưa phải bằng chứng điều kiện đã đáp ứng. Cần nhận diện bản sửa, ca xác nhận và hồi quy theo tác động, rồi đánh giá lại.

“Người dùng sẽ cẩn thận” cũng chưa chứng minh một kiểm soát thay thế khả thi. Nếu đề xuất biện pháp thủ công, phải làm rõ người thực hiện, dữ liệu đầu vào, khả năng nhận diện trường hợp, chi phí, tác động, bằng chứng và quyền chấp thuận theo cơ chế thực tế. Không tự coi biện pháp chưa kiểm chứng là lý do cho đi tiếp.

## 7. Tổ chức các điểm quyết định

### 7.1. Không dồn mọi câu hỏi vào phút cuối

Có thể đặt các điểm kiểm tra theo logic công việc:

| Điểm | Mục tiêu |
|---|---|
| Khi lập lịch ứng viên | Kiểm tra ràng buộc và khả năng chuẩn bị |
| Trước cửa sổ | Tổng hợp bằng chứng sẵn sàng và phần còn thiếu |
| Trước bước gây tác động | Xác nhận điều kiện của bước đó vẫn phù hợp |
| Sau bước chuyển quan trọng | Kiểm chứng kết quả để quyết định tiếp tục hoặc xử lý vấn đề |
| Khi bàn giao vận hành | Xác định phạm vi đã ổn định theo điều kiện thực tế và trách nhiệm tiếp tục |

Không có khoảng ngày cố định được yêu cầu trong bài. Dự án cần thiết kế lịch phù hợp với công việc và bên tham gia.

AWS có ví dụ dùng các điểm trao đổi go/no-go trước chuyển đổi và xác nhận nguồn lực cho thời điểm thực hiện. Có thể tham khảo cách tách chuẩn bị, quyết định và thông báo; các mốc ngày trong hướng dẫn đó thuộc bối cảnh của hướng dẫn, không phải lịch bắt buộc cho module này. [AWS Prescriptive Guidance — Completing the communication gates](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-governance-playbook/task-follow-communication-gates.html).

### 7.2. Ai cung cấp căn cứ, ai quyết định?

| Công việc | Năng lực/trách nhiệm cần có |
|---|---|
| Xác nhận quy tắc và tác động | Hiểu nghiệp vụ, nguồn yêu cầu và hậu quả vận hành |
| Nhận diện bản/cấu hình | Hiểu phần thực hiện và bộ dự kiến triển khai |
| Cung cấp kết quả kiểm tra | Có bằng chứng ca, điều kiện và quan sát phù hợp |
| Xác nhận dữ liệu | Biết phạm vi, mốc, khóa nối và đối soát |
| Xác nhận khả năng thực hiện/khôi phục | Chứng minh phương án kỹ thuật và phụ thuộc |
| Xác nhận hỗ trợ | Có đầu mối, phạm vi và khả năng tiếp nhận vấn đề |
| Tổng hợp hồ sơ | Nối điều kiện, bằng chứng, điểm mở và kiến nghị |
| Ra quyết định | Có thẩm quyền theo cơ chế thực tế |

Một người có thể đảm nhiệm nhiều việc nếu phù hợp với tổ chức. Bài không tạo RACI bắt buộc hoặc giao quyền cho một chức danh cụ thể.

### 7.3. Mẫu hồ sơ go/no-go

```text
Phạm vi và mục đích chuyển đổi:
Cửa sổ đang xét, quy ước thời gian:
Bộ phần mềm/cấu hình và phiên bản kế hoạch:
Nguồn, quyền xử lý và dữ liệu liên quan:
Các điều kiện áp dụng, căn cứ và trạng thái:
Liên kết bằng chứng; giới hạn hoặc phần cần xem lại:
Phát hiện còn mở và tác động:
Phụ thuộc/nhân sự/cửa sổ đã xác nhận:
Phương án khi chưa thể tiếp tục:
Kiến nghị và lý do:
Quyết định thực tế, người quyết định và thời điểm:
Được phép làm gì; điểm nào chưa được phép:
Việc còn lại, trách nhiệm và điều kiện đánh giá lại:
Phạm vi thông báo và nơi lưu hồ sơ:
```

Ghi “go” hoặc “no-go” một mình không đủ để biết nó áp dụng cho bản nào, nhóm nào và bước nào. Cần giữ được trạng thái điều kiện tại lúc ra quyết định, không chỉ xem bảng cập nhật sau đó.

### 7.4. Nếu chưa có quyết định đúng lúc

Sự im lặng, không tham dự hoặc chưa phản hồi không tự là chấp thuận. Kế hoạch cần có cách chuyển vấn đề theo cơ chế thực tế và xác định việc nào được tiếp tục khi chưa có quyết định.

BA có thể làm rõ thông tin thiếu và trình kiến nghị. Không tự thay người quyết định bằng cách đánh dấu “đã ngầm đồng ý”.

## 8. Khi điều kiện thay đổi trong cửa sổ

### 8.1. Quyết định trước đó có phạm vi hữu hạn

Ngay trước hoặc trong cửa sổ có thể xuất hiện:

- Bản cấu hình khác với bộ đã được xem xét.
- Một phụ thuộc ngừng sẵn sàng.
- Kết quả đối soát cuối có sai lệch chưa giải quyết.
- Công việc thực hiện mất lâu hơn ước lượng.
- Một giao dịch tạo tác động ngoài dự kiến.
- Nguồn lực hỗ trợ bắt buộc không còn khả dụng.

Cần đối chiếu ảnh hưởng với điều kiện và kế hoạch đang có. Không coi quyết định trước cửa sổ là quyền tiếp tục bất kể diễn biến. Cũng không tự áp dụng một cách xử lý giống nhau cho mọi tình huống.

### 8.2. Phân biệt tạm hoãn, dừng tiếp, quay lại và khắc phục tiến

| Thời điểm/tình huống | Câu hỏi cần giải quyết |
|---|---|
| Chưa thực hiện bước chuyển | Có tạm hoãn cửa sổ/phạm vi và giữ vận hành hiện tại không? |
| Đang chuẩn bị, chưa có tác động mới | Dừng ở đâu để không tạo trạng thái dở hoặc mất yêu cầu? |
| Đã chuyển một phần | Phần nào ở Cũ, phần nào ở Mới; có được dừng phần tiếp theo không? |
| Mới đã phát sinh dữ liệu/tác động | Quay lại cần hòa giải gì; hay khắc phục tiến phù hợp hơn? |
| Không đủ dữ kiện để biết trạng thái | Cần bảo vệ/quan sát gì trước quyết định; ai tiếp nhận? |

**Tạm hoãn trước chuyển** không đồng nghĩa **quay lại sau chuyển**. Quay lại thường cần xử lý trạng thái và dữ liệu đã thay đổi, không chỉ đổi đường truy cập.

Ví dụ giả lập: Mới đã nhận phiếu T81, phân công và người nhận bắt đầu xử lý; Cũ chưa có phiếu. Đổi đường về Cũ không tự làm T81 xuất hiện, và nhập lại có thể tạo phân công lần nữa. Phải giữ bằng chứng, xác định phần đã xảy ra và dùng phương án được kiểm chứng theo quyết định phù hợp.

### 8.3. Ví dụ tính thời gian còn lại

**Các giả định số học chỉ dùng cho bài học:**

- Cửa sổ trong ví dụ phải kết thúc lúc **02:00**.
- Từ điểm đang xét, bước chuyển còn **20 phút**, sau đó kiểm chứng **15 phút**.
- Nếu kiểm chứng phát hiện cần quay lại, phương án giả định mất **25 phút**.
- Các phần này trong bài tập diễn ra tuần tự, không chồng lấn.
- Nhóm giả định yêu cầu giữ đủ cả thời gian thực hiện, kiểm chứng và quay lại trước 02:00. Đây là điều kiện của bài tập, không phải chính sách mặc định.

Tổng thời gian cần giữ là:

```text
20 + 15 + 25 = 60 phút
```

Theo mô hình này, bắt đầu chuỗi đó lúc **01:00** là mốc muộn nhất để còn đủ 60 phút. Nếu tới **01:15** vẫn chưa bắt đầu, chỉ còn **45 phút**, ít hơn 60 phút.

Không thể kết luận “vẫn kịp vì chuyển và kiểm chứng chỉ mất 35 phút”: cách tính đó đã bỏ 25 phút mà điều kiện bài tập yêu cầu dành cho quay lại. Cũng không tự sửa thời gian ước lượng để vừa cửa sổ.

Trong thực tế, các ước lượng có thể bất định và phương án có điểm không thể quay lại đơn giản. Cần đội thực hiện xác minh mô hình, dự phòng và căn cứ thời gian; bài không suy từ phép cộng này thành cam kết khôi phục.

### 8.4. Quyết định dừng cần giữ trạng thái vận hành

Nếu quyết định tạm hoãn hoặc dừng tiếp, hồ sơ cần biết:

- Phần nào đã làm và phần nào chưa.
- Hệ nào đang có quyền tiếp nhận/ghi cho từng phạm vi.
- Có yêu cầu đang chờ, đang xử lý hoặc chưa xác minh không.
- Tác động thật nào đã xảy ra.
- Người dùng tiếp tục ở đâu.
- Việc bảo vệ, đối soát hoặc khôi phục nào cần thực hiện theo phương án.
- Ai đang chịu trách nhiệm theo dõi và khi nào đánh giá lại theo cơ chế thực tế.

Không thông báo đơn giản “hoãn rồi” trong khi dữ liệu, quyền ghi hoặc hàng đợi vẫn ở trạng thái sau một phần chuyển đổi. Tạm hoãn lịch là một quyết định; đưa công việc về trạng thái được phép tiếp tục là công việc cần được kiểm chứng.

### 8.5. Nội dung thông báo cần cụ thể

Có thể chuẩn bị mẫu thông báo để người có trách nhiệm sử dụng:

```text
Phạm vi/cửa sổ:
Quyết định đã được ghi nhận:
Lý do và điều kiện chưa đáp ứng:
Phần đã thực hiện, nếu có:
Nơi tiếp tục công việc và giới hạn hiện tại:
Việc tiếp theo, trách nhiệm và điều kiện cập nhật:
Đầu mối tiếp nhận vấn đề:
```

Không đưa một ngày mới chưa được xác nhận thành cam kết. Việc chuẩn bị mẫu không đồng nghĩa đã gửi thông báo thật.

## 9. Dữ liệu và chỉ số là một phần của bằng chứng sẵn sàng

### 9.1. Không dùng số báo cáo đẹp để thay kết quả nghiệp vụ

Tình huống yêu cầu đo thời gian chờ và tỷ lệ sai cấp. Trước chuyển đổi cần biết chỉ số sẽ lấy dữ kiện nào, ở nguồn nào và có giữ được ý nghĩa sau chuyển không.

Cần phân biệt:

- Cấp đúng theo quy tắc.
- Cấp chọn thử của hệ mới.
- Cấp giao thực tế lần đầu.
- Cấp sau khi đã sửa hoặc chuyển lại.
- Mốc phân công/bắt đầu thật.
- Mốc dữ liệu được sao chép vào nơi mới.

Không dùng cấp tính lại để ghi đè cấp giao đầu; không dùng giờ nạp dữ liệu làm giờ phân công. Nếu cần sửa dữ kiện đã ghi sai, phải có căn cứ và quyền phù hợp, đồng thời giữ dấu vết theo cơ chế thực tế.

### 9.2. Định nghĩa phép đo trong ví dụ

**Tỷ lệ sai cấp lần đầu:**

- Mẫu số là phiếu tiền nguyên dương, đã xác nhận đủ chứng từ và có cấp giao đầu thực tế đã xác minh.
- Tử số là các phiếu trong mẫu số có cấp giao đầu khác cấp đúng.
- Giữ lỗi đầu dù sau đó giao lại đúng.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng đã được định tuyến báo riêng.
- Mẫu số 0 không phải tỷ lệ sai 0%.

**Thời gian chờ:**

- Chờ hoàn tất = người nhận đầu bắt đầu xử lý − phân công lần đầu.
- Đã xác nhận chưa bắt đầu tại mốc chốt: báo tuổi chờ đang mở riêng.
- Chưa biết bắt đầu hay chưa: báo chưa xác định, không gán 0.
- Mốc người đúng cấp bắt đầu sau chuyển lại là một phép đo khác nếu cần sử dụng.

Đây là định nghĩa dùng cho ví dụ để kiểm tra tính nhất quán, chưa phải SLA hoặc mục tiêu của tổ chức.

### 9.3. Mẫu dữ liệu kiểm chứng cách báo

**Giả lập, cùng ngày/cùng quy ước, mốc chốt 10:00.** Bảng chứa phiếu nghiệp vụ duy nhất và cấp giao đầu thật đã xác minh trong tình huống mẫu. Bản sao ở hai hệ không tạo phiếu mới.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Người nhận đầu bắt đầu |
|---|---:|---|---|---|---|
| Q01 | 19.999.999 | Đủ | Trưởng bộ phận | 09:00 | 09:08 |
| Q02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:10 | 09:14 |
| Q03 | 30.000.000 | Đủ | Giám đốc | 09:15 | Xác nhận chưa bắt đầu tại 10:00 |
| Q04 | 6.000.000 | Đủ | Trưởng bộ phận | 09:30 | Chưa xác minh |
| Q05 | 25.000.000 | Thiếu | Giám đốc | 09:20 | 09:25 |
| Q06 | 0 | Đủ | Trưởng bộ phận | 09:25 | 09:30 |

Theo định nghĩa:

- Mẫu số Q01–Q04 = **4**.
- Q02 sai cấp đầu → **1/4 = 25%**.
- Q05/Q06 báo riêng vi phạm điều kiện trước chọn cấp.
- Chờ hoàn tất Q01 **8 phút**, Q02 **4 phút**; trung bình **6 phút trên 2 phiếu**.
- Q03 tuổi chờ mở **45 phút**.
- Q04 chưa xác định.

Nếu báo cáo mới loại Q02 vì sau đó đã chuyển đúng, hoặc gán Q04 bằng 0, nó không giữ định nghĩa này. Nếu việc giữ phép đo là điều kiện của phạm vi chuyển, cần ghi trạng thái chưa đáp ứng và xử lý theo điều kiện đó; không tự cho qua vì màn hình chọn cấp mới đã đúng.

Không lấy tập mẫu này làm toàn bộ số ca UAT. Tỷ lệ phiếu giao sai và tỷ lệ ca kiểm tra đạt có mẫu số, mục đích khác nhau.

### 9.4. Không tự suy ra SLA hoặc giá trị cải thiện

Các dữ kiện trên không cho biết thời gian chờ được phép, kết quả duyệt cuối hoặc giá trị sau chuyển. Một đợt có trung bình thấp hơn có thể do nhóm phiếu khác, thời gian quan sát khác hoặc dữ liệu chưa đầy đủ.

Khi dùng chỉ số cho quyết định, cần ghi định nghĩa, phạm vi và chất lượng dữ liệu. Khi đánh giá giá trị sau thay đổi, cần bằng chứng so sánh phù hợp; không biến một chỉ số mẫu thành lý do tự động cho triển khai.

## 10. Các ví dụ độc lập về điều kiện chuyển đổi

### 10.1. Hoàn tiền: bảo vệ tác động duy nhất

Dữ kiện riêng:

- Đơn hàng **900.000 đồng**.
- Hai yêu cầu hoàn nghiệp vụ riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai truyền hai lần.

Kết quả nghiệp vụ phải là tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo khoản hoàn thứ ba.

Nếu phạm vi chuyển có xử lý hoàn, điều kiện minh họa có thể là chứng minh hệ nhận diện đúng yêu cầu mới/lặp và đối soát tác động với nguồn phù hợp. Cần chọn điều kiện cụ thể theo thiết kế thực tế; dữ kiện chưa cho khóa kỹ thuật hoặc hợp đồng thử lại.

Một màn hình báo tổng 500.000 chưa tự chứng minh không hoàn trùng ở bên ngoài nếu chỉ tính từ bảng đã khử trùng hiển thị. Ngược lại, ba dòng log truyền không tự chứng minh có ba khoản hoàn thật. Cần phân biệt tiếp nhận, xử lý và tác động.

Nếu chưa xác minh được tác động của yêu cầu đang dở, không tự phát lại khi đổi hệ. Nếu điều đó làm một điều kiện bắt buộc của phạm vi chưa có bằng chứng, ghi rõ để xem xét tạm hoãn phần tương ứng.

Không dùng SUM(DISTINCT số tiền) làm cơ chế nhận diện hoàn trùng: hai yêu cầu mới có thể cùng số tiền. Không mượn khóa mã vận đơn/sự kiện của giao hàng cho hoàn tiền.

### 10.2. Giao hàng: thiếu sự kiện không được che bằng trạng thái hiện tại

Dữ kiện riêng: API giao hàng có thể **sai thứ tự, gửi trùng hoặc thất lạc**, đối soát theo **mã vận đơn + mã sự kiện**.

Khi lập điều kiện cho phạm vi có chuyển nguồn sự kiện, cần xác định:

- Giữ đầy đủ khóa ghép.
- Nhận diện được truyền lặp theo căn cứ phù hợp.
- Đối soát phần đã/chưa có ở đích tại mốc có ý nghĩa.
- Xử lý dữ kiện chưa xác minh hoặc cùng khóa khác nội dung theo cơ chế có nguồn.
- Giữ lịch sử và áp dụng quy tắc trạng thái/thứ tự đã được xác nhận.

Bài chưa cho dãy trạng thái, số thứ tự, SLA hoặc chính sách phát lại. Không tự chọn bản nhận cuối làm đúng chỉ vì đến sau. Không kết luận sự kiện chưa xảy ra vì chưa nhìn thấy ở đích.

Nếu điều kiện dữ liệu yêu cầu phạm vi chuyển phải đầy đủ mà còn khóa thiếu đã xác minh, cần phản ánh vào trạng thái sẵn sàng. Không lấy một trạng thái hiện tại trông hợp lý để bỏ qua chênh lệch lịch sử.

### 10.3. Hai phương án CRM: lựa chọn giải pháp chưa phải sẵn sàng vận hành

Fit-Gap so sánh **hai phương án CRM**. Kết quả phương án phù hợp hơn chưa chứng minh phương án đó đã có dữ liệu, quyền, tích hợp, đào tạo và hỗ trợ sẵn sàng cho một cửa sổ thật.

Nếu được chọn để triển khai theo ví dụ, cần xây điều kiện dựa trên công việc đích và phụ thuộc đã xác minh. Chưa có bảng tiêu chí hoặc hồ sơ hai CRM trong dữ kiện này, nên không tự xếp hạng hay tuyên bố một phương án thắng.

Không dùng điểm Fit-Gap làm điểm go/no-go để bù điều kiện bắt buộc về vận hành chưa đáp ứng.

### 10.4. Ba hồ sơ nhà cung cấp: điều kiện trước điểm

Bài lựa chọn nhà cung cấp có **ba hồ sơ độc lập với bài CRM**. Bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm** trong phạm vi đang xét.

Nguyên tắc này giúp luyện cách sàng lọc trước so sánh ưu tiên: điểm tốt không tự bù điều kiện bắt buộc chưa có bằng chứng. Tuy vậy, không đồng nhất quy trình lựa chọn nhà cung cấp với quy trình go/no-go; từng quy trình phải có điều kiện và thẩm quyền riêng.

Nếu công cụ đánh giá nằm trong phạm vi chuyển, cần giữ đúng trạng thái chứng minh điều kiện và kết quả sàng lọc khi chuyển dữ liệu. Không biến ô trống hoặc “chưa xác minh” thành đạt, không đưa hồ sơ chưa đủ vào chấm vì lịch chọn đã gần.

Ba hồ sơ không phải ba phương án CRM, và không cộng hai tình huống thành năm lựa chọn trong một bảng.

## 11. Sai lầm thường gặp trong quyết định chuyển đổi

| Sai lầm | Hệ quả | Cách xử lý phù hợp |
|---|---|---|
| Giữ lịch vì đã thông báo | Lịch thay bằng chứng | Đánh giá điều kiện, ghi quyết định và cập nhật thông tin phù hợp |
| Cho đi tiếp vì phần lớn checklist xanh | Một mục quan trọng còn thiếu bị che | Xem từng điều kiện áp dụng, đặc biệt phần bắt buộc |
| Coi bị chặn là không áp dụng | Mất dấu phần chưa kiểm chứng | Giữ trạng thái và phụ thuộc |
| Gọi bản mới “đã UAT” bằng báo cáo bản cũ | Kết luận vượt bằng chứng | Phân tích tác động thay đổi và bổ sung kiểm chứng |
| Chỉ chọn giờ ít giao dịch | Có thể thiếu hỗ trợ/phụ thuộc | Sàng lọc tính khả thi rồi so tác động |
| Bỏ kiểm chứng để kịp cửa sổ | Không biết kết quả sau chuyển | Tính lại phần việc và trình quyết định theo kế hoạch |
| Đổi lại tuyến mà bỏ dữ liệu mới | Có thể mất việc hoặc làm trùng | Dùng phương án có tính trạng thái/tác động đã phát sinh |
| Coi im lặng là cho phép | Không rõ trách nhiệm quyết định | Đi theo cơ chế xử lý chưa có quyết định |
| Thay lịch mà không xác nhận lại nguồn lực | Xác nhận cũ có thể không còn phù hợp | Cập nhật phụ thuộc và bằng chứng liên quan |
| Ghi “hoãn” nhưng không chốt ai đang xử lý | Vận hành bị bỏ giữa hai hệ | Ghi trạng thái, quyền, hàng đợi và nơi tiếp tục |

## 12. Bài tập thực hành

Các tình huống dưới đây là giả lập để luyện lập luận, không mô tả lần kiểm thử hoặc quyết định thật. Hãy làm trước khi đọc mục 13.

### Bài 1. Sàng lọc cửa sổ rồi mới so ưu tiên

Một phạm vi chuyển yêu cầu hai điều kiện theo **giả định riêng của bài tập**:

- Có xác nhận hỗ trợ của bên tích hợp trong cửa sổ.
- Không xung đột với hoạt động bắt buộc của phụ thuộc P.

Nhóm có ba ứng viên:

| Ứng viên | Mức ảnh hưởng tương đối đã phân tích | Hỗ trợ tích hợp | Phụ thuộc P |
|---|---|---|---|
| S1 | Thấp nhất | Chưa có xác nhận | Không xung đột |
| S2 | Cao hơn S1 | Đã xác nhận | Không xung đột |
| S3 | Thấp | Đã xác nhận | Có xung đột chưa giải quyết |

Chưa có hồ sơ sẵn sàng dữ liệu, kết quả kiểm tra hoặc quyết định triển khai.

Hãy:

1. Phân loại ba ứng viên ở bước sàng lọc này.
2. Giải thích có thể chốt cho triển khai S2 ngay hay chưa.
3. Nêu hai việc có thể làm với S1/S3 để đánh giá lại, không tự bỏ điều kiện.
4. Giải thích vì sao điểm ưu tiên cao về “ít ảnh hưởng” không đủ cho S1.

### Bài 2. Đọc ma trận sẵn sàng và viết kiến nghị

Phạm vi P-APP dự kiến chuyển sang bản D2. Bài tập giả định đã xác định các điều kiện K1–K4 là bắt buộc cho phạm vi này. Quy tắc tiền/chứng từ giữ nguyên: tiền nguyên dương kiểm tra trước; hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp; đủ điều kiện thì dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Bảng quan sát giả lập:

| Điều kiện | Dữ kiện |
|---|---|
| K1 — các nhánh quy tắc | Bản D1 có kết quả đúng các ca trong mẫu. D2 đã thay đổi bước gọi kiểm tra chứng từ nhưng chưa có kết quả tương ứng |
| K2 — đường tích hợp trong phạm vi | Ca API của D2 bị chặn do môi trường; đường đó đã xác minh thuộc P-APP |
| K3 — dữ liệu tới mốc chốt | Nạp đầu đã đối soát; phần phát sinh chưa xác minh được mức bao phủ |
| K4 — hỗ trợ cửa sổ | Có xác nhận phù hợp cho cửa sổ đang xét |

Ngoài bảng, nhóm đề xuất “cho đi trước vì 4 mục đã có người phụ trách, và D1 từng đạt”. Chưa có quyết định của người có thẩm quyền.

Hãy:

1. Gán trạng thái bằng chứng phù hợp cho từng điều kiện.
2. Viết đoạn kiến nghị 4–6 câu, nêu đúng giới hạn.
3. Nêu dữ kiện nào cần bổ sung trước khi đánh giá lại.
4. Nếu muốn thu hẹp P-APP để bỏ đường API, cần chứng minh điều gì?
5. Có được đổi kỳ vọng của ca thiếu chứng từ thành giám đốc để kết quả D2 dễ đạt không?

### Bài 3. Thời gian còn lại và tác động đã phát sinh

**Giả định riêng của bài tập:**

- Cửa sổ phải kết thúc lúc **03:00**.
- Còn bước chuyển **15 phút**, kiểm chứng **20 phút**, và nếu cần quay lại sau kiểm chứng thì mất **30 phút**.
- Các phần tuần tự, không chồng lấn.
- Phương án yêu cầu giữ đủ cả ba phần trong cửa sổ.
- Tới **02:05**, chuỗi này chưa bắt đầu.

Hãy tính tổng thời gian cần, thời gian còn lại, phần thiếu nếu có và mốc bắt đầu muộn nhất theo mô hình.

Trong một tình huống giả lập **khác** sau đó, Mới đã nhận phiếu Z10 và có bằng chứng phân công thật; Cũ chưa có Z10. Hãy giải thích:

1. Vì sao đây không còn chỉ là câu hỏi tạm hoãn trước chuyển?
2. Đổi tuyến về Cũ có giải quyết Z10 không?
3. Hồ sơ cần giữ những dữ kiện nào trước khi quyết định tiếp tục/quay lại?
4. Có được tự nhập lại và phân công lại Z10 chỉ để làm hai bên khớp không?

Hai phần của bài là các tình huống độc lập; không tự coi Z10 đã phát sinh trong phần phép tính chưa bắt đầu.

### Bài 4. Phân biệt bằng chứng nghiệp vụ và số báo cáo

Dùng bảng Q01–Q06 và định nghĩa ở mục 9, không có thêm phiếu nào. Một báo cáo đề xuất trình bày:

- Đếm bản Cũ và bản sao Mới thành hai phiếu riêng.
- Loại Q02 khỏi mẫu sai cấp vì đã chuyển đúng sau đó.
- Gán Q04 chờ 0 vì thiếu mốc bắt đầu.
- Gộp tuổi chờ mở Q03 vào trung bình chờ hoàn tất.
- Dùng kết quả tính lại cấp đúng để thay cấp giao đầu.

Hãy nêu:

1. Mẫu số, tử số và tỷ lệ sai cấp đầu đúng theo định nghĩa.
2. Trung bình chờ hoàn tất, tuổi chờ mở và trường hợp chưa xác định.
3. Cách báo Q05/Q06.
4. Những điểm của báo cáo đề xuất làm đổi ý nghĩa dữ liệu.
5. Có thể kết luận đạt SLA hoặc hệ mới làm giảm chờ từ bảng này không?

### Bài 5. Bốn tình huống không được trộn

**a. Hoàn tiền:** đơn 900.000 đồng; hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai truyền hai lần. Dữ liệu hiển thị ở Mới cho tổng 500.000 nhưng chưa có bằng chứng đối chiếu tác động thật. Hãy nêu kết quả cần bảo vệ, điều chưa chứng minh và thông tin cần làm rõ trước khi tiếp tục xử lý yêu cầu đang dở ở hệ khác.

**b. Giao hàng:** nguồn và phạm vi đối soát đã xác nhận có (V1, E1), (V1, E2), (V2, E1). Mới chỉ có (V1, E1) và (V2, E1). Mốc chuyển dữ liệu đã được xác minh phải bao phủ cả ba khóa. Hãy nêu sai lệch và lý do không kết luận trạng thái cuối chỉ từ các mã E1/E2.

**c. CRM:** Fit-Gap có hai phương án, một phương án được đánh giá phù hợp hơn trong giả định bài tập. Hãy nêu vì sao chưa thể dùng kết quả đó làm quyết định chuyển đổi tại một giờ cụ thể.

**d. Nhà cung cấp:** ba hồ sơ A, B, C độc lập với CRM; A/B chứng minh đủ điều kiện, C chưa chứng minh đủ nhưng có điểm dự kiến cao. Hãy nêu cách xử lý C ở bước sàng lọc và mối liên hệ có giới hạn với việc sàng lọc cửa sổ chuyển đổi.

## 13. Gợi ý tự đối chiếu

### Bài 1

- **S1:** chưa chứng minh đủ điều kiện vì hỗ trợ tích hợp chưa xác nhận.
- **S2:** vượt hai điều kiện sàng lọc đã cho, có thể tiếp tục đánh giá. Chưa phải quyết định cho triển khai.
- **S3:** chưa đáp ứng vì xung đột phụ thuộc chưa giải quyết.

S2 còn thiếu hồ sơ sẵn sàng và quyết định theo cơ chế thực tế. Không suy từ việc có cửa sổ khả thi thành hệ thống đã đủ điều kiện.

Với S1 có thể xác minh khả năng hỗ trợ đúng cửa sổ hoặc xem cửa sổ khác; với S3 cần xử lý/xác nhận lại phụ thuộc hoặc phân tích phương án khác. Nếu đề xuất đổi phạm vi, phải đánh giá khả năng tách và quyết định tương ứng. Không tự bỏ hai điều kiện của bài.

Mức ảnh hưởng thấp là thuộc tính so ưu tiên giữa các lựa chọn khả thi. Nó không tạo ra nguồn lực hỗ trợ còn chưa được xác nhận.

### Bài 2

| Điều kiện | Trạng thái phù hợp |
|---|---|
| K1 | Cần xem lại phần bằng chứng liên quan: D2 đã đổi bước kiểm tra chứng từ, chưa có kết quả tương ứng |
| K2 | Chưa xác minh do bị chặn, không phải không áp dụng |
| K3 | Chưa xác minh đủ tới mốc chốt |
| K4 | Đáp ứng theo xác nhận được cung cấp cho cửa sổ |

Một đoạn kiến nghị:

> Chưa có đủ bằng chứng đề nghị cho triển khai P-APP trên D2 trong cửa sổ đang xét. Kết quả D1 cần được xem lại ở phần chịu tác động của thay đổi kiểm tra chứng từ. Đường API thuộc phạm vi còn bị chặn, và phần dữ liệu phát sinh chưa được xác minh bao phủ tới mốc chốt. Xác nhận hỗ trợ là căn cứ thuận lợi nhưng không thay cho ba điều kiện còn thiếu. Cần bổ sung bằng chứng, cập nhật hồ sơ và trình đánh giá lại theo cơ chế quyết định thực tế.

Cần ít nhất: nhận diện phần đổi của D2 và phạm vi kiểm chứng lại; kết quả phù hợp trên bộ đang xét; điều kiện chạy API và bằng chứng đường đó; kết quả đối soát phần phát sinh với mốc bao phủ có ý nghĩa. Nếu có thay đổi tiếp, xem lại ảnh hưởng tương ứng.

Muốn bỏ API khỏi P-APP phải chứng minh ranh giới mới khả thi, các điểm gọi/phụ thuộc không đi qua đường đó, người dùng và dữ liệu được xử lý đúng trong phạm vi mới, rồi có quyết định phù hợp. Không chỉ đổi ô “áp dụng” trong bảng.

Không được đổi kỳ vọng nghiệp vụ thiếu chứng từ thành chọn giám đốc khi nguồn vẫn yêu cầu trả bổ sung trước chọn cấp. Nếu thực sự đề xuất đổi quy tắc, đó là việc cần căn cứ và quyết định riêng, không phải cách làm bản D2 đạt.

### Bài 3

```text
Cần: 15 + 20 + 30 = 65 phút
Còn từ 02:05 tới 03:00: 55 phút
Thiếu theo mô hình: 65 − 55 = 10 phút
Mốc bắt đầu muộn nhất: 03:00 − 65 phút = 01:55
```

Theo điều kiện giả định, tại 02:05 không còn đủ thời gian cho cả chuỗi. Không bỏ 30 phút quay lại hoặc tự rút ước lượng để kết luận kịp. Cần trình quyết định theo phương án thực tế; bài toán không tự trao quyền kéo dài cửa sổ.

Ở tình huống Z10, đã có dữ liệu/tác động thật ở Mới. Cần xử lý trạng thái sau chuyển một phần, không chỉ đổi một lịch chưa bắt đầu. Đổi tuyến về Cũ không tự bổ sung Z10 hoặc bảo vệ khỏi phân công trùng.

Hồ sơ cần giữ định danh, đầu vào/phiên bản, thời điểm tiếp nhận và phân công, bằng chứng tác động, trạng thái hiện tại, nguồn Cũ còn thiếu gì, hệ đang có quyền xử lý và các yêu cầu liên quan đang dở/chưa xác minh. Đội có trách nhiệm cần chứng minh phương án tiếp tục hoặc quay lại; người có thẩm quyền quyết định theo cơ chế thực tế.

Không tự nhập lại/phân công lại chỉ để làm khớp. Hành động đó có thể tạo tác động thứ hai và làm mất ý nghĩa lịch sử.

### Bài 4

Kết quả đúng theo định nghĩa:

| Nội dung | Kết quả |
|---|---|
| Mẫu số sai cấp đầu | Q01–Q04: 4 phiếu duy nhất |
| Tử số | Q02: 1 phiếu |
| Tỷ lệ | 25% |
| Chờ hoàn tất | Q01 8 phút; Q02 4 phút; trung bình 6 phút trên 2 phiếu |
| Tuổi chờ mở | Q03: 45 phút tại 10:00 |
| Chưa xác định | Q04 |
| Vi phạm điều kiện | Q05 thiếu chứng từ; Q06 tiền không hợp lệ, báo riêng |

Các đề xuất trong bài đều làm sai ý nghĩa đã định nghĩa:

- Đếm bản sao làm phiếu mới tạo đếm đôi.
- Loại Q02 hoặc thay cấp giao đầu bằng cấp đúng che lỗi đã xảy ra.
- Gán Q04 bằng 0 biến chưa biết thành đã biết.
- Gộp Q03 vào trung bình hoàn tất trộn tuổi chờ mở với khoảng đã hoàn tất.

Không có SLA, dữ liệu so sánh trước/sau tương đương hay kết quả duyệt cuối. Không kết luận đạt SLA hoặc chuyển đổi đã giảm chờ.

### Bài 5

**a. Hoàn tiền**

Kết quả cần bảo vệ: hai khoản riêng tạo tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại thứ hai không thêm khoản mới.

Số hiển thị chưa chứng minh tác động thật không trùng. Cần định danh yêu cầu/lần truyền lại, trạng thái tác động đã xảy ra hoặc chưa xác minh, nguồn đối chiếu phù hợp và hệ được giao tiếp tục. Chưa có khóa kỹ thuật hay hợp đồng thử lại trong dữ kiện; cần làm rõ, không tự phát lại yêu cầu.

**b. Giao hàng**

Thiếu **(V1, E2)** trong phạm vi đã xác minh phải được bao phủ. Hai khóa còn lại không bù khóa thiếu; không gộp theo E1 mà bỏ mã vận đơn.

Các mã E1/E2 chưa được định nghĩa là thứ tự nghiệp vụ. Chưa có quy tắc trạng thái, nên không suy ra trạng thái cuối hoặc coi bản nhận sau là đúng. Việc Mới thiếu một sự kiện không phủ nhận sự kiện đã có ở nguồn.

**c. CRM**

Fit-Gap trả lời mức phù hợp của hai phương án theo phạm vi đánh giá. Chuyển đổi cần thêm bộ ứng viên thực tế, dữ liệu, quyền, tích hợp, hỗ trợ, phương án và quyết định cho cửa sổ. Kết quả phù hợp hơn không tự chứng minh các điều kiện đó.

**d. Nhà cung cấp**

C chưa chứng minh đủ điều kiện nên không được vào chấm trong phạm vi đang xét. Điểm dự kiến không bù điều kiện bắt buộc; nếu có cơ chế bổ sung thì cần xác minh hoàn tất trước chấm.

Mối liên hệ với chọn cửa sổ là cách nghĩ **sàng lọc điều kiện trước so ưu tiên**. Không áp nguyên tiêu chí/điểm/thẩm quyền nhà cung cấp sang go/no-go. Ba hồ sơ độc lập với hai phương án CRM.

## 14. Checklist chuẩn bị hồ sơ quyết định

- [ ] Phạm vi chuyển đổi và bộ phiên bản được nhận diện?
- [ ] Thời điểm ứng viên được phân biệt với lịch dự kiến và quyết định?
- [ ] Ràng buộc nghiệp vụ, phụ thuộc và nguồn lực đã có căn cứ?
- [ ] Cửa sổ có tính thời gian kiểm chứng và phương án khi có vấn đề?
- [ ] Điều kiện áp dụng được xác định trước khi đọc kết quả?
- [ ] Điều kiện bắt buộc không bị bù bằng điểm/tỷ lệ chung?
- [ ] Mỗi điều kiện có nguồn, bằng chứng và trách nhiệm phù hợp?
- [ ] Chưa đáp ứng, chưa xác minh và cần xem lại được tách?
- [ ] Bằng chứng còn phù hợp với bản/cấu hình/phạm vi/cửa sổ đang xét?
- [ ] Dữ liệu ban đầu và phần phát sinh được đối soát tới mốc có ý nghĩa?
- [ ] Công việc đang mở, thử lại và yêu cầu tới trễ có phương án?
- [ ] Tác động thật và kết quả tính thử được phân biệt?
- [ ] Phương án quay lại có tính dữ liệu và tác động mới?
- [ ] Tiêu chí tạm hoãn nêu phần bị ảnh hưởng và điều kiện đánh giá lại?
- [ ] Việc được phép làm và bước chưa được phép được ghi rõ?
- [ ] Người ra quyết định được xác định theo cơ chế thực tế?
- [ ] Nếu dừng/hoãn, trạng thái vận hành và nơi người dùng tiếp tục đã rõ?
- [ ] Lịch sử, mẫu số và dữ kiện chưa biết giữ nguyên ý nghĩa?
- [ ] Thông báo chỉ nêu quyết định và lịch đã được xác nhận?

Checklist giúp chuẩn bị hồ sơ; nó không tự thay thế tiêu chí nghiệm thu hoặc phê duyệt triển khai của tổ chức.

## Tài liệu tham khảo

- [AWS Prescriptive Guidance — Cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/cutover-stage.html): tham khảo chọn thời điểm, sẵn sàng vận hành và việc tính dữ liệu phát sinh khi quay lại.
- [AWS Prescriptive Guidance — Pre-cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/pre-cutover-stage.html): tham khảo chuẩn bị kế hoạch, phụ thuộc và trình tự thực hiện có người phụ trách.
- [AWS Prescriptive Guidance — Completing the communication gates](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-governance-playbook/task-follow-communication-gates.html): tham khảo việc tổ chức điểm quyết định và thông tin trước chuyển đổi. Không áp các mốc ngày của hướng dẫn thành lịch bắt buộc trong bài.
- Quy tắc tiền/chứng từ, dữ kiện hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa giao hàng là dữ liệu học tập được cung cấp cho module. Các cửa sổ, điều kiện mẫu, mã, kết quả và ước lượng bổ sung trong bài là giả lập; không phải chính sách, quyết định hay bằng chứng vận hành thật.
