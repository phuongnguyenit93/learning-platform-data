1. Một std::thread vẫn joinable khi đối tượng bị hủy tại cuối hàm. Kết quả nào đúng theo C++?
A. Luồng tự được join trước khi hủy đối tượng thread.
B. Luồng tự được detach trước khi hủy đối tượng thread.
C. Hàm hủy chờ hết thời gian rồi hủy luồng đang chạy.
D. Hàm std::terminate được gọi do thread còn joinable.
Đáp án đúng: D

2. Ứng dụng định detach một thread đang truy cập biến cục bộ của hàm gọi. Nguy cơ nào cần xử lý?
A. Luồng sẽ tự sao chép biến cục bộ trước khi hàm kết thúc.
B. Luồng sẽ tự dừng khi hàm tạo đối tượng thread trả về.
C. Luồng sẽ được join tự động trước khi biến cục bộ bị hủy.
D. Luồng có thể dùng tham chiếu sau khi biến đã hết đời.
Đáp án đúng: D

3. Một hàm worker nhận int& để cập nhật số đếm; khi tạo std::thread, đối số lại được truyền theo giá trị. Cách gọi phù hợp?
A. Truyền std::move(count) khi tạo thread cho tham số tham chiếu.
B. Truyền một bản chép count rồi thay bằng mutex sau khi join.
C. Truyền std::ref(count) khi tạo thread cho tham số tham chiếu.
D. Truyền count dưới dạng con trỏ void mà không đổi chữ ký hàm.
Đáp án đúng: C

4. Hàm tạo thread với lambda bắt biến local bằng tham chiếu rồi trả về trước khi join. Cách chỉnh nào phù hợp?
A. Chỉ thêm std::atomic vào biến local mà giữ nguyên tuổi thọ.
B. Dùng detach ngay để biến local tiếp tục sống cùng thread.
C. Chỉ thêm std::mutex mới mà bỏ qua thời điểm biến bị hủy.
D. Bảo đảm dữ liệu sống đủ lâu hoặc join trước khi rời phạm vi.
Đáp án đúng: D

5. Một worker dùng std::jthread trong C++20 để giảm rủi ro quên join. Đặc điểm nào phù hợp?
A. Hàm hủy chỉ detach luồng và bỏ qua yêu cầu dừng.
B. Hàm hủy yêu cầu dừng rồi join nếu jthread còn joinable.
C. Hàm hủy xóa tức thì luồng dù nó đang giữ tài nguyên.
D. Hàm hủy chờ luồng kết thúc nhưng không bao giờ yêu cầu dừng.
Đáp án đúng: B

6. Worker nhận std::stop_token nhưng vòng xử lý không kiểm tra token. Khi gọi request_stop, điều gì xảy ra?
A. Luồng bị chấm dứt tức thì tại lệnh đang thực thi.
B. Hệ điều hành buộc đóng mọi descriptor do worker tạo.
C. Mọi mutex của luồng tự mở khóa trước khi vòng lặp kết thúc.
D. Yêu cầu dừng được ghi nhận nhưng worker phải tự hợp tác.
Đáp án đúng: D

7. Nhóm lấy std::thread::hardware_concurrency để đặt số luồng cố định. Cách hiểu nào đúng?
A. Đây là giới hạn cứng và luôn lớn hơn một ở mọi máy.
B. Đây là số luồng có thể chạy song song không cần đồng bộ.
C. Đây là giá trị gợi ý và có thể trả về số không.
D. Đây là số lõi dành riêng cho chương trình trong toàn bộ đời chạy.
Đáp án đúng: C

8. Hai thread cùng đọc ghi biến int thông thường mà không có đồng bộ. Vấn đề chính theo mô hình C++ là gì?
A. Giá trị có thể cũ nhưng chương trình vẫn luôn hợp lệ.
B. Chỉ có rủi ro hiệu năng vì phép gán int là nguyên tử.
C. Cả hai thread tự động có thứ tự nhờ scheduler hệ điều hành.
D. Có data race và chương trình có hành vi không xác định.
Đáp án đúng: D

9. Nhiều thread chỉ tăng một bộ đếm độc lập, không dùng nó để công bố dữ liệu khác. Memory order nào có thể đủ?
A. Dùng volatile int với phép tăng không thêm khóa.
B. Dùng int thông thường và chờ join trước khi đọc.
C. Dùng atomic fetch_add với memory_order_relaxed.
D. Dùng atomic load với memory_order_release khi tăng.
Đáp án đúng: C

10. Bộ đếm atomic được cập nhật qua nhiều thread và không được mất lượt tăng. Lệnh nào phù hợp?
A. Dùng load rồi store giá trị cộng một ở từng thread.
B. Dùng fetch_add để thực hiện phép tăng nguyên tử.
C. Dùng volatile và toán tử ++ cho cùng bộ đếm.
D. Dùng fence rồi tăng một biến int thông thường.
Đáp án đúng: B

11. Một biến chia sẻ được đánh dấu volatile để tránh trình biên dịch tối ưu, nhưng vẫn bị nhiều thread ghi cùng lúc. Nhận định nào đúng?
A. volatile không thay thế atomic hoặc khóa để đồng bộ thread.
B. volatile buộc mọi thao tác ghi được tuần tự hóa toàn cục.
C. volatile tạo quan hệ happens-before giữa các thread ghi.
D. volatile tự tạo khóa cho phép chỉ một thread sửa biến.
Đáp án đúng: A

12. Một hàm xử lý đơn hàng chỉ cần giữ mutex trong một phạm vi cố định. Cách bảo vệ RAII nào thích hợp?
A. Gọi mutex.lock rồi bỏ qua mở khóa ở nhánh ngoại lệ.
B. Tạo std::future và chờ nó trước khi sửa đơn hàng.
C. Dùng std::lock_guard để mở khóa theo vòng đời scope.
D. Tạo biến volatile để ngăn hai thread sửa cùng lúc.
Đáp án đúng: C

13. Một consumer cần tạm mở khóa mutex trong lúc chờ condition_variable. Kiểu khóa nào phù hợp?
A. Dùng std::lock_guard rồi truyền nó trực tiếp cho wait.
B. Dùng std::unique_lock để wait nhả và lấy lại mutex.
C. Dùng std::atomic_flag thay cho mọi đối tượng khóa.
D. Dùng std::scoped_lock nhưng không lưu mutex thực tế.
Đáp án đúng: B

14. Hai thread cần lấy đồng thời mutex A và B, nhưng thứ tự khóa có thể khác giữa các hàm. Cách nào giúp tránh bế tắc?
A. Dùng std::scoped_lock cho cả A và B trong cùng phạm vi.
B. Dùng lock_guard lấy A rồi B ở mọi nhánh không nhất quán.
C. Dùng sleep giữa hai lệnh khóa để tránh va chạm tức thì.
D. Dùng volatile cho cả hai mutex trước khi khóa lần lượt.
Đáp án đúng: A

15. Thread 1 giữ A chờ B, còn thread 2 giữ B chờ A, và cả hai đứng yên. Đây là tình huống gì?
A. Deadlock do vòng chờ tài nguyên giữa hai mutex.
B. Starvation vì một thread luôn được ưu tiên hơn.
C. Data race do nhiều thread sửa dữ liệu không khóa.
D. False sharing do hai biến gần nhau trong bộ nhớ cache.
Đáp án đúng: A

16. Một thread giữ mutex trong khi chờ HTTP nhiều giây, khiến các thread khác không dùng được bảng trạng thái. Cách cải thiện nào hợp lý?
A. Thay mutex bằng volatile để phần I/O tiếp tục đồng bộ.
B. Tăng thời gian sleep trong lúc đang giữ khóa chung.
C. Tạo thêm mutex khác nhưng vẫn giữ nguyên khóa cũ.
D. Thu hẹp critical section và đưa I/O lâu ra ngoài khóa.
Đáp án đúng: D

17. Dữ liệu cấu hình được nhiều thread đọc và hiếm khi sửa. Cấu trúc khóa nào có thể phù hợp?
A. Dùng std::mutex với mọi thread đọc đồng thời không khóa.
B. Dùng std::condition_variable thay cho khóa khi đọc.
C. Dùng std::thread::detach để loại bỏ nhu cầu khóa ghi.
D. Dùng std::shared_mutex cho đọc chung và ghi độc quyền.
Đáp án đúng: D

18. Một nhóm dùng recursive_mutex để cho cùng thread khóa lại trong chuỗi hàm. Điều gì vẫn cần xem xét?
A. Nó không loại bỏ deadlock giữa những thread khác nhau.
B. Nó bảo đảm mọi dữ liệu khác đều tránh được data race.
C. Nó tự nhận biết các vòng chờ giữa hai mutex độc lập.
D. Nó làm mọi critical section chạy hoàn toàn song song.
Đáp án đúng: A

19. Hàm sửa trạng thái có thể ném exception giữa chừng khi giữ mutex. Cách nào giảm nguy cơ bỏ quên unlock?
A. Dùng mutex.lock rồi chỉ unlock ở cuối nhánh thành công.
B. Dùng std::atomic_thread_fence thay cho thao tác unlock.
C. Dùng khóa RAII để mở khóa khi stack unwinding diễn ra.
D. Dùng detached thread để nó tự giải phóng mutex khi lỗi.
Đáp án đúng: C

20. Một worker không được chờ vô hạn khi một mutex đang bận. Cách xử lý nào phù hợp?
A. Dùng lock_guard rồi gọi detach nếu không lấy được khóa.
B. Dùng sleep trước mutex.lock để luôn bảo đảm không chặn.
C. Dùng volatile trên mutex để khóa tự hết hạn sau timeout.
D. Dùng try_lock hoặc timed mutex với nhánh không lấy được khóa.
Đáp án đúng: D

21. Một consumer chờ queue có phần tử bằng condition_variable. Cách chờ nào đúng?
A. Chờ trong lúc kiểm tra predicate dưới unique_lock.
B. Chờ một lần rồi luôn giả định queue đã có dữ liệu.
C. Đọc queue ngoài mutex và dùng notify làm điều kiện.
D. Chỉ dùng sleep để thay thế predicate của condition.
Đáp án đúng: A

22. Producer notify trước khi consumer bắt đầu wait, nhưng dữ liệu vẫn có trong queue. Làm sao tránh ngủ mãi?
A. Consumer dựa hoàn toàn vào số notify đã được gửi.
B. Consumer bắt buộc sleep ngắn hơn thời gian producer.
C. Consumer kiểm tra predicate trạng thái trước khi chờ.
D. Consumer luôn gọi wait trước lần đọc trạng thái đầu.
Đáp án đúng: C

23. Một thread thoát wait dù không có phần tử mới do spurious wakeup. Cách xử lý đúng là gì?
A. Xem mỗi lần thức dậy là tín hiệu luôn có phần tử.
B. Lặp kiểm tra predicate sau mọi lần thức dậy.
C. Đóng condition_variable vì nó không còn đáng tin.
D. Bỏ mutex khi chờ để scheduler tránh đánh thức giả.
Đáp án đúng: B

24. Khi host yêu cầu shutdown, các consumer đang chờ trên condition_variable không thức dù cờ dừng đã đổi. Cần làm gì?
A. Chỉ đổi biến Boolean thường mà không đánh thức consumer.
B. Gọi detach trên consumer để các wait tự kết thúc.
C. Đổi trạng thái dừng có đồng bộ rồi phát notify phù hợp.
D. Xóa queue trong thread chính mà không dùng mutex.
Đáp án đúng: C

25. Một thuật toán muốn chờ trên loại lock khác unique_lock<mutex> tiêu chuẩn. Thành phần nào phù hợp?
A. Dùng condition_variable với một int thay cho unique_lock.
B. Dùng std::future để tự phát notify cho mọi thread.
C. Dùng condition_variable_any với đối tượng khóa thích hợp.
D. Dùng std::atomic mà không cần điều kiện kiểm tra trạng thái.
Đáp án đúng: C

26. Queue chỉ nhận thêm một tác vụ và một consumer có thể thực hiện nó; nên cân nhắc tín hiệu nào?
A. Dùng notify_one để đánh thức một thread đang chờ.
B. Dùng notify_all để bảo đảm mọi thread đều xử lý tác vụ.
C. Không phát notify vì consumer tự thức khi queue đổi.
D. Dùng notify_one nhưng không bảo vệ trạng thái queue.
Đáp án đúng: A

27. Một std::async dùng launch::deferred để xử lý tác vụ nặng. Tác vụ sẽ chạy vào thời điểm nào?
A. Nó luôn chạy ngay trên một thread mới lúc gọi std::async.
B. Nó chạy khi scheduler hệ điều hành đánh thức tiến trình.
C. Nó chạy khi một lời gọi chờ hoặc lấy kết quả cần thực thi.
D. Nó chỉ chạy sau khi một mutex khác được nhả tự động.
Đáp án đúng: C

28. Nhóm cần đảm bảo tác vụ std::async được khởi chạy bất đồng bộ thay vì trì hoãn. Chính sách nào phù hợp?
A. Dùng std::launch::deferred khi gọi std::async.
B. Dùng std::launch::async khi gọi std::async.
C. Dùng chính sách mặc định rồi giả định thread luôn mới.
D. Dùng std::future_status::deferred khi tạo tác vụ.
Đáp án đúng: B

29. Một std::future đã gọi get thành công, rồi mã lại gọi get lần nữa. Điều gì cần lưu ý?
A. future có thể gọi get vô hạn như đối tượng shared_future.
B. future thường chỉ lấy kết quả một lần, sau đó không còn valid.
C. future tự chạy lại tác vụ sau mỗi lần get được gọi.
D. future không mất trạng thái sau get nếu có giá trị int.
Đáp án đúng: B

30. Task làm việc với promise gặp exception và muốn bên giữ future nhận được lỗi. Cách chuyển nào đúng?
A. Dùng promise.set_value với giá trị lỗi không đúng kiểu.
B. Gọi future.wait rồi bỏ qua hoàn toàn lỗi của task.
C. Gọi promise.get_future lần nữa và ném lỗi tại đây.
D. Dùng promise.set_exception để chuyển lỗi tới future.
Đáp án đúng: D

31. Một std::promise bị hủy trước khi cung cấp kết quả, nhưng future vẫn được đợi. Điều gì xảy ra?
A. Future có thể nhận lỗi broken_promise qua trạng thái chia sẻ.
B. Future luôn trả giá trị mặc định của kiểu dữ liệu được hứa.
C. Future tự động chuyển sang trạng thái deferred để chạy task.
D. Future luôn chờ vô hạn vì không có cơ chế báo promise hủy.
Đáp án đúng: A

32. Nhiều consumer cần đọc cùng một kết quả bất đồng bộ nhiều lần. Kiểu nào phù hợp?
A. Dùng một std::future rồi mỗi thread gọi get riêng.
B. Dùng std::shared_future để nhiều nơi gọi get được.
C. Dùng std::promise để các thread tự đọc trực tiếp.
D. Dùng std::packaged_task rồi sao chép trạng thái task.
Đáp án đúng: B

33. Nhóm có hàm callable và muốn gắn nó với future nhưng tự chọn nơi thực thi. Công cụ nào thích hợp?
A. Dùng std::shared_mutex để lập lịch callable vào worker.
B. Dùng std::condition_variable để tự tạo kết quả future.
C. Dùng std::atomic_flag để chạy callable trên thread mới.
D. Dùng std::packaged_task để gói callable và lấy future.
Đáp án đúng: D

34. Một chương trình muốn kiểm tra future đã sẵn sàng mà không đợi vô hạn. Cách nào phù hợp?
A. Dùng get trực tiếp vì nó luôn trả lại nếu chưa xong.
B. Dùng wait_for với timeout rồi kiểm tra future_status.
C. Dùng wait không tham số vì nó hỗ trợ timeout mặc định.
D. Dùng valid để xác nhận rằng kết quả đã sẵn sàng.
Đáp án đúng: B

35. Thread A ghi dữ liệu thường rồi store cờ atomic với release; thread B load cờ với acquire và thấy giá trị A ghi. Điều gì được bảo đảm?
A. Mọi ghi của mọi thread đều tuần tự hoàn toàn theo thời gian.
B. Các biến dữ liệu thường tự biến thành atomic kể từ lúc đó.
C. Ghi trước release có thể thấy sau acquire tương ứng.
D. Mọi load relaxed khác đều nhìn thấy cùng dữ liệu mới.
Đáp án đúng: C

36. Một cờ atomic dùng relaxed để báo dữ liệu thường đã sẵn sàng, nhưng thread khác đọc dữ liệu đó không có đồng bộ khác. Vấn đề gì?
A. Relaxed bảo đảm mọi ghi thường trước store luôn được nhìn thấy.
B. Relaxed tự tạo mutex quanh mọi biến được đọc sau load.
C. Relaxed không cho phép bất kỳ load/store nguyên tử nào.
D. Relaxed không tự tạo quan hệ đồng bộ để công bố dữ liệu thường.
Đáp án đúng: D

37. Khi cần thứ tự tuần tự nhất quán giữa các thao tác atomic ở nhiều thread, chính sách nào thích hợp?
A. Dùng memory_order_seq_cst cho thứ tự chung của atomic.
B. Dùng memory_order_relaxed để tự tạo thứ tự toàn cục.
C. Dùng memory_order_release cho mọi thao tác load.
D. Dùng volatile trên biến để buộc thứ tự tuần tự chung.
Đáp án đúng: A

38. Một compare_exchange_weak thất bại dù không có thay đổi giá trị quan sát được. Cách viết vòng lặp nào đúng?
A. Thử lại khi thất bại giả, dùng expected đã cập nhật.
B. Xem một lần thất bại là bằng chứng có thread khác ghi.
C. Bỏ qua thất bại và coi biến đã đổi thành desired.
D. Dùng compare_exchange_weak chỉ khi không có cạnh tranh.
Đáp án đúng: A

39. Cơ chế stack lock-free dùng CAS trên địa chỉ node nhưng node bị lấy ra rồi được đưa lại cùng địa chỉ, khiến CAS sai về lịch sử. Vấn đề là gì?
A. Đó là false sharing, chỉ cần thêm padding cho địa chỉ.
B. Đó là ABA, cần xem phiên bản hoặc cơ chế thu hồi node.
C. Đó là deadlock, chỉ cần chuyển mutex sang recursive.
D. Đó là spurious wakeup, chỉ cần dùng condition_variable.
Đáp án đúng: B

40. Hai atomic counter độc lập nằm trên cùng cache line và nhiều core cập nhật chúng liên tục, làm throughput giảm. Nguyên nhân nào có thể xảy ra?
A. False sharing làm các core tranh chấp cache line.
B. Data race vì cả hai biến atomic nằm gần nhau trong bộ nhớ.
C. Deadlock vì atomic bắt buộc đợi mutex của biến còn lại.
D. ABA vì hai counter luôn cùng một giá trị trong cache.
Đáp án đúng: A

41. Đơn hàng có ba trường trạng thái cần luôn được cập nhật và đọc như một khối nhất quán. Chỉ đổi từng trường sang atomic có đủ không?
A. Không, cần một giao thức đồng bộ cho trạng thái tổng thể.
B. Có, mỗi atomic riêng bảo đảm snapshot ba trường nhất quán.
C. Có, chỉ cần đổi cả ba atomic thành memory_order_relaxed.
D. Có, chỉ cần thêm volatile cho biến thứ ba trong bản ghi.
Đáp án đúng: A

42. Một bộ đếm cục bộ của từng worker không nên bị thread khác đọc nhầm và không cần chia sẻ. Cơ chế nào phù hợp?
A. Dùng static thường để các thread có bộ đếm tách biệt.
B. Dùng thread_local để mỗi thread có một instance riêng.
C. Dùng volatile static để dữ liệu tự thành riêng từng thread.
D. Dùng shared_future để giữ biến cục bộ của mỗi thread.
Đáp án đúng: B

43. Nhiều thread cùng push_back lên một std::vector đang dùng chung mà không có khóa. Điều gì đúng?
A. vector tự khóa mọi thao tác thêm phần tử theo chuẩn C++.
B. Chỉ cần reserve trước là mọi push_back đều thread-safe.
C. Phải đồng bộ push_back để tránh data race trên vector.
D. Chỉ cần đọc size bằng atomic là mọi push_back đều an toàn.
Đáp án đúng: C

44. Nhóm chạy std::for_each với chính sách std::execution::par trên danh sách, nhưng lambda sửa một biến tổng thông thường. Rủi ro chính là gì?
A. Các lambda có thể data race khi cùng cập nhật biến tổng.
B. Chính sách par buộc lambda chạy tuần tự theo chỉ số mảng.
C. Các phép cộng lên int thường tự thành nguyên tử trong par.
D. Thuật toán tự tạo mutex chung cho các biến ngoài lambda.
Đáp án đúng: A

45. Một thread ghi biến thường trong mutex rồi unlock; thread khác lock cùng mutex trước khi đọc. Điều gì hợp lệ?
A. Không có thứ tự nào vì hai thread dùng biến thường.
B. Chỉ có thứ tự nếu biến thường được khai báo volatile.
C. Không cần lock ở thread đọc vì thread ghi đã unlock.
D. Unlock đồng bộ với lần lock thành công kế tiếp.
Đáp án đúng: D

46. Ứng dụng tạo task vào một queue không giới hạn nhanh hơn tốc độ worker xử lý; bộ nhớ tăng liên tục. Biện pháp nào phù hợp?
A. Chỉ tăng số thread mà giữ queue phát triển không giới hạn.
B. Đặt queue có giới hạn và cơ chế backpressure rõ ràng.
C. Chỉ thêm sleep ngẫu nhiên trong consumer đang chờ việc.
D. Chuyển mọi phần tử queue thành atomic để giảm bộ nhớ.
Đáp án đúng: B

47. Một lỗi dữ liệu chỉ xuất hiện khi chạy nhiều thread và biến mất khi đặt breakpoint trong debugger. Cách kiểm chứng nào phù hợp?
A. Chỉ dùng debugger vì breakpoint đảm bảo tái hiện race.
B. Chỉ thêm volatile vào các biến để chặn mọi tối ưu.
C. Dùng ThreadSanitizer và thử tải song song để tìm race.
D. Chỉ tăng mức tối ưu compiler để mọi truy cập có thứ tự.
Đáp án đúng: C

48. Khi ba thread cùng xử lý nhiều pha mô phỏng, không thread nào được sang pha sau trước khi cả ba xong pha hiện tại. Công cụ C++20 nào phù hợp?
A. Dùng std::latch rồi dùng lại latch đó cho từng pha.
B. Dùng std::barrier để đồng bộ các thread ở từng pha.
C. Dùng std::mutex khóa riêng mỗi thread ở từng pha.
D. Dùng std::future chung và gọi get lặp cho từng pha.
Đáp án đúng: B