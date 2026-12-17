# Đánh giá mức hoàn thành và độ bao phủ yêu cầu

## 1. “Hoàn thành 90%” đang nói về điều gì?

Một nhóm có thể báo đã thực hiện phần lớn công việc, tất cả yêu cầu đều có ca kiểm tra và hơn 90% ca đã chạy cho kết quả đạt. Người ra quyết định vẫn cần biết: các yêu cầu bắt buộc đã được kiểm chứng đầy đủ chưa, còn ca nào chưa chạy hoặc bị chặn, và kết quả có đủ để chấp nhận phạm vi sử dụng dự kiến không?

Những con số có thể cùng đúng nhưng trả lời các câu hỏi khác nhau. Có thiết kế chưa đồng nghĩa đã xây. Đã xây chưa đồng nghĩa tích hợp đúng. Có ca kiểm tra chưa đồng nghĩa đã chạy. Một ca đạt chưa chứng minh toàn bộ điều kiện của yêu cầu. Đạt bộ ca trong môi trường thử chưa tự chứng minh lợi ích vận hành hoặc quyền mở cho mọi người dùng.

Đánh giá mức hoàn thành và độ bao phủ cần nối trạng thái với phạm vi, điều kiện, bằng chứng và quyết định. BA giúp làm rõ các khái niệm này, đối chiếu yêu cầu tới thiết kế và kiểm tra, nhận ra khoảng trống và giải thích điều gì còn ngăn bước tiếp theo.

Sau bài học, người học có thể:

- Chọn tập yêu cầu và phiên bản làm mẫu số trước khi báo tỷ lệ.
- Phân biệt hoàn thành phân tích, thực hiện, kiểm chứng và đưa vào sử dụng.
- Đánh giá bao phủ thiết kế, ca thử, điều kiện nghiệp vụ, lần chạy và bằng chứng.
- Báo riêng đạt, không đạt, chưa chạy và bị chặn.
- Không dùng tỷ lệ tổng để bù một điều kiện bắt buộc thất bại.
- Lập bản tóm tắt giúp người có thẩm quyền quyết định bổ sung bằng chứng, sửa, thu hẹp phạm vi hoặc chấp nhận khi đủ điều kiện.

**Tình huống học tập:** luồng duyệt phiếu chi phí. Mọi mã yêu cầu, trạng thái, bộ kết quả thử và nhật ký bổ sung đều là giả định, không phải phép thử hoặc phát hành thật. Các ca hoàn tiền, hai CRM, ba nhà cung cấp và API giao hàng là tình huống độc lập, không cộng vào tập yêu cầu hoặc các mẫu số của bài.

## 2. Chốt phạm vi trước khi tính bất kỳ tỷ lệ nào

Một chỉ số bao phủ cần có đối tượng đếm, tập tham chiếu, mốc chốt và quy tắc tính. Nếu những yếu tố đó đổi mà không được ghi, con số có thể đẹp hơn dù không có thêm kết quả nào.

| Nội dung cần chốt | Câu hỏi |
|---|---|
| Quyết định | Đang xem đủ rõ để làm, đủ bằng chứng để chấp nhận hay sẵn sàng mở phạm vi? |
| Tập yêu cầu | Những mã và phiên bản nào thuộc quyết định này? |
| Phạm vi áp dụng | Kênh, đơn vị, vai trò, dữ liệu, bản sản phẩm và môi trường nào? |
| Điều kiện tối thiểu | Yêu cầu hoặc tiêu chí nào không được bù bằng phần khác? |
| Đơn vị đếm | Yêu cầu, điều kiện, ca, lần chạy, nhánh hay đối tượng vận hành? |
| Mốc chốt | Dữ liệu kết quả được cập nhật tới khi nào? |
| Quy tắc trạng thái | Đạt, không đạt, chưa chạy, bị chặn hoặc chưa đủ bằng chứng được hiểu thế nào? |
| Thay đổi phạm vi | Ai có quyền thay, vì sao, ảnh hưởng so với bản trước ra sao? |

Một báo cáo cho kênh web không tự nói kênh nhập tệp đã được kiểm chứng. Một yêu cầu có nhiều phiên bản không được đếm bản cũ và mới như hai kết quả độc lập để tăng tỷ lệ. Một ca chạy lại nhiều lần cũng không trở thành nhiều điều kiện nghiệp vụ đã được bao phủ.

Trong ví dụ chính, tập đánh giá được ký hiệu **SCOPE-01**: bảy yêu cầu v1 thuộc kênh web, một phạm vi đơn vị thử giả lập, bản sản phẩm P1 và môi trường TEST-1. Mốc chốt gọi là **T0**; đây là ký hiệu chốt báo cáo, không phải một ngày thực tế được cung cấp.

Một yêu cầu ứng viên R08 về nhập tệp được giữ trong danh mục nhưng **không thuộc SCOPE-01**. Báo cáo phải nói điều này, không âm thầm dùng mẫu số bảy khi người đọc nghĩ đang xét toàn bộ tám yêu cầu. Cũng không tự ghi R08 không đáp ứng chỉ vì chưa được kiểm tra trong phạm vi này.

Nếu cần đánh giá toàn sản phẩm, phải lập tập tham chiếu phù hợp và xem các phần ngoài SCOPE-01. Không mở rộng kết luận chỉ bằng đổi tên báo cáo từ “web thử” sang “toàn hệ thống”.

## 3. Giữ các mức hoàn thành ở những chiều riêng

| Chiều | Bằng chứng cần đọc | Điều chưa được suy ra |
|---|---|---|
| Nội dung yêu cầu | Có phiên bản, phạm vi, quy tắc và quyết định xác nhận | Chưa chứng minh sản phẩm thực hiện đúng |
| Thiết kế | Có cách thực hiện và quan hệ tới điều kiện yêu cầu | Chưa chứng minh cách làm đã được cung cấp |
| Thực hiện | Mã, cấu hình, dữ liệu và các task cần thiết đã được cung cấp theo phạm vi | Chưa chứng minh hành vi và chất lượng đạt |
| Kiểm chứng | Ca đã chạy, quan sát, hiện vật, bản sản phẩm và giới hạn | Chưa tự nói mọi phạm vi khác hoặc lợi ích đã đạt |
| Chất lượng chung | Điều kiện hoàn thành chung của sản phẩm, tích hợp và kiểm tra ảnh hưởng liên quan | Chưa thay các tiêu chí cụ thể hoặc quyền quyết định phát hành |
| Chấp nhận/phát hành | Quyết định đúng thẩm quyền cùng phạm vi và điều kiện sử dụng | Chưa chứng minh hiệu quả dài hạn hoặc mọi lỗi tương lai bằng không |
| Giá trị sau thay đổi | Dữ liệu sử dụng, đường cơ sở và kết quả theo cách đo đã chốt | Không chỉ dựa số story hoặc số ca đã đóng |

Một yêu cầu được xác nhận về nội dung vẫn có thể chưa được xây hoặc có sản phẩm đang làm sai. Không đổi chính yêu cầu đúng thành không chấp thuận chỉ vì một ca của sản phẩm thất bại. Giữ lỗi và công việc sửa gắn đúng bản.

Ngược lại, một task đã đóng không tự làm mọi điều kiện trong yêu cầu đạt. Nếu đội dùng Definition of Done, cần xem chuẩn hiện hành và bằng chứng tương ứng. Bài không áp một DoD cụ thể như chuẩn chung; chỉ nhắc rằng kết quả ca nghiệp vụ không thay mọi điều kiện chất lượng đã được tổ chức thống nhất.

Một bảng tổng hợp có thể dẫn tới kho công việc, kho ca và hồ sơ phát hành thay vì chép mọi dữ liệu vào một nơi. Nhưng nó phải nói nguồn và mốc của mỗi trạng thái. Không ghép các trạng thái từ các phiên bản khác nhau rồi báo một kết luận thống nhất giả tạo.

## 4. Những loại bao phủ thường cần xem

| Loại bao phủ | Câu hỏi | Ví dụ công thức minh họa |
|---|---|---|
| Căn cứ | Yêu cầu có nhu cầu, nguồn và thẩm quyền rõ chưa? | Yêu cầu có căn cứ được xác nhận / yêu cầu trong tập |
| Thiết kế | Có thành phần hoặc cách làm dự kiến cho điều kiện yêu cầu chưa? | Yêu cầu có liên kết thiết kế phù hợp / yêu cầu trong tập |
| Thiết kế kiểm tra | Đã có ca cho yêu cầu hoặc điều kiện chưa? | Yêu cầu có ít nhất một ca / yêu cầu trong tập |
| Điều kiện nghiệp vụ | Những nhánh, biên, vai trò hoặc dữ liệu cần thiết được kiểm tra đến đâu? | Điều kiện đã xác định có ca phù hợp / điều kiện cần kiểm tra đã xác định |
| Thực thi bộ ca | Đã chạy phần nào của bộ đã lập? | Ca có kết quả quan sát hợp lệ / tổng ca thuộc phạm vi |
| Kết quả | Bộ đã chạy đạt tới đâu? | Ca đạt / ca đã chạy; cần báo ca thất bại và phần chưa chạy |
| Yêu cầu có bộ ca chính đạt | Yêu cầu nào đã có toàn bộ bộ ca chính đã lập đạt? | Số yêu cầu như vậy / yêu cầu trong tập |
| Phạm vi áp dụng | Những kênh, vai trò, đơn vị hoặc cấu hình nào đã có bằng chứng? | Báo ma trận phạm vi thay vì một tỷ lệ không rõ đơn vị |

Mỗi công thức cần từ điển cách đếm. “Có liên kết” có thể chỉ là mức tối thiểu để phát hiện khoảng trống, không phải đã bao phủ đầy đủ. Một mã ca “kiểm tra duyệt” chưa cho biết có thử số không nguyên, thiếu chứng từ hoặc đúng 20 triệu không.

Không có một phần trăm bao phủ yêu cầu phổ quát tự thay mọi quyết định. Có thể một phép kiểm tra kỹ thuật dùng mức bao phủ mã hoặc nhánh để bổ sung thông tin. Nó không tự chứng minh kỳ vọng nghiệp vụ đúng, dữ liệu đầu vào đại diện hoặc người không có quyền đã bị chặn.

Cũng không được báo “100% điều kiện” khi chính danh sách điều kiện chưa được xem đầy đủ. Cần phân tích yêu cầu, ví dụ biên, luồng ngoại lệ, vai trò, dữ liệu, nguồn và các điểm nối để thiết kế bộ kiểm tra có căn cứ. Phần chưa rõ phải được ghi, không làm mất khỏi mẫu số để dễ đạt.

Một yêu cầu quan trọng có thể cần nhiều ca hơn một tiện ích nhỏ. Không vì nó có nhiều ca mà tự coi lợi ích hoặc công sức cao hơn đúng tỷ lệ. Số ca là đơn vị kiểm tra, không phải thước đo trực tiếp của giá trị.

## 5. Trạng thái bằng chứng phải phân biệt rõ

| Trạng thái ca hoặc phần kiểm chứng | Ý nghĩa trong bài | Cách báo |
|---|---|---|
| Đạt | Đã chạy, quan sát đúng kỳ vọng trên bản/phạm vi được ghi và có hiện vật đủ | Nêu kết quả cùng phiên bản, môi trường và giới hạn |
| Không đạt | Đã chạy và có bằng chứng kết quả khác điều kiện cần có | Ghi lỗi, tác động, yêu cầu và việc xử lý |
| Chưa chạy | Chưa thực hiện phép kiểm tra trong bản/phạm vi đang chốt | Không tự gán đạt hoặc không đạt |
| Bị chặn | Chưa thể hoàn tất phép kiểm tra vì thiếu đầu vào, môi trường, quyền hoặc điều kiện cụ thể | Nêu nguyên nhân, chủ xử lý và quyết định bị ảnh hưởng |
| Chưa đủ bằng chứng | Có hoạt động hoặc tuyên bố kết quả nhưng hiện vật chưa đủ để kết luận | Nêu phần thiếu, không nhận một lời hứa là kết quả |
| Không áp dụng đã xác nhận | Có căn cứ và quyền xác nhận điều kiện ngoài phạm vi | Giữ lý do và cách xử lý mẫu số, không dùng để né ca khó |

Trong bảng kết quả chính của bài, một ca bị chặn được giữ riêng và chưa được tính là có kết quả đạt/không đạt. Nếu một ca chỉ chạy được một phần rồi bị chặn, cần lưu phần quan sát và không gọi toàn ca đã hoàn tất. Có thể tách các bước hoặc điều kiện nếu điều đó giúp quản lý đúng hơn.

Một ca không đủ hiện vật không nên tự được tính là đã chạy đạt để tăng tỷ lệ. Nếu muốn báo đã thực hiện hoạt động, hãy giữ chỉ số hoạt động riêng và nhãn giới hạn. Người ra quyết định cần biết kết luận nào thực sự có thể kiểm tra lại.

Khi có bản sửa, lần chạy mới không ghi đè lần thất bại. Giữ kết quả cũ, bản mới, ca kiểm tra lại và liên kết công việc. Chỉ cập nhật tổng hợp cho đúng tập phiên bản cần báo, không xóa lịch sử.

Đừng biến “không áp dụng” thành nơi đẩy ca đang thiếu tài khoản hoặc dữ liệu. Nếu quyền cần được kiểm tra trong phạm vi mà môi trường chưa có tài khoản, ca đang bị chặn hoặc chưa chạy, chứ không tự hết yêu cầu về quyền.

## 6. Quy tắc nghiệp vụ và tập yêu cầu mẫu

Các dữ kiện duyệt phải được giữ:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Chỉ khi hợp lệ và đủ chứng từ mới chọn trưởng bộ phận nếu dưới 20.000.000 đồng, giám đốc nếu từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp theo định nghĩa ở mục 12.

Chọn cấp hoặc giao vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Sự kiện giao, bắt đầu và hoàn tất cần phân biệt.

Các yêu cầu v1 của SCOPE-01:

| Mã | Nội dung | Mức cần thiết trong mô hình giả lập |
|---|---|---|
| R01 | Từ chối số tiền không nguyên dương trước chọn cấp, không làm tròn | Bắt buộc theo dữ kiện |
| R02 | Số tiền hợp lệ nhưng thiếu chứng từ phải trả lại trước chọn/tạo cấp | Bắt buộc theo dữ kiện |
| R03 | Phiếu đủ điều kiện được chọn đúng cấp ở hai phía và chính ngưỡng 20 triệu | Bắt buộc theo dữ kiện |
| R04 | Chỉ người có thẩm quyền được ghi quyết định duyệt trong phạm vi | Điều kiện bắt buộc bổ sung giả lập, cần tổ chức xác nhận chi tiết quyền |
| R05 | Có dữ liệu và báo cáo chờ, chưa bắt đầu, thiếu mốc đúng định nghĩa | Bắt buộc cho khả năng đo được yêu cầu |
| R06 | Giữ cấp đầu/lịch sử và tính sai cấp đúng mẫu số, báo lỗi đầu vào riêng | Bắt buộc cho khả năng đối chiếu |
| R07 | Người gửi xem trạng thái tối thiểu của đúng phiếu trong quyền được xác nhận | Cải tiến được chọn vào SCOPE-01 theo giả định của bài |

R08 về nhập tệp là ứng viên ngoài SCOPE-01. Không có phép thử nào trong ví dụ đủ để xác nhận kênh đó đáp ứng.

Việc gọi R07 là cải tiến không làm nó tự được đánh dấu đạt hoặc bị bỏ khỏi báo cáo. Nó đã được chọn vào tập nên cần giữ kết quả trong mẫu số bảy cho tới khi có quyết định phạm vi khác. Nhưng R07 đạt không bù được một điều kiện bắt buộc của R01–R06 không đạt.

Danh sách điều kiện bắt buộc trong bài chỉ là phạm vi minh họa, không phải kiểm tra toàn diện để đưa một sản phẩm thật vào dùng. Dự án thật còn cần xác nhận các yêu cầu về dữ liệu, vận hành, nguồn lực, tích hợp và chất lượng liên quan.

## 7. Bộ ca được thiết kế cho SCOPE-01

Bảng dưới là kế hoạch kiểm tra có mã, chưa phải kết quả chạy:

| Ca | Điều kiện hoặc hành vi | Kỳ vọng chính | Yêu cầu |
|---|---|---|---|
| T01 | 0 đồng, thiếu chứng từ | Dừng ở số tiền; không chọn cấp | R01 |
| T02 | -100.000 đồng, đủ chứng từ | Từ chối; không chọn cấp | R01 |
| T03 | 12.000.000,5 đồng, đủ chứng từ | Từ chối số không nguyên; không làm tròn hoặc chọn cấp | R01 |
| T04 | 12.000.000 đồng, thiếu chứng từ | Trả lại trước chọn/tạo cấp | R02 |
| T05 | 20.000.000 đồng, thiếu chứng từ | Trả lại trước chọn/tạo cấp | R02 |
| T06 | 19.999.999 đồng, đủ chứng từ | Chọn trưởng bộ phận | R03 |
| T07 | 20.000.000 đồng, đủ chứng từ | Chọn giám đốc | R03 |
| T08 | 20.000.001 đồng, đủ chứng từ | Chọn giám đốc | R03 |
| T09 | Người được giao quyền ghi quyết định đúng phạm vi | Thực hiện được và có dấu vết | R04 |
| T10 | Người không có quyền cố ghi quyết định | Không tạo được quyết định trái quyền | R04 |
| T11 | Phiếu đã bắt đầu, có sửa cấp và đủ mốc | Chờ dùng giao đầu tới bắt đầu thực tế | R05 |
| T12 | Phiếu đủ điều kiện chưa bắt đầu tại mốc chốt | Báo số lượng và tuổi hàng chờ riêng | R05 |
| T13 | Xác nhận đã bắt đầu nhưng thiếu mốc | Báo thiếu dữ liệu, khác chưa bắt đầu, không gán 0 | R05 |
| T14 | Phiếu đủ điều kiện giao sai lần đầu rồi sửa | Giữ lỗi lần đầu trong tỷ lệ | R06 |
| T15 | Phiếu thiếu chứng từ vẫn bị giao | Lỗi đầu vào riêng, không trộn vào mẫu số sai cấp | R06 |
| T16 | Không có phiếu đủ điều kiện đã giao | Tỷ lệ sai cấp chưa xác định vì mẫu số 0 | R06 |
| T17 | Người gửi xem trạng thái đúng phiếu của mình trong quyền | Xem được kết quả đúng phạm vi | R07 |
| T18 | Tài khoản không có quyền cố xem phiếu khác | Không lộ dữ liệu ngoài quyền đã xác nhận | R07 |

Với T04–T05, ảnh màn hình cuối trống cấp chưa đủ. Cần dữ liệu hoặc dấu vết cho biết có từng tạo cấp rồi xóa hay không. Nếu đã tạo trước trả lại, hành vi không đáp ứng.

T09–T10 và T17–T18 phải dùng vai trò cùng quyền được xác nhận, không chỉ tài khoản có tên thuận lợi. Quyền xem không tự thành quyền duyệt. Kết quả chọn giám đốc ở T07 chưa kiểm tra người không có quyền bị chặn ghi quyết định.

Bộ dữ liệu cho T11–T16 cần phạm vi, mốc chốt và trạng thái rõ. T16 cần một tập có mẫu số bằng 0, không phải chỉ có một dòng số tiền bằng 0 nằm lẫn trong tập có phiếu đủ điều kiện.

Đây là bộ ca chính đã lập cho ví dụ. Cần rà độ đầy đủ theo từng điều kiện; không gọi nó bao phủ mọi đầu vào, mọi vai trò hoặc mọi trạng thái sản phẩm chỉ vì mỗi R đã có mã T.

## 8. Bộ kết quả mô phỏng tại T0

Giả định đội thực hiện báo đã cung cấp phần đáp ứng R01–R03 và R05–R07 để kiểm tra; R04 còn đang thực hiện. Đây là báo cáo tiến độ giả lập của đội, không tự thay bằng chứng kiểm chứng.

Tất cả bảy yêu cầu có liên kết thiết kế và ca chính trong kế hoạch. Bảng kết quả dưới mô phỏng P1/TEST-1 tại T0; bài không chạy kiểm thử trên một hệ thống thật.

| Yêu cầu | Bộ ca chính | Đạt | Không đạt | Chưa chạy | Bị chặn | Cách đọc hiện tại |
|---|---|---:|---:|---:|---:|---|
| R01 | T01–T03 | 3 | 0 | 0 | 0 | Toàn bộ bộ ca chính đã lập đạt trong phạm vi |
| R02 | T04–T05 | 1 | 1 | 0 | 0 | T04 đạt; T05 tạo giám đốc trước trả lại rồi xóa cấp, không đáp ứng |
| R03 | T06–T08 | 3 | 0 | 0 | 0 | Toàn bộ bộ ca chính đã lập đạt trong phạm vi |
| R04 | T09–T10 | 0 | 0 | 2 | 0 | Chưa chạy hai ca quyền; không có căn cứ xác nhận kết quả |
| R05 | T11–T13 | 2 | 0 | 1 | 0 | T11/T12 đạt; T13 chưa được thực hiện tại mốc chốt |
| R06 | T14–T16 | 2 | 0 | 0 | 1 | T14/T15 đạt; T16 bị chặn vì chưa có bộ dữ liệu mẫu số 0 phù hợp |
| R07 | T17–T18 | 2 | 0 | 0 | 0 | Toàn bộ bộ ca chính đã lập đạt trong phạm vi |
| **Tổng** | **18 ca** | **13** | **1** | **3** | **1** | **14 ca có kết quả đạt/không đạt** |

Ba ca chưa chạy là T09, T10 và T13. Chúng được giữ là chưa thực hiện, không giả định đã thất bại. T16 có nguyên nhân chặn cụ thể về dữ liệu; cần người chuẩn bị và kiểm tra đầu vào trước khi chạy. Thiếu tập dữ liệu không làm yêu cầu về mẫu số 0 thành không áp dụng.

T05 khác các ca chưa chạy: đã có bằng chứng hành vi sai. Không chỉ ghi “R02 đang kiểm tra” rồi che ca thất bại. Cần giữ mã phiếu/lần gửi, phiên bản, đầu vào và trình tự tạo cấp/trả lại/xóa trong bộ kết quả mô phỏng.

Một hiện vật có thể chứa nhiều lần chạy, nhưng phải tra được kết quả của từng ca và bản. Nếu chỉ có một đường dẫn chung “đã test”, người đọc không biết 13 ca nào đạt, phần nào chưa có hoặc ca thất bại có được kiểm tra lại chưa.

Bảng kết quả không tự chứng minh thiết kế bộ ca đã đầy đủ. Nó là cơ sở đọc mức thực hiện và kết quả của **bộ đã lập**. Cần giữ đánh giá độ đầy đủ cùng phạm vi còn ngoài mô hình.

## 9. Tính các tỷ lệ và ghi đúng câu mô tả

### 9.1. Tiến độ được đội báo khác với mức kiểm chứng

Theo giả định, sáu trong bảy phần đáp ứng đã được đội cung cấp để kiểm tra: **6/7 ≈ 85,71%**. Nhãn đúng là tỷ lệ yêu cầu có phần thực hiện được báo đã cung cấp trong tập SCOPE-01, không phải 85,71% yêu cầu đã được chứng minh đáp ứng.

R02 nằm trong nhóm đã cung cấp nhưng T05 thất bại. R05/R06 nằm trong nhóm này nhưng bộ ca chưa hoàn tất. R04 chưa có kết quả thử cũng không thể tự nhận đã đáp ứng dù một số task kỹ thuật có thể đã xong.

Nếu một yêu cầu có nhiều phần thực hiện ở nhiều hệ thống, cần quy tắc tổng hợp rõ. Không đánh dấu “đã cung cấp” chỉ vì một task nhỏ đã đóng, hoặc trung bình các trạng thái chữ bằng một con số không có định nghĩa.

### 9.2. Bao phủ theo yêu cầu

| Câu hỏi trong SCOPE-01 | Tử số và mẫu số | Kết quả | Giới hạn |
|---|---|---:|---|
| Có ít nhất một liên kết thiết kế? | 7/7 | 100% | Chưa chứng minh thiết kế đầy đủ hoặc đã thực hiện đúng |
| Có ít nhất một ca chính đã lập? | 7/7 | 100% | Không đồng nghĩa mọi điều kiện đều có ca phù hợp |
| Có ít nhất một ca đã chạy? | R01, R02, R03, R05, R06, R07: 6/7 | 85,71% | R05/R06 mới chạy một phần, R02 có ca sai |
| Đã chạy hết bộ ca chính? | R01, R02, R03, R07: 4/7 | 57,14% | R02 đã chạy hết nhưng không đạt |
| Toàn bộ bộ ca chính đã lập đạt? | R01, R03, R07: 3/7 | 42,86% | Chỉ là bằng chứng theo bộ/phạm vi đã ghi, chưa là chấp nhận toàn sản phẩm |
| Trong sáu yêu cầu bắt buộc, bộ ca chính đều đạt? | R01, R03: 2/6 | 33,33% | Các phần bắt buộc còn sai hoặc thiếu bằng chứng cần được nêu trực tiếp |

Các tỷ lệ được làm tròn hai chữ số để đọc, không tạo thêm độ chính xác cho bằng chứng. Nên luôn giữ phân số hoặc danh sách mã để người khác kiểm tra mẫu số.

Không gọi R05 và R06 đã đạt chỉ vì mỗi yêu cầu có hai ca xanh. Mỗi bộ còn một điều kiện chưa được kiểm chứng. R02 có đủ ca chạy nhưng một ca vi phạm điều kiện bắt buộc, nên không nằm trong nhóm toàn bộ bộ ca đạt.

### 9.3. Bao phủ theo ca

| Chỉ số | Phép tính | Kết quả |
|---|---|---:|
| Ca đã có kết quả quan sát đạt/không đạt trên bộ đã lập | 14/18 | 77,78% |
| Ca đạt trên số đã chạy | 13/14 | 92,86% |
| Ca đạt trên toàn bộ bộ ca đã lập | 13/18 | 72,22% |
| Ca không đạt trên số đã chạy | 1/14 | 7,14% |
| Ca chưa chạy trên toàn bộ bộ ca | 3/18 | 16,67% |
| Ca bị chặn trên toàn bộ bộ ca | 1/18 | 5,56% |

13/14 cho biết chất lượng kết quả của phần đã chạy trong mô tả, không biết phần chưa chạy có đạt hay không. 13/18 không coi năm ca còn lại đều thất bại: gồm một không đạt, ba chưa chạy và một bị chặn. Cần báo cấu phần thay vì chỉ một màu tổng.

Một cách trình bày dễ kiểm tra là: **18 ca: 13 đạt, 1 không đạt, 3 chưa chạy, 1 bị chặn; 14 ca có kết quả, đạt trên số đã chạy 92,86%.** Đi kèm là T05 và các điều kiện chưa có bằng chứng. Không dùng một tỷ lệ đẹp để làm phần còn lại biến mất.

### 9.4. Vì sao các tỷ lệ không thể thay nhau?

Một yêu cầu có ba ca và một yêu cầu có hai ca không có trọng lượng nghiệp vụ mặc định bằng tỷ lệ số ca. Đếm ca nhiều hơn có thể làm một phần chi phối tổng. Đếm yêu cầu lại phụ thuộc cách phân rã. Vì vậy, cần danh sách yêu cầu bắt buộc và các điều kiện của chúng bên cạnh chỉ số tổng.

Không biến “13 ca đạt trên 14” thành “92,86% yêu cầu đáp ứng”. Không biến “7/7 có ca” thành “sản phẩm được kiểm tra đầy đủ 100%”. Không lấy “6/7 đã cung cấp” để nói gần hết lợi ích đã có. Các mẫu số khác nhau đo những lớp khác nhau.

## 10. Độ đầy đủ của bộ kiểm tra cần được xem riêng

Liên kết tối thiểu giúp tìm những yêu cầu chưa có bất kỳ ca nào. Nó không thay việc đối chiếu các điều kiện bên trong yêu cầu.

Có thể lập một bảng điều kiện:

| Yêu cầu | Những điều kiện cần xem | Ca hoặc bằng chứng dự kiến | Câu hỏi về mức đầy đủ |
|---|---|---|---|
| R01 | 0, âm, phần thập phân, số nguyên dương; thứ tự trước cấp | T01–T03, cùng nhánh hợp lệ ở T06–T08 | Các định dạng hoặc kênh nào thuộc phạm vi thật? Có dữ liệu trống/không phải số cần làm rõ không? |
| R02 | Hợp lệ về số tiền, thiếu chứng từ dưới và tại ngưỡng, chưa tạo cấp | T04–T05 và dấu vết | Điều kiện đủ chứng từ được định nghĩa cho loại phiếu nào? Gửi lại có thay dữ liệu không? |
| R03 | Dưới, đúng, trên ngưỡng; chỉ phiếu đủ điều kiện | T06–T08, liên kết T01–T05 cho điều kiện trước | Danh mục và người nhận trong đơn vị đã đúng, có hiệu lực chưa? |
| R04 | Được phép và không được phép, đúng đối tượng/thao tác | T09–T10 theo quyền được xác nhận | Các vai trò, thao tác và phạm vi phiếu có đủ rõ không? |
| R05 | Có mốc, sửa cấp, chưa bắt đầu, đã bắt đầu thiếu mốc | T11–T13 | Nguồn sự kiện và điều kiện đối chiếu có đúng công việc thực không? |
| R06 | Sai lần đầu rồi sửa, đầu vào chưa đủ, mẫu số 0 | T14–T16 | Mỗi mã phiếu tính một lần, trạng thái đủ điều kiện xác định tại thời điểm nào? |
| R07 | Xem đúng phiếu theo quyền và ngăn ngoài quyền | T17–T18 | Kênh hoặc hình thức xuất dữ liệu nào còn ngoài phạm vi được chọn? |

Các câu hỏi chưa được đề trả lời không được tự biến thành kết quả đạt hoặc lỗi. Cần người có thẩm quyền xác định chúng có trong phạm vi không, cần yêu cầu bổ sung hay kiểm tra nào. Không mở rộng vô hạn một story, nhưng cũng không im lặng về điều chưa biết ảnh hưởng quyết định.

Một ca có thể đóng góp nhiều điều kiện. Không nhất thiết mỗi điều kiện phải thành một ca riêng, nhưng phải biết phần đã kiểm tra. Ngược lại, một ca lớn ghi “duyệt đúng” chưa đủ nếu không có đầu vào, thao tác và kết quả cho từng tình huống.

Bộ ca cũng cần chất lượng kỳ vọng. Nếu T07 viết sai rằng đúng 20 triệu thuộc trưởng bộ phận, ca có thể xanh trên sản phẩm sai nghiệp vụ. Kiểm tra truy vết về quy tắc là điều cần thiết để đánh giá bao phủ có ý nghĩa.

Không dùng mức bao phủ mã làm bằng chứng thay cho các câu hỏi này. Một nhánh mã được chạy có thể trả kết quả sai; một điều kiện nghiệp vụ bị thiếu hoàn toàn trong thiết kế có thể không để lại nhánh nào để đo. Các góc nhìn bổ sung nhau, không có một tỷ lệ đơn lẻ bảo đảm đúng mọi mặt.

## 11. Điều kiện bắt buộc và mức sẵn sàng của phạm vi

Với SCOPE-01, T05 thất bại ở yêu cầu R02 bắt buộc. Chưa thể chấp nhận luồng theo yêu cầu hiện tại. Phần quyền R04 chưa được kiểm chứng, R05/R06 còn điều kiện thiếu bằng chứng. R07 đạt không bù được những phần này.

Một bảng quyết định trạng thái nên nói rõ:

| Nhóm | Tình trạng tại T0 | Việc cần có trước kết luận tiếp |
|---|---|---|
| Đã có bộ ca chính đạt | R01, R03, R07 | Giữ bằng chứng và giới hạn; xem các điều kiện chất lượng/phạm vi khác trước chấp nhận |
| Không đáp ứng điều kiện bắt buộc | R02, do T05 | Sửa thứ tự, kiểm tra lại ca thất bại và các phần bị ảnh hưởng |
| Chưa kiểm chứng quyền | R04 | Hoàn tất phần thực hiện cần thiết và chạy T09/T10 với quyền được xác nhận |
| Kiểm chứng mới một phần | R05 | Chạy T13 cùng điều kiện dữ liệu thiếu đúng nghĩa |
| Bị chặn một phần | R06 | Chuẩn bị tập mẫu số 0 phù hợp rồi chạy T16, giữ các kết quả đã có |
| Ngoài phạm vi đang báo | R08 | Không kết luận về nhập tệp; nếu mở rộng phải có yêu cầu và bộ kiểm tra tương ứng |

Người có thẩm quyền có thể quyết định hoãn, thu hẹp phạm vi hoặc tìm cách thực hiện khác theo cơ chế tổ chức. Nhưng không tự cho phép hành vi trái dữ kiện nghiệp vụ. Thu hẹp phải là một phạm vi có thể sử dụng và kiểm soát thật, không chỉ xóa R02 khỏi mẫu số để báo tăng tỷ lệ.

Một bảng chấm điểm có trọng số không thay các điều kiện này. Dù yêu cầu tiện ích nhiều điểm hơn, lỗi tạo cấp trước chứng từ vẫn cần xử lý. Nếu dùng chỉ số có trọng số cho quản lý nội bộ, phải ghi thang, trọng số và giới hạn; vẫn báo trực tiếp những phần bắt buộc không đạt/chưa chứng minh.

“Không phát hiện lỗi trong bộ ca” cũng không bằng “không còn lỗi nào”. Người quyết định cần phạm vi bằng chứng, độ đầy đủ của kiểm tra và các điều kiện chất lượng/vận hành liên quan. Không đưa một câu bảo đảm tuyệt đối chỉ từ tỷ lệ ca đạt.

## 12. Đối chiếu dữ liệu đo lường để đánh giá bao phủ R05/R06

### 12.1. Định nghĩa cần gắn với yêu cầu

**Chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Sửa cấp không đặt lại mốc giao đầu. Nếu đo từng chặng, công bố chỉ số riêng. Không dùng hoàn tất thay bắt đầu. Phiếu chưa bắt đầu được báo số lượng và tuổi hàng chờ tại mốc chốt; phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu. Không gán hai trường hợp bằng 0.

Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng nếu đánh giá toàn trình. Thời gian hồ sơ nằm chờ không tự là giờ nhân sự được giải phóng.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi ban đầu. Giao phiếu chưa hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không thuộc mẫu số này. Mẫu số 0 thì tỷ lệ chưa xác định, không báo 0%.

### 12.2. Bộ MEASURE độc lập

Bảng sau chỉ là dữ liệu giả lập để thiết kế và đối chiếu kỳ vọng, **độc lập với kết quả P1 tại T0 ở mục 8**. Không dùng việc có dòng thiếu mốc trong bảng để ghi T13 đã chạy, hoặc coi bảng này đã giải quyết việc T16 bị chặn. Cohort có sáu mã phiếu duy nhất gửi trong [08:00, 09:00), chốt quan sát 10:00 cùng ngày, dùng phút lịch. Mọi mốc bảng cùng ngày, dấu “—” theo trạng thái.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái |
|---|---:|---|---|---|---|---|
| H01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc 09:15 rồi bắt đầu |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| H04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| H05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| H06 | 0 | Thiếu | — | — | — | Dừng sửa số tiền, chưa chọn cấp |

Kết quả kỳ vọng:

- H01–H04 là bốn phiếu đủ điều kiện đã giao; H02 sai lần đầu, nên **1/4 = 25%**.
- H01 chờ 10 phút, H02 chờ 25 phút từ 09:05; trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- H03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ **50 phút**.
- H04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc; không gán 0 hoặc coi là chưa bắt đầu.
- H05 là một lỗi giao thiếu chứng từ báo riêng; H06 chưa hợp lệ và chưa được giao.

Một báo cáo hiện đúng 17,5 chưa chứng minh toàn R05/R06 đạt. Nó có thể chưa phân biệt thiếu mốc, chưa báo nhóm còn chờ, chưa tính đúng sai cấp hoặc chưa giữ dữ liệu nguồn. Cần các ca cùng bằng chứng cho từng điều kiện, không chỉ một tổng số khớp.

Nếu dùng cấp hiện tại sau sửa, lỗi H02 có thể biến mất. Nếu dùng giao gần nhất 09:15, H02 còn 15 phút, trung bình hai phiếu thành 12,5, khác định nghĩa đúng. Đó là sai phép đo, không phải chờ thực tế giảm.

T16 cần tập riêng không có phiếu đủ điều kiện đã giao. H06 có số tiền bằng 0 không làm mẫu số của bảng bằng 0 vì vẫn có H01–H04 đủ điều kiện. Phân biệt giá trị một trường và số đối tượng trong mẫu số là một phần của kiểm tra điều kiện biên.

Một phép tính mẫu đúng chưa chứng minh nguồn vận hành ghi sự kiện thực tế, quyền xem, tích hợp hoặc mục tiêu cải thiện. Bài không có dữ liệu trước/sau để kết luận hiệu quả đầu tư. Nếu dùng SQL trong dự án thật, cần lược đồ, khóa và nguồn thực để chạy; bài không cung cấp để tuyên bố đã thực hiện truy vấn.

## 13. Cập nhật sau sửa mà không ghi đè bằng chứng cũ

Xét một diễn biến mô phỏng riêng: đội cung cấp bản P2 với thông báo đã sửa T05. Khi chưa chạy lại, trạng thái đúng là bản mới chờ kiểm chứng phần thay đổi. Không tự chuyển R02 sang toàn bộ bộ ca đạt từ lời thông báo.

Cần xác định phạm vi ảnh hưởng. Thay thứ tự chứng từ có thể liên quan T04/T05, các ca số tiền T01–T03 và nhánh đủ điều kiện T06–T08. Nếu cách sửa chạm lịch sử, quyền hoặc sự kiện, xem các ca tương ứng theo phân tích tác động. Không cần chạy mọi thứ vô hạn, nhưng cũng không chỉ xem một ảnh trả lại rồi kết luận.

Kết quả P2 cần:

- Đúng yêu cầu/phiên bản và bản sản phẩm.
- Môi trường, kênh, dữ liệu và cấu hình liên quan.
- Ca đã chạy, kỳ vọng, quan sát và hiện vật.
- Phần kiểm tra lại vì thay đổi, phần bằng chứng cũ được xem còn phù hợp và căn cứ.
- Các ca chưa chạy/bị chặn và điều kiện chất lượng còn thiếu.

Nếu trên P2 hai ca của R02 đạt đủ bằng chứng và các phần bị ảnh hưởng được kiểm tra theo kế hoạch, có thể cập nhật kết luận R02 trong phạm vi tương ứng. Không xóa kết quả P1 thất bại. Cũng không tự làm R04, T13 hoặc T16 thành đạt chỉ vì lỗi T05 đã được khắc phục.

Khi báo một phạm vi mới trên P2, không lấy tùy ý kết quả P1/P2 ghép cho tổng xanh. Cần xác nhận bằng chứng cũ nào còn phù hợp sau thay đổi; phần chưa được xem cần giữ giới hạn. Nếu bộ ca hoặc phạm vi đổi, ghi mẫu số mới và lý do để người đọc không nhầm mức tăng tỷ lệ là do thêm kết quả đạt.

Nếu nội dung yêu cầu vốn đúng và sản phẩm P1 làm sai, không sửa yêu cầu để ca thất bại biến thành đạt. Thay đổi nội dung cần căn cứ nghiệp vụ và người có quyền, không phải chỉ để đóng lỗi.

## 14. Thay đổi phạm vi và cách đếm có thể làm tỷ lệ thay đổi mà chưa có thêm giá trị

Nếu R08 nhập tệp được đưa vào phạm vi đánh giá, phải có quyết định, phiên bản, yêu cầu chi tiết và bộ kiểm tra phù hợp. Mẫu số yêu cầu có thể tăng từ bảy lên tám; không thể lấy mọi kết quả web làm bằng chứng của tệp.

Ngược lại, bỏ R02 khỏi báo cáo chỉ vì T05 thất bại sẽ làm một số tỷ lệ đẹp hơn nhưng không làm luồng thật đáp ứng quy tắc. Nếu phạm vi sản phẩm vẫn xử lý phiếu thiếu chứng từ, điều kiện đó vẫn phải được giữ. Một thay đổi phạm vi hợp lệ cần lý do, thẩm quyền, ranh giới thật và cách xử lý phần ngoài phạm vi.

Cũng cần lưu ý cách phân rã:

| Thay đổi | Vì sao chỉ số có thể đổi? | Cách báo đúng |
|---|---|---|
| Tách một yêu cầu lớn thành nhiều dòng | Đơn vị đếm yêu cầu thay đổi | Nêu ánh xạ cũ/mới, phạm vi và lý do, không nhận toàn bộ tăng tỷ lệ là tiến bộ thực hiện |
| Thêm nhiều ca dễ đã đạt | Mẫu số và số đạt tăng, nhưng ca bắt buộc cũ vẫn sai | Giữ danh sách ca quan trọng và báo kết quả theo điều kiện |
| Chạy lại một ca nhiều lần | Nếu đếm lần chạy như ca sẽ phóng đại hoạt động | Tách số ca duy nhất, lần chạy và kết quả của bản đang đánh giá |
| Đóng ca bị chặn là không áp dụng | Xóa phần thiếu khỏi mẫu số | Chỉ làm khi có căn cứ ngoài phạm vi được xác nhận; giữ quyết định |
| Chỉ báo yêu cầu đã chọn, không nói phần ngoài | Người đọc có thể hiểu nhầm bao phủ toàn sản phẩm | Ghi SCOPE-01 và R08 ngoài tập, không mở rộng kết luận |
| Đổi kỳ vọng theo hành vi sai hiện tại | Ca xanh hơn nhưng quy tắc bị thay ngầm | Giữ nguồn nghiệp vụ, xử lý thay đổi theo thẩm quyền và kiểm tra lại |

Không phải mọi thay đổi mẫu số đều sai. Khi học thêm hoặc phạm vi thật đổi, cần cập nhật. Vấn đề là cách giải thích: bao nhiêu thay đổi đến từ kết quả mới, bao nhiêu từ định nghĩa và phạm vi mới. Giữ hai phiên bản cùng lý do để người đọc so đúng.

Không cần một tỷ lệ tăng liên tục để kho có giá trị. Phát hiện thêm điều kiện chưa kiểm tra có thể làm bao phủ giảm trên giấy nhưng giúp quyết định an toàn và thực tế hơn. Đừng loại phần mới được hiểu chỉ để giữ biểu đồ xanh.

Một số chỉ số theo hoạt động có thể giúp đội quản lý công việc, nhưng không đại diện giá trị. Cần xem cùng bằng chứng, lỗi bắt buộc, điều kiện thiếu và kết quả sử dụng sau đó.

## 15. Viết báo cáo giúp quyết định bước tiếp

Một bản tóm tắt tốt nên có phạm vi, trạng thái, những phần bắt buộc chưa đạt/chưa chứng minh, việc xử lý và quyết định cần có. Không chỉ một phần trăm hoặc một màu.

### Bản tóm tắt minh họa tại T0

> Trong SCOPE-01 gồm bảy yêu cầu v1 của P1/TEST-1, toàn bộ yêu cầu đã có liên kết thiết kế và ca chính. Có 18 ca: 13 đạt, một không đạt, ba chưa chạy và một bị chặn; đạt trên số đã chạy là 13/14, xấp xỉ 92,86%. Tuy nhiên, chỉ R01, R03, R07 có toàn bộ bộ ca chính đã lập đạt. T05 của R02 vi phạm thứ tự chứng từ trước tạo cấp; quyền R04, trường hợp thiếu mốc R05 và mẫu số 0 R06 còn thiếu bằng chứng. Chưa đủ căn cứ chấp nhận luồng theo phạm vi hiện tại; cần sửa, hoàn tất kiểm tra và xem các điều kiện chất lượng/vận hành liên quan. R08 nhập tệp nằm ngoài báo cáo này.

Đoạn này là kết luận từ bộ mô phỏng, không phải thông báo về sản phẩm thật. Nó không nói mọi yêu cầu được xác nhận về chính sách đã triển khai, cũng không nói các mục tiêu vận hành đã đạt.

### Những việc cần xử lý

| Vấn đề | Việc tiếp theo | Vai trò cần tham gia theo phân công |
|---|---|---|
| T05 thất bại | Điều tra/sửa thứ tự, kiểm tra lại ca và phần bị ảnh hưởng | Chủ quy trình, đội thực hiện, người kiểm tra |
| T09/T10 chưa chạy | Hoàn thiện phần cần thiết, xác nhận tài khoản/quyền và chạy ca | Chủ quyền/nghiệp vụ, đội thực hiện và kiểm tra |
| T13 chưa chạy | Chuẩn bị và thực hiện trường hợp đã bắt đầu nhưng thiếu mốc | Chủ dữ liệu, người kiểm tra và người hiểu công việc |
| T16 bị chặn | Cung cấp tập mẫu số 0 đúng nghĩa, kiểm tra dữ liệu rồi chạy | Người chuẩn bị dữ liệu, chủ dữ liệu và kiểm tra |
| Bằng chứng sau sửa | Gắn bản mới, phân tích tác động, giữ kết quả cũ | Các vai trò thực hiện, kiểm tra và quản lý yêu cầu |
| Quyết định tiếp theo | Xem đủ các điều kiện và phạm vi trước chấp nhận/dùng thật | Người có thẩm quyền theo cơ chế tổ chức |

Bài không chỉ định tên người, ngày hoàn thành hoặc quyền dừng một hệ thống thật. Các thông tin đó phải được chốt khi đưa kế hoạch vào thực hiện. Không tự biến một đề nghị xử lý thành thông báo đã được phê duyệt.

Người quyết định có thể yêu cầu bổ sung bằng chứng, sửa và kiểm tra lại, điều chỉnh kế hoạch, hoặc xem một phạm vi khác được kiểm soát. Bất kỳ lựa chọn nào cũng cần thấy điều kiện bắt buộc và tác động, không nhận một tỷ lệ tổng cao làm quyền bỏ qua.

### Đo giá trị sau khi phạm vi được phép sử dụng

Nếu sau đó đủ điều kiện chấp nhận và đưa vào dùng, vẫn cần đo kết quả. Đối với chờ, nhìn cả nhóm đã bắt đầu và chưa bắt đầu; đối với sai cấp, giữ cấp đầu và mẫu số; đối với năng lực, đo thời gian thao tác thực tế. Ghi khối lượng, độ phức tạp, nhân sự, chính sách và mức thiếu dữ liệu để giải thích giới hạn.

Đạt bộ ca là bằng chứng phần sản phẩm thực hiện hành vi trong phạm vi. Hiệu quả vận hành cần thiết kế đo và dữ liệu sử dụng. Không suy giảm chi phí hoặc tăng năng suất từ số yêu cầu đạt mà chưa có chuỗi lợi ích tương ứng.

## 16. Bài tập thực hành

Hãy hoàn thành phần đề trước khi xem tự đối chiếu ở mục 17. Các bảng SCOPE-01, P1 và MEASURE là mô hình giả lập, không phải dữ liệu kiểm tra thật.

### Bài tập 1 — Đặt đúng tên cho phần trăm

Một người viết: “Thiết kế 100%, triển khai 85,71%, kiểm thử 92,86%, do đó dự án gần xong”. Dùng dữ liệu bài, giải thích từng số có thể có nghĩa gì và những điều chưa được kết luận.

Viết lại thành ba câu có phạm vi, tử số/mẫu số và phần thiếu. Không dùng trung bình các tỷ lệ khác đơn vị làm mức hoàn thành chung.

### Bài tập 2 — Tính các loại bao phủ

Từ bảng kết quả tại T0, tính:

1. Yêu cầu có ít nhất một ca đã lập.
2. Yêu cầu có ít nhất một ca đã chạy.
3. Yêu cầu đã chạy hết bộ ca chính đã lập.
4. Yêu cầu có toàn bộ bộ ca chính đã lập đạt.
5. Yêu cầu bắt buộc có toàn bộ bộ ca chính đã lập đạt.
6. Ca đã chạy trên tổng, ca đạt trên số đã chạy và ca đạt trên toàn bộ.

Nêu các mã tạo tử số, phân biệt chưa chạy với bị chặn. Có được nhận R02 đạt vì đã chạy hết hai ca không?

### Bài tập 3 — Một ca bắt buộc thất bại

T05 có số tiền 20.000.000 đồng, thiếu chứng từ, đã tạo giám đốc rồi mới trả lại/xóa cấp. Người báo cáo đề nghị chấp nhận vì 13 ca khác đã đạt và trạng thái cuối không có cấp.

Hãy viết kết luận, bằng chứng cần giữ, phần cần sửa và quyết định chưa đủ căn cứ. Không tự sửa quy tắc để kết quả hiện tại thành đúng.

### Bài tập 4 — Phân biệt có ca và đủ điều kiện kiểm chứng

Một yêu cầu có một ca tên “kiểm tra duyệt” nhưng không có dữ liệu, vai trò, giá trị ngưỡng hoặc trình tự sự kiện. Nó được tính là đã bao phủ yêu cầu 100%.

Nêu ít nhất năm phần cần làm rõ. Có thể vẫn dùng chỉ số “có ít nhất một liên kết ca” không, nếu có thì phải gắn giới hạn gì? Thêm nhiều ca giống nhau có giải quyết khoảng trống không?

### Bài tập 5 — Đọc MEASURE

Tính sai cấp, chờ trung bình đúng nhóm, số/tuổi chưa bắt đầu, số thiếu mốc và lỗi đầu vào. Nêu vì sao H05 không nằm trong mẫu số sai cấp, H02 vẫn sai dù đã sửa và H04 không được gán 0.

MEASURE có H04 thiếu mốc và H06 số tiền bằng 0. Có được nói T13 đã chạy hoặc T16 đã có tập mẫu số 0 chỉ từ hai dòng đó không? Phân biệt dữ liệu kỳ vọng với kết quả chạy.

### Bài tập 6 — Bản sửa và trạng thái mới

Đội báo P2 đã sửa T05 nhưng chưa có phép kiểm tra lại. Lập bảng giữ kết quả P1, trạng thái P2, ca cần xem tác động và điều kiện cập nhật R02.

Giả định sau đó toàn bộ bộ ca chính R02 đạt đủ bằng chứng trên P2 và phần bị ảnh hưởng được kiểm tra theo kế hoạch. R04, T13 và T16 vẫn chưa thay đổi. Có được công bố cả bảy yêu cầu đã đạt hoặc P2 sẵn sàng mọi phạm vi không?

### Bài tập 7 — Thay phạm vi làm tỷ lệ đẹp hơn

Một nhóm muốn xóa R02 khỏi mẫu số vì ca khó chưa đạt, tách R07 thành bốn yêu cầu nhỏ đã xanh và đánh dấu T16 không áp dụng vì chưa có dữ liệu. Không có quyết định nghiệp vụ hay phạm vi mới.

Giải thích từng vấn đề, đề xuất cách quản lý nếu thật sự cần phân rã hoặc đổi phạm vi. Nêu vì sao một tỷ lệ tăng sau đổi đơn vị đếm không tự là tiến bộ thực hiện.

### Bài tập 8 — Bản tóm tắt cho người quyết định

Viết đoạn không quá 150 từ cho SCOPE-01 tại T0. Phải có phạm vi, tỷ lệ hoặc số liệu đúng nghĩa, phần bắt buộc chưa đạt/chưa chứng minh, việc tiếp theo và giới hạn. Không tuyên bố đã phát hành, hoàn vốn hoặc giảm chờ từ bộ ca mô phỏng.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

100% có thể chỉ là 7/7 yêu cầu có liên kết thiết kế, không chứng minh thiết kế đủ hoặc đã xây đúng. 85,71% là 6/7 phần đáp ứng được đội báo đã cung cấp để kiểm tra, không phải đã chứng minh đạt. 92,86% là 13/14 ca đã chạy đạt, còn một thất bại, ba chưa chạy và một bị chặn trong tổng 18.

Không lấy trung bình ba số vì chúng đo các lớp và mẫu số khác nhau. Có thể viết: “Trong SCOPE-01, 7/7 có liên kết thiết kế và ca chính; tính đầy đủ còn cần đối chiếu điều kiện. Đội báo đã cung cấp phần đáp ứng cho 6/7 yêu cầu. Có 14/18 ca đã chạy, 13 đạt và một không đạt; còn thiếu phần kiểm chứng và chưa đủ căn cứ chấp nhận luồng.”

### Bài tập 2

1. Có ít nhất một ca: **7/7 = 100%**.
2. Có ít nhất một ca chạy: R01, R02, R03, R05, R06, R07: **6/7 ≈ 85,71%**.
3. Chạy hết bộ ca chính: R01, R02, R03, R07: **4/7 ≈ 57,14%**.
4. Toàn bộ bộ ca chính đạt: R01, R03, R07: **3/7 ≈ 42,86%**.
5. Trong sáu bắt buộc, toàn bộ bộ ca chính đạt là R01, R03: **2/6 ≈ 33,33%**.
6. Có **14/18 ≈ 77,78%** ca đã chạy; đạt trên đã chạy **13/14 ≈ 92,86%**; đạt trên toàn bộ **13/18 ≈ 72,22%**.

T09, T10, T13 chưa chạy; T16 bị chặn vì thiếu tập mẫu số 0 phù hợp. R02 chạy hết nhưng T05 không đạt nên chưa đáp ứng. Tỷ lệ chỉ nói về bộ đã lập trong phạm vi, chưa chứng minh toàn sản phẩm hoặc tính đầy đủ tuyệt đối.

### Bài tập 3

T05 không đáp ứng R02 vì phải trả lại thiếu chứng từ trước chọn/tạo cấp. Tạo rồi xóa vẫn sai thứ tự; trạng thái cuối không làm sự kiện trước đó biến mất. Giữ mã phiếu/lần gửi, đầu vào, phiên bản, trạng thái và dấu vết trình tự.

Cần điều tra/sửa cách thực hiện, kiểm tra lại T04/T05 và các nhánh hoặc dữ liệu/quyền bị ảnh hưởng theo kế hoạch. Không bù bằng ca khác đạt. Kết quả chưa đủ để chấp nhận luồng theo phạm vi hiện tại, chưa chứng minh sẵn sàng dùng thật. Người có thẩm quyền xem phương án tiếp theo, không tự đổi quy tắc cho khớp sản phẩm.

### Bài tập 4

Cần nội dung yêu cầu và điều kiện, đầu vào, vai trò/quyền, giá trị biên, trạng thái ban đầu, thao tác, kỳ vọng, sự kiện/dữ liệu cần đối chiếu, phạm vi kênh và phiên bản. Nếu chỉ có một mã, mức tối thiểu là có liên kết, chưa nói ca đủ rõ hoặc bao phủ đầy đủ.

Có thể dùng chỉ số liên kết để tìm yêu cầu hoàn toàn chưa có ca, nhưng phải đặt đúng tên và giới hạn. Không báo như đã thực thi hoặc đạt. Thêm nhiều ca trùng không bù cho thiếu ngưỡng, ngoại lệ, quyền hoặc điều kiện đầu vào. Chất lượng kỳ vọng cũng phải được đối chiếu về quy tắc đúng.

### Bài tập 5

H01–H04 là bốn phiếu đủ điều kiện đã giao; H02 sai lần đầu nên **1/4 = 25%**. H01 chờ 10 phút, H02 25 phút từ 09:05; trung bình hai phiếu có đủ mốc **17,5 phút**. H03 chưa bắt đầu, tuổi **50 phút**. H04 đã bắt đầu nhưng thiếu mốc. H05 là một lỗi giao thiếu chứng từ báo riêng; H06 chưa hợp lệ và chưa giao.

H05 chưa đủ điều kiện nên không vào mẫu số sai cấp. H02 được tính theo lần đầu dù đã sửa. H04 không có mốc để tính đúng, nhưng được xác nhận đã bắt đầu nên không xếp chưa bắt đầu hoặc gán 0.

MEASURE chỉ là bảng kỳ vọng độc lập, không phải kết quả P1. Có H04 không chứng minh T13 đã chạy. Số tiền H06 bằng 0 không làm mẫu số cả tập bằng 0 vì vẫn có bốn phiếu đủ điều kiện đã giao. T16 cần tập riêng và một lần chạy có bằng chứng. Mẫu không chứng minh cải thiện vận hành hoặc giờ lao động tiết kiệm.

### Bài tập 6

Giữ P1/T05 không đạt; P2 mới được thông báo sửa thì chờ kiểm chứng. Xem T04/T05, các ca số tiền và ngưỡng cùng phần quyền/dữ liệu/sự kiện thực sự bị ảnh hưởng. Chỉ cập nhật kết luận theo phiên bản, phạm vi và hiện vật sau kiểm tra; không xóa thất bại cũ.

Nếu R02 trên P2 đã có đủ bằng chứng, điều đó chỉ giải quyết trạng thái tương ứng của R02 và phạm vi đã kiểm tra. Không làm R04 hoặc T13/T16 thành đạt. Trước báo một tổng cho P2, còn phải xác định bằng chứng P1 nào được phép kế thừa theo phân tích tác động, phần nào cần chạy lại và điều kiện chất lượng/vận hành liên quan. Không công bố bảy yêu cầu đạt hoặc mọi phạm vi sẵn sàng từ việc sửa một lỗi.

### Bài tập 7

Xóa R02 không loại hành vi thiếu kiểm soát khỏi luồng thật; không có quyết định thu hẹp hợp lệ thì đó là đổi mẫu số để che lỗi. Tách R07 thay đơn vị đếm nhưng không tự tạo thêm giá trị hay bằng chứng mới. T16 thiếu dữ liệu là bị chặn, không tự ngoài phạm vi.

Nếu cần phân rã hoặc đổi tập, ghi lý do, ánh xạ mã/phiên bản, người có quyền, phạm vi mới, phần ngoài phạm vi được xử lý thế nào và ảnh hưởng tới bộ ca. Giữ báo cáo cũ/mới để biết thay đổi đến từ kết quả hay cách đếm. Điều kiện bắt buộc vẫn phải được giữ trong phạm vi thực tế; không dùng tỷ lệ đẹp thay quyết định.

### Bài tập 8

Một đoạn phù hợp:

> Tại T0, SCOPE-01 gồm bảy yêu cầu v1 của P1/TEST-1, ngoài phạm vi nhập tệp. Có 18 ca: 13 đạt, một không đạt, ba chưa chạy, một bị chặn; 13/14 ca đã chạy đạt. Chỉ R01, R03, R07 có toàn bộ bộ ca chính đã lập đạt. T05 vi phạm chứng từ trước tạo cấp; quyền, thiếu mốc và mẫu số 0 còn thiếu kiểm chứng. Cần sửa, chuẩn bị dữ liệu, hoàn tất ca và xem các điều kiện chất lượng/vận hành trước quyết định chấp nhận. Đây là kết quả mô phỏng, chưa chứng minh phát hành hay lợi ích thật.

## 18. Mẫu hồ sơ để mức hoàn thành có thể kiểm tra lại

Một báo cáo và sổ bằng chứng có thể dùng các phần sau:

| Phần | Nội dung tối thiểu |
|---|---|
| Tập tham chiếu | Mã/phiên bản yêu cầu, phạm vi, bản sản phẩm, môi trường, mốc chốt và phần ngoài |
| Điều kiện | Tiêu chí cụ thể, mức bắt buộc, nguồn quy tắc và người có quyền xác nhận |
| Truy vết | Thiết kế, phần thực hiện, ca và điều kiện được bao phủ |
| Kết quả | Đạt, không đạt, chưa chạy, bị chặn, chưa đủ bằng chứng; dữ liệu và hiện vật |
| Chỉ số | Tên đo đúng nghĩa, tử số, mẫu số, đơn vị, quy tắc tổng hợp và giới hạn |
| Phần chặn | Điều kiện bắt buộc sai/thiếu, tác động, người xử lý và bước cần làm |
| Cập nhật | Bản sửa, phân tích tác động, kết quả chạy lại, bằng chứng kế thừa và lịch sử |
| Quyết định tiếp | Chấp nhận khi đủ, bổ sung, sửa, hoãn hoặc xem phạm vi khác theo thẩm quyền |
| Đánh giá giá trị | Kế hoạch đo sử dụng, nền so sánh, chỉ số bảo vệ và phần chưa thể kết luận |

Không cần một công cụ phức tạp để giữ được những ý nghĩa này. Một bảng có mã và hiện vật rõ có thể hữu ích hơn một biểu đồ tổng luôn xanh. Ngược lại, công cụ nhiều trạng thái vẫn không giúp nếu các bên dùng “đạt”, “đã chạy” và “hoàn thành” với các nghĩa khác nhau.

Mức hoàn thành và độ bao phủ có ích khi chúng làm rõ điều gì đã được chứng minh, phần nào còn thiếu và quyết định nào được hỗ trợ. Khi BA giữ được phạm vi, mẫu số, quan hệ và bằng chứng, người ra quyết định có thể nhìn qua tỷ lệ tổng để thấy các kiểm soát, chất lượng và kết quả thật sự cần cho bước tiếp theo.
