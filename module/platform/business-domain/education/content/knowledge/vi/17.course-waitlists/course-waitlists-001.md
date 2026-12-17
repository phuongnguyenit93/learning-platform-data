# Điều kiện tham gia danh sách chờ của một lớp

> **Trọng tâm bài học:** xác định ai được tiếp nhận vào danh sách chờ của đúng lớp học phần, theo chương trình của khóa, cơ sở và phiên bản chính sách có hiệu lực. **Nguyên tắc cốt lõi:** chỉ xác nhận một mục chờ sau khi kiểm tra và ghi nhận thành công; mục chờ không thay thế lần đăng ký, không tự giữ suất và phải được xét lại khi cấp suất.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, mục chờ, lần đăng ký và lần thi trong một yêu cầu xin chờ.
- Lập bộ điều kiện tiếp nhận có căn cứ về chương trình theo khóa, cơ sở và phiên bản chính sách.
- Xét hồ sơ có tiên quyết, song hành, học lại, phúc khảo hoặc công nhận tín chỉ mà không suy diễn quyền học.
- Tính tải tín chỉ dự kiến và kiểm tra lịch của các thành phần bắt buộc trước khi kết luận.
- Thiết kế kết quả tiếp nhận, chống yêu cầu lặp và xử lý cạnh tranh vị trí cuối mà không xác nhận vượt giới hạn.

## 1. Danh sách chờ tiếp nhận điều gì?

Trong quản lý đào tạo, danh sách chờ ghi nhận người học muốn vào một **lớp học phần cụ thể** khi chưa có suất phù hợp để đăng ký ngay. Được tiếp nhận vào danh sách chờ không có nghĩa là đã đăng ký học phần, đã giữ chỗ hay chắc chắn sẽ được học.

Phân tích điều kiện tham gia cần trả lời ba câu hỏi khác nhau:

1. **Có được vào danh sách chờ không?** Kiểm tra tư cách người học, chương trình áp dụng, điều kiện học vụ và trạng thái lớp.
2. **Đứng ở đâu trong danh sách chờ?** Áp dụng quy tắc xếp thứ tự hoặc nhóm ưu tiên.
3. **Khi có suất, có được chuyển thành đăng ký chính thức không?** Kiểm tra lại điều kiện và thực hiện quy trình cấp suất.

Bài này tập trung vào câu hỏi thứ nhất, đồng thời chỉ rõ những kiểm tra phải được lặp lại ở bước thứ ba. Không dùng vị trí trong hàng chờ để thay cho điều kiện học vụ, và không coi một quyết định “đủ điều kiện” là bằng chứng đã có suất.

> Các mã trường, chương trình, kỳ học và chính sách trong bài đều là dữ liệu giả định để học phân tích nghiệp vụ. Khi áp dụng thực tế, mỗi quy tắc phải dẫn đến đúng cơ sở đào tạo, đối tượng áp dụng và phiên bản chính sách đã được phê duyệt.

## 2. Phân biệt các đối tượng trước khi đặt điều kiện

| Đối tượng | Ý nghĩa trong tình huống danh sách chờ |
|---|---|
| Học phần | Đơn vị kiến thức trong danh mục, có mã, số tín chỉ, quan hệ tiên quyết hoặc tương đương theo phiên bản |
| Lớp học phần | Một lần tổ chức dạy học phần trong một kỳ học, có lịch, sức chứa và nhóm đối tượng được nhận |
| Kỳ học | Phạm vi thời gian của việc mở lớp, đăng ký, tính tải học tập và áp dụng các mốc học vụ |
| Chương trình áp dụng cho khóa | Căn cứ xác định người học cần học gì, điều kiện tiên quyết nào và kết quả nào được công nhận |
| Lần đăng ký | Một lần người học đăng ký học phần qua lớp học phần; có trạng thái và kết quả riêng |
| Lần thi | Một lần dự đánh giá gắn với lần đăng ký hoặc cơ chế thi được trường cho phép; không đồng nhất với lần đăng ký |
| Mục danh sách chờ | Một yêu cầu chờ vào một lớp học phần, có vòng đời riêng, chưa phải lần đăng ký chính thức |

Ví dụ, học phần CT220 có hai lớp CT220-01 và CT220-02 trong kỳ 2027-HK1. Người học chờ CT220-01 không tự động được coi là đang chờ CT220-02. Nếu trường cho phép chờ “bất kỳ lớp nào của CT220”, đó phải là một loại yêu cầu có tập lớp chấp nhận được và cách chống nhận trùng suất được định nghĩa riêng.

Một lần đăng ký CT220 ở kỳ trước đã kết thúc không phải là đăng ký hiện hành trong kỳ này. Người học có thể cần đăng ký lại theo quy định học lại. Ngược lại, một lần thi lại hoặc hồ sơ phúc khảo chưa kết thúc không tự tạo quyền học lại hay quyền vào danh sách chờ.

Tương tự, hồ sơ trúng tuyển hoặc đã nộp học phí nhập học không tự chứng minh người học đã có tư cách đăng ký học phần. Phải xác định trạng thái nhập học và quyền đăng ký của đúng kỳ học.

## 3. Bộ dữ kiện tối thiểu để ra quyết định

Không thể quyết định chỉ từ mã sinh viên và số thứ tự trong hàng chờ. Hồ sơ xét cần liên kết được các dữ kiện sau:

| Nhóm dữ kiện | Những gì phải xác định |
|---|---|
| Cơ sở đào tạo | Trường hoặc đơn vị có thẩm quyền; cơ sở, hệ đào tạo nếu có khác biệt chính sách |
| Người học | Mã người học, khóa tuyển sinh, ngành/chương trình đang áp dụng, trạng thái học tập của kỳ cần đăng ký |
| Đối tượng đích | Mã lớp học phần, học phần, kỳ học, phiên bản lịch và nhóm suất được phép sử dụng |
| Thời điểm | Thời điểm nhận yêu cầu do hệ thống ghi nhận, múi giờ, cửa sổ tiếp nhận danh sách chờ |
| Hồ sơ học vụ | Kết quả đã chính thức hóa, lần đăng ký hiện hành, điều kiện học lại, quyết định công nhận tín chỉ hoặc miễn điều kiện |
| Ràng buộc | Giới hạn tín chỉ, lịch học, trạng thái hạn chế đăng ký và phạm vi của từng hạn chế |
| Danh sách chờ | Yêu cầu đang có, trạng thái của từng yêu cầu, giới hạn số danh sách được tham gia |
| Căn cứ chính sách | Mã, phiên bản, ngày hiệu lực và phạm vi áp dụng của từng quy tắc liên quan |

“Khóa” không đủ để suy ra chương trình nếu người học đã chuyển ngành, chuyển chương trình hoặc có quyết định chuyển tiếp. Cần lấy **chương trình áp dụng đã được xác nhận cho hồ sơ người học**, cùng quyết định điều chỉnh nếu có.

Cũng không được chỉ lấy chương trình mới nhất của trường rồi áp cho toàn bộ sinh viên. Một học phần tiên quyết trong chương trình khóa 2027 có thể khác chương trình khóa 2025.

## 4. Xây dựng một chính sách minh họa có phạm vi rõ ràng

Xét Trường Đại học Minh An, giả định có chính sách **MA-WL-2027.1** dành cho hệ đại học chính quy, kỳ 2027-HK1. Sinh viên khóa K2025 ngành Kỹ thuật phần mềm được xét theo chương trình **CT-KTPM-K2025.v2** đang áp dụng cho hồ sơ của họ.

Các điều kiện dưới đây chỉ có giá trị trong tình huống này:

| Mã | Điều kiện của MA-WL-2027.1 |
|---|---|
| WL01 | Người học có trạng thái cho phép đăng ký trong kỳ 2027-HK1; không có hạn chế đăng ký đang hiệu lực đối với yêu cầu này |
| WL02 | Lớp còn hoạt động, cho phép danh sách chờ và yêu cầu đến trong cửa sổ tiếp nhận |
| WL03 | Chưa có suất có thể đăng ký trực tiếp cho đúng nhóm đối tượng của người học; danh sách chờ còn khả năng tiếp nhận |
| WL04 | Học phần thuộc chương trình áp dụng hoặc đã có quyết định cho phép học thay thế/học bổ sung phù hợp |
| WL05 | Điều kiện tiên quyết, học trước, song hành và học lại được thỏa mãn theo quy tắc áp dụng |
| WL06 | Không trùng lịch học đã công bố; tải tín chỉ hiện hành cộng học phần đích không vượt mức được duyệt |
| WL07 | Chưa đăng ký hiện hành học phần này trong kỳ; chưa có mục chờ còn hiệu lực cho cùng học phần trong kỳ |
| WL08 | Có đủ dữ liệu đã được xác nhận để kết luận; ngoại lệ chỉ có giá trị trong phạm vi đã được phê duyệt |

Chính sách giả định này **không giữ suất và không cộng tín chỉ chính thức** khi vào danh sách chờ. Tuy nhiên, nó vẫn kiểm tra khả năng đáp ứng tải tín chỉ nếu được nhận lớp ngay tại thời điểm xét.

Một cơ sở khác có thể cho phép chờ nhiều lớp cùng học phần, chờ có điều kiện hoặc giải quyết trùng lịch sau. Khi đó cần mô hình hóa đúng chính sách của cơ sở ấy, không đổi những lựa chọn trên thành quy tắc chung của giáo dục đại học.

## 5. Các nhóm điều kiện cần phân tích

### 5.1. Tư cách đăng ký và hạn chế học vụ

Cần kiểm tra người học có quyền thực hiện yêu cầu trong đúng kỳ học hay không, chẳng hạn:

- Đã hoàn tất bước nhập học cần thiết để mở quyền đăng ký.
- Không ở trạng thái bảo lưu, thôi học hoặc tạm dừng mà chính sách không cho phép đăng ký.
- Không có quyết định hạn chế đăng ký đang có hiệu lực và áp dụng cho yêu cầu này.
- Nếu hạn chế xuất phát từ học phí hoặc nghĩa vụ tài chính, phải xét đúng loại hạn chế, hạn xử lý và ngoại lệ của trường.

Không dùng quy tắc “còn công nợ thì cấm chờ” nếu chưa có chính sách cho phép kết luận đó. Một khoản chưa đến hạn, một khoản đang được gia hạn và một quyết định khóa đăng ký là các sự kiện khác nhau.

Trạng thái đủ điều kiện cũng có thể thay đổi sau khi đã vào hàng chờ. Vì vậy hồ sơ tiếp nhận cần ghi thời điểm kiểm tra, không mô tả kết luận như một quyền có hiệu lực vĩnh viễn.

### 5.2. Lớp học phần, cửa sổ tiếp nhận và nhóm suất

Cần tách ít nhất bốn khái niệm:

- Thời gian mở đăng ký chính thức.
- Thời gian cho phép gia nhập danh sách chờ.
- Hạn cuối cho phép nhận thêm người vào lớp.
- Hạn phản hồi một lời mời nhận suất.

Bốn khoảng thời gian này có thể khác nhau. Danh sách chờ vẫn có người không có nghĩa là trường còn được phép bổ sung người học vào lớp.

Với cửa sổ tiếp nhận, nên diễn đạt rõ biên. Ví dụ: bắt đầu được tính, kết thúc không được tính, sử dụng thời gian máy chủ theo múi giờ của trường. Yêu cầu đến đúng thời điểm kết thúc sẽ không được tiếp nhận theo cách định nghĩa này.

“Lớp đầy” cũng phải xét theo nhóm suất. Lớp có thể còn hai suất dành riêng cho một chương trình khác, nhưng người học đang xét không được dùng hai suất đó. Ngược lại, nếu còn suất mà người học được phép đăng ký trực tiếp, chính sách MA-WL-2027.1 sẽ hướng họ sang đăng ký thay vì tạo mục chờ.

Phải phân biệt sức chứa của lớp và giới hạn độ dài danh sách chờ. Tăng sức chứa lớp không tự làm thay đổi giới hạn tiếp nhận hàng chờ, và ngược lại.

### 5.3. Quan hệ với chương trình theo khóa

Đầu tiên, xác định học phần có thể được học theo chương trình đang áp dụng:

- Học phần bắt buộc hoặc tự chọn hợp lệ.
- Học phần thay thế đã được duyệt.
- Học phần ngoài chương trình được phép học theo cơ chế riêng.
- Học phần cần học lại hoặc cải thiện theo quy định áp dụng.

Tiếp theo, tra điều kiện của đúng phiên bản chương trình. Không chỉ so tên học phần hoặc mã gần giống nhau.

Ví dụ giả định: trong CT-KTPM-K2025.v2, CT220 yêu cầu đạt CT110; CT210 là học phần song hành. Muốn kiểm tra một sinh viên khóa K2025, phải dùng quan hệ này hoặc quyết định chuyển tiếp áp dụng cho họ, không dùng sơ đồ điều kiện của khóa khác.

Cần làm rõ thêm:

- CT210 phải đã đăng ký thành công hay được phép đăng ký đồng thời trong một gói?
- Chờ CT210 có được tính là đáp ứng song hành không?
- Nếu sau đó hủy CT210, mục chờ CT220 bị xử lý thế nào?
- Miễn điều kiện CT110 có đồng nghĩa với được ghi nhận tín chỉ CT110 không?

Trong ví dụ MA-WL-2027.1, CT210 phải đã có lần đăng ký hiện hành hợp lệ. Chỉ có tên trong danh sách chờ CT210 không được tính là đáp ứng điều kiện song hành. Miễn điều kiện và công nhận tín chỉ là hai quyết định khác nhau, dù cả hai có thể ảnh hưởng đến việc xét CT220.

### 5.4. Kết quả học tập, phúc khảo và công nhận tín chỉ

Nguồn chứng minh hoàn thành tiên quyết có thể là:

- Kết quả học phần đã chính thức hóa và đáp ứng ngưỡng của quy tắc.
- Quyết định công nhận tín chỉ có hiệu lực, đã được ánh xạ tới điều kiện cần kiểm tra.
- Quyết định miễn điều kiện có thẩm quyền, còn hiệu lực và đúng phạm vi.

Không tự quy đổi một kết quả ở trường khác thành CT110 chỉ vì nội dung hoặc tên gần giống. Quyết định công nhận cần nêu học phần hoặc nhóm yêu cầu được đáp ứng, phạm vi chương trình và thời điểm có hiệu lực.

Phúc khảo cần được xem như một hồ sơ đang xử lý cho đến khi kết quả điều chỉnh được phê duyệt và chính thức hóa. Việc đã nộp đơn hoặc được giảng viên báo dự kiến tăng điểm không đủ để coi là đã đạt tiên quyết.

Theo chính sách minh họa:

- Kết quả chính thức hiện tại là chưa đạt, phúc khảo chưa có quyết định: chưa thỏa điều kiện CT110.
- Đã có kết quả điều chỉnh chính thức đạt, nhưng dữ liệu chưa đồng bộ: chuyển kiểm tra hồ sơ, không tự mặc định đạt hoặc sai.
- Có quyết định công nhận CT110 còn hiệu lực và áp dụng cho chương trình đang xét: dùng quyết định đó làm bằng chứng.
- Quyết định chỉ công nhận số tín chỉ tự chọn, không xác nhận tương đương CT110: không tự coi là đạt tiên quyết CT110.

Phải lưu căn cứ thực sự đã được dùng, kể cả phiên bản kết quả nếu dữ liệu có điều chỉnh.

### 5.5. Học lại và cải thiện điểm

Cần phân biệt nhu cầu của người học:

- Học lại do lần đăng ký trước chưa đạt.
- Học cải thiện sau khi đã đạt.
- Thi lại trong phạm vi một lần đăng ký.
- Học lại sau khi quy định chương trình hoặc mã học phần đã thay đổi.

Quyền học lại hay cải thiện có thể khác nhau về số lần, điều kiện, lớp được phép vào và cách tính kết quả. Bài toán tiếp nhận danh sách chờ chỉ xác nhận người học được phép xin học trong trường hợp đó, không tự quyết định kết quả nào sẽ được dùng khi tính điểm tích lũy.

Một lần đăng ký đã kết thúc ở kỳ trước không gây lỗi “đã đăng ký trong kỳ này”. Nhưng nếu chính sách không cho phép cải thiện một học phần đã đạt, người học vẫn bị từ chối theo quy tắc cải thiện, không phải theo quy tắc chống đăng ký trùng.

### 5.6. Trùng lịch và tải tín chỉ

Điều kiện trùng lịch cần xác định những lịch nào được so sánh:

- Lịch của lớp đích, bao gồm các thành phần bắt buộc như lý thuyết, thực hành.
- Lịch của những lần đăng ký hiện hành được tính vào kiểm tra.
- Phiên bản lịch, cách xác định tuần học và các buổi học khác nhau.
- Lịch thi, nếu cơ sở có quy định kiểm tra riêng ở giai đoạn này.

Hai buổi cùng thứ và cùng giờ chưa chắc trùng nếu diễn ra ở các tuần không giao nhau. Ngược lại, chỉ kiểm tra buổi lý thuyết mà bỏ buổi thực hành có thể tiếp nhận sai.

Trong MA-WL-2027.1, kiểm tra lịch học đã công bố là bắt buộc; lịch thi được kiểm tra theo quy trình thi riêng, không suy ra “không trùng lịch học” đồng nghĩa với “không trùng lịch thi”. Nếu lớp đích chưa có đủ lịch học để kiểm tra, yêu cầu phải chờ xử lý theo WL08, chưa được xác nhận vào hàng chờ.

Về tín chỉ, giả sử giới hạn được duyệt là 20, người học đang có 18 tín chỉ và lớp đích là 3 tín chỉ. Dù hàng chờ không làm tăng tín chỉ chính thức, yêu cầu vẫn chưa đạt WL06 vì 18 + 3 > 20.

Nếu người học chờ hai học phần khác nhau, mỗi học phần riêng lẻ có thể vừa giới hạn. Không cộng toàn bộ tín chỉ đang chờ thành tải đã đăng ký khi chính sách không quy định như vậy. Tuy nhiên, sau khi một học phần được đăng ký thành công, phải dùng tải mới để xét lời mời hoặc chuyển đăng ký học phần còn lại.

### 5.7. Chống yêu cầu trùng và chờ nhiều lớp

Khóa kiểm tra trùng phải phản ánh quy tắc của trường:

| Tình huống | Theo MA-WL-2027.1 |
|---|---|
| Đang chờ cùng lớp, gửi lại yêu cầu | Trả về mục chờ hiện có; không tạo mục mới và không đổi thời điểm xếp hàng |
| Đang chờ lớp khác của cùng học phần, cùng kỳ | Không tiếp nhận thêm mục chờ |
| Đã đăng ký học phần trong kỳ, muốn chờ lớp khác | Không tiếp nhận qua luồng thông thường; cần quy trình đổi lớp nếu trường có |
| Đã học học phần ở kỳ trước | Kiểm tra quyền học lại/cải thiện, không coi là trùng đăng ký hiện hành |
| Đã rút khỏi hàng chờ và xin vào lại | Xét lại điều kiện; nếu được nhận thì tạo lượt chờ mới theo thời điểm mới |

Nếu một trường cho phép chờ nhiều lớp của cùng học phần, cần xác định cách hủy các mục còn lại sau khi nhận một lớp, tránh một người giữ nhiều suất không phù hợp. Đây là chính sách khác, không thể chỉ bỏ điều kiện chống trùng rồi giữ nguyên toàn bộ luồng xử lý.

## 6. Kết quả xét điều kiện phải có ý nghĩa rõ ràng

Không nên gom mọi trường hợp vào một nhãn “không thành công”.

| Kết quả nghiệp vụ | Ý nghĩa | Có vị trí chính thức trong hàng chờ? |
|---|---|---|
| Được tiếp nhận | Đủ điều kiện và mục chờ đã được ghi nhận thành công | Có |
| Đã có mục chờ | Yêu cầu lặp lại, trả về mục còn hiệu lực | Có, giữ nguyên mục cũ |
| Đăng ký trực tiếp | Hiện có suất phù hợp; yêu cầu cần đi theo luồng đăng ký | Chưa tạo mục chờ |
| Không đủ điều kiện | Có căn cứ xác định một hoặc nhiều điều kiện chưa đạt | Không |
| Chờ xác minh hồ sơ | Thiếu, mâu thuẫn dữ liệu hoặc cần quyết định có thẩm quyền | Không, trừ khi trường có cơ chế chờ có điều kiện riêng |
| Không thể xử lý kỹ thuật | Chưa thể ghi nhận hoặc kiểm tra do lỗi hệ thống | Không được khẳng định đã vào hàng chờ |

Kết luận “chờ xác minh” không được âm thầm chiếm thứ tự trước người đã đủ điều kiện. Nếu trường có cơ chế bảo lưu thời điểm nộp hồ sơ hoặc xếp hàng có điều kiện, phải nêu rõ chính sách đó và điều kiện mất hiệu lực.

Thông báo cần chỉ ra nguyên nhân có thể hiểu được. Ví dụ:

> Chưa thể tham gia danh sách chờ CT220-01: kết quả chính thức hiện tại chưa đáp ứng tiên quyết CT110 theo CT-KTPM-K2025.v2. Hồ sơ phúc khảo chưa có quyết định điều chỉnh chính thức. Bạn có thể gửi lại yêu cầu sau khi kết quả có hiệu lực.

Không hứa sẽ tự động nhận lại yêu cầu khi kết quả thay đổi nếu hệ thống không có cơ chế đó.

## 7. Luồng tiếp nhận và các điểm phải kiểm tra lại

Luồng nghiệp vụ có thể tổ chức như sau:

1. Nhận yêu cầu gắn với người học, lớp đích và kỳ học.
2. Xác định chương trình áp dụng, chính sách và các quyết định cá nhân liên quan.
3. Kiểm tra mục chờ hiện có để tránh tạo trùng khi người học gửi lại.
4. Kiểm tra tư cách, điều kiện học phần, lịch, tín chỉ và dữ liệu cần thiết.
5. Ngay trước khi ghi nhận, xác nhận lại trạng thái lớp, cửa sổ tiếp nhận, suất phù hợp, hạn mức hàng chờ và yêu cầu trùng.
6. Ghi nhận mục chờ cùng căn cứ xét và thông báo kết quả đã xác nhận.

```mermaid
flowchart TD
    A["Nhận yêu cầu chờ đúng người, lớp và kỳ"] --> B{"Có mục chờ cùng lớp còn hiệu lực?"}
    B -->|Có| C["Trả mục cũ, giữ thứ tự đã xác nhận"]
    B -->|Không| D["Xác định chương trình, cơ sở và chính sách"]
    D --> E{"Đủ dữ liệu đã xác nhận?"}
    E -->|Không| F["Chờ xác minh, chưa có vị trí chờ"]
    E -->|Có| G{"Đạt điều kiện học vụ, lịch và tín chỉ?"}
    G -->|Không| H["Từ chối kèm căn cứ cụ thể"]
    G -->|Có| I["Xác nhận lại lớp, cửa sổ, suất và hạn mức tại điểm ghi nhận"]
    I --> J{"Có suất đăng ký trực tiếp phù hợp?"}
    J -->|Có| K["Hướng sang đăng ký, không tự tạo lần đăng ký"]
    J -->|Không| L{"Còn vị trí và không phát sinh trùng?"}
    L -->|Không| M["Trả kết quả hiện tại, không xác nhận thêm vị trí"]
    L -->|Có| N["Ghi nhận mục chờ cùng bằng chứng xét"]
    N --> O{"Ghi nhận được xác nhận thành công?"}
    O -->|Có| P["Thông báo đã vào hàng chờ, chưa giữ suất"]
    O -->|Không| Q["Thông báo chưa xác nhận; tra cứu trước khi thử lại"]
```

Sơ đồ biểu diễn các điểm quyết định nghiệp vụ, không bắt buộc một thiết kế kỹ thuật cụ thể. Việc trả mục cũ chỉ xác nhận kết quả đã ghi nhận; không tạo quyền đăng ký mới hoặc kéo dài hiệu lực của mục chờ. Ở bước xác nhận lại, lớp đóng hoặc hết cửa sổ phải dừng tiếp nhận dù hồ sơ vừa đạt kiểm tra học vụ.

Thứ tự trình bày không có nghĩa một ảnh chụp dữ liệu ở bước đầu đủ đảm bảo cho mọi bước sau. Những dữ kiện có thể thay đổi trong lúc xử lý phải được kiểm soát tại điểm quyết định.

Một mục chờ nên giữ được:

- Người học, lớp học phần, học phần và kỳ học.
- Chương trình áp dụng và phiên bản chính sách đã dùng.
- Thời điểm tiếp nhận được xác nhận và trạng thái mục chờ.
- Những kết quả, quyết định công nhận hoặc ngoại lệ đã làm căn cứ.
- Kết quả kiểm tra và lý do từ chối, nếu có.
- Quan hệ với mục chờ cũ nếu đây là một lượt xin lại.

Lưu vết không đồng nghĩa sao chép toàn bộ hồ sơ học tập vào hàng chờ. Chỉ giữ dữ kiện hoặc tham chiếu cần thiết cho việc giải thích và kiểm tra quyết định, theo quyền truy cập phù hợp.

## 8. Tranh suất cuối và giới hạn hàng chờ

### 8.1. Suất lớp thay đổi trong khi đang xin chờ

Giả sử hai người cùng nhìn thấy lớp đã đầy. Trong lúc họ gửi yêu cầu chờ, một sinh viên khác hủy đăng ký và giải phóng suất cuối.

Nếu chỉ dựa vào màn hình ban đầu, hệ thống có thể vừa tiếp nhận người vào hàng chờ, vừa cho một người khác đăng ký trực tiếp mà không tôn trọng quy tắc cấp suất. Cần xác định:

- Người đang chờ có được ưu tiên với suất vừa mở hay không?
- Suất được giữ cho một lời mời hay vẫn mở đăng ký trực tiếp?
- Yêu cầu mới đến được tiếp nhận vào hàng chờ hay chuyển sang luồng đăng ký?
- Khi nào suất được coi là đã cấp hoặc đang được giữ?

Quyền nhận suất phải theo chính sách cấp suất của trường, không theo việc người nào làm mới màn hình nhanh hơn. Luồng gia nhập danh sách chờ không được tự tạo một lần đăng ký chỉ vì thấy có suất.

### 8.2. Vị trí cuối của hàng chờ

Giả sử hàng chờ chỉ còn một vị trí và hai yêu cầu đều đủ điều kiện đến gần nhau. Không thể xác nhận cả hai dựa trên cùng giá trị “còn một vị trí”.

Yêu cầu nghiệp vụ tối thiểu là:

- Không vượt giới hạn tiếp nhận đã cấu hình.
- Không tạo hai mục chờ còn hiệu lực cho cùng người học trong phạm vi bị cấm trùng.
- Có cách phân định thứ tự tiếp nhận khi các yêu cầu cạnh tranh.
- Chỉ thông báo “đã vào danh sách chờ” sau khi việc ghi nhận thực sự thành công.

Nếu hai yêu cầu có cùng độ chính xác thời gian được hiển thị, cần tiêu chí phân xử ổn định, chẳng hạn số thứ tự do hệ thống cấp khi ghi nhận. Không lấy thời gian do thiết bị người học tự gửi làm căn cứ duy nhất.

## 9. Đủ điều kiện vào hàng chờ không thay thế việc xét khi có suất

Các điều kiện cần được kiểm tra lại trước khi chuyển sang đăng ký chính thức, vì trong thời gian chờ:

- Người học có thể đăng ký thêm lớp dẫn đến vượt tín chỉ hoặc trùng lịch.
- Điều kiện song hành có thể mất do người học hủy lớp khác.
- Lịch lớp đích có thể thay đổi.
- Quyết định hạn chế đăng ký có thể bắt đầu hoặc hết hiệu lực.
- Kết quả phúc khảo hoặc công nhận tín chỉ có thể được cập nhật.
- Lớp có thể bị đóng, hủy hoặc thay đổi phạm vi đối tượng.

Cần tách ba hành vi: **gửi lời mời**, **giữ suất trong thời gian phản hồi** và **đăng ký thành công**. Hệ thống có thể có hoặc không có cả ba, tùy chính sách. Một mục chờ chuyển sang “được mời” chưa đủ để khẳng định đã có lần đăng ký hợp lệ.

Nếu lúc nhận suất người học không còn đủ điều kiện, phải áp dụng quy tắc xử lý đã công bố: bỏ qua tạm thời, yêu cầu khắc phục trong hạn hay kết thúc mục chờ. Không tự ý chuyển người học xuống cuối hàng hoặc giữ suất vô thời hạn.

## 10. Thay đổi chính sách và xử lý ngoại lệ

Một quyết định tiếp nhận cần ghi chính sách đã dùng tại thời điểm đó. Tuy nhiên, việc lưu phiên bản cũ không có nghĩa mọi lần xét sau đều phải dùng phiên bản cũ.

Ví dụ, trường ban hành MA-WL-2027.2 giữa đợt đăng ký. Tài liệu chuyển tiếp cần xác định:

- Yêu cầu mới dùng phiên bản nào từ thời điểm nào?
- Mục chờ đã nhận có được giữ nguyên điều kiện hay phải xét lại?
- Điều kiện nào phải dùng trạng thái hiện tại khi cấp suất?
- Kết quả xét lại không đạt ảnh hưởng đến vị trí và quyền phản hồi ra sao?

Nếu chưa có quy tắc chuyển tiếp, không tự chọn phiên bản có lợi hoặc bất lợi cho người học. Chuyển vấn đề đến đơn vị có thẩm quyền và ghi nhận điểm chưa đủ căn cứ.

Ngoại lệ cũng cần có phạm vi. Một quyết định miễn tiên quyết CT110 không mặc nhiên cho phép vượt tín chỉ, bỏ qua trùng lịch hoặc được ưu tiên nhận suất. Hồ sơ ngoại lệ cần nêu người được áp dụng, học phần/lớp/kỳ học, điều kiện được miễn, người phê duyệt và thời hạn.

## Sản phẩm mẫu: hồ sơ tiếp nhận đầu-cuối

Ca giả định này cụ thể hóa MA-WL-2027.1 tại cơ sở MA-CS1, nơi chính sách được xác nhận có hiệu lực cho hệ chính quy, K2025, kỳ 2027-HK1. Riêng ca này không có nhóm ưu tiên; các mục chờ hợp lệ được xếp theo thứ tự ghi nhận do hệ thống cấp. Không dùng quy tắc thứ tự này để suy ra chính sách chung của mọi trường.

### Dữ kiện và diễn tiến

| Dữ kiện tại t0 | Giá trị được xác nhận |
|---|---|
| Người học | SV-MA-031, K2025, chương trình CT-KTPM-K2025.v2, cơ sở MA-CS1 |
| Phạm vi học phần | CT220 thuộc chương trình CT-KTPM-K2025.v2; người học được phép học lần đầu |
| Tư cách | Được đăng ký kỳ 2027-HK1, không có hạn chế đang hiệu lực |
| Lớp đích | CT220-01, học phần CT220, 3 tín chỉ, còn hoạt động và được phép mở hàng chờ |
| Suất và hàng chờ | Không còn suất trực tiếp phù hợp; hàng chờ có 8/10 mục còn hiệu lực |
| Thời điểm | t0 là thời gian máy chủ theo UTC+07:00, nằm trong cửa sổ tiếp nhận đã công bố |
| Tiên quyết | Quyết định CN-031 có hiệu lực trước t0, xác nhận tương đương CT110 cho CT-KTPM-K2025.v2 |
| Song hành | Lần đăng ký CT210 đang hiệu lực trong kỳ này |
| Lịch và tải | Lịch CT220-01 phiên bản L3 đủ lý thuyết, thực hành; không giao lịch đang học; tải 17, giới hạn được duyệt 20 |
| Chống trùng | Chưa đăng ký CT220 trong kỳ, chưa có mục chờ CT220 ở bất kỳ lớp nào trong kỳ |

Đơn vị tiếp nhận xác định đúng căn cứ áp dụng, xét WL01–WL08 và xác nhận lại dữ kiện biến động ngay trước khi ghi. Tải dự kiến là 17 + 3 = 20 nên đạt WL06. CN-031 đáp ứng tiên quyết vì công nhận đúng tương đương CT110, không phải chỉ cộng tín chỉ tự chọn. Không có thay đổi cạnh tranh tại điểm ghi nhận, nên mục chờ WL-031 được xác nhận thành công, đứng thứ 9 trong ca này; tải đăng ký vẫn là 17.

### Đầu ra hoàn chỉnh: phiếu quyết định và điều kiện nghiệm thu

| Trường trên phiếu | Nội dung đầu ra |
|---|---|
| Mã mục chờ | WL-031 |
| Người học, đích yêu cầu | SV-MA-031; CT220-01; CT220; 2027-HK1; MA-CS1 |
| Kết quả | Được tiếp nhận, mục chờ còn hiệu lực |
| Căn cứ | MA-WL-2027.1; CT-KTPM-K2025.v2; các điều kiện WL01–WL08 đạt tại t0 |
| Bằng chứng chính | Tham chiếu CN-031, lần đăng ký CT210, lịch L3, tải 17 và giới hạn 20; kết quả kiểm tra tư cách và chống trùng |
| Xác nhận ghi nhận | t0 theo máy chủ UTC+07:00; số thứ tự ghi nhận tương ứng vị trí 9 trong ca này |
| Ảnh hưởng đến quyền học | Không tạo lần đăng ký CT220; không giữ suất; không cộng tín chỉ chính thức |
| Kiểm tra tiếp theo | Xét lại điều kiện hiện hành trước khi cấp suất theo quy trình áp dụng |
| Thông báo | Đã vào danh sách chờ CT220-01, mã WL-031; đây chưa phải đăng ký học chính thức |

| Mã | Given – When – Then dùng để nghiệm thu |
|---|---|
| AC01 | **Given** dữ kiện tại t0 như trên, **When** việc ghi nhận được xác nhận thành công, **Then** chỉ có một WL-031, hàng chờ tăng từ 8 lên 9 và tải chính thức vẫn là 17. |
| AC02 | **Given** WL-031 còn hiệu lực nhưng người học chưa thấy thông báo, **When** gửi lại cùng yêu cầu, **Then** trả WL-031 cùng thời điểm, thứ tự cũ; không tạo mục thứ 10. |
| AC03 | **Given** một yêu cầu độc lập có cùng dữ kiện nhưng CN-031 chỉ công nhận tín chỉ tự chọn và chưa có bằng chứng đạt CT110 khác, **When** xét WL05, **Then** không tiếp nhận vì chưa đáp ứng tiên quyết; không mượn kết luận của hồ sơ SV-MA-031. |
| AC04 | **Given** một vị trí hàng chờ cuối được người khác ghi nhận trước, **When** yêu cầu mới đến điểm ghi nhận, **Then** không thông báo đã vào hàng chờ và không vượt giới hạn; hồ sơ đủ học vụ vẫn có thể không được tiếp nhận vì hết chỗ chờ. |

Ba lựa chọn thiết kế cần giữ:

1. **Gắn bằng chứng với đúng phạm vi:** lưu tham chiếu CN-031 và phiên bản chương trình để giải thích vì sao CT110 được đáp ứng; không chỉ lưu một cờ “đã học tiên quyết”.
2. **Tách kết luận học vụ khỏi ghi nhận hàng chờ:** đủ điều kiện chưa chắc còn vị trí tại lúc ghi. Điều này ngăn thông báo thành công sớm khi nhiều người tranh vị trí cuối.
3. **Tách mục chờ khỏi lần đăng ký và giữ suất:** phiếu ghi rõ ảnh hưởng bằng không đến tải chính thức. Khi có suất, tải và lịch mới phải được xét lại, không dùng phiếu cũ thay cho xét cấp suất.

Nhánh ngoại lệ AC02 bảo vệ người học khi gửi lại sau mất phản hồi. Nếu hệ thống chưa xác định lần ghi đầu đã thành công hay chưa, thông báo “chưa xác nhận, đang kiểm tra” và tra cứu theo yêu cầu trước khi thử tạo lại; không cấp một vị trí mới chỉ để bù cho lỗi hiển thị.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thông báo “đã đăng ký CT220” ngay khi nhận mục chờ | Gộp mục chờ với lần đăng ký, khiến người học tưởng đã có lớp và nhà trường tính sai tải | Sai: cộng 3 tín chỉ ngay khi vào chờ. Đúng: xác nhận mã mục chờ, giữ tải cũ và chỉ tạo lần đăng ký qua quy trình cấp suất. |
| Lấy chương trình mới nhất để xét mọi khóa, mọi cơ sở | Không xác định phạm vi chính sách; sinh viên K2025 có thể bị áp tiên quyết của K2027 | Tra chương trình đã gán cho hồ sơ, cơ sở và điều khoản chuyển tiếp; lưu mã phiên bản dùng cho quyết định. |
| Coi đơn phúc khảo đang mở là đã đạt tiên quyết | Nhầm yêu cầu sửa điểm với kết quả có hiệu lực; tiếp nhận người chưa đủ điều kiện | Dùng kết quả chính thức hiện tại; khi có quyết định nhưng chưa đồng bộ thì chuyển xác minh, chưa cấp vị trí. |
| Coi mọi công nhận tín chỉ là tương đương CT110 | Bỏ qua phạm vi và ánh xạ quyết định, làm sai chuỗi tiên quyết | Đối chiếu đúng CT110 hoặc yêu cầu được miễn, chương trình và ngày hiệu lực; công nhận tín chỉ tự chọn đơn thuần không đủ. |
| Chỉ so lịch lý thuyết hoặc chỉ so thứ, giờ | Bỏ thành phần thực hành hoặc tuần học; có thể bỏ sót trùng hoặc từ chối nhầm | So toàn bộ buổi bắt buộc theo ngày/tuần và phiên bản lịch; lịch thiếu thì chờ xác minh theo WL08. |
| Tạo mục mới mỗi lần người học bấm lại hoặc cho cả hai người vào vị trí cuối | Dựa vào ảnh chụp số chỗ ban đầu, thiếu kiểm tra trùng tại điểm ghi; vượt hạn mức và đổi thứ tự bất công | Trả mục cũ cho yêu cầu lặp; xác nhận vị trí cuối theo thứ tự ghi nhận ổn định, chỉ báo thành công cho lượt đã được ghi nhận. |
| Cho học lại đồng nghĩa với miễn mọi điều kiện | Nhầm quyền học lại với quyền vượt lịch, tín chỉ hoặc tiên quyết; nhận sai hồ sơ | Xét riêng quyền học lại và các điều kiện còn lại; ngoại lệ chỉ miễn đúng điều kiện, lớp/kỳ và thời hạn được duyệt. |

## Bài thực hành

### Bài 1. Xét các hồ sơ độc lập

Sử dụng chính sách giả định MA-WL-2027.1 và CT-KTPM-K2025.v2 ở trên. Xét từng hồ sơ độc lập tại cùng thời điểm tiếp nhận:

- CT220-01 mở trong kỳ 2027-HK1, có 3 tín chỉ, đang đầy đối với nhóm sinh viên được xét.
- Danh sách chờ đang mở, còn hai vị trí. Không cộng dồn các hồ sơ trong bài tập này.
- CT220 yêu cầu đạt CT110 và có đăng ký hiện hành CT210.
- Giới hạn tải tín chỉ được duyệt của từng người là 20.
- Không có hạn chế đăng ký hay ngoại lệ cá nhân, trừ dữ kiện được nêu.
- Lịch học CT220-01 đã công bố đầy đủ. “Không trùng lịch” dưới đây nói về toàn bộ lịch học bắt buộc.
- Mỗi người thuộc K2025, áp dụng CT-KTPM-K2025.v2 và có tư cách đăng ký kỳ này.

| Hồ sơ | Dữ kiện riêng |
|---|---|
| A | Đạt CT110 chính thức; đang đăng ký CT210; tổng tải hiện hành 17 tín chỉ; không trùng lịch; chưa có mục chờ CT220 |
| B | CT110 đang có kết quả chính thức chưa đạt; đã nộp phúc khảo nhưng chưa có quyết định; đang đăng ký CT210; tải 15 tín chỉ; không trùng lịch |
| C | Chưa học CT110 tại trường; có quyết định công nhận tương đương CT110 đã có hiệu lực cho chương trình đang xét; đang đăng ký CT210; tải 16 tín chỉ; không trùng lịch |
| D | Đủ tiên quyết và song hành; tải 18 tín chỉ; không trùng lịch |
| E | Đủ điều kiện học vụ; tải 16 tín chỉ; không trùng lịch; đã có mục chờ còn hiệu lực ở lớp CT220-02 trong cùng kỳ |
| F | Lần đăng ký CT220 ở kỳ trước đã kết thúc và chưa đạt; chính sách học lại cho phép đăng ký lại; đã đạt CT110, đang đăng ký CT210; tải 16 tín chỉ; lịch thực hành CT220-01 trùng một lớp đang học |
| G | Đã có mục chờ CT220-01 còn hiệu lực; gửi lại cùng yêu cầu sau khi không thấy màn hình xác nhận |

Hãy xác định với từng hồ sơ:

1. Kết quả tiếp nhận và điều kiện quyết định kết quả đó.
2. Bằng chứng cần giữ để giải thích quyết định.
3. Có phát sinh lần đăng ký chính thức hoặc giữ suất hay không?

### Bài 2. Cửa sổ tiếp nhận và suất dành riêng

Xét độc lập từng yêu cầu tại MA-CS1, MA-WL-2027.1. Cửa sổ chờ CT330-01 là từ 08:00 đến trước 10:00 ngày 16/08/2027 theo UTC+07:00; giờ nhận lấy từ máy chủ. Lớp hoạt động, hàng chờ còn 3 vị trí; mọi điều kiện học vụ, tải, lịch và chống trùng đều đạt.

- H1 nhận lúc 09:59:59; lớp còn 2 suất nhưng cả hai dành riêng cho chương trình khác, H1 không có quyền sử dụng.
- H2 nhận đúng 10:00:00; không còn suất trực tiếp phù hợp.
- H3 nhận lúc 09:30:00; còn 1 suất phù hợp cho H3 và không có người chờ trước hoặc suất được giữ.

Yêu cầu đầu ra: bảng ba kết quả tiếp nhận, căn cứ về thời gian/nhóm suất và việc có hay không có lần đăng ký tự động. Không cộng dồn các yêu cầu.

### Bài 3. Tranh vị trí cuối và gửi lại sau mất phản hồi

CT440-01 tại MA-CS1 đang đầy, hàng chờ tối đa 10 và đã có 9 mục. X và Y đều đạt mọi điều kiện theo MA-WL-2027.1, không có mục cũ. Chính sách của ca này dùng thứ tự ghi nhận hệ thống, không có nhóm ưu tiên. Khi cùng xin chờ, Y ghi nhận thành công trước, nhận mã WL-Y và thứ tự 10; X đến điểm ghi nhận sau. Y bị mất phản hồi và gửi lại; hạn tiếp nhận vẫn mở, WL-Y chưa bị rút hoặc hết hiệu lực.

Yêu cầu đầu ra: kết quả cho lần đầu của Y, X, lần gửi lại của Y; số mục còn hiệu lực cuối cùng; hai bằng chứng cần có để giải thích thứ tự mà không lấy đồng hồ thiết bị làm chuẩn.

### Bài 4. Học lại, cập nhật điều kiện và phiên bản chính sách

Người học Z tại MA-CS1, K2025, CT-KTPM-K2025.v2, được phép học lại CT220 do lần đăng ký kỳ trước chưa đạt. Tại t0, Z có kết quả chính thức đạt CT110, đăng ký hiện hành CT210, tải 16, không trùng lịch CT220-01 có 3 tín chỉ; giới hạn là 20. Lớp đầy, hàng chờ mở còn chỗ và mọi điều kiện khác đạt MA-WL-2027.1, nên mục WL-Z đã được ghi nhận hợp lệ.

Tại t1 trước khi cấp suất, Z đã hủy CT210 và đăng ký các lớp khác; tải hiện hành được xác nhận sau mọi thay đổi là 18 tín chỉ. Trong số các lớp đang đăng ký có một lớp 2 tín chỉ trùng lịch thực hành CT220-01. MA-WL-2027.2 vừa có hiệu lực cho yêu cầu mới tại cơ sở này nhưng chưa có văn bản chuyển tiếp cho mục chờ cũ. Cả hai phiên bản đều yêu cầu không trùng lịch và CT210 đang đăng ký; ngoài ra chưa có ngoại lệ được duyệt. Một yêu cầu miễn trùng lịch đang chờ phê duyệt, chưa phải quyết định.

Yêu cầu đầu ra: xác định t0 có hợp lệ không; tính tải dự kiến tại t1; liệt kê điều kiện t1 chưa đạt và quyết định không được tự thực hiện; ghi riêng vấn đề phiên bản cần xin căn cứ có thẩm quyền. Không tự đặt quy tắc chuyển tiếp hoặc vị trí mới cho Z.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Hồ sơ | Kết luận | Giải thích |
|---|---|---|
| A | Được tiếp nhận | 17 + 3 = 20, đủ điều kiện theo dữ kiện đề bài |
| B | Không đủ điều kiện | Dùng kết quả chính thức hiện tại; nộp phúc khảo chưa thay đổi tình trạng tiên quyết |
| C | Được tiếp nhận | Quyết định có hiệu lực xác nhận đúng tương đương CT110, không chỉ công nhận tín chỉ chung; 16 + 3 = 19 |
| D | Không đủ điều kiện | 18 + 3 = 21, vượt giới hạn 20 theo WL06 |
| E | Không tiếp nhận thêm | Đã có mục chờ cùng học phần, cùng kỳ theo WL07; không phải lỗi trùng cùng lớp |
| F | Không đủ điều kiện | Có quyền học lại nhưng không được miễn trùng lịch; phải tính cả lịch thực hành |
| G | Trả về mục chờ hiện có | Không tạo thêm lượt, không cấp lại thứ tự; giữ thời điểm tiếp nhận đã xác nhận |

A và C cần lưu căn cứ chương trình, chính sách, kiểm tra tải và lịch; C cần thêm tham chiếu quyết định công nhận. B cần căn cứ kết quả chính thức và trạng thái hồ sơ phúc khảo. D, E, F cần chỉ rõ dữ kiện gây từ chối. G cần tham chiếu mục chờ đã tồn tại.

Không hồ sơ nào trong bài tập tự phát sinh lần đăng ký chính thức hoặc được giữ suất chỉ từ kết quả tiếp nhận. Hai vị trí trống của **hàng chờ** không phải hai suất trống của **lớp học phần**.

### Bài 2

| Hồ sơ | Kết quả | Căn cứ |
|---|---|---|
| H1 | Được tiếp nhận sau khi ghi nhận thành công | 09:59:59 còn trong cửa sổ; hai suất dành riêng không phải suất H1 được sử dụng, nên WL03 vẫn đạt. |
| H2 | Không tiếp nhận | Đúng thời điểm kết thúc bị loại bởi biên kết thúc không bao gồm; còn chỗ chờ cũng không mở lại cửa sổ. |
| H3 | Hướng sang đăng ký trực tiếp, chưa tạo mục chờ | Có suất phù hợp và không vướng người chờ trước; theo chính sách này không dùng hàng chờ thay cho luồng đăng ký. |

Không hồ sơ nào tự phát sinh lần đăng ký từ yêu cầu chờ. H3 vẫn phải thực hiện luồng đăng ký và chỉ được xác nhận khi luồng đó thành công; H1 chưa được giữ suất.

### Bài 3

- Y lần đầu: được tiếp nhận, mục WL-Y thứ tự 10, vì được xác nhận ghi nhận trước khi hết vị trí.
- X: không được tiếp nhận do hàng chờ đã đủ 10, dù đạt các điều kiện học vụ; không ghi mục thứ 11.
- Y gửi lại: trả WL-Y với thời điểm và thứ tự cũ, không tạo mục mới hoặc kéo dài hạn.
- Cuối cùng vẫn có 10 mục còn hiệu lực. Cần bằng chứng xác nhận ghi nhận/thứ tự hệ thống của WL-Y và dấu vết xử lý yêu cầu của X tại điểm quyết định; tham chiếu yêu cầu lặp tới WL-Y chứng minh lần gửi lại không phải một suất mới. Giờ trên thiết bị không chứng minh thứ tự được ghi nhận.

### Bài 4

t0 hợp lệ: lần đăng ký cũ đã kết thúc không phải trùng hiện hành; được phép học lại và tải dự kiến 16 + 3 = 19 ≤ 20. Tại t1, tải sau mọi thay đổi đã được xác nhận là 18, dự kiến 18 + 3 = 21 > 20; đồng thời trùng lịch thực hành và mất song hành CT210. Không tính tải t1 bằng cách cộng đơn thuần vào tải t0 vì CT210 đã bị hủy. Vì vậy không được cấp suất dựa riêng vào WL-Z cũ hoặc yêu cầu miễn trùng lịch chưa duyệt. Một miễn trùng lịch có hiệu lực sau này cũng không tự miễn tải và song hành.

Ghi căn cứ tiếp nhận cũ là MA-WL-2027.1, dữ kiện thay đổi tại t1 và yêu cầu làm rõ điều khoản chuyển tiếp cho WL-Z. Không tự chọn MA-WL-2027.2 chỉ vì là mới nhất; không tự hủy, đẩy Z xuống cuối hoặc giữ suất vô hạn khi chưa có quy tắc xử lý được công bố. Việc chưa rõ chuyển tiếp không phải lý do bỏ qua các điều kiện đang không đạt ở cả hai phiên bản.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mục chờ của CT220-01 không chứng minh có lần đăng ký CT220 hoặc một lần thi?
2. Vì sao phải xác định chương trình đã gán cho người học thay vì chỉ dựa vào năm tuyển sinh?
3. Chờ CT210 có đáp ứng song hành CT220 trong MA-WL-2027.1 không? Vì sao?
4. Quyết định công nhận 3 tín chỉ tự chọn khác gì quyết định tương đương CT110 khi xét tiên quyết?
5. Hai buổi cùng thứ, giờ nhưng không giao tuần học có luôn gây trùng lịch không? Cần kiểm tra thêm gì?
6. Vì sao không nên cấp lại thời điểm hoặc thứ tự mới khi người học gửi lại yêu cầu sau mất phản hồi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mục chờ ghi nhu cầu vào lớp; lần đăng ký chỉ phát sinh sau quy trình đăng ký thành công, còn lần thi là lần đánh giá theo cơ chế riêng. Gộp chúng sẽ làm sai quyền học và hồ sơ kết quả.
2. Người học có thể đã chuyển ngành, chuyển chương trình hoặc có quyết định chuyển tiếp. Chương trình thực sự áp dụng cùng cơ sở, kỳ và phiên bản chính sách mới là căn cứ xác định điều kiện đúng.
3. Không. Chính sách này yêu cầu CT210 có lần đăng ký hiện hành hợp lệ; mục chờ CT210 chưa tạo quyền học nên chưa chứng minh song hành.
4. Công nhận tín chỉ tự chọn chỉ đáp ứng phạm vi được quyết định, chưa chắc chứng minh CT110. Tiên quyết cần ánh xạ tương đương hoặc miễn đúng điều kiện, có hiệu lực cho chương trình đang xét.
5. Không luôn trùng vì các buổi có thể diễn ra ở các tuần khác nhau. Cần đối chiếu tuần/ngày thực tế, phiên bản lịch và toàn bộ thành phần bắt buộc, không chỉ buổi lý thuyết.
6. Gửi lại có thể chỉ nhằm lấy kết quả đã ghi nhận; tạo lượt mới sẽ làm trùng mục, chiếm hạn mức hoặc mất quyền thứ tự cũ. Phải tra mục còn hiệu lực và trả lại xác nhận cũ thay vì suy rằng lần đầu thất bại.

</details>

## Những câu hỏi cần chốt với cơ sở đào tạo

Trước khi chốt yêu cầu vận hành, cần có câu trả lời cụ thể cho các câu hỏi sau:

- Chính sách nào áp dụng cho trường, hệ đào tạo, chương trình, khóa và kỳ học đang xét?
- Một người được chờ bao nhiêu lớp, bao nhiêu học phần? Đã đăng ký một lớp có được chờ lớp khác để đổi không?
- Điều kiện tiên quyết và song hành được xét tại lúc vào hàng chờ, lúc mời nhận suất hay cả hai?
- Có tiếp nhận chờ có điều kiện không? Hồ sơ cần xác minh có được giữ thời điểm nộp không?
- Kết quả đang phúc khảo, công nhận tín chỉ chưa hoàn tất và quyết định miễn điều kiện được xử lý ra sao?
- Tải tín chỉ khi chờ được tính thế nào? Có cơ chế vượt tín chỉ đã phê duyệt không?
- Trùng lịch xét thành phần nào, theo phiên bản lịch nào? Thiếu lịch hoặc đổi lịch thì xử lý mục chờ ra sao?
- Suất dành riêng theo nhóm, suất đang giữ và suất vừa giải phóng được phân phối thế nào?
- Khi chính sách thay đổi, yêu cầu cũ áp dụng điều khoản chuyển tiếp nào?
- Ai được duyệt ngoại lệ, và ngoại lệ đó miễn đúng điều kiện nào?

**Điểm cần nhớ:** một mục chờ hợp lệ là kết quả của việc xét đúng người học, đúng lớp, đúng kỳ, đúng chương trình theo khóa và đúng chính sách của cơ sở đào tạo. Thứ tự chờ chỉ có ý nghĩa sau khi yêu cầu đã được tiếp nhận hợp lệ; quyền đăng ký chính thức vẫn phải được xác nhận khi thực sự có suất.

## Checklist nghiệm thu

- [ ] Hồ sơ xét chỉ rõ người học, lớp học phần, học phần, kỳ học và cơ sở; không dùng mã học phần thay cho lớp đích.
- [ ] Xác định được chương trình đang áp dụng cho khóa/hồ sơ, phiên bản chính sách và các quyết định chuyển tiếp có liên quan.
- [ ] Mỗi tiên quyết, song hành, học lại hoặc ngoại lệ có bằng chứng đúng phạm vi và thời điểm hiệu lực; không coi hồ sơ phúc khảo là kết quả đã sửa.
- [ ] Kiểm tra cửa sổ bằng thời gian máy chủ, múi giờ và biên bắt đầu/kết thúc được xác định rõ.
- [ ] Suất trực tiếp được xét theo đúng nhóm đối tượng và trạng thái giữ suất, tách khỏi giới hạn độ dài hàng chờ.
- [ ] Tính lại tải hiện hành cộng học phần đích theo chính sách; không tự cộng tín chỉ chờ vào tải đăng ký chính thức.
- [ ] Kiểm tra toàn bộ lịch bắt buộc theo tuần/ngày và phiên bản; lịch thiếu dẫn đến kết quả xác minh, chưa xác nhận vị trí.
- [ ] Yêu cầu lặp cùng lớp trả mục cũ; chờ lớp khác cùng học phần được kiểm tra theo phạm vi chống trùng đã công bố.
- [ ] Hai yêu cầu cạnh tranh vị trí cuối chỉ có tối đa một mục được xác nhận; thứ tự phân xử có thể giải thích bằng dấu vết ghi nhận.
- [ ] Thông báo thành công chỉ sau ghi nhận được xác nhận; nêu rõ chưa có lần đăng ký và chưa được giữ suất.
- [ ] Có điểm xét lại trước cấp suất và quy tắc xử lý thay đổi điều kiện/chính sách; thiếu điều khoản chuyển tiếp được chuyển đúng thẩm quyền.
- [ ] Hồ sơ quyết định lưu đủ tham chiếu để giải thích, không sao chép thừa hồ sơ học tập và chỉ cho người có quyền xem.

## Tài liệu tham khảo

Các nguồn dưới đây dùng đối chiếu cách phân định điều kiện chờ và đăng ký tại từng hệ thống/cơ sở; không biến quy định của họ thành chính sách MA-WL-2027.1 hoặc quy tắc chung cho trường khác.

1. [Oregon State University, Office of the Registrar — Waitlisting Courses](https://registrar.oregonstate.edu/waitlisting-courses). Tra cứu điều kiện vào danh sách chờ, sự khác nhau giữa chờ và ghi danh, cùng quy trình khi suất xuất hiện.
2. [University of British Columbia Okanagan — Understanding course waitlists](https://students.ok.ubc.ca/ws-tutorial/understanding-course-waitlists/). Đối chiếu điều kiện tiên quyết/song hành và cách phân biệt số người đang chờ với sức chứa hàng chờ.
3. [Oracle PeopleSoft Campus Solutions 9.2 — Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html). Tra cứu kiểm tra điều kiện khi vào hàng chờ và các tham số chuyển từ danh sách chờ sang đăng ký; đây là tài liệu hệ thống tham chiếu, không thay cho quy chế của cơ sở đào tạo.

