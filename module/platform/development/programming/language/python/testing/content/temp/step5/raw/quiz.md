Câu 1. Theo quy tắc mặc định, pytest thường nhận diện bài kiểm thử hàm trong tệp nào?
A. Tệp test_*.py có các hàm bắt đầu bằng test_.
B. Tệp main_*.py có các hàm bắt đầu bằng verify_.
C. Tệp spec_*.py có các hàm bắt đầu bằng spec_.
D. Tệp check_*.py có các hàm bắt đầu bằng check_.
Đáp án đúng: A

Câu 2. Khi cần khẳng định một hàm ném ValueError với thông báo cụ thể, nên dùng công cụ pytest nào?
A. pytest.approx với loại lỗi và tham số match.
B. pytest.raises với loại lỗi và tham số match.
C. pytest.warns với loại lỗi và tham số match.
D. pytest.fail với loại lỗi và tham số match.
Đáp án đúng: B

Câu 3. Muốn chạy cùng một test cho nhiều bộ đầu vào và kết quả kỳ vọng, cơ chế nào phù hợp?
A. Dùng pytest.mark.skipif để khai báo bộ dữ liệu.
B. Dùng pytest.mark.usefixtures để khai báo bộ dữ liệu.
C. Dùng pytest.mark.parametrize để khai báo bộ dữ liệu.
D. Dùng pytest.mark.filterwarnings để khai báo bộ dữ liệu.
Đáp án đúng: C

Câu 4. Một fixture pytest có scope mặc định là gì khi không chỉ rõ cấu hình?
A. Scope function, tạo fixture mới cho từng lần chạy test.
B. Scope package, tạo giá trị theo từng gói kiểm thử.
C. Scope module, tạo giá trị theo từng tệp kiểm thử.
D. Scope session, tạo giá trị cho toàn bộ lượt chạy.
Đáp án đúng: A

Câu 5. Trong fixture dùng yield để cấp và dọn tài nguyên, phần sau yield chạy khi nào?
A. Chỉ khi một assertion trong test đã thành công.
B. Ngay khi setup fixture trả về giá trị đầu tiên.
C. Trước khi pytest thực thi phần thân của test liên quan.
D. Sau khi test sử dụng fixture hoàn tất hoặc thất bại.
Đáp án đúng: D

Câu 6. Khi fixture B khai báo tham số fixture A, pytest xử lý quan hệ phụ thuộc ra sao?
A. Bắt buộc đặt A và B trong cùng một tệp mã nguồn.
B. Khởi tạo fixture A trước, rồi cung cấp kết quả cho B.
C. Chỉ chạy A nếu phần thân test gọi A bằng tên.
D. Chạy B trước rồi mới cấp tài nguyên của fixture A.
Đáp án đúng: B

Câu 7. Fixture đánh dấu autouse=True sẽ được áp dụng theo quy tắc nào?
A. Tự chạy một lần duy nhất cho toàn bộ dự án.
B. Chỉ chạy khi có lệnh pytest --fixtures trên CLI.
C. Chỉ chạy khi test gọi tên fixture trong assertion.
D. Tự chạy cho các test thuộc phạm vi fixture đã khai báo.
Đáp án đúng: D

Câu 8. Fixture tmp_path của pytest cung cấp loại tài nguyên nào cho test?
A. Đường dẫn pathlib.Path tới thư mục tạm riêng.
B. Đối tượng BytesIO giữ dữ liệu tạm trong memory.
C. Đối tượng TemporaryFile mở sẵn ở chế độ nhị phân.
D. Đường dẫn chuỗi tới thư mục hiện tại của dự án.
Đáp án đúng: A

Câu 9. Muốn kiểm tra nội dung in ra stdout và stderr từ hàm test, fixture nào phù hợp?
A. caplog hỗ trợ đọc dữ liệu được ghi ra stdout và stderr.
B. capsys hỗ trợ đọc dữ liệu được ghi ra stdout và stderr.
C. tmp_path hỗ trợ đọc dữ liệu được ghi ra stdout và stderr.
D. recwarn hỗ trợ đọc dữ liệu được ghi ra stdout và stderr.
Đáp án đúng: B

Câu 10. Khi cần xác nhận thông điệp của module logging trong một test, bạn chọn fixture nào?
A. cache thu thập bản ghi do hệ thống logging phát ra.
B. caplog thu thập bản ghi do hệ thống logging phát ra.
C. capsys thu thập bản ghi do hệ thống logging phát ra.
D. monkeypatch thu thập bản ghi do hệ thống logging phát ra.
Đáp án đúng: B

Câu 11. Một test đổi biến môi trường qua monkeypatch.setenv sẽ có vòng đời thay đổi ra sao?
A. pytest xóa mọi biến môi trường ở cuối phiên chạy.
B. Giá trị mới tồn tại đến khi phiên Python kết thúc.
C. pytest khôi phục môi trường sau khi test kết thúc.
D. Thay đổi chỉ có hiệu lực trong một hàm con duy nhất.
Đáp án đúng: C

Câu 12. Muốn bỏ qua test chỉ trên Windows trong pytest, cơ chế nào nên dùng?
A. Đánh dấu usefixtures với điều kiện dựa trên platform.
B. Đánh dấu skipif với điều kiện dựa trên platform.
C. Đánh dấu xfail với điều kiện dựa trên platform.
D. Đánh dấu parametrize với điều kiện dựa trên platform.
Đáp án đúng: B

Câu 13. Khi một test đang có lỗi đã biết nhưng vẫn cần chạy để theo dõi, mark nào phù hợp?
A. xfail vẫn chạy và ghi nhận kết quả XPASS khi qua.
B. skip luôn chạy test nhưng không tổng hợp kết quả lỗi.
C. parametrize tự bỏ qua test gặp lỗi đã được xác nhận.
D. filterwarnings biến assertion thất bại thành cảnh báo.
Đáp án đúng: A

Câu 14. Cờ dòng lệnh pytest nào chọn test theo biểu thức chứa tên test?
A. -m lọc test theo biểu thức đối chiếu với tên.
B. -q lọc test theo biểu thức đối chiếu với tên.
C. -x lọc test theo biểu thức đối chiếu với tên.
D. -k lọc các test qua biểu thức so khớp theo tên.
Đáp án đúng: D

Câu 15. Khi chỉ muốn chạy test được gắn marker integration, bạn dùng lựa chọn nào?
A. pytest -m integration để chọn theo tên marker.
B. pytest -k integration để buộc chọn theo marker.
C. pytest -q integration để chọn theo tên marker.
D. pytest -x integration để buộc chọn theo marker.
Đáp án đúng: A

Câu 16. Một test qua khi chạy riêng nhưng hỏng khi chạy sau test khác thường báo hiệu vấn đề gì?
A. Mọi fixture đều được tạo mới hoàn toàn cho mỗi test.
B. Test phụ thuộc thứ tự tên tệp ở hệ thống file.
C. Bộ kiểm thử đã tự cách ly bộ nhớ theo process.
D. Trạng thái dùng chung chưa được reset giữa các test.
Đáp án đúng: D

Câu 17. Trong unittest.TestCase, phương thức nào được gọi trước mỗi test method của instance?
A. setUp chuẩn bị trạng thái riêng cho từng test method.
B. setUpClass chuẩn bị trạng thái riêng cho từng test method.
C. tearDownClass chuẩn bị trạng thái riêng cho từng test method.
D. tearDown chuẩn bị trạng thái riêng cho từng test method.
Đáp án đúng: A

Câu 18. Trong unittest, muốn kiểm tra exception của một đoạn mã qua context manager, dùng gì?
A. assertCountEqual với loại exception được kỳ vọng.
B. assertRaises với loại exception được kỳ vọng.
C. assertLogs với loại exception được kỳ vọng.
D. assertWarns với loại exception được kỳ vọng.
Đáp án đúng: B

Câu 19. Khi dùng Mock để phát hiện truy cập thuộc tính không có trong giao diện đối tượng, lựa chọn nào phù hợp?
A. Mock với reset_mock giới hạn các thuộc tính hợp lệ.
B. Mock với return_value giới hạn các thuộc tính hợp lệ.
C. Mock với spec_set giới hạn các thuộc tính hợp lệ.
D. Mock với unsafe=True giới hạn các thuộc tính hợp lệ.
Đáp án đúng: C

Câu 20. Nếu module app.service đã import fetch_data từ app.client, cần patch ở đâu khi test service?
A. Patch tên fetch_data tại builtins nơi mọi hàm tồn tại.
B. Patch tên fetch_data tại app.client nơi đã định nghĩa.
C. Patch app.service.fetch_data, nơi service tra cứu tên.
D. Patch tên fetch_data tại unittest.mock khi chạy test.
Đáp án đúng: C

Câu 21. Mục đích chính của autospec=True khi patch một hàm là gì?
A. Ràng buộc mock theo giao diện và chữ ký hàm gốc.
B. Tạo fixture chia sẻ một kết quả giữa mọi test.
C. Tự ghi lại toàn bộ response thật từ hàm bên ngoài.
D. Biến mọi lời gọi mock thành kết quả bất đồng bộ.
Đáp án đúng: A

Câu 22. Khi cần mock một coroutine và kiểm tra nó đã được await, loại mock nào phù hợp?
A. AsyncMock hỗ trợ await và theo dõi lượt await vào mock.
B. NonCallableMock tự mô phỏng await của coroutine.
C. MagicMock tự thay thế await cho mọi loại phương thức.
D. PropertyMock tự tạo coroutine trên mỗi lần truy cập.
Đáp án đúng: A

Câu 23. Trong unittest.mock, side_effect có thể được dùng để mô phỏng trường hợp nào?
A. Tự áp kiểu dữ liệu thật lên tất cả tham số.
B. Chỉ đổi tên phương thức được quan sát khi gọi.
C. Chỉ đặt lại số lần gọi đã được ghi trên mock.
D. Trả chuỗi kết quả hoặc ném exception khi được gọi.
Đáp án đúng: D

Câu 24. Muốn xác nhận một AsyncMock được await đúng một lần với đối số xác định, dùng gì?
A. assert_has_calls để kiểm tra duy nhất lần await.
B. assert_not_called để chỉ kiểm tra lần await.
C. assert_awaited_once_with để kiểm tra lần await.
D. assert_called_once_with để chỉ kiểm tra lần await.
Đáp án đúng: C

Câu 25. Khi dùng patch làm context manager, mock được khôi phục tại thời điểm nào?
A. Ngay khi bước khởi tạo mock bắt đầu trả kết quả.
B. Khi rời block with, kể cả nhánh có exception.
C. Chỉ khi các assertion trong block đều thành công.
D. Khi mọi test trong cả phiên pytest đã hoàn tất.
Đáp án đúng: B

Câu 26. Khi test hàm phụ thuộc thời gian hiện tại, cách nào giúp test xác định và tái lập được?
A. Chạy toàn bộ test ở cùng thời điểm trong ngày.
B. Thêm sleep trước assertion để thời gian ổn định.
C. Tiêm clock giả để chủ động điều khiển thời gian.
D. Chỉ dùng Date hoặc datetime thực từ hệ điều hành.
Đáp án đúng: C

Câu 27. Khi thay service ngoài bằng fake trong test, đặc điểm nào phân biệt fake với stub đơn giản?
A. Fake luôn mở kết nối thật tới service production.
B. Fake chỉ trả một giá trị cố định cho mọi lời gọi.
C. Fake chỉ ghi số lần gọi nhưng không xử lý dữ liệu.
D. Fake thực thi hành vi cơ bản bằng bản triển khai giản lược.
Đáp án đúng: D

Câu 28. Với Hypothesis, decorator nào sinh nhiều ví dụ từ chiến lược dữ liệu đầu vào?
A. assume kết hợp strategies để cung cấp input được sinh.
B. given kết hợp strategies để cung cấp input được sinh.
C. settings kết hợp strategies để cung cấp input được sinh.
D. example kết hợp strategies để cung cấp input được sinh.
Đáp án đúng: B

Câu 29. Khi Hypothesis phát hiện một case làm property thất bại, shrinking giúp gì?
A. Thu nhỏ ví dụ lỗi thành trường hợp dễ phân tích.
B. Tự sửa implementation tới khi property đúng.
C. Chạy lại toàn bộ bộ test mà không sinh dữ liệu nữa.
D. Gộp mọi lỗi trong một test thành báo cáo dài hơn.
Đáp án đúng: A

Câu 30. Muốn sinh list số nguyên có độ dài từ 1 đến 8 bằng Hypothesis, chọn phương án nào?
A. st.lists(st.integers(), min_size=1, max_size=8).
B. st.sets(st.integers(), size_min=1, size_max=8).
C. st.sampled_from(st.integers(), min_size=1, max_size=8).
D. st.tuples(st.integers(), min_size=1, max_size=8).
Đáp án đúng: A

Câu 31. Nếu dùng assume để loại bỏ quá nhiều input Hypothesis sinh ra, rủi ro chính là gì?
A. Mọi input bị ép thành dữ liệu hợp lệ theo schema.
B. Tất cả trường hợp biên được sinh nhiều hơn mặc định.
C. Quá nhiều mẫu bị loại khiến sinh test kém hiệu quả.
D. Hypothesis tự đánh dấu tất cả ví dụ là xfail.
Đáp án đúng: C

Câu 32. Muốn bổ sung một case cố định quan trọng cạnh các case Hypothesis sinh tự động, dùng gì?
A. Decorator settings để thêm ví dụ xác định.
B. Decorator example để thêm ví dụ xác định.
C. Decorator reproduce_failure để thêm ví dụ xác định.
D. Decorator seed để thêm ví dụ xác định.
Đáp án đúng: B

Câu 33. Property nào thích hợp để thử hàm encode và decode khi dữ liệu đầu vào hợp lệ?
A. Giải mã dữ liệu mã hóa phải trả lại input ban đầu.
B. Giải mã phải giữ nguyên độ dài của byte đầu ra.
C. Mọi lần mã hóa phải tạo chuỗi khác với input.
D. Mọi chuỗi được mã hóa đều phải ngắn hơn input.
Đáp án đúng: A

Câu 34. Trong pytest, với plugin pytest-asyncio, cách phổ biến để chạy coroutine test là gì?
A. Đánh dấu test bằng pytest.mark.parametrize phù hợp.
B. Đánh dấu test bằng pytest.mark.usefixtures phù hợp.
C. Đánh dấu test bằng pytest.mark.skipif phù hợp.
D. Đánh dấu test bằng pytest.mark.asyncio phù hợp.
Đáp án đúng: D

Câu 35. Khi kiểm thử task asyncio bị cancel trong lúc chờ I/O, kết quả quan trọng nào cần xác minh?
A. Task tự chạy lại từ đầu mà không phát exception.
B. Task luôn chặn việc hủy tới khi chương trình thoát.
C. Task trả thành công và bỏ qua mọi cleanup trong finally.
D. Task bị hủy và finally vẫn giải phóng tài nguyên.
Đáp án đúng: D

Câu 36. Thay vì dùng sleep cố định để đợi một coroutine trong test, nên đồng bộ thế nào?
A. Tăng sleep đủ dài để vượt độ trễ CI dự kiến.
B. Đợi đúng một lượt CPU scheduler rồi assert.
C. Dùng Event hoặc Future để chờ điều kiện cụ thể.
D. Dùng vòng while bận kiểm tra liên tục không await.
Đáp án đúng: C

Câu 37. Khi fixture tạo dữ liệu database cho từng test, cơ chế nào thường đảm bảo cách ly tốt?
A. Mở transaction riêng, rollback sau mỗi test.
B. Giữ toàn bộ bản ghi mẫu lại qua tất cả lượt chạy.
C. Dùng transaction chung và commit sau mọi bài kiểm thử.
D. Xóa database production mỗi khi một test thất bại.
Đáp án đúng: A

Câu 38. Khi kiểm thử migration database, điều gì nên được xác minh ngoài việc lệnh chạy không báo lỗi?
A. Mọi bảng được tạo mới không cần giữ dữ liệu cũ.
B. Chỉ số dòng được in ra console đủ lớn để qua test.
C. Schema và dữ liệu sau migration thỏa invariant.
D. Thời gian chạy migration nhỏ hơn một mili giây.
Đáp án đúng: C

Câu 39. Vì sao chỉ dùng SQLite in-memory có thể bỏ sót lỗi của ứng dụng dùng PostgreSQL?
A. SQLite tự động mô phỏng transaction isolation thực.
B. PostgreSQL không hỗ trợ truy vấn dùng trong test.
C. SQLite luôn thực thi đầy đủ mọi tính năng PostgreSQL.
D. Hai hệ quản trị khác nhau về kiểu dữ liệu và SQL.
Đáp án đúng: D

Câu 40. Khi test một endpoint JSON bằng test client, cần xác minh gì để biết hợp đồng API đúng?
A. Chỉ xác nhận server không in traceback ra stdout.
B. Kiểm tra status, header và cấu trúc JSON trả về.
C. Chỉ xem hàm controller có được gọi hay không.
D. Chỉ đo thời gian gọi ngắn hơn một giây.
Đáp án đúng: B

Câu 41. Khi endpoint nhận dữ liệu không hợp lệ, một bài test âm tính tốt cần kiểm tra gì?
A. Mọi lỗi đều chuyển thành HTTP 500 để dễ phát hiện.
B. Status lỗi và validation không lộ thông tin nhạy cảm.
C. Body được ghi xuống database trước khi trả lỗi.
D. Status thành công và việc bỏ qua toàn bộ validation.
Đáp án đúng: B

Câu 42. Để kiểm thử chương trình CLI như một process độc lập, nên kiểm tra tập tín hiệu nào?
A. Chỉ số tham số CLI đã truyền vào subprocess.
B. Chỉ tên file Python được gọi trong subprocess.
C. Chỉ thời gian khởi tạo interpreter của process.
D. Exit code cùng stdout, stderr và tác động phụ.
Đáp án đúng: D

Câu 43. Khi test CLI ghi file dựa vào biến môi trường, cần cách ly dữ liệu và môi trường thế nào?
A. Dùng chung thư mục làm việc và env của máy CI.
B. Giữ kết quả test trước làm đầu vào cho test tiếp.
C. Dùng thư mục tạm và biến môi trường riêng cho test.
D. Ghi thẳng vào thư mục dữ liệu thật để sát production.
Đáp án đúng: C

Câu 44. Với Playwright, locator nào thường bền hơn khi nút có tên truy cập rõ ràng?
A. Locator dựa vào vị trí thứ ba trong danh sách nút.
B. Locator gắn vào chuỗi class CSS tạo ngẫu nhiên.
C. get_by_role với role và accessible name của nút.
D. Locator phụ thuộc vào tọa độ pixel trên màn hình.
Đáp án đúng: C

Câu 45. Vì sao nên dùng cơ chế auto-wait của Playwright thay vì sleep cứng khi click một nút?
A. Đợi điều kiện tương tác thực tế thay vì thời gian cố định.
B. Tự động xác nhận mọi API backend đều thành công.
C. Bỏ qua kiểm tra phần tử hiển thị trên trình duyệt.
D. Luôn đợi đúng một giây trước mọi thao tác click.
Đáp án đúng: A

Câu 46. Trong Selenium, cách nào phù hợp để chờ một nút có thể bấm trước thao tác click?
A. time.sleep cố định cho mọi trạng thái của trang.
B. WebDriverWait cùng điều kiện element_to_be_clickable.
C. Implicit wait để xác nhận mọi animation đã hoàn tất.
D. Gọi find_element liên tục mà không giới hạn thời gian.
Đáp án đúng: B

Câu 47. Khi chạy test hành trình trình duyệt song song, điều kiện gì tránh việc các test ảnh hưởng nhau?
A. Tắt mọi thao tác cleanup để dữ liệu vẫn còn.
B. Cho mọi test dùng chung một tài khoản đang đăng nhập.
C. Chạy test theo thứ tự tên để giữ đúng trạng thái.
D. Tạo tài khoản và dữ liệu riêng cho từng worker test.
Đáp án đúng: D

Câu 48. Khi một UI test phụ thuộc dịch vụ bên thứ ba thường xuyên không ổn định, cách kiểm chứng hợp lý là gì?
A. Bỏ assertion nội dung vì backend khó dự đoán.
B. Tăng timeout mọi bước mà không kiểm soát dữ liệu.
C. Giả lập ranh giới ngoài và test contract riêng.
D. Chạy test đến khi thành công rồi chọn lần đầu qua.
Đáp án đúng: C

Câu 49. Branch coverage bổ sung thông tin gì so với chỉ đo line coverage của bộ test?
A. Đo riêng thời gian chạy của từng hàm trong chương trình.
B. Bảo đảm không còn bất cứ trường hợp dữ liệu biên.
C. Bảo đảm tất cả các assertion đều phát hiện lỗi logic.
D. Cho thấy các nhánh quyết định đã được đi qua hay chưa.
Đáp án đúng: D

Câu 50. Mutation testing giúp đánh giá chất lượng assertion trong bộ test như thế nào?
A. Xáo trộn thứ tự test để tự sửa lỗi thiết kế.
B. Thay đổi nhỏ mã và đo test có bắt được lỗi hay không.
C. Nhân bản số lượng test để tăng line coverage tức thời.
D. Chạy một test với nhiều phiên bản Python không sửa mã.
Đáp án đúng: B

Câu 51. Khi bộ kiểm thử chạy song song trên CI, yêu cầu quan trọng nhất về dữ liệu test là gì?
A. Mỗi worker dùng chung cổng mạng cố định bắt buộc.
B. Test phụ thuộc vào thứ tự thu thập do pytest chọn.
C. Mỗi test ghi vào cùng tên file để đối chiếu dễ.
D. Test không dựa vào trạng thái chia sẻ dễ tranh chấp.
Đáp án đúng: D

Câu 52. Khi một bài test thỉnh thoảng thất bại do timing, cách xử lý ưu tiên là gì?
A. Giảm số assertion để tránh tình huống chậm.
B. Tăng số lần retry đến khi phần lớn lượt chạy qua.
C. Tìm nguồn không ổn định và sửa cơ chế đồng bộ.
D. Bỏ test khỏi CI nhưng giữ tên ở bộ kiểm thử.
Đáp án đúng: C
