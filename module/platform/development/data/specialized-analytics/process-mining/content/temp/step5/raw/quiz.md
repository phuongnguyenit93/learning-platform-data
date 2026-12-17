1. Một đơn mua có ba hóa đơn và nhiều khoản thu, mục tiêu là đo từ xác nhận đơn đến thu đủ tiền; cách định nghĩa case nào phù hợp?
A. Chọn mã đơn mua làm case và liên kết hóa đơn, khoản thu liên quan.
B. Chọn mã hóa đơn làm case rồi coi mỗi hóa đơn là một đơn độc lập trong kỳ.
C. Chọn mã khoản thu làm case rồi gộp các đơn có cùng thời điểm.
D. Chọn mã khách hàng làm case rồi trộn mọi đơn của khách trong năm.
Đáp án đúng: A

2. Một đơn có ba dòng hàng đi qua công đoạn khác nhau; mục tiêu là tìm đường đi của từng dòng. Cách chọn case nào phù hợp?
A. Dùng mã đơn chung làm case rồi bỏ dấu vết từng dòng hàng.
B. Dùng mã lô hàng làm case dù một lô có nhiều dòng đơn.
C. Dùng mã dòng đơn làm case và giữ quan hệ về đơn gốc.
D. Dùng mã khách hàng làm case để gom tất cả dòng của người mua.
Đáp án đúng: C

3. Một hóa đơn thanh toán chung cho hai đơn, bảng sự kiện hóa đơn được nối thẳng sang từng đơn. Rủi ro phân tích nào xuất hiện?
A. Sự kiện hóa đơn bị mất hoàn toàn khi ghép hai đơn hàng vào một bảng log chung.
B. Sự kiện hóa đơn bị nhân bản trên các trace của từng đơn.
C. Thời gian hóa đơn tự thay đổi thành thời gian tạo đơn.
D. Số đơn hàng giảm xuống một sau khi hoàn thành phép nối.
Đáp án đúng: B

4. Một khoản thu được phân bổ cho ba hóa đơn, và mỗi hóa đơn có thể nhận nhiều khoản thu. Cách biểu diễn nào an toàn?
A. Tạo một khoản thu mới toàn giá trị cho từng hóa đơn liên quan.
B. Gán khoản thu vào hóa đơn đầu tiên, bỏ mọi liên kết còn lại.
C. Gộp ba hóa đơn thành một case rồi xóa các lần thu trước.
D. Giữ đối tượng khoản thu và các quan hệ phân bổ nhiều-nhiều.
Đáp án đúng: D

5. Những trường nào là nền tảng để dựng trace sự kiện theo từng lần thực hiện quy trình?
A. Tên bộ phận, tổng ngân sách và thời gian lập kế hoạch.
B. Mã nhân viên, chi phí xử lý và mức ưu tiên công việc.
C. Mã case, hoạt động và thời điểm sự kiện xảy ra.
D. Mã phòng ban, loại hồ sơ và hạn hoàn thành tháng.
Đáp án đúng: C

6. Hai chi nhánh tái sử dụng cùng số đơn 0123, khiến nhật ký trộn sự kiện của hai đơn khác nhau. Cách sửa khóa case nào phù hợp?
A. Dùng khóa ghép thêm định danh chi nhánh hoặc đơn toàn cục.
B. Dùng riêng số đơn 0123 rồi sắp lại sự kiện theo timestamp của từng bản ghi.
C. Dùng tên hoạt động đầu tiên của cả hai đơn làm định danh.
D. Dùng ngày kết thúc để chọn duy nhất một trong hai đơn.
Đáp án đúng: A

7. Hệ thống ghi giờ tạo sự kiện và giờ nhận sự kiện, có bản ghi đến trễ một ngày. Khi dựng thứ tự xử lý thực tế nên ưu tiên gì?
A. Dùng thời điểm kho dữ liệu nhận để tránh sự kiện cũ chen vào trace từng case.
B. Dùng ngày chạy báo cáo để thống nhất mọi sự kiện trong ngày.
C. Dùng thời gian xử lý bản ghi theo lô trên hệ thống ETL.
D. Dùng thời điểm nghiệp vụ xảy ra và kiểm tra trường hợp đến trễ.
Đáp án đúng: D

8. Nhật ký A ghi UTC, nhật ký B ghi giờ địa phương; cùng sự kiện bị sắp sai thứ tự khi ghép. Cách chuẩn hóa nào đúng?
A. Giữ nguyên giờ văn bản vì hai nguồn đã có ngày đầy đủ.
B. Chỉ so số phút trong mỗi timestamp rồi bỏ phần múi giờ.
C. Sắp xếp theo tên hệ thống để tránh phải đổi timestamp.
D. Quy đổi mọi timestamp về cùng múi giờ trước khi đối chiếu.
Đáp án đúng: D

9. Sự kiện phê duyệt được gửi hai lần với cùng mã nguồn và thời điểm sau khi hệ thống thử lại. Bước QA phù hợp?
A. Giữ cả hai vì mỗi lần đến kho dữ liệu là một bước nghiệp vụ.
B. Gộp mọi sự kiện phê duyệt của mọi hồ sơ vào một sự kiện.
C. Khử sự kiện trùng theo mã nguồn và dấu vết lần gửi lại.
D. Xóa cả hai vì có nhiều bản ghi cùng tên hoạt động.
Đáp án đúng: C

10. Một hồ sơ có hai lần kiểm tra tài liệu thật, lần thứ hai sau khi khách bổ sung giấy tờ. Khi xử lý sự kiện lặp nên làm gì?
A. Giữ hai lần kiểm tra nếu chúng là hai sự kiện nghiệp vụ riêng.
B. Xóa lần kiểm tra sau vì mọi tên hoạt động phải xuất hiện một lần.
C. Đổi hai lần kiểm tra thành một bước kéo dài xuyên suốt.
D. Chỉ giữ lần kiểm tra có thời gian xử lý ngắn hơn.
Đáp án đúng: A

11. Hai hoạt động kiểm tra A và B có cùng timestamp độ chính xác một giây. Cách suy ra thứ tự nào đáng tin hơn?
A. Luôn đặt A trước B vì tên hoạt động đứng trước bảng chữ cái.
B. Luôn đặt B trước A để tránh trùng thứ tự các sự kiện.
C. Dùng độ dài tên hoạt động để quyết định sự kiện nào đi trước.
D. Để thứ tự chưa xác định nếu không có khóa trình tự bổ sung.
Đáp án đúng: D

12. Một hồ sơ có hai nhánh rà soát độc lập và kết thúc khi cả hai hoàn tất; các trace ghi A rồi B hoặc B rồi A. Cách diễn giải nào phù hợp?
A. Đánh dấu mọi trace B rồi A là vi phạm trình tự bắt buộc của mô hình chuẩn.
B. Xem xét mô hình song song thay vì tự coi một thứ tự là lỗi.
C. Gộp A và B thành một sự kiện để loại khác biệt thời gian.
D. Chỉ giữ trace có thời gian hoàn thành nhánh A sớm hơn.
Đáp án đúng: B

13. Nhật ký lưu hai trạng thái bắt đầu và hoàn thành của mỗi hoạt động. Muốn đo thời gian xử lý chủ động cần làm gì?
A. Đo khoảng từ kết thúc hoạt động trước tới hoạt động sau.
B. Lấy thời gian giữa hai sự kiện hoàn thành bất kỳ trong case.
C. Ghép đúng cặp bắt đầu–hoàn thành của cùng lần thực hiện.
D. Lấy độ dài trace nhân với thời gian trung bình của quy trình.
Đáp án đúng: C

14. Một hoạt động chỉ có sự kiện hoàn thành, không có thời điểm bắt đầu. Báo cáo thời gian xử lý nên làm gì?
A. Đánh dấu thiếu thời điểm bắt đầu, không coi thời gian chờ là xử lý.
B. Lấy thời điểm hoạt động trước kết thúc làm lúc bắt đầu chắc chắn của bước sau.
C. Tự lấy thời điểm tạo case làm lúc bắt đầu của hoạt động đó.
D. Gán thời gian xử lý bằng không vì đã có kết quả hoàn thành.
Đáp án đúng: A

15. Bảng nhật ký chỉ xuất các case đã đóng, trong khi nhiều case chờ phê duyệt chưa xong. Khi phân tích chờ đợi có rủi ro gì?
A. Tăng tự động số case chờ vì chỉ còn dữ liệu đã đóng.
B. Không thể tìm các biến thể của case đã hoàn thành.
C. Mọi case đang mở đều có thời gian chờ bằng không.
D. Thiếu các case đang mở, làm sai phân bố thời gian chờ.
Đáp án đúng: D

16. Một sự kiện giải quyết khiếu nại được nhập muộn và chèn vào trace của tháng trước. Để tái lập báo cáo cũ cần lưu gì?
A. Phiên bản nhật ký và thời điểm chốt dữ liệu dùng để phân tích.
B. Chỉ mã nhân viên xử lý của sự kiện được nhập bổ sung.
C. Chỉ số lượng tên hoạt động có trong quy trình chuẩn.
D. Chỉ tổng thời gian chạy thuật toán khám phá trên máy.
Đáp án đúng: A

17. Mô hình phân tích theo đơn hàng nhưng một hóa đơn dùng cho nhiều đơn và khoản thu cũng chia nhiều hóa đơn. Khi cần xem cả ba loại đối tượng nên chọn hướng nào?
A. Ép mỗi khoản thu thành một đơn vì số giao dịch dễ đếm hơn.
B. Nhân bản hóa đơn sang mọi đơn rồi coi số sự kiện là nguyên gốc.
C. Giữ quan hệ nhiều đối tượng để tránh ép mọi sự kiện vào một case.
D. Gộp toàn bộ đơn của khách trong năm thành một trace duy nhất.
Đáp án đúng: C

18. Hai trace lần lượt là A→B→C và A→C→B, với B và C được định nghĩa phải thực hiện tuần tự. Chúng thuộc nhóm nào?
A. Một biến thể vì đều chứa cùng ba tên hoạt động A, B và C.
B. Hai biến thể khác nhau vì thứ tự B và C đã thay đổi.
C. Một biến thể vì thời gian hoàn thành hai trace gần bằng nhau.
D. Hai case trùng nhau vì chúng bắt đầu từ cùng hoạt động A.
Đáp án đúng: B

19. B và C là hai kiểm tra song song có thể hoàn tất theo thứ tự bất kỳ. Khi nhóm biến thể, điều gì cần cân nhắc?
A. Gán trace B→C là chuẩn và coi mọi trace C→B là sai lệch thứ tự hoạt động.
B. Tách thứ tự ghi log khỏi quan hệ phụ thuộc thực sự của quy trình.
C. Xóa một kiểm tra khỏi mọi trace để đồng nhất biểu đồ biến thể.
D. Chỉ so timestamp kết thúc của case mà bỏ mọi hoạt động khác.
Đáp án đúng: B

20. Biến thể X có 80 case, biến thể Y có 20 case; cần tính tỷ trọng case của X trong 100 case. Kết quả là gì?
A. 20% do biến thể Y chiếm 20 trong số 100 case.
B. 50% do hai biến thể được tính cùng một trọng số.
C. 100% vì cả hai biến thể đều nằm trong tập phân tích.
D. 80% do có 80 case thuộc X trên tổng 100 case.
Đáp án đúng: D

21. Một biến thể chỉ gặp ở 2% case nhưng có thời gian chờ dài nhất và giá trị đơn cao. Cách ưu tiên phân tích nào phù hợp?
A. Kết hợp tần suất với tác động thời gian và giá trị từng case.
B. Bỏ biến thể vì tỷ trọng thấp hơn mức trung bình toàn quy trình.
C. Chỉ xếp hạng theo số hoạt động mà không xét thời gian hay giá trị.
D. Coi mọi biến thể hiếm là lỗi ghi nhật ký cần xóa khỏi dữ liệu.
Đáp án đúng: A

22. Một case có bảy lần sửa hồ sơ, case khác xử lý thẳng không sửa; bảng xếp hạng nhầm số sự kiện với số case. Nên dùng gì để đo tỷ lệ case có sửa?
A. Đếm số sự kiện sửa trên tổng sự kiện ở tất cả các trace.
B. Đếm số lần sửa lớn nhất trong một case rồi chia số hoạt động.
C. Đếm case duy nhất có ít nhất một sự kiện sửa trên tổng case.
D. Đếm tất cả case có bảy bước trở lên bất kể có sửa hay không.
Đáp án đúng: C

23. Biểu đồ quá trình có hàng trăm cạnh hiếm và nhiều vòng lặp, rất khó nhìn đường đi chính. Cách khám phá nào phù hợp?
A. Phân tầng loại case và lọc cạnh ít gặp nhưng giữ dấu vết ngoại lệ.
B. Xóa mọi case có hơn ba hoạt động trước khi kiểm tra lý do.
C. Chỉ giữ trace ngắn nhất rồi coi đây là quy trình thực tế chung.
D. Gộp mọi tên hoạt động khác nhau thành một bước cho dễ đọc.
Đáp án đúng: A

24. Một số case đi qua nhánh kiểm tra bổ sung đúng theo ngoại lệ được quy trình chuẩn cho phép. Khi kiểm tra tuân thủ nên làm gì?
A. Đối chiếu điều kiện cho phép nhánh trước khi gắn nhãn vi phạm.
B. Đánh dấu mọi nhánh bổ sung là sai vì trace dài hơn đường thường.
C. Coi mọi trace có kiểm tra bổ sung là quy trình chuẩn mới nhất.
D. Bỏ nhánh ngoại lệ khỏi nhật ký để báo tỷ lệ tuân thủ cao hơn.
Đáp án đúng: A

25. Mô hình chuẩn yêu cầu A→B→C, trace quan sát được là A→C. Sai lệch nào cần xem xét trước?
A. Hoạt động A bị lặp thêm một lần trước khi chuyển sang C.
B. Hoạt động B bị thiếu giữa A và C so với đường chuẩn.
C. Hoạt động C xuất hiện sau khi toàn bộ quy trình đã đóng.
D. Hai hoạt động A và C đã bị đảo thứ tự so với mô hình.
Đáp án đúng: B

26. Mô hình chuẩn A→B→C không cho phép làm lại B, nhưng trace là A→B→B→C. Cách kiểm tra nào hợp lý?
A. Tự xóa lần B thứ hai rồi tuyên bố quy trình hoàn toàn tuân thủ.
B. Xác minh lần B thứ hai và đánh giá nó có vi phạm mô hình không.
C. Mặc định mọi B lặp lại là bản ghi trùng mà không đối chiếu nguồn.
D. Gộp B với C và bỏ yêu cầu so khớp theo hoạt động thực tế.
Đáp án đúng: B

27. Mô hình chuẩn quy định bước kiểm tra X chỉ cần khi đơn vượt ngưỡng tiền, nhưng case dưới ngưỡng không có X. Đánh giá nào đúng?
A. Coi thiếu X là vi phạm vì mọi case phải có cùng số hoạt động.
B. Ghi case có X vào nhóm lỗi và loại chúng khỏi thống kê tuân thủ.
C. Coi thiếu X là sự kiện thất lạc dù case không đạt ngưỡng tiền.
D. Không coi thiếu X là vi phạm nếu điều kiện bắt buộc không kích hoạt.
Đáp án đúng: D

28. Nhật ký có một hoạt động ngoài mô hình chuẩn và một bước bắt buộc bị bỏ qua. Kết quả đối chiếu nên thể hiện gì?
A. Chỉ tính sai lệch là độ dài trace vì tổng số bước không đổi.
B. Hai kiểu sai lệch riêng: bước thêm và bước thiếu theo mô hình.
C. Chỉ xét thời gian kết thúc vì mô hình chuẩn không chứa timestamp.
D. Đổi tên hoạt động ngoài mô hình thành bước bắt buộc bị thiếu.
Đáp án đúng: B

29. Quy trình chuẩn thay đổi vào tháng Bảy; báo cáo gắn bản chuẩn tháng Bảy cho các case kết thúc tháng Sáu. Rủi ro nào xuất hiện?
A. Mọi case tháng Sáu sẽ tự có thêm một hoạt động bắt buộc.
B. Số lượng sự kiện tháng Bảy sẽ chuyển sang nhóm tháng Sáu.
C. Gắn sai phiên bản chuẩn so với thời điểm áp dụng cho case.
D. Mô hình quan sát không còn có bất kỳ biến thể nào khác.
Đáp án đúng: C

30. Kho dữ liệu thiếu sự kiện kiểm tra X do lỗi xuất log, nhưng case vẫn có bằng chứng đã kiểm tra. Trước khi kết luận sai lệch nên làm gì?
A. Gắn ngay nhãn vi phạm vì bước X không xuất hiện trong trace.
B. Đối chiếu log nguồn để tách thiếu dữ liệu khỏi thiếu thực hiện.
C. Chỉnh mô hình chuẩn để bỏ bước X cho mọi case còn lại.
D. Gán ngày xử lý X bằng thời điểm kết thúc hoạt động kế tiếp.
Đáp án đúng: B

31. Mô hình cho phép gần như mọi thứ tự hoạt động nên tái hiện được hầu hết trace. Khi đánh giá chất lượng mô hình cần chú ý gì?
A. Mô hình có fitness cao nên chắc chắn phản ánh quy trình chính xác.
B. Khả năng phân biệt hành vi hợp lệ còn yếu dù fitness cao.
C. Chỉ cần đếm số hoạt động được đặt tên trong các trace mẫu.
D. Không cần đối chiếu hành vi không hợp lệ vì đã khớp mọi trace.
Đáp án đúng: B

32. Một trace có hai sự kiện cùng timestamp do độ phân giải ghi log, còn quy trình chuẩn chỉ bắt buộc A trước C. Khi đánh giá tuân thủ cần tránh gì?
A. Luôn dùng thứ tự dòng xuất file để coi đó là thứ tự nghiệp vụ.
B. Đánh dấu cả hai sự kiện cùng thời điểm là lỗi lặp hoạt động.
C. Gán quy trình chuẩn bắt buộc thứ tự chữ cái giữa hai sự kiện.
D. Không tự tạo quan hệ trước–sau giữa hai sự kiện chưa được sắp thứ tự.
Đáp án đúng: D

33. Một case kết thúc sau 120 phút, gồm 35 phút xử lý chủ động và 85 phút chờ nối tiếp, không có khoảng chồng. Tỷ trọng thời gian chờ là bao nhiêu?
A. Khoảng 70,8% vì lấy 85 phút chờ chia 120 phút tổng.
B. Khoảng 29,2% vì lấy 35 phút xử lý chia 120 phút tổng.
C. Khoảng 41,2% vì lấy 35 phút xử lý chia 85 phút chờ.
D. Khoảng 100% vì tổng thời gian đi qua quy trình là 120 phút.
Đáp án đúng: A

34. Hoạt động A hoàn thành lúc 10:00 còn hoạt động B bắt đầu 10:40, không có việc xen giữa. Khoảng nào mô tả thời gian chờ trước B?
A. 40 phút từ lúc B bắt đầu tới khi B kết thúc công việc.
B. Toàn bộ thời gian của hoạt động A tính từ lúc bắt đầu.
C. Khoảng từ lúc tạo case đến khi hoạt động A bắt đầu.
D. 40 phút từ lúc A kết thúc tới khi B bắt đầu thực tế.
Đáp án đúng: D

35. Một hoạt động bắt đầu 09:15 và kết thúc 09:45, trong khi bước kế tiếp chỉ bắt đầu 10:10. Cách tách thời gian nào đúng?
A. Xử lý 55 phút vì gộp cả khoảng chờ sau khi hoàn thành.
B. Xử lý 30 phút và chờ chuyển bước 25 phút tiếp theo.
C. Chờ 30 phút và xử lý 25 phút vì đo theo mốc bắt đầu.
D. Xử lý 25 phút và chờ 30 phút vì lấy thời gian bước sau.
Đáp án đúng: B

36. Một case kéo dài từ tối thứ Sáu tới sáng thứ Hai, nhưng yêu cầu SLA tính theo giờ làm việc. Cách đo nào phù hợp?
A. Dùng toàn bộ giờ lịch vì mọi phút giữa hai mốc đều có giá trị.
B. Chỉ lấy số ngày tròn và bỏ mọi khoảng giờ làm ngoài ngày.
C. Áp lịch làm việc theo thời điểm để tách giờ chờ tính SLA.
D. Lấy giờ kết thúc trừ giờ bắt đầu rồi chia đều cho ba ngày.
Đáp án đúng: C

37. Hai nhóm case có thời gian chờ trung vị như nhau, nhưng một nhóm có nhiều hồ sơ phải chờ rất lâu. Phép đo nào nên bổ sung?
A. Chỉ số lượng tên hoạt động khác nhau giữa các nhóm quy trình.
B. Chỉ thời gian xử lý ngắn nhất trong mỗi nhóm case được ghi.
C. Phân vị cao của thời gian chờ để thấy đuôi phân phối kéo dài.
D. Tổng số nhân viên của phòng ban có nhiều hồ sơ nhất.
Đáp án đúng: C

38. Nhiều case bị chờ lâu giữa hoàn tất kiểm tra và bắt đầu phê duyệt. Phân tích nào giúp chỉ ra vị trí tắc nghẽn?
A. Lấy tổng thời gian chạy máy của toàn hệ thống phê duyệt.
B. Đo khoảng chờ tại điểm bàn giao theo biến thể và nhóm case.
C. Chỉ xem thời gian xử lý chủ động của bước kiểm tra hồ sơ.
D. Chỉ đếm số sự kiện phê duyệt trong một tháng báo cáo.
Đáp án đúng: B

39. Hai nhánh kiểm tra chạy song song, nhánh A xong sau 10 phút, nhánh B sau 25 phút; bước kế chỉ mở khi cả hai xong. Thời gian chờ tới khi hai nhánh đều xong là bao nhiêu?
A. 35 phút vì cộng thời gian xử lý của hai nhánh độc lập.
B. 15 phút vì chỉ lấy chênh lệch thời gian giữa hai nhánh.
C. 10 phút vì nhánh hoàn thành trước xác nhận hoàn tất.
D. 25 phút theo nhánh hoàn thành muộn nhất trong hai nhánh.
Đáp án đúng: D

40. Một case có 70 phút chờ, nhưng chỉ 20 phút thuộc khoảng có thể cải tiến; phần còn lại là thời gian bắt buộc. Nên báo cơ hội giảm chờ thế nào?
A. Tối đa 70 phút vì tất cả thời gian chờ đều có thể xóa.
B. Tối đa 50 phút vì phần chờ bắt buộc luôn là phần tiết kiệm.
C. Tối đa 90 phút vì cộng thời gian chờ và phần cải tiến.
D. Tối đa 20 phút chờ khả thi theo giả định phạm vi hiện tại.
Đáp án đúng: D

41. Một thay đổi giảm chờ ở bước kiểm tra 15 phút nhưng tăng chờ ở bước duyệt sau đó 12 phút. Khi đánh giá tác động cần ưu tiên gì?
A. Đo thay đổi thời gian toàn quy trình, không chỉ một bước.
B. Báo tiết kiệm 15 phút vì bước kiểm tra giảm thời gian chờ.
C. Báo tiết kiệm 27 phút vì cộng hai mức thay đổi khác chiều.
D. Chỉ đếm số bước đã bị bỏ qua trong luồng sau thay đổi.
Đáp án đúng: A

42. Sau cải tiến, nhóm case xử lý nhanh tăng tỷ trọng, nhưng nhóm case phức tạp giảm; trung bình thời gian toàn quy trình giảm. Cần kiểm chứng gì?
A. Kết luận toàn bộ giảm thời gian là do tăng tốc xử lý thực tế.
B. Chỉ dùng tổng case hoàn tất trong tháng để suy mức cải tiến.
C. So theo nhóm case tương đương để tách cải tiến khỏi đổi cơ cấu.
D. Bỏ nhóm phức tạp khỏi cả hai giai đoạn mà không ghi nhận.
Đáp án đúng: C

43. Nhật ký cho thấy vòng lặp A→B→A rất thường xuyên sau khi nối đơn với nhiều hóa đơn; để biết đó là làm lại thật hay lỗi ghép nên làm gì?
A. Coi mọi vòng lặp là sửa nghiệp vụ vì hoạt động A xuất hiện lại.
B. Đổi tên hoạt động B thành A để làm phẳng biến thể quy trình.
C. Đối chiếu mã sự kiện và quan hệ đối tượng trước khi đếm vòng lặp.
D. Chỉ xóa vòng lặp dài nhất vì nó gây lệch biểu đồ nhiều nhất.
Đáp án đúng: C

44. Bảng đối chiếu tuân thủ báo tỷ lệ sai lệch cao ở các đơn có nhiều hóa đơn hơn, nhưng nhiều event dùng chung. Cần kiểm tra gì trước khi suy ra quy trình sai?
A. Xem phép nối nhiều-nhiều có nhân bản sự kiện trong trace không.
B. Quy tất cả sai lệch cho nhóm đơn lớn vì chứa nhiều hóa đơn.
C. Xóa mọi đơn có nhiều hóa đơn khỏi tập đánh giá mà không đối soát.
D. Lấy tỷ lệ sai lệch theo số dòng bảng sau ghép làm kết luận cuối.
Đáp án đúng: A