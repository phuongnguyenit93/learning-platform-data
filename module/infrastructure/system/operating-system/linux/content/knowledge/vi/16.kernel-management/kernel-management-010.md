# Cấu hình sysctl tạm thời, lâu dài và kiểm tra tác động

Một máy Ubuntu có thể hiển thị `vm.swappiness = 60` dù người quản trị vừa lưu `vm.swappiness = 40` trong một tệp. Cả hai quan sát đều có thể đúng: tệp mô tả điều muốn áp dụng, còn nhân đang giữ một giá trị khác. Ngược lại, chạy lệnh đổi thành công sang `40` cũng chưa chứng minh rằng máy sẽ giữ giá trị đó sau khi khởi động hoặc ứng dụng sẽ chạy tốt hơn.

Quản trị sysctl vì thế gồm ba việc liên quan: thay đổi đúng tham số trong đúng phạm vi, tổ chức nguồn cấu hình được nạp đúng lúc, và kiểm tra tác động bằng bằng chứng. Bài học này dùng Ubuntu làm môi trường minh họa cho quản trị máy trạm và máy chủ Linux. Các con số phục vụ giải thích quy trình, không phải bộ thông số tối ưu dùng chung.

## Mục tiêu và phạm vi thực hành

Sau bài học, bạn cần làm được các việc sau:

- Đọc một khóa sysctl và phân biệt giá trị đang chạy với nội dung cấu hình trên đĩa.
- Giải thích thời gian tồn tại của thay đổi tạm thời và cơ chế áp dụng cấu hình lâu dài.
- Chọn đúng lệnh đọc, áp dụng một tệp hoặc áp dụng toàn hệ thống.
- Xử lý xung đột thứ tự tệp, khác biệt bộ nạp, khóa chưa xuất hiện và phạm vi namespace.
- Chuẩn bị đo trước/sau, tiêu chí dừng và kế hoạch khôi phục giá trị đã ghi nhận.

Phần thực hành bắt buộc ở cuối bài chỉ đọc thông tin. Những khối có `sudo sysctl -w`, `sudo sysctl -p`, `sudo sysctl --system` hoặc lệnh sửa tệp là minh họa thao tác ghi; chỉ thực hiện trong máy thử nghiệm được phép thay đổi hoặc đợt bảo trì có kế hoạch. Đọc toàn bộ phần giải thích và hoàn tác trước khi dùng ví dụ ghi.

Không cần biên dịch lại kernel để thực hành đọc sysctl. Cũng không cần đổi GRUB, nạp thêm module, khởi động lại máy hoặc chạy chương trình gây áp lực bộ nhớ chỉ để hoàn thành bài.

## 1. Sysctl nằm ở đâu trong quản trị nhân Linux?

`sysctl` là giao diện dòng lệnh để đọc hoặc thay đổi các tham số nhân được xuất qua `/proc/sys`. Ví dụ, tên `vm.swappiness` tương ứng với `/proc/sys/vm/swappiness`. Tập khóa nhìn thấy phụ thuộc nhân và môi trường đang chạy. Một khóa tồn tại không đồng nghĩa khóa đó cho phép ghi. Xem [tài liệu kernel về giao diện /proc/sys](https://docs.kernel.org/admin-guide/sysctl/index.html).

Để chọn đúng cơ chế, hãy xác định đối tượng cần thay đổi:

| Cơ chế | Đối tượng thường gặp | Câu hỏi cần trả lời |
|---|---|---|
| Sysctl, `/proc/sys` | Tham số chạy của các phân hệ nhân | Khóa này có tồn tại và được phép đổi trong phạm vi hiện tại không? |
| Dòng lệnh kernel | Tùy chọn truyền khi khởi động nhân | Tham số có cần được thiết lập từ giai đoạn khởi động không? |
| Tham số module, thường thấy dưới `/sys/module` | Hành vi của module cụ thể | Module đã nạp chưa, tham số có cho đổi sau khi nạp không? |
| Các giao diện khác trong sysfs | Thiết bị, trình điều khiển, thuộc tính phân hệ | Tài liệu của thiết bị quy định đường dẫn và giá trị nào? |
| Cgroup | Tài nguyên và chính sách cho nhóm tiến trình | Giới hạn áp dụng cho nhóm nào, do thành phần nào quản lý? |
| Cấu hình ứng dụng | Kết nối, luồng, cache, hàng đợi của ứng dụng | Giới hạn đang nằm trong ứng dụng hay trong hệ điều hành? |

Bảng này giúp tránh một suy luận phổ biến: thấy ứng dụng thiếu tài nguyên rồi tìm bất kỳ khóa sysctl nào có tên gần giống để tăng. Một giới hạn của dịch vụ, cgroup hoặc phần mềm có thể vẫn giữ nguyên dù thay đổi tham số nhân thành công.

Ví dụ, nếu ứng dụng đã chạm giới hạn riêng của nó, đổi một giới hạn toàn hệ thống chưa chắc thay đổi được số tài nguyên ứng dụng sử dụng. Trước khi đề xuất sysctl, hãy mô tả đường đi của yêu cầu và vị trí quan sát được nghẽn. Tên khóa chỉ là điểm bắt đầu tra cứu, chưa phải bằng chứng về nguyên nhân.

### Ba lớp phải xác minh riêng

| Lớp | Bằng chứng điển hình | Kết luận được phép rút ra |
|---|---|---|
| Ý định cấu hình | Tệp được quản lý, nội dung và thứ tự áp dụng | Hệ thống được yêu cầu đặt giá trị nào qua nguồn đó |
| Trạng thái đang chạy | Đọc đúng khóa trong đúng máy/namespace | Giá trị tại thời điểm đọc là bao nhiêu |
| Hành vi công việc | Số liệu ứng dụng, lỗi, độ trễ, sử dụng tài nguyên | Trong điều kiện đã đo, thay đổi đi kèm kết quả gì |

Không dùng ảnh chụp tệp để thay cho bằng chứng runtime. Không dùng một lần readback đúng để thay cho đo tác động. Cũng không dùng một phép đo ứng dụng tốt lên để bỏ qua việc xác định cấu hình có tồn tại sau vòng đời vận hành hay không.

Một hồ sơ thay đổi có thể ghi rõ:

```text
Ý định: tệp do nhóm vận hành quản lý yêu cầu giá trị B.
Runtime: đọc lúc 10:05 trong máy thử nghiệm được giá trị B.
Hành vi: phép đo đã định trước chưa cho thấy cải thiện đáng tin cậy.
Kết luận: áp dụng runtime đã xác nhận; lợi ích chưa được chứng minh.
```

Đây là kết quả có giá trị. Người quản trị không cần biến mọi thay đổi đã chạy thành một tuyên bố “tối ưu thành công”.

## 2. Đọc một khóa trước khi nghĩ đến thay đổi

Bắt đầu bằng thông tin môi trường và một nhóm khóa đã biết mục đích:

```bash
uname -r
sysctl --version
sysctl kernel.ostype
sysctl kernel.osrelease
sysctl vm.swappiness
```

Nếu `vm.swappiness` không có hoặc bị chặn trong môi trường của bạn, ghi nhận lỗi và dừng phần liên quan đến khóa này. Không chuyển sang một khóa ghi được khác chỉ để có kết quả minh họa.

Hai cách đọc dưới đây phục vụ cùng một giá trị nhưng khác định dạng đầu ra:

```bash
sysctl vm.swappiness
sysctl -n vm.swappiness
```

Ví dụ đầu ra minh họa:

```text
$ sysctl vm.swappiness
vm.swappiness = 60

$ sysctl -n vm.swappiness
60
```

`-n` bỏ tên khóa khi in giá trị; nó không có nghĩa “không ghi” hay “chạy thử”. Dạng đối số `key=value` đã là yêu cầu ghi, kể cả khi không có `-w`. Bài học dùng `-w` ở ví dụ ghi để người đọc nhận ra ý định rõ ràng. Các ý nghĩa tùy chọn này được mô tả trong [sysctl(8)](https://man7.org/linux/man-pages/man8/sysctl.8.html).

Với khóa đơn giản trên, có thể đọc đường dẫn tương ứng:

```bash
cat /proc/sys/vm/swappiness
```

`/proc/sys` là giao diện với nhân, không phải thư mục chứa bản sao cấu hình cần chỉnh bằng trình soạn thảo. Đừng nhầm `cat /proc/sys/vm/swappiness` với đọc một tệp `.conf` trên đĩa.

### Đừng thay mọi dấu chấm bằng dấu gạch chéo một cách máy móc

Tên interface có thể chứa dấu chấm, chẳng hạn `enp3s0.200`. Khi dùng cú pháp cấu hình systemd, cách viết bằng dấu gạch chéo như `net/ipv4/conf/enp3s0.200/forwarding` giữ được dấu chấm trong tên interface. Dùng tài liệu bộ nạp để xác định cú pháp; tránh tự tách tên thành nhiều cấp sai. Quy tắc và ví dụ được nêu trong [sysctl.d của systemd](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html).

Trong vận hành, ghi cả tên khóa và phạm vi vào phiếu thay đổi. “Đã đặt forwarding” không đủ chính xác để người khác kiểm tra: còn thiếu giao thức, interface hoặc namespace, giá trị và thời điểm.

### Chỉ đọc các khóa đã hiểu

Không cần quét toàn bộ cây `/proc/sys` để tìm một tham số. Một số giao diện có hành vi đặc biệt ngay cả khi đọc; procps chủ động bỏ qua các mục có tác dụng phụ khi dùng `--all`. Vì vậy, bài thực hành dùng các khóa đích cụ thể thay cho vòng lặp `cat` mọi tệp. [sysctl(8)](https://man7.org/linux/man-pages/man8/sysctl.8.html).

Khi cần khảo sát rộng hơn, đặt câu hỏi trước: phân hệ nào, triệu chứng nào và tài liệu nào giải thích giá trị? Một danh sách dài đầu ra không thay được việc chọn bằng chứng đúng.

## 3. Hiểu ví dụ vm.swappiness trước khi dùng con số

Trong tài liệu Linux hiện đại, `vm.swappiness` nhận giá trị từ `0` đến `200` và biểu đạt tương quan chi phí I/O giữa swap và paging đối với dữ liệu hệ thống tệp. Nó không phải phần trăm RAM phải sử dụng trước khi bắt đầu swap. Giá trị `0` không bảo đảm tuyệt đối không dùng swap; giá trị thấp hơn cũng không bảo đảm máy nhanh hơn. Cần đối chiếu tài liệu của kernel thực tế đang chạy. [Tài liệu kernel về swappiness](https://docs.kernel.org/admin-guide/sysctl/vm.html#swappiness).

Trong bài, `40` chỉ là giá trị giả định để trình bày thao tác. Không có kết luận rằng mọi máy Ubuntu nên đổi thành `40`. Một máy dùng swap trên thiết bị chậm, một máy có swap nén và một công việc có tập dữ liệu khác nhau có thể cần cách đánh giá khác nhau.

Khi đọc kết quả, tránh đồng nhất thay tham số với di chuyển tức thì các trang đang nằm trong swap. Cũng không kỳ vọng phép thử không có điều kiện bộ nhớ liên quan sẽ thể hiện rõ tác động của chính sách này.

Câu hỏi tốt để mở đầu là: “Triệu chứng nào khiến tôi nghi ngờ lựa chọn thu hồi bộ nhớ đang không phù hợp?” Sau đó xác định dữ liệu cần đo. Nếu chỉ có lý do “một bài trên mạng đề nghị giá trị nhỏ”, bạn chưa có cơ sở để thay đổi cấu hình máy phục vụ người dùng.

## 4. Thay đổi tạm thời: đọc, ghi, kiểm tra, khôi phục

Một thay đổi tạm thời nghĩa là thao tác đó không tạo nguồn cấu hình lâu dài. Nó không tự hết hiệu lực khi lệnh kết thúc, khi đóng terminal hoặc khi phiên SSH bị ngắt. Giá trị có thể tiếp tục tồn tại cho tới khi có tác nhân ghi lại, đối tượng liên quan được tạo lại, namespace bị hủy hoặc máy khởi động lại; vòng đời cụ thể tùy khóa.

Ví dụ dưới đây chỉ dành cho thử nghiệm đã được phép trên máy Ubuntu riêng. Các bước phải được thực hiện có quan sát, không dán toàn bộ rồi bỏ qua lỗi.

### Bước 1: ghi nhận giá trị nền thực tế

Đọc trước:

```bash
sysctl vm.swappiness
```

Ghi giá trị, thời điểm, máy và kernel vào ghi chép. Để dùng trong cùng phiên Bash, có thể lưu vào biến:

```bash
old_swappiness=$(sysctl -n vm.swappiness)
printf 'Gia tri truoc thay doi: %s\n' "$old_swappiness"
```

Chỉ tiếp tục khi lệnh đọc thành công và giá trị đã được kiểm tra. Biến shell không phải bản lưu bền: mất phiên thì có thể mất biến. Ghi giá trị quan sát được vào hồ sơ trước khi thao tác, nhất là khi đang bảo trì từ xa. Nếu khóa có tác nhân khác cùng quản lý, giải quyết quyền sở hữu thay đổi trước; một lần đọc không khóa các tác nhân đó lại.

Không gán sẵn `old_swappiness=60` vì nhìn thấy `60` trong ví dụ. Giá trị ban đầu của máy có thể là một giá trị khác và đã có lý do vận hành riêng.

### Bước 2: áp dụng đúng một thay đổi đã chọn

Lệnh ghi minh họa:

```bash
sudo sysctl -w vm.swappiness=40
```

Lệnh ghi vào trạng thái đang chạy; nó không tự thêm dòng vào `/etc/sysctl.d`. Sau khi chạy, đọc lại bằng một lệnh độc lập:

```bash
sysctl vm.swappiness
```

Đối chiếu cả lỗi lệnh ghi và giá trị đọc lại. Nếu lỗi, dừng để xác định trạng thái; không tự giả định rằng chưa có gì thay đổi trong cả tập thao tác liên quan.

Không dùng `sudo echo 40 > /proc/sys/vm/swappiness` làm mẫu thao tác: phần chuyển hướng `>` do shell hiện tại mở, nên quyền của `sudo echo` không tự cấp quyền cho phần mở tệp đó. Dùng `sudo sysctl -w` giúp thể hiện khóa và ý định trực tiếp hơn.

### Bước 3: quan sát theo kế hoạch đã chuẩn bị

Kiểm tra độ trễ, lỗi và chỉ số tài nguyên liên quan đến giả thuyết. Nếu công việc chưa đi vào điều kiện cần đánh giá, ghi “chưa đủ dữ kiện” thay vì suy ra “giá trị này không có tác dụng”.

Nếu chạm tiêu chí dừng, thực hiện phương án hoàn tác đã chuẩn bị. Không tiếp tục đổi thêm nhiều khóa trong lúc kết quả của khóa đầu tiên chưa rõ.

### Bước 4: trả lại đúng giá trị nền

Nếu vẫn ở đúng phiên Bash đã lưu giá trị nền và đã xác nhận biến đó, có thể sử dụng:

```bash
case "$old_swappiness" in
  ''|*[!0-9]*)
    printf '%s\n' 'Chua co gia tri nen hop le; dung va doi chieu ghi chep.'
    ;;
  *)
    sudo sysctl -w "vm.swappiness=$old_swappiness"
    ;;
esac
```

Đọc lại:

```bash
sysctl vm.swappiness
```

Đoạn kiểm tra trên chỉ ngăn dùng biến rỗng hoặc không phải chuỗi số; nó không xác thực nguồn gốc của biến. Người vận hành vẫn phải chắc rằng đây là giá trị đã đọc trước thay đổi, trên đúng máy, trong đúng phạm vi.

Nếu đã mất biến, dùng bản ghi nền đã lưu và kiểm tra lại tình huống hiện tại. Không tự lấy “mặc định trên Internet” thay cho cấu hình trước đó.

### Hoàn tác giá trị có giới hạn

Ghi lại giá trị cũ không quay ngược lịch sử hệ thống. Các quyết định đã thực hiện trong khoảng thử nghiệm vẫn đã xảy ra: dữ liệu đã được ghi, gói tin đã được xử lý, cache đã thay đổi hoặc kết nối đã bị ảnh hưởng. Với mỗi khóa, cần phân biệt “đặt lại tham số” và “khôi phục toàn bộ trạng thái dịch vụ”.

Do đó, lựa chọn môi trường thử nghiệm và phạm vi tác động là một phần của thiết kế phép thử. Không có lệnh hoàn tác chung nào khiến mọi thử nghiệm sysctl trở nên vô hại.

## 5. Cấu hình lâu dài là một nguồn sẽ được áp dụng lại

Muốn thay đổi được tái lập, cần lưu ý định ở nguồn mà cơ chế khởi động hoặc công cụ quản lý của máy thực sự sử dụng. Với cấu hình quản trị cục bộ trên hệ thống dùng systemd, một tệp riêng trong `/etc/sysctl.d/` thường giúp thể hiện rõ chủ sở hữu và mục đích.

Ví dụ thiết kế tệp `/etc/sysctl.d/70-lab-memory.conf`:

```conf
# Gia tri minh hoa cho phep thu da duoc danh gia.
# Chi giu lai khi ket qua do va pham vi ap dung da duoc chap nhan.
vm.swappiness = 40
```

Đây là nội dung đề xuất, chưa phải yêu cầu tạo tệp trong phần thực hành chỉ đọc. Nếu một thử nghiệm đã được phê duyệt để lưu lâu dài, có thể mở đúng đường dẫn bằng:

```bash
sudoedit /etc/sysctl.d/70-lab-memory.conf
```

Trước khi sửa, xác định tệp đã tồn tại hay chưa, ai quản lý nó và cách khôi phục nội dung cũ. Nếu tệp do công cụ quản lý cấu hình sinh ra, cập nhật ở nguồn quản lý tương ứng; sửa trực tiếp bản sinh có thể bị ghi đè trong chu kỳ tiếp theo.

Cú pháp cơ bản là `khóa = giá trị`, mỗi phép gán một dòng; dòng trống và dòng chú thích được bỏ qua. Tệp cấu hình không phải shell script: không thêm `sudo` hay `sysctl -w` vào trước phép gán. Xem [định dạng sysctl.conf của procps](https://man7.org/linux/man-pages/man5/sysctl.conf.5.html).

Không dùng khoảng thời gian “tệp đã lưu nhưng chưa áp dụng” để báo rằng runtime đã thay đổi. Ghi rõ trạng thái trung gian này trong phiếu vận hành. Khi ứng dụng đang gặp sự cố, sự nhập nhằng đó có thể làm người khác đi tìm nguyên nhân từ một giá trị thực tế chưa từng được nạp.

### Lưu tệp và áp dụng là hai hành động khác nhau

Để áp dụng riêng tệp minh họa bằng procps:

```bash
sudo sysctl -p /etc/sysctl.d/70-lab-memory.conf
```

Sau đó đọc đúng khóa:

```bash
sysctl vm.swappiness
```

Lệnh `-p` với đường dẫn chỉ nạp tệp đã chỉ định. Lệnh `sysctl -p` không kèm đường dẫn mặc định nạp `/etc/sysctl.conf`; nó không có nghĩa “nạp toàn bộ sysctl.d”. `sysctl --system` nạp tập cấu hình hệ thống theo quy tắc procps. Cả hai đều áp dụng thay đổi, không phải kiểm tra cú pháp không ghi. [sysctl(8)](https://man7.org/linux/man-pages/man8/sysctl.8.html).

Khi chọn một lệnh áp dụng, hãy trả lời: “Lệnh này có thể chạm những khóa nào ngoài khóa tôi đang kiểm tra?” Áp dụng một tệp có nhiều dòng vẫn có thể chạm nhiều phân hệ. Áp dụng toàn hệ thống có thể đưa nhiều cấu hình đang nằm trên đĩa vào runtime cùng lúc, dù chúng không thuộc thay đổi hiện tại.

Nạp một tệp rồi thấy giá trị đúng chỉ chứng minh đường áp dụng một tệp đã hoạt động tại thời điểm đó. Nó chưa kiểm tra các tệp khác, nguồn phát sinh sau đó hoặc trình tự khởi động.

## 6. Thứ tự ưu tiên: hai phép so sánh khác nhau

Trong cơ chế `sysctl.d` của systemd, trước hết chọn tệp theo ưu tiên thư mục khi có cùng tên tệp; sau đó xét thứ tự từ điển của tên các tệp hiệu lực. `/etc` được ưu tiên hơn `/run` và các thư mục dưới `/usr` cho trường hợp cùng tên. Với các tên khác nhau, phép gán cùng khóa nằm trong tệp có tên xếp sau có thể ghi đè phép gán trước. [Quy tắc ưu tiên sysctl.d](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html#Configuration%20Directories%20and%20Precedence).

Tách hai bước giúp tránh câu giải thích thiếu điều kiện: “Tệp ở `/etc` luôn thắng tệp của gói”.

### Ví dụ 1: cùng tên, chọn một tệp

Giả sử có hai tệp:

```text
/usr/lib/sysctl.d/30-demo-memory.conf
/etc/sysctl.d/30-demo-memory.conf
```

Tệp trong `/etc` được chọn thay cho tệp cùng tên ở `/usr/lib`. Đừng giả định công cụ sẽ trộn từng dòng của hai tệp cùng tên. Nếu tạo bản thay thế cục bộ, cần biết những phép gán nào từ tệp của gói sẽ không còn được đọc qua tên đó.

Đây là lý do phải xem toàn bộ tệp có liên quan trước khi tạo bản thay thế. Chỉ nhìn một dòng đang muốn đổi có thể làm mất các ý định khác của tệp bị che.

### Ví dụ 2: khác tên, xét thứ tự tên hiệu lực

Giả sử không có tệp trùng tên và các tệp được chọn gồm:

| Tệp hiệu lực | Nội dung minh họa |
|---|---|
| `/usr/lib/sysctl.d/20-demo-memory.conf` | `vm.swappiness = 60` |
| `/etc/sysctl.d/70-lab-memory.conf` | `vm.swappiness = 40` |
| `/usr/lib/sysctl.d/90-demo-memory.conf` | `vm.swappiness = 30` |

Trong mô hình này, phép gán ở tên `90-demo-memory.conf` nằm sau `70-lab-memory.conf`. Vì vậy chỉ nói “tôi đã đặt `40` ở `/etc`” chưa đủ để dự đoán kết quả cuối của chuỗi đó.

Các tên và nội dung trong bảng là dữ kiện giả định để học cách xét thứ tự, không phải danh sách tệp có sẵn trên Ubuntu. Không tạo các tệp này để thử trên máy thật.

### Thư mục còn cho biết vai trò quản lý

Đối với thiết kế thay đổi, có thể xem `/etc` là nơi lưu ý định cục bộ, còn cấu hình của gói thường nằm dưới `/usr/lib`. `/run` có tính tạm thời theo vòng đời hệ thống nhưng một tệp còn nằm ở đó vẫn có thể được nạp lại trong cùng lần khởi động. Trên một số bố cục, `/lib` có quan hệ với `/usr/lib`; kiểm tra thực tế thay vì đếm hai đường dẫn là hai nguồn độc lập.

Hãy ghi chủ sở hữu nguồn cấu hình. Nếu một thành phần khác sinh tệp trong `/run`, việc xóa bản sinh bằng tay có thể chỉ có hiệu lực cho tới lúc thành phần đó chạy tiếp. Cần giải quyết ở chính sách của thành phần sinh ra nó.

Không đổi tên tệp thành một chuỗi “rất muộn” chỉ để thắng mọi thứ mà chưa hiểu nguồn xung đột. Cách đó có thể che triệu chứng và tạo cuộc đua với hệ thống quản lý khác.

## 7. Trên Ubuntu, phải biết bộ nạp nào đang chạy

Hai chương trình thường bị gộp làm một trong hướng dẫn vận hành:

| Chương trình/đường áp dụng | Điều cần phân biệt |
|---|---|
| `sysctl` của procps | Dùng khi gọi các lệnh `sysctl -p` hoặc `sysctl --system` |
| `systemd-sysctl` | Thường được dịch vụ khởi động gọi trên hệ thống dùng systemd |
| Thành phần quản lý khác | Có thể ghi sysctl theo vòng đời dịch vụ, interface hoặc container |

Procps với `--system` đọc `/etc/sysctl.conf` sau tập tệp `.d`. Trong khi đó, systemd-sysctl thượng nguồn không trực tiếp đọc `/etc/sysctl.conf`. Máy cụ thể có thể có liên kết tượng trưng hoặc cấu hình dịch vụ nối tệp đó vào đường nạp. Vì vậy, không suy từ việc `sudo sysctl -p` thành công ra rằng cùng tệp chắc chắn sẽ được áp dụng khi khởi động. [sysctl.conf(5)](https://man7.org/linux/man-pages/man5/sysctl.conf.5.html).

Cách kiểm tra đường khởi động trên máy dùng systemd:

```bash
systemctl cat systemd-sysctl.service
systemctl status systemd-sysctl.service --no-pager
journalctl -b -u systemd-sysctl.service --no-pager
```

Các lệnh này xem định nghĩa unit, trạng thái và nhật ký; chúng không khởi động lại dịch vụ. Nếu máy không dùng systemd làm trình quản lý dịch vụ, ghi nhận môi trường đó và kiểm tra cơ chế tương ứng, không cố dùng kết luận dành cho một hệ thống khác.

Nếu cần kiểm tra tệp cầu nối cụ thể, ví dụ một liên kết được máy của bạn cấu hình trong `/etc/sysctl.d`, xem chính liên kết đó và đích của nó. Đừng mặc định mọi phiên bản Ubuntu đều có hoặc đều không có cùng một liên kết.

Hãy ghi lại tên chương trình, phiên bản và câu lệnh thực tế mà unit gọi. Một hướng dẫn cho máy này có thể sai khi chép nguyên sang bản LTS khác, ảnh container hoặc hệ thống đã được tùy biến.

### Xem cấu hình trước khi ghi

Nếu bản cài đặt hỗ trợ và đường dẫn chương trình đúng, lệnh sau dùng để in cấu hình:

```bash
/usr/lib/systemd/systemd-sysctl --cat-config
```

`--cat-config` là thao tác xem. Ngược lại, gọi `systemd-sysctl` không có cờ xem cấu hình sẽ áp dụng các chỉ thị; `--prefix` cũng chỉ thu hẹp tập khóa được áp dụng. Khởi động lại `systemd-sysctl.service` sẽ áp dụng lại cấu hình. [systemd-sysctl phiên bản 257](https://www.freedesktop.org/software/systemd/man/257/systemd-sysctl.html).

Trước khi sử dụng, kiểm tra đường dẫn và hỗ trợ tùy chọn trên máy:

```bash
test -x /usr/lib/systemd/systemd-sysctl
/usr/lib/systemd/systemd-sysctl --help
```

Nếu không có chương trình ở đường dẫn này, xem đường dẫn từ unit hoặc tài liệu gói đang cài. Không bỏ `--cat-config` rồi chạy lại chỉ vì chương trình báo không nhận tùy chọn.

Đầu ra xem cấu hình giúp tìm nguồn và thứ tự; nó không chứng minh các khóa đều tồn tại, đều ghi được hoặc đã được áp dụng thành công. Vì vậy vẫn cần đọc runtime và nhật ký theo đúng thời điểm.

### Tùy chọn mới không phải giao diện có sẵn trên mọi LTS

Một số phiên bản mới có thêm các chế độ như `--strict`, `--inline` hoặc `--verify`. Đặc biệt, `--verify` của systemd là ghi rồi đọc lại để kiểm tra, không phải chế độ chạy thử; tùy chọn này được bổ sung ở phiên bản 262. Chỉ sử dụng những cờ được tài liệu cục bộ hỗ trợ. [Tùy chọn systemd-sysctl hiện hành](https://www.freedesktop.org/software/systemd/man/latest/systemd-sysctl.service.html).

Mục đích của việc xem phiên bản là tránh diễn giải sai công cụ đang có, không phải yêu cầu nâng cấp hệ điều hành để làm được bài. Các thao tác đọc khóa cụ thể và ghi nhận nguồn cấu hình vẫn là nền tảng ngay cả khi thiếu một tùy chọn tiện ích mới.

## 8. Áp dụng nhiều khóa không phải một giao dịch nguyên khối

Hãy hình dung một tệp có ba dòng, lần lượt tác động đến ba khóa. Dòng đầu được nhân chấp nhận, dòng thứ hai bị từ chối, dòng thứ ba vẫn có thể được công cụ xử lý. Khi lệnh kết thúc với lỗi, không được suy ra rằng mọi dòng đã tự quay về trạng thái trước.

Mô hình xử lý cần dự kiến là:

```text
Trước áp dụng:
  K1=A, K2=B, K3=C

Trong quá trình áp dụng:
  ghi K1 thành A2: thành công
  ghi K2 thành B2: thất bại
  xử lý K3: cần xem kết quả cụ thể

Sau lệnh:
  phải đọc từng khóa đã có khả năng bị tác động
  phải đối chiếu lỗi và quyết định hoàn tác từng phần
```

`K1`, `K2`, `K3` là ký hiệu giải thích, không phải khóa để chạy.

Thiết kế thay đổi nên giảm số khóa trong một thử nghiệm, lưu giá trị nền cho từng khóa và đọc lại toàn bộ phạm vi đã áp dụng. Nếu có phụ thuộc giữa các khóa, kế hoạch phải nêu thứ tự và điều kiện dừng; không chỉ gom vào một tệp rồi coi thành công/thất bại là một trạng thái duy nhất.

Với systemd-sysctl, một số lỗi thiếu khóa hoặc quyền truy cập có thể chỉ được ghi mức debug và không khiến dịch vụ báo thất bại theo chế độ mặc định. Dòng có tiền tố bỏ qua lỗi còn có quy tắc riêng. Trạng thái “dịch vụ thành công” vì vậy không thay thế readback từng giá trị cần bảo đảm. [Xử lý lỗi trong sysctl.d](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html#Configuration%20Format).

Không thêm cơ chế bỏ qua lỗi chỉ để đầu ra sạch. Với khóa dự kiến phải có trên máy, lỗi có thể cho biết sai tên, sai phiên bản, sai thời điểm hoặc sai phạm vi.

Nếu cần một cấu hình tương thích với nhiều loại máy, phân biệt rõ khóa tùy chọn với khóa bắt buộc theo vai trò. Sự khác biệt này thuộc chính sách triển khai và phải có bằng chứng kiểm tra, không chỉ nằm trong một cờ bỏ qua lỗi.

## 9. Hoàn tác phải xử lý cả runtime và nguồn cấu hình

Một lỗi thường gặp là xóa `70-lab-memory.conf` rồi chạy nạp lại, sau đó cho rằng kernel sẽ tự trả về giá trị trước thử nghiệm. Bộ nạp chỉ áp dụng những phép gán còn được cung cấp. Nếu không còn nguồn nào gán khóa đó, nó không có một “giá trị cũ” chung để tự khôi phục cho bạn.

Ví dụ suy luận độc lập:

```text
Trước thử nghiệm: runtime = A.
Tệp thử nghiệm yêu cầu B.
Đã áp dụng: runtime = B.
Xóa tệp thử nghiệm.
Nạp lại một tập cấu hình không có bất kỳ phép gán nào cho khóa này.
Kết quả không được suy ra là A; runtime có thể vẫn là B.
```

Để hoàn tác một thay đổi lâu dài, cần chuẩn bị hai phần:

| Phần | Công việc phải xác định |
|---|---|
| Nguồn cấu hình | Trả lại nội dung cũ hoặc gỡ đúng phép gán mới ở nguồn quản lý, giữ các nội dung khác |
| Runtime | Ghi lại giá trị nền đã xác minh hoặc áp dụng chính sách trước đó theo đúng bộ nạp, rồi đọc lại |

Nếu trước đó một tệp khác đặt `A`, việc bỏ phép gán `B` và áp dụng đúng chuỗi có thể đưa `A` trở lại. Nhưng phải chứng minh nguồn `A` còn tồn tại và thực sự được nạp. Nếu trước đó giá trị đến từ lệnh thủ công hoặc một dịch vụ khác, chỉ sửa tệp hiện tại chưa mô tả đủ quá trình hoàn tác.

Không có một lệnh sysctl chung để “khôi phục mọi khóa về mặc định an toàn”. Giá trị mặc định của kernel, chính sách của bản phân phối và cấu hình trước đợt thay đổi là ba khái niệm khác nhau. Trả về giá trị mặc định của một tài liệu thượng nguồn không tự đồng nghĩa trả máy về trạng thái vận hành trước.

### Mẫu kế hoạch khôi phục tối thiểu

```text
Khóa và phạm vi:
Giá trị trước thay đổi, thời điểm đọc:
Nguồn đã tạo/sửa:
Bản nội dung trước khi sửa:
Cách khôi phục nguồn quản lý:
Cách đặt lại runtime:
Các khóa phụ thuộc phải kiểm tra:
Điều kiện dừng phép thử:
Cách kiểm tra ứng dụng sau hoàn tác:
Cách kiểm tra sau lần khởi động/vòng đời kế tiếp:
```

Hoàn tác chỉ được ghi “đã xác nhận” khi có readback đúng phạm vi và kiểm tra dịch vụ tương ứng. Nếu tác động đã gây gián đoạn cần xử lý thêm ở ứng dụng, ghi rõ việc đó. Đừng đóng phiếu chỉ vì lệnh trả lại tham số không báo lỗi.

## 10. Phạm vi: máy nào, namespace nào, interface nào?

Một khóa có cùng tên có thể được quan sát ở các bối cảnh vận hành khác nhau. Trước khi so sánh hai kết quả, xác định lệnh chạy trực tiếp trên máy chủ, trong máy ảo hay trong container.

Network namespace cô lập nhiều tài nguyên mạng, trong đó có nhiều mục dưới `/proc/sys/net`. Vì vậy giá trị đọc ở namespace mạng của container không mặc nhiên mô tả namespace mạng của máy chủ. [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html).

Các câu hỏi cần ghi trong hồ sơ:

- Terminal đang ở máy và môi trường nào?
- Dịch vụ cần chẩn đoán chạy trong phạm vi nào?
- Khóa đang xét có được phân tách theo namespace đó không?
- Công cụ đang dùng có quyền đọc hoặc ghi đúng khóa không?
- Thành phần quản lý nền tảng có cho phép quản lý trực tiếp giá trị này không?

Không suy ra rằng tài khoản tên `root` trong container có đầy đủ quyền thay đổi tham số của host. Một số khóa bị chặn, một số đường dẫn có thể chỉ đọc, và một số tham số có phạm vi rộng hơn nhóm tiến trình bạn đang kiểm tra.

Với bài này, không thay đổi `vm.swappiness` từ container dùng chung. Chọn máy ảo Ubuntu riêng cho ví dụ ghi hoặc dừng ở phần chỉ đọc. Nếu công việc thực tế yêu cầu chính sách theo container, tra cơ chế được nền tảng đó hỗ trợ thay vì dùng một khóa phạm vi máy để đại diện cho giới hạn của một ứng dụng.

### all, default và từng interface không có một quy tắc chung duy nhất

Trong một số nhánh sysctl mạng có các mục `all`, `default` và tên interface. Ý nghĩa kết hợp giữa chúng phụ thuộc từng khóa. Không áp dụng quy tắc “`all` đặt mọi interface hiện tại, `default` đặt mọi interface tương lai” cho toàn bộ nhánh mạng.

Khi phân tích một tham số mạng, đọc mục tài liệu của chính tham số đó và xác định tác động khi tạo interface mới. Các quy tắc khác nhau được mô tả theo từng biến trong [tài liệu IP sysctl của kernel](https://docs.kernel.org/networking/ip-sysctl.html).

Ví dụ về mức độ cần thận trọng là `net.ipv4.ip_forward`. Đây là khóa điều khiển chuyển tiếp IPv4; tài liệu nhân ghi rõ việc thay đổi nó còn đặt lại các tham số cấu hình liên quan theo trạng thái mặc định host/router. Vì vậy nó không phù hợp làm “khóa vô hại để thử ghi”. [Mô tả ip_forward](https://docs.kernel.org/networking/ip-sysctl.html#proc-sys-net-ipv4-variables).

Chỉ bật chuyển tiếp cũng chưa chứng minh định tuyến và chính sách lọc gói đã đúng với mục tiêu của hệ thống. Khi xử lý máy làm router, phải đánh giá toàn bộ đường đi và chính sách liên quan trong đúng namespace; không dùng bài thực hành sysctl để tự ý đổi vai trò máy.

## 11. Thời điểm áp dụng cũng quan trọng như thứ tự tệp

Một cấu hình đúng tên và đúng giá trị vẫn có thể không được áp dụng nếu khóa chưa có tại lúc bộ nạp chạy. Các khóa phụ thuộc module là ví dụ điển hình: module được nạp sau giai đoạn sysctl ban đầu, nên nút tương ứng chưa tồn tại ở thời điểm đó.

Tài liệu systemd mô tả cách gắn việc áp dụng với sự kiện xuất hiện của khóa; nạp module sớm chỉ là một lựa chọn khi thực sự phù hợp. Một số nhánh mạng theo interface cũng được áp dụng khi interface xuất hiện. [Thời điểm áp dụng sysctl.d](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html#Configuration%20Format).

Trình tự chẩn đoán nên là:

1. Xác nhận tên khóa và nhân có hỗ trợ chức năng cần dùng.
2. Xác định đối tượng hoặc module nào tạo khóa.
3. Đối chiếu thời điểm đối tượng xuất hiện với thời điểm bộ nạp chạy.
4. Xác định thành phần chịu trách nhiệm áp dụng khi đối tượng sẵn sàng.
5. Kiểm tra lại giá trị ở sự kiện đó, thay vì chỉ kiểm tra ngay sau thao tác thủ công.

Không nạp module chỉ để làm biến mất một dòng cảnh báo. Module có thể thay đổi đường xử lý, tạo thêm giao diện hoặc ảnh hưởng đến chính sách hệ thống. Việc nạp phải xuất phát từ chức năng máy cần dùng.

Cũng không mặc định chỉnh sysctl lâu dài luôn yêu cầu dựng lại initramfs. Nếu một nguồn thật sự được nhúng và áp dụng trong giai đoạn khởi động sớm thì cần đánh giá cơ chế đó riêng. Công cụ và quy trình tạo ảnh phụ thuộc bản cài đặt; phần thực hành này không yêu cầu sửa ảnh khởi động.

### Các tác nhân ghi sau đó

Giá trị còn có thể bị thay bởi thành phần khác sau lần nạp đầu tiên. Khi điều tra, xem xét các công cụ quản lý mạng, cấu hình tự động, nền tảng container, công cụ điều chỉnh hệ thống hoặc script của dịch vụ mà máy thực sự sử dụng.

Ví dụ dòng thời gian giả định:

```text
08:00:02  Bộ nạp đầu boot áp dụng K=B.
08:00:06  Interface cần dùng xuất hiện.
08:00:08  Dịch vụ quản lý vai trò máy đặt K=C.
08:05:00  Người vận hành đọc được K=C.
```

Chỉ quan sát `C` lúc 08:05 không cho biết chắc thành phần nào đã ghi nó. Cùng một giá trị có thể được nhiều nguồn sử dụng. Muốn xác định nguyên nhân cần kết hợp định nghĩa cấu hình, thời gian chạy dịch vụ, nhật ký và khả năng tái hiện có kiểm soát.

Giải pháp bền vững là chọn một nguồn quản lý rõ ràng hoặc thiết kế thứ tự có chủ đích. Liên tục chạy lệnh thủ công để “giành lại” một giá trị chỉ tạo thêm tác nhân ghi và làm hệ thống khó giải thích hơn.

## 12. Kiểm tra tác động bằng một phép thử có giả thuyết

Câu hỏi “giá trị đã đổi chưa?” và “công việc được cải thiện chưa?” cần hai loại bằng chứng khác nhau. Readback xử lý câu hỏi đầu. Phép đo có điều kiện so sánh xử lý câu hỏi sau.

### Xác định vấn đề trước khi xác định giá trị

Một mô tả có thể kiểm chứng gồm:

```text
Triệu chứng: độ trễ của tác vụ X tăng trong giai đoạn Y.
Giả thuyết: chính sách liên quan khóa K có thể góp phần vào triệu chứng.
Quan sát hỗ trợ: chỉ số Z thay đổi cùng giai đoạn, cần kiểm tra thêm.
Thay đổi thử: chỉ đổi K từ A sang B trên máy thử nghiệm tương đương.
Tiêu chí lợi ích: chỉ số mục tiêu tốt lên ổn định theo cách đo đã chọn.
Tiêu chí dừng: lỗi, độ trễ hoặc áp lực tài nguyên vượt giới hạn đã định.
```

Một giả thuyết phải có khả năng bị bác bỏ. Nếu mọi kết quả đều bị diễn giải là “cần đổi thêm vài khóa”, phép thử chưa đủ rõ.

### Dữ liệu nền phải đại diện

Trước khi đổi, ghi các yếu tố có thể làm sai lệch so sánh:

| Nhóm dữ kiện | Ví dụ cần giữ hoặc ghi nhận |
|---|---|
| Môi trường | Kernel, phiên bản công cụ, phần cứng hoặc cấu hình máy ảo |
| Phạm vi | Host/container/namespace, nhóm dịch vụ bị tác động |
| Công việc | Cùng dữ liệu đầu vào, phiên bản ứng dụng, số tác vụ đồng thời |
| Trạng thái hệ thống | Bộ nhớ, swap liên quan, trạng thái cache, công việc nền |
| Cách đo | Khoảng quan sát, cách tính độ trễ, cách đếm lỗi và số mẫu |
| Cấu hình | Giá trị runtime và các nguồn có thể áp dụng lại |

Không cần thu thập mọi chỉ số tồn tại trên hệ điều hành. Chọn chỉ số gắn với giả thuyết và thêm các dấu hiệu có thể phát hiện tác dụng phụ đáng kể.

Ví dụ, với phép thử liên quan thu hồi bộ nhớ, có thể cần số liệu độ trễ ứng dụng cùng quan sát bộ nhớ và I/O. Một ảnh `free` đơn lẻ không thể mô tả đầy đủ diễn biến trong cả giai đoạn công việc.

### Đọc các công cụ quan sát trong đúng ngữ cảnh

Một số lệnh quan sát phổ biến, nếu có sẵn trên máy:

```bash
free -h
swapon --show
vmstat 1 5
```

Các lệnh này không thay đổi giá trị sysctl. Chúng chỉ cung cấp một phần bức tranh; cần kết hợp với số liệu ứng dụng. Với `vmstat`, các thống kê theo tốc độ ở báo cáo đầu mô tả trung bình từ khi khởi động, các báo cáo sau theo khoảng lấy mẫu; thông tin tiến trình và bộ nhớ là tức thời. [vmstat(8)](https://man7.org/linux/man-pages/man8/vmstat.8.html).

Không cài thêm bộ công cụ hoặc tạo tải nặng chỉ để làm bảng số đẹp. Trong phần thực hành đọc của bài, nếu không có công việc đại diện, hãy nêu rõ chưa đánh giá tác động.

### Thực hiện so sánh có thể giải thích

Quy trình đề xuất cho thử nghiệm được phép:

1. Quan sát trạng thái A với công việc đã định, ghi đầy đủ điều kiện.
2. Đổi đúng một khóa, đọc lại để xác nhận B.
3. Chạy cùng loại công việc, thu cùng chỉ số và theo dõi tiêu chí dừng.
4. Lặp lại đủ để thấy biến thiên, ghi các khác biệt môi trường.
5. Nếu phù hợp, trở lại A và quan sát lại để phát hiện lệch do thời gian hoặc trạng thái cache.
6. Quyết định giữ, hoàn tác hoặc cần thêm dữ kiện; ghi mức độ chắc chắn.

Việc quay lại A không xóa lịch sử cache hoặc I/O của lần B. Vì vậy thiết kế phải cân nhắc hiệu ứng thứ tự và thời gian ổn định, thay vì coi mọi lần chạy là độc lập tuyệt đối.

### Đọc kết quả minh họa

Bảng sau là dữ liệu học tập tự tạo. Các lần thuộc cùng một phép thử giả định, mỗi lần dùng cùng loại công việc và số yêu cầu tương đương; đơn vị độ trễ là mili giây:

| Lần đo | Trạng thái | p95 độ trễ | Tỷ lệ lỗi |
|---|---|---:|---:|
| 1 | A | 210 ms | 0,0% |
| 2 | A | 235 ms | 0,0% |
| 3 | B | 220 ms | 0,0% |
| 4 | B | 228 ms | 0,0% |
| 5 | Trở lại A | 224 ms | 0,0% |

Không thể gọi B là cải thiện rõ chỉ vì `220 < 235`. Các số quan sát dao động và xen lẫn nhau. Cũng chưa đủ để chứng minh tuyệt đối hai trạng thái tương đương. Kết luận phù hợp là chưa thấy lợi ích rõ trong phép đo có giới hạn này; cần đối chiếu thiết kế, số mẫu và mục tiêu trước khi triển khai.

Nếu một chỉ số tài nguyên giảm nhưng độ trễ người dùng tăng, không được chọn riêng chỉ số tài nguyên để báo thành công. Tiêu chí mục tiêu và tác dụng phụ phải được xem cùng nhau.

### Những kết luận nên tránh

| Câu kết luận vội | Điểm còn thiếu |
|---|---|
| “Lệnh thành công nên máy đã nhanh hơn” | Bằng chứng về công việc |
| “Swap đang bằng 0 nên swappiness nào cũng như nhau” | Điều kiện tải có đại diện và tạo ra tình huống cần đánh giá không |
| “Chạy một lần thấy tốt hơn 3%” | Mức biến thiên và tính lặp lại |
| “Đổi năm khóa thì hết chậm” | Khả năng quy kết và hoàn tác từng thay đổi |
| “Giá trị nhỏ hơn nên ít rủi ro hơn” | Ngữ nghĩa và phạm vi cụ thể của khóa |
| “Máy thử tốt nên toàn bộ cụm đều tốt” | Mức tương đồng môi trường và phạm vi triển khai |

Có thể kết thúc thử nghiệm bằng “giữ cấu hình cũ vì chưa có bằng chứng đủ mạnh”. Đó là một quyết định vận hành hợp lý, đặc biệt khi thay đổi mở rộng phạm vi ảnh hưởng mà không có lợi ích rõ.

## 13. Chẩn đoán theo triệu chứng và bằng chứng

| Triệu chứng | Điều cần kiểm tra đầu tiên | Bước xử lý phù hợp |
|---|---|---|
| Báo không có khóa | Tên, đường dẫn, kernel, chức năng hoặc module liên quan | Tra đúng tài liệu và thời điểm xuất hiện; không đổi sang khóa gần tên |
| Báo từ chối quyền | Máy/namespace, quyền, chính sách nền tảng, giao diện chỉ đọc | Xác nhận phạm vi quản trị; không tìm cách né cơ chế bảo vệ |
| Ghi được nhưng đọc lại khác | Khóa có chuẩn hóa giá trị không, có tác nhân ghi lại không | Đọc ngữ nghĩa khóa và dựng dòng thời gian |
| Tệp lưu đúng nhưng runtime chưa đổi | Đã áp dụng chưa, dùng bộ nạp nào | Phân biệt lưu và nạp; chọn phạm vi áp dụng có chủ đích |
| Đúng sau nạp một tệp, khác sau boot | Thứ tự, nguồn khác, liên kết, thời điểm, dịch vụ ghi sau | Kiểm tra đường nạp thực tế và readback ở mốc liên quan |
| Lệnh nạp báo lỗi giữa chừng | Các dòng trước/sau đã được xử lý thế nào | Đọc mọi khóa bị tác động, xử lý trạng thái một phần |
| Đã xóa tệp nhưng giá trị còn | Có nguồn nào đang gán lại không, runtime đã được trả lại chưa | Khôi phục runtime và sửa nguồn theo hai phần |
| Giá trị đúng nhưng hiệu năng không tốt lên | Giả thuyết, tải, giới hạn khác, chỉ số mục tiêu | Đánh giá phép đo trước khi đổi thêm |
| Container và host đọc khác | Phạm vi namespace và chính sách quản lý | So sánh trong đúng nơi ứng dụng chạy |
| Một lúc sau giá trị đổi lại | Tác nhân quản lý và sự kiện vòng đời | Chọn nguồn chịu trách nhiệm, tránh cuộc đua lệnh thủ công |

Khi ghi nhận một lỗi, lưu nguyên thông báo có liên quan, khóa và câu lệnh đã dùng. “Không áp dụng được” quá rộng để người khác phân biệt lỗi đường dẫn, quyền hoặc phạm vi.

Nếu một khóa không có trên phiên bản nhân hiện tại, điều đó không tự chứng minh hệ điều hành hỏng. Nếu ghi bị chặn trong container, điều đó cũng không tự chứng minh cần thêm đặc quyền cho container. Chẩn đoán phải đi từ yêu cầu chức năng và kiến trúc đang dùng.

## 14. Thực hành chỉ đọc trên Ubuntu

Mục tiêu là lập một bản ghi đủ để đề xuất thay đổi, không thực hiện thay đổi. Dùng máy bạn được phép quan sát. Nếu quyền truy cập nhật ký hoặc môi trường không đáp ứng, ghi hạn chế đó; không tự nâng đặc quyền hoặc đổi cấu hình để hoàn thành bài.

### Bước 1: xác định môi trường

Chạy:

```bash
uname -r
sysctl --version
```

Ghi thêm môi trường bạn đang dùng: máy vật lý, máy ảo hoặc container. Nếu chưa biết, đánh dấu “chưa xác định” và giải quyết trước khi đề xuất ghi sysctl.

Không dùng phiên bản kernel làm bằng chứng duy nhất rằng đây là host: container có thể chia sẻ kernel với máy chủ. Điều cần biết là bối cảnh thực thi và phạm vi mà ứng dụng của bạn sử dụng.

### Bước 2: đọc các khóa đích

```bash
sysctl kernel.ostype
sysctl kernel.osrelease
sysctl vm.swappiness
```

Với khóa swappiness nếu có, so sánh hai cách đọc:

```bash
sysctl -n vm.swappiness
cat /proc/sys/vm/swappiness
```

Ghi đầu ra thực tế; không sửa số liệu để giống ví dụ của bài. Nếu hai lần đọc khác nhau, ghi thời điểm và xem xét tác nhân thay đổi thay vì lập tức kết luận công cụ bị lỗi.

Ở bước này, người học chỉ cần giải thích khác biệt định dạng đầu ra và chỉ ra giá trị quan sát được. Không cần chọn một giá trị thay thế.

### Bước 3: xem đường nạp trên máy dùng systemd

```bash
systemctl cat systemd-sysctl.service
systemctl status systemd-sysctl.service --no-pager
journalctl -b -u systemd-sysctl.service --no-pager
```

Trả lời trong ghi chép:

- Unit gọi chương trình nào và có tùy biến nào liên quan?
- Trạng thái cho biết lần chạy nào; nhật ký hiện có đủ để mô tả lần đó không?
- Có lỗi hoặc dấu hiệu khóa chưa xuất hiện không?
- Dữ liệu đang xem thuộc lần khởi động nào?

Nếu đọc nhật ký bị giới hạn, ghi “không đủ quyền xem toàn bộ nhật ký”. Không diễn giải đầu ra trống thành bằng chứng rằng không có lỗi hoặc không có thành phần ghi lại giá trị.

### Bước 4: xem cấu hình nếu công cụ hỗ trợ

Từ đường dẫn đã xác minh qua unit, kiểm tra trợ giúp của chương trình. Với bố cục minh họa:

```bash
/usr/lib/systemd/systemd-sysctl --help
```

Chỉ khi tùy chọn tồn tại trong bản cài đặt, dùng chế độ xem:

```bash
/usr/lib/systemd/systemd-sysctl --cat-config
```

Tìm các phép gán của khóa đang khảo sát, ghi tên tệp và thứ tự liên quan. Nếu không có khóa đó trong phần cấu hình đọc được, kết luận chỉ là “chưa thấy phép gán trong các nguồn đã xem”. Giá trị runtime vẫn có thể đến từ mặc định nhân hoặc một tác nhân khác.

Đừng dùng `sysctl -p`, `sysctl --system` hoặc khởi động lại dịch vụ để thay cho bước xem. Chúng thuộc nhóm áp dụng.

### Bước 5: soạn đề xuất trên giấy hoặc trong ghi chép của bạn

Không tạo tệp hệ thống. Điền mẫu sau bằng dữ liệu đã quan sát:

```text
Mục tiêu:
Máy và phạm vi:
Phiên bản kernel/công cụ:
Khóa:
Giá trị runtime quan sát được:
Nguồn cấu hình đã xem:
Phần còn chưa biết:
Giả thuyết cần thử:
Giá trị dự kiến và lý do chọn:
Chỉ số mục tiêu, điều kiện tải:
Tiêu chí dừng:
Cách khôi phục runtime:
Cách khôi phục nguồn lâu dài:
Mốc kiểm tra sau vòng đời liên quan:
```

Nếu chưa có triệu chứng hoặc giả thuyết có cơ sở, phần “giá trị dự kiến” có thể ghi “chưa đề xuất thay đổi”. Hoàn thành bài đọc không buộc phải tìm lý do để sửa hệ thống.

### Sản phẩm cần có của phần thực hành

Một bản ghi đạt yêu cầu phải cho phép người khác xác định đúng phạm vi, hiểu bằng chứng nào đã có và biết giới hạn của kết luận. Tối thiểu gồm:

| Nội dung | Mức đủ cho bài |
|---|---|
| Nhận dạng môi trường | Kernel, công cụ và bối cảnh host/VM/container |
| Giá trị | Đầu ra của khóa đích, thời điểm đọc, lỗi nếu có |
| Nguồn | Đường nạp quan sát được hoặc hạn chế khiến chưa xác định |
| Phân biệt thao tác | Chỉ rõ lệnh nào xem, lệnh nào sẽ ghi |
| Đề xuất | Có giả thuyết và kế hoạch đo, hoặc giải thích vì sao chưa nên đổi |
| Khôi phục | Nêu tách runtime với nguồn cấu hình, không dùng số mặc định đoán trước |

Bài thực hành hoàn tất mà không cần đổi bất kỳ tham số nào. Phần ghi minh họa ở đầu bài dùng cho một buổi thử nghiệm riêng khi đã đủ điều kiện.

## 15. Tình huống tự đối chiếu: đúng sau nạp, khác sau khởi động

Đây là tình huống giả định độc lập. Mọi dữ kiện cần thiết đều được cho dưới đây, không dùng các con số này để suy ra cấu hình máy của bạn.

Một máy ảo Ubuntu dùng systemd có các điều kiện:

- `vm.swappiness` tồn tại và ghi được trong phạm vi máy ảo.
- Trước thử nghiệm, nhóm đã đọc và lưu runtime là `60`.
- Hai tệp dưới đây là toàn bộ các tệp hiệu lực có phép gán khóa này trong đường nạp đang xét; không có tệp trùng tên.
- Không có liên kết từ `sysctl.d` tới `/etc/sysctl.conf` và không có nguồn bổ sung ngoài các nguồn đã nêu.
- Dịch vụ `demo-policy.service` là tác nhân giả định của đề, được biết là chạy sau giai đoạn sysctl ban đầu và đặt khóa thành `20`. Không có tác nhân ghi nào khác.
- Các lệnh nêu trong đề thành công; không có lỗi quyền hoặc chuẩn hóa giá trị.

Hai tệp:

```text
/etc/sysctl.d/70-lab-memory.conf
  vm.swappiness = 40

/usr/lib/sysctl.d/90-demo-memory.conf
  vm.swappiness = 30
```

Người vận hành thực hiện riêng:

```bash
sudo sysctl -p /etc/sysctl.d/70-lab-memory.conf
```

Ngay sau đó, trước khi có tác nhân nào khác chạy, đọc được `40`. Sau một lần khởi động đã được lên kế hoạch trong môi trường thử, nhóm thấy giá trị cuối là `20`.

### Câu hỏi

1. Lần đọc `40` sau lệnh `-p` chứng minh điều gì, và còn chưa chứng minh điều gì?
2. Sau khi chuỗi `sysctl.d` ban đầu hoàn tất nhưng trước `demo-policy.service`, theo dữ kiện giá trị là bao nhiêu?
3. Vì sao tệp trong `/etc` không tự bảo đảm giá trị `40` thắng?
4. Vì sao giá trị cuối `20` không có nghĩa tệp `70-lab-memory.conf` đã bị bỏ qua?
5. Nếu chỉ được cung cấp giá trị runtime cuối `20` mà không có dữ kiện về dịch vụ, có xác định chắc nguồn ghi được không?
6. Nếu xóa `70-lab-memory.conf` khi runtime đang là `40` rồi không ghi gì thêm, có được kết luận runtime đã quay lại `60` không?
7. Muốn kết thúc thử nghiệm và trở lại chính sách trước, phải xử lý những phần nào?
8. Đề có đủ dữ liệu để nói `20`, `30` hay `40` làm ứng dụng nhanh nhất không?

### Tự đối chiếu

1. Readback `40` xác nhận phép áp dụng riêng tệp đã tác động đến khóa tại thời điểm đọc. Nó chưa kiểm tra thứ tự toàn bộ nguồn lúc boot hoặc hành vi ứng dụng.
2. Với giả định toàn bộ nguồn đã cho, giá trị là `30`: tệp có tên `90-demo-memory.conf` xếp sau `70-lab-memory.conf`.
3. Ưu tiên thư mục xử lý trường hợp cùng tên tệp. Hai tệp của đề có tên khác nhau nên phải xét thứ tự tên hiệu lực.
4. Giá trị có thể đã đi qua `40` rồi `30` trước khi dịch vụ đặt `20`. Quan sát cuối không mô tả đầy đủ các bước trung gian.
5. Không. Chỉ một giá trị cuối không mang thông tin duy nhất về người ghi; cần nguồn cấu hình, thời gian và bằng chứng thực thi.
6. Không. Xóa một nguồn không tự trả lại runtime. Giá trị có thể còn `40` cho tới một thao tác hoặc sự kiện khác.
7. Cần khôi phục nguồn chính sách đã bị thay đổi, quản lý tác nhân dịch vụ theo chính sách trước và trả runtime về giá trị nền được chấp nhận. Trong đề đã ghi nền `60`, nhưng trước khi thực thi vẫn phải xác minh chính sách trước nào cần khôi phục và bảo đảm không có nguồn còn tiếp tục đặt lại giá trị thử.
8. Không. Đề chỉ cung cấp quá trình cấu hình; không có số liệu hiệu năng hoặc lỗi của ứng dụng.

Điểm chính của tình huống là đọc đúng giới hạn bằng chứng. Không cần quy mọi sai khác sau boot thành “Ubuntu không lưu sysctl”. Có thể việc lưu đã đúng nhưng chuỗi nguồn và tác nhân phía sau dẫn đến giá trị khác.

## 16. Hồ sơ vận hành và tự kiểm tra

Trước một thay đổi thật, hoàn thiện bản ghi ngắn đủ cho người tiếp nhận:

```text
Đối tượng: máy, môi trường, phạm vi và ứng dụng liên quan.
Vấn đề: triệu chứng cụ thể và bằng chứng trước thay đổi.
Khóa: tên, ngữ nghĩa, đơn vị/phạm vi hợp lệ, tài liệu theo kernel.
Trạng thái nền: giá trị thực tế, thời điểm, nguồn đang quản lý.
Thay đổi: giá trị thử, phạm vi, cách áp dụng và người chịu trách nhiệm.
Đo: chỉ số, điều kiện công việc, thời gian quan sát và tiêu chí dừng.
Kết quả cấu hình: readback và nhật ký liên quan.
Kết quả công việc: lợi ích, tác dụng phụ, mức độ chắc chắn.
Lâu dài: nguồn được quản lý, thứ tự và mốc áp dụng.
Khôi phục: nội dung nguồn cũ, runtime nền và kiểm tra dịch vụ.
Xác nhận vòng đời: boot, tạo interface hoặc sự kiện liên quan đã được kiểm tra.
```

Tự kiểm tra bằng cách giải thích các nhận định sau:

| Nhận định | Cách hiểu đúng |
|---|---|
| “Đã lưu tệp” | Mới xác nhận ý định trên đĩa, còn cần áp dụng và readback |
| “Đã ghi bằng sysctl” | Đã tác động runtime nếu thành công; chưa tạo cấu hình lâu dài |
| “Thay đổi tạm thời” | Không tự lưu lâu dài qua thao tác đó; không tự hoàn tác khi thoát shell |
| “Đã nạp một tệp” | Chưa kiểm tra toàn bộ thứ tự của đường khởi động |
| “Dịch vụ báo thành công” | Vẫn cần xác nhận các khóa bắt buộc trong đúng phạm vi |
| “Đã xóa dòng cấu hình” | Còn phải xác định giá trị runtime và các nguồn còn lại |
| “Đọc thấy giá trị đúng” | Chưa chứng minh giá trị không bị ghi lại hoặc công việc có lợi |
| “Hoàn tác thành công” | Đã xác minh cả nguồn, runtime và trạng thái dịch vụ cần phục hồi |

Khi cần tra trên máy, ưu tiên tài liệu cài cùng phiên bản:

```bash
man sysctl
man sysctl.conf
man sysctl.d
man systemd-sysctl.service
```

Đối chiếu tài liệu kernel cho ngữ nghĩa từng khóa và tài liệu bộ nạp cho cách đọc tệp. Quy trình quản trị đáng tin cậy luôn nối được ba phần: nguồn cấu hình nào yêu cầu giá trị, nhân đang giữ giá trị gì trong phạm vi cần dùng, và công việc thực tế phản ứng ra sao.
