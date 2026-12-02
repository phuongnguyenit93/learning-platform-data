# Starvation, livelock, đảo ngược ưu tiên và chuyển giao ưu tiên

Trong hệ thống đa luồng, việc bảo vệ dữ liệu dùng chung mới chỉ giải quyết một phần bài toán đồng bộ. Một chương trình còn phải bảo đảm các luồng có cơ hội tiến triển, tài nguyên được phân phối hợp lý và tác vụ quan trọng có thể hoàn thành đúng hạn. Một khóa có thể bảo vệ dữ liệu hoàn toàn chính xác nhưng vẫn khiến một luồng chờ vô hạn. Hai luồng có thể liên tục nhường nhau nhưng không luồng nào hoàn thành công việc. Một tác vụ ưu tiên cao có thể bị trì hoãn bởi tác vụ ưu tiên thấp đang giữ khóa.

Bài học này tập trung vào bốn hiện tượng liên quan đến tiến triển và lập lịch:

- **Starvation (đói tài nguyên):** một tác vụ liên tục bị từ chối CPU hoặc tài nguyên cần thiết trong khi hệ thống và các tác vụ khác vẫn tiến triển.
- **Livelock (khóa sống):** các tác vụ vẫn hoạt động, thay đổi trạng thái hoặc phản ứng với nhau nhưng không tạo ra tiến triển hữu ích.
- **Priority inversion (đảo ngược ưu tiên):** tác vụ ưu tiên cao phải chờ tài nguyên do tác vụ ưu tiên thấp giữ, và có thể bị tác vụ ưu tiên trung bình trì hoãn thêm.
- **Priority inheritance (chuyển giao ưu tiên):** cơ chế tạm nâng ưu tiên của tác vụ đang giữ tài nguyên để nó có thể giải phóng tài nguyên sớm hơn cho tác vụ ưu tiên cao đang chờ.

Các hiện tượng này xuất hiện trong hệ điều hành, máy chủ đa luồng, hệ thống nhúng, hệ thống thời gian thực và cả các dịch vụ phân tán. Chúng liên quan đến tính tiến triển (liveness), chính sách lập lịch, quản lý khóa và độ tin cậy của hệ thống.

## 1. Phân biệt an toàn và tiến triển

Một chương trình đồng thời cần đáp ứng hai nhóm thuộc tính:

- **Safety (tính an toàn):** điều xấu không xảy ra. Ví dụ, hai luồng không đồng thời ghi vào một cấu trúc dữ liệu theo cách làm hỏng bất biến của nó.
- **Liveness (tính tiến triển):** điều tốt cuối cùng xảy ra. Ví dụ, một yêu cầu được xử lý, một luồng đang chờ cuối cùng nhận được khóa hoặc một tác vụ hoàn thành trước hạn.

Mutex có thể bảo đảm mutual exclusion để bảo vệ vùng tới hạn. Tuy nhiên, mutual exclusion tự nó không bảo đảm công bằng hoặc thời gian chờ hữu hạn. Nếu chính sách cấp khóa cho phép một luồng liên tục lấy khóa trước các luồng khác, hệ thống vẫn an toàn nhưng một số luồng có thể bị starvation.

Ba hiện tượng starvation, livelock và priority inversion đều có thể làm giảm tiến triển, nhưng nguyên nhân khác nhau:

| Hiện tượng | Điều đang xảy ra | Dấu hiệu nổi bật |
|---|---|---|
| Starvation | Một tác vụ không được cấp tài nguyên hoặc CPU đủ để tiến lên | Tác vụ chờ rất lâu trong khi tác vụ khác vẫn hoàn thành |
| Livelock | Các tác vụ liên tục phản ứng hoặc thử lại nhưng không hoàn thành công việc | CPU hoặc hoạt động hệ thống vẫn có, nhưng trạng thái hữu ích không thay đổi |
| Priority inversion | Tác vụ ưu tiên cao bị chặn bởi tài nguyên do tác vụ ưu tiên thấp giữ | Độ trễ của tác vụ quan trọng phụ thuộc vào tác vụ có ưu tiên thấp hơn |

Để tránh nhầm lẫn, cần phân biệt chúng với deadlock. Trong deadlock, một nhóm tác vụ chờ lẫn nhau theo chu trình phụ thuộc và không tác vụ nào trong nhóm có thể tiếp tục. Trong starvation, hệ thống vẫn có thể hoàn thành nhiều công việc khác. Trong livelock, các tác vụ vẫn thay đổi trạng thái nhưng hành động của chúng không đưa hệ thống đến kết quả mong muốn.

## 2. Starvation: một tác vụ bị bỏ đói

### 2.1. Khái niệm và nguyên nhân

Starvation xảy ra khi một tác vụ không nhận được tài nguyên cần thiết trong thời gian không giới hạn hoặc vượt quá giới hạn chấp nhận được, dù tài nguyên vẫn được cấp cho tác vụ khác.

Tài nguyên bị thiếu có thể là:

- **CPU:** bộ lập lịch luôn chọn các luồng ưu tiên cao hơn, khiến luồng ưu tiên thấp không được chạy.
- **Khóa:** một luồng liên tục giành được mutex trước luồng đang chờ lâu hơn.
- **Quyền truy cập dữ liệu:** chính sách reader-writer lock ưu tiên reader có thể khiến writer liên tục bị trì hoãn khi reader mới vẫn được phép vào.
- **I/O hoặc hàng đợi:** các yêu cầu có mức ưu tiên cao liên tục chen trước một yêu cầu cũ.
- **Kết nối hoặc worker:** một nhóm yêu cầu chiếm hết pool trong khi một loại yêu cầu khác không có cơ hội được phục vụ.

Starvation không nhất thiết do lỗi trong thuật toán khóa. Nó có thể xuất phát từ chính sách lập lịch hoặc chính sách phân phối tài nguyên được thiết kế để tối đa hóa thông lượng cho một nhóm tác vụ.

### 2.2. Ví dụ: writer bị starvation trong reader-writer lock

Giả sử một cấu trúc dữ liệu cho phép nhiều reader đọc đồng thời nhưng writer cần quyền truy cập độc quyền. Với chính sách ưu tiên reader, khi một writer đang chờ, reader mới vẫn có thể được phép vào nếu còn reader đang hoạt động.

Nếu luồng reader liên tục đến, số reader đang giữ khóa có thể không bao giờ về 0. Writer phải chờ vô hạn dù mỗi reader chỉ giữ khóa trong thời gian ngắn.

Tình huống minh họa:

1. Reader A lấy read lock.
2. Writer W đến và chờ write lock.
3. Reader B đến; chính sách cho phép B lấy read lock vì A vẫn đang đọc.
4. Reader A hoàn thành, nhưng Reader C đến và tiếp tục được phép đọc.
5. Chuỗi reader mới liên tục thay thế reader cũ, khiến W không có khoảng trống để lấy write lock.

Một chính sách ưu tiên writer có thể ngăn tình huống này bằng cách không cho reader mới vào khi writer đang chờ. Tuy nhiên, nếu writer đến liên tục, reader cũng có thể bị starvation. Vì vậy, lựa chọn chính sách cần dựa vào yêu cầu của hệ thống, chẳng hạn độ trễ tối đa cho từng loại yêu cầu.

### 2.3. Công bằng và giới hạn thời gian chờ

Một cơ chế đồng bộ được gọi là công bằng theo FIFO khi các tác vụ được phục vụ theo thứ tự vào hàng đợi, trong phạm vi các điều kiện và quy tắc hủy đã xác định. Một số mutex không cam kết FIFO; luồng vừa thức dậy có thể phải cạnh tranh lại với luồng mới đến. Hiện tượng này được gọi là barging.

Các khái niệm thường dùng để đánh giá công bằng:

- **Bounded waiting:** sau khi một tác vụ bắt đầu chờ, số lần tác vụ khác được đi trước nó bị giới hạn.
- **FIFO fairness:** các tác vụ được phục vụ theo thứ tự xếp hàng.
- **Aging:** mức ưu tiên của tác vụ tăng dần theo thời gian chờ để giảm nguy cơ bị bỏ đói.
- **Quota hoặc fair scheduling:** mỗi nhóm tác vụ được cấp một phần tài nguyên theo trọng số hoặc ngân sách đã định.

Công bằng tuyệt đối không phải lúc nào cũng là mục tiêu tối ưu. FIFO có thể giảm thông lượng nếu một yêu cầu đầu hàng đợi bị chặn lâu và giữ các yêu cầu nhanh phía sau. Ngược lại, chính sách ưu tiên thông lượng có thể khiến một số tác vụ chờ lâu. Hệ thống cần xác định rõ mức chờ tối đa, yêu cầu thời gian thực và mức công bằng cần thiết.

### 2.4. Cách giảm starvation

Một số biện pháp thường dùng:

1. **Dùng hàng đợi công bằng khi cần bảo đảm thứ tự.** Ticket lock hoặc queue lock như MCS có thể giúp các luồng xếp hàng theo thứ tự rõ ràng. Cần cân nhắc chi phí và đặc tính nền tảng.
2. **Áp dụng aging cho scheduler hoặc hàng đợi ưu tiên.** Tác vụ chờ lâu dần được tăng ưu tiên để cuối cùng có cơ hội chạy.
3. **Giới hạn thời gian giữ khóa.** Giữ critical section ngắn, tránh thực hiện I/O, chờ mạng hoặc thao tác có thời gian không xác định trong khi đang giữ khóa.
4. **Thiết kế chính sách reader-writer rõ ràng.** Có thể ưu tiên writer đang chờ hoặc dùng hàng đợi luân phiên để cả reader và writer đều có cơ hội.
5. **Phân chia ngân sách tài nguyên.** Dùng quota, admission control hoặc pool riêng cho những nhóm công việc cần mức dịch vụ khác nhau.
6. **Đo phân bố thời gian chờ.** Theo dõi cả median, p95, p99 và giá trị lớn nhất; chỉ nhìn thời gian chờ trung bình có thể che giấu một số tác vụ bị bỏ đói.

## 3. Livelock: hoạt động liên tục nhưng không tiến triển

### 3.1. Khái niệm

Livelock xảy ra khi các tác vụ vẫn chạy và phản ứng với nhau, nhưng hành động của chúng khiến công việc không thể hoàn tất. Khác với deadlock, các tác vụ không nhất thiết đứng yên trong trạng thái chờ. Chúng có thể liên tục nhả khóa, đổi trạng thái, thử lại hoặc nhường quyền.

Một ví dụ đời thường là hai người đi ngược chiều trong hành lang hẹp. Người thứ nhất bước sang trái để nhường đường, người thứ hai cũng bước sang trái. Cả hai cùng đổi hướng sang phải, rồi lại tiếp tục cản nhau. Họ đều đang hành động, nhưng không ai đi qua được.

Trong chương trình đồng thời, livelock thường xuất hiện khi các luồng cố gắng tránh deadlock bằng cách nhả tài nguyên và thử lại, nhưng cùng áp dụng một quy tắc phản ứng nên luôn va chạm lại.

### 3.2. Ví dụ: hai luồng liên tục nhường khóa

Giả sử hai luồng cần lấy hai khóa A và B. Để tránh deadlock do lấy khóa theo thứ tự khác nhau, mỗi luồng thử lấy cả hai khóa không chờ. Nếu không lấy được khóa thứ hai, luồng nhả khóa thứ nhất rồi thử lại ngay.

Nếu hai luồng chạy gần như đồng bộ, chúng có thể lặp lại chuỗi sau:

1. Luồng T1 lấy được khóa A; luồng T2 lấy được khóa B.
2. T1 không lấy được B nên nhả A.
3. T2 không lấy được A nên nhả B.
4. Cả hai lập tức thử lại cùng lúc.
5. T1 lại lấy A và T2 lại lấy B; chu kỳ lặp lại.

Không luồng nào bị khóa cứng, nhưng cũng không luồng nào hoàn thành công việc. CPU có thể tăng do vòng thử lại liên tục.

### 3.3. Phân biệt livelock với busy waiting

Busy waiting là cách một luồng liên tục kiểm tra điều kiện thay vì ngủ hoặc bị chặn. Busy waiting có thể lãng phí CPU, nhưng không tự động là livelock.

Ví dụ, spinlock có thể dùng busy waiting trong thời gian rất ngắn khi luồng giữ khóa dự kiến sắp giải phóng. Nếu luồng chờ cuối cùng lấy được khóa, hệ thống vẫn tiến triển. Nếu nhiều luồng liên tục đổi trạng thái và cản trở lẫn nhau khiến không tác vụ nào hoàn thành, đó mới là livelock.

Cần theo dõi tiến triển ở cấp công việc: số request hoàn thành, số giao dịch commit, số lần thử lại và trạng thái cuối cùng. CPU utilization cao không đủ để kết luận có livelock.

### 3.4. Biện pháp tránh livelock

- **Backoff:** sau mỗi lần thất bại, chờ một khoảng thời gian trước khi thử lại.
- **Jitter ngẫu nhiên:** thêm độ lệch ngẫu nhiên vào thời gian chờ để các luồng không đồng bộ hóa và va chạm lặp lại.
- **Exponential backoff có giới hạn:** tăng dần thời gian chờ sau mỗi lần thất bại, nhưng giới hạn mức chờ tối đa để không tạo độ trễ không kiểm soát.
- **Quy tắc phân xử ổn định:** chọn một luồng hoặc yêu cầu làm bên được ưu tiên trong tình huống xung đột, dựa trên ID, thứ tự hoặc token.
- **Đặt giới hạn retry và deadline:** khi không thể hoàn thành trong ngân sách thời gian, dừng thử lại và trả lỗi có thể xử lý.
- **Dùng reservation hoặc coordinator:** khi nhiều bên liên tục tranh chấp, một cơ chế điều phối có thể cấp quyền thực hiện theo lượt.
- **Giữ thao tác retry an toàn:** trong hệ phân tán, cần idempotency key hoặc cơ chế chống thực hiện trùng để retry không gây tác dụng phụ lặp lại.

Ví dụ giả mã cho retry có backoff và jitter:

    delay = initial_delay

    while before_deadline():
        if try_acquire_all_resources():
            perform_work()
            release_resources()
            return SUCCESS

        release_any_acquired_resources()
        sleep(random_between(delay * 0.5, delay * 1.5))
        delay = min(delay * 2, maximum_delay)

    return TIMEOUT

Đoạn mã chỉ minh họa chiến lược. Trong triển khai thực tế, cần dùng đồng hồ monotonic để tính deadline, bảo đảm mọi tài nguyên đã lấy được đều được giải phóng, và xử lý cancellation trong thời gian chờ. Không nên retry vô hạn vì điều đó có thể biến một xung đột tạm thời thành livelock kéo dài.

## 4. Priority inversion: đảo ngược ưu tiên

### 4.1. Khái niệm

Priority inversion xảy ra khi một tác vụ có mức ưu tiên cao phải chờ một tài nguyên đang được giữ bởi tác vụ có mức ưu tiên thấp hơn. Trong lúc tác vụ ưu tiên cao chờ, một tác vụ ưu tiên trung bình có thể chiếm CPU và ngăn tác vụ ưu tiên thấp chạy để giải phóng tài nguyên.

Tên gọi “đảo ngược ưu tiên” mô tả tình huống mà thứ tự ưu tiên không còn phản ánh thứ tự tiến triển thực tế. Tác vụ ưu tiên cao có thể bị trì hoãn bởi tác vụ có ưu tiên thấp hơn, thậm chí bởi nhiều tác vụ trung bình không liên quan trực tiếp đến tài nguyên nó cần.

Hiện tượng này đặc biệt quan trọng trong hệ thống thời gian thực. Một tác vụ điều khiển có deadline ngắn có thể bỏ lỡ deadline dù CPU vẫn có đủ năng lực xử lý tổng thể, chỉ vì nó chờ khóa do một tác vụ ít quan trọng hơn giữ.

### 4.2. Ví dụ kinh điển với ba tác vụ

Giả sử có ba tác vụ:

- **L:** ưu tiên thấp, đang giữ mutex M.
- **H:** ưu tiên cao, cần mutex M.
- **M:** ưu tiên trung bình, không cần mutex M nhưng có thể chạy trên CPU.

Trình tự:

1. L chạy trước và lấy mutex M.
2. H trở nên sẵn sàng, được lập lịch chạy và yêu cầu mutex M. Vì L đang giữ khóa, H bị chặn.
3. M trở nên sẵn sàng. Do ưu tiên cao hơn L, scheduler chọn M chạy.
4. M tiếp tục chiếm CPU. L không được chạy để hoàn thành critical section và nhả mutex.
5. H vẫn phải chờ dù có ưu tiên cao nhất.

Nếu M liên tục có việc, H có thể bị chặn rất lâu. Đây là priority inversion không giới hạn bởi thời gian critical section của L.

Sơ đồ quan hệ:

    H (ưu tiên cao)  ---- chờ mutex M ----+
                                          |
    L (ưu tiên thấp) ---- đang giữ M -----+---- L phải chạy để nhả khóa
                                          |
    M (ưu tiên trung bình) ---- chiếm CPU, trì hoãn L

Điểm quan trọng là H không cần mutex để chạy M. Tuy nhiên, M gián tiếp trì hoãn H bằng cách ngăn L giải phóng mutex.

### 4.3. Priority inversion khác deadlock như thế nào?

Trong ví dụ trên, không có chu trình chờ khóa giữa H, L và M. L vẫn có thể tiếp tục nếu được cấp CPU; M có thể hoàn thành và nhường CPU; sau đó L nhả khóa và H chạy tiếp. Vì vậy, đây không phải deadlock.

Priority inversion có thể chỉ kéo dài trong một khoảng ngắn, nhưng trong hệ thống thời gian thực, một lần trì hoãn vượt deadline cũng có thể là lỗi nghiêm trọng. Mức độ nguy hiểm phụ thuộc vào deadline, tần suất xảy ra và khả năng giới hạn thời gian chờ.

### 4.4. Các nguyên nhân thường gặp

- Tác vụ ưu tiên thấp giữ mutex lâu trong khi tác vụ ưu tiên cao cần cùng mutex.
- Tác vụ trung bình có workload liên tục, làm tác vụ giữ khóa không được chạy.
- Critical section chứa I/O, cấp phát bộ nhớ chậm hoặc chờ một sự kiện khác.
- Chuỗi khóa lồng nhau tạo ra phụ thuộc ưu tiên qua nhiều tác vụ.
- Một primitive đồng bộ không hỗ trợ priority inheritance hoặc ceiling protocol trong môi trường cần bảo đảm thời gian thực.
- Cấu hình scheduler và mức ưu tiên không phù hợp với thời gian giữ tài nguyên.

Không phải mọi lần tác vụ ưu tiên cao chờ mutex đều là priority inversion nghiêm trọng. Nếu tác vụ giữ khóa được chạy ngay và giải phóng khóa trong thời gian ngắn đã biết, độ trễ có thể nằm trong ngân sách thiết kế. Điều cần kiểm tra là liệu tác vụ trung bình hoặc chính sách scheduler có làm thời gian chờ tăng ngoài giới hạn dự kiến hay không.

## 5. Priority inheritance: chuyển giao ưu tiên

### 5.1. Nguyên tắc

Priority inheritance là giao thức giúp giảm priority inversion. Khi một tác vụ ưu tiên cao bị chặn vì mutex do tác vụ ưu tiên thấp giữ, hệ thống tạm thời nâng mức ưu tiên hiệu dụng của tác vụ đang giữ mutex lên ít nhất bằng mức ưu tiên của tác vụ đang chờ.

Khi tác vụ giữ mutex được nâng ưu tiên, scheduler có thể cho nó chạy trước các tác vụ trung bình. Nó hoàn tất critical section, nhả mutex và cho tác vụ ưu tiên cao tiếp tục. Sau khi không còn waiter cần mức ưu tiên được kế thừa, mức ưu tiên hiệu dụng của tác vụ giữ khóa được khôi phục theo quy tắc của giao thức.

Cần phân biệt:

- **Base priority:** mức ưu tiên gốc được cấu hình cho tác vụ.
- **Effective priority:** mức ưu tiên thực tế được scheduler dùng tại thời điểm đó, có thể cao hơn base priority do inheritance hoặc cơ chế khác.

Priority inheritance không làm tác vụ ưu tiên thấp trở thành tác vụ ưu tiên cao vĩnh viễn. Nó chỉ nâng ưu tiên tạm thời để giải phóng tài nguyên đang cản trở tác vụ có mức ưu tiên cao hơn.

### 5.2. Diễn tiến khi có priority inheritance

Vẫn dùng ba tác vụ L, M và H:

1. L lấy mutex M.
2. H yêu cầu mutex M và bị chặn.
3. Kernel nhận biết H đang chờ mutex do L giữ, nên nâng effective priority của L lên mức của H.
4. L có thể được scheduler chọn chạy trước M.
5. L hoàn tất critical section và nhả mutex.
6. H nhận mutex và tiếp tục công việc.
7. L được khôi phục mức ưu tiên theo trạng thái waiter còn lại và quy tắc của giao thức.

Cơ chế này loại bỏ phần trì hoãn do tác vụ trung bình chen vào trước tác vụ đang giữ mutex cần thiết cho H. H vẫn phải chờ phần critical section còn lại của L, nên thời gian giữ khóa vẫn cần được giới hạn.

### 5.3. Inheritance bắc cầu

Priority inversion có thể xảy ra qua nhiều mutex. Giả sử:

- H chờ mutex A do L1 giữ.
- L1 lại chờ mutex B do L2 giữ.

Nếu hệ thống hỗ trợ transitive priority inheritance, mức ưu tiên của H có thể được truyền qua L1 đến L2. L2 được nâng ưu tiên để giải phóng B; L1 tiếp tục và giải phóng A; sau đó H mới chạy.

Nếu giao thức chỉ nâng tác vụ giữ khóa trực tiếp mà không truyền qua chuỗi phụ thuộc, một tác vụ trung gian vẫn có thể bị trì hoãn và kéo dài thời gian chờ của H. Vì vậy, khi thiết kế hệ thống dùng khóa lồng nhau, cần kiểm tra giao thức và mức hỗ trợ inheritance của nền tảng.

### 5.4. Dùng priority inheritance với POSIX mutex

POSIX Threads định nghĩa giao thức mutex có thể yêu cầu priority inheritance thông qua thuộc tính mutex. Ví dụ C dưới đây minh họa cách cấu hình:

    pthread_mutexattr_t attr;
    pthread_mutex_t lock;

    pthread_mutexattr_init(&attr);
    pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT);
    pthread_mutex_init(&lock, &attr);
    pthread_mutexattr_destroy(&attr);

    /* Các luồng dùng lock để bảo vệ vùng dữ liệu dùng chung. */

Đây là ví dụ khái niệm. Mã sản xuất cần kiểm tra giá trị trả về của từng hàm, xử lý trường hợp nền tảng không hỗ trợ giao thức được yêu cầu và hủy mutex đúng vòng đời. Việc chọn chính sách scheduler, quyền thiết lập ưu tiên và cấu hình hệ thống cũng ảnh hưởng đến hành vi thời gian thực.

Không phải mọi mutex mặc định đều bật priority inheritance. Cần cấu hình rõ ràng và xác nhận hệ điều hành thực sự hỗ trợ giao thức trong môi trường triển khai.

## 6. Priority ceiling protocol

### 6.1. Khái niệm trần ưu tiên

Priority ceiling protocol là một nhóm giao thức dùng để kiểm soát truy cập tài nguyên trong hệ thống có ưu tiên. Mỗi tài nguyên được gán một **priority ceiling**, thường là mức ưu tiên cao nhất của bất kỳ tác vụ nào có thể sử dụng tài nguyên đó.

Ý tưởng là điều chỉnh ưu tiên hoặc quyền lấy khóa ngay khi một tác vụ lấy tài nguyên, nhằm ngăn tác vụ khác tạo ra chuỗi chặn khó dự đoán. Các biến thể phổ biến gồm:

- **Original Priority Ceiling Protocol (PCP):** dùng system ceiling để quyết định một tác vụ có được phép khóa tài nguyên tiếp theo hay không; việc cấp khóa phụ thuộc các tài nguyên đang bị khóa và mức ưu tiên của tác vụ yêu cầu.
- **Immediate Ceiling Priority Protocol (ICPP), còn gọi là ceiling emulation:** khi tác vụ lấy tài nguyên, effective priority của nó được nâng ngay lên ceiling của tài nguyên đó.

Chi tiết điều kiện chặn và cách nâng ưu tiên khác nhau giữa các biến thể. Khi phân tích hệ thống thời gian thực, cần dùng đúng định nghĩa giao thức mà kernel hoặc thư viện triển khai.

### 6.2. Vì sao dùng ceiling?

Ceiling protocol có thể mang lại các lợi ích:

- Giới hạn số lần một tác vụ ưu tiên cao bị chặn bởi critical section của tác vụ ưu tiên thấp.
- Ngăn một số dạng deadlock do khóa lồng nhau khi các điều kiện giao thức được tuân thủ.
- Giúp phân tích thời gian chặn trong bài toán lập lịch thời gian thực.
- Nâng ưu tiên của tác vụ giữ tài nguyên sớm hơn, tránh để tác vụ trung bình chen vào trong khoảng thời gian quan trọng.

Đổi lại, ceiling cần biết trước tập tác vụ có thể sử dụng tài nguyên và mức ưu tiên tương ứng. Nếu cấu hình ceiling sai hoặc một tác vụ truy cập tài nguyên ngoài mô hình, các bảo đảm phân tích có thể không còn đúng.

### 6.3. So sánh inheritance và ceiling

| Tiêu chí | Priority inheritance | Priority ceiling |
|---|---|---|
| Thời điểm nâng ưu tiên | Khi có tác vụ ưu tiên cao bị chặn bởi mutex | Theo quy tắc ceiling khi tác vụ lấy tài nguyên hoặc khi kiểm tra quyền khóa |
| Thông tin cần biết trước | Quan hệ waiter và owner tại thời điểm chạy | Mức ưu tiên cao nhất của các tác vụ có thể dùng từng tài nguyên |
| Mục tiêu | Giúp owner giải phóng mutex cho waiter ưu tiên cao | Kiểm soát chặn và hỗ trợ phân tích lập lịch có giới hạn |
| Khóa lồng nhau | Cần hỗ trợ inheritance bắc cầu để truyền qua chuỗi owner | Các biến thể PCP có quy tắc phối hợp tài nguyên lồng nhau |
| Chi phí thiết kế | Có thể áp dụng linh hoạt theo tranh chấp thực tế | Cần mô hình tài nguyên và cấu hình ceiling chính xác |

Không có giao thức nào tự sửa được critical section quá dài hoặc thiết kế khóa không hợp lý. Chúng giúp kiểm soát tác động của ưu tiên lên thời gian chờ; nhà phát triển vẫn cần giới hạn thời gian giữ tài nguyên và xác minh hành vi trên nền tảng thực tế.

## 7. Thiết kế đồng bộ để bảo đảm tiến triển

### 7.1. Chọn primitive theo yêu cầu công bằng

Mutex đơn giản phù hợp khi chỉ cần mutual exclusion và nền tảng cung cấp chính sách chờ đáp ứng yêu cầu. Khi cần FIFO hoặc bounded waiting, hãy chọn primitive có bảo đảm công bằng được tài liệu hóa hoặc xây dựng hàng đợi rõ ràng.

Ticket lock dùng bộ đếm phát số thứ tự và bộ đếm phục vụ. Mỗi luồng lấy một ticket rồi chờ đến lượt của mình. MCS lock cho mỗi luồng chờ trên một node riêng và được đánh thức theo hàng đợi. Các cơ chế này có thể giảm starvation và tranh chấp cache trong một số workload, nhưng có chi phí và hành vi khác nhau theo số lõi, NUMA và thời gian critical section.

Không nên tự xây dựng lock phức tạp nếu mutex của nền tảng đã đáp ứng yêu cầu. Hãy xác định trước cần FIFO, bounded waiting, low latency hay throughput để chọn đúng cơ chế.

### 7.2. Giữ critical section ngắn và có giới hạn

Một critical section dài làm tăng thời gian chờ của mọi luồng khác. Nếu đang giữ mutex, tránh:

- Gọi mạng hoặc đọc/ghi tệp có thời gian không xác định.
- Chờ condition variable hoặc semaphore khác theo cách tạo chuỗi phụ thuộc khó kiểm soát.
- Thực hiện cấp phát bộ nhớ có thể chặn lâu.
- Gọi callback của mã bên ngoài mà không biết callback có lấy thêm khóa hay không.
- Chạy vòng lặp xử lý lượng dữ liệu không giới hạn.

Có thể chụp trạng thái cần thiết dưới khóa, nhả khóa, thực hiện công việc chậm bên ngoài, rồi lấy khóa lại để cập nhật nếu cần. Khi làm vậy, phải kiểm tra phiên bản hoặc điều kiện để bảo đảm dữ liệu không thay đổi theo cách làm kết quả cũ mất hiệu lực.

### 7.3. Thiết kế retry có tiến triển

Một retry loop cần có điều kiện kết thúc và cách giảm tranh chấp. Hãy dùng deadline monotonic, giới hạn số lần retry, backoff và jitter khi phù hợp. Nếu thao tác có thể được thực hiện nhiều lần, cần bảo đảm tính idempotent hoặc có cơ chế nhận diện yêu cầu trùng.

Trong hệ phân tán, nhiều client cùng retry theo chu kỳ cố định có thể đồng bộ hóa và tạo livelock hoặc thundering herd. Backoff ngẫu nhiên và retry budget giúp giảm khả năng các client tiếp tục va chạm cùng thời điểm.

### 7.4. Phân tích thứ tự khóa và ưu tiên

Đặt quy tắc lấy khóa nhất quán giúp giảm deadlock. Tuy nhiên, thứ tự khóa nhất quán không tự loại bỏ priority inversion. Trong hệ thống có deadline, cần bổ sung phân tích mức ưu tiên, thời gian giữ khóa và giao thức PI/ceiling.

Một số nguyên tắc:

- Ghi lại tập khóa mà mỗi tác vụ có thể lấy.
- Xác định các cặp tác vụ có thể chờ cùng một tài nguyên.
- Đo thời gian critical section trong điều kiện tải cực đại.
- Tránh để tác vụ ưu tiên cao chờ khóa của tác vụ không có giới hạn thời gian chạy.
- Nếu dùng khóa lồng nhau, xác nhận giao thức inheritance có truyền ưu tiên qua toàn bộ chuỗi.
- Đặt ceiling đúng theo tập tác vụ được phép sử dụng tài nguyên khi dùng PCP/ICPP.

## 8. Chẩn đoán trong hệ thống đang chạy

### 8.1. Dữ liệu nên thu thập

Chỉ số CPU tổng thể không đủ để nhận biết starvation, livelock hoặc priority inversion. Cần đo ở cấp tác vụ, hàng đợi và tài nguyên:

- Thời gian chờ lấy từng mutex, semaphore hoặc slot trong pool.
- Phân bố thời gian chờ: p50, p95, p99, maximum và số lần vượt ngưỡng.
- Số lần thử khóa thất bại, retry, yield và backoff.
- Số tác vụ được nhận, đang chờ, hoàn thành, hủy và timeout.
- Độ sâu hàng đợi, thời gian ở đầu hàng đợi và số lần một yêu cầu bị vượt qua.
- Base priority, effective priority, trạng thái chạy/chờ và TID của owner/waiter.
- Thời gian giữ khóa và chuỗi khóa đang được giữ.
- Deadline miss, thời gian phản hồi và thông lượng theo từng lớp ưu tiên.

Log nên ghi timestamp từ đồng hồ monotonic, ID tác vụ, ID tài nguyên, trạng thái và nguyên nhân chờ. Không nên ghi quá nhiều log đồng bộ ngay trong critical section vì chính hoạt động quan sát có thể làm thay đổi timing.

### 8.2. Dấu hiệu phân biệt

| Quan sát | Khả năng cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| Một luồng chờ khóa rất lâu, các luồng khác vẫn hoàn thành | Starvation hoặc chính sách fairness | Thứ tự cấp khóa, số lần bị vượt qua, thời gian chờ tối đa |
| CPU cao, retry tăng, số giao dịch hoàn thành đứng yên | Livelock | Trạng thái retry, cặp tác vụ va chạm, số lần commit |
| Tác vụ ưu tiên cao chờ mutex do tác vụ thấp giữ; tác vụ trung bình chạy | Priority inversion | Owner, waiter, effective priority và thời gian giữ khóa |
| Một nhóm yêu cầu luôn đứng cuối hàng đợi | Starvation do admission hoặc queue policy | Chính sách ưu tiên, quota, tuổi yêu cầu và lịch sử dispatch |
| Thời gian chờ tăng mạnh khi tải tăng | Tranh chấp hoặc quá tải | Queue depth, utilization, lock hold time và arrival rate |

### 8.3. Quy trình điều tra

1. **Xác định tác vụ không tiến triển.** Dùng request ID, TID hoặc ID giao dịch để theo dõi một công việc cụ thể từ lúc bắt đầu đến lúc hoàn thành.
2. **Xác định tài nguyên hoặc bước đang chờ.** Phân biệt chờ CPU, mutex, I/O, worker pool, kết nối hay phản hồi từ dịch vụ khác.
3. **Tìm chủ sở hữu tài nguyên.** Nếu chờ mutex, xác định luồng đang giữ khóa và các khóa khác mà luồng đó đang chờ.
4. **So sánh ưu tiên và thời gian chạy.** Kiểm tra base priority, effective priority, trạng thái runnable và tác vụ nào đang chiếm CPU.
5. **Kiểm tra tiến triển thực tế.** Theo dõi số công việc hoàn thành và trạng thái commit, không chỉ số lần luồng thức dậy hoặc số lần retry.
6. **Tạo workload tái hiện.** Dùng tải reader/writer, tác vụ ưu tiên cao/thấp và luồng nền để tái hiện thứ tự sự kiện.
7. **Thay đổi một chính sách.** Thử fairness, backoff, priority inheritance hoặc ceiling trong môi trường kiểm thử; đo lại thời gian chờ và deadline.
8. **Kiểm tra tác động phụ.** Đánh giá throughput, CPU, độ trễ của các lớp tác vụ khác và khả năng xuất hiện starvation ở nhóm khác.

### 8.4. Kiểm thử có chủ đích

Để kiểm tra starvation, tạo một luồng chờ lâu trong khi các luồng khác liên tục yêu cầu cùng tài nguyên. Ghi số lần các luồng khác được phục vụ trước và thời gian chờ lớn nhất.

Để kiểm tra livelock, tạo hai tác vụ cùng tranh chấp hai tài nguyên và dùng cùng một chiến lược retry. Đếm số lần thử lại so với số giao dịch hoàn thành. Một hệ thống có hàng triệu lần retry nhưng rất ít commit là dấu hiệu cần điều tra.

Để kiểm tra priority inversion, tạo tác vụ L giữ mutex trong một critical section có thời gian xác định; sau đó cho H yêu cầu mutex và M chạy liên tục. So sánh thời gian H bị chặn khi tắt và bật priority inheritance trên nền tảng hỗ trợ. Thí nghiệm cần dùng scheduler và mức ưu tiên được cấu hình rõ ràng; kết quả trên máy phát triển không thay thế phân tích deadline trên hệ thống đích.

## 9. Tình huống ứng dụng

### 9.1. Luồng điều khiển thời gian thực chờ luồng ghi log

Một thiết bị có luồng điều khiển ưu tiên cao cần đọc trạng thái dùng chung. Luồng ghi log ưu tiên thấp lấy mutex để cập nhật bộ đệm. Khi luồng điều khiển cần cùng mutex, nó bị chặn. Nếu các luồng xử lý giao diện hoặc truyền thông ưu tiên trung bình liên tục chạy, luồng ghi log có thể không được chạy để nhả khóa.

Đây là priority inversion. Có thể dùng mutex hỗ trợ priority inheritance hoặc ceiling, đồng thời tách thao tác ghi log chậm khỏi critical section. Một thiết kế tốt hơn có thể sao chép dữ liệu cần ghi vào hàng đợi không chặn hoặc buffer riêng trong khoảng khóa ngắn, rồi để luồng ghi log xử lý sau.

### 9.2. Máy chủ có writer bị chờ vô hạn

Một máy chủ đọc cấu hình thường xuyên và chỉ cập nhật cấu hình khi có writer. Nếu read-write lock ưu tiên reader, lượng reader liên tục có thể khiến writer không bao giờ lấy được khóa.

Giải pháp có thể là dùng chính sách ưu tiên writer đang chờ, hàng đợi luân phiên hoặc cập nhật cấu hình bằng immutable snapshot rồi hoán đổi con trỏ nguyên tử. Lựa chọn phụ thuộc vào tần suất cập nhật, yêu cầu nhất quán và độ trễ đọc.

### 9.3. Nhiều client retry cùng lúc

Một dịch vụ phụ trợ tạm thời quá tải. Nhiều client gửi request, nhận lỗi và retry sau đúng một khoảng thời gian cố định. Các client lại đến cùng lúc, gây tải đột biến, tiếp tục thất bại rồi cùng retry thêm lần nữa.

Đây có thể tạo vòng lặp không tiến triển ở cấp hệ thống. Backoff có jitter, retry budget, circuit breaker và giới hạn concurrency giúp phân tán thời điểm retry và giảm tải. Cần bảo đảm request có idempotency key nếu retry có thể lặp lại thao tác ghi.

## 10. Câu hỏi tự kiểm tra

1. Vì sao mutual exclusion không tự bảo đảm bounded waiting?
2. Một writer có thể bị starvation trong reader-writer lock ưu tiên reader như thế nào?
3. Livelock khác deadlock và busy waiting ở điểm nào?
4. Vì sao hai luồng cùng nhả khóa rồi retry ngay có thể liên tục va chạm?
5. Trong ví dụ priority inversion, vì sao tác vụ ưu tiên trung bình có thể trì hoãn tác vụ ưu tiên cao?
6. Priority inheritance thay đổi base priority hay effective priority?
7. Vì sao inheritance bắc cầu quan trọng khi dùng khóa lồng nhau?
8. Priority ceiling khác priority inheritance ở thời điểm và cách nâng ưu tiên như thế nào?
9. Vì sao chỉ đo CPU utilization không đủ để phát hiện starvation?
10. Cần theo dõi chỉ số nào để xác nhận retry có tạo ra tiến triển hữu ích?

Người học nắm vững các hiện tượng này có thể đánh giá một cơ chế đồng bộ không chỉ qua việc nó bảo vệ dữ liệu đúng hay sai, mà còn qua khả năng bảo đảm các tác vụ được phục vụ, hoàn thành công việc và đáp ứng giới hạn thời gian trong điều kiện tranh chấp thực tế.

