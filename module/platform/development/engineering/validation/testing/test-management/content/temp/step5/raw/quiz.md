1. Một ca kiểm thử đăng nhập được chạy trên ba bản build, nhưng nhóm muốn giữ lịch sử kết quả độc lập. Cách quản lý nào phù hợp?
A. Giữ một ca định nghĩa, tạo các lần thực thi riêng gắn từng build.
B. Sao chép ca thành ba ca độc lập rồi tổng hợp kết quả cuối kỳ.
C. Ghi đè kết quả build trước bằng kết quả chạy mới nhất.
D. Đặt một trạng thái chung cho cả ba build trong cùng kế hoạch.
Đáp án đúng: A

2. Nhóm web và mobile dùng chung các ca xác thực nhưng kho hiện chỉ phân thư mục theo người sở hữu. Cách tổ chức nào dễ tái sử dụng?
A. Phân loại theo chức năng, gắn nhãn nền tảng và nhóm phụ trách.
B. Tạo hai bản sao từng ca cho hai nhóm để quản lý độc lập.
C. Đặt tất cả ca vào thư mục theo ngày tạo và người viết.
D. Phân loại theo kỳ sprint, bỏ nhãn chức năng của sản phẩm.
Đáp án đúng: A

3. Hai người kiểm thử thực hiện cùng ca thanh toán nhưng diễn giải kết quả khác nhau do mô tả mơ hồ. Thành phần nào cần hoàn thiện?
A. Tên ca, độ ưu tiên, ngày tạo và người lập kế hoạch chạy.
B. Nhãn dự án, người phụ trách và ngày hoàn thành dự kiến.
C. Điều kiện trước, dữ liệu thử, các bước và kết quả mong đợi.
D. Số bước kiểm thử, người duyệt và thời lượng chạy ước tính.
Đáp án đúng: C

4. Một bước dùng chung được sửa và đang được tham chiếu bởi 60 ca trong kho kiểm thử. Cách kiểm soát thay đổi nào phù hợp?
A. Rà tác động, quản lý phiên bản bước và xác nhận ca liên quan.
B. Áp dụng thay đổi ngay, giữ kết quả cũ mà không rà bước dùng chung.
C. Khóa toàn bộ ca khác nhóm, rồi mở lại vào đợt kiểm thử kế.
D. Sửa một ca đại diện, không cần cập nhật các tham chiếu còn lại.
Đáp án đúng: A

5. Yêu cầu nghiệp vụ R được nâng từ phiên bản một lên hai, thay đổi điều kiện chấp nhận thanh toán. Nhóm QA nên xử lý truy vết thế nào?
A. Giữ liên kết bản cũ vì kết quả Pass trước đó còn hiệu lực.
B. Đặt mọi ca liên quan thành Passed sau khi duyệt yêu cầu mới.
C. Gộp hai phiên bản yêu cầu thành một mà không giữ lịch sử cũ.
D. Rà liên kết theo phiên bản yêu cầu và chọn các ca phải cập nhật.
Đáp án đúng: D

6. Một ca xác minh phân quyền đáp ứng ba yêu cầu, còn một yêu cầu khác có bốn ca riêng. Mô hình liên kết nào phù hợp?
A. Gắn mỗi ca vào duy nhất một yêu cầu để báo cáo không bị trùng.
B. Chỉ đặt liên kết trong kế hoạch, không lưu tại định nghĩa ca.
C. Gộp nhiều yêu cầu vào một mục để tránh quá nhiều liên kết.
D. Cho phép quan hệ nhiều–nhiều giữa yêu cầu và các ca kiểm thử.
Đáp án đúng: D

7. Một ca kiểm thử có số thẻ thanh toán thật trong dữ liệu thử và được nhiều nhóm cùng xem. Cách quản lý phù hợp nhất?
A. Dùng dữ liệu thử an toàn và hạn chế truy cập bằng chứng nhạy cảm.
B. Chuyển số thẻ sang phần ghi chú để chỉ người chạy mới nhìn thấy.
C. Đính dữ liệu thật vào lần chạy để đội kiểm toán dễ đối chiếu.
D. Cho mọi người thực thi quyền thay đổi dữ liệu khách hàng đó.
Đáp án đúng: A

8. Kho có hai ca gần như cùng điều kiện, các bước và kết quả, nhưng đều có lịch sử thực thi. Cách dọn trùng an toàn?
A. Xóa cả hai ca và mọi kết quả rồi tạo lại ca mới hoàn toàn.
B. Chuyển mỗi ca sang một thư mục khác mà không rà sự giống nhau.
C. Rà nội dung, xác định ca chuẩn và giữ tham chiếu lịch sử.
D. Gộp mọi lần chạy cũ thành một kết quả Pass dùng chung.
Đáp án đúng: C

9. Một tính năng ngừng sử dụng khiến một số ca kiểm thử không còn áp dụng, dù có lịch sử lỗi quan trọng. Nên xử lý thế nào?
A. Xóa ca và bằng chứng để giảm dung lượng kho dữ liệu hiện tại.
B. Giữ ca ở trạng thái đang dùng để báo cáo độ phủ không thay đổi.
C. Đánh dấu ca ngừng dùng nhưng giữ lịch sử và liên kết liên quan.
D. Chuyển các lần chạy Fail cũ sang Passed vì tính năng đã bỏ.
Đáp án đúng: C

10. Ca mới có nhiều bước nhưng kết quả mong đợi không thể xác định rõ đúng sai. Điều kiện nào nên yêu cầu trước khi duyệt vào kho?
A. Đưa ca vào đợt chạy trước, bổ sung kết quả mong đợi sau.
B. Làm rõ tiêu chí kiểm chứng và điều kiện thực hiện của ca.
C. Ưu tiên duyệt nếu ca có gắn nhãn phạm vi phát hành cao.
D. Thêm các bước thao tác để độ chi tiết của ca trông đầy đủ.
Đáp án đúng: B

11. Nhóm cần chọn bộ ca cho bản phát hành 2.3 và lưu kết quả nhiều đợt chạy riêng. Vai trò test plan và test execution là gì?
A. Kế hoạch lưu từng ảnh lỗi; bản thực thi chỉ lưu danh sách nhân sự.
B. Kế hoạch quản phạm vi; bản thực thi lưu kết quả từng đợt.
C. Kế hoạch ghi nhận kết quả cuối; bản thực thi chỉ ghi nhãn chức năng.
D. Kế hoạch chỉ chứa lỗi mở; bản thực thi chỉ chứa yêu cầu đã duyệt.
Đáp án đúng: B

12. Một ca chạy trên hai hệ điều hành và ba môi trường, nhưng dashboard chỉ có một trạng thái kết quả. Cách tách dữ liệu hợp lý?
A. Giữ một Pass cuối cùng cho mọi tổ hợp hệ điều hành và môi trường.
B. Tạo sáu yêu cầu mới để thay cho sáu lần chạy của ca hiện có.
C. Gắn nhãn môi trường vào tên dự án rồi dùng một trạng thái chung.
D. Lưu kết quả theo tổ hợp build, môi trường và lần thực thi.
Đáp án đúng: D

13. Ca thanh toán Pass trên build RC1 nhưng RC2 đã đổi phần xử lý thanh toán, báo cáo lại coi RC2 cũng Pass. Cần làm gì?
A. Chuyển kết quả Pass từ RC1 sang RC2 vì ca không đổi tên.
B. Gộp cả hai build thành một bản rồi bỏ dữ liệu chạy trước.
C. Giữ kết quả gắn RC1 và đánh giá việc chạy lại trên RC2.
D. Chỉ ghi nhận RC2 có trạng thái Passed khi lỗi đã được đóng.
Đáp án đúng: C

14. Môi trường sandbox bị ngắt trước khi người kiểm thử bắt đầu ca, nên không thể xác định hệ thống đúng hay sai. Trạng thái nào phù hợp?
A. Failed, vì mọi lần không hoàn thành đều được tính là lỗi.
B. Blocked, kèm lý do điều kiện thực thi chưa được đáp ứng.
C. Passed, vì không quan sát thấy sai lệch trong lúc môi trường tắt.
D. Not Run, dù đã thử bắt đầu nhưng bị điều kiện môi trường chặn.
Đáp án đúng: B

15. Trong môi trường hợp lệ, kết quả trả về khác điều kiện mong đợi của ca kiểm thử. Cách cập nhật nào phù hợp?
A. Đánh Blocked cho tới khi nhóm phát triển đồng ý đó là lỗi.
B. Đánh Failed, ghi bằng chứng và liên kết lỗi để theo dõi.
C. Đánh Passed vì các bước thao tác đã thực hiện đúng trình tự.
D. Đánh Not Run vì kết quả cuối khác kết quả trong định nghĩa.
Đáp án đúng: B

16. Một ca nằm trong kế hoạch kiểm thử nhưng chưa được phân công hoặc thực hiện trước ngày chốt báo cáo. Trạng thái nào đúng?
A. Passed, vì hiện không có sự cố phát hiện từ ca chưa chạy.
B. Blocked, vì mọi ca chưa phân công đều gặp chặn kỹ thuật.
C. Not Run, không tính là ca Passed hay Failed đã thực thi.
D. Failed, vì đã vượt thời hạn mà chưa sinh ra kết quả chạy.
Đáp án đúng: C

17. Lỗi được đánh dấu đã sửa, nhưng bản thực thi trước đang Failed với bằng chứng của build cũ. Cách kiểm lại nào bảo toàn lịch sử?
A. Ghi đè trạng thái Fail cũ thành Pass để dashboard đẹp hơn.
B. Giữ lần Fail trước và ghi lần chạy lại với build mới.
C. Xóa liên kết lỗi sau khi nhà phát triển xác nhận sửa xong.
D. Chuyển các ca cùng nhóm sang Pass dù chưa được chạy lại.
Đáp án đúng: B

18. Bản sửa một lỗi thanh toán có thể ảnh hưởng hoàn tiền và hóa đơn; nhóm cần chọn bộ hồi quy. Căn cứ nào tốt nhất?
A. Chỉ chạy lại ca bắt lỗi ban đầu, bỏ các luồng phụ thuộc chung.
B. Dựa trên liên kết yêu cầu, lỗi, ca và phân tích phạm vi tác động.
C. Chọn ca mới tạo gần nhất vì chúng ít bị lệ thuộc thay đổi cũ.
D. Giữ bộ ca của kỳ trước dù phạm vi bản sửa khác kỳ này.
Đáp án đúng: B

19. Công cụ cho người thực thi quyền sửa ca gốc, xóa bằng chứng và duyệt kết quả của nhóm khác. Cách phân quyền nào phù hợp?
A. Tách quyền soạn ca, ghi kết quả, duyệt và quản trị theo vai trò.
B. Cho tất cả người kiểm thử quyền quản trị để xử lý đợt nhanh.
C. Chỉ khóa dashboard tổng hợp, để mặc định quyền sửa dữ liệu.
D. Dùng chung một tài khoản kiểm thử để tránh lỗi cấp quyền.
Đáp án đúng: A

20. Kiểm toán viên ngoài dự án cần xem bằng chứng đã duyệt nhưng không được sửa trạng thái hoặc đọc dữ liệu khách hàng. Cách cấp quyền nào phù hợp?
A. Cho quyền sửa kết quả để kiểm toán viên đối chiếu trực tiếp.
B. Xuất toàn bộ kho và dùng tài khoản quản trị chung để xem.
C. Cung cấp liên kết công khai tới toàn bộ tệp đính kèm của dự án.
D. Cấp quyền chỉ đọc đúng phạm vi và che dữ liệu nhạy cảm.
Đáp án đúng: D

21. Tài khoản tự động của CI nhập kết quả chạy vào Xray, Zephyr hoặc công cụ tương đương. Nguyên tắc cấp quyền nào phù hợp?
A. Cấp quyền duyệt phát hành vì pipeline đã thực hiện toàn bộ ca.
B. Cấp quyền sửa yêu cầu để hệ thống tự cập nhật theo trạng thái.
C. Giới hạn quyền ghi kết quả vào dự án và đợt được cho phép.
D. Dùng tài khoản quản trị cá nhân của người cấu hình pipeline.
Đáp án đúng: C

22. Một kết quả Fail bị sửa thành Pass nhưng hệ thống không lưu ai sửa và lý do. Yêu cầu kiểm soát nào còn thiếu?
A. Chỉ lưu trạng thái Pass mới nhất vì giá trị cũ không còn hữu ích.
B. Nhật ký kiểm toán gồm người, thời điểm, trạng thái và lý do đổi.
C. Cho nhóm phát triển tự sửa mọi trạng thái của ca bị ảnh hưởng.
D. Bỏ trường thời gian sửa để giảm dung lượng báo cáo của dự án.
Đáp án đúng: B

23. Ảnh chụp lỗi được đính vào thư mục chung nhưng không biết nó thuộc build và lần chạy nào. Cách lưu bằng chứng đúng?
A. Gắn ảnh vào thư mục theo tên người kiểm thử và kỳ sprint.
B. Chỉ lưu trạng thái Failed mà không gắn tham chiếu đến ảnh.
C. Gắn chứng cứ với mã ca, lần thực thi, build và thời điểm.
D. Chọn ảnh gần nhất theo tên ca để dùng cho mọi lần chạy cũ.
Đáp án đúng: C

24. Ca kiểm thử lỗi gián đoạn, ảnh chụp giao diện không đủ giúp tái hiện. Bộ bằng chứng nào phù hợp?
A. Chỉ dùng ảnh vì ảnh là bằng chứng đầy đủ cho mọi lỗi giao diện.
B. Chỉ lưu tổng thời gian chạy mà không cần thông tin nguồn.
C. Đổi trạng thái ca sang Blocked đến khi nhóm hỗ trợ phản hồi.
D. Kèm log, bước tái hiện, thời điểm và thông tin môi trường.
Đáp án đúng: D

25. Tệp log kèm lỗi chứa token thật và dữ liệu định danh cá nhân, còn báo cáo phải chia sẻ liên nhóm. Cách xử lý nào đúng?
A. Đăng toàn bộ log lên ticket mở để các nhóm tự chọn đoạn cần xem.
B. Che dữ liệu nhạy cảm nhưng vẫn giữ bằng chứng đủ xác minh.
C. Xóa mọi log rồi chuyển ca sang Passed vì không còn chứng cứ lỗi.
D. Chuyển log sang ổ cá nhân không có hạn chế quyền truy cập.
Đáp án đúng: B

26. Liên kết tới bằng chứng trong kho tạm hết hạn trước buổi đánh giá phát hành, dù kết quả vẫn đang Pass. Biện pháp nào hợp lý?
A. Lưu bằng chứng bền vững và xác minh quyền truy cập trước duyệt.
B. Giữ nguyên liên kết vì người kiểm thử đã mở được trong kỳ trước.
C. Coi trạng thái Pass là đủ, không cần người duyệt mở bằng chứng.
D. Nhân bản tất cả ca có liên kết vào một dự án mới để kiểm toán.
Đáp án đúng: A

27. Một kết quả Failed có mã lỗi riêng nhưng không liên kết ticket lỗi với đúng lần thực thi. Điều gì cần bổ sung?
A. Nối lỗi tới ca và lần chạy kèm build, bước tái hiện, chứng cứ.
B. Chỉ gắn lỗi với sprint hiện tại, bỏ mã ca và lần chạy cụ thể.
C. Chỉ gắn lỗi vào nhóm thực thi để thống kê số ticket theo nhóm.
D. Sửa ca gốc thành Failed để mọi lần chạy trong tương lai báo lỗi.
Đáp án đúng: A

28. Cùng một lỗi hệ thống làm ba ca API, web và mobile đều Failed. Cách liên kết lỗi nào giảm nhân bản?
A. Tạo ba ticket không liên kết để mỗi nhóm có một số lỗi riêng.
B. Chọn duy nhất một ca gắn lỗi, bỏ dấu vết ở hai ca còn lại.
C. Cho nhiều ca và lần chạy liên kết cùng ticket lỗi có căn cứ.
D. Chuyển các ca chưa được sửa sang Blocked để không có nhiều Fail.
Đáp án đúng: C

29. Ticket lỗi đã đóng nhưng kiểm tra lại trên build mới vẫn tái hiện đúng lỗi cũ. Cách quản lý nào phù hợp?
A. Giữ ticket Closed, sửa ca thành Passed vì lỗi từng được đóng.
B. Xóa lần chạy Failed mới vì ticket đã có kết quả của build cũ.
C. Tạo ca mới không liên quan để tránh thay đổi lịch sử ticket lỗi.
D. Mở lại lỗi và liên kết với lần chạy Failed mới cùng chứng cứ.
Đáp án đúng: D

30. Hai đội báo cùng một lỗi gốc và tạo hai ticket gần giống nhau, mỗi ticket đã có bằng chứng khác nhau. Cách xử lý đúng?
A. Đóng cả hai ticket vì số lượng lỗi tương tự gây nhiễu báo cáo.
B. Xóa ticket cũ cùng toàn bộ tham chiếu tới những lần chạy trước.
C. Rà trùng lỗi, hợp nhất hoặc liên kết ticket và giữ bằng chứng.
D. Đếm cả hai như hai nguyên nhân độc lập để báo cáo khối lượng cao.
Đáp án đúng: C

31. Đội backend bàn giao bản sửa nhưng nhóm mobile vẫn chờ môi trường và dữ liệu kiểm thử phù hợp. Cách phối hợp đợt chạy liên nhóm?
A. Đánh mọi ca mobile Passed vì bản sửa đã được backend xác nhận.
B. Chốt build, điều kiện bàn giao, chủ trách nhiệm và trạng thái chặn.
C. Gộp kết quả hai đội dù chạy trên các build khác nhau.
D. Giao riêng việc duyệt cuối cho đội backend để rút ngắn bước.
Đáp án đúng: B

32. Hai nhóm cùng chạy một ca trong một đợt và mỗi nhóm tự cộng kết quả vào báo cáo tổng, làm số ca tăng gấp đôi. Cách xử lý nào hợp lý?
A. Xác định danh tính lần chạy và chủ trách nhiệm để khử trùng.
B. Tính cả hai lần thành hai ca khác nhau dù cùng một mã thực thi.
C. Chọn lần chạy có trạng thái tốt hơn để thay mọi kết quả còn lại.
D. Gộp hai nhóm thành một người dùng rồi tính tất cả là đã Pass.
Đáp án đúng: A

33. Các yêu cầu của bản phát hành thay đổi ngay trước thời điểm chốt kiểm thử, nhưng dashboard vẫn dùng phạm vi cũ. Cách chốt kiểm tra nào đúng?
A. Chỉ lưu các yêu cầu mới, bỏ mọi ca liên quan đến bản cũ.
B. Giữ dashboard không đổi vì các ca đã chạy là đủ cho release.
C. Đổi tất cả trạng thái kiểm thử sang Passed khi yêu cầu đã duyệt.
D. Lưu baseline yêu cầu và tập ca áp dụng tại mốc quyết định.
Đáp án đúng: D

34. Một yêu cầu bảo mật mức trọng yếu đã được phê duyệt nhưng không liên kết với bất kỳ ca kiểm thử nào. Báo cáo độ phủ cần làm gì?
A. Đánh yêu cầu đã được kiểm thử vì có chữ ký của người phê duyệt.
B. Lấy ca của yêu cầu khác cùng nhóm để tính đủ độ phủ yêu cầu.
C. Nêu rõ lỗ hổng truy vết và yêu cầu bổ sung kiểm thử thích hợp.
D. Ẩn yêu cầu khỏi dashboard vì không có kết quả kiểm thử nào.
Đáp án đúng: C

35. Kho có hàng trăm ca kiểm thử không liên kết yêu cầu, nhưng chúng kiểm tra tương thích và các rủi ro vận hành. Nên xử lý thế nào?
A. Xóa toàn bộ vì ca không gắn yêu cầu chính thức là không hợp lệ.
B. Rà mục tiêu kiểm thử, bổ sung liên kết rủi ro hoặc lý do độc lập.
C. Gắn ngẫu nhiên các ca vào yêu cầu gần nhất để tăng tỷ lệ truy vết.
D. Đánh mọi ca độc lập Passed trước khi kết thúc đợt kiểm thử.
Đáp án đúng: B

36. Đội đã chạy đủ nhiều ca mức thấp nhưng chưa chạy các ca an toàn dữ liệu mức trọng yếu. Báo cáo độ phủ nên ưu tiên gì?
A. Phân tích độ phủ theo rủi ro và nêu ca trọng yếu còn chưa chạy.
B. Dùng tổng số ca đã chạy lớn để kết luận phạm vi kiểm thử đạt.
C. Bỏ các ca trọng yếu khỏi mẫu vì chưa thể tạo kết quả thực thi.
D. Chỉ đo tỷ lệ Pass của các ca mức thấp nhằm báo tiến độ nhanh.
Đáp án đúng: A

37. Một đợt có 100 ca gồm 60 Passed, 20 Failed và 20 Not Run. Tỷ lệ Pass trên số ca đã thực thi là bao nhiêu?
A. 60%, vì lấy 60 ca Passed chia toàn bộ 100 ca trong kế hoạch.
B. 80%, vì lấy 80 ca có kết quả chia toàn bộ 100 ca.
C. 20%, vì lấy 20 ca Failed chia toàn bộ số đã thực thi.
D. 75%, vì lấy 60 ca Passed chia 80 ca có kết quả chạy.
Đáp án đúng: D

38. Dashboard ghi 95% ca Pass nhưng còn nhiều ca Blocked và ba lỗi trọng yếu chưa giải quyết. Cách báo cáo sẵn sàng phát hành?
A. Chỉ hiện tỷ lệ Pass vì đã vượt mục tiêu chất lượng định lượng.
B. Tách trạng thái ca chưa chạy hoặc bị chặn và rủi ro lỗi còn mở.
C. Gộp Blocked vào Passed vì chưa chứng minh được sai lệch sản phẩm.
D. Bỏ các lỗi trọng yếu vì dashboard đã có tỷ lệ Pass gần tối đa.
Đáp án đúng: B

39. Mười yêu cầu quan trọng có tám yêu cầu liên kết ca, nhưng mới sáu yêu cầu có ca được thực thi. Cách mô tả độ phủ nào đúng?
A. Độ phủ liên kết 60%, độ phủ có thực thi 80% theo yêu cầu.
B. Độ phủ cả hai là 80% vì tám yêu cầu đã có ca kiểm thử.
C. Độ phủ cả hai là 60% vì sáu yêu cầu có kết quả thực thi.
D. Độ phủ liên kết 80%, độ phủ có thực thi 60% theo yêu cầu.
Đáp án đúng: D

40. Ca tự động cùng build và môi trường có lúc Pass, lúc Fail mà không có sửa mã. Xử lý trước khi dùng làm cổng phát hành?
A. Chọn lần Passed gần nhất và bỏ mọi lần Failed trong cùng đợt.
B. Đánh Failed cố định vì mọi ca có một lần sai đều là lỗi sản phẩm.
C. Xóa ca khỏi kho để báo cáo không phản ánh tình trạng chập chờn.
D. Đánh dấu không ổn định và điều tra nguồn gây biến thiên kết quả.
Đáp án đúng: D

41. Pipeline thử gửi lại cùng kết quả thực thi sau lỗi mạng, làm báo cáo tăng gấp đôi số lần chạy. Cách xử lý tích hợp nào phù hợp?
A. Khử trùng theo định danh lần chạy, vẫn giữ các lần chạy lại thật.
B. Ghi cả hai bản gửi vì mỗi thông điệp là một ca thực thi mới.
C. Gộp mọi lần chạy cùng ca thành một Pass duy nhất trong năm.
D. Bỏ hoàn toàn kết quả tự động và chỉ dùng biên bản chạy thủ công.
Đáp án đúng: A

42. Đội A kiểm thử nhiều ca mức thấp, đội B kiểm thử ít ca nhưng nhiều ca trọng yếu; chỉ so tổng tỷ lệ Pass dễ gây ngộ nhận gì?
A. Đội có nhiều ca hơn chắc chắn đã có chất lượng phần mềm cao hơn.
B. Đội có ít ca hơn chắc chắn vận hành công cụ quản lý tốt hơn.
C. Khác biệt phạm vi, mức rủi ro và môi trường làm phép so lệch.
D. Tỷ lệ Pass của hai đội tự động có cùng mẫu số theo từng yêu cầu.
Đáp án đúng: C

43. Một lỗi mức nghiêm trọng cao chưa sửa được trước ngày phát hành, nhưng chủ sản phẩm đề xuất chấp nhận rủi ro. Quyết định nào có căn cứ?
A. Đánh lỗi thành Closed để điều kiện báo cáo phát hành được thỏa.
B. Chuyển toàn bộ ca liên quan sang Passed dù chưa có bản sửa lỗi.
C. Ẩn lỗi khỏi dashboard cho tới khi phiên bản sản phẩm ra mắt.
D. Đối chiếu tiêu chí gate, mức ảnh hưởng và phê duyệt ngoại lệ rõ ràng.
Đáp án đúng: D

44. Sau họp quyết định phát hành, vài kết quả test và liên kết lỗi tiếp tục thay đổi, khiến không ai tái tạo được báo cáo lúc duyệt. Nên lưu gì?
A. Snapshot tại giờ chốt kèm build, bằng chứng, rủi ro và phê duyệt.
B. Chỉ giữ dashboard trực tiếp vì nó luôn phản ánh dữ liệu mới nhất.
C. Chỉ lưu số ca Passed, không cần bản yêu cầu hoặc lỗi liên quan.
D. Thay trạng thái cũ bằng trạng thái gần nhất để tránh nhiều bản.
Đáp án đúng: A