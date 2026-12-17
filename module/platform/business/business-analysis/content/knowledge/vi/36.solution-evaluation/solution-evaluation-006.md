# Phân biệt hạn chế của giải pháp với hạn chế của môi trường tổ chức

Một quy trình vẫn chờ lâu sau khi có hệ thống mới có thể do phần mềm xử lý sai, dữ liệu người nhận chưa đúng, người duyệt phải ưu tiên công việc khác hoặc cách đo đang bỏ sót các phiếu chưa được bắt đầu. Chọn ngay một giải thích như “hệ thống kém” hoặc “người dùng không hợp tác” sẽ làm nhóm sửa sai chỗ và bỏ qua những điều kiện tạo ra kết quả.

BA cần xác định **giải pháp đang được đánh giá gồm những gì, điều kiện tổ chức nào ảnh hưởng đến nó và bằng chứng nào nối từng yếu tố với kết quả chưa đạt**. Mục tiêu là tìm hành động có căn cứ, đúng trách nhiệm và thẩm quyền. Phân loại hạn chế không phải cách chuyển lỗi sang nhóm khác hoặc bảo vệ một phương án đã chọn.

Bài học thuộc chương **Đánh giá giải pháp** của BUSINESS_ANALYSIS, kết nối quy trình, quy tắc, đặc tả, kiểm chứng và dữ liệu vận hành với quyết định cải thiện. Mọi tên hệ thống, tài liệu, nhóm, quan sát, số liệu và kết quả bổ sung dưới đây đều là **giả lập phục vụ học tập**. Không có nguyên nhân của một hệ thống thật được xác nhận, một thay đổi được triển khai hoặc một quyết định thực tế được ban hành trong bài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định ranh giới giải pháp theo phiên bản và phạm vi, thay vì mặc định giải pháp chỉ là phần mềm.
- Phân biệt sai so với yêu cầu, năng lực giải pháp còn thiếu, giới hạn tổ chức và vấn đề chất lượng phép đo.
- Nhận ra các trường hợp kết hợp, phụ thuộc hoặc chưa đủ bằng chứng để phân loại.
- Dùng dữ liệu vận hành, quan sát tác vụ, yêu cầu và nguồn tổ chức để kiểm tra giả thuyết nguyên nhân.
- Tách nơi phát hiện, nguyên nhân, chủ xử lý và quyền quyết định.
- Chọn phương án sửa sản phẩm, điều chỉnh điều kiện tổ chức hoặc kết hợp, với giới hạn và tiêu chí kiểm chứng.
- Ghi kết luận đủ cụ thể để hành động nhưng không vượt bằng chứng.

## 2. Xác định ranh giới trước khi phân loại

### 2.1. Giải pháp có thể rộng hơn ứng dụng

Một giải pháp có thể gồm phần mềm, dữ liệu/cấu hình, quy trình, biểu mẫu, vai trò, hướng dẫn và cách vận hành. Phạm vi thực tế phải được xác định từ hồ sơ đã thống nhất, không suy chỉ từ tên sản phẩm.

Nếu đào tạo, thiết kế quy trình hoặc chuẩn bị danh mục nằm trong gói bàn giao, hạn chế ở các phần đó có thể thuộc giải pháp được đánh giá. Không mặc định mọi điều liên quan con người đều là môi trường tổ chức bên ngoài giải pháp.

Ngược lại, một ứng dụng không tự có quyền đổi lịch phân công nhân sự, bỏ một cấp kiểm soát hoặc thay chính sách đang có hiệu lực. Những điều kiện này có thể ảnh hưởng mạnh đến giá trị của giải pháp nhưng cần người có thẩm quyền khác xem xét.

### 2.2. Ghi ranh giới thành những câu có thể kiểm tra

| Phần | Cần xác định | Vì sao ảnh hưởng kết luận? |
|---|---|---|
| Mục tiêu | Kết quả nào được kỳ vọng, ai nhận giá trị? | Biết điều gì chưa đạt và có đủ cơ sở gọi là hạn chế không |
| Gói giải pháp | Phiên bản phần mềm, cấu hình, dữ liệu, quy trình, hướng dẫn và hỗ trợ được bàn giao | Không bỏ một nghĩa vụ khỏi phân tích chỉ vì nó không là mã chương trình |
| Trách nhiệm tổ chức | Chính sách, lịch công việc, năng lực, chủ dữ liệu và người ra quyết định | Biết điều kiện nào giải pháp phụ thuộc và ai có quyền thay đổi |
| Ranh giới hệ thống | Nguồn, bên nhận, giao tiếp và tác động cuối | Không gán lỗi cho nơi chỉ đang nhìn thấy hậu quả |
| Thời gian/phạm vi sử dụng | Đơn vị, vai trò, kênh, dữ liệu và mốc đang xét | Một kết luận đúng cho bản thử chưa tự đúng cho mọi môi trường |
| Điểm chưa thống nhất | Yêu cầu, ngưỡng, ngoại lệ hoặc nguồn chưa rõ | Chưa thể tự đặt kỳ vọng để gọi phần thực thi là lỗi |

Một ranh giới được ghi rõ không có nghĩa mọi điều ngoài ranh giới đều có thể bỏ qua. Nếu điều kiện ngoài phạm vi khiến mục tiêu không khả thi, đó là đầu vào cần trình cho chủ mục tiêu và người có quyền quyết định phạm vi/nguồn lực.

### 2.3. Ranh giới có thể thay đổi, cần giữ phiên bản

Một chức năng quản lý lịch người duyệt chưa thuộc bản hiện tại có thể được đề nghị bổ sung. Khi được quyết định, nó trở thành nghĩa vụ của bản sau. Không viết lại lịch sử rằng bản trước đã cam kết chức năng đó, cũng không dùng “ngoài phạm vi cũ” để bác bỏ mọi nhu cầu mới.

Nếu gói thay đổi đã bao gồm việc cập nhật lịch và hướng dẫn nhưng chưa thực hiện đủ, không được tự thu hẹp giải pháp thành ứng dụng để kết luận sản phẩm đã hoàn tất. Cần đánh giá đúng đối tượng và nghĩa vụ đã nhận.

## 3. Các loại hạn chế cần phân biệt

| Loại | Dấu hiệu/câu hỏi | Hướng hành động có thể cần |
|---|---|---|
| Sai so với cơ sở có hiệu lực | Giải pháp có thực hiện khác yêu cầu/quy tắc đã xác nhận không? | Ghi phát hiện, sửa và kiểm chứng lại phần sai |
| Năng lực còn thiếu của giải pháp | Giải pháp đang hoạt động như thiết kế nhưng chưa đủ để tạo kết quả mong muốn trong bối cảnh sử dụng? | Làm rõ khoảng trống, lựa chọn bổ sung/đổi phạm vi, phân tích đánh đổi |
| Hạn chế hoặc điều kiện của tổ chức | Nguồn lực, lịch, quyền, dữ liệu, cơ chế bàn giao hoặc chính sách có ngăn kết quả không? | Người có quyền điều chỉnh điều kiện, hoặc xem lại mục tiêu/giải pháp phù hợp |
| Vấn đề đo lường/bằng chứng | Số liệu có thiếu, sai nghĩa, sai nhóm hoặc chưa đủ so sánh không? | Sửa định nghĩa/nguồn, đối soát và giữ giới hạn kết luận |
| Nguyên nhân kết hợp | Nhiều yếu tố ở các ranh giới cùng góp phần? | Có các công việc liên kết, chủ điều phối và kiểm chứng từng phần |
| Chưa xác định | Có quan sát vấn đề nhưng chưa có đủ dữ kiện nguồn hoặc kỳ vọng? | Thu dữ kiện có mục đích, ghi giả thuyết và người cần cung cấp |

Một giới hạn có thể hợp lệ. Cấp giám đốc bắt buộc với phiếu từ ngưỡng tiền có thể làm việc tổ chức hàng đợi cần nguồn lực phù hợp. Không tự gọi chính quy tắc đó là lỗi cần bỏ chỉ vì chờ tăng. Phải hiểu mục đích và thẩm quyền của điều kiện, rồi tìm lựa chọn trong giới hạn hoặc trình đúng đề nghị thay đổi nếu được phép.

Một công nghệ hoặc một nhóm có thể sở hữu cách khắc phục mà không là nguyên nhân gốc. Đội kỹ thuật có thể thêm kiểm tra dữ liệu để giảm hậu quả của nguồn nhập sai; điều đó không chứng minh toàn bộ sai lệch ban đầu do kỹ thuật. Chủ dữ liệu có thể sửa danh mục để hệ thống tiếp tục, nhưng không được dùng việc đó che một kiểm soát bắt buộc chưa có trong phần mềm.

## 4. Tách bốn câu hỏi thường bị gộp

1. **Vấn đề nhìn thấy ở đâu?** Ví dụ phiếu không xuất hiện trong danh sách người duyệt.
2. **Yếu tố nào tạo ra hoặc duy trì vấn đề?** Có thể là bộ lọc, quyền, dữ liệu đơn vị, lịch nguồn hoặc nhiều yếu tố.
3. **Ai có thể thực hiện biện pháp?** Có thể khác người cung cấp dữ kiện hoặc người quản lý nơi phát hiện.
4. **Ai có quyền chấp thuận đánh đổi hoặc thay đổi?** Không tự thuộc BA, người vận hành hay lập trình viên.

Đừng suy nguyên nhân từ màn hình nơi lỗi hiện. Đừng suy quyền quyết định từ khả năng sửa một trường dữ liệu. Một phân tích hữu ích ghi riêng bốn câu trả lời, cùng mức chắc chắn của từng phần.

### Ví dụ ngắn

Một tài khoản không mở được phiếu. Nếu ma trận quyền xác nhận nó phải được mở, điều tra có thể cho thấy tài khoản thử chưa được cấp đúng hoặc cơ chế thực thi quyền sai. Nếu chưa có ma trận quyền, chưa đủ cơ sở kết luận chính sách bị vi phạm; đây là điểm đầu vào cần làm rõ. Không tự nâng quyền rộng để làm ca chạy được rồi báo đã sửa nguyên nhân.

Nếu nhiều người thiếu thời gian thực hành vì lịch công việc chưa được bố trí, một khóa hướng dẫn bổ sung có thể chưa giải quyết điều kiện đó. Nếu hướng dẫn trong gói bàn giao lại không mô tả tác vụ cần thiết, cũng có hạn chế của giải pháp cần xử lý. Hai nhận định có thể cùng đúng.

## 5. Cơ sở nghiệp vụ cho tình huống xuyên suốt

Quy trình duyệt phiếu dùng đồng Việt Nam:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để đi tiếp.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chưa phải quyết định đã duyệt. Đúng cấp cũng chưa chứng minh một cá nhân cụ thể có quyền; chính sách danh tính, đơn vị, ủy quyền và hiệu lực cần nguồn có thẩm quyền riêng. Bài không tự suy ra các quyền đó từ số tiền.

0, số âm và 1,5 đồng không đi tiếp theo quy tắc. Phiếu 19.999.999 đồng thiếu chứng từ vẫn phải bổ sung trước chọn cấp. Đúng 20.000.000 đồng đủ chứng từ thuộc giám đốc. Dấu chấm tách hàng nghìn, 1,5 là số thập phân; cách chuẩn hóa chuỗi nhập phải được làm rõ theo kênh thực tế.

### Phạm vi giải pháp giả lập PH-SOLUTION 1.0

Giả định gói hiện tại gồm:

- Ứng dụng tiếp nhận, trả bổ sung, chọn cấp, phân công qua danh mục được cấp và hàng đợi.
- Quy tắc tiền/chứng từ/cấp đã được diễn đạt trong RQ-PH 1.0.
- Lịch sử phân công đầu, sửa, bắt đầu xem xét và dữ liệu báo cáo.
- Hướng dẫn các tác vụ và chuyển ngoại lệ cơ bản thuộc phạm vi đã chốt.

Trong mô hình, chủ quy trình/quản lý đơn vị chịu trách nhiệm lịch công việc và năng lực người duyệt; chủ danh mục chịu trách nhiệm dữ liệu được cấp cho ứng dụng. Bản hiện tại chưa cam kết tự phân bổ theo tải hoặc ca làm. Quyền/ngoại lệ vẫn phải có chính sách được xác nhận; không tự chuyển cấp thấp hơn để xử lý khi thiếu người.

Ranh giới này là **giả định để phân tích bài học**, không phải tình trạng một hợp đồng thật. Nếu hồ sơ thực tế có nghĩa vụ khác, phải đánh giá theo hồ sơ đó.

## 6. Đi từ kết quả chưa đạt đến giả thuyết có thể kiểm tra

Có thể dùng chuỗi:

    Kết quả/quan sát cụ thể
      → tiêu chí hoặc câu hỏi đang bị ảnh hưởng
      → các giải thích có thể có
      → dữ kiện phân biệt các giải thích
      → kiểm tra phù hợp
      → kết luận có phạm vi và hành động

Ví dụ “chờ lâu” cần làm rõ chờ từ lúc nào đến lúc nào, nhóm phiếu nào và có mục tiêu đã chốt chưa. Chưa có ngưỡng thì vẫn có thể điều tra trải nghiệm khó khăn, nhưng không tự gọi mọi thời lượng là vi phạm một cam kết thời gian.

Lập một vài giải thích cạnh tranh giúp tránh chỉ tìm dữ liệu phù hợp suy đoán đầu tiên. Không cần tạo một danh sách vô hạn. Chọn dữ kiện có khả năng làm thay đổi nhận định: đúng phiên bản, dữ kiện đầu vào, lịch sử, quyền, lịch công việc hoặc một phép thử cùng điều kiện.

### Bảng giả thuyết ban đầu

| Vấn đề | Khả năng phía giải pháp | Khả năng phía điều kiện tổ chức | Khả năng dữ liệu/đo |
|---|---|---|---|
| Một nhóm phiếu chưa được bắt đầu | Hàng đợi/bộ lọc khó tìm, phân công không phù hợp hoặc lỗi xử lý | Người nhận có công việc khác, thiếu năng lực/đầu mối hoặc bàn giao chưa rõ | Sự kiện bắt đầu chưa thu được, mốc chốt/nhóm sai |
| Chọn sai cấp | Điều kiện biên, thứ tự hoặc cấu hình thực thi sai | Quy tắc cung cấp mâu thuẫn hoặc cấu hình nguồn được quản lý không đúng | Báo cáo dùng cấp hiện tại/quy tắc khác thời điểm |
| Người lập nhập lại | Thiết kế/truyền dữ liệu chưa đủ | Quy trình song song, yêu cầu sổ khác hoặc trách nhiệm chưa thống nhất | Chưa đo công sức/đoạn công việc đang được nói tới |
| Không tin báo cáo | Công thức/nhãn/nguồn trong gói sai | Cách dùng số hoặc phạm vi trách nhiệm chưa rõ | Thiếu lịch sử, mẫu số, pending hoặc mốc hợp lệ |

Bảng chỉ có giả thuyết. Cần giữ nó ở trạng thái đó cho đến khi có nguồn và phép kiểm tra tương ứng; không biến việc xuất hiện ở một cột thành kết luận nguyên nhân.

## 7. Bộ EVAL-LIMIT-01: nhìn kết quả trước khi quy nguyên nhân

### 7.1. Dữ kiện vận hành giả lập

Nguồn xác nhận đúng **30 mã phiếu duy nhất** được gửi trong **[08:00, 09:00)** của ngày học tập 15/11/2027, UTC+7. Chốt quan sát lúc **10:00**, tính phút lịch. Bản gửi lại được nối về mã phiếu gốc, không tạo thêm đối tượng trong phép đếm.

- **24 phiếu** có tiền nguyên dương và đủ chứng từ, đã phân công lần đầu trong [08:00, 09:00).
- **Sáu phiếu** có tiền nguyên dương nhưng thiếu chứng từ suốt cửa sổ. Một phiếu trong nhóm này vẫn bị chọn/tạo cấp hoặc phân công, năm phiếu được trả bổ sung trước chọn cấp.
- Không có thay đổi tiền/chứng từ trong bộ gốc. Cấp đầu và mốc phân công đầu của nhóm 24 có nguồn đủ tin cậy.
- Trong nhóm 24, **16 phiếu đã bắt đầu và đủ mốc**, tổng chờ **480 phút**; **hai đã bắt đầu nhưng thiếu mốc** được xác nhận trạng thái từ nguồn riêng; **sáu chưa bắt đầu** tại 10:00.
- Có **hai phiếu sai cấp lần đầu rồi được sửa**, mã E07 và E12, thuộc nhóm 24; chúng không là hai phiếu bổ sung ngoài 24.

### 7.2. Công thức dùng trong bài

    Chờ = mốc thực sự bắt đầu xem xét − mốc phân công ban đầu

    Sai cấp ban đầu = số mã phiếu đủ điều kiện chọn sai cấp lần đầu
                       / số mã phiếu đủ điều kiện đã phân công lần đầu

Sửa cấp không xóa lỗi hoặc đặt lại chờ. Đếm theo mã phiếu duy nhất trong cùng nhóm/cửa sổ. Phiếu chưa đủ điều kiện vẫn phân công được báo riêng, không làm loãng mẫu số sai cấp. Mẫu số rỗng là chưa xác định, không tự là 0%.

Chưa bắt đầu thì báo số lượng/tuổi chờ đến mốc chốt. Đã bắt đầu nhưng thiếu mốc là thiếu dữ liệu, không phải pending hoặc không phút. Không dùng mốc hoàn tất hay tải nền danh sách thay bắt đầu. Thời gian bổ sung trước đủ điều kiện vào hàng đợi được đo riêng nếu muốn đánh giá cả hành trình.

### 7.3. Những điều số liệu cho biết

- Chờ trung bình của **16 phiếu đủ điều kiện đã bắt đầu và đủ mốc**: 480/16 = **30 phút**.
- Pending của nhóm đủ điều kiện: **6/24 = 25%**.
- Sai cấp ban đầu: **2/24 ≈ 8,33%**.
- Độ đầy đủ mốc nhóm đã bắt đầu: **16/(16 + 2) = 16/18 ≈ 88,89%**.
- Lỗi kiểm soát đầu vào: **một phiếu thiếu chứng từ vẫn bị chọn cấp/phân công**, báo riêng trong sáu phiếu thiếu.

Không lấy 30 làm mẫu số sai cấp hoặc 24 làm mẫu số độ đầy đủ mốc nhóm đã bắt đầu. Một số tổng có thể đúng phép chia nhưng sai nghĩa nghiệp vụ.

Sáu phiếu pending:

| Phiếu | Phân công đầu | Tuổi tại 10:00 | Thông tin điều tra sẽ được nêu ở mục 8 |
|---|---|---:|---|
| P21 | 08:10 | 110 phút | Phạm vi hiển thị hàng đợi |
| P22 | 08:15 | 105 phút | Lịch công việc/người nhận |
| P23 | 08:20 | 100 phút | Danh mục, lịch và cách xử lý ngoại lệ |
| P24 | 08:25 | 95 phút | Chưa đủ dữ kiện nguyên nhân |
| P25 | 08:30 | 90 phút | Chưa đủ dữ kiện nguyên nhân |
| P26 | 08:40 | 80 phút | Chưa đủ dữ kiện nguyên nhân |

Các mã P21–P26 là phần tử của nhóm 24. Tuổi lớn nhất 110 phút phù hợp cửa sổ và mốc đã cho. Không cộng sáu dòng thành sáu phiếu ngoài nhóm hoặc gán cho chúng thời gian chờ hoàn chỉnh.

Chưa có ngưỡng chờ, lượt trước hoặc điều kiện đối chiếu nên không nói giải pháp đã thất bại toàn bộ, đã cải thiện hoặc tạo một lượng tiết kiệm tài chính. Dữ liệu chỉ ra các vấn đề phải tìm hiểu và các vi phạm quy tắc rõ cần xử lý.

## 8. Sáu trường hợp kiểm tra để phân biệt ranh giới

Những nguồn và quan sát dưới đây là **dữ kiện giả lập được cho**, không phải kết quả kiểm tra do người học đã thực hiện. Chúng giúp luyện mức kết luận có thể đưa ra.

### 8.1. CASE-A — lỗi quy tắc có thể tái hiện trong phần thực thi

E07 có tiền đúng **20.000.000 đồng**, chứng từ đủ, cấp thực đầu là trưởng bộ phận. Dữ liệu gửi và cấu hình được ghi nhận đúng như cơ sở RQ-PH 1.0. Một phép kiểm tra có kiểm soát trên đúng bản/cấu hình cho kết quả lặp lại: 19.999.999 đồng chọn trưởng bộ phận, 20.000.000 đồng chọn trưởng bộ phận, 20.000.001 đồng chọn giám đốc.

Có đủ căn cứ kết luận phần thực thi hiện tại không đáp ứng quy tắc tại đúng ngưỡng trong các ca đã kiểm tra. Đây là hạn chế dạng lỗi của giải pháp trong ranh giới được nêu; không giải thích bằng việc người duyệt bận hoặc người lập thiếu đào tạo.

Chưa có bằng chứng mã chương trình, nên không khẳng định một toán tử cụ thể là nguyên nhân bên trong. Cần kỹ thuật tìm chỗ thực thi/cấu hình liên quan, sửa và kiểm chứng đúng phạm vi. Chưa biết E12 có cùng nguyên nhân; không gộp hai lần sai thành cùng một lỗi kỹ thuật chỉ vì đều chọn sai cấp.

Nếu ai đề nghị đổi quy tắc thành “trên 20 triệu” để khớp hành vi, đó là đổi dữ kiện bắt buộc của bài, không phải sửa lỗi. Giữ cấp giám đốc từ ngưỡng và xử lý phần không đáp ứng.

### 8.2. CASE-B — vấn đề tìm phiếu có bằng chứng ở thiết kế

Với P21, ma trận quyền đã được xác nhận cho tài khoản thử và phiếu thuộc phạm vi người nhận. Trong ca dựng lại trên bản tương ứng, mở bằng mã trực tiếp được nhưng danh sách mặc định không bao phủ phiếu. Bản mô tả đã xác nhận yêu cầu danh sách công việc mặc định phải bao phủ các phiếu thuộc trách nhiệm theo điều kiện này; bộ lọc của bản đang xét dùng thêm một điều kiện không có căn cứ và không hiển thị rõ phạm vi.

Đây là sai lệch có căn cứ giữa giải pháp và yêu cầu về hàng đợi trong ca kiểm tra. Cần sửa điều kiện/hiển thị và kiểm chứng cả đúng quyền/ngoài quyền. Không sửa bằng cách mở mọi phiếu cho mọi tài khoản.

P21 pending 110 phút là dữ kiện vận hành. Ca dựng lại chứng minh vấn đề khả năng tìm trong điều kiện thử, **chưa chứng minh nó là nguyên nhân duy nhất của toàn bộ 110 phút**, hoặc mọi pending đều do cùng bộ lọc. Muốn giải thích thời lượng thực còn cần bối cảnh và hành vi ở giai đoạn đó.

### 8.3. CASE-C — điều kiện lịch công việc có căn cứ, quyền điều chỉnh ở tổ chức

P22 được chọn đúng cấp, người nhận có quyền hợp lệ và thấy phiếu trên hàng đợi. Nguồn phân công/lịch được xác nhận cho biết người nhận được giao nhiệm vụ khác từ 08:00 đến 10:00, không có người thay thế được chỉ định. Phạm vi PH-SOLUTION 1.0 không có cam kết tự phân bổ theo ca hoặc tạo chính sách thay thế; ứng dụng thực hiện đúng danh mục được cấp trong ca.

Có căn cứ rằng cách tổ chức lịch và người thay thế là một điều kiện đang hạn chế khả năng bắt đầu công việc. Chủ quy trình/quản lý nguồn lực cần xem lịch, phân bổ, quy tắc người thay thế hoặc mục tiêu công việc. Chưa có cơ sở gọi người nhận không hợp tác, hoặc chuyển mặc định phiếu về cấp thấp hơn.

Đồng thời, kết quả này có thể cho thấy gói giải pháp cần năng lực bổ sung để phản ánh sự sẵn có hoặc ngoại lệ. Đó là một đề nghị phân tích nhu cầu/thiết kế, không tự là lỗi so với một chức năng chưa được cam kết. Nếu nhu cầu bổ sung được chấp thuận, ghi phạm vi/phiên bản mới và kiểm chứng.

Phân loại điều kiện tổ chức không có nghĩa đội giải pháp hết trách nhiệm phối hợp. Cần làm rõ giao tiếp danh mục, cảnh báo/ngoại lệ và công việc tiếp tục, nhưng không gán cho ứng dụng quyền tự quyết chính sách nhân sự.

### 8.4. CASE-D — dữ liệu tổ chức và kiểm soát giải pháp cùng có vấn đề

Với P23, danh mục nguồn đưa một người nhận có hiệu lực tài khoản nhưng lịch được xác nhận cho biết người đó không có mặt trong ca công việc liên quan. Quy tắc cập nhật danh mục theo lịch chưa được tổ chức thực hiện đủ. Đây là một phần điều kiện nguồn cần xử lý.

Riêng đặc tả PH-SOLUTION 1.0 còn yêu cầu: khi nguồn tích hợp trả kết quả rõ ràng **không có người nhận đáp ứng điều kiện được chỉ định**, hệ thống phải đưa phiếu vào ngoại lệ có đầu mối theo quy trình đã xác nhận, không báo phân công thành công. Bằng chứng của ca cho thấy nguồn đã trả đúng kết quả không có người nhận phù hợp nhưng ứng dụng vẫn ghi “đã phân công” cho người cũ.

Vì vậy có ít nhất hai phần cần phân tích/khắc phục: quản lý dữ liệu/lịch ở nguồn và hành vi giải pháp không đáp ứng đường ngoại lệ đã được yêu cầu. Không chọn một nhãn duy nhất để chỉ giao việc cho nguồn hoặc chỉ sửa giao diện.

Kỳ vọng không có người nhận phù hợp phải được căn cứ từ chính sách/đặc tả đã giả định ở ca này. Nó không được suy ra tự động cho mọi dự án. Người có quyền về ngoại lệ xác nhận trạng thái/trách nhiệm, chủ dữ liệu xử lý nguồn, kỹ thuật sửa đường thực thi, kiểm thử kiểm chứng cả từng phần và luồng phối hợp.

### 8.5. CASE-E — giới hạn sử dụng số liệu có thể nằm ở phép đo và quản trị

Một báo cáo trong gói giải pháp ghi “0% sai cấp ban đầu” vì chỉ đọc cấp hiện tại. Cùng tập 24/mốc 10:00 có E07 và E12 sai lần đầu rồi sửa. Theo định nghĩa, phải là 2/24 ≈ 8,33%.

Đây là lỗi ngữ nghĩa/công thức trong phần báo cáo thuộc giải pháp. Cần sửa nguồn/cách tính hoặc tách chỉ số cấp hiện tại với tên đúng. Không dùng lời nhắc “hãy tin số liệu” để thay sửa phép đo.

Ngoài ra, nếu tổ chức muốn dùng thời gian chờ để đánh giá một cá nhân, cần xác định phạm vi trách nhiệm, phụ thuộc, quyền và mục đích theo cơ chế có thẩm quyền. Công thức đúng chưa tự cho phép quy mọi chờ cho người nhận. Bài chưa cung cấp một chính sách đánh giá như vậy; đó là điểm quản trị cần làm rõ, không tự khẳng định đã có hành vi sử dụng sai.

Sửa báo cáo từ 0% lên 8,33% làm dữ liệu nhìn đúng lịch sử hơn; không có nghĩa vừa phát sinh thêm hai lỗi sau khi sửa báo cáo. Phân biệt thay đổi phép đo với thay đổi thực tế.

### 8.6. CASE-F — chưa đủ bằng chứng là một kết luận hợp lệ

P24/P25/P26 còn pending, nhưng đề chưa cung cấp bối cảnh người nhận, quyền, lịch công việc, khả năng tìm hoặc phụ thuộc. Hai phiếu đã bắt đầu thiếu mốc cũng chưa có dữ kiện để biết lỗi ghi sự kiện, trích xuất hay nguồn khác.

Không dùng CASE-A đến CASE-E để tự điền nguyên nhân cho chúng. Có thể đặt câu hỏi và chọn dữ kiện cần phân biệt, nhưng trạng thái hiện tại là chưa xác định nguyên nhân/thiếu bằng chứng cho phần đó.

Mức không chắc chắn có thể ảnh hưởng quyết định sử dụng hoặc mở rộng. Người có trách nhiệm cần biết phần nào chưa được giải thích, không chỉ một tỷ lệ nguyên nhân đã phân loại. Nếu phải hành động để bảo vệ công việc đang chờ, thực hiện trong đúng quyền và giữ dữ liệu để tiếp tục điều tra.

## 9. Lập bảng kết luận theo từng yếu tố và mức bằng chứng

| Trường hợp | Phần hạn chế có căn cứ | Ranh giới theo giả định bài | Kết luận chưa được suy rộng |
|---|---|---|---|
| E07 tại ngưỡng | Cấp thực không đáp ứng quy tắc, tái hiện trên bản/cấu hình | Giải pháp — thực thi quy tắc | Nguyên nhân mã cụ thể, E12 cùng nguyên nhân hoặc mọi phiếu đều sai |
| P21 | Danh sách mặc định không đáp ứng điều kiện bao phủ đã xác nhận | Giải pháp — hàng đợi/thiết kế | Nguyên nhân duy nhất của 110 phút hoặc mọi pending |
| P22 | Lịch khác việc và không có người thay thế | Điều kiện tổ chức, có thể tạo nhu cầu bổ sung giải pháp | Cá nhân không hợp tác hoặc phần mềm đã vi phạm chức năng tự chia ca chưa có |
| P23 | Nguồn quản lý lịch/danh mục chưa đủ; ứng dụng còn vi phạm ngoại lệ đã yêu cầu | Kết hợp nhiều phần | Sửa một phía tự làm mọi điều kiện đạt |
| Báo cáo | Lấy cấp hiện tại cho chỉ số ban đầu | Giải pháp/đo lường | Lỗi vận hành vừa tăng sau sửa công thức hoặc mọi báo cáo đều sai |
| P24–P26 và hai mốc thiếu | Chưa đủ dữ kiện về nguyên nhân | Chưa xác định | Gán nguyên nhân theo số đông hoặc theo nơi phát hiện |

Bảng phân loại theo yếu tố, không phải bảng phân bổ phần trăm nguyên nhân. P23 có hai yếu tố, còn P21 có cả vấn đề thiết kế đã xác nhận và phần thời lượng chưa giải thích hết. Không cộng các dòng hoặc số yếu tố thành tỷ lệ 100% của nguyên nhân pending.

Một hạn chế tổ chức cũng có thể được khắc phục bằng kết hợp quy trình, dữ liệu và công cụ. Tên loại không quyết định trước biện pháp; nó làm rõ nghĩa vụ và thẩm quyền để các bên phối hợp đúng.

## 10. Kiểm tra giả thuyết bằng cách so điều kiện có ý nghĩa

### 10.1. Chọn phép kiểm tra làm thay đổi nhận định

Không phải cứ thu thêm nhiều dữ liệu là phân tích tốt hơn. Chọn dữ kiện có thể phân biệt các giải thích đang xét:

| Câu hỏi cần phân biệt | Phép kiểm tra có thể dùng | Giới hạn cần giữ |
|---|---|---|
| Sai quy tắc hay sai dữ kiện đầu vào? | Đối chiếu tiền/chứng từ/quy tắc ở lần đầu với cấp thực; thử ca có kiểm soát trên đúng bản | Một phép thử chưa xác định nguyên nhân bên trong hoặc mọi trường hợp lịch sử |
| Không có quyền hay không tìm được do danh sách? | Ma trận quyền, mở theo mã và đi qua danh sách trên dữ liệu/tài khoản xác định | Có quyền mở trực tiếp không nghĩa mọi cách tìm đã đáp ứng tác vụ |
| Thiếu người xử lý hay ứng dụng không phân công được? | Lịch/hiệu lực người nhận, phản hồi nguồn, trạng thái phân công và đầu mối thực tế | Lịch có người không chứng minh họ có đủ năng lực xử lý mọi tải |
| Chờ thật hay thiếu mốc? | Nguồn hành vi bắt đầu có thẩm quyền, lịch sử thu/trích và dữ liệu đối soát | Không có log không tự là chưa bắt đầu; không bịa mốc để đủ |
| Nhập lại do thiết kế hay yêu cầu tổ chức? | Trường/nguồn/luồng, người dùng đi qua ca và căn cứ yêu cầu sử dụng dữ liệu | Quan sát thao tác chưa đủ để bỏ mọi trường trùng tên nhưng khác nghĩa |

Một phép thử có thể dùng dữ liệu thử để kiểm tra hành vi. Khi giải thích kết quả vận hành lịch sử, còn cần đúng dữ kiện và bối cảnh thời điểm đó. Giữ hai loại bằng chứng riêng, không gọi việc tái hiện sau này là chứng minh toàn bộ hành vi của một người trước đó.

### 10.2. Một chuỗi giải thích nhiều yếu tố

Với P23 có thể biểu diễn giả thuyết và phần đã có bằng chứng:

    Quản lý lịch/danh mục chưa phù hợp
        → nguồn không tìm được người nhận đáp ứng điều kiện
        → ứng dụng vẫn báo phân công thành công trái đặc tả
        → người dùng/điều phối có thể không nhận biết đúng ngoại lệ
        → công việc chưa được bắt đầu

Hai mắt đầu liên quan lịch/danh mục và phản hồi nguồn đã có bằng chứng trong ca; mắt ứng dụng báo thành công cũng đã được quan sát. Quan hệ tiếp theo về người dùng nhận biết và toàn bộ thời gian chờ còn phải kiểm tra. Sơ đồ không làm tất cả mũi tên trở thành quan hệ nhân quả đã chứng minh.

Cách ghi này giúp chỉ ra cả sửa nguồn và sửa đường ngoại lệ. Nếu chỉ yêu cầu đội danh mục đổi người nhận, lỗi ứng dụng có thể lặp khi nguồn lại không có người phù hợp. Nếu chỉ sửa thông báo, thiếu người có điều kiện làm việc vẫn còn.

### 10.3. Dùng trường hợp khác biệt để thử giải thích

Có thể tìm một phiếu cùng cấp/đơn vị nhìn thấy và bắt đầu thuận lợi để xem khác gì với P21, hoặc một ca nguồn không có người phù hợp nhưng ứng dụng xử lý đúng ngoại lệ trên bản khác. Phải ghi cách chọn, điều kiện, phiên bản và phạm vi; không tự suy chỉ một khác biệt là nguyên nhân.

Không so hai đơn vị chỉ bằng trung bình nếu tải, loại phiếu, nguồn lực và độ đầy đủ mốc khác nhau. Không tự lấy một nhóm được hỗ trợ đặc biệt làm đối chứng tương đương cho nhóm còn lại. Nếu điều kiện không tương đương, dữ liệu vẫn có thể gợi ý câu hỏi, nhưng kết luận cần đúng mức.

### 10.4. Phỏng vấn bổ sung cho dữ kiện, không thay quy tắc

Người dùng giải thích họ tìm phiếu, nhận việc, sử dụng báo cáo và xử lý phụ thuộc ra sao. Chủ quy trình giải thích phân công, mục đích kiểm soát và giới hạn quyền. Kỹ thuật/dữ liệu giải thích nguồn, đường xử lý và cách thu mốc.

Giữ điều trực tiếp quan sát, lời kể và giả thuyết riêng. Nếu người dùng nói “do hệ thống”, hỏi tình huống cụ thể. Nếu kỹ thuật nói “do dữ liệu nguồn”, hỏi đầu vào, kiểm soát đã cam kết và bằng chứng phản hồi. Không dùng chức danh hoặc số người đồng ý để chọn sự thật.

## 11. Chọn biện pháp theo yếu tố cần thay đổi

Phân loại không chỉ để báo cáo. Mỗi kết luận nên dẫn đến một đầu ra có thể kiểm chứng, trong quyền của người có trách nhiệm.

| Yếu tố | Hướng biện pháp có căn cứ | Điều cần kiểm chứng |
|---|---|---|
| E07 thực thi sai tại ngưỡng | Sửa phần thực thi/cấu hình không đáp ứng cơ sở hiện hành | Dưới/đúng/trên biên, tác động cấp thực và các nhánh bị ảnh hưởng |
| P21 danh sách không đủ theo yêu cầu | Sửa bộ lọc/cách hiển thị phạm vi trong giới hạn quyền | Người được quyền tìm được phiếu; ngoài quyền không thấy/thao tác vượt phạm vi |
| P22 lịch/người thay thế | Chủ tổ chức công việc xác nhận năng lực, lịch, đầu mối hoặc cơ chế thay thế đúng quyền | Có người tiếp nhận theo quy tắc, công việc có thể tiếp tục, ngoại lệ không bị bỏ quên |
| P23 nhiều yếu tố | Sửa quản lý nguồn và đường ngoại lệ, có chủ điều phối liên kết | Từng phần đạt tiêu chí và luồng hai bên khi nguồn vẫn không có người phù hợp |
| Báo cáo sai chỉ số | Sửa công thức/nguồn/nhãn theo mục đích, giữ lịch sử | Cùng nhóm/mốc ra 8,33% ban đầu, dữ liệu hiện tại được đặt tên riêng |
| Thiếu mốc | Xác định nguồn/đường thu bị thiếu và khả năng khôi phục có căn cứ | Đủ mốc mới theo nghĩa đúng; dữ liệu cũ không khôi phục được vẫn báo thiếu |
| Năng lực bổ sung chưa cam kết | Phân tích nhu cầu và lựa chọn thiết kế/chi phí/trách nhiệm | Đề nghị được quyết định đúng quyền, có tiêu chí và bằng chứng trước khi nhận là đã đáp ứng |

### 11.1. Bản sửa lỗi, cải tiến và thay đổi tổ chức có cách xác nhận khác nhau

Với lỗi đã có kỳ vọng, giữ cơ sở và sửa phần không đáp ứng. Với năng lực mới, xác nhận nhu cầu/phạm vi và đánh đổi trước khi thêm nghĩa vụ. Với thay đổi tổ chức, cần người có quyền đối với lịch, phân công, chính sách hoặc nguồn lực; đội phần mềm không tự quyết thay.

Các công việc có thể cùng nằm trong một chương trình cải thiện nhưng cần trạng thái, tiêu chí và người xác nhận riêng. Người xử lý một việc báo xong không tự làm mọi yếu tố trong chuỗi đã được giải quyết.

### 11.2. Không hạ chất lượng để làm kết quả dễ đạt

Nếu cấp giám đốc đang thiếu nguồn lực, không tự chọn trưởng bộ phận cho phiếu từ 20.000.000 đồng. Nếu bước chứng từ gây khó, không tự chọn cấp trước rồi bổ sung sau. Nếu dữ liệu chờ khó lấy, không dùng mốc cập nhật gần nhất để tạo số thuận lợi.

Có thể cải thiện thao tác, thông tin, điều phối và cách tổ chức trong phạm vi được phép. Nếu thật sự muốn đổi một điều bắt buộc của dự án, phải có căn cứ, đúng quyền và phiên bản; trong bài giữ nguyên dữ kiện đã được cung cấp.

### 11.3. Đánh giá phương án bằng hậu quả và tính khả thi

Với một khoảng trống như chưa phản ánh lịch người nhận, có thể xem các lựa chọn: cập nhật danh mục theo lịch qua quy trình, bổ sung kiểm tra sự sẵn có, có đầu mối ngoại lệ hoặc đổi cách phân bổ công việc trong quyền. Không mặc định tự động hóa luôn tốt hơn thủ công, hoặc một hướng dẫn là đủ.

Cần xét dữ liệu nguồn, quyền, mức công sức, chi phí, tải hỗ trợ, tốc độ quyết định và khả năng duy trì. Chi phí/thời hạn chưa có thì ghi cần ước tính và người cung cấp; không tự cho một con số chính xác để xếp hạng.

## 12. Lập hồ sơ hành động và quyết định có phạm vi

Một dòng hành động có thể dùng các trường:

| Trường | Nội dung |
|---|---|
| Quan sát/mục tiêu | Kết quả cụ thể đang bị ảnh hưởng và nghĩa cần bảo vệ |
| Căn cứ | Yêu cầu/quy tắc, ranh giới/phiên bản và bằng chứng |
| Loại kết luận | Lỗi, thiếu năng lực, điều kiện tổ chức, đo lường, kết hợp hoặc chưa xác định |
| Yếu tố đã xác nhận | Dữ kiện nào đủ bằng chứng, điều nào còn là giả thuyết |
| Đầu ra cần có | Sửa, làm rõ, quyết định, thay dữ liệu/quy trình hoặc thu thêm bằng chứng |
| Chủ xử lý | Người đã nhận việc trong phạm vi quyền, nhóm phối hợp và phụ thuộc |
| Kiểm chứng | Ca/nguồn, kết quả kỳ vọng, phạm vi hồi quy hoặc đánh giá tổ chức |
| Hạn/điểm giữ | Thời hạn có múi giờ, hoạt động liên quan chưa được phép khi chưa đủ |
| Người xác nhận | Kiểm chứng phần chuyên môn và quyết định nghiệp vụ/sử dụng trong từng quyền |
| Giới hạn/lịch sử | Điều không suy ra, dữ liệu cũ, phiên bản và lần xem xét lại |

### Mẫu hành động liên kết cho P23

> Chủ danh mục/lịch cung cấp dữ kiện đúng hiệu lực và cách duy trì nguồn theo quy tắc đã xác nhận. Đầu mối kỹ thuật sửa đường xử lý kết quả không có người nhận phù hợp để đưa về ngoại lệ đúng nghĩa, không báo phân công thành công. Kiểm thử xác nhận cả nguồn có người phù hợp và nguồn không có, đồng thời kiểm tra lịch sử/mã phiếu. Chủ quy trình xác nhận đầu mối tiếp nhận ngoại lệ và phạm vi quyền. BA giữ liên kết các việc và điểm chưa biết. Người nhận cụ thể, hạn và quyết định áp dụng chưa được cung cấp trong đề nên còn chờ phân công/xác nhận.

Mẫu không tự nói mọi việc đã hoàn tất hoặc đầu mối cụ thể đã tiếp nhận. Kết quả kiểm chứng chỉ cho phần, bản và điều kiện được thử; người có quyền quyết định bước sử dụng riêng nếu cần.

### Quyết định và nguyên nhân là hai điều khác nhau

Có thể có đủ lý do bảo vệ công việc ngay dù nguyên nhân chưa hoàn toàn rõ, chẳng hạn giao đầu mối kiểm tra một phiếu pending trong phạm vi quyền. Ghi rõ đó là hành động giảm hậu quả/thu dữ kiện, không tuyên bố đã xác nhận nguyên nhân.

Ngược lại, xác định một lỗi không tự tạo quyền triển khai bản sửa, đổi lịch nhân sự hoặc xử lý dữ liệu tài chính. Hồ sơ cần đi qua đúng quyết định về hành động, với bằng chứng và giới hạn phù hợp.

## 13. Theo dõi sau can thiệp và tránh nhận nhầm cải thiện

### 13.1. Tách ba lớp kết quả

1. **Biện pháp đã hoàn tất:** mã/chức năng, danh mục, lịch hoặc hướng dẫn đã được cập nhật trên phiên bản/mốc nào.
2. **Điều kiện/tác vụ đã được kiểm chứng:** người phù hợp thấy phiếu, ngoại lệ có đầu mối, quy tắc biên đúng và dữ liệu đo đủ trong các ca.
3. **Kết quả vận hành:** nhóm phiếu mới có chờ, pending, sai cấp và dữ liệu thiếu như thế nào trong điều kiện được quan sát.

Có kết quả ở lớp đầu chưa tự chứng minh lớp sau. Một danh mục được cập nhật không bảo đảm mọi ca làm đều có năng lực đủ. Một bộ lọc được sửa không chứng minh mọi pending đã bắt đầu. Công thức báo cáo đúng không tự giảm lỗi nghiệp vụ.

### 13.2. Phép đo cần giữ cùng nghĩa

Nếu so trước–sau, giữ định nghĩa, nhóm/mốc, chất lượng dữ liệu và ghi các thay đổi đồng thời. EVAL-LIMIT-01 có 16/18 phiếu đã bắt đầu đủ mốc; một lượt sau đủ 100% có thể làm nhóm trung bình thay đổi. Không bỏ phần dữ liệu thiếu của lượt cũ khỏi kết luận để so số có vẻ sạch.

Nếu cùng lúc sửa quy tắc, đổi lịch và tăng nguồn lực, chưa có dữ kiện chia mức cải thiện cho từng biện pháp. Có thể xem chúng như một gói thay đổi trong phạm vi đánh giá, ghi giả định và tìm bằng chứng về từng cơ chế khi cần. Không chia tùy ý 60% do phần mềm, 40% do tổ chức.

Không có lượt sau trong dữ kiện bài, nên chưa được viết các biện pháp đã hiệu quả hoặc đã tạo lợi ích tài chính. Cần dữ liệu mới và cách diễn giải phù hợp quyết định đang được xem xét.

### 13.3. Dữ liệu tốt hơn có thể làm chỉ số trông xấu hơn

Sau sửa báo cáo, tỷ lệ sai cấp nhìn thấy từ 0% thành 8,33% có thể chỉ là khôi phục đúng lịch sử. Sau có thêm mốc, trung bình có thể tăng hoặc giảm tùy thời lượng bị thiếu. Giữ nguồn/phiên bản và giải thích thay đổi phép đo, không nhận nó thành thay đổi thực tế của quy trình.

Nếu khôi phục mốc bằng nguồn đáng tin, ghi bản hiệu chỉnh cho mốc cũ. Nếu người dùng thật sự bắt đầu sau mốc chốt, ghi lượt mới. Không lấy giờ nhận dữ liệu hoặc giờ sửa làm mốc nghiệp vụ cũ.

## 14. Áp dụng cách phân biệt cho các ca độc lập

### Hoàn tiền: hạn chế giải pháp có thể kết hợp chính sách thử lại

Dữ kiện: đơn hàng **900.000 đồng**, hai lần hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng. Giả định RF-01/RF-02 là hai ý định hợp lệ riêng; bản gửi lại vẫn cùng RF-02/cùng nội dung, cả hai hoàn tất đúng một lần, không có phí/điều chỉnh khác.

Tổng đúng **500.000 đồng**, còn **400.000 đồng**. Nếu tính bản gửi lại thành khoản mới, tổng sai **700.000 đồng**, còn **200.000 đồng**. Kiểm tra không vượt tổng đơn vẫn cho qua số sai đó, nên chưa đủ ngăn tác động/đếm lặp.

Muốn phân loại vấn đề phải biết cam kết nhận dạng và kết quả cuối. Nếu giải pháp đã cam kết cùng ý định không tạo thêm tác động mà thực tế lại có hai giao dịch cuối, cần điều tra lỗi trong phạm vi cam kết. Nếu quy trình hỗ trợ tự tạo mã ý định mới sau timeout, cũng cần xem hướng dẫn, quyền và trách nhiệm tổ chức; nếu hướng dẫn nằm trong gói bàn giao thì phần đó còn thuộc giải pháp.

Timeout không chứng minh chưa hoàn. Không quy hai tác động từ hai dòng báo cáo nếu chúng cùng nối về một kết quả cuối; có thể chỉ là lỗi cấp hạt/phép nối. Cần mã ý định, lần gửi, giao dịch cuối và nguồn tài chính. Chưa có năng lực/giới hạn đối tác thì ghi phụ thuộc còn thiếu, không khẳng định một API thật hỗ trợ mọi cách bảo vệ.

### Giao hàng: phụ thuộc ngoài hệ thống chưa làm hết trách nhiệm phối hợp

Với sự kiện API đến khác thứ tự, gửi trùng hoặc chưa thấy, cần mã vận đơn/mã sự kiện trong namespace và hợp đồng đã chốt, cùng nguồn kỳ vọng độc lập. Một bản trùng có thể che một sự kiện thiếu nếu chỉ đếm tổng dòng.

Chưa nhận sự kiện có thể do nhiều đoạn; đã nhận nhưng xử lý lỗi là tầng khác. Phải nối bằng chứng gửi/nhận/áp dụng theo mốc trước khi phân loại. Nếu hợp đồng cho phép đến khác thứ tự mà bên nhận vẫn lấy bản đến cuối ghi đè sai trạng thái, đó có thể là lỗi giải pháp; nếu chưa có nghĩa thứ tự/đính chính được thống nhất, cần làm rõ cơ sở trước.

Không tự gọi sự kiện chưa thấy là mất vĩnh viễn hoặc lỗi đối tác. Nếu bên ngoài chưa cung cấp một năng lực cần thiết, đánh giá lại yêu cầu/phương án và trách nhiệm; không cam kết kết quả vượt khả năng chỉ bằng một sơ đồ thuận lợi.

### Giữ các tập tình huống tách biệt

Các ca trên không dùng cấp duyệt 20.000.000 đồng của phiếu để đặt chính sách hoàn tiền và không thêm đối tượng vào mẫu số 24. Fit-Gap so sánh hai phương án CRM, lựa chọn nhà cung cấp dùng ba hồ sơ độc lập và loại bên chưa chứng minh đủ điều kiện trước chấm điểm. Điểm chọn/đánh giá hồ sơ chưa là kết quả vận hành hoặc căn cứ xác định nguyên nhân một hạn chế sau triển khai.

## 15. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu nằm ở mục 16. Dùng đúng EVAL-LIMIT-01 và CASE-A đến CASE-F; các nhánh giả lập mới không tự thay dữ kiện gốc.

### A. Ghi ranh giới trước khi phân loại

Một báo cáo nháp ghi:

> Giải pháp là phần mềm, mọi vấn đề người dùng hoặc danh mục đều thuộc tổ chức. Hệ thống có màn hình hàng đợi nên đã xong nghĩa vụ. Chờ lâu chắc do người nhận không chịu làm. Nếu cần chia theo lịch thì cứ yêu cầu kỹ thuật tự chọn người thay thế. Báo cáo không có lỗi vì hiện mọi cấp đều đã sửa đúng.

Hãy chỉ ra các suy luận chưa có căn cứ. Viết lại ranh giới PH-SOLUTION 1.0, nghĩa vụ đã có và những điều cần người có quyền xác nhận. Nêu lý do phải tách nơi phát hiện, nguyên nhân, người xử lý và quyền quyết định.

Không tự bổ sung một thẩm quyền nhân sự/quyền duyệt hoặc thu hẹp gói bàn giao khác dữ kiện để làm kết luận thuận tiện.

### B. Tính và diễn giải kết quả quan sát

Dùng 30 phiếu tiếp nhận, 24 đủ điều kiện, 16 đủ mốc/tổng chờ 480 phút, hai đã bắt đầu thiếu mốc, sáu pending và hai sai cấp ban đầu.

1. Tính trung bình chờ, tỷ lệ pending, sai cấp ban đầu và độ đầy đủ mốc.
2. Lỗi phân công khi thiếu chứng từ được báo ở đâu? Vì sao không dùng mẫu số 30 cho sai cấp ban đầu?
3. Sáu pending có tuổi nào, số trung bình 30 phút có mô tả họ không?
4. Có thể xác định bao nhiêu phần trăm chờ do phần mềm, tổ chức hoặc chất lượng dữ liệu không?
5. Nêu điều cần thêm trước khi kết luận đạt mục tiêu chờ, cải thiện hoặc có giá trị tài chính.

### C. Phân loại các trường hợp theo bằng chứng

Với E07, P21, P22, P23, báo cáo và P24–P26:

- Ghi quan sát, cơ sở, phần hạn chế có bằng chứng và ranh giới tương ứng.
- Nêu kết luận nào không được suy rộng.
- Xác định dữ kiện/đầu ra cần thêm, chủ xử lý theo vai trò và người có quyền xác nhận.
- Phân biệt việc sửa một lỗi đã rõ với đề nghị bổ sung năng lực mới.

Yêu cầu riêng: có được gán E12 cùng nguyên nhân E07, hoặc P24–P26 cùng nguyên nhân P21/P22 không? Một trường hợp có hai yếu tố như P23 có thể chỉ giao việc cho một bên rồi coi đã giải quyết toàn bộ không?

### D. Chọn phép kiểm tra làm thay đổi nhận định

Một nhóm nói “mọi phiếu không thấy là do quyền”, nhóm khác nói “do người dùng không dùng bộ lọc”. Chưa có ma trận quyền, mã trường hợp hoặc ca tái hiện.

Hãy viết ba hoặc bốn câu hỏi/đầu vào để phân biệt hai giả thuyết, cùng một kế hoạch kiểm tra có phạm vi. Nêu kết luận hiện tại, điều cần làm rõ và hành động không nên tự áp dụng như nâng quyền mọi người hoặc bỏ mọi bộ lọc.

Thêm nhánh: sau khi có quyền hợp lệ, ca thử mở bằng mã được nhưng danh sách chưa có phiếu. Điều đó xác nhận đến đâu, còn gì chưa đủ về nguyên nhân chờ vận hành?

### E. Viết kế hoạch kết hợp cho P23

Lập hai hoặc nhiều công việc liên kết, gồm quản lý nguồn danh mục/lịch, đường xử lý ngoại lệ và kiểm chứng luồng chung. Mỗi việc cần đầu ra, chủ trách nhiệm theo vai trò, tiêu chí, bằng chứng và điều kiện đóng.

Người nhận/hạn chưa được cung cấp thì ghi chờ phân công/xác nhận. Nêu ai điều phối đến kết quả chung, ai xác nhận nghĩa nghiệp vụ và ai quyết định áp dụng trong cơ chế thực tế; không tự ghi đã được phép thay đổi môi trường hoặc chuyển xuống cấp thấp hơn.

### F. Sửa kết luận trước–sau quá mức

Một nhánh báo cáo giả lập chỉ cho biết sau khi sửa công thức, số sai cấp hiển thị từ 0% thành 8,33%. Cùng lúc có đề xuất sửa bộ lọc, đổi lịch và tăng nguồn lực nhưng chưa có dữ kiện chúng được thực hiện hoặc có kết quả vận hành mới.

Một người kết luận:

> Sửa báo cáo làm lỗi tăng. Cần quay lại cách cũ. Các biện pháp còn lại chắc giảm chờ 50%, trong đó 30% nhờ phần mềm, 20% nhờ tổ chức. Khi mọi đầu việc báo hoàn thành thì tự động xem mục tiêu đã đạt và mở toàn hệ thống.

Hãy viết lại điều đã biết, điều chưa biết, cách kiểm chứng và quyền quyết định. Tách thay đổi chất lượng phép đo, hoàn tất biện pháp, tác vụ được kiểm chứng và kết quả vận hành.

### G. Áp dụng cho ca độc lập

**Hoàn tiền:** theo giả định ở mục 14, đơn 900.000 đồng có RF-01 300.000 đồng và RF-02 200.000 đồng, bản gửi lại cùng RF-02, hai ý định hoàn thành đúng một lần, không điều chỉnh khác. Bảng lần truyền có ba dòng; người vận hành nói đối tác chắc chắn đã hoàn 700.000 đồng và yêu cầu tự thu lại 200.000 đồng.

Tính số đúng và nêu bằng chứng cần để phân loại đếm lặp báo cáo, tác động lặp thật hoặc kết quả chưa biết. Có được tự tạo tác động bù không?

**Giao hàng:** một vận đơn có nguồn kỳ vọng S1/S2/S3. Tại 08:35 bên nhận có S1 và hai bản S3 cùng nội dung; S2 đến 08:40. Giả định khóa sự kiện ổn định/duy nhất trong vận đơn, danh mục đầy đủ, các mốc cùng ngày/múi giờ.

Tính số bản nhận/sự kiện duy nhất/thiếu tại 08:35 và lượt sau. Nêu điều đã biết trước khi gọi hạn chế thuộc nguồn, truyền tin, bên nhận hay báo cáo. Không tự quy sự kiện mất vĩnh viễn hoặc dùng thứ tự nhận làm quy tắc trạng thái khi chưa có cơ sở.

## 16. Gợi ý tự đối chiếu

### A. Gói giải pháp và điều kiện tổ chức phải có nguồn

PH-SOLUTION 1.0 trong bài gồm ứng dụng, quy tắc, lịch sử/báo cáo và hướng dẫn/chuyển ngoại lệ cơ bản đã chốt. Vì vậy không thể gọi mọi vấn đề con người hoặc thông tin là ngoài giải pháp. Cũng không thể nói có màn hình hàng đợi là đã đáp ứng yêu cầu tìm phiếu nếu điều kiện bao phủ hoặc quyền thực tế chưa đúng.

Lịch/năng lực và người thay thế trong giả định thuộc quyền chủ quy trình/quản lý nguồn lực; bản hiện tại chưa có nghĩa vụ tự chia ca. Kỹ thuật có thể đề xuất/cung cấp công cụ, chưa tự được quyết chính sách hoặc quyền người thay thế. Nếu gói giải pháp thật đã bao gồm lịch/đào tạo khác với bài, đánh giá theo gói đó.

Cấp hiện tại đúng không xóa hai sai cấp ban đầu. Báo cáo lấy hiện tại nhưng gọi ban đầu sai nghĩa. Chờ lâu chưa tự quy cho động lực người nhận; cần điều kiện và bằng chứng theo mã/mốc.

Tách bốn câu hỏi giúp người thấy vấn đề không bị tự gán là nguyên nhân, người có khả năng sửa không bị tự giao quyền đánh đổi, và người quyết định không phải đoán phần hậu quả từ một nhãn chung.

### B. Số liệu đủ để mô tả, chưa đủ chia nguyên nhân

Chờ trung bình **480/16 = 30 phút**, chỉ của 16 phiếu đã bắt đầu/đủ mốc. Pending **6/24 = 25%**; sai cấp ban đầu **2/24 ≈ 8,33%**; đầy đủ mốc nhóm đã bắt đầu **16/18 ≈ 88,89%**.

Một phiếu thiếu chứng từ vẫn phân công là lỗi đầu vào riêng. Sáu phiếu thiếu chưa đủ điều kiện không được đưa vào mẫu số 24 để thành 2/30 ≈ 6,67%. Số phiếu tiếp nhận không đồng nghĩa số phiếu đủ điều kiện đã phân công.

Pending có tuổi **110, 105, 100, 95, 90, 80 phút** tại 10:00; chưa góp chờ hoàn chỉnh vào số 30. Hai phiếu thiếu mốc cũng không có thời lượng được biết để điền vào trung bình. Không gọi 30 là chờ của mọi 30 phiếu hoặc mọi 24 phiếu đủ điều kiện.

Bộ dữ liệu chưa cho mức đóng góp nhân quả của từng yếu tố, thời gian phải đợi thêm hoặc một ngưỡng đã được xác nhận. Cần mục tiêu/phạm vi, nguồn mốc đầy đủ, dữ liệu theo trường hợp, nguồn lực/tải/độ khó và cách so sánh phù hợp trước khi kết luận cải thiện. Giá trị tài chính cần cơ chế công sức/chi phí và dữ kiện riêng; chờ không tự là thời gian lao động để quy tiền.

### C. Các kết luận không cùng mức chắc chắn

**E07:** đã có đầu vào/cấu hình/quy tắc và ca kiểm soát cho sai tại đúng ngưỡng. Kết luận phần thực thi không đáp ứng; cần kỹ thuật xác định chỗ sửa, kiểm thử biên/hồi quy và người có quyền xác nhận. Chưa biết mã nguyên nhân hoặc E12 có cùng nguyên nhân.

**P21:** yêu cầu danh sách có hiệu lực, quyền hợp lệ và ca thử xác nhận không bao phủ phiếu. Đây là lỗi ở phần thiết kế/thực thi hàng đợi theo ranh giới bài. Chưa chứng minh toàn 110 phút hoặc mọi pending do bộ lọc. Cần sửa và kiểm chứng trong/ngoài quyền, đồng thời xem bối cảnh vận hành nếu muốn giải thích thời lượng.

**P22:** lịch khác việc và không có người thay thế là điều kiện có căn cứ; giải pháp đang làm đúng danh mục trong ca và chưa cam kết tự chia ca. Chủ tổ chức công việc xử lý lịch/năng lực/người thay thế trong quyền. Có thể mở đề nghị bổ sung năng lực nhưng không tự gọi đó là lỗi so với một chức năng chưa có trong cơ sở.

**P23:** quản lý nguồn chưa phù hợp và ứng dụng vi phạm đường ngoại lệ đã cam kết. Cần hai nhóm công việc cùng kiểm chứng luồng chung. Sửa dữ liệu nguồn chưa chứng minh ứng dụng sẽ đúng khi nguồn lại không có người phù hợp; sửa ứng dụng chưa tạo năng lực con người.

**Báo cáo:** có dữ kiện cùng nhóm/mốc xác nhận dùng cấp hiện tại dưới nhãn ban đầu. Cần sửa ngữ nghĩa/công thức/nguồn và đối soát **8,33%**. Chưa có chính sách đánh giá người từ thời gian chờ nên không tự kết luận tổ chức đã sử dụng số sai mục đích; đó là câu hỏi cần xác nhận.

**P24–P26/hai mốc thiếu:** chưa đủ căn cứ về nguyên nhân. Các trường hợp đã rõ có thể gợi ý hướng hỏi, không cho phép điền nguyên nhân tương tự. Giữ nhóm chưa xác định và công việc thu thập có đầu ra, không bỏ họ khỏi kết luận.

### D. Quyền, dữ liệu và khả năng tìm cần được tách

Trước hết lấy mã/tình huống/phiên bản, ma trận quyền và dữ kiện phạm vi; xác nhận người dùng được phép thấy phiếu nào. Sau đó đối chiếu việc mở trực tiếp, danh sách/bộ lọc, dữ liệu nguồn và mốc/trạng thái trên cùng ca. Ghi đầu vào chưa có và các giải thích khác còn mở.

Chưa có cơ sở thì kết luận đang cần làm rõ/điều tra, không nâng quyền tùy ý hoặc bỏ mọi bộ lọc. Một bộ lọc có thể bảo vệ phạm vi hợp lệ; phải sửa đúng vấn đề mà giữ điều kiện đó.

Nhánh có quyền hợp lệ, mở trực tiếp được nhưng danh sách không có giúp khoanh vùng vào đường danh sách/cách hiểu phạm vi, vẫn cần yêu cầu/kỳ vọng để gọi đó là lỗi. Nếu đã xác nhận yêu cầu bao phủ như CASE-B, có căn cứ ghi không đáp ứng. Ca thử chưa tự chứng minh lịch sử người dùng hoặc toàn thời gian chờ do điều đó.

### E. Kế hoạch nhiều phần cần một đường theo dõi chung

Công việc nguồn: chủ danh mục/lịch xác nhận dữ kiện, hiệu lực và quy trình duy trì, có đầu ra/đối soát theo người/ca phù hợp. Công việc ứng dụng: chủ kỹ thuật sửa cách xử lý phản hồi không có người phù hợp theo đặc tả, không báo thành công sai, giữ trạng thái/khóa/lịch sử. Công việc phối hợp: chủ quy trình xác nhận ngoại lệ và người nhận, kiểm thử nguồn đủ/không đủ/khác biệt cùng phản hồi/nghiệp vụ đích.

BA hoặc đầu mối điều phối theo cơ chế thực tế giữ liên kết, điểm chặn và bằng chứng từng việc; không tự nhận mọi quyền thay bên khác. Người cụ thể/hạn chưa có thì ghi chờ phân công. Quyết định áp dụng do người có quyền vận hành/phạm vi được xác định theo cơ chế, khác với người sửa hoặc kiểm chứng.

Không chuyển xuống trưởng bộ phận cho phiếu từ ngưỡng nếu không có căn cứ. Bài giữ dữ kiện bắt buộc, không tạo ngoại lệ để tránh tình huống thiếu người.

### F. Sửa phép đo không phải tạo thêm lỗi

Có căn cứ rằng báo cáo đã nhìn đúng hai lỗi lịch sử sau sửa, từ 0% hiển thị sai thành **2/24 ≈ 8,33%**. Chưa có sự kiện mới cho thấy lỗi vừa tăng. Quay lại công thức sai chỉ làm mất khả năng nhận biết, không khắc phục nghiệp vụ.

Các biện pháp còn lại mới là đề xuất, chưa có bằng chứng đã hoàn tất hoặc tạo kết quả. Không có cơ sở dự đoán giảm chờ 50% hoặc chia 30/20 cho hai phía. Kể cả biện pháp báo xong, cần kiểm chứng đúng đầu ra/tác vụ và đo vận hành theo nguồn/điều kiện phù hợp.

Một kết luận có thể viết:

> Đã xác nhận một số sai lệch của phần thực thi, hàng đợi và báo cáo trong phạm vi ca; có điều kiện lịch/người thay thế của tổ chức và trường hợp kết hợp cần xử lý. Phần nguyên nhân của các pending khác và hai mốc thiếu còn mở. Cần sửa theo từng nghĩa vụ, điều chỉnh điều kiện có căn cứ và kiểm chứng từng phần/luồng chung trước khi đánh giá kết quả vận hành mới. Chưa có cơ sở định lượng đóng góp, xác nhận lợi ích hoặc cho phép mở rộng; quyết định tiếp theo phải đúng phạm vi và thẩm quyền.

### G. Đối chiếu trước khi phân loại ở ca khác

Hoàn tiền: tổng đúng **500.000 đồng**, còn **400.000 đồng** theo giả định hai kết quả cuối. Ba dòng truyền có thể chỉ là hai ý định với một bản gửi lại; chưa chứng minh đối tác đã hoàn 700.000 đồng. Cần mã ý định/lần gửi/kết quả cuối, nội dung/đơn vị/trạng thái và nguồn tài chính. Không tự thu lại hoặc tạo bù để sửa số tổng; cần xác minh và quyền/quy trình cho hành động đó.

Nếu kết quả chỉ là timeout, chưa biết tác động cuối. Không đổi mã để coi ý định cũ chưa xảy ra; cần hợp đồng/năng lực tra cứu, nhận dạng, đối soát và người chịu trách nhiệm theo dõi. Những dữ kiện đó giúp phân biệt lỗi giải pháp, quy trình hỗ trợ hoặc phụ thuộc chưa được xác nhận.

Giao hàng **08:35**: ba bản nhận, hai sự kiện duy nhất, một bản nhận lại S3, S2 chưa thấy theo nguồn kỳ vọng; bao phủ nhận **2/3 ≈ 66,67%**. Sau **08:40**: bốn bản nhận, ba sự kiện duy nhất, bao phủ nhận **100%** ở lượt mới. Giữ lịch sử nhận muộn, không sửa ngược lượt cũ thành đã đủ.

Chưa thấy tại một mốc chưa xác định đoạn làm mất/chậm; nhận đủ chưa chứng minh đã áp dụng/hiển thị đúng. Cần đường bằng chứng theo cặp khóa, nguồn, mốc và nghĩa trạng thái. Không tự quy nguồn làm mất vĩnh viễn hoặc một nhóm không hợp tác.

## 17. Mẫu hồ sơ phân tích hạn chế

| Mục | Nội dung cần ghi |
|---|---|
| Mục tiêu/kết quả | Công việc, nhóm hưởng lợi, điều chưa đạt hoặc câu hỏi cần tìm hiểu |
| Ranh giới | Gói giải pháp, phiên bản, dữ liệu/quy trình/hướng dẫn thuộc phạm vi và điều kiện tổ chức |
| Quan sát | Điều đã thấy, nguồn, khóa, thời điểm, phiên bản và giới hạn |
| Cơ sở | Yêu cầu/tiêu chí/quy tắc, quyền và nghĩa vụ có hiệu lực |
| Phép đo | Công thức, mẫu số, nhóm, mốc, dữ liệu thiếu và khả năng so sánh |
| Giả thuyết | Yếu tố giải pháp/tổ chức/đo lường, quan hệ phụ thuộc và giải thích thay thế |
| Kiểm tra | Dữ kiện phân biệt, phương pháp, nguồn, người cung cấp và kết quả |
| Kết luận | Đã xác nhận phần nào, chưa biết phần nào, phạm vi không được suy rộng |
| Biện pháp | Bản sửa, năng lực mới, điều chỉnh tổ chức, dữ liệu hoặc phối hợp |
| Trách nhiệm/quyền | Người xử lý, điều phối, kiểm chứng, quyết định; đầu ra/hạn và điểm chặn |
| Theo dõi | Đầu ra hoàn tất, tác vụ đã kiểm chứng, kết quả vận hành và rủi ro còn lại |
| Lịch sử | Phiên bản, dữ liệu hiệu chỉnh, bằng chứng mới và quyết định thay thế |

Trước khi trình kết luận, kiểm tra đã đánh giá đúng gói giải pháp, có tách dữ kiện khỏi nguyên nhân, có nhìn thấy các yếu tố kết hợp và phần chưa đủ bằng chứng hay chưa. Trước khi giao việc, xác định người có khả năng thực hiện và người có quyền quyết định có đúng với từng phần không.

Phân biệt hạn chế có ích khi nó giúp cải thiện đúng nơi và giữ trách nhiệm xuyên ranh giới. Bằng chứng cần đủ để chọn hành động có phạm vi, đồng thời phần chưa biết vẫn được theo dõi đến khi có kết quả hoặc quyết định phù hợp.
