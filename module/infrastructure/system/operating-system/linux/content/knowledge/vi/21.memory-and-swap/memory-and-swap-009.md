# Đối chiếu memory.current, memory.high, memory.max và memory.events khi một dịch vụ thiếu bộ nhớ

Một dịch vụ Ubuntu có thể chậm do bị thu hồi bộ nhớ dù máy còn RAM khả dụng. Nó cũng có thể bị kết thúc trong khi mức dùng bạn đọc sau sự cố đã giảm rất thấp. Nếu chỉ nhìn một con số ở một thời điểm, hai tình huống này dễ bị giải thích sai thành “máy không thiếu RAM” hoặc “chắc chắn phải tăng giới hạn”.

Cgroup v2 cung cấp những dữ kiện khác nhau cho cùng cuộc điều tra: mức dùng hiện tại, các ngưỡng đang áp dụng và lịch sử sự kiện. Cần đặt chúng cạnh nhau, theo đúng dịch vụ, đúng cây cgroup và đúng khoảng thời gian.

Bài học thuộc chương **Bộ nhớ và swap**, phục vụ công việc quản trị và chẩn đoán Linux trên máy trạm, máy chủ Ubuntu. Trọng tâm là đọc bằng chứng và xác định phạm vi ràng buộc trước khi quyết định sửa ứng dụng, giảm tải hoặc thay đổi ngân sách bộ nhớ.

## Mục tiêu và điều kiện áp dụng

Sau bài này, bạn có thể:

- Phân biệt gauge `memory.current`, ngưỡng `memory.high`, giới hạn `memory.max` và các counter trong `memory.events`.
- Tìm cgroup của một service bằng systemd thay vì đoán đường dẫn từ tên.
- Thu thập các mẫu có thời gian, tính chênh lệch counter và phát hiện dữ liệu bị đứt vòng đời.
- Kiểm tra cả cgroup cha và cgroup con để hiểu giới hạn phân cấp.
- Phân biệt dấu hiệu reclaim/throttling, chạm max, OOM kernel và tác động của một bộ quản lý OOM ở userspace.
- Viết kết luận có bằng chứng, nêu đúng phần đã xác nhận và phần còn cần điều tra.

Các lệnh thực hành chính là **chỉ đọc**. Chúng không tăng giới hạn, không ghi vào cgroupfs, không restart dịch vụ và không tạo tải hết bộ nhớ.

Môi trường áp dụng là Ubuntu dùng systemd với bộ điều khiển memory của **cgroup v2**, được quan sát từ host hoặc máy ảo có góc nhìn quản trị đầy đủ. Nếu bạn đang ở container, namespace có thể chỉ cho thấy một nhánh của cây; cần làm rõ góc nhìn trước khi áp dụng cách ghép đường dẫn trong bài.

Tên `example-api.service` và các đường dẫn ví dụ là dữ liệu minh họa. Thay bằng unit thực tế được phép chẩn đoán; không tạo hoặc sửa unit chỉ để đầu ra giống tài liệu.

## 1. Bốn loại dữ kiện trả lời bốn câu hỏi

| Dữ kiện | Câu hỏi chính |
|---|---|
| `memory.current` | Cgroup và nhánh con đang được tính bao nhiêu bộ nhớ? |
| `memory.high` | Từ ngưỡng nào cgroup chịu cơ chế thu hồi/throttling tương ứng? |
| `memory.max` | Giới hạn cứng nào đang đặt tại cấp cgroup này? |
| `memory.events` | Những loại sự kiện nào đã được ghi nhận trong vòng đời cgroup? |

`memory.current` không phải một giới hạn. `memory.events` không phải một bảng dung lượng. Chuỗi `max` trong file giới hạn không phải số 0, cũng không có nghĩa dịch vụ được miễn mọi giới hạn của cha hoặc của máy.

Trong cgroup v2, mức dùng hiện tại bao gồm cgroup và các hậu duệ. Vượt `memory.high` gây reclaim/throttling; chính cơ chế high không gọi OOM killer. `memory.max` là giới hạn cứng, có thể dẫn tới OOM trong cgroup khi không thể thu hồi đủ; vẫn có tình huống mức dùng tạm vượt giới hạn. [Giao diện memory của cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-interface-files).

### Mô hình điều tra

```text
Đúng service và đúng cgroup
              |
              v
Đọc current + high + max + events
              |
              v
So sánh theo thời gian trong cùng vòng đời
              |
              v
Đối chiếu cha/con + PSI + swap + log
              |
              v
Xác định cơ chế đang tác động và phạm vi xử lý
```

Đây là trình tự đọc bằng chứng, không phải một máy trạng thái mà mọi dịch vụ bắt buộc đi qua. Một cgroup có thể chịu OOM từ giới hạn cha hoặc từ áp lực toàn máy mà không có chuỗi “vượt high cục bộ rồi chạm max cục bộ” như một ví dụ đơn giản.

## 2. Đọc đúng memory.current

`memory.current` là mức dùng đang được memory controller tính cho cgroup ở thời điểm đọc. Đơn vị trong giao diện này là byte.

Nó không chỉ là heap của tiến trình chính. Bộ nhớ được tính có thể gồm anonymous memory, page cache, các cấu trúc kernel và những phần khác thuộc phạm vi accounting. Vì vậy không yêu cầu nó bằng RSS của `MainPID`.

Trong một service có nhiều worker, chỉ đọc bộ nhớ của tiến trình chính có thể bỏ sót phần lớn tải. Nếu service có cgroup con, phần sử dụng của các nhánh đó cũng thuộc phạm vi mức dùng của service.

### Mức dùng có thể giảm sau sự cố

Giả sử có chuỗi quan sát:

```text
12:00:00  memory.current = 900 MiB
12:00:05  một worker bị kết thúc
12:00:10  memory.current = 240 MiB
```

Ảnh ở 12:00:10 không phủ nhận rằng trước đó có áp lực. Ngược lại, `240 MiB` không đủ để kết luận ai đã kết thúc worker. Cần counter, trạng thái service và log ở cùng khoảng thời gian.

Một worker thoát bình thường, cache được thu hồi hoặc tải giảm cũng có thể làm current hạ xuống. Từ một sự thay đổi dung lượng, chưa suy ra cơ chế gây thay đổi.

### Một tỷ lệ cần có mẫu số đúng

Nếu tại chính cấp đang xét:

```text
memory.current = 805306368
memory.high    = 536870912
memory.max     = 1073741824
```

Các giá trị tương ứng là 768 MiB, 512 MiB và 1.024 MiB.

```text
current / high = 768 / 512 = 150%
current / max  = 768 / 1024 = 75%
```

Tỷ lệ đầu có thể vượt 100% vì high không phải một trần tức thời không thể vượt. Tỷ lệ sau mô tả vị trí so với **max cục bộ tại thời điểm đó**; nó không phải phần trăm RAM toàn máy.

Nếu high hoặc max là chuỗi `max`, không ép chuỗi đó thành 0 để chia. Ghi rõ không có ngưỡng hữu hạn tại cấp đang đọc, rồi kiểm tra cha và tài nguyên toàn máy.

## 3. Đọc memory.high: có thể chậm trước khi bị OOM

`memory.high` dùng để gây áp lực thu hồi và làm chậm khi mức dùng vượt ngưỡng. Bạn có thể thấy dịch vụ còn sống, vẫn xử lý yêu cầu nhưng độ trễ tăng.

Một cặp bằng chứng đáng xem xét là:

- Counter `high` tăng trong khoảng dịch vụ chậm.
- PSI bộ nhớ hoặc số liệu độ trễ cho thấy tác vụ phải chờ nhiều hơn.

Kết quả ấy hỗ trợ giả thuyết cơ chế high đang tác động. Nó chưa tự chứng minh mọi độ trễ đều do high, vì còn CPU, I/O, khóa ứng dụng và các nguyên nhân khác.

### High không phải lệnh “giết khi vượt ngưỡng”

Đừng diễn giải một dòng high hữu hạn thành “dùng quá mức này thì kernel kill service”. Điều đó nhầm vai trò của high và max.

Tuy nhiên, câu “high không trực tiếp gọi OOM killer” không có nghĩa một dịch vụ được đặt high thì không thể bị kill. Dịch vụ vẫn có thể chịu giới hạn max, giới hạn cha, OOM toàn hệ thống hoặc chính sách userspace.

### Current dưới high nhưng high counter vẫn dương

Ví dụ:

```text
memory.current = 300 MiB
memory.high    = 512 MiB
memory.events:
  high 950
```

Counter 950 có thể phản ánh sự kiện đã xảy ra trước thời điểm đọc. Nó không chứng minh tại chính thời điểm này dịch vụ đang bị throttling.

Cần đọc thêm một mẫu cùng cgroup sau đó. Nếu `high` không tăng, chưa có sự kiện high mới được bộ đếm này ghi trong khoảng đo; nếu nó tăng và trùng giai đoạn chậm, dữ kiện mới có ý nghĩa thời gian rõ hơn.

### High quá thấp có thể tạo vấn đề vận hành

Nếu tập làm việc bình thường của dịch vụ thường xuyên cần hơn high, quá trình thu hồi có thể diễn ra nhiều trong công việc bình thường. Điều này cần đánh giá cùng ngân sách máy và tải các dịch vụ khác.

Không sửa bằng cách đặt high vô hạn ngay lập tức. Trước hết xác định ai đặt ngưỡng, ngưỡng đang áp ở cấp nào, dữ liệu nào tăng và còn ngân sách thực sự hay không.

## 4. Đọc memory.max: giới hạn cứng và những gì nó chưa nói

`memory.max` hữu hạn là một ràng buộc về mức dùng tại cấp cgroup đó. Khi tới ranh giới, kernel có thể cố thu hồi. Nếu không giải quyết được, có thể xảy ra OOM trong phạm vi phù hợp.

Do đó:

- Có sự kiện `max` không đồng nghĩa đã có tiến trình bị kill.
- Mức dùng thấp sau sự cố không phủ nhận đã chạm max trước đó.
- Cục bộ đặt `max` không bảo đảm cha cũng không giới hạn.
- Một số lỗi cấp phát có thể trả về ứng dụng mà không đi qua một lần kill dễ thấy.

Từ “cứng” mô tả vai trò giới hạn, không có nghĩa mọi lần đọc đều phải nhỏ hơn hoặc bằng chính xác con số đang đặt trong mọi hoàn cảnh.

### Tách giá trị giới hạn và tác động quan sát

Một cấu hình:

```text
memory.max = 1073741824
```

chỉ nói tại cấp ấy có giới hạn 1 GiB. Để kết luận dịch vụ đã chịu tác động vì giới hạn này trong 30 giây vừa qua, cần thêm sự kiện mới và ngữ cảnh.

Ngược lại, nếu counter `max` tăng, `oom` tăng và log xác định một memcg OOM liên quan, bằng chứng sẽ mạnh hơn nhiều so với việc nhìn “RAM máy còn trống”.

Một giới hạn cgroup có thể phát huy tác dụng ngay cả khi host còn bộ nhớ. Mục tiêu của ràng buộc là phân chia và bảo vệ tài nguyên giữa các workload, không đợi toàn máy cạn RAM mới có ý nghĩa.

## 5. Đọc memory.events theo loại sự kiện và thời gian

`memory.events` là bảng khóa–giá trị. Phải đọc theo tên khóa, không dựa vào “dòng thứ tư”, vì các kernel có thể bổ sung trường.

Các trường thường quan trọng khi chẩn đoán thiếu bộ nhớ:

| Khóa | Cách sử dụng khi điều tra |
|---|---|
| `low` | Dấu hiệu thu hồi liên quan ngưỡng bảo vệ low; không phải dung lượng thấp |
| `high` | Số lần ghi nhận throttling/direct reclaim do vượt ranh giới high |
| `max` | Số lần việc dùng bộ nhớ sắp vượt ranh giới max |
| `oom` | Số lần đi vào tình huống OOM được bộ đếm này ghi nhận |
| `oom_kill` | Số tiến trình thuộc phạm vi được tính đã bị OOM killer của kernel kết thúc |
| `oom_group_kill` | Số lần group OOM được ghi nhận nếu kernel có trường này |

Không phải kernel nào cũng có mọi trường bổ sung mới. Không tự chèn giá trị 0 cho trường không được cung cấp rồi xem đó là một phép đo thật.

### Counter không phải đồng hồ thời gian hoặc số request lỗi

Giả sử `high` tăng 500 trong 10 giây. Có thể tính tốc độ tăng counter là 50 lần ghi nhận/giây trong khoảng đó. Không đổi kết quả này thành “50 giây chờ mỗi giây” hoặc “500 request thất bại”.

Một sự cố có thể làm nhiều lần ghi nhận trong quá trình cấp phát và thu hồi. Vì vậy, không đồng nhất:

```text
số lần tăng counter
= số đợt sự cố
= số request lỗi
= số tiến trình bị kill
```

Các đại lượng ấy mô tả các khía cạnh khác nhau. Counter `oom_kill` có ý nghĩa đếm tiến trình bị kernel OOM kill, nhưng không xác định một mình giới hạn nào đã gây ra việc chọn nạn nhân.

### Phải tính delta trong cùng vòng đời

Ví dụ hai mẫu của cùng cgroup, không bị tạo lại:

```text
T0: high 100, max 20, oom 2, oom_kill 1
T1: high 145, max 20, oom 2, oom_kill 1
```

Chênh lệch:

```text
delta high     = 45
delta max      = 0
delta oom      = 0
delta oom_kill = 0
```

Kết luận phù hợp: trong khoảng T0–T1, bộ đếm này có thêm 45 sự kiện high, không ghi nhận tăng ở ba trường còn lại. Số `oom_kill = 1` có thể thuộc một sự kiện cũ; không đưa nó vào phần “có kill mới trong khoảng đo”.

Nếu tới T2:

```text
T2: high 160, max 34, oom 3, oom_kill 2
```

thì từ T1 đến T2 có `delta max = 14`, `delta oom = 1` và `delta oom_kill = 1`. Cần đối chiếu thời điểm, log và phạm vi cha/con để xác định bối cảnh của tiến trình bị kết thúc.

### Counter dương không có timestamp sự kiện bên trong

Một file events được đọc lúc 14:00 không tự nói từng lần tăng xảy ra lúc nào. Việc biết “sự kiện mới nằm trong khoảng 13:59:50–14:00:00” đến từ hai lần lấy mẫu bao quanh, không phải từ timestamp sẵn có trong file.

Khi nhận sự cố đã qua, counter tích lũy chỉ là một phần bằng chứng. Nếu không có mẫu trước sự cố, ghi rõ chưa thể tách số cũ khỏi số mới.

### Oom khác oom_kill

Có OOM được ghi nhận không bắt buộc tương ứng một tiến trình bị kill trong cùng cách đọc; ngược lại, một tiến trình trong nhánh có thể bị kernel OOM kill do áp lực ở cấp khác.

Không lấy quy tắc “oom phải bằng oom_kill” để kiểm tra tính hợp lệ của số liệu. Cũng không lấy `oom_kill = 0` để khẳng định ứng dụng chưa từng lỗi cấp phát hoặc chưa từng bị một công cụ userspace gửi SIGKILL.

### memory.events và memory.events.local

Thông thường, `memory.events` có tính phân cấp: sự kiện từ nhánh con có thể xuất hiện ở cha. `memory.events.local` giúp xem sự kiện ghi tại cấp cgroup đó mà không cộng từ hậu duệ. Ngoài ra, mount option `memory_localevents` có thể thay đổi hành vi tổng hợp mặc định; cần ghi nhận tùy chọn mount.

Khi đọc ở một slice cha, không cộng tiếp counter phân cấp của cha với mọi con rồi gọi đó là “tổng sự kiện toàn nhánh”. Cách làm ấy có thể tính trùng.

Nếu file `memory.events.local` không có trên môi trường đang dùng, ghi rõ hạn chế. Không đổi sang mount lại cgroupfs để hoàn thành bài chẩn đoán.

## 6. Giới hạn là phân cấp, không chỉ nằm trong service

Cgroup được tổ chức thành cây. Một giới hạn ở cha tác động đến cả nhánh dưới; con không tự vô hiệu hóa ràng buộc của cha bằng cách đặt giá trị cục bộ rộng hơn. [Cấu trúc phân cấp của cgroups](https://man7.org/linux/man-pages/man7/cgroups.7.html).

Ví dụ:

```text
/sys/fs/cgroup
└── apps.slice
    ├── example-api.service
    └── example-worker.service
```

Bảng giả định:

| Cấp | current | high | max |
|---|---:|---:|---:|
| `apps.slice` | 1.180 MiB | 1.000 MiB | 1.200 MiB |
| `example-api.service` | 500 MiB | max | 1.024 MiB |
| `example-worker.service` | 650 MiB | max | max |

Số của cha có thể gồm các phần khác và các thời điểm đọc không đồng thời; không bắt buộc bằng tổng chính xác của hai hàng con minh họa.

Điểm cần nhận ra: API còn xa max cục bộ 1.024 MiB, nhưng cả nhánh chỉ còn khoảng cách nhỏ tới max ở cha trong ảnh chụp. API vẫn có thể chịu áp lực khi việc dùng chung của nhánh tăng.

### Max cục bộ bằng max không phải không giới hạn toàn đường đi

Nếu một service có:

```text
memory.high = max
memory.max  = max
```

hãy đọc là không đặt hai ngưỡng hữu hạn ở chính cấp ấy. Sau đó kiểm tra slice cha, các tổ tiên khác và trạng thái host.

Đừng báo “không có giới hạn cgroup” khi bạn mới đọc hai file ở service. Nếu góc nhìn container che khuất cha ngoài namespace, cần phối hợp quan sát từ host.

### Không chia ngân sách cha cho con bằng phép trừ đơn giản

Trong ví dụ, khoảng cách từ current của cha đến max của cha là khoảng 20 MiB. Đó không phải lời hứa API chắc chắn cấp thêm được 20 MiB, cũng không phải một quota riêng cố định dành cho nó.

Tải các nhánh khác có thể thay đổi; thu hồi có thể giải phóng dữ liệu; các cấp cha cao hơn và tình trạng toàn máy còn có tác động. Một phép trừ giúp nhận ra rủi ro của ảnh chụp, không thay thế cơ chế cấp phát.

### Truy nguyên nơi có sự kiện

Khi nghi giới hạn cha:

1. Giữ mẫu của service.
2. Đọc current/high/max/events của cha cùng khoảng thời gian.
3. Đối chiếu events.local nếu có.
4. Xem các nhánh con có liên quan theo quyền quan sát.
5. Tìm log xác định cgroup ràng buộc và nạn nhân.

Một sự kiện tổng hợp ở cha không tự chứng minh cha đã chạm chính max của nó; nó có thể đến từ con. Ngược lại, service chưa chạm giới hạn riêng không loại trừ giới hạn cha. Hai chiều suy luận này cần được giữ tách biệt.

## 7. Tìm đúng cgroup của service trên Ubuntu

### Xác nhận cgroup v2 và góc nhìn

Trên host hoặc máy ảo quản trị đầy đủ:

```bash
uname -r
systemd --version
findmnt --mountpoint /sys/fs/cgroup --output TARGET,FSTYPE,FSROOT,OPTIONS
cat /proc/self/cgroup
```

Điều kiện cho cách ghép đường dẫn tiếp theo là mount cgroup v2 phù hợp ở `/sys/fs/cgroup` và góc nhìn quản trị không bị cắt vào một nhánh khác.

`findmnt` cho biết filesystem và mount trong namespace hiện tại. Đừng bỏ qua `FSROOT` hoặc mount options khi môi trường có bind mount/namespace. [Tài liệu findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Nếu hệ thống dùng cgroup v1 cho memory, tên và ngữ nghĩa file khác. Dừng nhánh lệnh cgroup v2 này; không thay `memory.current` bằng một tên bất kỳ rồi tiếp tục dùng toàn bộ cách diễn giải.

### Lấy thông tin từ systemd

Chọn unit đã xác định, ví dụ minh họa:

```bash
lesson_unit='example-api.service'
systemctl status "$lesson_unit" --no-pager
systemctl show "$lesson_unit" \
  --property=Id,LoadState,ActiveState,SubState,MainPID,ControlGroup,InvocationID
```

Đọc `LoadState` để chắc unit đúng và có thật. Với unit chưa chạy hoặc đã bị dọn, `ControlGroup` có thể rỗng. Không thay giá trị rỗng bằng cgroup của shell đang đăng nhập.

`systemctl show` cung cấp các thuộc tính phục vụ đối chiếu; `status` thuận tiện để đọc trạng thái và log gần đó. Đọc được cấu hình unit không đồng nghĩa service đang có một cgroup sống để lấy mẫu. [Các lệnh quan sát của systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

### Ghép đường dẫn sau khi đã kiểm tra điều kiện

Trong cùng phiên shell:

```bash
lesson_cg_rel=$(systemctl show "$lesson_unit" --property=ControlGroup --value)
printf 'ControlGroup: %s\n' "$lesson_cg_rel"
```

Ví dụ đầu ra:

```text
/apps.slice/example-api.service
```

Chỉ sau khi xác nhận đây là đường dẫn cgroup không rỗng của đúng service và phù hợp mount/góc nhìn, tạo biến đường dẫn:

```bash
lesson_cg_dir="/sys/fs/cgroup${lesson_cg_rel}"
printf 'Đường dẫn quan sát: %s\n' "$lesson_cg_dir"
ls -ld -- "$lesson_cg_dir"
```

Nếu `ControlGroup` rỗng, bằng `/` hoặc đường dẫn không đúng bối cảnh, không thực hiện bước ghép như một phép chọn cgroup dịch vụ. Nếu thư mục mất giữa các lệnh, xác minh lại vòng đời service; không tự tạo thư mục dưới cgroupfs.

### Đối chiếu tiến trình khi cần

Đọc `MainPID` và, nếu PID còn sống, xem `/proc/PID/cgroup` với PID thực tế đó. Trong unified hierarchy, thông tin này giúp đối chiếu membership của tiến trình.

Service có thể có nhiều tiến trình và cgroup con, nên PID chính không phải toàn bộ phạm vi memory.current. Nếu PID đã tái sử dụng hoặc worker chuyển nhánh, phải đọc thông tin tương ứng với thời điểm hiện tại, không dựa vào một PID chép từ log cũ.

## 8. Thu thập một mẫu có thể đối chiếu

Sau khi đã xác nhận đúng biến `lesson_cg_dir`, đọc bốn dữ kiện chính:

```bash
date --iso-8601=ns
cat /proc/sys/kernel/random/boot_id
stat -Lc 'inode=%i path=%n' -- "$lesson_cg_dir"
cat "$lesson_cg_dir/memory.current"
cat "$lesson_cg_dir/memory.high"
cat "$lesson_cg_dir/memory.max"
cat "$lesson_cg_dir/memory.events"
```

Ghi rõ giá trị nào thuộc file nào. Có thể dùng vòng lặp ngắn để giữ nhãn:

```bash
for lesson_file in memory.current memory.high memory.max memory.events
do
    printf '\n[%s]\n' "$lesson_file"
    cat "$lesson_cg_dir/$lesson_file"
done
```

Nếu một file không tồn tại hoặc không đọc được, giữ thông báo lỗi và kiểm tra môi trường/controller/vòng đời. Không thay lỗi đọc bằng số 0.

### Bổ sung thông tin phạm vi

Nếu các file có trên máy:

```bash
cat "$lesson_cg_dir/memory.events.local"
cat "$lesson_cg_dir/cgroup.events"
cat "$lesson_cg_dir/cgroup.procs"
```

`cgroup.procs` là tiến trình tại cấp đó, không phải một danh sách đệ quy đầy đủ mọi tiến trình con trong toàn nhánh. Với service có delegation/cgroup con, cần quan sát cây tương ứng.

Một dòng PID xuất hiện trong lần đọc không bảo đảm tiến trình vẫn sống ở lệnh kế tiếp. Đây là hệ thống đang chạy, không phải một snapshot giao dịch nguyên tử.

### Lấy mẫu lặp có thời gian

Một phép lấy mẫu ngắn chỉ đọc, trong cùng shell đã chọn đúng unit và cgroup:

```bash
for lesson_sample in 1 2 3
do
    printf '\n=== Mẫu %s ===\n' "$lesson_sample"
    date --iso-8601=ns
    systemctl show "$lesson_unit" \
      --property=ActiveState,SubState,MainPID,ControlGroup,InvocationID
    stat -Lc 'inode=%i path=%n' -- "$lesson_cg_dir"

    for lesson_file in memory.current memory.high memory.max memory.events
    do
        printf '[%s]\n' "$lesson_file"
        cat "$lesson_cg_dir/$lesson_file"
    done

    if [ "$lesson_sample" -lt 3 ]; then
        sleep 5
    fi
done
```

Vòng lặp này không tự theo một service đã chuyển sang cgroup khác. Nếu ControlGroup thay đổi, thư mục mất, inode thay đổi hoặc InvocationID chuyển sang lần chạy mới, tách chuỗi quan sát và xác minh lại trước khi tính delta.

Nếu unit restart nhưng cgroup còn được tái sử dụng, counter có thể vẫn tồn tại. Vì vậy không nói “restart luôn reset counter”. Nếu cgroup bị xóa rồi tạo lại với cùng tên đường dẫn, dữ liệu mới không phải phần tiếp nối mặc định của cgroup cũ.

### Bộ nhận diện cần giữ cùng dữ liệu

| Thông tin | Mục đích |
|---|---|
| Tên máy/môi trường được phép ghi nhận | Tránh trộn hai host |
| Boot ID | Phân biệt các phiên boot |
| Timestamp có múi giờ | Đối chiếu log và khoảng sự cố |
| Unit và ControlGroup | Xác định workload/phạm vi |
| Inode của thư mục cgroup | Dấu hiệu hỗ trợ nhận biết tạo lại trong cùng bối cảnh |
| InvocationID và PID hiện tại | Đối chiếu lần chạy của service |
| Giá trị high/max tại từng mẫu | Phát hiện thay đổi chính sách trong lúc đo |

Không có một trường đơn lẻ nào thay thế tất cả các trường khác. Chẳng hạn đường dẫn giống nhau có thể được tạo lại, PID có thể tái sử dụng và một lần restart không luôn tương ứng một cgroup mới.

### Các lần đọc không đồng thời tuyệt đối

Lệnh `cat` từng file xảy ra nối tiếp. Trong lúc đó, tiến trình vẫn cấp phát, giải phóng và có thể gặp sự kiện.

Nếu đọc current trước một lần kill rồi đọc events sau lần kill, hai giá trị không đại diện đúng cùng một thời điểm. Với sự cố ngắn, tăng khả năng quan sát bằng chuỗi mẫu phù hợp và log; không diễn giải mọi mối tương quan ở mức từng mili giây từ một khối lệnh đọc tuần tự.

Không cần lấy mẫu cực nhanh gây thêm tải cho máy đang gặp sự cố. Chọn tần suất phù hợp với độ dài sự cố và công cụ giám sát đã có.

## 9. Đối chiếu cấu hình systemd với giá trị runtime

Systemd cung cấp các thuộc tính tương ứng cho quản trị service. Đọc cấu hình và trạng thái đã tải:

```bash
systemctl show "$lesson_unit" \
  --property=MemoryAccounting,MemoryCurrent,MemoryHigh,MemoryMax,MemorySwapMax
systemctl cat "$lesson_unit"
```

`MemoryHigh=` và `MemoryMax=` liên quan hai file điều khiển tương ứng ở unified hierarchy. Systemd cho phép cách viết kích thước/`infinity`, trong khi file kernel biểu diễn giá trị theo giao diện cgroupfs. [Điều khiển bộ nhớ trong systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html#MemoryHigh=).

### Ba lớp cần đọc cùng nhau

| Lớp | Ví dụ | Câu hỏi |
|---|---|---|
| Nội dung cấu hình | Unit chính, drop-in | Dự định cấu hình đến từ đâu? |
| Thuộc tính manager đang giữ | Kết quả `systemctl show` | Manager đang hiểu unit thế nào? |
| Giao diện cgroup runtime | Các file dưới cgroup thực | Kernel đang áp dụng ở cấp này thế nào? |

Một file unit vừa được sửa nhưng chưa được manager nạp lại có thể khác trạng thái đã tải. Một thay đổi runtime hoặc cấu hình từ hệ thống điều phối có thể không chỉ nằm trong một file người quản trị vừa mở.

Trong bài chẩn đoán này, ghi nhận sự khác biệt trước. Không tự chạy daemon-reload hoặc restart chỉ để làm ba lớp “giống nhau”, vì đó đã là thay đổi vận hành và có thể làm mất ngữ cảnh đang cần điều tra.

### Giới hạn hiệu lực và tổ tiên

Một số phiên bản systemd có thuộc tính như `EffectiveMemoryHigh` và `EffectiveMemoryMax`. Khi có, chúng hỗ trợ nhìn cấu hình hiệu lực từ hệ thống quản lý; vẫn cần hiểu các ngưỡng cha và tải dùng chung.

Có thể đọc riêng nếu phiên bản hỗ trợ:

```bash
systemctl show "$lesson_unit" \
  --property=EffectiveMemoryHigh,EffectiveMemoryMax
```

Nếu không có thuộc tính, không diễn giải phần thiếu thành “không giới hạn”. Quay về đọc cây cgroup và tài liệu đúng phiên bản.

Giá trị hiệu lực cũng không phải cam kết lượng RAM ứng dụng chắc chắn cấp phát thêm được: ngân sách dùng chung và tình trạng bộ nhớ thay đổi liên tục.

### Chính sách của service sau khi có OOM

Đọc thêm khi điều tra tiến trình bị kết thúc:

```bash
systemctl show "$lesson_unit" \
  --property=Result,ExecMainCode,ExecMainStatus,OOMPolicy,Restart,NRestarts
```

`OOMPolicy=` ảnh hưởng cách systemd phản ứng khi có OOM kill trong unit; `Restart=` ảnh hưởng việc khởi động lại theo chính sách. Đừng suy ra rằng một worker bị kill luôn làm toàn unit dừng theo cùng cách. [Chính sách OOM của service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#OOMPolicy=).

Nếu service đã tự restart, trạng thái hiện tại có thể là `active` và current thấp. Bằng chứng sự cố có thể nằm ở log và mẫu trước restart; không xóa kết luận về sự cố chỉ vì `systemctl status` hiện xanh.

## 10. Đọc cha và các nhánh liên quan

Từ đường dẫn thực tế đã xác minh, xác định cha và đọc file có ở cấp đó. Với ví dụ `/apps.slice/example-api.service`, cha là `/sys/fs/cgroup/apps.slice`.

Không luôn mặc định cha là `system.slice`. Tên slice, cgroup delegation và nhánh user service có thể khác.

Ví dụ chỉ đọc cho cha đã xác định:

```bash
lesson_parent_dir='/sys/fs/cgroup/apps.slice'
date --iso-8601=ns
cat "$lesson_parent_dir/memory.current"
cat "$lesson_parent_dir/memory.high"
cat "$lesson_parent_dir/memory.max"
cat "$lesson_parent_dir/memory.events"
cat "$lesson_parent_dir/memory.events.local"
```

Nếu đường dẫn hoặc file không có, kiểm tra lại cây; không tạo chúng. Khi đi đến root cgroup, một số file memory không tồn tại theo thiết kế. Dừng việc đòi hỏi mọi cấp phải có cùng bộ file.

### Một lỗi cộng dồn dễ gặp

Giả sử cha có current 1.000 MiB và con đang điều tra có current 400 MiB. Không cộng thành 1.400 MiB rồi gọi đó là tổng nhánh, vì current của cha đã bao gồm phần hậu duệ thuộc accounting.

Tương tự, events phân cấp của cha có thể bao gồm sự kiện ở con. Cần đọc local và đặt các mức cạnh nhau, thay vì cộng mọi hàng đang thấy.

### Xem cgroup con khi service có nhiều nhánh

Một service có delegation có thể chứa nhiều cgroup con. Nếu current tăng hoặc counter tổng hợp thay đổi, xác định nhánh nào có biến động bằng phạm vi quan sát được phép.

Không chỉ theo MainPID rồi cho rằng mọi worker thuộc cùng cgroup lá. Cũng không di chuyển PID sang cgroup khác để “đo riêng”: thao tác ấy thay đổi ràng buộc và không cần cho quy trình đọc bằng chứng.

Mục tiêu là định vị cấp đang ghi nhận ràng buộc và workload bị ảnh hưởng, không chỉnh sửa cây trong lúc chưa hiểu hiện trạng.

## 11. Bổ sung thành phần bộ nhớ, áp lực và swap

Bốn dữ kiện chính giúp đặt câu hỏi đúng. Muốn biết vì sao current tăng và dịch vụ bị ảnh hưởng ra sao, cần thêm một số nguồn quan sát.

### memory.stat: loại dữ liệu nào đang tăng?

Nếu file có trên cgroup đã chọn:

```bash
cat "$lesson_cg_dir/memory.stat"
```

Đọc theo khóa như `anon`, `file`, các trường kernel/slab/sock mà phiên bản cung cấp. Chúng giúp phân biệt hướng điều tra: heap/anonymous, cache tệp, bộ nhớ kernel hoặc lưu lượng kết nối.

Không cộng mọi dòng trong `memory.stat` rồi yêu cầu tổng bằng current. Một số trường là thành phần của trường khác, một số là counter hoạt động; các giá trị cũng không được lấy như một snapshot nguyên tử với current.

Ví dụ hướng điều tra:

| Biến động nổi bật | Câu hỏi tiếp theo |
|---|---|
| `anon` tăng theo số request đang xử lý | Có giữ dữ liệu theo concurrency hoặc cache ứng dụng không? |
| `file` tăng trong lúc đọc/ghi dữ liệu | Tăng cache có phù hợp tải, có phải phần có thể thu hồi không? |
| Các phần kernel/sock tăng | Có nhiều kết nối, buffer hoặc cấu trúc quản lý không? |
| Current của service tăng nhưng MainPID ít thay đổi | Có worker hoặc cgroup con đang tăng không? |

Đây là hướng tìm nguyên nhân, chưa phải bằng chứng rò rỉ bộ nhớ. Một cache có chủ đích và một leak đều có thể làm mức dùng tăng; cần hiểu vòng đời dữ liệu và hành vi khi tải kết thúc.

### memory.pressure: mức dùng khác thời gian bị đình trệ

Nếu kernel cung cấp:

```bash
cat "$lesson_cg_dir/memory.pressure"
cat /proc/pressure/memory
```

PSI đo thời gian tác vụ bị đình trệ do tài nguyên. `some`, `full` và các cửa sổ `avg10/avg60/avg300` giúp đặt tác động của áp lực vào khoảng thời gian. Chúng không phải phần trăm byte bộ nhớ đã dùng. [Tài liệu PSI](https://docs.kernel.org/accounting/psi.html).

Đối chiếu PSI của service với toàn máy:

- Service có áp lực trong khi toàn máy nhẹ: cần xem ràng buộc cgroup và tải riêng.
- Toàn máy có áp lực kéo dài: cần mở rộng ra các workload khác và tài nguyên host.
- Counter high tăng cùng PSI và độ trễ: có cơ sở xem xét reclaim/throttling đang ảnh hưởng công việc.
- Current cao nhưng PSI thấp và độ trễ đạt yêu cầu: chưa có bằng chứng chỉ từ current để tuyên bố dịch vụ đang thiếu bộ nhớ theo nghĩa tác động.

Không áp một ngưỡng PSI duy nhất cho mọi ứng dụng. Một tác vụ batch chấp nhận chờ có mục tiêu khác một API tương tác.

### Swap là một ràng buộc riêng cần xem

Nếu được cung cấp:

```bash
cat "$lesson_cg_dir/memory.swap.current"
cat "$lesson_cg_dir/memory.swap.max"
swapon --show=NAME,TYPE,SIZE,USED,PRIO
free -h
```

Không xem memory.max là một phép cộng đơn giản “RAM cộng tất cả swap của host”. Swap của cgroup có giao diện giới hạn riêng; việc host còn swap không bảo đảm dịch vụ được phép hoặc có thể sử dụng phần đó.

Nếu swap bị giới hạn ở service hoặc cha, thêm một swapfile toàn máy chưa tự gỡ ràng buộc. Nếu workload cần các trang nóng thường xuyên, nhiều swap hơn cũng có thể không đáp ứng mục tiêu độ trễ.

Các lớp nén như zram/zswap cần được ghi nhận khi có. Không dùng “SwapTotal tăng” làm bằng chứng đã xử lý xong nguyên nhân của một memcg OOM.

## 12. Ghép log với counter và vòng đời service

### Xem đúng boot và khoảng sự cố

Với unit thực tế đã chọn, ví dụ đọc 15 phút gần nhất của boot hiện tại:

```bash
sudo journalctl -u "$lesson_unit" -b --since "-15 min" \
  -o short-iso-precise --no-pager
sudo journalctl -k -b --since "-15 min" \
  -o short-iso-precise --no-pager
```

Nếu sự cố thuộc boot trước, chọn boot tương ứng thay vì tiếp tục dùng `-b` hiện tại. Nếu đã có timestamp cụ thể, đặt `--since` và `--until` bao quanh sự cố, cùng cách hiểu múi giờ với dữ liệu lấy mẫu.

`journalctl` hỗ trợ lọc theo boot, unit và thời gian. Kết quả còn phụ thuộc journal được giữ lại và quyền đọc; không có dòng khớp chưa đủ để khẳng định sự kiện chưa từng xảy ra. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Đừng chỉ xem log gắn với service rồi bỏ qua log kernel. Thông báo chọn nạn nhân OOM có thể nằm ở kernel journal với thông tin phạm vi khác.

### Cần trích những gì từ một thông báo OOM?

Định dạng thay đổi theo kernel, nhưng các dữ kiện cần giữ gồm:

- Thời điểm và boot.
- Dấu hiệu phạm vi ràng buộc: memcg hay toàn hệ thống.
- Cgroup được nêu là nơi OOM/ràng buộc.
- PID, tên tiến trình và cgroup của nạn nhân nếu log cung cấp.
- Liên hệ với lần chạy service và các counter trước/sau.

Cgroup nơi phát sinh ràng buộc và cgroup của nạn nhân có thể không là cùng một đường dẫn lá. Đó là lý do không lấy riêng `oom_kill` của service để kết luận max của service đã gây OOM.

Khi chia sẻ log, chỉ gửi phần cần thiết và xử lý thông tin nhạy cảm theo quy định của môi trường. Vẫn giữ đủ bối cảnh để đánh giá nguyên nhân, không cắt bỏ dòng mô tả phạm vi ràng buộc.

### SIGKILL không chỉ có một nguồn

Một tiến trình kết thúc vì signal 9 có thể do nhiều cơ chế. Tương tự, mã thoát 137 thường được wrapper/shell dùng để biểu diễn một tiến trình bị signal 9, nhưng riêng con số đó không xác định ai gửi tín hiệu.

Cần phân biệt:

| Cơ chế có thể có | Bằng chứng cần tìm |
|---|---|
| Kernel OOM ở cgroup | Counter và log memcg, cgroup ràng buộc, nạn nhân |
| Kernel OOM toàn máy | Log phạm vi toàn hệ thống và tình trạng host |
| systemd-oomd | Log/chính sách của daemon và cgroup bị chọn |
| Người quản trị hoặc công cụ khác gửi kill | Nhật ký/audit/công cụ điều phối phù hợp |
| Cơ chế supervisor hoặc timeout | Log quản lý service, trạng thái/kết quả và cấu hình |

Không phải mọi cơ chế đều để lại cùng một tập counter memory.events.

### Kiểm tra systemd-oomd khi có dấu hiệu phù hợp

`systemd-oomd` là bộ quản lý OOM ở userspace, dùng PSI và cgroup v2 để có thể hành động trước OOM kernel. Nó có thể gửi SIGKILL cho cgroup được chọn theo chính sách. [Tài liệu systemd-oomd](https://www.freedesktop.org/software/systemd/man/latest/systemd-oomd.service.html).

Đọc trạng thái và log nếu máy có công cụ này:

```bash
systemctl status systemd-oomd.service --no-pager
sudo journalctl -u systemd-oomd.service -b --since "-15 min" \
  -o short-iso-precise --no-pager
```

Nếu `oomctl` được cài và được cấp quyền quan sát, nó hỗ trợ xem cgroup đang được theo dõi. Việc daemon đang chạy không tự chứng minh nó đã chọn service; cần log/chính sách ở đúng khoảng sự cố.

Không dùng `oom_kill = 0` làm lý do bỏ qua nhánh điều tra userspace. Cũng không tắt daemon để “kiểm tra” trên máy đang gặp áp lực khi chưa có kế hoạch vận hành.

## 13. Ma trận đối chiếu để chọn bước tiếp theo

Các hàng dưới là mẫu lập luận, không phải bộ quy tắc tự động kết luận.

| Dữ kiện quan sát | Diễn giải có cơ sở | Việc còn cần kiểm tra |
|---|---|---|
| Current có lúc vượt high, delta high tăng, max/oom_kill không tăng | Có thêm sự kiện high trong khoảng đo | PSI, độ trễ, ngưỡng cha và thành phần bộ nhớ |
| Delta max tăng, oom/oom_kill không tăng | Có hoạt động gần ranh giới max, chưa có kernel kill mới được counter đó ghi | Thu hồi có giải quyết được không, log lỗi ứng dụng |
| Delta oom và oom_kill tăng, log xác định memcg OOM liên quan | Có bằng chứng OOM/kill trong ngữ cảnh đã xác định | Cấp ràng buộc, nạn nhân, tải và nguyên nhân tăng |
| Current thấp sau sự cố, oom_kill tích lũy dương | Có lịch sử kill trong vòng đời nhưng thời điểm chưa đủ rõ | Mẫu trước/sau, log, restart và nhận diện cgroup |
| Service chưa gần max riêng, cha gần giới hạn và có sự kiện local mới | Cần ưu tiên điều tra ràng buộc dùng chung ở cha | Nhánh đóng góp tải và log phạm vi OOM |
| Kernel counter không tăng nhưng log oomd ghi chọn nhánh | Có dấu hiệu hành động userspace | Chính sách theo dõi và trạng thái workload sau đó |
| Current tăng, không có sự kiện mới, độ trễ bình thường | Chưa đủ bằng chứng về thiếu bộ nhớ gây tác động | Xu hướng dài hơn, tập làm việc và ngân sách |
| File mất hoặc counter giảm đột ngột | Chuỗi dữ liệu có thể đã đổi vòng đời/phạm vi | Boot, path, inode, InvocationID và collector |

### Thứ tự một lượt điều tra có giới hạn

1. Xác định thời điểm, triệu chứng và unit cần xem.
2. Xác nhận cgroup v2, mount và góc nhìn.
3. Ghi unit, ControlGroup, boot/lần chạy.
4. Đọc current/high/max/events, không thay cấu hình.
5. Lấy thêm mẫu để tính delta.
6. Đọc cha và các nhánh liên quan khi cần.
7. Ghép memory.stat, PSI, swap và độ trễ công việc.
8. Ghép log kernel/service/oomd theo cùng khoảng.
9. Viết kết luận về cơ chế, phạm vi và mức chắc chắn.
10. Chọn thay đổi có mục tiêu và kế hoạch đánh giá riêng.

Nếu dịch vụ liên tục restart, ưu tiên giữ bằng chứng qua log/giám sát hiện có. Không restart thêm chỉ để làm cho lần lấy mẫu mới gọn hơn.

## 14. Từ chẩn đoán đến quyết định xử lý

### Khi ngưỡng high đang tác động

Nếu có delta high, PSI/độ trễ tăng và tải bình thường cần hơn ngưỡng đang đặt, xem lại sự phù hợp của ngân sách. Có thể cần giảm concurrency, giảm cache ứng dụng hoặc điều chỉnh phân bổ sau khi đã kiểm tra host/cha.

Không dùng “high counter càng thấp càng tốt” làm mục tiêu duy nhất. Cơ chế high có thể là một phần chính sách điều tiết có chủ đích; mục tiêu là tác động lên workload có chấp nhận được hay không.

### Khi chạm max nhưng chưa có kill

Đừng đợi tới một tiến trình bị kill mới coi đây là dấu hiệu đáng điều tra. Việc thu hồi lặp lại và lỗi cấp phát ở ứng dụng có thể ảnh hưởng công việc trước đó.

Mặt khác, không báo đã có OOM kill nếu mới có delta max. Giữ ngôn ngữ kết luận theo bằng chứng.

### Khi có OOM đã được xác định

Xác định ràng buộc ở service hay cha, rồi xem nguyên nhân dùng bộ nhớ: tăng tải, cấu hình quá chật, cache, leak hoặc một thay đổi phiên bản ứng dụng.

Tăng max có thể là một quyết định khi có ngân sách và mục tiêu rõ, nhưng không tạo RAM mới cho host. Tăng max của con cũng không nới max của cha.

### Những thao tác không dùng làm bước đọc bằng chứng

- Ghi thử số mới vào `memory.high` hoặc `memory.max`.
- Đặt các giới hạn thành vô hạn trước khi biết ai đặt chúng.
- Ghi vào `memory.reclaim` để “xem có đỡ không”.
- Drop cache toàn máy để làm current giảm.
- Di chuyển PID sang cgroup khác.
- Reset/restart dịch vụ chỉ để xóa dấu vết sự cố.
- Tạo tải hết RAM để buộc sinh một lần OOM.

Các thao tác này thay đổi trạng thái hoặc hành vi; nếu cần, chúng phải thuộc một kế hoạch xử lý/thử nghiệm riêng có phạm vi phù hợp.

## 15. Thực hành quan sát chỉ đọc

### Phần A: Thu thập trên một dịch vụ được phép quan sát

Chọn một service đang chạy trong máy ảo Ubuntu hoặc một môi trường bạn được cấp quyền đọc. Không tạo tải bất thường.

Yêu cầu thực hiện:

1. Xác nhận cgroup v2 và góc nhìn mount.
2. Lấy unit, ControlGroup, InvocationID và PID hiện tại.
3. Xác nhận đường dẫn cgroup có thật.
4. Thu ba mẫu cách nhau khoảng 5 giây theo mục 8.
5. Ghi current/high/max và các trường events có sẵn.
6. Đọc cha theo phạm vi được phép.
7. Đọc PSI, swap và memory.stat nếu được cung cấp.
8. Đọc log bao quanh khoảng mẫu.
9. Nêu những counter đã tăng, những counter không tăng và giới hạn của phép quan sát.

Nếu không có sự kiện mới, kết quả vẫn hợp lệ: bài đang luyện cách thu thập và diễn giải, không yêu cầu tạo OOM.

Nếu service dừng hoặc cgroup đổi giữa các mẫu, đánh dấu chuỗi bị gián đoạn. Không sửa dịch vụ để tiếp tục bằng mọi giá; có thể chuyển sang dữ liệu giả định ở các tình huống bên dưới.

### Mẫu bảng ghi kết quả

| Thời điểm | Boot/lần chạy/cgroup | Current | High | Max | Events đã đọc |
|---|---|---:|---:|---:|---|
| T0 | Định danh quan sát | Byte hoặc MiB | Số hoặc max | Số hoặc max | Các cặp khóa–giá trị |
| T1 | Định danh quan sát | Byte hoặc MiB | Số hoặc max | Số hoặc max | Các cặp khóa–giá trị |
| T2 | Định danh quan sát | Byte hoặc MiB | Số hoặc max | Số hoặc max | Các cặp khóa–giá trị |

Ghi cách đổi đơn vị: 1 MiB = 1.048.576 byte. Nếu lấy số đã làm tròn từ dashboard, không yêu cầu nó khớp từng byte với một lần cat khác thời điểm.

## 16. Tình huống phân tích

Các dữ kiện dưới đây là **giả định phục vụ học tập**. Các ca độc lập; không cộng counter hoặc dung lượng giữa các ca. Hãy trả lời trước khi đọc phần tự đối chiếu.

### Ca A: Chậm nhưng chưa có kill mới

Một service API có high 512 MiB và max 1.024 MiB. Ba mẫu cùng boot, cùng cgroup/inode và cùng lần chạy:

| Thời điểm | Current | high counter | max counter | oom | oom_kill |
|---|---:|---:|---:|---:|---:|
| 10:00:00 | 480 MiB | 120 | 0 | 0 | 0 |
| 10:00:10 | 570 MiB | 168 | 0 | 0 | 0 |
| 10:00:20 | 490 MiB | 210 | 0 | 0 | 0 |

Trong cùng giai đoạn, độ trễ p95 tăng từ 100 ms lên 800 ms ở mẫu giữa. PSI memory của service tăng trong khoảng chậm. Chưa có log kernel OOM trong dữ liệu được cung cấp. Chưa có dữ liệu đầy đủ về I/O và khóa của ứng dụng.

Yêu cầu:

1. Current 570 MiB có làm bộ số liệu không hợp lệ không?
2. Tính delta high cho từng khoảng và cả 20 giây.
3. Có bằng chứng kernel kill mới từ các counter này không?
4. Viết một kết luận có cơ sở mà không quy toàn bộ độ trễ cho một nguyên nhân.
5. Đề xuất hai nguồn dữ liệu cần xem thêm.

### Ca B: Current giảm sau một worker bị kết thúc

Một service có nhiều worker. Trong ca này, chính sách được ghi nhận là `OOMPolicy=continue` và PID chính còn sống. Cgroup giữ nguyên, không được tạo lại.

Cấu hình tại service:

```text
memory.high = 768 MiB
memory.max  = 1024 MiB
```

Hai mẫu:

| Thời điểm | Current | high counter | max counter | oom | oom_kill |
|---|---:|---:|---:|---:|---:|
| 11:00:00 | 1.000 MiB | 600 | 12 | 0 | 0 |
| 11:00:10 | 260 MiB | 650 | 35 | 1 | 1 |

Hồ sơ log giả định xác định:

- Kernel ghi một memcg OOM trong khoảng hai mẫu.
- Cgroup ràng buộc được nêu là chính service.
- Nạn nhân là worker của service, không phải PID chính.
- Host còn khoảng 6 GiB available ở mẫu gần sự kiện.
- Service vẫn active sau đó nhưng mất một worker.

Yêu cầu:

1. Tính delta max, oom và oom_kill.
2. Có phải 23 sự kiện max đồng nghĩa 23 worker bị kill không?
3. Current 260 MiB sau sự kiện có phủ nhận thiếu bộ nhớ trước đó không?
4. Host còn available có làm kết luận memcg OOM mâu thuẫn không?
5. Chỉ ra phạm vi nguyên nhân đã có bằng chứng và phần nguyên nhân gốc còn cần điều tra.

### Ca C: Ràng buộc ở cha, nạn nhân ở con

Cây cgroup:

```text
/apps.slice
├── example-api.service
└── example-worker.service
```

Ở service API, high và max cục bộ đều là `max`. Current của API quanh 300 MiB. Tại `apps.slice`, high là 1.200 MiB, max là 1.400 MiB và current gần sự kiện là 1.380 MiB.

Trong ca này dùng hành vi tổng hợp mặc định, không bật mount option `memory_localevents`. Hai mẫu cùng vòng đời:

| Nguồn counter | Trước sự kiện | Sau sự kiện |
|---|---|---|
| Parent `memory.events.local`: max | 5 | 21 |
| Parent `memory.events.local`: oom | 0 | 1 |
| Parent `memory.events.local`: oom_kill | 0 | 0 |
| API `memory.events.local`: max | 0 | 0 |
| API `memory.events.local`: oom | 0 | 0 |
| API `memory.events.local`: oom_kill | 0 | 1 |
| Parent `memory.events`: oom_kill | 0 | 1 |

Hồ sơ log giả định nêu cgroup ràng buộc là `/apps.slice` và nạn nhân là một tiến trình thuộc API.

Yêu cầu:

1. Có thể chỉ đọc max cục bộ của API rồi kết luận không có giới hạn liên quan không?
2. Vì sao có thể thấy oom tại cha và oom_kill tại con?
3. Counter phân cấp của cha có được cộng thêm với counter con để thành hai lần kill không?
4. Tăng max cục bộ của API có tự gỡ giới hạn của cha không?
5. Cần điều tra thêm đóng góp tải của những nhánh nào?

### Ca D: Counter “giảm” sau khi service được tạo lại

Hai mẫu có cùng tên unit và cùng chuỗi ControlGroup, nhưng:

| Trường | T0 | T1 |
|---|---|---|
| Boot ID | Giữ nguyên | Giữ nguyên |
| Inode thư mục cgroup | 4310 | 7850 |
| InvocationID | Lần chạy A | Lần chạy B |
| high counter | 9.000 | 3 |
| oom_kill | 2 | 0 |
| Current | 700 MiB | 120 MiB |

Log cho thấy service đã dừng và được khởi động lại giữa hai mẫu.

Yêu cầu:

1. Có được tính delta high = −8.997 và gọi là “phục hồi bộ nhớ” không?
2. Tại sao cùng đường dẫn chưa đủ?
3. Nên chia dữ liệu thành những chuỗi nào?
4. Sự kiện cũ còn cần tìm ở đâu nếu cgroup cũ không còn?

### Ca E: SIGKILL nhưng kernel OOM counter không tăng

Trong một khoảng 30 giây, các counter high/max/oom/oom_kill của service không tăng. Một lần chạy service kết thúc vì SIGKILL.

Log `systemd-oomd` trong ca giả định ghi rõ đã chọn cgroup của service theo chính sách áp lực bộ nhớ. Không có bằng chứng kernel OOM mới trong các dữ liệu được cung cấp.

Yêu cầu:

1. Có được kết luận không có vấn đề bộ nhớ chỉ vì oom_kill không tăng không?
2. Cơ chế nào đang được dữ liệu hỗ trợ?
3. Vì sao không gọi đây là bằng chứng chạm memory.max cục bộ?
4. Cần xem chính sách ở service hay chỉ ở một cấp duy nhất?
5. Có nên tắt oomd ngay như một bước xác minh không?

## 17. Tự đối chiếu các tình huống

### Ca A

Current 570 MiB cao hơn high 512 MiB là điều có thể xảy ra; high không phải trần không thể vượt.

```text
10:00:00 → 10:00:10: delta high = 168 - 120 = 48
10:00:10 → 10:00:20: delta high = 210 - 168 = 42
Cả 20 giây:          delta high = 210 - 120 = 90
```

Các trường max/oom/oom_kill không tăng trong bộ mẫu. Chưa có bằng chứng kernel kill mới từ những counter này. Counter high vẫn có thể tăng trong khoảng mà mẫu cuối đã dưới ngưỡng, vì nó tích lũy các lần xảy ra giữa những lần đọc.

Kết luận phù hợp:

> Trong 20 giây quan sát, cùng cgroup có thêm 90 sự kiện high. Giai đoạn này trùng tăng PSI và độ trễ, hỗ trợ việc reclaim/throttling đang ảnh hưởng service. Chưa đủ dữ liệu để quy toàn bộ độ trễ cho high; chưa ghi nhận tăng max/oom/oom_kill trong bộ mẫu.

Cần xem memory.stat, giới hạn/hoạt động cha và số liệu CPU/I/O/ứng dụng để thu hẹp nguyên nhân.

### Ca B

```text
delta max      = 35 - 12 = 23
delta oom      = 1 - 0   = 1
delta oom_kill = 1 - 0   = 1
```

Có bằng chứng một tiến trình bị kernel OOM kill trong khoảng, cùng log xác định memcg và nạn nhân. Hai mươi ba sự kiện max không phải 23 lần kill.

Current thấp sau sự kiện phù hợp với việc một worker đã bị kết thúc, nhưng riêng số thấp không xác định được nguyên nhân; ở đây log và counter bổ sung phần còn thiếu.

Host còn available không mâu thuẫn: ràng buộc cgroup riêng có thể được thực thi trước khi toàn host cạn bộ nhớ.

Đã có bằng chứng về cơ chế và phạm vi OOM. Chưa biết nguyên nhân gốc khiến workload vượt ngân sách là leak, concurrency, tập dữ liệu lớn, cấu hình quá chật hay một thay đổi khác. Cần phân tích tải và thành phần bộ nhớ trước khi chọn sửa.

### Ca C

API không có giới hạn hữu hạn cục bộ ở hai file, nhưng vẫn thuộc nhánh chịu giới hạn cha. Điều đó đủ để bác bỏ kết luận “không có giới hạn liên quan”.

Trong bộ dữ kiện, cấp cha ghi nhận chạm max/OOM, còn counter kill ở API ghi nhận tiến trình nạn nhân thuộc API. Cần phân biệt **phạm vi ràng buộc** với **vị trí tiến trình bị chọn**.

Parent memory.events đã tổng hợp kill từ nhánh con theo giả định của ca. Cộng thêm counter API sẽ tính trùng cùng nạn nhân.

Tăng giới hạn riêng của API không nới max của apps.slice. Phải xem dùng chung của API, worker và các phần khác thuộc nhánh cha, cùng ngân sách host. Không mặc định nhánh có nạn nhân là nhánh duy nhất gây tăng bộ nhớ.

### Ca D

Không tính một delta xuyên qua hai vòng đời rồi gán ý nghĩa cải thiện. Inode và InvocationID đã đổi, log xác nhận có dừng/khởi động lại; cần tách chuỗi trước và sau.

Tên đường dẫn là nơi cgroup được trình bày, không phải bảo đảm đối tượng cgroup bất biến qua thời gian. Counter bằng 0 của đối tượng mới không phủ nhận sự kiện của đối tượng cũ.

Dùng log, dữ liệu giám sát đã lưu và mẫu của lần chạy A để điều tra sự kiện cũ. Không thể đọc lại đối tượng cgroup cũ đã bị xóa bằng cách tạo một thư mục cùng tên.

### Ca E

Bằng chứng đang hỗ trợ hành động của systemd-oomd ở userspace. Kernel OOM counter không tăng không loại trừ tác động của chính sách áp lực bộ nhớ.

Không đủ bằng chứng cho kết luận chạm max cục bộ. Cần xem cgroup được theo dõi, chính sách của các cấp liên quan và PSI/log cùng thời gian; chính sách ở cha có thể ảnh hưởng việc chọn hậu duệ.

Không tắt daemon như một thao tác đọc. Nếu chính sách cần chỉnh, quyết định ấy thuộc kế hoạch vận hành riêng sau khi đã hiểu cơ chế và tác động.

## 18. Câu hỏi củng cố

1. Current là giới hạn hay mức dùng?
2. Memory.high có trực tiếp gọi OOM killer khi vượt ngưỡng không?
3. Có sự kiện max mới có đồng nghĩa có kill mới không?
4. Vì sao current thấp sau sự cố chưa đủ để bác bỏ OOM?
5. Đọc một memory.events có counter dương có xác định được sự kiện xảy ra trong một phút vừa qua không?
6. Vì sao phải đọc events theo khóa?
7. Memory.events.local giúp giải quyết câu hỏi nào?
8. Max cục bộ bằng `max` có loại trừ giới hạn cha không?
9. Vì sao không cộng current của cha và con để tính tổng nhánh?
10. Tại sao cần InvocationID và inode hỗ trợ nhận diện?
11. MemoryCurrent của unit có phải luôn bằng RSS của MainPID không?
12. Mã thoát 137 có tự chứng minh kernel OOM không?
13. Vì sao host còn swap chưa bảo đảm service được dùng swap?
14. Khi file memory.current biến mất giữa hai lần đọc, bước tiếp theo là gì?

### Đáp án ngắn

1. Là mức dùng được controller tính ở thời điểm đọc.
2. Không; high gây reclaim/throttling theo cơ chế tương ứng.
3. Không; thu hồi có thể xử lý được trước khi có kill.
4. Vì bộ nhớ có thể đã được giải phóng do tiến trình thoát, kill hoặc thu hồi.
5. Không; cần mẫu trước/sau hoặc nguồn thời gian khác.
6. Vì trường có thể bổ sung, không được giả định vị trí dòng cố định.
7. Phân biệt sự kiện ghi tại cấp đó với phần tổng hợp từ hậu duệ.
8. Không; cần kiểm tra toàn đường đi và host.
9. Vì current của cha đã bao gồm hậu duệ trong phạm vi accounting.
10. Để phát hiện đổi lần chạy/đổi đối tượng và tránh nối counter sai vòng đời.
11. Không; unit có thể có worker, con và các loại bộ nhớ khác.
12. Không; cần xác định nguồn SIGKILL và log liên quan.
13. Vì có giới hạn swap riêng, giới hạn cha và điều kiện workload.
14. Kiểm tra vòng đời/cgroup của service; không tạo file hoặc thay lỗi bằng 0.

## 19. Viết một báo cáo chẩn đoán có thể hành động

Báo cáo nên đủ để một người khác hiểu kết luận mà không phải đoán bạn đã đọc file ở đâu.

Có thể dùng cấu trúc ngắn sau:

```text
Phạm vi:
  Host/boot:
  Unit/lần chạy:
  ControlGroup và góc nhìn mount:
  Khoảng thời gian:

Hiện trạng:
  Current và xu hướng:
  High/max cục bộ:
  Giới hạn cha liên quan:
  Delta events trong cùng vòng đời:
  PSI, swap và thành phần bộ nhớ:

Tác động:
  Độ trễ/lỗi/tiến trình bị kết thúc:
  Log xác định cơ chế và phạm vi:

Kết luận:
  Điều đã xác nhận:
  Giả thuyết còn cần kiểm tra:
  Bằng chứng còn thiếu:

Bước xử lý được đề xuất:
  Thay đổi có mục tiêu:
  Cách đánh giá:
  Điều kiện hoàn tác:
```

Không ghi “đã hết bộ nhớ” khi bằng chứng chỉ là current cao. Có thể ghi cụ thể hơn: đã có sự kiện high mới, đã chạm max mới, đã có kernel OOM kill được log xác định, hoặc đã có hành động oomd được log xác nhận.

Sau một thay đổi được thực hiện theo quy trình quản trị, lặp lại phép quan sát trong cùng loại tải. Kết quả tốt cần thể hiện ở mục tiêu của dịch vụ và ngân sách của hệ thống; counter không tăng trong một khoảng không có tải chưa đủ để chứng minh vấn đề đã được giải quyết.

Các trang man và tài liệu kernel đúng phiên bản giúp đối chiếu những file/thuộc tính có trên máy. Bài chẩn đoán kết thúc ở một kết luận có phạm vi rõ và bước xử lý phù hợp, không ở việc mọi con số đã được làm cho thấp hơn.
