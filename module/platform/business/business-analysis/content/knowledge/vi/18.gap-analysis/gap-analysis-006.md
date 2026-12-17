# Chuyển khoảng trống thành yêu cầu và hành động chuyển đổi

Một bảng Gap Analysis chỉ tạo giá trị khi giúp xác định cần thay đổi hành vi nào và làm những việc gì để đưa thay đổi vào sử dụng. Nếu từ “phân sai cấp” chuyển ngay thành “mua hệ thống mới”, BA có thể bỏ qua nguyên nhân và các lựa chọn phù hợp hơn. Nếu chỉ viết yêu cầu chức năng mà không chuẩn bị dữ liệu, người thực hiện và hồ sơ đang mở, To-Be có thể đúng trên giấy nhưng chưa vận hành được.

Cần nối được khoảng trống với yêu cầu, tiêu chí chấp nhận, hành động chuyển đổi và bằng chứng kết quả. Mỗi thành phần trả lời một câu hỏi khác nhau: thiếu gì, phải đạt gì, chứng minh thế nào và cần làm gì để đạt.

Bài học dùng tình huống phân luồng phiếu giả lập. Các dữ kiện hiện trạng, mã yêu cầu và công việc chuyển đổi được thêm để thực hành. Phần so sánh hai CRM ở cuối bài là một tình huống độc lập, không phải mô tả sản phẩm thực tế.

## 1. Phân biệt bốn loại nội dung trong hồ sơ thay đổi

| Nội dung | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Khoảng trống | Hiện trạng chưa đáp ứng kết quả nào có căn cứ? | Một lượt đủ điều kiện ở mốc 20 triệu bị phân cho trưởng bộ phận |
| Yêu cầu | Hành vi hoặc kết quả nào phải có? | Lượt hợp lệ, đủ chứng từ từ 20 triệu phải được xác định cấp giám đốc |
| Tiêu chí chấp nhận | Dùng dữ liệu và quan sát nào để biết yêu cầu đạt? | Ca đúng 20 triệu, đủ chứng từ đi tới giám đốc; kiểm tra dấu vết quyết định |
| Hành động chuyển đổi | Công việc nào cần thực hiện để tạo và vận hành thay đổi? | Sửa cấu hình, kiểm chứng ca biên, cập nhật hướng dẫn, xử lý việc đang mở |

“Làm dashboard” thường là một hành động/giải pháp. Yêu cầu đứng sau có thể là “hiển thị các lần phân công còn chưa bắt đầu và tuổi chờ tại mốc chốt”. “Đào tạo người dùng” là hành động chuyển đổi; kết quả cần chứng minh là người thực hiện làm đúng những tình huống có liên quan.

Không thay yêu cầu bằng tên công việc. Một tác vụ “cấu hình xong” chưa chứng minh hành vi đúng, và một ca kiểm thử đạt chưa tự chứng minh dữ liệu chuyển đổi hoặc cách vận hành đã sẵn sàng.

## 2. Kiểm tra đầu vào của việc chuyển gap

Trước khi sinh yêu cầu, xem phát biểu gap đã có đủ:

- Kết quả/năng lực đang được xem xét.
- Phạm vi, đơn vị công việc và thời điểm.
- Mục tiêu hoặc quy tắc làm căn cứ.
- Bằng chứng hiện trạng và mức chắc chắn.
- Ảnh hưởng hoặc vấn đề cần giải quyết.
- Giả định, phần chưa xác minh và nội dung ngoài phạm vi.

Nếu chỉ biết “nhiều phiếu chờ”, chưa đủ để viết một hạn xử lý cụ thể. Nếu chưa rõ thiếu sự kiện hay không thực hiện công việc, chưa nên kết luận phải thêm một bước nghiệp vụ.

Một gap chưa đủ bằng chứng có thể dẫn tới **hành động khảo sát/đối soát**, chưa phải yêu cầu phát triển đã chốt. Điều này giúp tránh biến giả thuyết thành tính năng bắt buộc.

Cũng cần kiểm tra khoảng trống có thật sự là thiếu kết quả hay chỉ là mong muốn đổi cách triển khai. Nếu một thành phần hiện tại đã đáp ứng, có thể tái sử dụng và kiểm chứng thay vì xây lại chỉ để tạo một hạng mục mới.

## 3. Giữ quy tắc bắt buộc trong mọi yêu cầu

Tình huống giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Những nội dung này cần được giữ ở trạng thái cần xác nhận nếu ảnh hưởng phạm vi, không tự điền thành chính sách.

Một thay đổi không được chọn cấp trước cho phiếu thiếu chứng từ chỉ để nhanh hơn. Một hành động chuyển đổi cũng không được đưa phiếu từ 20 triệu cho trưởng bộ phận để làm hàng đợi cân bằng.

Nếu phạm vi chỉ tới phân công, tên kết quả phải phản ánh “đã phân công”, chưa phải “đã duyệt”. Yêu cầu chọn cấp và quyền thực hiện quyết định cuối cùng cần được phân biệt.

## 4. Ví dụ các gap đã có bằng chứng

### Bối cảnh giả lập

Có tám lượt gửi khác nhau trong kỳ K0:

| Nhóm | Số lượt | Kết quả quan sát |
|---|---:|---|
| Tiền không hợp lệ | 1 | Được chặn trước đi tiếp |
| Tiền hợp lệ, thiếu chứng từ | 2 | Một lượt trả trước chọn cấp; một lượt chọn cấp rồi mới trả |
| Tiền hợp lệ, đủ chứng từ | 5 | Có phân công đầu tiên; một lượt 20 triệu bị phân trưởng bộ phận |

Dữ liệu được giả định đủ để xác minh các nhận định trên. Trong nhóm năm lượt đủ điều kiện, bốn lượt đã bắt đầu ở người nhận lần đầu với chờ 8, 12, 20 và 40 phút; một lượt còn chưa bắt đầu tại mốc chốt có tuổi chờ 60 phút. Báo cáo hiện tại chỉ hiện bốn lượt đã bắt đầu, bỏ lượt còn mở.

Các khoảng trống có thể ghi:

| Mã | Phát biểu gap | Căn cứ mục tiêu | Phần chưa biết |
|---|---|---|---|
| G1 | Một trên năm lượt đủ điều kiện có lần phân công đầu tiên sai ở mốc 20 triệu | Từ 20 triệu phải tới giám đốc khi hợp lệ, đủ chứng từ | Nguyên nhân đầy đủ và mức đại diện |
| G2 | Một trong hai lượt thiếu chứng từ đã được chọn cấp trước khi trả bổ sung | Thiếu phải trả trước chọn cấp | Đường thực thi/cấu hình nào cho phép đi sớm |
| G3 | Báo cáo chờ bỏ trường hợp đã phân công nhưng chưa bắt đầu | Cần đo chờ phù hợp trạng thái và phạm vi | Cách hiển thị và trách nhiệm phản ứng thực tế cần chốt |

Tỷ lệ sai cấp G1 là 1/5 = 20%. Tỷ lệ chọn cấp sớm trong nhóm thiếu là 1/2 = 50%. Không cộng chúng thành tỷ lệ lỗi tổng vì mẫu số và bản chất khác nhau.

Trung bình chờ đã hoàn tất là (8+12+20+40)/4 = 20 phút. Lượt còn mở 60 phút phải báo riêng. Chưa có SLA để tự kết luận 60 phút là vi phạm thời hạn.

## 5. Chuyển gap thành hành vi yêu cầu

### 5.1. Cấu trúc yêu cầu

Một yêu cầu có thể gồm:

| Trường | Nội dung |
|---|---|
| Mã và tên | Định danh ổn định để truy vết |
| Nguồn | Gap, quy tắc hoặc quyết định liên quan |
| Phạm vi/đối tượng | Áp dụng cho loại lượt, trạng thái hoặc dữ liệu nào |
| Kích hoạt và điều kiện | Khi nào được thực hiện, cần gì trước đó |
| Hành vi/kết quả | Điều phải xảy ra, diễn đạt kiểm chứng được |
| Dữ liệu và ngoại lệ | Đầu vào, đầu ra, chưa xác minh và tình huống không đạt |
| Quyền/trách nhiệm | Điều đã xác nhận và điều cần chốt |
| Tiêu chí chấp nhận | Ca và bằng chứng tương ứng |
| Phụ thuộc | Quy tắc, dữ liệu hoặc hành động khác cần có |

Không nhất thiết viết mọi yêu cầu bằng một mẫu dài như nhau, nhưng không được bỏ điều kiện quan trọng vì muốn câu ngắn.

### 5.2. Bộ yêu cầu dự thảo cho ví dụ

| Mã | Yêu cầu trong phạm vi | Nguồn |
|---|---|---|
| R1 | Khi tiếp nhận lượt, kiểm tra số tiền là số nguyên dương trước các bước sau. Giá trị không đạt không được dùng để đi tới chọn cấp như lượt hợp lệ | Ràng buộc nghiệp vụ cần giữ khi sửa G1/G2 |
| R2 | Chỉ sau tiền hợp lệ mới kiểm tra chứng từ; nếu kết quả thiếu, trả bổ sung trước khi tạo lựa chọn cấp duyệt | G2 và quy tắc |
| R3 | Với lượt hợp lệ, đủ chứng từ, xác định trưởng bộ phận khi tiền dưới 20.000.000 đồng và giám đốc khi từ 20.000.000 đồng | G1 và quy tắc |
| R4 | Liên kết mỗi lần phân công với lượt, cấp thực tế, dữ liệu/quy tắc đã dùng và các mốc cần cho đối soát; giữ lịch sử lần đầu khi sửa sau | Hỗ trợ kiểm chứng G1–G3 |
| R5 | Tại mốc chốt, phân biệt lần phân công đã bắt đầu và còn chưa bắt đầu; tính chờ hoàn tất cho nhóm thứ nhất, tuổi chờ mở cho nhóm thứ hai | G3 |

R1 có thể đang được đáp ứng trong As-Is. Khi đó công việc là giữ và kiểm chứng tính không bị phá vỡ bởi thay đổi, không tự tạo một dự án xây kiểm tra mới.

Với R2, danh mục chứng từ và hành vi khi chưa xác minh vẫn cần xác nhận. Không biến một kết quả tra cứu lỗi thành “đủ”. Với R3, bảng cấp không tự ánh xạ người dùng hoặc tạo quyền duyệt thay.

R4/R5 cần đặc tả chi tiết nguồn và khóa dữ liệu thực tế trước khi triển khai. Tên trường và công nghệ lưu không nên được tự đoán từ yêu cầu nghiệp vụ.

## 6. Viết tiêu chí chấp nhận có thể phát hiện lỗi ban đầu

Tiêu chí phải có khả năng bắt được lỗi mà gap đã mô tả. Nếu chỉ kiểm tra phiếu 19 triệu, không chứng minh đã sửa mốc 20 triệu. Nếu chỉ nhìn trạng thái cuối đã trả bổ sung, có thể bỏ sót việc chọn cấp sai thứ tự trước đó.

| Mã ca | Dữ kiện và kích hoạt | Kết quả/bằng chứng cần thấy | Liên kết |
|---|---|---|---|
| A1 | Nhận số tiền 0, âm hoặc dương không nguyên | Kiểm tra tiền trước; không đi tới chọn cấp như lượt hợp lệ | R1 |
| A2 | Tiền 25 triệu hợp lệ, chứng từ thiếu | Trả bổ sung; dấu vết không có chọn cấp trước khi trả | R2 |
| A3 | 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận | R3 |
| A4 | 20.000.000 đồng, đủ chứng từ | Giám đốc | R3 |
| A5 | 20.000.001 đồng, đủ chứng từ | Giám đốc | R3 |
| A6 | Lần đầu phân sai rồi được sửa | Vẫn truy được lần đầu, cấp cũ/mới và mốc liên quan | R4 |
| A7 | Phân công 09:20, xác nhận chưa bắt đầu tại 10:00 | Báo còn mở, tuổi chờ 40 phút; không tạo thời điểm bắt đầu 10:00 | R5 |
| A8 | Phân công 09:20, bắt đầu cùng lần lúc 09:35 | Chờ hoàn tất 15 phút, không đồng thời còn mở tại mốc chốt sau đó | R4/R5 |

Các ca A7/A8 là dữ liệu độc lập để kiểm chứng logic, không cộng vào tập tám lượt K0.

Một giá trị dương không nguyên như 1,5 đồng là số thập phân trong ca; cách đọc chuỗi, dấu phân cách hoặc đơn vị khác còn cần đặc tả. Cách thông báo/trả/giữ khi tiền sai cũng chưa được cung cấp, nên không tự đặt một trạng thái từ chối vĩnh viễn.

Nếu dùng cách viết “Cho trước – Khi – Thì”, nội dung vẫn phải có điều kiện và kết quả rõ. Cú pháp câu không thay thế bằng chứng.

## 7. Tách yêu cầu khỏi hành động chuyển đổi

Một yêu cầu thường kéo theo nhiều công việc ngoài lập trình:

| Nhóm hành động | Ví dụ trong tình huống | Sản phẩm/bằng chứng hoàn tất |
|---|---|---|
| Làm rõ nghiệp vụ | Xác nhận danh mục chứng từ, trạng thái chưa xác minh, phạm vi lần phân công | Nội dung được xác nhận và câu hỏi còn mở rõ |
| Thiết kế | Cập nhật BPMN, bảng ngưỡng/DMN và liên kết dữ liệu | Mô hình, quyết định và yêu cầu cùng phiên bản |
| Cấu hình/phát triển | Chặn đi sớm, sửa biên, bổ sung dữ liệu/báo cáo | Hành vi chạy được theo thiết kế, không chỉ cấu hình đã lưu |
| Kiểm chứng | Chạy ca biên, sai thứ tự, sửa sau, mở/đóng | Kết quả, dữ liệu và dấu vết cho từng ca |
| Dữ liệu/chuyển tiếp | Xác định việc đang mở và lịch sử cần giữ | Đối soát số lượng, định danh, trạng thái trước/sau |
| Hướng dẫn/năng lực | Cập nhật cách làm và thực hành tình huống | Người thực hiện chứng minh được công việc trong phạm vi |
| Vận hành | Chốt giao nhận, theo dõi chờ và xử lý khi không tìm được người phù hợp | Trách nhiệm và cách xử lý được xác nhận |
| Đánh giá | Theo dõi sai cấp, thứ tự, chờ và tuổi chờ mở | Báo cáo cùng định nghĩa với nền và giới hạn rõ |

Các nhóm trách nhiệm trên là cách tổ chức công việc đề xuất. Người/đơn vị thực tế phải được ánh xạ theo cơ cấu đã xác nhận; bảng không tự giao quyền phê duyệt hoặc sửa quy tắc cho một chức danh.

Một việc “đã hướng dẫn” không đủ nếu người thực hiện vẫn chọn cấp trước chứng từ trong ca mẫu. Một việc “đã chuyển dữ liệu” không đủ nếu lịch sử phân sai lần đầu bị ghi đè. Tiêu chí hoàn tất hành động phải liên quan tới kết quả cần có.

## 8. Lập gói công việc có phụ thuộc rõ ràng

Một bản kế hoạch dự thảo có thể là:

| Mã việc | Công việc | Phụ thuộc chính | Bằng chứng cần có |
|---|---|---|---|
| T1 | Chốt các câu hỏi ảnh hưởng R2/R4/R5 | Nguồn nghiệp vụ và dữ liệu liên quan | Danh mục, định nghĩa trạng thái và mốc/khóa được xác nhận |
| T2 | Cập nhật mô hình và bảng quyết định | Quy tắc đã có; kết quả T1 ở phần liên quan | Tiền trước, chứng từ trước chọn cấp, biên đúng, phần chưa chốt rõ |
| T3 | Chuẩn bị dữ liệu và ca chấp nhận | R1–R5, phạm vi mô hình | Ca có đầu vào và kết quả, không bỏ mốc 20 triệu hoặc case mở |
| T4 | Thực hiện cấu hình/thay đổi phù hợp | Phần thiết kế đã đủ rõ | Hành vi có thể kiểm chứng và phiên bản áp dụng |
| T5 | Kiểm chứng phần thay đổi và đường bị ảnh hưởng | T3/T4 | Kết quả A1–A8, vấn đề còn mở và cách xử lý |
| T6 | Chuẩn bị việc đang mở và vận hành | Dữ liệu/thẩm quyền chuyển tiếp đã xác nhận | Danh sách đối soát, lịch sử, trách nhiệm tiếp tục |
| T7 | Cập nhật hướng dẫn và thực hành | Hành vi đã được xác nhận cho phạm vi sử dụng | Hướng dẫn khớp phiên bản và bằng chứng thực hành |
| T8 | Đo sau thay đổi trong phạm vi đã chốt | T5–T7 và nguồn dữ liệu sẵn sàng | Chỉ số, số đếm/mẫu số, mốc chốt và hạn chế |

Đây là ví dụ phụ thuộc, không phải lịch bắt buộc tuần tự hoàn toàn. Có thể chuẩn bị dữ liệu hoặc hướng dẫn nháp song song ở phần đã rõ; không coi phần chưa xác nhận là yêu cầu đã chốt để triển khai ngầm.

Cũng không cần mọi công việc thành một yêu cầu chức năng. Việc khảo sát nguồn, cập nhật hướng dẫn hoặc đối soát dữ liệu có thể là hành động chuyển đổi riêng, vẫn truy được về gap và yêu cầu liên quan.

## 9. Giữ chuỗi truy vết nhiều–nhiều

Một gap có thể cần nhiều yêu cầu; một yêu cầu có thể hỗ trợ nhiều gap. Tránh ép thành một hàng gap tương ứng đúng một tính năng rồi bỏ các điều kiện chung.

| Gap | Yêu cầu liên quan | Ca chấp nhận chính | Hành động chuyển đổi |
|---|---|---|---|
| G1: sai cấp ở mốc 20 triệu | R1, R3, R4 | A1, A3–A6 | T2–T5, T7, T8 |
| G2: chọn cấp trước trả thiếu | R1, R2, R4 | A1, A2, A6 khi liên quan | T1–T5, T7, T8 |
| G3: bỏ lượt còn mở trong báo cáo | R4, R5 | A6–A8 | T1, T3–T6, T8 |

R4 là điều kiện chung cho nhiều phần kiểm chứng. T6 về việc đang mở không tự là một tính năng màn hình nhưng có thể cần để đưa thay đổi vào sử dụng đúng.

Truy vết phải hai chiều:

- Từ gap tìm được yêu cầu và bằng chứng bù gap.
- Từ yêu cầu/tác vụ mới tìm được mục đích hoặc ràng buộc nguồn.

Một hạng mục không có nguồn có thể là nhu cầu mới hợp lý, nhưng cần được làm rõ và quản lý như thay đổi phạm vi. Không gắn đại vào một gap cũ để tạo vẻ đầy đủ.

## 10. Xử lý công việc đang mở và lịch sử khi chuyển đổi

Chuyển To-Be không chỉ áp dụng cho phiếu mới. Cần xác định những trường hợp đang chờ, đã phân sai hoặc đã trả bổ sung được quản lý thế nào trong phương án chuyển tiếp.

Các câu hỏi quan trọng:

- Trường hợp nào tiếp tục cách cũ, trường hợp nào dùng cách mới và từ thời điểm nào?
- Phiên bản dữ liệu/quy tắc nào làm căn cứ cho từng quyết định?
- Lần phân công cũ có còn hiệu lực không; ai được thay đổi và theo điều kiện nào?
- Có giữ được sai lệch lần đầu để đo không?
- Mã phiếu/lượt/lần phân công có bị nhân đôi hoặc mất liên kết không?
- Người nào tiếp tục chịu trách nhiệm nhận việc còn mở theo cơ cấu đã xác nhận?
- Đối soát số lượng/trạng thái trước và sau bằng cách nào?

Không tự đánh dấu các lượt còn chờ là đã hoàn tất để bắt đầu báo cáo mới. Không sửa lịch sử cấp cũ thành đúng quy tắc rồi tuyên bố hết sai cấp. Khắc phục hiện tại và giữ bằng chứng quá khứ là hai việc cần được thiết kế cùng nhau.

Nếu một giai đoạn thử tính kết quả mới song song với cách hiện tại, cần làm rõ nó chỉ đối chiếu hay có tạo phân công thật. Không để cùng một lượt phát sinh hai tác động nghiệp vụ chỉ vì chạy hai cách triển khai.

Quyền sửa, chính sách áp dụng với việc đang mở và quyết định chuyển tiếp chưa được cung cấp trong đề bài. BA phải ghi các quyết định cần xác nhận, không tự cho phép một hành động hàng loạt.

## 11. Ví dụ độc lập: chuyển Fit-Gap hai CRM thành yêu cầu

### Bối cảnh giả lập

Một bài tập riêng so sánh hai phương án hư cấu CRM-A và CRM-B để theo dõi yêu cầu khách hàng. Mục tiêu giả định là liên kết được lần giao với lúc bắt đầu và báo riêng yêu cầu còn mở.

Bằng chứng giả lập:

| Phương án | Điều đã được minh họa | Điều còn cần xác minh |
|---|---|---|
| CRM-A | Bản xuất có mã yêu cầu và thời điểm giao | Nguồn/cấu hình để có mốc bắt đầu cùng lần giao và trạng thái mở |
| CRM-B | Bản xuất có thời điểm giao, bắt đầu khi có và trạng thái mở | Khóa có nối đúng cùng lần giao khi một yêu cầu được giao lại không? |

Đây là hai phương án của cùng bài Fit-Gap, không đại diện sản phẩm thực tế. Không cộng dữ liệu này vào tám lượt K0.

### Yêu cầu chung và hành động riêng

Yêu cầu nghiệp vụ chung có thể là:

> Với mỗi lần giao việc trong phạm vi, dữ liệu phải cho phép liên kết đúng mốc giao với mốc bắt đầu nếu có và xác định còn mở tại mốc chốt; không ghép mốc của lần giao khác hoặc tạo mốc bắt đầu giả.

Yêu cầu này không nên bị viết thành “CRM-A phải thêm cột X” khi tên cột và cách triển khai chưa được quyết định.

Hành động riêng có thể khác:

- Với CRM-A, xác minh nguồn mốc bắt đầu/trạng thái mở, khả năng cấu hình hoặc tích hợp, rồi chạy ca chung.
- Với CRM-B, dùng ca một yêu cầu được giao lại để kiểm tra khóa tương quan và lịch sử, không chỉ xem một dòng xuất đẹp.

Tiêu chí chấp nhận chung là cùng bộ dữ liệu: một lần đã bắt đầu, một lần còn mở và một yêu cầu có nhiều lần giao. Kết quả phải đúng từng lần, cùng định nghĩa chờ.

“Có thể cấu hình” hoặc “có thể phát triển” mới là lựa chọn hành động, chưa chứng minh yêu cầu đã đáp ứng. Nếu cấu hình đã minh chứng đúng, không coi việc cần cấu hình tự nó là gap năng lực. Cần giữ riêng bằng chứng đáp ứng, đáp ứng một phần và chưa chứng minh.

## 12. Bài thực hành

### Đề bài

Dùng G1–G3, R1–R5 và dữ liệu K0 trong bài. Giữ nguyên quy tắc tiền, chứng từ và cấp. Thực hiện:

1. Viết một phát biểu gap hoàn chỉnh cho G1 và G3, có phạm vi, căn cứ và điều chưa biết.
2. Tách câu “làm dashboard và đào tạo người dùng” thành yêu cầu hành vi, hành động chuyển đổi và tiêu chí hoàn tất.
3. Viết hai ca cho đúng 20 triệu đủ chứng từ và 25 triệu thiếu chứng từ. Bằng chứng nào giúp bắt lỗi thứ tự chứ không chỉ trạng thái cuối?
4. Nêu vì sao R1 cần được giữ dù ví dụ hiện trạng đã chặn đúng tiền sai.
5. Bổ sung ít nhất hai hành động dữ liệu/vận hành ngoài cấu hình để thay đổi có thể sử dụng.
6. Lập một chuỗi truy vết từ G2 tới yêu cầu, ca và công việc chuyển đổi.
7. Tính tỷ lệ sai cấp, tỷ lệ chọn cấp sớm trong nhóm thiếu và chờ trung bình K0; báo lượt còn mở.
8. Chỉ ra sai sót trong việc chuyển lượt còn mở 60 phút thành hoàn tất để báo cáo mới chỉ có dữ liệu “sạch”.
9. Với hai CRM, viết yêu cầu chung và hành động minh chứng riêng; không tự chọn tên trường hoặc tính năng chưa được chứng minh.
10. Nêu điều gì còn thiếu để chốt quyền phân công lại, danh mục chứng từ và cách xử lý tiền không hợp lệ.

### Gợi ý tự đối chiếu

**Gap và yêu cầu.** G1 nêu một trên năm lượt đủ điều kiện sai cấp ở mốc 20 triệu, so với quy tắc từ 20 triệu tới giám đốc; chưa kết luận toàn bộ nguyên nhân hoặc mức đại diện. G3 nêu báo cáo bỏ một lượt còn mở có tuổi chờ 60 phút dù yêu cầu đo cần phân biệt trạng thái. Yêu cầu hành vi là hiển thị/tính đúng nhóm đã bắt đầu và còn mở; dashboard là lựa chọn triển khai; đào tạo là hành động để người sử dụng thực hiện và diễn giải đúng.

**Ca chấp nhận.** Đúng 20 triệu, đủ chứng từ phải chọn giám đốc sau các kiểm tra điều kiện. 25 triệu thiếu phải trả trước chọn cấp. Cần dấu vết hoặc bằng chứng thứ tự đáng tin cậy, không chỉ trạng thái cuối. R1 bảo vệ điều kiện tiền trước mọi bước thay đổi, không được vô tình bỏ vì tập trung sửa R2/R3.

**Chuyển đổi và truy vết.** Có thể chuẩn bị danh sách việc đang mở, đối soát lịch sử, ánh xạ định danh, cập nhật hướng dẫn và thực hành. Chuỗi G2 → R1/R2/R4 → A1/A2 → T1–T5/T7/T8 cho thấy cả điều kiện chung và kiểm chứng. Những phần không bị ảnh hưởng không cần xây lại chỉ để đủ danh sách.

**Chỉ số.** Sai cấp lần đầu 1/5 = 20%; chọn cấp sớm trong nhóm thiếu 1/2 = 50%, không cộng hai tỷ lệ. Chờ hoàn tất (8+12+20+40)/4 = 20 phút. Một lượt còn mở có tuổi chờ 60 phút tại mốc chốt, báo riêng; không điền 0 hoặc coi 60 là thời gian hoàn tất. Chưa có SLA để kết luận vi phạm thời hạn, cũng chưa có mốc đúng cấp bắt đầu sau mọi lần sửa để đo chỉ số đó.

**Lịch sử.** Tự đóng lượt đang chờ tạo sự kiện không có thật, làm sai mẫu số, thời gian và trách nhiệm tiếp tục. Ghi đè cấp sai cũ cũng làm mất bằng chứng lần đầu. Chuyển đổi cần đối soát và quyết định hợp lệ cho công việc còn mở, không làm báo cáo đẹp bằng cách xóa trạng thái khó.

**Hai CRM.** Yêu cầu chung là dữ liệu nối đúng cùng lần giao, mốc bắt đầu nếu có và trạng thái mở. CRM-A cần chứng minh nguồn/cách bù dữ liệu thiếu; CRM-B cần chứng minh khóa và lịch sử khi giao lại. Cùng bộ ca giúp so kết quả, không đồng nhất lời hứa tính năng với bằng chứng đáp ứng.

**Khoảng trống cần xác nhận.** Quyền phân công lại, danh mục chứng từ, người dùng/phạm vi và hành vi cụ thể cho tiền sai chưa được cung cấp. Cần người có trách nhiệm trong thực tế xác nhận nội dung liên quan; không tự tạo quyền duyệt thay, trạng thái từ chối vĩnh viễn hoặc hạn xử lý.

## 13. Khi nào có thể coi gap đã được bù trong phạm vi?

Không chỉ nhìn số tác vụ đã đóng. Cần có bằng chứng rằng:

- Yêu cầu bắt nguồn từ gap/ràng buộc đã được đáp ứng trong phạm vi.
- Các ca liên quan tới lỗi ban đầu và đường bị ảnh hưởng có kết quả đúng.
- Dữ liệu, lịch sử và việc còn mở được chuyển tiếp/giữ đúng theo phương án đã xác nhận.
- Người thực hiện và trách nhiệm vận hành sẵn sàng ở phần liên quan.
- Chỉ số sau thay đổi được tính cùng định nghĩa, có trường hợp mở và giới hạn dữ liệu.
- Vấn đề ngoài phạm vi hoặc chưa đủ bằng chứng được ghi rõ, không bị mặc định đạt.

Nếu tỷ lệ sai giảm về 0 trong một tập nhỏ, cần báo số đếm và phạm vi thay vì hứa không bao giờ sai. Nếu chờ trung bình giảm nhưng lượt mở lớn tuổi hơn, phải xem cả hai. Nếu đã cấu hình đúng nhưng chưa xử lý quyền hoặc danh mục cần thiết, không tự mở rộng kết luận thành sẵn sàng toàn bộ.

Chuyển gap thành yêu cầu và hành động là làm rõ một chuỗi kết quả có thể kiểm chứng. Khi mỗi hành vi, ca và công việc chuyển đổi đều truy được về căn cứ, BA có thể giúp nhóm thực hiện thay đổi đúng vấn đề và đánh giá được phần chênh lệch thực sự đã được bù.