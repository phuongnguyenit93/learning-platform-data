# Xem tiến trình bằng ps, pstree, top và htop

Khi máy chậm, câu hỏi đầu tiên không nên là “dừng tiến trình nào?”, mà là “tiến trình nào đang tồn tại, do ai chạy, thuộc cây nào và đang dùng tài nguyên ra sao?”. Một dòng CPU cao, một tệp chương trình có tên quen thuộc hoặc một ảnh chụp duy nhất đều chưa đủ để kết luận nguyên nhân.

Bài thuộc chương Tiến trình của module OPERATING_SYSTEM_LINUX. Bạn sẽ thực hành quan sát trên Ubuntu bằng bốn công cụ phổ biến, đối chiếu cùng một PID qua nhiều góc nhìn và ghi nhận bằng chứng trước khi chuyển sang biện pháp quản trị.

## 1. Mục tiêu và môi trường

Sau bài này, bạn cần:

- Chọn đúng công cụ cho câu hỏi về danh tính, quan hệ cha–con hoặc diễn biến tài nguyên.
- Dùng ps với lựa chọn tiến trình và cột đầu ra tường minh.
- Đọc PID, PPID, user, trạng thái, thời gian CPU, thời gian tồn tại và bộ nhớ.
- Dùng pstree để nhìn cha, con và thread mà không nhầm cây tiến trình với cây thư mục hay nhóm dịch vụ.
- Dùng top/htop để sắp xếp, lọc và quan sát nhiều lần cập nhật.
- Giải thích vì sao số CPU, bộ nhớ hoặc số dòng giữa các công cụ có thể khác nhau.
- Không coi một bộ lọc đang có hiệu lực hoặc một PID đã hết vòng đời là bằng chứng tiến trình bị “mất”.

Lab dành cho một máy ảo Ubuntu riêng, dùng **Bash** trong terminal của tài khoản thường. Không cần root để tạo và quan sát tiến trình của chính mình. Phần tùy chọn tạo một đợt dùng một lõi CPU trong thời gian ngắn; không thực hiện trên máy đang phục vụ công việc nhạy cảm.

Các lệnh là hướng dẫn thực hành, không phải báo cáo đã thực thi trên máy của bạn.

Kiểm tra công cụ:

```bash
command -v ps
command -v pstree
command -v top
command -v htop
```

Trên Ubuntu, ps/top thường thuộc procps, pstree thuộc psmisc, htop có gói riêng. Nếu thiếu công cụ, chuẩn bị qua APT theo phạm vi quản trị của máy lab. Đọc `man` hoặc `--help` cục bộ khi tùy chọn/giao diện khác ví dụ; cấu hình lưu trước đó có thể đổi cột, màu, bộ lọc hoặc cách hiển thị thread.

## 2. Bốn công cụ trả lời bốn kiểu câu hỏi

| Công cụ | Câu hỏi phù hợp | Đặc điểm |
| --- | --- | --- |
| `ps` | PID này là ai, có những trường nào ở thời điểm kiểm tra? | Ảnh chụp, dễ chỉ định cột và đưa vào báo cáo |
| `pstree` | Tiến trình này nằm trong quan hệ cha–con nào? | Cây trực quan, bổ sung PID và đối số khi cần |
| `top` | CPU/bộ nhớ/trạng thái đang thay đổi thế nào? | Cập nhật định kỳ, có chế độ tương tác và batch |
| `htop` | Muốn tương tác thuận tiện với danh sách, bộ lọc và cây | Cuộn, chọn cột, tìm kiếm và tree view |

Một quy trình thường có ích:

```text
ps xác định đúng PID
       |
pstree xem quan hệ cha–con
       |
top/htop quan sát nhiều khoảng cập nhật
       |
ps ghi lại các trường cần đối chiếu và thời điểm
```

Không có yêu cầu phải dùng cả bốn cho mọi sự cố. Nếu chỉ cần xác nhận một PID còn tồn tại, ps có thể đủ; nếu cần phân biệt parent đang chờ với worker đang dùng CPU, cây và góc nhìn theo thời gian bổ sung cho nhau.

## 3. PID, PPID và phạm vi những gì bạn nhìn thấy

**PID** nhận diện tiến trình trong một PID namespace. **PPID** là PID cha mà ngữ cảnh đó quan sát. Một chương trình có thể tạo nhiều tiến trình con hoặc nhiều thread trong cùng tiến trình.

PID không phải mã định danh vĩnh viễn. Sau khi tiến trình kết thúc, số có thể được tái sử dụng. Khi điều tra lâu hoặc chuẩn bị một thao tác quản trị, đối chiếu cả PID, thời điểm bắt đầu, user và lệnh; đừng chỉ giữ một số PID từ ảnh cũ.

Công cụ thường đọc dữ liệu từ `/proc`. Phạm vi có thể bị giới hạn bởi:

- Quyền đọc thông tin tiến trình và tùy chọn như hidepid.
- PID namespace của container hoặc môi trường đang quan sát.
- Bộ lọc user/PID/tên và tùy chọn ẩn thread.
- Tiến trình đã kết thúc trước lần chụp tiếp theo.

Root trong một container không tự nhìn thấy toàn bộ tiến trình của host. Tăng quyền cũng không làm một bộ lọc PID đang bật tự biến mất.

Tên lệnh và đối số là dữ liệu để đối chiếu, không phải bằng chứng tuyệt đối về nguồn gốc hoặc tính an toàn. Một số chương trình có thể thay đổi phần thông tin chúng hiển thị.

## 4. ps: ảnh chụp có cột rõ ràng

### 4.1. Bắt đầu từ các dạng chuẩn

```bash
ps
ps -ef
ps aux
```

Trên procps của Linux, `ps` không có tùy chọn thường chọn tiến trình cùng effective UID và cùng terminal với nơi gọi. `ps -ef` yêu cầu tập tiến trình rộng và định dạng đầy đủ. `ps aux` là cú pháp kiểu BSD phổ biến.

Hãy viết đúng `ps aux`, không thêm dấu gạch ngang thành `ps -aux` theo thói quen. Ps hỗ trợ nhiều họ cú pháp và việc trộn nhầm có thể thay ý nghĩa hoặc gây kết quả khác mong đợi. [ps(1)](https://man7.org/linux/man-pages/man1/ps.1.html)

Với câu hỏi cụ thể, cột tường minh dễ giải thích hơn đầu ra mặc định:

```bash
ps -e -o pid,ppid,user:16,stat,etime,time,pcpu,pmem,rss,vsz,comm --sort=-pcpu
```

Lệnh này không liên tục làm mới. Chạy lại là một lần chụp khác.

### 4.2. Những cột cần đọc đúng

| Cột | Ý nghĩa thực hành |
| --- | --- |
| PID | ID tiến trình trong ngữ cảnh đang xem |
| PPID | ID cha quan sát được |
| USER | User hiệu lực được trình bày dưới dạng tên khi tra được |
| STAT | Trạng thái chính kèm ký tự bổ sung nếu có |
| ETIME | Thời gian đã tồn tại, có thể dạng ngày-giờ:phút:giây |
| TIME | Thời gian CPU tích lũy, không phải thời gian treo đồng hồ |
| %CPU hoặc PCPU | Tỷ lệ CPU theo cách tính của ps |
| %MEM hoặc PMEM | Tỷ lệ bộ nhớ resident so với RAM vật lý theo dữ liệu công cụ |
| RSS | Bộ nhớ resident, thường trình bày bằng KiB trong ps |
| VSZ | Kích thước không gian bộ nhớ ảo, KiB trong định dạng này |
| COMM | Tên lệnh ngắn; khác với toàn bộ đối số |

Một tiến trình đã tồn tại hai giờ nhưng chỉ dùng một giây CPU là điều bình thường nếu phần lớn thời gian nó chờ. Không đọc TIME như “đã chạy được bao lâu kể từ khi mở”.

### 4.3. Chọn một PID đã biết

Đặt biến bằng PID thật bạn vừa xác định, không dùng số ví dụ ngẫu nhiên:

```bash
ps -p "$demo_pid" -o pid,ppid,euid,stat,lstart,etime,time,pcpu,pmem,rss,vsz,comm
```

Ở đây `demo_pid` phải có giá trị hợp lệ của tiến trình cần xem. Cột LSTART giúp đối chiếu thời điểm bắt đầu và giảm nhầm PID được tái sử dụng.

Nếu cần đối số đầy đủ:

```bash
ps -ww -p "$demo_pid" -o pid,ppid,args
```

`-ww` mở rộng phần đầu ra trên procps. Đối số có thể chứa đường dẫn nội bộ, token hoặc dữ liệu nhạy cảm; chỉ thu thập phần cần thiết và loại dữ liệu nhạy cảm trước khi đưa vào báo cáo.

Nếu không thấy dòng dữ liệu, tiến trình có thể đã kết thúc, PID sai hoặc phạm vi truy cập khác. Đừng lập tức kết luận lỗi công cụ.

### 4.4. Chọn theo user và theo cha

Tiến trình thuộc effective UID của bạn:

```bash
ps -u "$(id -u)" -o pid,ppid,stat,etime,comm
```

Con trực tiếp của một PID:

```bash
ps --ppid "$demo_pid" -o pid,ppid,user,stat,comm,args
```

`--ppid` không có nghĩa lấy toàn bộ hậu duệ nhiều cấp. Muốn xem cây, bổ sung pstree.

Nhiều tùy chọn chọn tiến trình của ps có tính cộng tập lựa chọn. Không mặc định ghép `-u` và `-p` sẽ tạo điều kiện “đúng user **và** đúng PID”. Khi chỉ cần một PID, chọn PID rồi đọc cột EUID/USER để kiểm tra chủ thể sẽ ít gây nhầm hơn.

### 4.5. Sắp xếp CPU và bộ nhớ

```bash
ps -e -o pid,ppid,user:16,stat,pcpu,pmem,rss,comm --sort=-pcpu
ps -e -o pid,ppid,user:16,stat,pcpu,pmem,rss,comm --sort=-rss
```

Dấu trừ trong khóa sort yêu cầu thứ tự giảm dần. Hai lệnh trả lời hai câu hỏi khác nhau, không phải hai cách xác định một “tiến trình nặng nhất” chung.

Một ảnh chụp đứng đầu danh sách CPU không chứng minh lỗi. Cần biết công việc đang thực hiện, thời lượng, mức tài nguyên được cấp và triệu chứng người dùng quan sát.

## 5. Trạng thái tiến trình: đọc ký tự đầu trước

| Ký tự | Cách hiểu trên Linux |
| --- | --- |
| R | Đang chạy hoặc có thể chạy, chờ CPU trong run queue |
| S | Ngủ có thể ngắt, chờ sự kiện |
| D | Ngủ không thể ngắt theo trạng thái này, thường liên quan chờ I/O |
| T | Bị dừng bởi cơ chế job control/tín hiệu tương ứng |
| t | Dừng trong ngữ cảnh debugger/tracing |
| Z | Đã kết thúc nhưng còn thông tin chờ được thu hồi theo cơ chế của cha |
| I | Kernel thread ở trạng thái idle |

Một dòng `S` không đồng nghĩa chương trình bị treo. `sleep`, shell chờ đầu vào và worker chờ yêu cầu thường dành nhiều thời gian ở trạng thái chờ.

`D` là dấu hiệu cần tìm điều kiện đang chờ, không đủ để kết luận ngay ổ đĩa đã hỏng. Một quan sát `R` cũng không có nghĩa tiến trình chạy trên CPU liên tục trong cả phút.

STAT có thể có hậu tố, chẳng hạn `l` cho nhiều thread, `s` cho session leader, `+` cho nhóm foreground của terminal. Chúng không thay ký tự trạng thái chính. Khi cần, tra phần PROCESS STATE CODES trong manual của máy.

Zombie không phải một chương trình còn chạy vòng lặp và dùng CPU như bình thường. Xử lý cần hiểu vòng đời và việc thu hồi trạng thái ở cha; bài này chỉ quan sát, không dùng thao tác dừng hàng loạt để “xóa Z”.

## 6. pstree: quan hệ cha–con ở thời điểm quan sát

Các dạng thường dùng:

```bash
pstree -p
pstree -ap "$demo_pid"
pstree -sp "$demo_pid"
```

- `-p` hiển thị PID.
- `-a` thêm đối số lệnh khi công cụ đọc được.
- `-s` đi theo chuỗi cha của PID được chỉ định.
- Có thể dùng `-A` nếu terminal cần cây bằng ký tự ASCII.

Pstree có thể rút gọn những nhánh giống nhau, chẳng hạn `3*[worker]`; dùng `-c` khi muốn tắt việc gộp. Thread thường được trình bày với tên trong dấu ngoặc nhọn, khác với tiến trình con độc lập. [pstree(1)](https://man7.org/linux/man-pages/man1/pstree.1.html)

Ví dụ khái niệm:

```text
bash(4200)-+-sleep(4210)
           |-sleep(4211)
           `-pstree(4215)
```

Dòng pstree có thể xuất hiện vì chính lệnh quan sát là một con ngắn hạn của shell. Nó không phải ứng dụng lạ vừa chen vào lab.

### 6.1. Cây không tự là bản đồ mọi quan hệ ứng dụng

Parent tạo/nuôi vòng đời tiến trình không nhất thiết là thành phần đang gửi yêu cầu cho worker qua mạng hoặc hàng đợi. PPID cũng không tự nói tiến trình thuộc unit systemd, container hoặc nhóm tài nguyên nào.

Khi cha kết thúc, quan hệ cha quan sát có thể thay đổi theo cơ chế nhận nuôi/subreaper và namespace. Không khẳng định mọi tiến trình mồ côi trên mọi môi trường đều sẽ có cùng PPID 1.

Một cây cũng không phải phép cộng tự động CPU/bộ nhớ của cả nhánh. Parent có thể đang ngủ, còn con dùng CPU; phải xem đúng PID hoặc đúng chế độ tổng hợp của công cụ.

## 7. top: quan sát nhiều khoảng cập nhật

Khởi chạy:

```bash
top
```

Top gồm khu vực tổng quan hệ thống, tiêu đề cột và danh sách task. Màn hình có thể khác ví dụ do phiên bản, kích thước terminal và cấu hình đã lưu.

Các phím quan sát thông dụng:

| Phím | Mục đích |
| --- | --- |
| `h` hoặc `?` | Trợ giúp của phiên bản đang chạy |
| `q` | Thoát |
| `P` | Sắp theo CPU |
| `M` | Sắp theo bộ nhớ |
| `T` | Sắp theo thời gian CPU tích lũy |
| `1` | Chuyển giữa tổng CPU và từng CPU logic |
| `H` | Chuyển cách xem thread |
| `c` | Đổi cách hiển thị tên lệnh/đối số |
| `f` | Quản lý cột |
| `u` | Lọc theo user theo lời nhắc |

Bài chỉ cần thao tác quan sát. Các phím gửi tín hiệu hoặc đổi nice là hành động quản trị khác; không dùng chúng để thử trên một dòng đang chạy qua màn hình.

### 7.1. Theo dõi một PID cụ thể

```bash
top -p "$demo_pid"
```

Có thể truyền danh sách PID ngăn bằng dấu phẩy. Danh sách PID chọn lúc khởi chạy không có nghĩa tự động bám theo mọi worker mới sinh ra hoặc mọi PID thay thế sau một lần restart.

Nếu PID kết thúc, kiểm tra lại bằng ps và nguồn quản lý tiến trình. Đừng đổi sang một PID khác chỉ vì dòng trên màn hình chuyển vị trí.

### 7.2. Chế độ batch để có nhiều mẫu dạng văn bản

```bash
top -b -d 1 -n 3 -p "$demo_pid"
```

- `-b`: chế độ batch.
- `-d 1`: khoảng cập nhật một giây.
- `-n 3`: dừng sau ba lần cập nhật.
- `-p`: chỉ chọn PID được chỉ định.

Khi đánh giá CPU theo khoảng cập nhật, nên có nhiều mẫu và xem các khoảng sau khung đầu. Một lần `top -b -n 1` không thay thế việc quan sát một chuỗi khoảng đo được kiểm soát. Ghi cả thời điểm và khoảng cập nhật khi dùng đầu ra làm bằng chứng.

### 7.3. CPU của ps khác CPU theo khoảng của top

Phần trăm CPU thông thường của ps dựa trên thời gian CPU tích lũy so với thời gian tồn tại. Trong khi đó, cột `%CPU` thông thường của top phản ánh CPU task dùng giữa các lần cập nhật. Hai số không bắt buộc bằng nhau. [top(1)](https://man7.org/linux/man-pages/man1/top.1.html)

Một tiến trình đã dùng CPU nhiều rồi đang chờ có thể có:

- `ps`: %CPU vẫn đáng kể do lịch sử.
- Các mẫu top gần đây: %CPU gần 0.
- TIME: gần như không tăng trong giai đoạn chờ.
- ETIME: vẫn tăng vì tiến trình chưa kết thúc.

Ngược lại, một tiến trình sống lâu vừa có một đợt bận ngắn có thể đứng cao trong top nhưng %CPU trung bình của ps vẫn thấp.

### 7.4. Một tiến trình hơn 100% CPU có thể hợp lệ

Trong chế độ tính phổ biến theo đơn vị một CPU logic, một thread dùng kín một CPU có thể gần 100%. Một tiến trình nhiều thread có thể vượt 100% khi các thread dùng nhiều CPU.

Top có cách chuẩn hóa Irix/Solaris; phím `I` đổi cách chuẩn hóa trên môi trường nhiều CPU. Cấu hình và chế độ thread ảnh hưởng cách đọc số, nên không kết luận công cụ hỏng chỉ từ giá trị hơn 100%.

Phần tổng CPU thường biểu diễn tỷ lệ của tổng năng lực được quan sát. Trên ví dụ đơn giản có bốn CPU logic, một thread bận một CPU có thể gần 100% ở dòng task nhưng chỉ chiếm khoảng một phần tư tổng năng lực. Affinity, quota/cgroup và tài nguyên máy ảo còn có thể giới hạn khả năng thực tế.

## 8. Bộ nhớ và load average: tránh hai kết luận vội

### 8.1. VIRT/VSZ không phải toàn bộ RAM đang bị chiếm

- VSZ/VIRT mô tả không gian bộ nhớ ảo.
- RSS/RES là phần resident theo dữ liệu công cụ.
- Bộ nhớ chia sẻ có thể hiện trong nhiều tiến trình.
- %MEM thường gắn với resident so với RAM vật lý, không phải “phần trăm mọi vùng đã đặt trước”.

Không cộng mọi RSS rồi gọi đó là tổng RAM sử dụng duy nhất: vùng chia sẻ có thể bị tính lặp. Khi xem từng thread, một số trường bộ nhớ lại mô tả không gian địa chỉ chung của tiến trình; càng không nên cộng mỗi dòng như một bản sao độc lập.

Top/htop có thể dùng đơn vị hoặc cách tách cache khác nhau theo cấu hình. Kiểm tra nhãn đơn vị trước khi so một số KiB của ps với một số MiB/GiB trên màn hình.

Ở tổng quan hệ thống, MemFree thấp chưa tự chứng minh thiếu RAM. MemAvailable là một ước lượng lượng bộ nhớ có thể dành cho ứng dụng mới mà không cần swap, có xét phần có khả năng thu hồi. Vẫn cần xem xu hướng, swap và triệu chứng thực tế. [proc_meminfo(5)](https://man7.org/linux/man-pages/man5/proc_meminfo.5.html)

### 8.2. Load average không phải phần trăm CPU

Ba số load average tương ứng các khoảng trung bình 1, 5 và 15 phút. Trên Linux, chúng liên quan các task có thể chạy/chờ CPU và task trong trạng thái chờ không thể ngắt được tính vào tải, thường gặp với I/O. [proc_loadavg(5)](https://man7.org/linux/man-pages/man5/proc_loadavg.5.html)

Cần xét số CPU logic và giới hạn tài nguyên khi đọc load. Load 4 trên một hệ thống một CPU không có ý nghĩa giống load 4 trên một hệ thống nhiều CPU.

Load cao đồng thời CPU còn idle không tự mâu thuẫn: có thể có task chờ điều kiện không phải CPU. Cũng không dùng một số load để suy ra ngay loại thiết bị gây chậm. Đối chiếu trạng thái D/R, nhiều mẫu CPU và bằng chứng của hệ thống con liên quan.

## 9. htop: tìm, lọc, xem cây và thread

Khởi chạy:

```bash
htop
```

Một số thao tác thông dụng:

| Phím | Mục đích |
| --- | --- |
| F1 hoặc `h` | Trợ giúp |
| F2 | Cấu hình cột, meters và cách trình bày |
| F3 hoặc `/` | Tìm kiếm, chuyển tới dòng khớp |
| F4 | Lọc danh sách theo chuỗi phù hợp |
| F5 hoặc `t` | Đổi giữa cây và danh sách |
| F6 | Chọn cột sắp xếp |
| F10 hoặc `q` | Thoát |

Tìm kiếm và lọc là hai hành vi khác nhau. Tìm kiếm đưa lựa chọn tới dòng khớp; lọc làm những dòng không khớp vắng khỏi danh sách. Khi không thấy tiến trình, xem bộ lọc trước khi nghi tiến trình đã chết. Theo giao diện thông dụng, vào lại Filter rồi Esc để bỏ lọc; trợ giúp của phiên bản là điểm đối chiếu khi phím khác. [htop(1)](https://man7.org/linux/man-pages/man1/htop.1.html)

Có thể chọn PID ngay từ dòng lệnh:

```bash
htop -p "$demo_pid"
```

Hoặc mở tree view:

```bash
htop -t
```

Đừng suy rằng một bộ lọc chỉ PID parent sẽ tự hiển thị mọi con của parent. Nếu muốn xem cây đầy đủ, đối chiếu bộ lọc và dùng pstree để xác nhận phạm vi.

### 9.1. Thread làm số dòng khác số tiến trình

Htop có tùy chọn hiển thị/ẩn user threads và kernel threads. Trên nhiều phiên bản, phím `H` chuyển việc ẩn user threads; xem trạng thái trong Setup/trợ giúp.

Một ứng dụng có thể hiện một dòng ở góc nhìn tiến trình nhưng nhiều dòng ở góc nhìn thread. Không coi nhiều tên giống nhau là bằng chứng đã khởi động ứng dụng nhiều lần.

Đối chiếu bằng ps:

```bash
ps -L -p "$demo_pid" -o pid,lwp,nlwp,psr,stat,pcpu,comm
```

LWP là ID thread được quan sát; NLWP là số thread. Thread trong cùng tiến trình chia sẻ nhiều tài nguyên và không phải các bản sao độc lập để cộng bộ nhớ.

### 9.2. Đọc legend thay vì học thuộc màu

Màu thanh CPU, phần cache hoặc kiểu đánh dấu thread phụ thuộc phiên bản và theme. Dùng legend/trợ giúp ngay trên máy để giải nghĩa.

Htop cũng có hành động gửi tín hiệu và đổi nice. Trong bài, chỉ dùng tìm kiếm, lọc, sắp xếp, cây và cột; không kích hoạt hành động quản trị lên một tiến trình chỉ vì nó đang được tô sáng.

## 10. Lab cơ bản: theo dõi hai tiến trình của chính mình

### 10.1. Điều kiện và phạm vi

Thực hiện trong **một terminal Bash trên Ubuntu**, bằng tài khoản thường. Giữ nguyên terminal đó cho các bước dùng biến và jobs. Nếu mở terminal khác, các biến Bash ở đây không tự có ở terminal mới.

Lab tạo:

- Một tiến trình `sleep 900`.
- Một tiến trình `sleep 901`.
- Cả hai là con trực tiếp của Bash hiện tại và tự kết thúc sau thời gian tương ứng.
- Các lệnh quan sát ps/pstree/top/htop có thể tạo thêm tiến trình ngắn hạn.

Không dùng sudo, không chọn tiến trình có sẵn của dịch vụ. Nếu hai sleep đã tự kết thúc trước khi bạn hoàn thành, ghi nhận điều đó; không dùng PID cũ để thao tác lên một tiến trình khác.

### 10.2. Tạo và ghi PID ngay

Chạy:

```bash
demo_parent_pid=$$

sleep 900 &
demo_sleep_a=$!

sleep 901 &
demo_sleep_b=$!

demo_pid=$demo_sleep_a

printf 'shell=%s sleep_a=%s sleep_b=%s\n' "$demo_parent_pid" "$demo_sleep_a" "$demo_sleep_b"
jobs -l
```

`$!` là PID của tác vụ nền vừa khởi chạy trong trường hợp một lệnh đơn như hai lệnh sleep này. Ghi ngay sau lệnh để không bị thay bởi một tác vụ nền tiếp theo.

Dòng `[1] 12345` mà Bash có thể in chứa số job và PID; số job không phải PID. Jobs là góc nhìn tác vụ của chính shell này, không phải danh sách toàn bộ tiến trình của user hoặc của máy.

Không thay các PID bằng số minh họa trong bài. Các biến demo ở đây phải chứa giá trị do shell vừa trả về.

### 10.3. Chụp ps với quan hệ cha–con

```bash
ps -p "$demo_parent_pid,$demo_sleep_a,$demo_sleep_b" -o pid,ppid,user,stat,lstart,etime,time,pcpu,pmem,rss,comm,args
```

Mong đợi:

- Có Bash của terminal và hai sleep.
- PPID của mỗi sleep bằng demo_parent_pid.
- Hai sleep thường ở trạng thái bắt đầu bằng S.
- ETIME tăng theo thời gian, TIME gần 0 vì chúng chủ yếu ngủ.
- %CPU có thể bằng 0 hoặc rất nhỏ, không phải 100% chỉ vì “tiến trình vẫn chạy”.

User, PID và số bộ nhớ cụ thể do máy quyết định. STAT có thể có hậu tố theo ngữ cảnh; không ép toàn bộ chuỗi phải giống một ảnh mẫu.

Đối chiếu con trực tiếp:

```bash
ps --ppid "$demo_parent_pid" -o pid,ppid,stat,etime,comm,args
```

Có thể thấy cả ps ngắn hạn đang tự quan sát trong nhóm con của Bash, hoặc các job khác bạn đã mở trong cùng shell. Lệnh này không chỉ có hai PID lab theo định nghĩa; dùng lựa chọn `-p` ở trên khi cần tập đúng hai sleep và shell.

### 10.4. Xem cây và đường cha

```bash
pstree -ap "$demo_parent_pid"
pstree -sp "$demo_sleep_a"
```

Ở cây đầu, tìm hai PID sleep đã ghi. Đầu ra có thể có pstree của lần quan sát, các tiến trình terminal hoặc nhánh khác tùy điểm gốc.

Ở cây thứ hai, xác định chuỗi cha dẫn tới sleep A. Không cần tên các tiến trình phía trên Bash phải trùng một bản Ubuntu khác: terminal đồ họa, SSH, container hoặc cách mở phiên có thể khác nhau.

Câu hỏi cần trả lời bằng bằng chứng:

1. Sleep A và B có cùng PPID không?
2. Cây có xác nhận cùng quan hệ đó không?
3. Tiến trình pstree xuất hiện trong cây có hợp lý với việc nó vừa được shell khởi chạy không?

### 10.5. Quan sát qua top mà không thay đổi tiến trình

```bash
top -p "$demo_sleep_a,$demo_sleep_b"
```

Quan sát vài lần cập nhật, rồi thoát bằng q.

Mong đợi hai sleep có CPU thấp và thời gian CPU gần như đứng yên. Nếu hai dòng đổi thứ tự khi bằng nhau về chỉ số sort, điều đó không có nghĩa PID hoặc danh tính của chúng đổi.

Thử batch:

```bash
date -Is
top -b -d 1 -n 3 -p "$demo_sleep_a,$demo_sleep_b"
```

Ghi khoảng cập nhật và xem cả ba khung. Mục tiêu là phân biệt dữ liệu thay đổi theo thời gian với một lần chụp, không phải tạo tải để mọi cột đều tăng.

### 10.6. Đối chiếu bằng htop

```bash
htop -p "$demo_sleep_a,$demo_sleep_b"
```

Thực hành:

1. Xác nhận PID và tên hai sleep.
2. Dùng F6 chọn cột sắp xếp; xem tiêu đề cột đang được chọn.
3. Dùng F3 tìm một chuỗi lệnh, quan sát dòng được chọn.
4. Dùng F4 để xem cơ chế lọc; sau đó bỏ lọc theo trợ giúp của phiên bản.
5. Dùng F5 đổi tree/list và nhận ra rằng danh sách PID đang lọc có thể không chứa parent.
6. Thoát bằng F10 hoặc q.

Không dùng các phím gửi tín hiệu hoặc đổi nice trong bước này. Nếu terminal giữ phím chức năng cho mục đích riêng, dùng phím thay thế ghi ở trợ giúp; không cần thay cấu hình hệ thống để hoàn thành bài.

### 10.7. Quan sát thread của một PID đã biết

```bash
ps -L -p "$demo_sleep_a" -o pid,lwp,nlwp,stat,pcpu,comm
```

Sleep của lab thường là một thread. Dữ kiện này không có nghĩa mọi chương trình Linux đều chỉ có một dòng trong góc nhìn thread.

Nếu muốn khảo sát một ứng dụng nhiều thread đã được phép quan sát, lấy PID chính xác, dùng cùng câu lệnh và đối chiếu htop khi bật/ẩn user threads. Không dùng phép thử đó để tự động thao tác lên toàn bộ các dòng có cùng tên.

## 11. Lab tùy chọn: CPU lịch sử và CPU của khoảng gần đây

Phần này tạo một vòng lặp dùng một CPU trong khoảng 12 giây rồi chuyển sang chờ khoảng 25 giây, sau đó tự thoát. Nó chỉ dành cho máy ảo riêng có tài nguyên phù hợp. Không tạo vòng lặp vô hạn hoặc nhân thêm nhiều bản để cố làm load tăng cao.

Dán chạy **cả khối** trong Bash để các bước đo bắt đầu ngay, không chờ đọc hết giải thích giữa các lệnh:

```bash
bash -c 'demo_deadline=$((SECONDS + 12)); while (( SECONDS < demo_deadline )); do :; done; sleep 25; :' &
demo_cpu_pid=$!

printf 'cpu_demo_pid=%s\n' "$demo_cpu_pid"
top -b -d 2 -n 9 -p "$demo_cpu_pid"
ps -p "$demo_cpu_pid" -o pid,ppid,stat,etime,time,pcpu,comm
pstree -ap "$demo_cpu_pid"
```

`SECONDS` là biến thời gian của Bash, ở đây chỉ được đọc để đặt hạn kết thúc vòng lặp. Phần sleep phía sau làm tiến trình còn tồn tại đủ lâu để quan sát giai đoạn chờ. Lệnh cuối `:` giúp phần công việc còn lại vẫn nằm trong ngữ cảnh Bash của ví dụ.

Theo baseline, chín khung top cách nhau hai giây trải qua cả giai đoạn bận và bắt đầu giai đoạn chờ:

- Khung đầu không nên là bằng chứng duy nhất.
- Trong giai đoạn vòng lặp bận, CPU của Bash có thể cao theo năng lực được cấp.
- Về cuối chuỗi, CPU gần đây của PID Bash giảm mạnh khi nó đang chờ sleep.
- Ps ngay sau đó có thể vẫn in %CPU đáng kể vì tỷ lệ tích lũy trên tuổi đời.
- Pstree có thể thấy sleep là con của Bash trong giai đoạn chờ.

Không đòi hỏi %CPU phải đúng 100.0. Scheduler, số CPU, quota, tải khác và cách chuẩn hóa ảnh hưởng đầu ra. Cũng không đòi hỏi mọi mẫu đều ghi R: trạng thái là ảnh quan sát tại một thời điểm.

Nếu tiến trình đã kết thúc trước bước ps/pstree, ghi lại việc không còn dòng dữ liệu. Không tái dùng PID cũ cho một phép đo khác mà không xác nhận thời điểm bắt đầu.

Chờ tác vụ tự kết thúc khi hoàn tất phần này:

```bash
wait "$demo_cpu_pid"
printf 'cpu_demo_wait_exit=%s\n' "$?"
```

Bước wait có thể còn chờ một phần của 25 giây sleep. Nó không tạo thêm tải CPU và không phải yêu cầu dừng một dịch vụ khác.

### 11.1. Điều cần rút ra từ phép đo

Ps không sai chỉ vì khác cột %CPU của các mẫu cuối top. Hai công cụ đang trả lời hai khoảng thời gian khác nhau.

Parent Bash có thể ở S trong khi cây còn một sleep. Nếu một ví dụ khác dùng worker CPU ở con, parent chờ cũng có thể có CPU thấp trong khi con cao. Vì thế, cần xác định mức tổng hợp thay vì lấy một PID đại diện rồi coi nó là toàn bộ ứng dụng.

Bài không dùng một đợt tải ngắn để kết luận máy đủ hoặc thiếu tài nguyên cho sản phẩm thật. Đánh giá năng lực cần tải đại diện và số đo phù hợp hơn.

## 12. Kết thúc các tiến trình sleep của lab

Thực hiện trong terminal Bash đã tạo chúng. Hai sleep tự kết thúc sau khoảng 15 phút; nếu đã kết thúc, không cần gửi tín hiệu bằng PID cũ.

Trước hết đối chiếu:

```bash
jobs -l
ps -p "$demo_sleep_a,$demo_sleep_b" -o pid,ppid,lstart,comm,args
```

Chỉ dùng lệnh dừng dưới đây khi hai PID còn là **đúng hai sleep của lab**, có PPID của shell ban đầu và đối số 900/901 tương ứng. Nếu một PID đã biến mất hoặc mang thời điểm bắt đầu/lệnh khác, không đưa PID đó vào thao tác.

Khi cả hai vẫn đúng như đã xác nhận:

```bash
kill -TERM -- "$demo_sleep_a" "$demo_sleep_b"
wait "$demo_sleep_a"
printf 'wait_sleep_a_exit=%s\n' "$?"
wait "$demo_sleep_b"
printf 'wait_sleep_b_exit=%s\n' "$?"
```

Đây chỉ là thu dọn hai tiến trình do chính bạn tạo. Mã wait khác 0 có thể là kết quả bình thường khi tác vụ kết thúc bởi tín hiệu; nó không chứng minh việc quan sát trước đó thất bại.

Kiểm tra lại:

```bash
jobs -l
ps -p "$demo_sleep_a,$demo_sleep_b" -o pid,ppid,lstart,comm,args
```

Không dùng `killall sleep`, một mẫu tên rộng hoặc PID của shell cha để dọn bài. Máy có thể có các tác vụ sleep hợp lệ khác không thuộc lab. Nếu các sleep đã tự hoàn tất, chỉ ghi nhận và thu hồi trạng thái job bằng shell phù hợp, không tìm một tiến trình khác để thay thế.

## 13. Sáu tình huống đọc số liệu

Các tình huống độc lập, là dữ kiện học tập giả lập. Không cộng dồn số liệu giữa các ca.

### Ca A — Top cao, ps thấp

Một tiến trình có ETIME khoảng 3.600 giây, TIME khoảng 72 giây nên ps cho khoảng 2% CPU theo tỷ lệ tích lũy. Trong ba khoảng top mới nhất, nó dùng gần một CPU và cột %CPU cao.

Giải thích phù hợp: tiến trình phần lớn thời gian trước đó ít dùng CPU, vừa có một đợt bận. Không có mâu thuẫn bắt buộc giữa 2% trung bình tuổi đời và tỷ lệ cao trong vài giây gần đây.

Cần hỏi tiếp công việc đang làm là gì và hiện tượng kéo dài bao lâu; chưa đủ dữ kiện gọi nó là tiến trình lỗi.

### Ca B — Cộng RSS ra số quá lớn

Chỉ xét các vùng đã nêu: hai tiến trình, mỗi tiến trình có RSS 600 MiB. Trong mỗi RSS có 200 MiB riêng và cùng một vùng 400 MiB được cả hai chia sẻ.

Nếu cộng hai RSS, kết quả là 1.200 MiB. Nhưng tập trang resident duy nhất trong dữ kiện chỉ là:

```text
200 MiB riêng A + 200 MiB riêng B + 400 MiB chung = 800 MiB
```

Đây không phải phép tính toàn bộ RAM của máy, vì còn nhiều vùng và thành phần khác ngoài dữ kiện. Nó chỉ chứng minh vì sao không được coi tổng RSS là tổng trang vật lý riêng biệt.

### Ca C — Load cao nhưng CPU còn idle

Máy có bốn CPU logic. Load một phút là 8, CPU tổng còn idle đáng kể và nhiều dòng được quan sát lặp lại ở D.

Giải thích có thể phù hợp: nhiều task đang chờ điều kiện được tính vào tải, không chỉ đang giành CPU. Cần xem thêm I/O hoặc hệ thống con liên quan. Không đủ dữ kiện kết luận ngay phải bổ sung CPU hay ổ đĩa đã hỏng.

Một số D ở ảnh đơn lẻ có thể chỉ thoáng qua; sự lặp lại, thời điểm và triệu chứng ứng dụng mới giúp đánh giá mức độ.

### Ca D — Zombie không tăng TIME

Một tiến trình đơn luồng có STAT Z, không tăng TIME qua các lần quan sát và parent vẫn tồn tại.

Theo dữ kiện, nó đã kết thúc nhưng còn trạng thái chờ thu hồi. Nó không phải vòng lặp đang tiếp tục dùng CPU. Cần điều tra quan hệ với parent và việc thu hồi trạng thái; gửi tín hiệu mạnh hơn cho một tiến trình đã kết thúc không phải cơ chế làm parent hoàn thành việc ấy.

### Ca E — Cùng số PID nhưng khác lần đời

Báo cáo lúc 10:00 ghi PID 5200, lstart 09:30, thuộc một worker. Lúc 10:10, PID 5200 hiện lstart 10:09 và một chương trình khác.

Đây là hai lần đời khác nhau theo thời điểm bắt đầu. Không được áp dụng hành động quản trị dựa vào danh tính worker trong báo cáo cũ chỉ vì số PID khớp.

Nếu chỉ tên đối số thay đổi mà lstart không thay đổi, còn phải xét chương trình đã exec hoặc tự đổi thông tin hiển thị; vì vậy thời điểm bắt đầu là một bằng chứng bổ sung quan trọng.

### Ca F — Htop nhiều dòng, ps một dòng

Ps theo góc nhìn tiến trình cho một PID với NLWP bằng 8. Htop đang hiện user threads và có nhiều dòng cùng ứng dụng.

Dữ kiện phù hợp với một tiến trình có tám thread, không buộc là tám bản ứng dụng độc lập. Đối chiếu PID/LWP bằng `ps -L` và tùy chọn hiển thị thread. Không cộng cùng bộ nhớ dùng chung tám lần chỉ vì có tám dòng.

## 14. Khi các công cụ dường như không khớp

| Dấu hiệu | Câu hỏi kiểm tra trước |
| --- | --- |
| Ps không thấy một PID vừa có trên top | Tiến trình đã kết thúc chưa, ảnh có cùng thời điểm và namespace không? |
| Htop chỉ hiện vài tiến trình | Còn filter tên/user/PID, chế độ thread hoặc phạm vi truy cập nào không? |
| Pstree gộp nhiều nhánh | Công cụ đang compact không; PID/đối số có đang được hiển thị không? |
| Parent CPU gần 0 nhưng ứng dụng vẫn bận | Worker nào dùng tài nguyên; có đang nhìn riêng parent không? |
| Ps %CPU khác top %CPU | Một số là trung bình tuổi đời, số kia theo khoảng gần đây; có cùng chuẩn hóa không? |
| %CPU hơn 100 | Nhiều thread/CPU và cách chuẩn hóa Irix/Solaris; chưa đủ để gọi sai số |
| TIME không tăng nhưng ETIME tăng | Tiến trình có thể đang chờ, không dùng CPU đáng kể |
| MemFree thấp | MemAvailable, cache, swap và triệu chứng thực tế ra sao? |
| VIRT lớn hơn RAM máy | Không gian địa chỉ ảo khác resident; cần đọc RES/RSS và ngữ cảnh |
| Nhiều dòng tên giống nhau | Đó là process độc lập, thread hay nhánh đã được gộp/triển khai nhiều worker? |
| Một PID cũ giờ có lệnh khác | Lstart có thay đổi không; có PID reuse hoặc exec không? |
| Có dấu hỏi hoặc thiếu args | Quyền đọc /proc, hidepid, lifetime và phạm vi công cụ |

Quy trình đối chiếu có thể giữ thứ tự sau:

1. Ghi thời điểm, máy/namespace và công cụ.
2. Chọn đúng PID và kiểm tra user/lstart.
3. Xác nhận góc nhìn process hay thread, parent riêng hay nhánh.
4. Ghi cột, đơn vị, khoảng cập nhật và cách chuẩn hóa cần thiết.
5. Đối chiếu vài mẫu trước khi kết luận xu hướng.
6. Chỉ mở rộng sang biện pháp tác động sau khi đã xác định đối tượng và nguyên nhân phù hợp.

Không cần mọi sự cố phải dùng sudo ngay từ đầu. Nếu quyền quan sát thiếu, ghi rõ phần không đọc được; việc tăng quyền cần gắn với phạm vi quản trị thực tế, không tự thay thế việc hiểu bộ lọc hoặc namespace.

## 15. Ghi báo cáo đủ để người khác kiểm tra lại

Một mô tả “process dùng nhiều tài nguyên” thường thiếu dữ kiện. Mẫu ghi nhận:

```text
Máy/môi trường: Ubuntu, host hoặc container đang quan sát
Thời điểm và múi giờ:
Công cụ, phiên bản hoặc cấu hình liên quan:
PID, PPID, user/EUID:
Thời điểm bắt đầu của tiến trình:
Tên lệnh và phần đối số cần thiết:
Góc nhìn: process hay thread, parent hay worker:
Bộ lọc đang dùng:
CPU: ps trung bình tuổi đời hay mẫu top/htop, khoảng cập nhật:
Bộ nhớ: RSS/RES, đơn vị, thông tin chia sẻ nếu đã có:
Trạng thái: mẫu đơn hay lặp lại, TIME/ETIME thay đổi thế nào:
Load và tổng quan hệ thống liên quan:
Triệu chứng ứng dụng cùng thời điểm:
Kết luận được dữ kiện hỗ trợ:
Điều chưa biết hoặc bước kiểm tra tiếp:
```

Không đưa token, mật khẩu hoặc toàn bộ command line chứa bí mật vào báo cáo chung. Giữ lại thông tin cần để nhận diện đúng lần đời tiến trình; nếu ẩn tên/đối số, dùng cách thay thế nhất quán.

Một báo cáo tốt có thể chỉ gồm một lệnh ps với cột đã chọn và vài mẫu top, kèm diễn giải đúng. Không cần sao chép toàn bộ màn hình nhiều trang khi câu hỏi chỉ liên quan một worker.

## 16. Bài tập tự kiểm tra

Các câu độc lập. Hãy trả lời trước phần đối chiếu.

### Bài 1 — Một ảnh chụp có chứng minh CPU hiện tại không?

Ps cho một tiến trình %CPU bằng 1,5. Bạn cần biết nó có đang bận trong mười giây gần đây không.

Công cụ/cách quan sát nào phù hợp hơn? Vì sao không suy từ 1,5 rằng tiến trình chắc chắn đang rảnh?

### Bài 2 — Cha và con

Pstree cho thấy một parent có ba worker. Ps của parent có STAT S và CPU gần 0, nhưng máy vẫn bận.

Nêu bước quan sát tiếp theo và giải thích vì sao số của parent chưa đại diện toàn nhánh.

### Bài 3 — 250% CPU

Một tiến trình nhiều thread hiển thị 250% trong chế độ theo đơn vị một CPU logic. Máy có nhiều CPU.

Giá trị này có tự mâu thuẫn không? Cần biết gì trước khi so với một màn hình công cụ khác?

### Bài 4 — Htop mất tiến trình

Ps vẫn thấy PID mục tiêu. Htop được khởi chạy trước đó với danh sách PID khác và đang có filter tên.

Bạn cần kiểm tra điều gì trước khi kết luận htop hoặc hệ thống bị lỗi?

### Bài 5 — RSS và thread

Một tiến trình có tám thread, mỗi dòng thread hiển thị cùng một giá trị RES lớn. Có nên cộng tám dòng để tính bộ nhớ của ứng dụng không? Dữ kiện nào giúp phân biệt thread với process độc lập?

### Bài 6 — TIME và ETIME

Hai mẫu cách nhau một phút cho ETIME tăng một phút, TIME không đổi đáng kể, trạng thái phần lớn S.

Kết luận nào được hỗ trợ? Có đủ căn cứ gọi tiến trình bị treo không?

### Bài 7 — Load và I/O

Load cao, CPU tổng còn idle và nhiều task D lặp lại. Có nên chỉ dựa vào load để kết luận thiếu CPU? Bạn cần giữ những bằng chứng gì?

### Bài 8 — PID cũ trước một thao tác quản trị

Bạn có số PID từ hôm qua và muốn tác động đến tiến trình ấy. Hôm nay ps vẫn có cùng số PID.

Cần đối chiếu những trường nào? Nếu thời điểm bắt đầu khác hôm qua, phải hiểu thế nào?

## 17. Gợi ý đối chiếu

**Bài 1.** Dùng top/htop hoặc nhiều mẫu top batch có khoảng cập nhật rõ, xem các khoảng sau khung đầu. Ps phản ánh tỷ lệ tích lũy trên tuổi đời nên một đợt bận mới có thể bị làm nhỏ trong trung bình dài.

**Bài 2.** Lấy PID worker từ cây và quan sát chúng theo cùng khoảng thời gian; xác nhận có đang xem chế độ tổng hợp nào không. Parent đang chờ không buộc worker cũng chờ, và số riêng của parent không tự cộng CPU con.

**Bài 3.** Không tự mâu thuẫn: nó có thể tương ứng khoảng hai CPU rưỡi theo đơn vị đã nêu trong khoảng đo. Cần đối chiếu chế độ chuẩn hóa, process/thread, số CPU và giới hạn tài nguyên, khoảng đo và thời điểm.

**Bài 4.** Kiểm tra danh sách PID lúc khởi chạy, filter tên/user, cách hiển thị thread và namespace/quyền đọc. Một dòng bị bộ lọc loại không có nghĩa tiến trình vắng khỏi hệ thống.

**Bài 5.** Không. Thread cùng tiến trình chia sẻ không gian địa chỉ và nhiều số bộ nhớ phản ánh phần chung. Đối chiếu PID, LWP, NLWP và chế độ hiển thị; cần cách tính bộ nhớ phù hợp nếu đánh giá tổng riêng/chia sẻ.

**Bài 6.** Tiến trình đã tồn tại thêm một phút nhưng dùng rất ít CPU trong thời gian đó, phù hợp với trạng thái chờ. Chưa đủ để gọi treo; cần biết nó đang chờ điều gì, công việc dự kiến và triệu chứng ứng dụng.

**Bài 7.** Không. Load Linux không chỉ là mức sử dụng CPU. Giữ các mẫu CPU, load theo thời gian, trạng thái D/R, PID/worker và bằng chứng hệ thống con liên quan; chưa kết luận loại thiết bị hỏng chỉ từ một nhóm chỉ số.

**Bài 8.** So PID cùng user/EUID, lstart và lệnh/ngữ cảnh; có thể cần thêm nguồn quản lý dịch vụ. Thời điểm bắt đầu mới cho thấy lần đời khác, nên không dùng số PID trùng để áp dụng hành động dành cho đối tượng hôm qua.

## 18. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi có thể trình bày:

- Hai PID lab, PPID của chúng và cùng quan hệ trong ps/pstree.
- Sự khác biệt giữa lựa chọn PID và việc chọn con trực tiếp theo PPID.
- Một chuỗi cập nhật top và một bộ lọc/tìm kiếm htop được giải thích đúng.
- Vì sao S thường là bình thường, TIME khác ETIME và %CPU của ps khác khoảng đo gần đây.
- Vì sao VIRT không phải RAM resident, tổng RSS có thể tính lặp và load không phải phần trăm CPU.
- Trạng thái kết thúc của các job lab, không dùng thao tác tên rộng ảnh hưởng tiến trình khác.

Tra cứu theo phiên bản trên máy bằng `man ps`, `man pstree`, `man top` và `man htop`. Khi ghi nhận một sự cố thật, bắt đầu từ đúng lần đời PID và một câu hỏi đo cụ thể trước khi chọn cột, bộ lọc hoặc khoảng cập nhật.
