# Phân biệt tính năng có sẵn, cấu hình, tùy chỉnh và khả năng chưa kiểm chứng

## 1. Mục tiêu: đọc đúng một lời khẳng định “đáp ứng được”

Khi so sánh phương án, BA thường nhận các câu trả lời như “có sẵn”, “chỉ cần cấu hình”, “có thể tùy chỉnh” hoặc “sản phẩm hỗ trợ”. Những câu này chưa cho biết tổ chức sẽ nhận được gì, phần việc nào còn phải thực hiện và bằng chứng nào cho thấy yêu cầu đã được đáp ứng.

Ví dụ, một sản phẩm có sẵn luồng duyệt nhưng chưa cấu hình đúng thứ tự kiểm tra chứng từ. Một báo cáo có trong danh mục sản phẩm nhưng không nằm trong gói đang được chào. Một đoạn mã mở rộng chạy đúng trên dữ liệu mẫu nhưng chưa được đóng gói để triển khai. Nếu cả ba đều được ghi “có”, bảng đánh giá sẽ che khuất những việc quan trọng còn lại.

Bài học giúp BA:

- Phân biệt cơ chế có sẵn, cấu hình và tùy chỉnh bằng hiện vật cùng trách nhiệm thực hiện.
- Tách cách đáp ứng khỏi mức độ đã được kiểm chứng.
- Kiểm tra phiên bản, gói chức năng, môi trường, dữ liệu và phạm vi thương mại.
- Ghi rõ công việc phát sinh, chi phí duy trì, trách nhiệm và điều kiện nghiệm thu.
- So sánh phương án dựa trên yêu cầu quan sát được, thay vì dựa vào nhãn tiếp thị.

**Phạm vi tình huống:** bài dùng ví dụ luồng duyệt chi phí để kiểm tra quy tắc và dữ liệu đo lường. Phần Fit-Gap dùng hai phương án CRM giả lập độc lập với luồng duyệt. Hai CRM không phải ba hồ sơ của bài lựa chọn nhà cung cấp; không chuyển điểm, giá hoặc dữ kiện giữa các ca. Những quan sát, quy mô và kế hoạch bổ sung trong bài đều là dữ liệu học tập, không phải thông tin sản phẩm thật hay kết quả triển khai thực tế.

## 2. Hai trục phải được ghi riêng

Ba nhãn “có sẵn”, “cấu hình” và “tùy chỉnh” chủ yếu mô tả **cách thực hiện**. “Chưa kiểm chứng” mô tả **mức bằng chứng**. Vì vậy, không nên đặt cả bốn vào một cột như thể chúng loại trừ nhau.

| Trục | Câu hỏi | Các giá trị minh họa |
|---|---|---|
| Cách đáp ứng | Phương án thực hiện yêu cầu bằng cơ chế nào? | Có sẵn; cấu hình; tùy chỉnh; kết hợp với tích hợp hoặc thủ công; chưa rõ |
| Trạng thái kiểm chứng | Có bằng chứng gì cho kết quả trong phạm vi đang xét? | Đã chứng minh đạt; đã quan sát không đáp ứng; chưa chứng minh |

Các tổ hợp hoàn toàn có thể xảy ra:

| Cách đáp ứng | Trạng thái | Ý nghĩa |
|---|---|---|
| Có sẵn | Chưa chứng minh | Chức năng được mô tả trong sản phẩm nhưng chưa thử đúng tình huống cần dùng |
| Cấu hình | Đã chứng minh đạt trong bộ mẫu | Bộ quy tắc đã được thiết lập và chạy đúng các tình huống đã xác định |
| Cấu hình | Đã quan sát không đáp ứng | Có cấu hình nhưng hành vi sai; cấu hình không tự đồng nghĩa với đúng |
| Tùy chỉnh | Đã chứng minh trong môi trường thử | Mã mở rộng chạy đúng bộ kiểm tra, còn phải xem điều kiện phát hành và vận hành |
| Chưa rõ cơ chế | Chưa chứng minh | Mới có lời hứa về kết quả, chưa xác định công việc và bằng chứng |

Một trạng thái đầy đủ luôn gắn với phạm vi. “Đã chứng minh đạt trên bộ mẫu ở môi trường thử” không đồng nghĩa “đã vận hành thành công trên toàn bộ dữ liệu thật”. “Chưa chứng minh” không đồng nghĩa “chắc chắn không thể thực hiện”.

Trong bài, thuật ngữ được dùng theo quy ước làm việc ở các mục sau. Khi làm việc với nhà cung cấp, BA cần thống nhất định nghĩa trong hồ sơ vì mỗi bên có thể dùng từ “tùy chỉnh” hoặc “chuẩn” theo cách khác nhau.

## 3. Tính năng có sẵn: phải có trong đúng phạm vi đang xét

Trong bài, **tính năng có sẵn** là hành vi đã được sản phẩm cung cấp trong phiên bản và gói chức năng đang đánh giá, sử dụng theo cơ chế được hỗ trợ, không cần xây mới logic cho yêu cầu đó. Việc cấp tài khoản hoặc thiết lập ban đầu thông thường không tự biến một tính năng thành phần phát triển mới.

Tuy vậy, “có trong sản phẩm” và “được cung cấp trong phương án này” là hai điều khác nhau. Cần kiểm tra:

- Phiên bản hoặc bản phát hành nào có chức năng.
- Gói, mô-đun, giấy phép hoặc quyền sử dụng có bao gồm chức năng không.
- Môi trường nào đã được cung cấp và có thể thử.
- Dữ liệu, vai trò, kênh nhập và giới hạn sử dụng nào được hỗ trợ.
- Có phụ thuộc một dịch vụ, đối tác hoặc thành phần bên ngoài chưa nằm trong phạm vi không.
- Chức năng đã được thử trên tình huống của tổ chức hay mới được nêu trong tài liệu.

Ví dụ, một CRM có mô-đun báo cáo trong danh mục sản phẩm nhưng báo giá hiện tại không gồm mô-đun đó. BA có thể ghi “chức năng có sẵn trong mô-đun bổ sung, chưa nằm trong phạm vi chào hiện tại”, không ghi “phương án hiện tại đáp ứng báo cáo không phát sinh việc gì”.

Tính năng có sẵn cũng không bảo đảm phù hợp với yêu cầu cụ thể. Một báo cáo thời gian từ giao đến hoàn tất là một tính năng thật, nhưng không tự đáp ứng yêu cầu đo thời gian từ giao đến bắt đầu xử lý. Cần đối chiếu định nghĩa của yêu cầu, không chỉ tên báo cáo.

Bằng chứng hữu ích gồm tài liệu phiên bản, phạm vi gói được xác nhận, quyền sử dụng trong phương án và kết quả chạy tình huống. Tài liệu giúp biết nơi cần kiểm tra; phép thử giúp xác minh hành vi trong phạm vi cụ thể.

## 4. Cấu hình: dùng cơ chế được cung cấp để thiết lập hành vi

Trong bài, **cấu hình** là thiết lập tham số, danh mục, vai trò, biểu mẫu, điều kiện hoặc luồng bằng các cơ chế được sản phẩm hỗ trợ, không xây mới một thành phần mã riêng cho yêu cầu đang xét.

Ví dụ có thể là:

- Thiết lập ngưỡng chọn người duyệt.
- Sắp xếp bước kiểm tra chứng từ trước bước phân cấp.
- Định nghĩa trường bắt buộc ở một trạng thái.
- Gán quyền cho nhóm vai trò.
- Thiết lập bộ lọc hoặc bố cục báo cáo bằng công cụ có sẵn.

Cấu hình vẫn là công việc phải được thiết kế, thực hiện, kiểm tra và quản lý. Không nên hiểu “chỉ cấu hình” là không mất công, không có rủi ro hoặc không cần nghiệm thu.

Các câu hỏi cần trả lời:

| Nội dung | Câu hỏi BA cần làm rõ |
|---|---|
| Người thực hiện | Khách hàng, nhà cung cấp hay đối tác cấu hình? Cần quyền và kỹ năng gì? |
| Dữ liệu nền | Cần danh mục phòng ban, người duyệt hoặc mã khách hàng nào? Ai chịu trách nhiệm chất lượng? |
| Phạm vi | Thiết lập có áp dụng cho mọi kênh nhập và loại giao dịch trong yêu cầu không? |
| Hiện vật | Có bản xuất cấu hình, phiên bản quy tắc và lịch sử thay đổi không? |
| Chuyển môi trường | Cấu hình được đưa từ môi trường thử sang môi trường vận hành bằng cách nào? |
| Duy trì | Ai cập nhật khi quy tắc nghiệp vụ thay đổi, kiểm tra lại và khôi phục khi cần? |

Một điều kiện “số tiền lớn hơn 0” có thể được cấu hình rất dễ, nhưng chưa đủ để kiểm tra số tiền là số nguyên dương. Một luồng đã có nhánh trả lại vẫn có thể sai nếu nhánh đó chạy sau khi tạo cấp duyệt. Cần kiểm tra đúng logic và thứ tự.

Nếu một công cụ cho phép nhập biểu thức hoặc tạo tự động hóa bằng giao diện, không nên chỉ nhìn việc có gõ mã hay không để kết luận. Hãy hỏi logic đó có nằm trong cơ chế cấu hình được hỗ trợ, được quản lý và nâng cấp như thế nào. Khi có một thành phần mở rộng riêng, cần ghi phần đó riêng thay vì gộp toàn bộ vào “cấu hình”.

## 5. Tùy chỉnh: xây dựng hoặc thay đổi phần hành vi cần bảo trì riêng

Trong quy ước của bài, **tùy chỉnh** là xây dựng hoặc thay đổi mã, phần mở rộng hay thành phần riêng để tạo hành vi chưa có đủ trong cơ chế chuẩn và cấu hình của phương án đang xét.

Ví dụ có thể là một phần mở rộng phân công hàng loạt, một đoạn xử lý dữ liệu riêng hoặc một thành phần giao diện mới. Việc dùng công cụ phát triển ít mã không tự loại bỏ trách nhiệm về thiết kế, kiểm tra, phát hành và bảo trì phần logic được tạo ra.

Cần phân biệt:

| Hiện vật | Điều có thể kết luận | Điều chưa được suy ra |
|---|---|---|
| Mô tả “sẽ phát triển” | Có một hướng xử lý dự kiến | Chưa biết đã có mã hoặc đã thực hiện đúng |
| Mẫu màn hình | Có thể xem cách tương tác được đề xuất | Chưa chứng minh dữ liệu, phân quyền hoặc logic phía sau |
| Bản thử nguyên lý | Một giả thuyết kỹ thuật có thể đã được kiểm tra trong phạm vi nhỏ | Chưa mặc nhiên có gói phát hành và vận hành hoàn chỉnh |
| Phần mở rộng đã thử theo tiêu chí | Có bằng chứng hành vi trong phiên bản và môi trường đó | Chưa chứng minh mọi quy mô và mọi điều kiện khác |
| Gói phát hành và bàn giao | Có các thành phần được cung cấp để đưa vào sử dụng theo phạm vi | Vẫn cần thực hiện các bước xác nhận và chấp thuận theo kế hoạch của tổ chức |

Tùy chỉnh không mặc nhiên xấu hơn cấu hình. Một phần mở rộng được thiết kế, kiểm tra và quản lý rõ có thể phù hợp hơn một cách cấu hình phức tạp nhưng khó duy trì. Ngược lại, không nên tùy chỉnh khi cơ chế sẵn có đáp ứng đúng nhu cầu với công sức và rủi ro thấp hơn. Cần đánh giá trên cùng kết quả cần đạt và trách nhiệm vòng đời.

Đối với tùy chỉnh, BA phối hợp các vai trò kỹ thuật để làm rõ phạm vi, đầu vào, đầu ra, ngoại lệ, quyền truy cập, cách triển khai, tài liệu, kiểm tra và người bảo trì. Những phần liên quan mã nguồn, quyền sử dụng và nghĩa vụ hỗ trợ cần được xác nhận trong phạm vi thỏa thuận thực tế, không tự suy ra từ từ “tùy chỉnh”.

Một lời hứa phát triển không được ghi như tính năng đã có. Khi ước lượng còn phụ thuộc vào thiết kế, cần ghi giả định và phần chưa rõ thay vì đưa một con số thành cam kết chắc chắn.

## 6. Tích hợp và thủ công có thể nằm trong cả phương án

Một yêu cầu có thể được đáp ứng bằng nhiều thành phần:

> Chức năng xuất dữ liệu có sẵn → cấu hình ánh xạ trường → phần xử lý bổ sung → người vận hành kiểm tra ngoại lệ.

Với trường hợp này, không nên gắn một nhãn duy nhất cho toàn bộ rồi bỏ qua các phần còn lại. Có thể phân rã yêu cầu thành các hành vi hoặc ghi rõ thành phần của cách đáp ứng.

Một API có sẵn chỉ chứng minh có một điểm giao tiếp trong phạm vi được mô tả. Để kết luận luồng tích hợp đáp ứng, còn cần xác minh dữ liệu, quyền, ánh xạ, xử lý lỗi, trách nhiệm và bằng chứng chạy luồng. Bài này không dùng dữ liệu API giao hàng; không lấy một luồng tích hợp CRM để kết luận cho ca giao hàng khác.

Tương tự, chức năng xuất tệp có sẵn cộng với một người tổng hợp không đồng nghĩa có báo cáo tự động. Cách đáp ứng tổng thể có thể khả thi nếu được chấp thuận, nhưng phải ghi:

- Ai thực hiện và với tần suất nào.
- Dữ liệu lấy tại thời điểm nào và liên kết bằng mã gì.
- Cách phát hiện thiếu, sai hoặc trùng dữ liệu trong phạm vi công việc.
- Thời gian, nguồn lực, người thay thế và chi phí lặp lại.
- Bằng chứng thực hiện cùng cách kiểm tra kết quả.

Khi quy trình được mô hình hóa, cần thể hiện cả bước trong hệ thống và bước bên ngoài ảnh hưởng đến kiểm soát hoặc thời gian. Nếu chỉ vẽ phần mềm, BA có thể bỏ sót công việc làm cho phương án thực sự hoạt động.

## 7. Khả năng chưa kiểm chứng: phải xác định thiếu gì

“Chưa kiểm chứng” nên dẫn đến một câu hỏi và một hành động cụ thể, không phải một nhãn để treo vô thời hạn.

Các nguyên nhân thường gặp:

| Nguyên nhân | Ví dụ | Việc tiếp theo |
|---|---|---|
| Chưa rõ phạm vi sản phẩm | Mô-đun có trong danh mục nhưng chưa rõ có trong gói chào | Xác nhận phiên bản, gói và phạm vi cung cấp |
| Chưa có cấu hình | Có cơ chế quy tắc nhưng chưa thiết lập ngưỡng và thứ tự | Thực hiện cấu hình theo phạm vi được phép rồi chạy tình huống |
| Chưa chạy ngoại lệ | Chỉ thử phiếu đủ chứng từ | Thử đầu vào sai, thiếu chứng từ và giá trị biên |
| Thiếu dấu vết | Màn hình trả lại nhưng không biết trước đó có tạo cấp không | Thu thập dữ liệu hoặc nhật ký chứng minh trình tự |
| Chưa có phần mở rộng | Mới có kế hoạch phát triển | Làm rõ thiết kế, phạm vi, lịch và tiêu chí kiểm chứng |
| Chỉ có bản thử nhỏ | Chạy đúng bộ mẫu nhưng chưa có gói đưa vào môi trường đích | Xác định việc cần hoàn thành và phép kiểm tra ở môi trường tương ứng |
| Khác kênh hoặc dữ liệu | Đã thử giao diện nhưng chưa thử nhập tệp trong phạm vi | Chạy đúng kênh và bộ dữ liệu còn thiếu |

Trạng thái này cần gắn mã yêu cầu, phạm vi thiếu, người xử lý và mốc quyết định. Nếu thiếu bằng chứng cho điều kiện bắt buộc tại thời điểm chốt, hồ sơ không được coi là đủ điều kiện để chấm ưu tiên.

Cần phân biệt với **đã quan sát không đáp ứng**. Nếu phép thử cho thấy số thập phân được làm tròn rồi tiếp tục, đã có bằng chứng hành vi sai. Không hạ kết luận xuống “chưa kiểm chứng” chỉ để làm nhẹ phát hiện. Ngược lại, nếu chưa thử số thập phân, không tự khẳng định sản phẩm chắc chắn không thể từ chối.

Khi được cung cấp bản sửa, giữ lịch sử kết quả cũ và ghi phiên bản mới đang chờ kiểm tra. Một thông báo “đã sửa xong” chưa đủ để thay kết luận thành đạt.

## 8. Ví dụ luồng duyệt: tên chức năng không thay thế phép thử

Dữ kiện nghiệp vụ phải được giữ đúng:

1. Trước tiên kiểm tra số tiền là số nguyên dương. Không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn hoặc tạo cấp duyệt.
3. Khi hợp lệ và đủ chứng từ, dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Những sự kiện này phải được phân biệt trong quy trình và dữ liệu.

### Bộ kiểm tra giả lập

| Mã | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| Q01 | 0 | Thiếu | Dừng vì số tiền không hợp lệ; không chọn cấp |
| Q02 | -20.000 | Đủ | Dừng vì số tiền không hợp lệ; không chọn cấp |
| Q03 | 12.000.000,5 | Đủ | Dừng vì không phải số nguyên; không làm tròn; không chọn cấp |
| Q04 | 12.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp |
| Q05 | 20.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp |
| Q06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| Q07 | 20.000.000 | Đủ | Chọn giám đốc |
| Q08 | 25.000.000 | Đủ | Chọn giám đốc |

### Quan sát được giả định cho một phương án

Bảng này là tình huống học tập, không phải kết quả thử trên sản phẩm thật:

| Yêu cầu | Cách đáp ứng được mô tả | Quan sát giả lập | Kết luận |
|---|---|---|---|
| Số tiền nguyên dương | Cấu hình điều kiện “lớn hơn 0” | Q01–Q02 bị chặn; Q03 vẫn được nhận | Cấu hình hiện tại không đáp ứng kiểm tra số nguyên |
| Chứng từ trước chọn cấp | Cấu hình luồng duyệt | Q04–Q05 được chọn cấp rồi mới trả lại | Không đáp ứng thứ tự; nhánh trả lại có tồn tại nhưng nằm sai vị trí |
| Ngưỡng cấp duyệt | Cấu hình bảng ngưỡng | Q06–Q08 chọn đúng cấp | Đạt cho các trường hợp đủ điều kiện đã thử |
| Lịch sử cấp giao đầu | Tính năng có sẵn trong gói giả lập | Sửa cấp vẫn giữ được giá trị ban đầu trong phép thử | Đạt trong phạm vi lịch sử đã thử |
| Dữ liệu bắt đầu xử lý | Báo cáo hiện tại chỉ có giao và hoàn tất | Chưa có mốc bắt đầu thực tế để tính chờ | Phiên bản hiện tại không đáp ứng phép đo chờ đã yêu cầu |
| Hướng bổ sung mốc bắt đầu | Bên cung cấp nói có thể mở rộng | Chưa có thiết kế và phép thử để xác định cơ chế | Cách bổ sung chưa rõ, khả năng tương lai chưa kiểm chứng |

Điểm quan trọng là không tự gắn phần bổ sung mốc bắt đầu vào “tùy chỉnh” chỉ vì hiện tại còn thiếu. Có thể sau làm rõ, nó được đáp ứng bằng cấu hình được hỗ trợ, một phần mở rộng hoặc cách khác. Trước khi xác định, hãy ghi đúng là chưa rõ cơ chế.

Cũng không kết luận toàn bộ luồng đạt vì chức năng ngưỡng được cấu hình đúng. Các kiểm soát số tiền và chứng từ vẫn chưa đáp ứng. Nếu chúng là điều kiện bắt buộc, các ưu điểm khác không bù được.

Một bảng quyết định có thể giúp diễn đạt thứ tự số tiền → chứng từ → ngưỡng. Một mô hình quy trình có thể giúp thể hiện bước trả lại và trách nhiệm của các vai trò. Hai hiện vật này hỗ trợ xác định cấu hình cần có; chúng chưa tự chứng minh cấu hình đã được thực hiện đúng.

## 9. Báo cáo có sẵn nhưng có đo đúng thời gian chờ không?

### Định nghĩa số đo

Trong bài:

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Khi sửa cấp, giữ mốc giao đầu để không làm mất phần chờ do sai phân công. Nếu đo từng chặng, phải định nghĩa và báo như một chỉ số khác.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần giao đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Phiếu đủ điều kiện có số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu chỉ tính một lần. Sửa cấp về đúng không xóa lỗi đầu tiên. Phiếu chưa đủ điều kiện mà bị giao là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số trên. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không ghi 0%.

Phiếu chưa bắt đầu phải báo số lượng và tuổi hàng chờ tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu. Không gán thời gian chờ bằng 0 cho hai trường hợp này. Không dùng mốc hoàn tất thay bắt đầu. Thời gian chuẩn bị hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ cần đo riêng nếu muốn đánh giá toàn trình.

### Dữ liệu minh họa độc lập

Bảng dưới chỉ minh họa dữ liệu cần có, không phải kết quả vận hành của phương án ở mục 8 hoặc của hai CRM. Mọi mốc cùng ngày, dùng phút lịch, chốt lúc 10:00.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao | Bắt đầu | Trạng thái |
|---|---:|---|---|---|---|---|
| H01 | 10.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 | Sửa sang giám đốc lúc 09:12, rồi bắt đầu |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:15 | — | Chưa bắt đầu tại 10:00 |
| H04 | 15.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| H05 | 12.000.000 | Thiếu | Giám đốc | 09:30 | — | Chưa bắt đầu; thiếu chứng từ |

Có 4 phiếu đủ điều kiện đã giao là H01–H04. H02 sai cấp lần đầu, nên tỷ lệ sai cấp là 1/4 = **25%**. H05 là 1 lỗi giao phiếu thiếu chứng từ, báo riêng.

H01 chờ 10 phút; H02 chờ 20 phút tính từ 09:05, không đặt lại từ lúc sửa cấp. Trung bình của hai phiếu đủ điều kiện có đủ mốc là **15 phút**. H03 có tuổi hàng chờ **45 phút** tại 10:00; H04 là 1 trường hợp thiếu mốc sau khi đã bắt đầu.

Một màn hình có sẵn hiển thị “15 phút” chưa đủ chứng minh báo cáo đáp ứng. Cần biết nó dùng đúng tập phiếu và có đồng thời báo phiếu đang chờ, dữ liệu thiếu cùng lỗi đầu vào hay không. Trung bình 15 phút chỉ mô tả hai phiếu tính được, không mô tả đầy đủ bốn phiếu đủ điều kiện.

Dữ liệu giả lập này không chứng minh bất kỳ giải pháp nào làm giảm chờ. Muốn đánh giá hiệu quả sau thay đổi cần thiết kế so sánh, cùng định nghĩa, cách chọn tập phiếu và thông tin về các điều kiện vận hành liên quan.

## 10. Fit-Gap độc lập với hai phương án CRM

Tình huống sau chỉ có **CRM-A và CRM-B**. Đây là hai phương án giải pháp giả lập cho cùng một nhu cầu; không dùng dữ liệu luồng duyệt hoặc ba hồ sơ nhà cung cấp của ca khác.

### Nhu cầu và phạm vi giả định

Một đội bán hàng tiếp nhận khách hàng tiềm năng trên giao diện và qua nhập tệp, phân công người phụ trách, cập nhật cơ hội, sau đó gửi đề xuất. Tổ chức muốn so sánh cách đáp ứng bốn yêu cầu:

| Mã | Yêu cầu | Vai trò trong vòng đánh giá giả lập |
|---|---|---|
| CR01 | Chỉ chuyển cơ hội sang “Gửi đề xuất” khi có mã khách hàng và người phụ trách hợp lệ, trên cả giao diện và nhập tệp | Bắt buộc |
| CR02 | Chỉ vai trò quản lý được đổi người phụ trách; giữ người cũ, người mới, người thực hiện và thời điểm | Bắt buộc |
| CR03 | Có báo cáo tuần theo người phụ trách và trạng thái, đối chiếu được với nguồn | Dùng để ưu tiên và đánh giá công việc vận hành |
| CR04 | Phân công hàng loạt theo bộ 30 khách hàng tiềm năng mẫu đã được xác nhận | Dùng để ưu tiên, không phải điều kiện loại ở vòng này |

Cách phân loại CR03–CR04 là giả định của bài. Không tự dùng nó làm chuẩn cho một tổ chức khác.

### Thông tin về cách đáp ứng

| Yêu cầu | CRM-A | CRM-B |
|---|---|---|
| CR01 | Cấu hình bằng cơ chế quy tắc được hỗ trợ | Cấu hình bằng cơ chế quy tắc được hỗ trợ |
| CR02 | Tính năng có sẵn trong gói đang xét | Cấu hình vai trò và lưu lịch sử bằng cơ chế được hỗ trợ |
| CR03 | Báo cáo có sẵn, mô-đun nằm trong phạm vi gói giả lập | Báo cáo có trong mô-đun bổ sung, chưa nằm trong phạm vi chào hiện tại |
| CR04 | Phần mở rộng có mã riêng được xây làm bản thử | Cấu hình phân công theo công cụ có sẵn |

Nếu chỉ nhìn bảng này, chưa thể kết luận hồ sơ nào đủ điều kiện. Cần thêm trạng thái bằng chứng và giới hạn.

### Thông tin về kiểm chứng

| Yêu cầu | CRM-A: bằng chứng và kết luận | CRM-B: bằng chứng và kết luận |
|---|---|---|
| CR01 | Đã chạy trường hợp thiếu và đủ dữ liệu trên giao diện cùng nhập tệp; đạt trong bộ thử | Đã chạy giao diện và đạt, chưa thử nhập tệp; chưa chứng minh đầy đủ yêu cầu |
| CR02 | Đã thử quyền được phép, không được phép và lịch sử; đạt trong phạm vi | Đã thử cấu hình quyền cùng lịch sử; đạt trong phạm vi |
| CR03 | Đã chạy báo cáo trên bộ mẫu và đối chiếu khớp; đạt trong phạm vi, gói đã gồm mô-đun | Mới có tài liệu mô-đun; chưa có quyền sử dụng và phép thử trong gói đang xét |
| CR04 | Bản thử mã riêng chạy đúng 30 bản ghi mẫu trong môi trường thử; chưa có gói phát hành và kế hoạch bảo trì được xác nhận | Cấu hình đã chạy đúng cùng bộ 30 bản ghi trong môi trường thử; vẫn cần làm rõ chuyển cấu hình và trách nhiệm vận hành |

CRM-A đã chứng minh hai điều kiện bắt buộc trong phạm vi bộ thử. CRM-B chưa chứng minh CR01 cho kênh nhập tệp nên chưa đủ điều kiện tại mốc đánh giá. Các ưu điểm khác không bù được phần thiếu của một điều kiện bắt buộc.

Với CR04, không ghi “CRM-A không đáp ứng vì phải tùy chỉnh”. Có bằng chứng bản thử thực hiện đúng bộ mẫu, đồng thời còn công việc đưa thành phần vào phạm vi cung cấp và vận hành. Ngược lại, không ghi “CRM-B không cần thêm việc vì chỉ cấu hình”; vẫn cần chuyển cấu hình, xác nhận dữ liệu, quyền và trách nhiệm duy trì.

Với CR03 của CRM-B, cần phân biệt chức năng có trong danh mục với việc có trong phương án. Nếu đề nghị bổ sung mô-đun, phải cập nhật phạm vi, chi phí, quyền sử dụng và phép thử. Chưa có các dữ kiện đó thì không coi báo cáo đã được cung cấp với giá và phạm vi hiện tại.

### Kết luận Fit-Gap nên giữ cả hai trục

Một bản ghi phù hợp có thể là:

> CRM-A đạt hai điều kiện tối thiểu trong phạm vi đã kiểm tra. CR04 có bản thử tùy chỉnh đạt bộ mẫu nhưng còn phần phát hành và bảo trì chưa xác nhận. CRM-B còn thiếu kiểm chứng CR01 trên nhập tệp; CR03 nằm ngoài gói hiện tại. Cần xử lý các phần đó trước khi kết luận phạm vi đáp ứng và tổng công việc của phương án.

Đoạn này không tuyên bố đã chọn mua một CRM. Để lựa chọn còn cần chi phí, tính khả thi, rủi ro và các ràng buộc khác của tổ chức. Không tạo tổng điểm cho một hồ sơ chưa chứng minh đủ điều kiện bắt buộc.

## 11. Tác động vòng đời: công việc không dừng ở lần trình diễn

Cách đáp ứng khác nhau dẫn đến trách nhiệm khác nhau. Cần đánh giá cùng một yêu cầu trong toàn bộ thời gian sử dụng dự kiến, không chỉ thời gian làm màn hình mẫu.

| Mặt cần xem xét | Có sẵn | Cấu hình | Tùy chỉnh |
|---|---|---|---|
| Chuẩn bị | Xác nhận gói, dữ liệu, quyền và phạm vi sử dụng | Phân tích quy tắc, thiết lập và dữ liệu nền | Thiết kế, xây dựng, kết nối và chuẩn bị hiện vật phát hành |
| Kiểm chứng | Thử đúng nhu cầu, kênh và dữ liệu | Thử cấu hình cùng ngoại lệ, giá trị biên | Thử hành vi phần mới, quyền và điểm nối liên quan |
| Thay đổi nghiệp vụ | Kiểm tra tính năng còn phù hợp | Cập nhật quy tắc và thử lại | Đánh giá thay đổi mã cùng tác động đến phần liên quan |
| Cập nhật nền tảng | Kiểm tra phạm vi hành vi bị ảnh hưởng | Kiểm tra cấu hình còn hoạt động đúng | Kiểm tra tương thích phần mở rộng và phạm vi cần điều chỉnh |
| Bàn giao | Quyền sử dụng, hướng dẫn và hỗ trợ trong phạm vi | Bản cấu hình, cách quản lý và người duy trì | Mã hoặc hiện vật theo thỏa thuận, gói phát hành, tài liệu và trách nhiệm bảo trì |

Bảng không khẳng định mọi tùy chỉnh đều tốn hơn mọi cấu hình. Công sức phụ thuộc độ phức tạp, chất lượng cơ chế hỗ trợ, dữ liệu, người thực hiện và phạm vi yêu cầu. Một cấu hình nhiều nhánh vẫn có thể khó bảo trì; một phần mở rộng nhỏ vẫn cần trách nhiệm rõ.

Khi so sánh chi phí, cần hỏi các khoản nào đã bao gồm: giấy phép, mô-đun bổ sung, cấu hình ban đầu, phát triển, chuyển dữ liệu, tích hợp, kiểm tra, đào tạo, nhân lực nội bộ, bảo trì và bàn giao. Không tự coi khoản chưa xác định bằng 0.

Nếu báo giá ghi “tùy chỉnh theo yêu cầu” nhưng không có ranh giới, chưa thể biết công việc đã được tính đủ. BA cần làm rõ yêu cầu nào, ngoại lệ nào, phạm vi phiên bản và tiêu chí nghiệm thu nào nằm trong khoản đó.

Thay đổi phiên bản, gói, cấu hình hoặc phần mở rộng có thể làm bằng chứng cũ không còn đủ cho phạm vi mới. Cần xác định phần bị ảnh hưởng và kiểm tra lại phù hợp; không suy rằng đã thử một lần thì mọi phiên bản sau đều đã được chứng minh.

## 12. Từ lời hứa đến một yêu cầu có thể nghiệm thu

Một phát biểu như “có thể cấu hình” nên được chuyển thành một chuỗi thông tin có thể xem xét:

1. Yêu cầu và kết quả mong đợi đã rõ.
2. Cơ chế đáp ứng được mô tả, gồm các thành phần phụ thuộc.
3. Hiện vật cần tạo hoặc cung cấp được xác định.
4. Người làm, người duy trì, công sức, phạm vi và mốc được làm rõ.
5. Phép kiểm tra và bằng chứng tối thiểu được thống nhất.
6. Kết quả thử được ghi cùng phiên bản và giới hạn.
7. Kết luận được cập nhật theo bằng chứng, không chỉ theo thông báo hoàn thành.

Ví dụ cho luồng duyệt:

> Không ghi: “Cấu hình quy trình linh hoạt”.
>
> Ghi: “Thiết lập kiểm tra số tiền nguyên dương, sau đó kiểm tra chứng từ; chỉ phiếu đủ điều kiện mới được chọn cấp theo ngưỡng. Chạy Q01–Q08 và giữ dấu vết cho các tình huống không được chọn cấp. Cấu hình phải được bàn giao với phiên bản và người chịu trách nhiệm cập nhật.”

Đây là mẫu diễn đạt yêu cầu trong bài học, chưa phải điều khoản thỏa thuận đã được bên nào chấp nhận.

Ví dụ cho phần mở rộng CRM-A:

> Tách kết quả bản thử CR04 trên 30 bản ghi khỏi việc cung cấp gói phát hành. Làm rõ môi trường đích, cách triển khai, quyền truy cập, trường hợp lỗi, tài liệu vận hành và người bảo trì. Chỉ cập nhật trạng thái tương ứng sau khi có bằng chứng của từng phần.

Một mẫu màn hình có thể giúp khám phá trải nghiệm. Một bản thử có thể giúp kiểm tra giả thuyết. Một thử nghiệm quy trình có thể cho biết công việc được nối với nhau như thế nào. Cần ghi đúng mục đích và phạm vi, không gọi mọi hình thức này là đã sẵn sàng vận hành.

## 13. Cách xử lý trong quyết định so sánh phương án

Quy trình đánh giá nên giữ các bước sau:

1. Xác nhận yêu cầu, phạm vi, phiên bản và điều kiện bắt buộc.
2. Yêu cầu mô tả cách đáp ứng từng phần: có sẵn, cấu hình, tùy chỉnh hoặc kết hợp.
3. Xác nhận thành phần nào đã nằm trong gói và thành phần nào mới là đề xuất.
4. Kiểm tra bằng chứng, không để nhãn cách đáp ứng tự biến thành điểm đạt.
5. Loại khỏi vòng chấm ưu tiên các hồ sơ chưa chứng minh đủ điều kiện bắt buộc tại mốc chốt.
6. Trong tập đủ điều kiện, so sánh công việc còn lại, mức thuận tiện, chi phí, lịch và trách nhiệm vòng đời theo tiêu chí đã thống nhất.
7. Ghi kết luận, giới hạn và điều kiện kiểm chứng tiếp theo.

Một hồ sơ “có sẵn nhưng chưa thử” không tự được ưu tiên hơn “tùy chỉnh đã thử đúng bộ yêu cầu”. Tuy nhiên, bản tùy chỉnh vẫn cần được đánh giá các phần cung cấp và bảo trì còn thiếu. So sánh đúng là đặt hai phương án trên cùng yêu cầu, phạm vi và mức bằng chứng, rồi nhìn toàn bộ công việc cùng rủi ro.

Nếu một bên được bổ sung bằng chứng sau mốc chốt, việc mở lại cần được cho phép và áp dụng nhất quán. Không âm thầm cập nhật một hồ sơ để làm phương án đó thắng. Giữ lịch sử phạm vi và kết luận trước đó.

Nếu không phương án nào đủ điều kiện, cần báo đúng kết quả và xem xét mở rộng khảo sát hoặc tìm cách đáp ứng khác. Không biến một kiểm soát bắt buộc thành điểm ưu tiên chỉ để có phương án được chọn.

## 14. Những cách ghi dễ gây hiểu nhầm

| Cách ghi | Vì sao chưa đủ | Cách ghi rõ hơn |
|---|---|---|
| “Có” | Không biết có bằng cơ chế gì và đã thử đến đâu | Ghi cách đáp ứng, phạm vi và bằng chứng |
| “Chuẩn” | Có thể chỉ nói tính năng nằm trong danh mục | Nêu phiên bản, gói và phần nằm trong phạm vi chào |
| “Chỉ cấu hình” | Bỏ qua công việc phân tích, thiết lập và kiểm tra | Nêu hiện vật, người thực hiện, dữ liệu nền và phép thử |
| “Tùy chỉnh được” | Chưa biết đã có mã, phạm vi hay trách nhiệm chưa | Nêu phần cần xây, trạng thái thực hiện và tiêu chí nghiệm thu |
| “Đã demo” | Không biết dữ liệu, ngoại lệ và thao tác ngoài màn hình | Dẫn tình huống, đầu vào, kết quả và giới hạn |
| “Đã chạy đúng” | Có thể chỉ đúng bản thử trên bộ mẫu | Nêu phiên bản, môi trường, số lượng mẫu và phần chưa kiểm chứng |
| “Không hỗ trợ” | Có thể đang nhầm thiếu bằng chứng với không thể làm | Phân biệt đã quan sát không đáp ứng và chưa chứng minh |
| “Sẽ có trong lộ trình” | Kế hoạch tương lai chưa là năng lực được cung cấp hiện tại | Ghi phụ thuộc tương lai, chưa dùng làm bằng chứng đạt hiện tại |
| “Báo cáo thời gian có sẵn” | Chưa biết mốc, tập phiếu và dữ liệu thiếu | Đối chiếu định nghĩa chờ, mẫu số sai cấp và nguồn sự kiện |

## 15. Bài tập thực hành

Hãy hoàn thành phần đề trước khi đọc mục tự đối chiếu. Mọi tình huống là giả lập và chỉ dùng dữ kiện đã nêu trong bài.

### Bài tập 1 — Tách hai trục

Với từng mô tả, ghi cách đáp ứng, trạng thái kiểm chứng và câu hỏi còn lại:

1. Mô-đun báo cáo có trong danh mục nhưng không nằm trong gói được chào.
2. Bảng ngưỡng duyệt đã được cấu hình và chạy đúng Q06–Q08, chưa thử phiếu thiếu chứng từ.
3. Một phần mở rộng chạy đúng trên 30 khách hàng tiềm năng mẫu, chưa có gói phát hành và người bảo trì.
4. Nhà cung cấp nói “có thể làm” nhưng chưa mô tả cơ chế hoặc phép thử.
5. Luồng cấu hình chọn cấp rồi trả lại khi thiếu chứng từ.

Không buộc một tình huống phải nằm trong chỉ một nhãn duy nhất nếu có nhiều thành phần hoặc phạm vi bằng chứng khác nhau.

### Bài tập 2 — Kiểm tra quy tắc duyệt

Hãy xác định kết quả kỳ vọng cho các phiếu sau và bằng chứng cần giữ:

| Phiếu | Số tiền, đồng | Chứng từ |
|---|---:|---|
| T01 | 0 | Thiếu |
| T02 | 9.500.000,5 | Đủ |
| T03 | 9.500.000 | Thiếu |
| T04 | 19.999.999 | Đủ |
| T05 | 20.000.000 | Đủ |

Giải thích vì sao cấu hình “số tiền lớn hơn 0” chưa đủ, và vì sao ảnh màn hình trả lại của T03 chưa tự chứng minh thứ tự đúng.

### Bài tập 3 — Ghi lại lời hứa cấu hình

Một bên nói: “Luồng duyệt chỉ cần cấu hình một chút, khách hàng tự làm được”. Hãy viết ít nhất năm câu hỏi giúp làm rõ phạm vi, dữ liệu nền, hiện vật, trách nhiệm, kiểm tra và bảo trì.

Sau đó viết một bản ghi ngắn cho trường hợp chưa có cấu hình hoặc phép thử nào được cung cấp. Không ghi đạt chỉ dựa trên phát biểu đó.

### Bài tập 4 — Đọc ca hai CRM

Dùng CRM-A và CRM-B ở mục 10:

1. Phương án nào đã chứng minh hai điều kiện bắt buộc trong phạm vi kiểm tra?
2. CRM-B cần bổ sung phép thử nào cho CR01?
3. Vì sao CR03 của CRM-B chưa được coi là đã cung cấp trong gói hiện tại?
4. Với CR04, so sánh đúng giữa bản thử tùy chỉnh của A và cấu hình đã thử của B là gì?
5. Có được dùng ưu điểm CR04 để bù một điều kiện bắt buộc chưa chứng minh không?

### Bài tập 5 — Kiểm tra báo cáo thời gian

Dùng H01–H05 ở mục 9. Tính lại:

- Tỷ lệ sai cấp.
- Trung bình thời gian chờ của phiếu đủ điều kiện có đủ mốc.
- Số phiếu đủ điều kiện chưa bắt đầu và tuổi hàng chờ.
- Số phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc.
- Lỗi kiểm soát đầu vào cần báo riêng.

Một báo cáo có sẵn dùng thời điểm hoàn tất thay bắt đầu hoặc gán các mốc trống bằng 0 có đáp ứng không? Nêu lý do.

### Bài tập 6 — Lập điều kiện đóng chênh lệch

Bên cung cấp thông báo: “Đã thêm kiểm tra số nguyên và sửa bước chứng từ trước chọn cấp”. Đề bài chỉ có thông báo, chưa có kết quả kiểm tra.

Hãy lập bảng gồm yêu cầu bị ảnh hưởng, phép kiểm tra lại, bằng chứng cần giữ và trạng thái trước khi hoàn thành kiểm tra. Có được tự ghi toàn bộ luồng duyệt đã đạt không?

### Bài tập 7 — Chuẩn bị bàn giao phần tùy chỉnh

Giả sử tổ chức cho phép tiếp tục hoàn thiện bản thử CR04 của CRM-A. Hãy liệt kê ít nhất sáu mục cần xác nhận để phần mở rộng có thể được xem xét đưa vào môi trường đích. Phải có phạm vi hành vi, quyền, hiện vật phát hành, kiểm tra, hỗ trợ và trách nhiệm bảo trì.

Không tự đặt lịch hoặc giá khi chưa có dữ liệu. Nêu thông tin nào là giả định, phần nào cần người có thẩm quyền xác nhận.

## 16. Gợi ý tự đối chiếu

### Bài tập 1

1. Có sẵn trong mô-đun bổ sung của danh mục, nhưng chưa nằm trong phạm vi cung cấp hiện tại. Cần xác nhận quyền sử dụng, chi phí, môi trường và phép thử; chưa kết luận phương án hiện tại đã đáp ứng.
2. Cách đáp ứng là cấu hình; có bằng chứng ngưỡng đúng trong Q06–Q08. Chưa có bằng chứng cho nhánh thiếu chứng từ, nên không suy toàn bộ quy tắc đạt.
3. Cách đáp ứng là tùy chỉnh; đã chứng minh hành vi trên bộ 30 mẫu trong môi trường thử. Phần phát hành và bảo trì chưa được xác nhận; không coi toàn bộ phạm vi đưa vào vận hành đã hoàn thành.
4. Chưa rõ cơ chế, chưa chứng minh. Cần làm rõ yêu cầu, cách làm, hiện vật, người thực hiện và phép kiểm tra.
5. Cách đáp ứng là cấu hình nhưng đã quan sát không đáp ứng thứ tự kiểm soát. Không gọi đơn thuần là chưa kiểm chứng vì đã có bằng chứng hành vi sai.

### Bài tập 2

- T01: số tiền không hợp lệ; dừng trước các bước chọn cấp, dù đồng thời thiếu chứng từ.
- T02: không phải số nguyên; từ chối, không làm tròn và không chọn cấp.
- T03: số tiền hợp lệ nhưng thiếu chứng từ; trả lại bổ sung trước khi chọn hoặc tạo cấp.
- T04: đủ điều kiện, chọn trưởng bộ phận.
- T05: đủ điều kiện, chọn giám đốc vì đúng ngưỡng từ 20 triệu đồng.

“Số tiền lớn hơn 0” vẫn cho số thập phân dương đi qua, nên chưa đủ. Cần kiểm tra cả tính nguyên. Với T03, cấp hiện tại có thể trống do đã được tạo rồi xóa; cần dấu vết hoặc dữ liệu phù hợp về trình tự, không chỉ ảnh màn hình cuối.

### Bài tập 3

Các câu hỏi phù hợp có thể là:

1. Cụ thể những điều kiện, thứ tự và trường nào cần cấu hình?
2. Cơ chế cấu hình thuộc phiên bản và gói nào, có nằm trong phạm vi được cung cấp không?
3. Danh mục người duyệt và dữ liệu nền do ai chuẩn bị, kiểm tra và cập nhật?
4. Khách hàng cần vai trò, quyền và kỹ năng gì; phần nào do bên cung cấp hỗ trợ?
5. Có bản cấu hình xuất được, quản lý phiên bản và cách chuyển môi trường không?
6. Sẽ chạy những tình huống nào, ai quan sát và giữ bằng chứng gì?
7. Khi ngưỡng hoặc tổ chức thay đổi, ai sửa, thử lại và khôi phục nếu sai?

Bản ghi ngắn có thể là: “Dự kiến đáp ứng bằng cấu hình được hỗ trợ; phạm vi và công việc cần xác nhận. Chưa có hiện vật hoặc kết quả thử nên khả năng đáp ứng chưa được chứng minh. Cần hoàn thành làm rõ và bộ kiểm tra trước quyết định tương ứng.”

### Bài tập 4

CRM-A đã chứng minh CR01 và CR02 trong bộ kiểm tra; CRM-B chưa chứng minh đầy đủ CR01 do chưa thử nhập tệp.

CRM-B cần chạy trường hợp thiếu hoặc không hợp lệ cùng trường hợp đủ dữ liệu trên kênh nhập tệp, quan sát chuyển trạng thái và giữ bằng chứng. Không suy từ giao diện sang kênh khác.

CR03 của CRM-B có trong mô-đun ngoài gói hiện tại. Tài liệu danh mục chưa cho biết chức năng đã được cấp trong phương án, chưa có phép thử trong phạm vi đó và còn thông tin chi phí cần xác nhận.

CR04 của A có bản thử mã riêng đạt bộ mẫu; còn phát hành và bảo trì. CR04 của B có cấu hình đạt cùng bộ mẫu; vẫn cần chuyển cấu hình và trách nhiệm vận hành. Không tự kết luận A kém chỉ vì tùy chỉnh hoặc B không còn công việc chỉ vì cấu hình. Cần so sánh phần còn lại, chi phí, rủi ro và phạm vi bằng chứng.

Ưu điểm CR04 không bù cho CR01 bắt buộc chưa được chứng minh. Chưa có đủ cơ sở để quyết định chọn mua chỉ từ các bảng này.

### Bài tập 5

Có 4 phiếu đủ điều kiện đã giao là H01–H04. H02 sai cấp lần đầu, nên tỷ lệ 1/4 = 25%; sửa sau đó không xóa lỗi.

H01 chờ 10 phút, H02 chờ 20 phút, trung bình hai phiếu tính được là 15 phút. H03 chưa bắt đầu, tuổi hàng chờ 45 phút tại 10:00. H04 đã bắt đầu nhưng thiếu mốc. H05 là 1 lỗi giao phiếu thiếu chứng từ, báo riêng và không thuộc mẫu số trên.

Dùng mốc hoàn tất sẽ đo khoảng khác có phần thời gian sau bắt đầu, nên không đúng định nghĩa chờ. Gán mốc trống bằng 0 trộn phiếu chưa bắt đầu hoặc thiếu dữ liệu với phiếu có phép tính thực. Báo cáo có sẵn làm các việc đó không đáp ứng yêu cầu đang xét, dù nó vẫn là một tính năng tồn tại trong sản phẩm.

### Bài tập 6

| Yêu cầu | Kiểm tra lại | Bằng chứng |
|---|---|---|
| Số tiền nguyên dương | 0, số âm, số thập phân và số nguyên dương | Đầu vào, thông báo, dấu vết không chọn cấp cho đầu vào sai |
| Chứng từ trước chọn cấp | Số tiền hợp lệ nhưng thiếu chứng từ ở hai phía hoặc tại ngưỡng | Dấu vết trả lại và chứng minh chưa tạo cấp trước đó |
| Ngưỡng và luồng đủ điều kiện có liên quan | Dưới, đúng và trên 20 triệu với đủ chứng từ | Kết quả chọn cấp trong phiên bản cấu hình mới |

Trước khi kiểm tra, ghi bản sửa mới đang chờ kiểm chứng, giữ lịch sử phát hiện cũ. Thông báo hoàn thành chưa là bằng chứng đạt. Sau khi thử, chỉ cập nhật các yêu cầu có kết quả phù hợp trong phạm vi. Dữ liệu bắt đầu, phân quyền hoặc phần khác chưa được kiểm tra không tự trở thành đạt nhờ thông báo này.

### Bài tập 7

Các mục cần xác nhận có thể gồm:

- Đầu vào, đầu ra, điều kiện phân công và cách xử lý ngoại lệ của CR04.
- Vai trò được phép chạy, xem kết quả hoặc sửa quy tắc.
- Hiện vật phần mở rộng, phiên bản, phụ thuộc và gói phát hành.
- Môi trường đích, cách triển khai và cách khôi phục phù hợp với phạm vi.
- Bộ kiểm tra hành vi, dữ liệu, quyền và điểm nối; phần nào mới chỉ có bằng chứng 30 mẫu.
- Tài liệu vận hành, ghi nhận lỗi và đầu mối hỗ trợ.
- Người bảo trì, cách tiếp nhận thay đổi và phạm vi hỗ trợ sau cập nhật nền tảng.
- Phạm vi bàn giao hiện vật và quyền sử dụng cần được xác nhận trong thỏa thuận thực tế.
- Công sức, lịch và chi phí cần làm rõ, không tự coi đã nằm trong bản thử.

Việc cho phép tiếp tục hoàn thiện là một quyết định về bước tiếp theo, chưa chứng minh phần mở rộng sẵn sàng vận hành. Các giả định cần được ghi cùng người xác nhận trước khi đưa thành cam kết hoặc điều kiện chấp thuận.

## 17. Mẫu ghi nhận dùng trong hồ sơ BA

Một bảng dùng lại được cần giữ tối thiểu hai trục và phần công việc còn lại:

| Mã yêu cầu | Phạm vi, phiên bản và gói | Cách đáp ứng | Đã nằm trong phạm vi cung cấp? | Bằng chứng và giới hạn | Kết luận kiểm chứng | Việc còn lại, người phụ trách |
|---|---|---|---|---|---|---|
| Điền mã | Người dùng, kênh, dữ liệu, môi trường | Có sẵn / cấu hình / tùy chỉnh / kết hợp / chưa rõ | Có / chưa / cần xác nhận | Mã thử, hiện vật, dữ liệu và phần chưa thử | Đạt trong phạm vi / không đáp ứng / chưa chứng minh | Phát triển, cấu hình, thử, bàn giao hoặc xác nhận |

Với yêu cầu có nhiều thành phần, thêm các dòng con hoặc mô tả rõ từng phần thay vì ép một nhãn cho toàn bộ. Khi có phiên bản mới, giữ kết luận cũ và ghi bằng chứng mới gắn đúng phạm vi.

Bảng này giúp BA chuyển lời giới thiệu thành thông tin đủ để so sánh, đặc tả và nghiệm thu. Người đọc có thể thấy phương án sẽ thực hiện bằng cách nào, điều gì đã được chứng minh, phần nào còn là dự kiến và tổ chức phải bố trí những trách nhiệm nào để đưa kết quả vào sử dụng.
