# Nhận biết tiến trình zombie, orphan và trạng thái chờ I/O

Một dòng tiến trình có vẻ “không làm gì” có thể mang nhiều ý nghĩa: đã kết thúc nhưng chưa được thu hồi, vẫn sống sau khi cha thoát, hoặc đang chờ một điều kiện trong kernel. Nếu nhầm các trường hợp này, bạn có thể tìm cách gửi tín hiệu tới một tiến trình đã chết, hoặc xử lý nhầm lỗi lưu trữ thành lỗi quản lý tiến trình.

Bài học thuộc phần **Tiến trình**, sử dụng Ubuntu làm môi trường minh họa. Trọng tâm là đọc trạng thái, quan hệ cha–con và bằng chứng theo thời gian. Các thao tác chẩn đoán chủ yếu chỉ đọc. Phần lab tạo số lượng nhỏ tiến trình thử có thời hạn và có cơ chế thu hồi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt zombie, orphan và tiến trình đang chờ I/O.
- Đọc PID, PPID, STAT, thời gian tồn tại và wait channel.
- Giải thích vai trò của exit, wait và việc chuyển cha.
- Nhận biết giới hạn của một ảnh chụp ps.
- Đối chiếu dữ liệu tiến trình với chỉ số I/O và nhật ký.
- Chọn bước xử lý tiếp theo theo nguyên nhân thay vì chỉ dựa vào tên trạng thái.
- Hoàn thành lab ngắn hạn mà không tạo lỗi đĩa, mạng hoặc tác động dịch vụ thật.

## 1. Ba khái niệm không cùng một loại

| Khái niệm | Điều nó mô tả | Dấu hiệu thường dùng |
|---|---|---|
| Zombie | Tác vụ đã kết thúc nhưng thông tin kết thúc còn chờ được thu hồi | Z trong trạng thái, có thể thấy defunct |
| Orphan | Quan hệ cha–con thay đổi do cha trực tiếp kết thúc | Bằng chứng cha thoát và PPID được chuyển |
| Chờ I/O hoặc điều kiện kernel | Tác vụ còn sống, đang chờ sự kiện/tài nguyên | D hoặc S tùy cơ chế chờ, cùng dữ kiện bổ sung |

Orphan không phải một ký tự trạng thái chuẩn riêng như Z. Một tiến trình được chuyển cha có thể đang R, S, D hoặc ở một trạng thái khác.

Chờ I/O cũng không đồng nghĩa mọi tác vụ đều mang D. Một chương trình đợi dữ liệu qua cơ chế có thể ngắt thường xuất hiện là S.

### 1.1. Các trạng thái cơ bản cần đọc

| Chữ đầu trạng thái | Ý nghĩa khái quát |
|---|---|
| R | Đang chạy hoặc sẵn sàng được chạy |
| S | Ngủ chờ có thể ngắt theo cơ chế liên quan |
| D | Chờ không thể ngắt theo mô tả trạng thái, thường liên quan đường I/O/kernel |
| Z | Zombie |
| T | Bị stopped |
| t | Bị dừng để theo dõi/debug trong ngữ cảnh tương ứng |
| I | Tác vụ kernel ở trạng thái idle trên các kernel có hỗ trợ |

Các mã trạng thái được mô tả trong [proc_pid_stat(5)](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html).

STAT của ps có thể có thêm ký tự như s, l hoặc +. Khi lọc zombie hoặc D, phải xét chữ trạng thái đầu tiên, không yêu cầu toàn bộ chuỗi chỉ có đúng một ký tự.

### 1.2. Một ảnh chụp chưa mô tả cả quá trình

Tiến trình có thể đổi trạng thái ngay sau khi ps đọc. Một dòng S không chứng minh chương trình luôn ngủ; một dòng D không chứng minh nó đã mắc kẹt nhiều giờ.

Để đánh giá sự kéo dài hoặc tích tụ, cần nhiều mốc quan sát, thời điểm thu thập và dữ liệu tiến triển của công việc. Ngay cả nhiều ảnh chụp rời rạc cũng không quan sát mọi thời điểm ở giữa.

## 2. Zombie: con đã kết thúc, cha chưa thu trạng thái

### 2.1. Vòng đời đơn giản

Một mô hình thông thường:

~~~text
Cha tạo con
    ↓
Con thực hiện công việc
    ↓
Con kết thúc
    ↓
Kernel giữ thông tin kết thúc để cha nhận
    ↓
Cha gọi wait/waitpid phù hợp
    ↓
Thông tin chờ của con được thu hồi
~~~

Khoảng giữa lúc con kết thúc và lúc được thu hồi là nơi bạn có thể quan sát zombie. Các biến thể cấu hình tín hiệu và cách tạo tiến trình có thể ảnh hưởng việc giữ trạng thái này; mô hình lab dùng cơ chế thông thường.

Các hàm wait và vai trò thu hồi con đã kết thúc được mô tả trong [wait(2)](https://man7.org/linux/man-pages/man2/wait.2.html).

### 2.2. Zombie còn gì?

Tác vụ zombie không tiếp tục thực hiện mã công việc của nó. Hệ thống vẫn giữ một phần thông tin như định danh và trạng thái kết thúc để chủ thể có trách nhiệm nhận.

Không nên mô tả zombie như một chương trình đang dùng toàn bộ bộ nhớ và CPU như trước khi thoát. Tuy nhiên, số lượng lớn thông tin tác vụ chưa thu hồi vẫn có thể gây áp lực lên tài nguyên quản lý tiến trình hoặc giới hạn tạo tiến trình.

Cần phân biệt một mục zombie đang xét với các tiến trình khác của cùng ứng dụng. Ứng dụng hoặc tiến trình cha vẫn có thể dùng CPU, dù mục Z không còn thực thi công việc của nó.

### 2.3. Vì sao kill không phải cách thu hồi zombie?

Zombie đã kết thúc. Gửi thêm một tín hiệu kết thúc không thay thế việc nhận trạng thái qua wait.

Điều cần tìm là:

- Cha hiện tại là ai?
- Nó có thực hiện cơ chế thu hồi con đúng không?
- Zombie chỉ tồn tại thoáng qua hay tích tụ?
- Có lỗi vòng đời, xử lý SIGCHLD hoặc quản lý tiến trình con không?
- Nếu đã chuyển cha, chủ thể nhận nuôi có đang thu hồi đúng không?

Không dừng tiến trình cha của một dịch vụ thật chỉ để thử làm dòng Z biến mất. Việc đó có thể làm gián đoạn công việc và thay đổi quan hệ nhiều tiến trình con khác.

### 2.4. Một zombie thoáng qua chưa đủ kết luận lỗi nghiêm trọng

Cha có thể chưa được lên lịch để nhận trạng thái ngay ở thời điểm chụp. Điều đáng phân tích hơn là cùng các mục Z tồn tại qua nhiều lần đọc, hoặc số lượng tăng đều dưới cùng một cha.

Một báo cáo tốt ghi số lượng, PID/PPID, mốc thời gian và xu hướng. Nó không chỉ ghi “thấy defunct nên máy bị treo”.

Z cũng không cho biết mã kết thúc là thành công hay thất bại. Cần trạng thái mà cha thu được hoặc nhật ký của công việc để trả lời câu hỏi đó.

## 3. Orphan: cha trực tiếp đã kết thúc

### 3.1. Chuyển cha không tự làm con kết thúc

Nếu cha trực tiếp thoát trong khi con còn tồn tại, hệ thống có cơ chế chuyển cha. Con có thể tiếp tục công việc dưới cha mới.

Trên Linux, một ancestor còn sống đã đăng ký làm child subreaper có thể nhận các hậu duệ orphan. Nếu không có chủ thể phù hợp theo cơ chế đó, vai trò init của PID namespace liên quan cần được xét. Xem [PR_SET_CHILD_SUBREAPER](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html).

Vì vậy, không kết luận mọi orphan luôn có PPID bằng 1.

### 3.2. PPID 1 không tự chứng minh lỗi

Một dịch vụ hoặc một chương trình được quản lý hợp lệ có thể có PPID 1 trong góc nhìn hiện tại. Chỉ nhìn dòng đó không đủ để biết lịch sử tạo và chuyển cha.

Ngược lại, con được nhận bởi một subreaper có thể mang PPID khác 1 nhưng vẫn đã trải qua việc cha trực tiếp kết thúc.

Cách nhận biết có căn cứ là quan sát hoặc có log cho thấy:

1. Quan hệ cha–con ban đầu.
2. Sự kiện cha trực tiếp kết thúc.
3. PPID mới và chủ thể nhận.
4. Trạng thái/công việc của con sau đó.

### 3.3. PID namespace thay đổi góc nhìn

Trong container, PID 1 có thể là một chương trình khác systemd. Cùng một tiến trình có thể có các PID khác nhau khi nhìn từ các lớp namespace.

Một số trường hợp cha nằm ngoài namespace còn làm góc nhìn PPID khác dự đoán. Cơ chế này được mô tả trong [pid_namespaces(7)](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html).

Khi báo cáo, cần ghi bạn đang ở host, container hay môi trường nào. Không ghép một PID ở trong container với một PID ở host chỉ vì cùng con số.

### 3.4. Orphan và zombie có thể liên quan nhưng không đồng nghĩa

| Tình huống | Kết luận |
|---|---|
| Con sống, cha thoát, con được nhận | Có chuyển cha; con chưa phải zombie vì sự kiện đó |
| Con thoát, cha chưa wait | Có thể quan sát zombie |
| Zombie được chuyển cho chủ thể mới | Chủ thể mới cần xử lý trạng thái kết thúc theo cơ chế phù hợp |
| Chương trình có PPID 1 và đang S | Chưa đủ dữ kiện nói có lỗi hoặc biết lịch sử orphan |

Một PID namespace có chương trình init không xử lý việc thu hồi phù hợp có thể tích tụ zombie. Đừng giả định chỉ cần PPID thành 1 là mọi mục sẽ tự biến mất ngay.

## 4. Trạng thái chờ I/O: tiến trình còn sống

### 4.1. D là một gợi ý về cơ chế chờ

D thường gặp khi tác vụ chờ một đường xử lý không thể ngắt thông thường trong kernel, hay liên quan I/O. Nguyên nhân cụ thể có thể ở thiết bị, hệ thống tệp, truy cập mạng lưu trữ hoặc tài nguyên/đồng bộ khác.

Từ một dòng D, chưa thể kết luận:

- Ổ đĩa vật lý chắc chắn hỏng.
- Tác vụ đã ở D suốt thời gian tồn tại.
- Thêm CPU sẽ giải quyết vấn đề.
- Mọi lần D đều kéo dài hoặc là lỗi.

Một khoảng chờ ngắn có thể là một phần hoạt động bình thường. Cần đối chiếu thời gian, tiến độ ứng dụng và nguồn đang chờ.

### 4.2. S cũng có thể là chờ I/O

Ứng dụng đợi socket, poll, sự kiện hoặc một cơ chế có thể ngắt có thể ở S. Một lệnh sleep cũng thường ở S nhưng không phải đang chờ đĩa.

Vì vậy, không phân loại “có I/O hay không” chỉ bằng một chữ. Trạng thái cho biết loại chờ ở góc nhìn đang đọc, còn nguồn và mục đích chờ cần thêm dữ kiện.

### 4.3. Tín hiệu không thay thế việc giải quyết nguồn chờ

Với nhiều trường hợp chờ không thể ngắt, tín hiệu kết thúc không làm tiến trình biến mất ngay; việc xử lý có thể phải đợi điều kiện kernel cho phép.

Kernel còn có những biến thể chờ có thể phản ứng với tín hiệu kết thúc, chẳng hạn cơ chế killable wait. Vì vậy, nhãn D không mô tả đầy đủ mọi chi tiết xử lý tín hiệu. Tham khảo [tài liệu kernel về các cơ chế chờ](https://www.kernel.org/doc/html/next/driver-api/basics.html).

Không dùng gửi tín hiệu liên tục như một phép chẩn đoán. Nếu nguồn lưu trữ đang có vấn đề, tạo thêm nhiều tác vụ truy cập cùng nguồn còn có thể làm tăng số tiến trình chờ.

### 4.4. D, load average và iowait là các góc nhìn khác nhau

Load average trên Linux liên quan tới tác vụ runnable và chờ không thể ngắt theo cơ chế tính của hệ thống. Nó không chỉ là phần trăm CPU. Xem [proc_loadavg(5)](https://man7.org/linux/man-pages/man5/proc_loadavg.5.html).

Iowait là chỉ số thống kê hệ thống/CPU, không phải nhãn cho từng PID. Cách tính có các giới hạn, đặc biệt trên hệ thống nhiều CPU; [proc_stat(5)](https://man7.org/linux/man-pages/man5/proc_stat.5.html) giải thích những giới hạn đó.

Do đó, có nhiều D và load cao trong khi CPU không bận tương ứng là điều cần phân tích, không phải bằng chứng máy “thiếu CPU”. Cũng không quy toàn bộ iowait cho một PID chỉ vì PID đó đang mang D.

## 5. Quan sát bằng ps và /proc

### 5.1. Chụp thông tin có chủ đích

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
ps -eo pid,ppid,stat,etimes,wchan:24,comm --sort=ppid,pid
~~~

Các cột:

| Cột | Điều cần đọc |
|---|---|
| PID | Tiến trình ở góc nhìn hiện tại |
| PPID | Cha hiện tại, không phải lịch sử mọi cha |
| STAT | Trạng thái cùng các ký hiệu bổ sung |
| ETIMES | Số giây từ khi tiến trình bắt đầu |
| WCHAN | Gợi ý vị trí chờ trong kernel nếu hiển thị được |
| COMMAND/comm | Tên lệnh ngắn |

ps là công cụ ảnh chụp; tùy chọn hiển thị trạng thái, wait channel và luồng được mô tả trong [ps(1)](https://man7.org/linux/man-pages/man1/ps.1.html).

ETIMES bằng 86400 nghĩa là tiến trình tồn tại khoảng một ngày. Nó không có nghĩa tiến trình ở D hoặc Z liên tục một ngày.

Tên wait channel phụ thuộc kernel và khả năng đọc. Giá trị trống, dấu gạch hoặc 0 không đủ để kết luận có lỗi hay không.

### 5.2. Lọc theo trường trạng thái

Lọc zombie:

~~~bash
ps -eo stat=,pid=,ppid=,comm= | awk '$1 ~ /^Z/ { print }'
~~~

Lọc D:

~~~bash
ps -eo stat=,pid=,ppid=,wchan:24,comm= | awk '$1 ~ /^D/ { print }'
~~~

Dấu = ở phần định dạng loại tiêu đề của trường tương ứng. Điều kiện chỉ xét trường trạng thái đầu tiên, tránh nhầm chữ Z hoặc D xuất hiện trong tên lệnh.

Đây vẫn là một lần đọc. Không có dòng Z trong ảnh chụp này không chứng minh hệ thống chưa từng có zombie.

### 5.3. Xem riêng tiến trình và cha

Đặt target_pid bằng PID thật vừa quan sát, rồi dùng:

~~~bash
ps -p "$target_pid" -o pid,ppid,stat,etimes,wchan:24,comm
TZ=UTC ps -p "$target_pid" -o pid,ppid,lstart,stat,comm
~~~

Đọc PPID từ kết quả thật rồi đặt parent_pid tương ứng:

~~~bash
ps -p "$parent_pid" -o pid,ppid,stat,etimes,wchan:24,comm
~~~

Các biến phải là số PID được xác nhận trong môi trường hiện tại. Nếu tiến trình đã biến mất giữa hai lệnh, ghi nhận cuộc đua thời điểm thay vì tự thay bằng một PID khác.

PID có thể được sử dụng lại sau khi tác vụ cũ kết thúc. Khi đối chiếu qua thời gian, giữ cả ngữ cảnh lệnh, thời điểm bắt đầu và quan hệ liên quan; không gửi tín hiệu tới một số cũ chỉ vì nó từng thuộc tác vụ cần xử lý.

### 5.4. Đọc các trường dễ phân tích trong /proc

~~~bash
awk '/^(Name|State|Pid|PPid|Threads|Uid|NSpid):/ { print }' \
  "/proc/$target_pid/status"
~~~

Các trường State, PPid, Threads và thông tin namespace được mô tả trong [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html).

Có thể đọc thêm wait channel nếu được phép:

~~~bash
cat "/proc/$target_pid/wchan"
~~~

Không bỏ qua lỗi quyền đọc hoặc lỗi do tiến trình đã thoát. Chúng giới hạn những gì bạn đã quan sát.

Không tự tách /proc/PID/stat bằng một số thứ tự cột tính theo khoảng trắng mà bỏ qua cấu trúc trường tên lệnh trong ngoặc. Dùng ps hoặc status khi phù hợp giúp tránh lỗi phân tích đơn giản đó.

### 5.5. Ứng dụng nhiều luồng cần nhìn đúng mức

~~~bash
ps -L -p "$target_pid" -o pid,tid,ppid,stat,wchan:24,comm
~~~

Một tiến trình nhiều luồng có thể có các luồng chờ khác nhau. Một ảnh chụp mức tiến trình hoặc luồng chính không mô tả đầy đủ mọi luồng làm việc.

Không trộn số lượng dòng khi bật -L với số lượng tiến trình trong một thống kê khác. Ghi rõ đang đếm tiến trình hay luồng.

## 6. Đối chiếu theo thời gian và nguồn chờ

### 6.1. Lấy vài mẫu thay vì kết luận từ một dòng

Ví dụ quan sát một PID đã xác nhận:

~~~bash
for sample in 1 2 3; do
    date -u '+%Y-%m-%d %H:%M:%S UTC'
    ps -p "$target_pid" -o pid,ppid,stat,etimes,wchan:24,comm
    sleep 2
done
~~~

Ba mẫu đều D cho biết bạn đã quan sát D tại ba mốc. Nó hỗ trợ điều tra một khoảng chờ kéo dài, nhưng chưa chứng minh tiến trình không đổi trạng thái ở mọi thời điểm xen giữa.

Nếu cần đánh giá zombie tích tụ, ghi các PID Z cùng PPID qua nhiều lần. Đừng chỉ so sánh hai tổng số mà bỏ qua khả năng một nhóm đã được thu hồi và nhóm mới xuất hiện.

### 6.2. Đối chiếu thống kê hệ thống

Khi vmstat có sẵn:

~~~bash
vmstat 1 5
~~~

b liên quan tới tác vụ bị chặn chờ I/O; các trường CPU/I/O cung cấp thêm ngữ cảnh. Báo cáo đầu có những số trung bình từ khi khởi động, còn báo cáo sau theo khoảng lấy mẫu; dữ liệu tiến trình và bộ nhớ có tính tức thời theo mô tả công cụ. Xem [vmstat(8)](https://man7.org/linux/man-pages/man8/vmstat.8.html).

Nếu iostat đã có:

~~~bash
iostat -x -y 1 3
~~~

-x lấy dữ liệu mở rộng; -y bỏ báo cáo đầu tính từ lúc khởi động. Xem [iostat(1)](https://man7.org/linux/man-pages/man1/iostat.1.html).

Các số thiết bị cần được ghép với hệ thống tệp hoặc nguồn mà ứng dụng thật đang dùng. Một tác vụ chờ nguồn mạng không thể luôn được giải thích đầy đủ bằng thống kê một đĩa cục bộ.

Không suy một ngưỡng phần trăm duy nhất là kết luận bão hòa cho mọi loại thiết bị, đĩa ảo hoặc hệ thống lưu trữ song song.

### 6.3. Đối chiếu nhật ký cùng khoảng thời gian

Khi được phép đọc journal kernel, một truy vấn ngắn có thể là:

~~~bash
journalctl -k --since '-10min' --utc -o short-iso --no-pager
~~~

Mẫu này quan sát log kernel ở boot hiện tại trong phạm vi công cụ chọn. Nếu không đủ quyền, ghi giới hạn hoặc sử dụng quyền quản trị đã được cho phép; không coi một kết quả thiếu quyền là toàn bộ nhật ký.

Tìm các sự kiện phù hợp với thời gian và nguồn đang chờ, chẳng hạn lỗi thiết bị, timeout hoặc vấn đề hệ thống tệp. Một thông điệp cũ không tự giải thích một PID hiện tại chỉ vì cùng xuất hiện từ “I/O”.

### 6.4. Không tạo thêm lỗi để kiểm chứng giả thuyết

Bài không yêu cầu:

- Rút thiết bị hoặc ngắt mạng lưu trữ.
- Làm treo NFS, đóng băng hệ thống tệp hoặc tạo lỗi đĩa.
- Chạy nhiều tác vụ ghi lớn để cố tạo D.
- Unmount cưỡng bức, khởi động lại hoặc kết thúc dịch vụ để xem trạng thái có hết không.

Nếu cần thao tác phục hồi nguồn chờ, đó là bước vận hành riêng sau khi xác định tài nguyên, tác động và phương án phù hợp. Trong phạm vi bài học, dùng dữ kiện có sẵn và tình huống mô phỏng.

## 7. Chọn bước xử lý theo điều đã biết

| Quan sát | Bước tiếp theo có căn cứ |
|---|---|
| Một Z xuất hiện rồi mất nhanh | Ghi nhận vòng đời; chưa kết luận tích tụ |
| Nhiều Z tồn tại/tăng dưới một cha | Kiểm tra cách cha tạo và thu hồi con, log và vòng đời dịch vụ |
| Con chuyển PPID sau khi cha thoát | Xác nhận chủ thể nhận và công việc con; không mặc định phải dừng |
| PID có PPID 1 nhưng chưa biết lịch sử | Kiểm tra mô hình quản lý và namespace |
| D lặp lại, công việc không tiến triển | Đối chiếu nguồn chờ, chỉ số I/O và lỗi kernel/thiết bị |
| S trong một lần đọc | Tìm loại chờ và tiến độ nếu có dấu hiệu bất thường |
| Không đọc được wchan/stack | Ghi giới hạn; không đoán từ một trường không có dữ liệu |
| ETIMES lớn | Đó là tuổi tiến trình; cần dữ kiện khác để biết thời gian ở một trạng thái |

Với zombie, việc sửa có thể nằm ở quản lý con của ứng dụng. Với D, việc sửa có thể nằm ở nguồn I/O hoặc kernel. Với orphan, thay đổi quan hệ có thể là hành vi quản lý hợp lệ.

Không dùng một lệnh kết thúc chung cho cả ba loại.

## 8. Lab: quan sát zombie có thu hồi

### 8.1. Điều kiện

Lab dùng Python 3 đã có sẵn để gọi fork và waitpid của Linux. Mã chỉ tạo một tiến trình con, cố ý trì hoãn nhận trạng thái khoảng 30 giây rồi thu hồi. Bạn không cần viết một ứng dụng thật bằng Python để học khái niệm này.

Nếu môi trường không có python3, không cho fork hoặc không phù hợp để tạo tiến trình thử, làm phần quan sát chỉ đọc và bài tập tình huống. Không cài thêm hoặc thay đổi giới hạn hệ thống chỉ để ép lab chạy.

Không gửi tín hiệu vào cha thử, không Ctrl+Z hoặc đóng shell giữa chừng. Để script chạy hết giúp thu hồi theo thiết kế.

### 8.2. Tạo thư mục và mã thử

~~~bash
command -v python3 ps awk mktemp

if lab_dir=$(mktemp -d /tmp/process-state-lab.XXXXXX); then
    printf 'Thu muc lab: %s\n' "$lab_dir"
else
    printf 'Khong tao duoc thu muc; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi đường dẫn được tạo thành công. Viết mã vào đúng thư mục mới:

~~~bash
cat > "$lab_dir/zombie-demo.py" <<'EOF'
import os
import signal
import time

signal.signal(signal.SIGCHLD, signal.SIG_DFL)
child = os.fork()

if child == 0:
    os._exit(0)

print("PARENT=" + str(os.getpid()), flush=True)
print("CHILD=" + str(child), flush=True)

try:
    time.sleep(30)
finally:
    waited, status = os.waitpid(child, 0)
    print("REAPED=" + str(waited), flush=True)
    if os.WIFEXITED(status):
        print("EXIT_CODE=" + str(os.WEXITSTATUS(status)), flush=True)
EOF
~~~

Con kết thúc ngay. Cha giữ cơ chế nhận trạng thái thông thường và đợi một khoảng có hạn trước khi gọi waitpid. Phần finally phục vụ thu hồi trong các trường hợp thoát theo luồng xử lý của Python; nó không bảo vệ trước mọi cách chấm dứt cưỡng bức.

### 8.3. Chạy và đọc đúng PID của bài

~~~bash
python3 "$lab_dir/zombie-demo.py" > "$lab_dir/zombie.log" 2>&1 &
demo_parent=$!

cat -- "$lab_dir/zombie.log"
~~~

Nếu hai dòng PARENT và CHILD chưa xuất hiện, đợi một chút rồi đọc lại. Không điền một PID đoán vào bước tiếp theo.

Khi CHILD đã có, lấy số bằng trường đã biết:

~~~bash
demo_child=$(awk -F= '$1 == "CHILD" { print $2; exit }' "$lab_dir/zombie.log")

ps -p "$demo_parent,$demo_child" \
  -o pid,ppid,stat,etimes,wchan:24,comm
~~~

Dự kiến trong khoảng trì hoãn:

- Cha còn sống, thường đang ngủ chờ.
- Con có trạng thái Z và PPID là cha thử.
- ETIMES của con tăng theo tuổi mục tiến trình, không phải thời gian CPU đang chạy.

Nếu thao tác sau hơn 30 giây, con có thể đã được thu hồi. Đó là khác biệt về thời điểm quan sát; đọc log để xác nhận. Không cần tạo hàng loạt con để tăng cơ hội thấy Z.

### 8.4. Đợi cha thu hồi và ghi nhận

~~~bash
if wait "$demo_parent"; then
    zombie_rc=0
else
    zombie_rc=$?
fi

printf 'Ma ket thuc cha thu: %s\n' "$zombie_rc"
cat -- "$lab_dir/zombie.log"
~~~

Dự kiến log có REAPED đúng PID con và EXIT_CODE=0. Sau đó, kiểm tra PID chỉ như một phép quan sát:

~~~bash
ps -p "$demo_child" -o pid,ppid,lstart,stat,comm
~~~

Nếu không còn dòng, điều đó phù hợp với việc đã thu hồi. Nếu thấy một dòng khác, đối chiếu thời điểm bắt đầu và lệnh; PID có thể đã được dùng lại. Không gửi tín hiệu tới PID cũ.

Bài này minh họa vì sao việc nhận trạng thái của cha làm mục Z biến mất. Nó không dùng kill đối với zombie.

## 9. Lab: quan sát orphan được một subreaper nhận

### 9.1. Mô hình thử có giới hạn

Phần này dùng cùng thư mục lab và Python 3 trên Linux. Nó tạo một supervisor thử, một cha trung gian và một worker:

~~~text
Ban đầu:
Shell → Supervisor → Cha trung gian → Worker

Khi cha trung gian kết thúc:
Shell → Supervisor → Worker

Khi worker kết thúc:
Supervisor nhận trạng thái của các con rồi kết thúc
~~~

Supervisor chỉ đặt thuộc tính subreaper cho chính nó. Không đổi PID 1, không sửa cấu hình dịch vụ và không đặt chính sách hệ thống.

Mục đích là quan sát worker còn sống nhưng PPID thay đổi. Bạn không cần học thuộc đoạn gọi thư viện; hãy tập trung vào PID, PPID, sự kiện cha thoát và việc thu hồi cuối cùng.

Nếu môi trường từ chối prctl hoặc fork, ghi lỗi và chuyển sang tình huống. Không thay chính sách bảo vệ để ép phần này chạy.

### 9.2. Tạo chương trình thử

~~~bash
cat > "$lab_dir/orphan-demo.py" <<'EOF'
import ctypes
import os
import signal
import time

def emit(text):
    os.write(1, (text + "\n").encode())

signal.signal(signal.SIGCHLD, signal.SIG_DFL)

libc = ctypes.CDLL(None, use_errno=True)
prctl = libc.prctl
prctl.argtypes = [
    ctypes.c_int,
    ctypes.c_ulong,
    ctypes.c_ulong,
    ctypes.c_ulong,
    ctypes.c_ulong,
]
prctl.restype = ctypes.c_int

PR_SET_CHILD_SUBREAPER = 36
if prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
    raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")

emit("SUPERVISOR=" + str(os.getpid()))
middle = os.fork()

if middle == 0:
    worker = os.fork()
    if worker == 0:
        for tick in range(10):
            emit("WORKER pid=%d ppid=%d tick=%d" %
                 (os.getpid(), os.getppid(), tick))
            time.sleep(1)
        os._exit(0)

    emit("MIDDLE pid=%d worker=%d" % (os.getpid(), worker))
    time.sleep(2)
    os._exit(0)

failed = False
while True:
    try:
        finished, status = os.waitpid(-1, 0)
    except ChildProcessError:
        break
    emit("REAPED pid=%d status=%d" % (finished, status))
    if not os.WIFEXITED(status) or os.WEXITSTATUS(status) != 0:
        failed = True

emit("ALL_REAPED")
raise SystemExit(1 if failed else 0)
EOF
~~~

Cha trung gian chờ ngắn rồi kết thúc. Worker ghi PPID qua nhiều nhịp và tự kết thúc. Supervisor đợi các con được nhận và thu hồi chúng.

Trường status ở dòng REAPED là trạng thái thô từ waitpid, không phải một số bất kỳ được gọi là exit code. Mã có kiểm tra loại kết thúc trước khi đọc phần mã thoát.

### 9.3. Chạy và đọc lịch sử quan hệ

~~~bash
python3 "$lab_dir/orphan-demo.py" > "$lab_dir/orphan.log" 2>&1 &
orphan_supervisor=$!

if wait "$orphan_supervisor"; then
    orphan_rc=0
else
    orphan_rc=$?
fi

printf 'Ma ket thuc supervisor: %s\n' "$orphan_rc"
cat -- "$lab_dir/orphan.log"
~~~

Trong điều kiện thông thường, bạn sẽ thấy:

1. PID supervisor.
2. PID cha trung gian và worker.
3. Các dòng WORKER ban đầu có PPID là cha trung gian.
4. Các dòng WORKER sau có PPID là supervisor.
5. Các dòng REAPED và ALL_REAPED.

Thời điểm chính xác của từng dòng phụ thuộc lịch thực thi. Dùng PID thật trong log, không áp một thứ tự dòng cứng nếu các tiến trình được lên lịch xen nhau.

Để coi phép minh họa đạt, cần thấy sự chuyển PPID phù hợp, không có lỗi và việc thu hồi hoàn tất. Chỉ có một mã 0 mà thiếu dữ kiện quan hệ chưa phải toàn bộ bằng chứng mong muốn.

### 9.4. Giải thích điều đã quan sát

Worker trở thành orphan đối với cha trực tiếp khi cha trung gian kết thúc, rồi được supervisor nhận. Worker vẫn có thể tiếp tục chạy hoặc ngủ giữa các nhịp; không vì đổi cha mà tự thành Z.

PPID mới không bằng 1 trong lab là kết quả có chủ đích của subreaper. Đây là ví dụ cụ thể cho giới hạn của quy tắc suy đoán “orphan luôn có PPID 1”.

Việc thu hồi worker khi nó kết thúc thuộc trách nhiệm supervisor trong mô hình này. Không cần gửi tín hiệu vào một dịch vụ ngoài lab.

## 10. Tổng hợp kết quả thực hành và dọn dữ liệu

### 10.1. Bảng ghi chép

| Phép thử | Bằng chứng cần giữ | Kết luận trong phạm vi |
|---|---|---|
| Zombie trước waitpid | PID con, PPID, Z, thời điểm | Con đã kết thúc, thông tin còn chờ |
| Zombie sau waitpid | REAPED, trạng thái/mã kết thúc, quan sát sau | Cha đã thu hồi con thử |
| Orphan | Quan hệ ban đầu, cha trung gian kết thúc, PPID mới | Worker được chuyển cha |
| Kết thúc supervisor | REAPED, ALL_REAPED, mã của chương trình thử | Các con thuộc mô hình đã được nhận trạng thái |
| Quan sát I/O | Mẫu ps, thời gian, wchan, chỉ số và log liên quan | Nêu điều quan sát được; chưa tự kết luận thiết bị hỏng |

Không cần tạo một trạng thái D thật để hoàn thành bài. Phần D được luyện bằng quan sát có sẵn hoặc dữ kiện ở mục 11.

### 10.2. Dọn khi các chương trình thử đã hoàn tất

Xác nhận cha thử và supervisor đã kết thúc bằng wait trong cùng shell, đồng thời đọc log hoàn tất. Không gửi tín hiệu theo tên python3 vì có thể ảnh hưởng ứng dụng khác.

Kiểm tra phạm vi:

~~~bash
printf 'Thu muc sap don: %s\n' "$lab_dir"
ls -la -- "$lab_dir"
~~~

Nếu đã làm cả hai lab và nội dung đúng dự kiến:

~~~bash
rm -- "$lab_dir/zombie-demo.py" "$lab_dir/zombie.log" \
  "$lab_dir/orphan-demo.py" "$lab_dir/orphan.log"
rmdir -- "$lab_dir"
~~~

Nếu bỏ qua một phần, chỉ dọn những tệp đã thực sự tạo. Nếu còn nội dung khác, xem lại trước; không dùng xóa đệ quy để bỏ qua sự không khớp.

Xóa script hoặc log không phải cách thu hồi tiến trình. Việc đó cần được hoàn tất theo vòng đời trước bước dọn tệp.

## 11. Bài tập tình huống

Các dữ kiện dưới đây là giả định. Không dùng các PID trong đề để điều khiển một máy thật.

### Ca A — Zombie tăng dưới cùng một cha

Trên cùng một máy và cùng góc nhìn PID, đã đối chiếu các mục tiến trình thuộc cùng lần tạo:

| Thời điểm UTC | Số mục Z có PPID 4100 | Quan sát bổ sung |
|---|---:|---|
| 09:00:00 | 2 | PID 4101, 4102 |
| 09:00:10 | 3 | Hai PID cũ vẫn còn, thêm 4103 |
| 09:00:20 | 5 | Ba PID cũ vẫn còn, thêm 4104, 4105 |

PID 4100 vẫn sống. Đề chưa cung cấp mã ứng dụng, xử lý SIGCHLD hoặc lịch gọi wait của cha.

Yêu cầu:

1. Có dữ kiện về tích tụ không, hay chỉ một zombie thoáng qua?
2. Có đủ để khẳng định chính xác lỗi lập trình nào của cha không?
3. Gửi SIGKILL vào các mục Z có thay thế việc thu hồi không?
4. Cần thu thêm thông tin gì trước khi đề xuất can thiệp dịch vụ?

### Ca B — Chuyển cha nhưng con vẫn S

Đã ghi lịch sử sau:

- 09:10:00: worker PID 5200 có PPID 5100.
- 09:10:02: cha PID 5100 kết thúc.
- 09:10:03: worker vẫn tồn tại, PPID 5000, trạng thái S.
- PID 5000 là ancestor đã được cấu hình làm subreaper.
- Sau đó worker tiếp tục ghi tiến độ và kết thúc bình thường.

Một tiến trình khác có PPID 1, trạng thái S, nhưng đề không có lịch sử tạo của nó.

Yêu cầu:

1. Worker có trải qua chuyển cha do orphan không?
2. Trạng thái S có làm worker thành zombie không?
3. Vì sao PPID mới là 5000 thay vì 1?
4. Có thể kết luận tiến trình khác có PPID 1 là một orphan bất thường chỉ từ dữ kiện đã cho không?

### Ca C — D ở nhiều ảnh chụp

PID 6300 được quan sát cùng lần tạo:

| Thời điểm UTC | STAT | ETIMES | WCHAN |
|---|---|---:|---|
| 09:20:00 | D | 86400 | io_schedule |
| 09:20:05 | D | 86405 | io_schedule |
| 09:20:10 | D | 86410 | io_schedule |

Ứng dụng chưa báo hoàn tất công việc. Chưa có thông tin đường dẫn tệp, thiết bị, mount hoặc log kernel. Một báo cáo hệ thống cùng khoảng có chỉ số iowait 8%.

Yêu cầu:

1. Có thể kết luận tiến trình đã ở D 24 giờ không?
2. Ba mẫu có chứng minh nó ở D ở mọi thời điểm giữa các mẫu không?
3. Có thể khẳng định đĩa vật lý bị hỏng từ tên io_schedule không?
4. Chỉ số iowait 8% có phải “PID 6300 dùng 8% CPU để chờ” không?
5. Đề xuất ba loại dữ kiện cần bổ sung.
6. Nếu một PID khác ở S, có đủ để kết luận nó không chờ I/O hoặc nó đang lỗi không?

## 12. Hướng dẫn tự đối chiếu

Hãy hoàn thành câu trả lời trước khi đọc phần này.

### 12.1. Ca A

**Câu 1:** Có bằng chứng tích tụ qua ba mốc: số lượng từ 2 lên 3 rồi 5, đồng thời các PID cũ vẫn còn. Kết luận giới hạn trong các mốc và phạm vi đề đã đối chiếu.

**Câu 2:** Chưa. Cần kiểm tra thiết kế vòng đời và hoạt động nhận trạng thái của PID 4100. Dữ kiện gợi hướng điều tra nhưng chưa xác định một lỗi cụ thể trong mã.

**Câu 3:** Không. Các mục Z đã kết thúc; tín hiệu không thay thế việc cha hoặc chủ thể có trách nhiệm nhận trạng thái.

**Câu 4:** Thu danh tính và vai trò cha, thời điểm bắt đầu, các con liên quan, log ứng dụng, xu hướng số lượng, cách xử lý con và ảnh hưởng thực tế. Nếu cần tác động vòng đời cha, phải có kế hoạch vận hành theo vai trò của nó.

### 12.2. Ca B

**Câu 1:** Có. Đề đã cung cấp cha cũ kết thúc và PPID chuyển trong khi worker tiếp tục tồn tại.

**Câu 2:** Không. S mô tả cơ chế ngủ chờ; worker còn sống và tiếp tục công việc. Z là trường hợp đã kết thúc nhưng còn chờ thu hồi.

**Câu 3:** Ancestor subreaper 5000 nhận worker theo mô hình được cung cấp. Không bắt buộc mọi lần chuyển cha đều về PID 1.

**Câu 4:** Không. PPID hiện tại không cung cấp đủ lịch sử hoặc chứng minh bất thường. Cần xem mô hình dịch vụ và góc nhìn namespace.

### 12.3. Ca C

**Câu 1:** Không. ETIMES là tuổi tiến trình. 86400 không phải bộ đếm thời gian ở D.

**Câu 2:** Không. Bạn quan sát D tại ba mốc cách nhau 5 giây; các khoảng xen giữa chưa được quan sát đầy đủ. Tuy vậy, mẫu lặp và việc chưa thấy tiến độ là lý do hợp lý để điều tra thêm.

**Câu 3:** Không. Wait channel là gợi ý đường chờ kernel, chưa định danh chắc chắn nguyên nhân hay kết luận phần cứng hỏng.

**Câu 4:** Không. Iowait là chỉ số thống kê hệ thống/CPU trong phạm vi báo cáo, không phải phần trăm CPU của một PID cụ thể.

**Câu 5:** Có thể bổ sung nguồn tệp/mount ứng dụng đang dùng, mẫu trạng thái và tiến độ theo thời gian, thống kê thiết bị phù hợp, log kernel/ứng dụng cùng thời điểm hoặc thông tin luồng liên quan. Phải ghi giới hạn quyền đọc nếu có.

**Câu 6:** Không. S có thể xuất hiện ở nhiều loại chờ hợp lệ, bao gồm một số chờ I/O. Cần mục đích chờ và tiến triển công việc.

## 13. Các nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần phân biệt |
|---|---|
| Zombie là chương trình đang chạy ngầm | Mục Z đang xét đã kết thúc |
| Kill nhiều lần sẽ thu hồi Z | Thu hồi trạng thái thuộc cơ chế wait phù hợp |
| Một Z trong một ảnh chụp luôn là sự cố nghiêm trọng | Cần thời gian tồn tại, xu hướng và ảnh hưởng |
| Orphan có trạng thái riêng là O | Orphan nói về quan hệ cha–con |
| Mọi PPID 1 đều là orphan lỗi | Cần lịch sử, mô hình quản lý và namespace |
| Được nhận bởi PID 1 thì chắc chắn biến mất ngay | Chủ thể nhận cần xử lý thu hồi đúng |
| D có nghĩa đĩa chắc chắn hỏng | Cần xác định nguồn chờ và bằng chứng bổ sung |
| S có nghĩa không có I/O | Một số loại chờ I/O có thể ở S |
| ETIMES là thời gian ở trạng thái hiện tại | Đó là tuổi tiến trình |
| Load cao nghĩa chắc chắn CPU bận | Linux còn tính các tác vụ chờ liên quan vào load |
| Iowait là thuộc tính riêng của PID | Đó là thống kê có phạm vi hệ thống/CPU |
| PID cũ còn trong ghi chép thì vẫn là cùng tác vụ | PID có thể được sử dụng lại |

## 14. Mẫu báo cáo chẩn đoán

~~~text
Máy và góc nhìn host/container/namespace:
Thời điểm, múi giờ:
PID và thời điểm bắt đầu:
PPID hiện tại và lịch sử đã xác nhận:
Vai trò ứng dụng/dịch vụ:
Trạng thái ở từng mốc:
Wait channel hoặc dữ kiện luồng:
Bằng chứng exit/wait/chuyển cha:
Tiến độ hoặc lỗi công việc:
Thống kê I/O và log liên quan:
Điều đã quan sát chắc chắn:
Giả thuyết cần kiểm tra:
Giới hạn quyền đọc hoặc dữ liệu:
Bước tiếp theo theo nguyên nhân:
~~~

Giữ tách dữ kiện với giả thuyết. Một báo cáo có thời điểm và phạm vi rõ giúp người vận hành quyết định cần sửa quản lý tiến trình con, kiểm tra chủ thể nhận hay điều tra nguồn chờ I/O mà không tác động nhầm một tiến trình chỉ vì tên trạng thái.
