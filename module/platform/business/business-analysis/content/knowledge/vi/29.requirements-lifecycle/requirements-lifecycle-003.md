# Truy vết từ mục tiêu đến yêu cầu, thiết kế và kiểm thử

## 1. Từ một ca kiểm tra, có thể quay lại lý do cần làm không?

Một ca kiểm tra xác nhận phiếu 20.000.000 đồng được giao giám đốc. Nhóm cần biết vì sao ca này tồn tại, yêu cầu nào quy định kết quả, thiết kế nào thực hiện và bằng chứng thuộc phiên bản nào. Khi quy tắc hoặc thiết kế thay đổi, nhóm cũng cần biết những ca nào phải xem lại và dữ liệu vận hành nào có thể bị ảnh hưởng.

Truy vết là giữ các quan hệ có ý nghĩa giữa mục tiêu, nhu cầu, quy tắc, yêu cầu, thiết kế, phần thực hiện và kiểm chứng. Nó giúp đi từ lý do tới cách thực hiện, rồi đi ngược từ một hiện vật hoặc phát hiện về căn cứ nghiệp vụ. Một bảng nhiều đường dẫn chỉ có ích khi người đọc hiểu mỗi liên kết khẳng định điều gì và giới hạn của nó.

BA dùng truy vết để phát hiện khoảng trống, làm rõ phạm vi, phân tích tác động thay đổi và chuẩn bị nghiệm thu. Đội thiết kế, thực hiện, kiểm tra, chủ dữ liệu và chủ quy trình cùng duy trì các quan hệ thuộc trách nhiệm của mình. Không nên để một người phải đoán mọi liên kết sau khi sản phẩm đã làm xong.

Sau bài học, người học có thể:

- Xây chuỗi từ mục tiêu đến yêu cầu, thiết kế, ca kiểm tra và kết quả.
- Phân biệt quan hệ góp phần đạt mục tiêu, thực hiện yêu cầu và kiểm chứng yêu cầu.
- Lập ma trận hai chiều có mã, phiên bản, phạm vi và bằng chứng.
- Nhận ra yêu cầu chưa có thiết kế/ca, thiết kế không rõ căn cứ và ca không rõ mục đích.
- Tính mức bao phủ đúng nghĩa, không nhầm có liên kết với đã đáp ứng.
- Dùng truy vết để điều tra lỗi và đánh giá phạm vi cần kiểm tra lại khi thay đổi.

**Tình huống học tập:** luồng duyệt phiếu chi phí. Các mã mục tiêu, yêu cầu, mô hình, thiết kế, bản sản phẩm và kết quả thử bổ sung đều là giả định minh họa, không phải hồ sơ hoặc phép thử đã thực hiện trên hệ thống thật. Các ca hoàn tiền, CRM, ba nhà cung cấp và API giao hàng là tình huống độc lập, không được cộng vào ma trận này.

## 2. Mỗi lớp hiện vật trả lời một câu hỏi khác nhau

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Mục tiêu | Tổ chức muốn công việc hoặc kết quả thay đổi thế nào? | Phiếu đủ điều kiện đến đúng trách nhiệm, không phân cấp quá sớm |
| Nhu cầu và căn cứ | Vì sao kết quả đó cần thiết, cho ai? | Người gửi và người kiểm tra muốn ít vòng sửa không cần thiết |
| Quy tắc nghiệp vụ | Điều kiện quyết định nào phải giữ? | Kiểm tra số tiền, chứng từ rồi mới ngưỡng duyệt |
| Yêu cầu | Trong phạm vi nào, hành vi hoặc dữ liệu nào phải có? | Phiếu thiếu chứng từ chưa được chọn hoặc tạo cấp |
| Thiết kế | Giải pháp tổ chức hành vi, dữ liệu, vai trò và điểm nối như thế nào? | Luồng kiểm tra trước bước chọn cấp, danh mục vai trò và mô hình sự kiện |
| Phần thực hiện | Cấu hình, mã, dữ liệu và hiện vật nào tạo ra cách làm đó? | Phiên bản luồng, bảng quy tắc và bộ ghi lịch sử |
| Ca kiểm tra | Dùng dữ liệu và thao tác nào để xác minh? | Gửi phiếu đúng ngưỡng nhưng thiếu chứng từ |
| Bằng chứng | Trên bản nào, đã quan sát được điều gì? | Nhật ký và kết quả cho thấy chưa từng tạo cấp trước trả lại |
| Số đo sau thay đổi | Trong sử dụng, mục tiêu và tác động có thay đổi không? | Sai cấp, chờ, tuổi hàng chờ, hoàn tất và dữ liệu thiếu theo tập được chốt |

Một yêu cầu không nhất thiết là một thành phần thiết kế. Một thiết kế có thể hỗ trợ nhiều yêu cầu; một yêu cầu có thể cần nhiều thành phần. Tương tự, một ca có thể kiểm tra nhiều yêu cầu, hoặc một yêu cầu cần nhiều ca để bao phủ các điều kiện.

Không ép quan hệ thành một-một chỉ để mỗi dòng có đúng một mã. Điều cần là biết phần nào của yêu cầu được mỗi thiết kế hoặc ca đáp ứng và phần nào vẫn còn thiếu.

Các hiện vật có thể nằm ở nhiều nơi. Kho yêu cầu, mô hình BPMN, bảng quyết định DMN, công việc kỹ thuật và kết quả kiểm tra không nhất thiết phải được sao chép vào cùng một tài liệu. Cần mã, nguồn có thẩm quyền, phiên bản và quan hệ đủ rõ để người khác tra lại.

## 3. Truy vết xuôi và ngược hỗ trợ những quyết định gì?

### Đi xuôi từ mục tiêu

Có thể hỏi mục tiêu được hỗ trợ bởi yêu cầu nào, những yêu cầu đó có thiết kế nào, đã được thực hiện ở đâu và ca nào kiểm chứng. Nếu một mục tiêu chỉ có câu khẩu hiệu nhưng không có hành vi, chỉ số hoặc công việc liên quan, nhóm chưa có đường đi đủ rõ để thực hiện và đánh giá.

Đi xuôi cũng giúp thấy một phần rất quan trọng chưa có phép thử hoặc dữ liệu. Không nên chờ tới nghiệm thu mới phát hiện báo cáo chờ cần sự kiện bắt đầu mà thiết kế nguồn chưa ghi.

### Đi ngược từ hiện vật hoặc phát hiện

Từ một màn hình, một bảng dữ liệu hoặc một ca thử, có thể hỏi nó phục vụ yêu cầu và mục tiêu nào. Nếu không tìm được căn cứ, cần điều tra: đó có thể là công việc hỗ trợ cần thiết nhưng chưa ghi liên kết, hoặc phần phạm vi không được xác nhận.

Không tự xóa thiết kế không có liên kết. Ví dụ, một cơ chế phân quyền hoặc ghi lịch sử có thể là điều kiện vận hành quan trọng. Khoảng trống truy vết là tín hiệu phải làm rõ căn cứ và thẩm quyền, không tự là bằng chứng công việc vô giá trị.

Từ một ca thất bại, truy ngược giúp xác định yêu cầu bị ảnh hưởng và nguồn quy tắc. Sau đó đi xuôi sang các thiết kế, công việc, ca khác và phạm vi sử dụng liên quan. Cách này hữu ích hơn chỉ sửa tình huống vừa thấy mà không xem điểm chung.

### Không suy quá mức từ một đường nối

Quan hệ “REQ-03 góp phần G1” không chứng minh G1 đã đạt. Quan hệ “D2 dự kiến thực hiện REQ-03” chưa chứng minh D2 đã được xây đúng. Quan hệ “TC-07 kiểm chứng REQ-03” không nói TC-07 đã chạy hoặc đạt.

Phải giữ loại quan hệ, trạng thái và bằng chứng. Một đường nối trên sơ đồ không tự thay quyết định, kết quả thử hoặc số đo vận hành.

## 4. Đặt tên quan hệ để người đọc hiểu điều đang khẳng định

Một bảng liên kết tối thiểu có thể gồm:

| Trường | Nội dung cần giữ |
|---|---|
| Nguồn | Mã, phiên bản, loại hiện vật và phạm vi |
| Loại quan hệ | Góp phần, được ràng buộc bởi, được mô tả bởi, dự kiến thực hiện, kiểm chứng, phụ thuộc… |
| Đích | Mã, phiên bản, loại hiện vật và phần nội dung liên quan |
| Lý do hoặc mức bao phủ | Vì sao có liên kết, kiểm tra phần nào, chưa kiểm tra phần nào |
| Trạng thái | Đề xuất, được xác nhận theo cơ chế, đang cần xem lại hoặc không còn áp dụng |
| Người và mốc | Ai tạo/xác nhận, thời điểm hoặc mốc cập nhật |
| Bằng chứng liên quan | Quyết định, dữ liệu hoặc hiện vật nếu quan hệ đòi hỏi xác minh |

Các loại quan hệ minh họa:

| Từ → tới | Ý nghĩa đúng | Cách hiểu cần tránh |
|---|---|---|
| Yêu cầu → mục tiêu | Hành vi này góp phần tạo kết quả muốn đạt | Cứ yêu cầu đạt thì chắc chắn mục tiêu đạt |
| Yêu cầu → quy tắc | Nội dung chịu ràng buộc bởi quy tắc này | Đội tự đổi quy tắc khi khó thực hiện |
| Thiết kế → yêu cầu | Thiết kế được đề nghị hoặc xác nhận để thực hiện phần yêu cầu | Có bản thiết kế nghĩa là sản phẩm đã đáp ứng |
| Ca → yêu cầu | Ca kiểm chứng một điều kiện trong phạm vi | Một ca bất kỳ bao phủ toàn bộ yêu cầu |
| Kết quả thử → ca và bản sản phẩm | Đã quan sát kết quả trong lần chạy xác định | Kết quả dùng cho mọi phiên bản hoặc môi trường |
| Thay đổi → hiện vật bị ảnh hưởng | Có quan hệ cần xem lại theo thay đổi | Mọi hiện vật có liên kết đều chắc chắn phải sửa cùng mức |

Khi chưa xác nhận mức bao phủ, ghi quan hệ ứng viên và việc cần làm rõ. Không tự gắn một nhãn “được thực hiện đầy đủ” cho thiết kế chỉ vì người tạo liên kết muốn đóng công việc.

Liên kết thường cần nhiều-nhiều. Cùng một ca thiếu chứng từ có thể đọc kết quả trả lại và dấu vết phân cấp. Nhưng ca đó không tự kiểm tra mọi quyền ghi quyết định, toàn bộ lịch sử hoặc hiệu quả hàng chờ.

## 5. Giữ phiên bản và phạm vi của chuỗi

Một chuỗi có thể đúng ở bản thử nhưng không còn đủ khi mở rộng kênh hoặc đổi nguồn dữ liệu. Vì vậy, các mã không nên luôn trỏ ngầm tới “mới nhất” mà không biết nội dung đã dùng.

Một bản ghi kết quả nên chỉ rõ:

- Phiên bản yêu cầu và quy tắc đang áp dụng cho lần kiểm tra.
- Phiên bản thiết kế/cấu hình hoặc phần thực hiện có liên quan.
- Bản sản phẩm, môi trường, kênh, vai trò và dữ liệu.
- Phiên bản ca, kỳ vọng, quan sát, bằng chứng và giới hạn.
- Trạng thái được kiểm tra lại hoặc cần xem lại khi phạm vi đổi.

Ví dụ, TC-05 v1 chạy trên P1 và thất bại; sau sửa P2 chạy lại, có kết quả mới. Không ghi đè lần P1 để lịch sử chỉ còn xanh. Nếu nội dung REQ-02 vẫn đúng, không cần tạo quy tắc mới để giải thích sản phẩm P1 làm sai; ghi lỗi và liên kết sửa.

Một bộ tham chiếu cho một đợt nên liệt kê đúng phiên bản, phạm vi và quyết định chọn. Bản xuất các mã yêu cầu không có phiên bản chưa đủ để biết ca đã chạy theo nội dung nào. Đường cơ sở yêu cầu như vậy khác đường cơ sở số đo vận hành trước thay đổi; hai loại đều có thể cần nhưng phục vụ câu hỏi khác.

Nếu bản mới được chấp thuận cho tương lai, bản cũ vẫn áp dụng ở hiện tại cho tới điều kiện chuyển tiếp, cần thể hiện cả hai. Không chỉ lọc trạng thái chấp thuận rồi tự hiểu mọi nơi đã sử dụng bản mới.

## 6. Mục tiêu và quy tắc của ca duyệt

Mục tiêu giả lập của bài:

| Mã | Kết quả hướng tới | Cách kiểm chứng giá trị còn cần |
|---|---|---|
| G1 | Phiếu đi tới đúng trách nhiệm sau khi đủ điều kiện, không phân công quá sớm | Ca quy tắc, quyền, dữ liệu giao đầu cùng kết quả vận hành trong phạm vi |
| G2 | Người phụ trách quan sát được chờ và sai cấp đáng tin để tìm vấn đề xử lý | Đối chiếu nguồn/chỉ số, cách sử dụng báo cáo và số đo theo tập phiếu được chốt |

Đây là mục tiêu học tập, chưa có số nền hoặc mức cải thiện được một tổ chức phê duyệt. Không tự đặt phần trăm giảm hoặc SLA để ma trận trông định lượng.

Quy tắc nghiệp vụ từ tình huống:

1. **BR-01:** kiểm tra số tiền là số nguyên dương trước; không chấp nhận 0, số âm hoặc phần thập phân, không làm tròn để hợp lệ hóa.
2. **BR-02:** khi số tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn hoặc tạo cấp duyệt.
3. **BR-03:** khi hợp lệ và đủ chứng từ, dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. **BR-04:** đo thời gian chờ và tỷ lệ sai cấp theo định nghĩa ở mục 12.

Các mã BR là quy ước minh họa, không phải số hiệu chính sách thật. Chọn cấp hoặc giao vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Giao, bắt đầu và hoàn tất là những sự kiện khác nhau.

Bài bổ sung giả định một yêu cầu về quyền ghi quyết định duyệt: chỉ vai trò được giao thẩm quyền mới thực hiện. Đây là giả định cần xác nhận nếu áp dụng thật; không tự gán mọi người có quyền xem hoặc theo dõi được duyệt thay.

## 7. Phân rã thành yêu cầu đủ để truy vết

Các mã v1 dưới chỉ nội dung mẫu đang được đối chiếu, không phải lời xác nhận đã có người thật phê duyệt.

| Mã | Yêu cầu | Mục tiêu/quy tắc | Điều kiện kiểm chứng chính |
|---|---|---|---|
| R01 v1 | Từ chối số tiền không phải nguyên dương trước chọn cấp | G1, BR-01 | Chặn 0, âm, thập phân; không làm tròn hoặc tạo cấp |
| R02 v1 | Số tiền hợp lệ nhưng thiếu chứng từ phải trả lại trước chọn/tạo cấp | G1, BR-02 | Có dấu vết đúng thứ tự, không chỉ cấp hiện tại trống |
| R03 v1 | Phiếu đủ điều kiện được chọn đúng cấp tại ngưỡng | G1, BR-03 | Sát dưới, đúng và trên 20 triệu đều được xử lý đúng |
| R04 v1 | Chỉ vai trò có thẩm quyền được ghi quyết định trong phạm vi | G1, giả định quyền bổ sung | Thử người được phép và không được phép; giữ người thực hiện và kết quả |
| R05 v1 | Có dữ liệu và phép đối chiếu chờ, chưa bắt đầu và thiếu mốc đúng nghĩa | G2, BR-04 | Giao đầu → bắt đầu thực tế; báo người còn chờ với tuổi, không gán thiếu bằng 0 |
| R06 v1 | Giữ cấp đầu/lịch sử, tính sai cấp đúng tập đủ điều kiện | G1, G2, BR-04 | Sửa đúng không xóa lỗi đầu; đầu vào chưa đủ báo riêng; mẫu số 0 chưa xác định |

R05 và R06 cùng hỗ trợ G2 nhưng kiểm chứng hai nội dung khác nhau. Một biểu đồ chờ đúng không làm phép tính sai cấp tự đúng. R06 vừa hỗ trợ kiểm tra G1 vừa tạo dữ liệu cho G2; không vì có hai liên kết mà đếm lợi ích hai lần.

Một yêu cầu có thể được phân rã sâu hơn khi cần, nhưng tránh chia quá vụn để tăng số dòng đạt. Nếu một phần bắt buộc thiếu, tổng phần trăm không bù được. Cũng không gộp mọi thứ thành “hỗ trợ duyệt đúng” rồi không biết ca nào bao phủ phần nào.

Phạm vi phải xác định kênh, loại phiếu, vai trò và nguồn liên quan. Trong ví dụ, nhóm đối chiếu một kênh web ở môi trường thử giả lập. Kênh nhập tệp, API hoặc đơn vị mới chưa được mặc nhiên chứng minh từ cùng ma trận.

## 8. Liên kết tới thiết kế nghiệp vụ và kỹ thuật

Thiết kế không chỉ là màn hình. Bài đề xuất các thành phần mẫu, chưa phải hiện vật đã tồn tại trên một hệ thống thật:

| Mã thiết kế | Nội dung được đề xuất | Yêu cầu dự kiến thực hiện | Phần cần kiểm tra ở điểm ghép |
|---|---|---|---|
| D1 | Luồng số tiền → chứng từ → phân cấp, với đường trả lại | R01, R02, R03 | Chỉ phiếu đã qua điều kiện mới tới bảng ngưỡng; không tạo cấp rồi xóa |
| D2 | Bảng quyết định ngưỡng và danh mục cấp/người nhận | R03, hỗ trợ R04 | Chính 20 triệu thuộc giám đốc; vai trò nhận không tự thành quyền ghi quyết định |
| D3 | Quyền thao tác và chuyển trạng thái quyết định | R04, hỗ trợ R05 | Người đúng quyền, đúng phiếu; sự kiện bắt đầu khác quyết định/hoàn tất |
| D4 | Hợp đồng dữ liệu sự kiện và lịch sử | R05, R06; hỗ trợ kiểm tra R01–03 | Mã phiếu, loại sự kiện, giao đầu, sửa cấp, bắt đầu, trạng thái thiếu và nguồn |
| D5 | Phép đối chiếu và cách trình bày chỉ số | R05, R06 | Đúng tập/mốc, không lấy cấp hiện tại thay cấp đầu hoặc hoàn tất thay bắt đầu |

D1 có thể được mô tả bằng BPMN cùng các vai trò và nhánh. D2 có thể được diễn đạt bằng bảng quyết định phù hợp với việc mô hình hóa DMN. Bài không đưa một tệp mô hình thực thi hoặc khẳng định đã kiểm tra một công cụ; các hiện vật cần có phiên bản và được xem theo phạm vi.

D4 có quan hệ hỗ trợ R02 vì dấu vết giúp kiểm tra thứ tự. Tuy nhiên, có nhật ký không thay hành vi đúng của D1. Nếu luồng tạo cấp sai rồi ghi rất đầy đủ, bằng chứng sẽ xác nhận lỗi, không làm yêu cầu đạt.

D3 hỗ trợ R05 khi hoạt động xử lý tạo sự kiện bắt đầu. Cần chốt hành vi thực tế nào đại diện bắt đầu; không tự lấy mọi lần mở màn hình. D5 không tạo ra sự kiện nguồn mà D4 chưa ghi nhận. Truy vết giúp thấy phụ thuộc đó trước khi chỉ xây báo cáo.

Các task cấu hình, mã, trường, truy vấn hoặc giao diện có thể nằm dưới D1–D5 và liên kết tới công việc thực hiện. Không cần biến mỗi tầng thành một yêu cầu người dùng mới, cũng không bỏ công việc kỹ thuật vì người dùng không gọi tên nó.

## 9. Lập bộ ca kiểm tra theo điều kiện của yêu cầu

Một bộ ca cần đủ để biết những điều kiện nào đã được kiểm chứng, không chỉ có một mã ca sau mỗi yêu cầu. Bảng sau là thiết kế bộ thử giả lập:

| Mã ca | Đầu vào hoặc hành vi cần kiểm tra | Kết quả kỳ vọng | Yêu cầu chính |
|---|---|---|---|
| TC-01 | Số tiền 0, đồng thời thiếu chứng từ | Dừng ở số tiền, không chọn cấp | R01 |
| TC-02 | Số tiền -100.000, đủ chứng từ | Từ chối số tiền, không chọn cấp | R01 |
| TC-03 | Số tiền 12.000.000,5, đủ chứng từ | Từ chối số không nguyên, không làm tròn, không chọn cấp | R01 |
| TC-04 | Số tiền 12.000.000, thiếu chứng từ | Trả lại trước chọn/tạo cấp | R02 |
| TC-05 | Số tiền 20.000.000, thiếu chứng từ | Trả lại trước chọn/tạo cấp, chưa tạo giám đốc | R02 |
| TC-06 | Số tiền 19.999.999, đủ chứng từ | Chọn trưởng bộ phận | R03 |
| TC-07 | Số tiền 20.000.000, đủ chứng từ | Chọn giám đốc | R03 |
| TC-08 | Số tiền 20.000.001, đủ chứng từ | Chọn giám đốc | R03 |
| TC-09 | Người có quyền ghi quyết định đúng phạm vi | Ghi được theo quyền và giữ dấu vết | R04 |
| TC-10 | Người không có quyền cố ghi quyết định | Không ghi được; không tạo quyết định trái quyền | R04 |
| TC-11 | Phiếu đủ điều kiện đã bắt đầu, đủ mốc, có sửa cấp | Chờ tính từ giao đầu, không từ lúc sửa hoặc hoàn tất | R05 |
| TC-12 | Phiếu đủ điều kiện chưa bắt đầu tại mốc chốt | Báo số lượng và tuổi hàng chờ riêng, không chờ bằng 0 | R05 |
| TC-13 | Phiếu xác nhận đã bắt đầu nhưng thiếu mốc | Báo thiếu dữ liệu, không coi là chưa bắt đầu | R05 |
| TC-14 | Có sai cấp lần đầu rồi sửa, và có phiếu thiếu chứng từ bị giao | Giữ lỗi đầu trên đúng mẫu số; đầu vào chưa đủ báo riêng | R06 |
| TC-15 | Không có phiếu đủ điều kiện đã được giao | Tỷ lệ sai cấp chưa xác định vì mẫu số 0 | R06 |

Các dữ liệu vai trò TC-09/10 và tập cho TC-11–15 phải được chuẩn bị theo quyền, định nghĩa và phạm vi đã xác nhận. Bảng là tiêu chí thiết kế thử, chưa có nghĩa mọi dữ liệu hoặc tài khoản thật đã được cung cấp.

Một số ca có thể hỗ trợ yêu cầu khác. TC-14 cần đọc dữ liệu giao và điều kiện đầu vào, nhưng không thay TC-05 kiểm tra hành vi trả lại trước tạo cấp. Đọc được lỗi trong dữ liệu khác với chứng minh luồng không tạo lỗi đó.

Nếu phạm vi có gửi lại sau bổ sung, cần ca riêng cho dữ liệu thay đổi và chính sách phiên bản. Nếu có kênh khác, cần kiểm tra sự áp dụng của cùng quy tắc trên kênh đó. Bộ 15 ca minh họa không được gọi là bao phủ toàn bộ mọi yêu cầu sản phẩm chỉ vì mỗi dòng R có một liên kết.

TC-09/10 cần quyền được xác nhận, không chỉ một tài khoản tên “giám đốc”. TC-04/05 cần thứ tự sự kiện, không chỉ ảnh cuối. TC-11 cần mốc bắt đầu thực tế, không tự dùng hoàn tất cho đủ công thức.

## 10. Ma trận truy vết tổng hợp

Có thể tạo một bảng nhìn từ yêu cầu như sau. Mã v1 được hiểu theo phiên bản yêu cầu mẫu ở mục 7; bản thiết kế và ca thực tế cũng cần phiên bản khi dùng để chấp nhận.

| Mục tiêu | Yêu cầu | Thiết kế liên quan | Ca chính | Điều kiện bằng chứng quan trọng |
|---|---|---|---|---|
| G1 | R01 v1 | D1, D4 hỗ trợ dấu vết | TC-01–03 | Đúng đầu vào và không tạo cấp sau số tiền sai |
| G1 | R02 v1 | D1, D4 hỗ trợ dấu vết | TC-04–05 | Trình tự trả lại trước tạo cấp, không phải tạo rồi xóa |
| G1 | R03 v1 | D1, D2, D4 | TC-06–08 | Phiếu đủ điều kiện và đúng chính ngưỡng 20 triệu |
| G1 | R04 v1 | D2 hỗ trợ vai trò, D3 | TC-09–10 | Người được phép và không được phép ở đúng phạm vi |
| G2 | R05 v1 | D3, D4, D5 | TC-11–13 | Nguồn sự kiện, phép tính và phân biệt các trạng thái |
| G1, G2 | R06 v1 | D4, D5 | TC-14–15 | Cấp đầu, lịch sử, mẫu số và lỗi đầu vào riêng |

Bảng này cho biết các đường kiểm chứng đã được thiết kế. Nó chưa có cột kết quả vì chưa gắn một lần chạy. Muốn báo trạng thái cần thêm bản sản phẩm, môi trường, ca đã chạy, kết quả và bằng chứng. Không tô toàn bộ xanh chỉ vì mọi ô mã đều có nội dung.

Từ D4 nhìn ngược, có thể thấy R05/R06 là người dùng dữ liệu chính và R01–R03 cần dấu vết liên quan. Nếu đổi cách ghi sự kiện, phải xem các đường đó. Từ TC-05 nhìn ngược, có thể tìm BR-02, R02, D1/D4 và G1. Nếu TC-05 thất bại, chưa có lý do đổi mục tiêu G1; cần điều tra cách thực hiện yêu cầu trước.

Một ma trận lớn có thể có nhiều hàng và bộ lọc, nhưng mỗi quan hệ phải có ý nghĩa. Nếu một ô chứa hàng chục mã mà không biết phần bao phủ, có thể cần tách theo điều kiện hoặc dùng bảng quan hệ riêng. Mục tiêu là trả lời câu hỏi, không phải tối đa hóa số đường nối.

Không cần lặp nguyên nội dung quy tắc trong mọi dòng nếu có nguồn được quản lý và dẫn đúng phiên bản. Nhưng tên hoặc mã chỉ có ích khi người đọc thực sự mở được hiện vật và hiểu quan hệ. Cần cơ chế kiểm tra liên kết hỏng hoặc bị ghi đè.

## 11. Đọc kết quả kiểm thử mà không nhầm các loại bao phủ

Xét một **bộ kết quả mô phỏng trên bản P1 ở môi trường thử, kênh web**, dùng đúng bộ 15 ca đã lập. Bài đặt ra dữ liệu này để luyện đọc ma trận; không có tool hoặc hệ thống thật đã chạy các ca.

| Nhóm ca | Trạng thái giả lập | Ghi chú |
|---|---|---|
| TC-01–03 | Đạt cả ba | Có đầu vào và dấu vết phù hợp trong phạm vi thử |
| TC-04 | Đạt | Trả lại trước tạo cấp trong ca này |
| TC-05 | Không đạt | Tạo giám đốc rồi trả lại/xóa cấp khi thiếu chứng từ |
| TC-06–08 | Đạt cả ba | Phiếu đủ điều kiện được chọn đúng cấp trong bộ giá trị |
| TC-09–10 | Chưa chạy | Chưa có kết quả kiểm tra quyền đầy đủ |
| TC-11–12 | Đạt cả hai | Phép tính mẫu và báo nhóm chưa bắt đầu đúng phạm vi đã kiểm tra |
| TC-13 | Chưa chạy | Chưa kiểm tra đầy đủ trường hợp đã bắt đầu nhưng thiếu mốc |
| TC-14–15 | Đạt cả hai | Giữ lỗi đầu, tách đầu vào chưa đủ, mẫu số 0 chưa xác định |

Các hiện vật kết quả cần được giữ riêng theo từng ca hoặc một bộ chạy có thể đọc lại. Một tên EV-P1 chung không đủ nếu không biết ca nào đã chạy và chi tiết quan sát.

### 11.1. Các tỷ lệ khác nhau trả lời các câu hỏi khác nhau

| Chỉ số trong bộ mô phỏng | Cách tính | Ý nghĩa đúng |
|---|---|---|
| Yêu cầu có liên kết ca đã thiết kế | 6/6 = 100% | Mỗi yêu cầu có ít nhất một ca dự kiến; không chứng minh đủ mọi điều kiện |
| Yêu cầu có ít nhất một ca đã chạy | 5/6 ≈ 83,33% | R04 chưa có ca nào chạy; các yêu cầu khác mới có mức chạy khác nhau |
| Yêu cầu đã chạy hết bộ ca chính đã lập | 4/6 ≈ 66,67% | R01, R02, R03, R06; trong đó R02 vẫn thất bại |
| Yêu cầu có toàn bộ bộ ca chính đã lập đạt | 3/6 = 50% | R01, R03, R06 đạt bộ ca; chưa tự bao phủ mọi phạm vi ngoài bộ này |
| Ca đã chạy trong bộ | 12/15 = 80% | Có ba ca chưa chạy: TC-09, TC-10, TC-13 |
| Ca đạt trên số ca đã chạy | 11/12 ≈ 91,67% | Có một ca thất bại; tỷ lệ cao không làm nó được chấp nhận |

Giữ đúng mẫu số. Không dùng 11/12 để nói toàn bộ yêu cầu đạt 91,67%, hoặc dùng 6/6 để nói sản phẩm đã đáp ứng 100%. Đó là các loại bao phủ khác nhau.

R02 có toàn bộ ca đã chạy nhưng không đáp ứng vì TC-05 thất bại. R05 có một phần bằng chứng đạt, chưa chạy TC-13 nên chưa đủ cho toàn bộ bộ ca đã lập. R04 chưa có bằng chứng chạy. Không gộp các trạng thái này thành một nhãn “đang kiểm tra” rồi bỏ mất điều cần xử lý.

### 11.2. Điều kiện bắt buộc không được bù bằng tổng điểm

TC-05 vi phạm thứ tự chứng từ trước chọn cấp. Không chấp nhận nó vì các ca còn lại đạt hoặc vì tiến độ cần giữ. Đúng một ngưỡng khi đủ chứng từ không bù việc tạo cấp ở trường hợp thiếu.

Kết quả trên chưa đủ để xác nhận toàn luồng sẵn sàng dùng thật. Cần xử lý lỗi, hoàn thành phần kiểm chứng còn thiếu và các điều kiện chất lượng/vận hành liên quan theo phạm vi. Ngay cả khi 15/15 ca đạt, vẫn phải ghi giới hạn và không suy rằng G1/G2 đã được chứng minh trong mọi điều kiện.

Mục tiêu vận hành cần dữ liệu sau thay đổi, nhóm người dùng và điều kiện phù hợp. Việc đáp ứng yêu cầu là một mắt xích quan trọng, chưa là chứng minh mọi lợi ích đã hiện thực hóa.

## 12. Bộ dữ liệu đối chiếu riêng cho R05 và R06

### 12.1. Công thức được liên kết từ yêu cầu

**Chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao hàng duyệt lần đầu.**

Sửa cấp không đặt lại mốc giao đầu. Nếu đo từng chặng, định nghĩa một chỉ số riêng. Không dùng hoàn tất thay bắt đầu. Phiếu chưa bắt đầu cần số lượng và tuổi hàng chờ tại mốc chốt; phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán cả hai bằng 0.

Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng nếu đánh giá toàn trình. Chờ của hồ sơ không tự là giờ nhân sự để nhân với đơn giá lao động.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Giao phiếu chưa hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không thuộc mẫu số này. Mẫu số 0 thì tỷ lệ chưa xác định, không báo 0%.

### 12.2. Nhật ký minh họa

Bộ **TRACE-DATA** sau là dữ liệu giả lập để thiết kế và đối chiếu kỳ vọng, **độc lập với kết quả mô phỏng P1 ở mục 11**. Không dùng việc bảng này có dòng thiếu mốc để tuyên bố TC-13 đã được chạy. Cohort gồm sáu mã phiếu duy nhất gửi trong [08:00, 09:00), chốt lúc 10:00 cùng ngày, dùng phút lịch. Mọi mốc bảng cùng ngày; dấu “—” được giải thích theo trạng thái.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái tại mốc chốt |
|---|---:|---|---|---|---|---|
| Q01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| Q02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc 09:15 rồi bắt đầu |
| Q03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| Q04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| Q05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| Q06 | 0 | Thiếu | — | — | — | Dừng sửa số tiền, chưa chọn cấp |

Kỳ vọng đối chiếu:

- Q01–Q04 là bốn phiếu đủ điều kiện đã giao. Q02 sai cấp lần đầu, nên **1/4 = 25%**.
- Q01 chờ 10 phút, Q02 chờ 25 phút tính từ 09:05. Trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- Q03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ **50 phút**.
- Q04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc; báo riêng, không gán 0 hoặc xếp chưa bắt đầu.
- Q05 là một lỗi giao phiếu thiếu chứng từ, không thuộc mẫu số sai cấp hoặc nhóm chờ đủ điều kiện. Q06 chưa hợp lệ và chưa được giao.

D4 phải giữ dữ kiện cần thiết; D5 phải dùng đúng nghĩa. Nếu nguồn chỉ có cấp hiện tại, giao gần nhất và hoàn tất, không thể tự thay vào để nhận R05/R06 đạt. Một biểu đồ tính đúng trên mẫu không chứng minh nguồn vận hành thật có sự kiện đầy đủ, quyền đọc đúng hoặc kết quả mục tiêu đã cải thiện.

Bộ này có thể giúp xây ca TC-11–14, nhưng ca TC-15 mẫu số 0 cần một tập riêng không có phiếu đủ điều kiện đã giao. Việc có số 0 ở số tiền Q06 không làm mẫu số toàn bộ bằng 0. Đây là khác biệt giữa một trường dữ liệu và số lượng đối tượng đủ điều kiện trong phép đo.

Nếu cần SQL để đối soát, phải có lược đồ, mã và nguồn thực tế. Bài không cung cấp lược đồ hệ thống thật nên không tuyên bố đã chạy truy vấn. Các mã và tổng số mẫu chỉ hỗ trợ kiểm tra kỳ vọng.

Không dùng nhật ký nhỏ này để chứng minh giảm chờ, giá trị tiền hoặc hiệu quả một bản phát hành. Nó không có thiết kế so trước/sau hay nguồn lực để suy luận tác động. Mục tiêu G2 còn cần người phụ trách dùng thông tin đúng trong công việc và dữ liệu vận hành phù hợp.

## 13. Dùng truy vết để phân tích tác động thay đổi

Khi một hiện vật đổi, không chỉ tìm một chuỗi thẳng. Cần đi ngược tới căn cứ rồi đi xuôi sang các phần dùng chung hoặc phụ thuộc.

### 13.1. Sửa lỗi chọn cấp trước trả lại

Phát hiện TC-05 thất bại dẫn tới R02/BR-02 và G1. Thiết kế D1 thực hiện thứ tự; D4 cung cấp dấu vết. Đội điều tra cách thực hiện và nguồn sự kiện, không tự kết luận cả hai đều sai trước bằng chứng.

Sau đề nghị sửa D1, các ca cần xem lại không chỉ TC-05: TC-04 có cùng điều kiện thiếu chứng từ; TC-01–03 bảo vệ thứ tự số tiền trước; TC-06–08 kiểm tra nhánh đủ điều kiện không bị sửa hỏng. Nếu thay đổi chạm quyền hoặc sự kiện, xem thêm các ca và hiện vật tương ứng theo tác động thực.

Phạm vi kiểm tra lại phải có lý do, không phải chạy mọi ca vô hạn hoặc chỉ chạy đúng một màn hình vừa sửa. Khi có kết quả đạt trên P2, giữ kết quả P1 thất bại và liên kết công việc sửa. Không đổi BR-02 để cho phép tạo rồi xóa chỉ nhằm làm ca cũ đạt.

### 13.2. Đổi nguồn sự kiện bắt đầu

Một đề xuất đổi nguồn mốc bắt đầu ảnh hưởng R05, D3/D4/D5 và TC-11–13. Nó có thể ảnh hưởng phần hiển thị hàng chờ hoặc báo cáo dùng cùng dữ liệu. Cần xác nhận sự kiện mới đại diện hành vi nào, thời điểm hiệu lực, dữ liệu cũ/mới và cách so kết quả.

Nếu hai nguồn không cùng nghĩa, không nối chúng rồi gọi chênh lệch trung bình là cải thiện. Có thể cần đánh dấu giai đoạn chuyển tiếp hoặc đo lại đường cơ sở phù hợp. R06 chỉ cần thay nếu dữ liệu dùng để giữ cấp/mẫu số thực sự bị ảnh hưởng; liên kết dùng chung D4 là tín hiệu xem xét, không tự chứng minh mọi yêu cầu đều phải sửa.

### 13.3. Mở một kênh nhập mới

Kênh nhập tệp hoặc tích hợp có thể dùng lại quy tắc nhưng có đường dữ liệu khác. Cần xem R01–R04 về đầu vào/thứ tự/quyền và R05–R06 về sự kiện/lịch sử. Những bằng chứng kênh web không tự chuyển thành đạt trên kênh mới.

Có thể giữ mã yêu cầu khi nội dung chung không đổi và thêm phạm vi cùng ca tương ứng, hoặc tạo phiên bản/chi tiết mới theo quy ước kho. Điều cần là biết chính xác bản nào áp dụng, phạm vi nào đã được kiểm tra và việc còn thiếu trước dùng.

### 13.4. Có quyết định thay quy tắc

Bài không cung cấp quyền đổi ngưỡng 20 triệu. Trong dự án thật, nếu có một quyết định hợp lệ, cần nội dung, hiệu lực và xử lý hồ sơ đang đi. Truy vết giúp tìm yêu cầu, bảng quyết định, cấu hình, danh mục, quyền, ca biên và hướng dẫn bị ảnh hưởng.

Không tự gán một ngưỡng mới hoặc ngày hiệu lực. Giữ lịch sử lần giao theo quy tắc khi đó; không ghi đè cấp đầu để quá khứ trông đúng theo cấu hình hiện tại. Quyết định đổi nội dung khác với lỗi sản phẩm không làm đúng nội dung đã có.

## 14. Phát hiện khoảng trống và liên kết không còn đúng

Một lần rà soát có thể đi theo các câu hỏi:

| Câu hỏi | Khoảng trống có thể phát hiện | Cách xử lý |
|---|---|---|
| Mỗi mục tiêu có yêu cầu và cách quan sát kết quả chưa? | Có khẩu hiệu nhưng chưa có hành vi hoặc nguồn đo | Làm rõ nhu cầu, kết quả và chủ sở hữu |
| Mỗi yêu cầu có căn cứ và phạm vi chưa? | Nội dung không biết xuất phát từ đâu hoặc áp dụng cho ai | Xác nhận nguồn, thẩm quyền và phạm vi, không tự hợp thức hóa |
| Mỗi yêu cầu có cách thực hiện hoặc quyết định xử lý chưa? | Yêu cầu được nhận nhưng thiếu thiết kế, công việc hoặc phụ thuộc | Giao người làm rõ, ghi trạng thái và tác động |
| Thiết kế nào không có yêu cầu hoặc lý do hỗ trợ? | Có thể là công việc cần nhưng chưa truy vết, hoặc mở rộng không được xác nhận | Điều tra trước giữ/loại, không tự kết luận vô ích |
| Ca thử có kỳ vọng và yêu cầu đúng phiên bản không? | Ca còn chạy theo quy tắc cũ hoặc không rõ cần kiểm chứng gì | Cập nhật theo quyết định, giữ lịch sử và đánh giá kết quả bị ảnh hưởng |
| Bằng chứng có đúng bản sản phẩm, môi trường và dữ liệu không? | Dẫn kết quả bản thử như thể đã đạt nguồn thật hoặc kênh mới | Ghi giới hạn, kiểm tra lại phần cần thiết |
| Quan hệ còn mở được và còn đúng nghĩa không? | Tệp đã bị đổi/xóa, đường dẫn trỏ bản mới, mã không còn khớp | Khôi phục nguồn phù hợp hoặc đánh dấu thiếu, không giả bằng chứng |
| Yêu cầu bắt buộc có ca thất bại hoặc chưa chạy không? | Tổng xanh che một kiểm soát chưa đạt | Báo trực tiếp phần không đáp ứng/chưa chứng minh và việc xử lý |

Một ca “không liên kết” chưa chắc vô ích. Nó có thể là kiểm tra khám phá hoặc chất lượng chung chưa được ghi trong ma trận. Cần làm rõ mục đích và điều kiện chuẩn, thay vì bỏ ca vì không vừa một yêu cầu chức năng.

Tương tự, một mục tiêu không có phần mềm mới có thể được đáp ứng bằng thay quy trình, dữ liệu hoặc trách nhiệm. Truy vết phải cho phép hiện vật và hành động tương ứng, không ép mọi đường đi qua một màn hình hoặc đoạn mã.

Không tối đa hóa số liên kết bằng cách nối mọi yêu cầu với mọi thiết kế và mọi ca. Khi đó thay đổi nhỏ sẽ trả về toàn bộ kho nhưng không giúp biết phần nào cần xem trước. Quan hệ càng cụ thể và có lý do, kết quả phân tích tác động càng dùng được.

Một danh sách liên kết hỏng cần người xử lý và mức ảnh hưởng. Thiếu một đường dẫn hiện vật kiểm tra bắt buộc có thể chặn kết luận; một lỗi hiển thị nhãn trong báo cáo có thể xử lý khác. Bài không đặt một mức khẩn chung cho mọi phát hiện.

## 15. Duy trì truy vết trong công việc hằng ngày

Có thể bắt đầu từ các quan hệ đủ để trả lời quyết định hiện tại, thay vì dựng một hệ thống rất lớn trước khi có dữ liệu. Những yêu cầu kiểm soát, rủi ro cao hoặc có nhiều hệ thống liên quan thường cần độ chi tiết rõ hơn.

Một cách làm:

1. Gán mã và phiên bản cho mục tiêu, quy tắc, yêu cầu, thiết kế và ca liên quan.
2. Thống nhất các loại quan hệ, người duy trì và mức bằng chứng cần có.
3. Khi làm rõ yêu cầu, liên kết ngay nhu cầu/quy tắc và điều kiện nghiệm thu.
4. Khi thiết kế, nêu phần yêu cầu được thực hiện, các giả định và điểm nối cần kiểm tra.
5. Khi lập ca, chỉ rõ điều kiện và phần phạm vi được bao phủ.
6. Khi chạy, gắn kết quả đúng bản và giữ hiện vật; không thay trạng thái từ kế hoạch thành đạt nếu chưa có quan sát.
7. Khi đổi nội dung hoặc sản phẩm, dùng các liên kết để đánh giá tác động và cập nhật.
8. Tại các quyết định chấp nhận, phát hành hoặc mở rộng, xem khoảng trống theo đúng phạm vi.

Vai trò minh họa:

| Vai trò | Phần cần đóng góp |
|---|---|
| Chủ quy trình/người quyết định nghiệp vụ | Mục tiêu, quy tắc, phạm vi và chấp thuận nội dung theo quyền |
| BA | Cách mô tả yêu cầu, loại quan hệ, tính nhất quán và phân tích tác động cùng các bên |
| Người thiết kế/đội thực hiện | Liên kết thiết kế, cách thực hiện, phụ thuộc và phạm vi ảnh hưởng |
| Người kiểm tra | Ca, điều kiện bao phủ, dữ liệu, kết quả và giới hạn bằng chứng |
| Chủ dữ liệu/vận hành | Ý nghĩa nguồn, sự kiện, môi trường, quyền và điều kiện sử dụng thực |
| Người quản lý phạm vi/phát hành theo phân công | Xem tập đủ điều kiện, phần chưa đạt và quyết định tiếp theo đúng quyền |

Không nhất thiết mỗi vai trò là một người riêng. Nhưng việc một người quản trị được công cụ không tự cho họ quyền đổi quy tắc hoặc chấp nhận thất bại nghiệp vụ. Một thao tác bấm trạng thái không thay quyết định có thẩm quyền.

Có thể tạo các khung nhìn: theo mục tiêu, theo yêu cầu, theo ca thất bại, theo bản sản phẩm hoặc theo thay đổi. Mỗi khung nhìn là tổng hợp từ quan hệ có nguồn và mốc, không phải một bản riêng được sửa tự do tới mức mâu thuẫn với kho chính.

Nếu dùng bảng tính, nên có mã và cột quan hệ có thể lọc, nguồn/phiên bản rõ; không chỉ tô màu ô. Nếu dùng công cụ quản lý, cần định nghĩa ý nghĩa của loại liên kết và kiểm tra phần người dùng thực sự nhập. Công cụ không biết một ca có đúng mẫu số hoặc một dấu vết có đủ để chứng minh thứ tự chỉ từ tên mã.

Nhịp rà soát nên gắn với tốc độ thay đổi, mức rủi ro và quyết định sắp tới. Không cần chờ một cuộc họp định kỳ để ghi ca bắt buộc thất bại. Cũng không cần rà toàn bộ kho sau mỗi sửa câu chữ không ảnh hưởng; cần phân tích tác động và giữ quy tắc quản lý phù hợp.

## 16. Bài tập thực hành

Hãy hoàn thành đề trước khi xem phần tự đối chiếu ở mục 17. Mọi dữ liệu là giả lập. Không cần truy cập hệ thống thật hoặc tự tạo bằng chứng kiểm thử chưa có.

### Bài tập 1 — Xây chuỗi có ý nghĩa

Chọn R02, lập chuỗi gồm mục tiêu, quy tắc, yêu cầu, thiết kế, ca và bằng chứng cần có. Ghi tên quan hệ và phạm vi mỗi mắt xích. Từ TC-05, hãy đi ngược tới căn cứ và đi xuôi tới các phần có thể cần xem lại nếu thất bại.

Vì sao một liên kết “góp phần G1” chưa chứng minh mục tiêu đã đạt?

### Bài tập 2 — Phân biệt liên kết và bằng chứng

Phân tích các phát biểu:

1. R05 đã có ba mã ca nên đã đáp ứng.
2. D4 có trường bắt đầu nên nguồn chắc chắn ghi đúng lúc người dùng bắt đầu xử lý.
3. TC-07 đạt nên mọi ca thiếu chứng từ cũng được coi là đạt.
4. Một ca không dẫn tới yêu cầu chức năng phải bị xóa.
5. Một kết quả P1 có thể dùng cho P2 mà không cần xem thay đổi vì cùng tên story.

Với từng phát biểu, nêu điều chưa được suy ra và phần cần xác minh.

### Bài tập 3 — Tính đúng các loại bao phủ

Dùng bộ kết quả P1 ở mục 11. Tính:

- Yêu cầu có ít nhất một ca đã thiết kế.
- Yêu cầu có ít nhất một ca đã chạy.
- Yêu cầu đã chạy hết bộ ca chính đã lập.
- Yêu cầu có toàn bộ bộ ca chính đã lập đạt.
- Số ca đã chạy trên tổng bộ ca và số đạt trên số đã chạy.

Giải thích tình trạng R02, R04 và R05. Có được dùng 11/12 để nói toàn bộ sản phẩm đủ điều kiện vận hành không?

### Bài tập 4 — Mô tả bằng chứng thứ tự

TC-05 dùng phiếu 20.000.000 đồng thiếu chứng từ. Màn hình cuối báo trả lại và trống cấp, nhưng chưa có dấu vết.

Hãy nêu trạng thái bằng chứng, hiện vật còn cần và kết luận khi tìm thấy sự kiện tạo giám đốc trước trả lại. Nếu đội sửa và chỉ gửi thông báo hoàn thành, có được ghi ca đạt hoặc xóa bản thất bại không?

### Bài tập 5 — Phân tích tác động

Xét độc lập ba thay đổi:

1. Sửa D1 để chặn tạo cấp khi thiếu chứng từ.
2. D4 thay nguồn sự kiện bắt đầu xử lý.
3. Mở thêm kênh nhập tệp ngoài kênh web đã thử.

Với mỗi thay đổi, xác định yêu cầu, thiết kế, ca và nguồn cần xem lại; phân biệt phần chắc chắn bị đổi với quan hệ chỉ cần điều tra. Nêu người có thẩm quyền cần xác nhận nội dung hoặc phạm vi. Không tự đổi ngưỡng 20 triệu.

### Bài tập 6 — Đối chiếu TRACE-DATA

Tính sai cấp, chờ trung bình của đúng nhóm, số/tuổi chưa bắt đầu, số thiếu mốc và lỗi đầu vào. Nếu chỉ có cấp hiện tại, giao gần nhất và hoàn tất, có thể tự dùng thay để đánh dấu R05/R06 đạt không?

Phần dữ liệu này có dòng Q04 thiếu mốc. Có được nói TC-13 của P1 đã chạy chỉ vì dữ liệu kỳ vọng đã được viết trong bài không? Giải thích.

### Bài tập 7 — Tìm khoảng trống

Một ma trận có sáu yêu cầu, tất cả đều nối tới D5 “dashboard” và cùng một ca “xem báo cáo”, không ghi phiên bản, môi trường hoặc dữ liệu. Nó được báo là truy vết 100%.

Hãy nêu ít nhất năm vấn đề và cách sửa. Không chỉ thêm nhiều mã để làm đầy ô. Có thể quan hệ đúng tới D5 thay cho D1/D2/D3 đối với mọi yêu cầu không?

### Bài tập 8 — Viết kết luận có giới hạn

Viết đoạn không quá 150 từ cho bộ kết quả P1, nêu số liệu bao phủ quan trọng, ca bắt buộc thất bại, phần chưa kiểm tra và việc cần làm tiếp. Phân biệt đáp ứng yêu cầu, chuẩn chất lượng, phát hành và kết quả mục tiêu; không tuyên bố đã có pilot hoặc lợi ích thật.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

R02 góp phần G1, chịu ràng buộc BR-02; D1 dự kiến thực hiện thứ tự và D4 hỗ trợ dấu vết; TC-04/05 kiểm chứng hai giá trị thiếu chứng từ; kết quả cần có bản sản phẩm, môi trường, đầu vào, trạng thái và trình tự sự kiện.

Từ TC-05 thất bại quay lại R02/BR-02 để xác nhận kỳ vọng, tới D1/D4 và phần thực hiện để điều tra, rồi xem TC-04 cùng ca số tiền/đủ điều kiện và các phần bị thay đổi ảnh hưởng. Không tự kết luận mọi phần dùng D4 đều phải sửa; liên kết giúp tìm ứng viên ảnh hưởng để đánh giá.

Đáp ứng R02 là một điều kiện góp phần mục tiêu. G1 còn cần quyền, danh mục, quy tắc khác và kết quả sử dụng; một đường nối hoặc ca đúng trong mẫu không chứng minh mục tiêu vận hành toàn phạm vi đã đạt.

### Bài tập 2

1. Có ca mới là thiết kế kiểm tra. Cần lần chạy, kết quả và bằng chứng đủ phạm vi.
2. Có trường dữ liệu không chứng minh sự kiện đại diện đúng hành vi hoặc được ghi đầy đủ. Cần xác nhận nghĩa, nguồn và quan sát.
3. TC-07 kiểm tra đủ chứng từ đúng ngưỡng; không kiểm tra trả lại trước tạo cấp. Cần TC-04/05 và dấu vết.
4. Có thể là kiểm tra chất lượng chung hoặc khám phá chưa được ghi căn cứ. Làm rõ mục đích/liên kết trước quyết định, không tự xóa.
5. Cần xem P2 thay gì, phạm vi và bằng chứng nào còn phù hợp. Tên story giống nhau không bảo đảm nội dung hay cách thực hiện giống.

### Bài tập 3

Có liên kết ca thiết kế: 6/6 = 100%. Có ít nhất một ca chạy: 5/6 ≈ 83,33%. Chạy hết bộ ca chính đã lập: R01, R02, R03, R06, tức 4/6 ≈ 66,67%. Toàn bộ bộ ca chính đạt: R01, R03, R06, tức 3/6 = 50%.

Đã chạy 12/15 = 80%; có 11 đạt và một thất bại, nên đạt trên số đã chạy 11/12 ≈ 91,67%. Ba ca chưa chạy là TC-09, TC-10, TC-13.

R02 đã chạy hết nhưng TC-05 thất bại nên không đáp ứng. R04 chưa có ca chạy. R05 có một phần bằng chứng, còn TC-13 chưa chạy. Không dùng 11/12 làm tỷ lệ yêu cầu đạt hoặc điều kiện cho phép vận hành: TC-05 là kiểm soát bắt buộc, phần thiếu và các yêu cầu chất lượng/vận hành vẫn cần xử lý. Các tỷ lệ cũng chỉ cho bộ đã lập, không chứng minh tính đầy đủ của toàn bộ sản phẩm.

### Bài tập 4

Ban đầu chưa đủ bằng chứng về thứ tự. Cần mã phiếu/lần gửi, đầu vào, bản cấu hình/sản phẩm, trạng thái và dấu vết phù hợp để biết có từng tạo cấp không. Nếu đã tạo giám đốc trước trả lại, đã quan sát không đáp ứng R02, dù màn hình cuối trống.

Sau thông báo sửa, bản mới chờ kiểm chứng; giữ kết quả thất bại cũ và công việc liên quan. Chỉ thêm kết quả đạt khi có phép chạy lại và bằng chứng trên bản mới cùng phạm vi rõ. Không đổi quy tắc để hợp thức hóa hành vi tạo rồi xóa.

### Bài tập 5

1. R02, D1/D4 và TC-04/05 là trọng tâm. Xem TC-01–03, TC-06–08 và phần quyền/sự kiện nếu cách sửa chạm chúng; chọn kiểm tra lại theo tác động. Chủ quy trình xác nhận nghĩa quy tắc, đội đánh giá thực hiện/kiểm tra.
2. R05, D3/D4/D5 và TC-11–13 cần xem nguồn, hành vi, mốc, dữ liệu cũ/mới và phép tính. R06 được điều tra nếu dữ liệu lịch sử/mẫu số liên quan cùng đổi, không tự khẳng định chắc bị hỏng. Chủ dữ liệu và chủ quy trình xác nhận ý nghĩa, hiệu lực.
3. Xem phạm vi R01–R06, đường nhập, quyền, trạng thái, lịch sử và dữ liệu. Cần ca cho kênh mới cùng giả định/ngoại lệ được xác nhận. Người có quyền chọn phạm vi và chủ quy tắc cùng đội quyết định công việc; không lấy kết quả web thay cho kết quả tệp.

Các thay đổi phải gắn phiên bản, bằng chứng và quyết định; không tự đưa ngày hiệu lực hoặc ngưỡng mới không có trong đề.

### Bài tập 6

Q01–Q04 là bốn phiếu đủ điều kiện đã giao; Q02 sai cấp lần đầu nên **1/4 = 25%**. Q01 chờ 10 phút, Q02 25 từ 09:05; trung bình hai phiếu có đủ mốc **17,5 phút**. Q03 chưa bắt đầu, tuổi **50 phút**. Q04 là một phiếu đã bắt đầu nhưng thiếu mốc. Q05 là một lỗi giao thiếu chứng từ báo riêng; Q06 chưa hợp lệ và chưa giao.

Cấp hiện tại có thể che lỗi sau sửa, giao gần nhất có thể đặt lại chờ và hoàn tất không thay bắt đầu. Không dùng chúng để tự đánh dấu đạt. Cần nguồn giữ lịch sử và sự kiện đúng nghĩa.

TRACE-DATA chỉ là dữ liệu kỳ vọng độc lập; chưa phải một lần chạy P1. Có dòng Q04 không có nghĩa TC-13 đã được thực hiện hoặc có kết quả. Cần ca, phiên bản, môi trường, quan sát và hiện vật tương ứng. Mẫu cũng chưa chứng minh giá trị vận hành hoặc giờ nhân sự tiết kiệm.

### Bài tập 7

Các vấn đề gồm: loại quan hệ không rõ; tất cả yêu cầu bị gắn vào một thiết kế không thực hiện đủ hành vi; một ca mơ hồ không bao phủ đầu vào/quyền/ngoại lệ; thiếu phiên bản; thiếu phạm vi/môi trường/dữ liệu; không có kết quả hay giới hạn; không biết bằng chứng thật ở đâu; báo 100% dễ gây hiểu nhầm.

Cần quay lại từng yêu cầu và điều kiện, xác định thiết kế đúng vai trò, ca cụ thể cùng phần bao phủ, rồi ghi kết quả theo bản và phạm vi. D5 trình bày số đo không thay D1 kiểm tra/luồng, D2 ngưỡng hoặc D3 quyền. Đừng giải bằng cách nối thêm mọi mã vào mọi dòng; phải giải thích quan hệ và nguồn.

### Bài tập 8

Một đoạn phù hợp:

> Trong kết quả giả lập P1, sáu yêu cầu đều có ca thiết kế nhưng chỉ ba có toàn bộ bộ ca chính đã lập đạt; 12/15 ca đã chạy, TC-05 thất bại. Cần sửa thứ tự chứng từ trước tạo cấp, hoàn thành kiểm tra quyền TC-09/10 và dữ liệu thiếu TC-13, cùng kiểm tra lại phần bị ảnh hưởng. Chưa đủ căn cứ xác nhận toàn luồng sẵn sàng dùng thật. Bằng chứng đạt yêu cầu còn cần chuẩn chất lượng và quyết định phát hành theo phạm vi; mục tiêu vận hành phải được đo riêng, chưa có lợi ích thật được xác nhận.

## 18. Mẫu hồ sơ truy vết đủ dùng

Có thể bắt đầu với bốn nhóm liên kết:

| Nhóm | Nội dung tối thiểu |
|---|---|
| Mục tiêu và căn cứ | Mã, kết quả, người hưởng, quy tắc, phạm vi và cách quan sát giá trị |
| Yêu cầu và thiết kế | Mã/phiên bản, nội dung, tiêu chí, quan hệ thực hiện, giả định và phụ thuộc |
| Kiểm tra và bằng chứng | Ca/phiên bản, điều kiện, dữ liệu, bản sản phẩm, môi trường, quan sát, hiện vật và giới hạn |
| Thay đổi và quyết định | Nguồn thay đổi, phần cần xem lại, tác động, người có quyền, kết quả kiểm tra lại và lịch sử |

Một bản ma trận là cách nhìn tổng hợp, không cần chứa mọi chi tiết trên cùng trang. Nó phải dẫn được tới hiện vật có nguồn và giữ ý nghĩa của quan hệ. Khi có thay đổi, cập nhật phần bị ảnh hưởng cùng bằng chứng; giữ phiên bản trước để biết đã thực hiện và kiểm tra theo điều gì.

Truy vết giúp BA đi từ mục tiêu tới yêu cầu, thiết kế và kiểm thử, rồi quay lại từ một phát hiện tới căn cứ và tác động. Giá trị của nó nằm ở các câu hỏi được trả lời và quyết định được hỗ trợ, thay vì số lượng đường nối hoặc tỷ lệ ô đã điền.
