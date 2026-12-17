# Hiểu swappiness và điều chỉnh theo tải thực tế

Một máy Ubuntu có swap đang được sử dụng chưa chắc đang gặp vấn đề. Ngược lại, một máy có ít swap đã dùng vẫn có thể chịu áp lực bộ nhớ, mất page cache hoặc tăng độ trễ. Để điều chỉnh đúng, cần hiểu swappiness tác động vào lựa chọn thu hồi bộ nhớ và đo được tác động lên công việc thật.

Bài này hướng dẫn đọc `vm.swappiness`, đặt giả thuyết theo loại tải, thử một giá trị tạm thời, so sánh kết quả và hoàn tác. Phần thực hành chính bắt đầu bằng quan sát. Các thao tác ghi cấu hình dành cho máy ảo Ubuntu hoặc môi trường thử nghiệm mà bạn quản trị.

Mục tiêu là một quyết định có bằng chứng: giữ cấu hình hiện tại, thử tiếp một ứng viên, hoặc lưu ứng viên đã kiểm chứng. Không có một con số tối ưu chung cho mọi máy trạm, máy chủ, thiết bị swap và ứng dụng.

## 1. Swappiness nằm ở đâu trong quản lý bộ nhớ?

Khi cần RAM, kernel có thể thu hồi những trang đang giữ dữ liệu mà chưa cần dùng ngay. Hai hướng thường cần cân nhắc là:

- Thu hồi các trang có nguồn tệp, chẳng hạn page cache sạch có thể đọc lại từ hệ thống tệp.
- Chuyển những trang phù hợp sang swap để dành RAM cho công việc khác; khi cần lại, chúng phải được đưa trở về.

Các lựa chọn đều có chi phí. Giữ một trang anonymous ít được dùng trong RAM có thể đẩy trang cache tệp hữu ích ra ngoài. Giữ cache tệp có thể yêu cầu chuyển một số trang anonymous sang swap. Nếu trang vừa bị thu hồi lại được truy cập, công việc sẽ chịu chi phí nạp lại.

`vm.swappiness` ảnh hưởng cách kernel cân nhắc hai hướng này. Nó không trực tiếp quyết định ứng dụng nào được giữ toàn bộ trong RAM và cũng không phải bộ lập lịch ưu tiên dịch vụ.

Mô hình để suy nghĩ:

```text
Có nhu cầu thu hồi bộ nhớ
           |
           v
Những trang nào đủ điều kiện thu hồi?
           |
           v
Cân nhắc chi phí và lịch sử truy cập
       /                         \
      v                           v
Trang có nguồn tệp          Trang có thể ra swap
      |                           |
      v                           v
Có thể phải đọc lại         Có thể phải nạp lại
       \                         /
        v                       v
        Tác động đến độ trễ và thông lượng
```

Sơ đồ chỉ trình bày đánh đổi để học. Thuật toán kernel thực tế còn xét nhiều điều kiện; thay một giá trị không tạo ra một tỷ lệ cố định giữa hai nhánh.

### 1.1. Không nhầm với các cơ chế khác

| Cơ chế hoặc số liệu | Câu hỏi mà nó trả lời |
| --- | --- |
| `vm.swappiness` | Nên cân nhắc chi phí tương đối của swap và thu hồi trang tệp như thế nào? |
| Dung lượng swap | Có bao nhiêu không gian swap được cấu hình và còn trống? |
| Swap đã dùng | Đang có bao nhiêu dung lượng swap được hạch toán là đã dùng? |
| `si/so` của vmstat | Trong khoảng đo có bao nhiêu hoạt động swap vào/ra? |
| Giới hạn cgroup | Một dịch vụ hoặc nhóm tiến trình được dùng tài nguyên đến mức nào? |
| Chính sách overcommit | Kernel hạch toán và chấp nhận các yêu cầu cấp phát bộ nhớ ảo như thế nào? |

Không đổi `vm.overcommit_memory`, dung lượng swap và swappiness trong cùng một lần thử rồi quy mọi thay đổi hiệu năng cho swappiness.

### 1.2. Ví dụ đánh đổi

Giả sử một dịch vụ đọc nhiều tệp nhỏ, đồng thời có một vùng anonymous ít được chạm tới. Nếu cố giữ mọi trang anonymous trong RAM, page cache hữu ích có thể bị thu hồi nhiều hơn. Truy vấn sau đó phải đọc tệp lại.

Một tải tương tác khác liên tục quay lại các trang anonymous của ứng dụng. Nếu những trang này bị chuyển ra rồi cần lại ngay, độ trễ có thể tăng.

Hai ví dụ không nói “cứ đọc tệp thì tăng swappiness” hay “cứ tương tác thì giảm”. Chúng giúp đặt hai giả thuyết khác nhau để đo trên đúng môi trường.

## 2. Đọc ý nghĩa giá trị và kiểm tra phiên bản

Tài liệu kernel hiện hành mô tả khoảng 0–200. Mốc 100 biểu thị giả định chi phí I/O tương đương; thấp hơn xem swap đắt hơn tương đối, cao hơn xem swap rẻ hơn tương đối. Tài liệu nêu mặc định upstream là 60. Máy thực tế có thể được bản phân phối, ảnh cài đặt hoặc quản trị viên đặt khác. [Kernel: swappiness](https://docs.kernel.org/admin-guide/sysctl/vm.html#swappiness).

| Giá trị được nhắc tới | Cách hiểu khi lập giả thuyết |
| --- | --- |
| Thấp hơn giá trị đang dùng | Dịch chuyển cân nhắc theo hướng xem swap tốn kém hơn |
| 100 | Mốc chi phí tương đối trong mô hình của tham số |
| Trên 100 trên kernel hỗ trợ | Có thể xét khi đường swap hiệu quả hơn việc đọc lại trang tệp |
| 0 | Trường hợp biên cần hiểu riêng, không phải lệnh tắt swap |

Tài liệu và kernel cũ có thể dùng phạm vi khác. Không gửi giá trị vượt phạm vi vào máy chỉ để “thử xem có nhận không”. Ghi phiên bản và đối chiếu tài liệu phù hợp trước, đặc biệt khi định thử giá trị trên 100.

```bash
date -Is
uname -r
sysctl --version
sysctl vm.swappiness
```

Đầu ra giả định:

```text
vm.swappiness = 60
```

Đây là giá trị hiện hành của kernel tại thời điểm đọc, không phải bằng chứng rằng không có tệp cấu hình nào sẽ đặt lại nó sau này.

Có thể đọc cùng giá trị qua giao diện proc:

```bash
cat /proc/sys/vm/swappiness
```

Hai lệnh đọc gần nhau trong cùng kernel thường cho cùng giá trị. Nếu có thành phần quản lý cấu hình đang thay nó, cần xác định nguồn thay đổi trước khi đánh giá thử nghiệm.

## 3. Những cách hiểu sai làm hỏng việc điều chỉnh

### 3.1. “60 nghĩa là dùng 60% RAM rồi bắt đầu swap”

Không. Swappiness không phải ngưỡng phần trăm RAM. Không có phép tính hợp lệ dạng:

```text
swappiness = 60
=> chờ RAM dùng 60% mới swap
```

Tương tự, 20 không có nghĩa chừa lại 20% RAM trống, cũng không có nghĩa chỉ cho phép 20% swap được dùng. Việc kích hoạt và diễn tiến thu hồi còn phụ thuộc tình trạng bộ nhớ và các điều kiện khác.

### 3.2. “Đặt 0 thì swap bị tắt”

Không. Tài liệu kernel mô tả ở 0, kernel chỉ bắt đầu swap trong điều kiện hạn chế hơn, liên quan tổng trang trống và trang có nguồn tệp so với high watermark của một zone. Đây không phải công tắc vô hiệu hóa swap. [Điều kiện tại giá trị 0](https://docs.kernel.org/admin-guide/sysctl/vm.html#swappiness).

Trong bài này, không cần đi sâu điều chỉnh watermark. Điều cần giữ là không chuyển mô tả nội bộ đó thành một ngưỡng phần trăm RAM toàn hệ thống.

Đặt 0 cũng không gọi các trang đã ở swap trở lại RAM ngay. Vì thế, sau khi giảm swappiness, hàng swap trong `free` vẫn có thể giữ nguyên một thời gian dài.

### 3.3. “Ít swap hơn luôn nhanh hơn”

Nếu giảm hoạt động swap nhưng làm mất cache hữu ích, tổng độ trễ vẫn có thể xấu đi. Nếu tăng sử dụng swap nhưng giúp giữ tập dữ liệu hữu ích và không tạo thời gian chờ đáng kể, công việc có thể vẫn chạy tốt hơn.

Mục tiêu cần được viết bằng kết quả ứng dụng: thời gian phản hồi, thông lượng, thời gian hoàn thành công việc hoặc mức gián đoạn chấp nhận được. “Đưa SwapUsed về 0” hiếm khi là một mục tiêu hiệu năng đủ nghĩa.

### 3.4. “Đổi xong phải thấy số thay đổi ngay”

Ghi một giá trị mới không tạo lại toàn bộ trạng thái bộ nhớ. Các trang đang resident, cache đã hình thành, trang đang ở swap và tải đang chạy vẫn còn lịch sử của chúng.

Nếu máy dư RAM và không có nhu cầu thu hồi đáng kể, hai giá trị swappiness khác nhau có thể cho kết quả gần giống nhau. Không thấy khác biệt là kết quả hợp lệ; không cần tạo thiếu RAM nguy hiểm để ép ra tác động.

### 3.5. “Swappiness sửa được mọi thiếu hụt bộ nhớ”

Tham số này không tạo thêm RAM, sửa rò rỉ hoặc làm một working set lớn hơn nhiều so với tài nguyên trở nên rẻ. Nếu tổng nhu cầu vẫn vượt năng lực hệ thống, mọi ứng viên đều có thể hoạt động kém.

Working set ở đây là tập dữ liệu thực sự cần được truy cập trong một giai đoạn công việc. Nếu phần dữ liệu thường xuyên cần dùng không nằm đủ trong tài nguyên phù hợp, việc nạp lại liên tục có thể lấn át lợi ích điều chỉnh.

## 4. Quan sát cấu hình hiện tại trước khi chọn ứng viên

### 4.1. Ghi trạng thái nền

```bash
date -Is
uname -r
sysctl vm.swappiness
LC_ALL=C free -m
swapon --show --bytes --output NAME,TYPE,SIZE,USED,PRIO
```

`swapon --show` trong cách dùng này chỉ liệt kê swap; nó không bật thêm swap. Việc dùng cột rõ ràng và byte giúp giữ đơn vị nhất quán trong bản ghi. [Tùy chọn hiển thị swapon](https://man7.org/linux/man-pages/man8/swapon.8.html).

Ghi thêm:

- Loại máy: host, máy ảo hay bên trong container.
- RAM mà kernel đang nhìn thấy.
- Thiết bị hoặc tệp swap đang hoạt động; có nhiều nguồn swap không.
- Dạng tải, thời điểm cao điểm và biểu hiện chậm.
- Thời điểm khởi chạy ứng dụng, số worker và giới hạn tài nguyên nếu có.

Nếu lệnh liệt kê không có dòng swap, việc đổi swappiness không tự tạo swap. Không coi một phép so sánh trên máy không có swap là phép kiểm chứng đầy đủ về chi phí đường swap.

### 4.2. Đừng suy từ tên thiết bị quá xa

`/dev/zram0` là đầu mối cho swap trên zram. Một tệp swap trên ổ SSD chỉ cho biết nơi đặt ở mức hệ điều hành; độ trễ thật còn phụ thuộc tải I/O, máy ảo, thiết bị bên dưới và các tầng lưu trữ.

Hai máy cùng tên “SSD” vẫn có thể có đặc tính khác nhau. Số đo của một máy không đủ để áp dụng nguyên giá trị sang máy khác.

Nếu cần xem zswap có được bật trong môi trường đang quan sát:

```bash
if [ -r /sys/module/zswap/parameters/enabled ]; then
    cat /sys/module/zswap/parameters/enabled
else
    printf '%s\n' 'Không đọc được tham số zswap trên môi trường này.'
fi
```

Không đọc được giao diện không đồng nghĩa đã xác nhận zswap tắt. Cũng không cần bật hoặc tắt zswap để hoàn thành bài.

### 4.3. Kiểm tra có thành phần khác quản lý cấu hình hay không

Giá trị runtime có thể đến từ cấu hình khởi động, công cụ quản trị hoặc một dịch vụ điều chỉnh. Nếu máy do hệ thống quản lý cấu hình điều khiển, thay đổi thủ công có thể bị ghi đè.

Câu hỏi cần trả lời trước khi thử:

> Ai là nơi quyết định giá trị swappiness lâu dài của máy này, và làm thế nào ghi nhận giá trị gốc để hoàn tác?

Chưa trả lời được câu đó vẫn có thể làm phần quan sát và phân tích dữ liệu giả định. Không cần ghi một tệp cấu hình mới chỉ để khám phá xem cơ chế nào sẽ thắng.

## 5. Chọn giả thuyết theo tải thực tế

| Tải hoặc hoàn cảnh | Giả thuyết có thể kiểm chứng | Dữ liệu cần xem |
| --- | --- | --- |
| Ứng dụng tương tác có độ trễ đột biến | Một số trang cần truy cập lại đang phải nạp từ swap | Phân vị độ trễ, swap-in, PSI, thời điểm người dùng chờ |
| Dịch vụ đọc nhiều tệp | Cân bằng khác có thể giữ page cache hữu ích hơn | Thông lượng, độ trễ đọc, hoạt động I/O và nạp lại |
| Xử lý lô | Ứng viên có thể giảm thời gian hoàn thành nhưng tăng tác động lên dịch vụ khác | Thời gian lô và chỉ số các dịch vụ cùng máy |
| Swap nén trong RAM | Chi phí chuyển/nén trang có thể khác với swap đĩa | CPU, hiệu quả nén, độ trễ và áp lực bộ nhớ |
| Máy chủ đã vượt tài nguyên kéo dài | Tuning có thể không đủ để đáp ứng mục tiêu | Working set, số worker, giới hạn, nhu cầu RAM |
| Máy đang khỏe, chưa có triệu chứng | Chưa có giả thuyết cần thay cấu hình | Giữ mức nền, tiếp tục quan sát khi tải đổi |

Đây là danh sách hướng điều tra, không phải bảng “loại máy → giá trị”. Một cơ sở dữ liệu cũng có thể vừa dùng bộ nhớ riêng lớn vừa phụ thuộc cache hệ thống. Một desktop cũng có thể chạy công việc đọc tệp nặng.

### 5.1. Viết mục tiêu đo được

Ví dụ mục tiêu cho một môi trường thử nghiệm:

> Với cùng bản ứng dụng, bộ dữ liệu và mức đồng thời, giảm p95 từ khoảng 300 ms mà không tăng tỷ lệ lỗi, không làm giảm thông lượng quá mức đã quy định và không làm xuất hiện đình trệ bộ nhớ kéo dài.

Một mục tiêu cho xử lý lô có thể khác:

> Giảm thời gian hoàn thành lô trong khi độ trễ của dịch vụ tương tác cùng máy vẫn nằm trong giới hạn.

Đừng đo chỉ thời gian lô rồi quên người dùng tương tác bị ảnh hưởng. Swappiness ở mức kernel có thể tác động rộng hơn một tiến trình mà bạn đang nhìn.

### 5.2. Chọn ứng viên có lý do

Giả sử mức nền đo được là 60 và dữ liệu cho thấy swap-in trùng với các đợt tăng độ trễ. Có thể đặt giả thuyết rằng thử một giá trị thấp hơn, chẳng hạn 40, sẽ cải thiện kết quả cho tải này. Số 40 trong bài chỉ là ứng viên để trình bày thao tác và so sánh.

Nếu dữ liệu cho thấy việc mất cache mới là vấn đề nổi bật, một giả thuyết khác có thể hợp lý hơn. Không chọn 40 chỉ vì đã thấy nó trong ví dụ, và không thử hàng chục giá trị khi chưa có phép đo đủ phân biệt.

Ứng viên phải nằm trong phạm vi được kernel hỗ trợ và phạm vi thay đổi đã đặt ra cho thử nghiệm. Nếu giá trị gốc đã là 40, ví dụ 40 không tạo ra một điều kiện khác; hãy ghi nhận và thiết kế lại phép so sánh thay vì gọi đó là tối ưu thành công.

## 6. Thiết kế phép so sánh trước khi thay đổi

### 6.1. Giữ các điều kiện có thể làm lệch kết quả

| Điều kiện | Cách giữ hoặc ghi nhận |
| --- | --- |
| Phiên bản ứng dụng | Cùng bản dựng, cùng cấu hình |
| Dữ liệu | Cùng bộ dữ liệu và phân bố truy cập |
| Tải | Cùng số yêu cầu, mức đồng thời hoặc nội dung lô |
| Tài nguyên | Cùng RAM, CPU, swap, giới hạn dịch vụ |
| Giai đoạn chạy | Phân biệt làm nóng và cửa sổ tính kết quả |
| Công việc nền | Ghi tác vụ sao lưu, cập nhật, tác vụ định kỳ |
| Cách đo | Cùng đơn vị, khoảng lấy mẫu và độ dài cửa sổ |
| Lịch sử bộ nhớ | Ghi cách bắt đầu mỗi lượt, không coi các lượt là tự động giống nhau |

Nếu vừa giảm swappiness vừa tăng số worker và thay bộ dữ liệu, phép so sánh không tách được ảnh hưởng của tham số.

Một kế hoạch có thể gồm:

```text
A: giá trị nền -> làm nóng -> đo
B: ứng viên   -> làm nóng -> đo
A: giá trị nền -> làm nóng -> đo lại
```

Lượt A cuối giúp phát hiện môi trường đang thay đổi theo thời gian. Với nhiều lượt, có thể xen kẽ thứ tự A/B trong điều kiện phù hợp để giảm ảnh hưởng của thứ tự chạy.

Chuyển A → B không tự xóa lịch sử bộ nhớ. Vì vậy phương pháp bắt đầu và làm nóng phải được mô tả. Trên môi trường thử nghiệm cần trạng thái đầu có thể tái lập, có thể dùng quy trình tái lập máy ảo và dữ liệu đã chuẩn bị; không tự khởi động lại máy chủ thật để làm sạch số.

### 6.2. Chọn thời lượng đủ cho tải

Mẫu vài giây phù hợp để xem công cụ và một đợt hoạt động ngắn. Một công việc theo chu kỳ 20 phút cần cửa sổ đủ bao phủ giai đoạn liên quan.

Ví dụ phương án thử do người quản trị đặt ra:

- Làm nóng theo quy trình ứng dụng đã thống nhất.
- Mỗi cửa sổ đo kéo dài 10 phút với cùng tải.
- Ghi p50/p95, thông lượng và tỷ lệ lỗi trong từng lượt.
- Ghi bộ nhớ và hoạt động I/O trong cùng cửa sổ.
- Lặp đủ số lượt để thấy mức dao động tự nhiên.

Mười phút không phải quy định chung. Một ứng dụng khởi tạo cache mất lâu hơn có thể cần cách đo khác. Không kéo dài thử nghiệm đang gây lỗi chỉ để đủ số phút đã dự kiến.

### 6.3. Đặt điều kiện dừng

Điều kiện dừng là một phần của phép thử, không phải việc nghĩ thêm sau khi hệ thống đã bị ảnh hưởng. Ví dụ:

| Quan sát | Quyết định đã chuẩn bị |
| --- | --- |
| Độ trễ vượt giới hạn thử nghiệm liên tiếp | Dừng cửa sổ, hoàn tác ứng viên |
| Tỷ lệ lỗi tăng vượt mức chấp nhận | Dừng và lưu dữ liệu sự cố |
| Có tác vụ bị kết thúc vì thiếu bộ nhớ | Không tiếp tục quét thêm giá trị trong cùng điều kiện |
| Thông lượng giảm đáng kể dù swap ít hơn | Xem ứng viên là chưa đạt mục tiêu |
| Không phân biệt được với dao động nền | Chưa lưu lâu dài, cần thiết kế đo tốt hơn hoặc giữ mức cũ |

Giá trị cụ thể của “đáng kể” và “chấp nhận” phải được chọn theo dịch vụ. Chẳng hạn p95 tăng 10% có thể rất quan trọng với một mục tiêu, nhưng nhỏ hơn nhiễu tự nhiên của một phép đo khác.

## 7. Bộ số liệu tối thiểu để đánh giá

### 7.1. Đo kết quả ứng dụng trước

Chọn chỉ số gắn với nhu cầu thực:

- Độ trễ p50/p95 hoặc p99 của yêu cầu cùng loại.
- Số yêu cầu thành công mỗi giây.
- Tỷ lệ lỗi hoặc thời gian người dùng phải chờ.
- Thời gian hoàn thành một lô có nội dung cố định.
- Ảnh hưởng lên ứng dụng cùng máy.

Không tự lấy trung bình các giá trị p95 của nhiều lượt rồi gọi đó là p95 của toàn bộ dữ liệu. Giữ phân vị theo từng lượt, hoặc tổng hợp từ dữ liệu/histogram theo phương pháp của hệ thống đo.

### 7.2. Ghi dung lượng, nhưng không dùng dung lượng làm kết quả duy nhất

```bash
date -Is
LC_ALL=C free -m
awk '
/^(MemTotal|MemAvailable|AnonPages|Cached|Shmem|SwapTotal|SwapFree|Dirty|Writeback):/ {
    print
}' /proc/meminfo
```

`MemAvailable` là ước lượng khả dụng, khác với RAM trống. Các trường `meminfo` có những phần chồng lấp, không phải toàn bộ các lát độc lập để cộng lại. [Kernel: meminfo](https://docs.kernel.org/filesystems/proc.html#meminfo).

Ghi tối thiểu thời điểm, đơn vị và tải đang chạy. `free -m` dùng MiB. Những giá trị có hậu tố `kB` trong các trường bộ nhớ Linux được đổi sang MiB bằng cách chia 1.024.

### 7.3. Quan sát swap đang hoạt động

```bash
LC_ALL=C vmstat -w -t 1 11
```

Giữ dòng tiêu đề. Báo cáo đầu có các tốc độ/tỷ lệ từ lúc khởi động; các báo cáo sau phản ánh khoảng đo. Thông tin dung lượng bộ nhớ và số tác vụ là trạng thái tại thời điểm đọc, kể cả ở dòng đầu. Với cách chạy mặc định của procps-ng 4.0.4 dùng làm mốc ở đây, đọc `swpd` theo KiB và `si/so` theo KiB/s. [vmstat 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/vmstat.8).

Nếu công cụ hỗ trợ:

```bash
LC_ALL=C vmstat -y -w -t 1 10
```

có thể bỏ báo cáo đầu. Không cần đổi đơn vị bằng `-S` trong quy trình này; nếu đổi hoặc dùng phiên bản khác, xác minh lại đơn vị tại máy.

Ba điều phải tách:

```text
swpd: dung lượng đang nằm ở swap
si:   hoạt động đưa dữ liệu từ swap vào
so:   hoạt động đưa dữ liệu ra swap
```

Một ứng viên có `swpd` cao hơn nhưng `si/so` thấp trong giai đoạn đo không tự động tệ hơn. Một ứng viên có `swpd` thấp hơn nhưng ứng dụng phải đọc tệp nhiều hơn cũng không tự động tốt hơn.

### 7.4. Quan sát thời gian đình trệ do bộ nhớ

```bash
if [ -r /proc/pressure/memory ]; then
    date -Is
    cat /proc/pressure/memory
else
    printf '%s\n' 'Không quan sát được PSI memory.'
fi
```

Các `avg10/avg60/avg300` của PSI biểu diễn tỷ lệ thời gian đình trệ, không phải phần trăm RAM đã dùng. `some` và `full` phân biệt mức tác vụ bị ảnh hưởng; `total` là thời gian tích lũy theo microsecond. [Kernel: PSI](https://docs.kernel.org/accounting/psi.html).

Đọc PSI ở thời điểm gắn với cửa sổ ứng dụng. Giá trị trung bình theo cửa sổ gần đây có thể còn mang ảnh hưởng từ giai đoạn trước. Không gán một mẫu `avg300` ngay sau khi đổi tham số hoàn toàn cho giá trị vừa đổi.

### 7.5. Có thể mở rộng bằng bộ đếm, nhưng cần lấy chênh lệch

Khi cần theo dõi sự nạp lại trang tệp hoặc hoạt động thu hồi, có thể ghi các trường hiện có trên kernel:

```bash
date -Is
awk '
$1 ~ /^(pswpin|pswpout|pgmajfault|workingset_refault_file|workingset_refault_anon|pgscan_kswapd|pgscan_direct|pgsteal_kswapd|pgsteal_direct)$/ {
    print
}' /proc/vmstat
```

Các tên và sự hiện diện có thể khác theo kernel. Đây là bộ số liệu hệ thống, không trực tiếp định danh ứng dụng. `/proc/vmstat` chứa nhiều thống kê với ngữ nghĩa khác nhau; cần tra trường phù hợp trước khi diễn giải. [proc_vmstat(5)](https://man7.org/linux/man-pages/man5/proc_vmstat.5.html).

Với một bộ đếm tích lũy được xác nhận, cần lấy:

```text
mức tăng trong cửa sổ = giá trị cuối - giá trị đầu
tốc độ trung bình = mức tăng / thời gian thực đo
```

Không so tổng bộ đếm kể từ khởi động của hai máy hoặc hai lần khởi động rồi gọi đó là kết quả thử nghiệm. Không gộp mọi trường thành byte; một bộ đếm sự kiện không mang cùng đơn vị với dung lượng RAM.

`pgmajfault` cũng không phải “số lần swap-in của ứng dụng”. Nạp trang từ nguồn tệp có thể liên quan đến major fault. Hãy dùng nhiều bằng chứng phù hợp và tránh đặt nhãn nguyên nhân rộng hơn điều trường đo được.

## 8. Thử thay đổi tạm thời và giữ đường hoàn tác

Phần này thực sự thay đổi tham số kernel. Thực hiện trên máy ảo hoặc môi trường thử nghiệm mà bạn quản trị, sau khi đã có kế hoạch đo và điều kiện dừng. Trong bài không cần chạy thêm tải ép thiếu RAM.

### 8.1. Lưu giá trị hiện hành

Trong một phiên Bash:

```bash
swappiness_before=$(sysctl -n vm.swappiness)
printf 'Giá trị gốc: %s\n' "$swappiness_before"
```

Nếu lệnh đọc lỗi hoặc kết quả không phải một số nguyên hợp lệ, dừng phần thay đổi. Ghi giá trị gốc vào biên bản bên ngoài biến shell để không mất thông tin khi ngắt kết nối.

Có thể kiểm tra biến vừa đọc:

```bash
if [[ "$swappiness_before" =~ ^[0-9]+$ ]]; then
    printf 'Lệnh hoàn tác theo giá trị vừa đọc: sudo sysctl -w vm.swappiness=%s\n'         "$swappiness_before"
else
    printf '%s\n' 'Giá trị gốc không hợp lệ; chưa thực hiện thay đổi.'
fi
```

Kiểm tra này chỉ xác nhận hình thức số nguyên; phạm vi hỗ trợ vẫn phải được đối chiếu với kernel. Chỉ tiếp tục các bước dưới nếu đã lưu được giá trị gốc hợp lệ.

### 8.2. Áp dụng ứng viên đã chọn

Giả sử kế hoạch của bạn đã chọn 40 làm ứng viên để so với mức nền:

```bash
sudo sysctl -w vm.swappiness=40
sysctl vm.swappiness
```

`sysctl -w` ghi giá trị runtime. Nó không tự ghi tệp cấu hình khởi động. `sysctl -p` lại là thao tác nạp giá trị từ tệp, nên hai cách dùng cần được phân biệt. [sysctl(8)](https://man7.org/linux/man-pages/man8/sysctl.8.html).

Chỉ đánh dấu ứng viên được áp dụng nếu lệnh ghi thành công và đọc lại đúng giá trị. Nếu gặp `Permission denied`, hệ thống tệp chỉ đọc hoặc `Invalid argument`, giữ nguyên thông báo để xác định quyền, môi trường hoặc phạm vi giá trị; không chuyển sang thử ghi hàng loạt giá trị khác.

Không cần thay bằng lệnh dạng `sudo echo ... > /proc/sys/...`. Phép chuyển hướng của shell có quy tắc quyền riêng; `sysctl -w` rõ mục đích và cho đầu ra dễ đối chiếu hơn trong bài.

### 8.3. Đo sau giai đoạn làm nóng

Chạy cùng quy trình ứng dụng đã dùng cho mức nền. Trong cửa sổ đo, lấy cùng bộ số liệu: kết quả ứng dụng, `MemAvailable`, `vmstat`, PSI nếu có và các bộ đếm đã chọn.

Đừng chỉ chạy `free` ngay sau lệnh ghi rồi kết luận thành công vì con số “trông đẹp”. Tham số mới không xóa lịch sử đã hình thành, và nhiều đại lượng chỉ bộc lộ khác biệt khi tải liên quan xuất hiện.

### 8.4. Khôi phục giá trị gốc

Nếu vẫn ở đúng phiên Bash và biến đã được xác nhận:

```bash
if [[ "$swappiness_before" =~ ^[0-9]+$ ]]; then
    sudo sysctl -w "vm.swappiness=$swappiness_before"
    sysctl vm.swappiness
else
    printf '%s\n' 'Không có giá trị gốc hợp lệ; dùng biên bản đã ghi để hoàn tác.'
fi
```

Nếu đã mất phiên shell, dùng số gốc được ghi trong biên bản. Không tự thay bằng 60 chỉ vì đó là mặc định upstream; giá trị gốc của máy có thể khác.

Đọc lại phải đúng số cần khôi phục. Việc khôi phục tham số cũng không kéo ngay trạng thái cache và các trang swap trở về ảnh chụp ban đầu. Nếu ứng dụng còn bị ảnh hưởng, cần tiếp tục quan sát và xử lý theo kế hoạch vận hành; không coi đổi lại một số là bằng chứng mọi tác động đã kết thúc.

### 8.5. Không dùng thao tác “làm sạch” để che kết quả

Trong quy trình này không dùng `swapoff`, xóa cache, khởi động lại dịch vụ hoặc tắt ứng dụng để làm giảm SwapUsed trước khi chụp bảng kết quả.

Những thao tác đó thay điều kiện đo và có tác động riêng. Đặc biệt, vô hiệu hóa swap đang được dùng có thể đòi tài nguyên để đưa trang về; nó không phải bước phụ bắt buộc của việc đổi swappiness. Nếu một phép thử khác cần trạng thái đầu đặc biệt, phải được thiết kế và ghi nhận như một phương pháp riêng.

## 9. Đọc kết quả theo mục tiêu đã đặt

Một bảng nên giữ cả điều kiện, hiệu năng và hoạt động:

| Lượt | Swappiness | Tải và thời lượng | p95 | Thông lượng | Tỷ lệ lỗi | PSI/hoạt động đáng chú ý |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| A1 | Giá trị nền | Cùng mô tả tải | ... | ... | ... | ... |
| B1 | Ứng viên | Cùng mô tả tải | ... | ... | ... | ... |
| A2 | Giá trị nền | Cùng mô tả tải | ... | ... | ... | ... |

Nếu A1 và A2 khác xa nhau, môi trường hoặc tải có thể đã đổi. Đừng chọn B1 chỉ vì nó nằm giữa thời gian của hai lượt đó và có một số nhỏ hơn.

### 9.1. Phân biệt cải thiện và dao động

Giả sử p95 ở các lượt nền thường dao động 280–330 ms. Một lượt ứng viên đạt 300 ms chưa chứng minh cải thiện.

Nếu nhiều lượt tương đương đều cho ứng viên nằm khoảng 210–230 ms, trong khi các chỉ số khác đáp ứng giới hạn, đó là bằng chứng mạnh hơn. Cần nêu số lượt, điều kiện và khoảng dao động thay vì chỉ chọn lượt tốt nhất.

Không cần tuyên bố “tối ưu” cho toàn bộ hệ thống. Có thể kết luận hẹp và đúng:

> Ứng viên 40 tốt hơn mức nền 60 cho tải X trong các lượt thử đã mô tả; chưa kiểm tra tác động ở tải Y và giai đoạn sao lưu.

### 9.2. Ít swap hơn nhưng thất bại về hiệu năng

Nếu ứng viên làm giảm `so` mà tăng p95, giảm thông lượng hoặc tăng PSI, nó chưa đạt mục tiêu. Một giả thuyết để điều tra có thể là mất cache hữu ích, nhưng cần bằng chứng I/O hoặc nạp lại trang tương ứng.

Không chỉ nhìn “swap-out giảm 50%” rồi bỏ các chỉ số người dùng. Con số swap-out là bằng chứng cơ chế, không tự nó là điểm số thành công.

### 9.3. Không có khác biệt rõ

Có thể do:

- Tải chưa tạo nhu cầu thu hồi đáng kể.
- Cửa sổ không bao phủ pha có vấn đề.
- Nhiễu nền lớn hơn tác động của ứng viên.
- Chi phí chi phối nằm ở CPU, thiết bị hoặc một giới hạn khác.
- Lịch sử bộ nhớ giữa các lượt chưa được kiểm soát đủ.

Kết quả phù hợp có thể là giữ giá trị hiện tại. Không cần lưu một ứng viên lâu dài chỉ để ghi nhận đã “tuning”.

## 10. Chỉ lưu lâu dài sau khi ứng viên đã được kiểm chứng

Cấu hình runtime và cấu hình khởi động là hai trạng thái cần kiểm tra riêng:

| Thao tác | Hiệu lực cần hiểu |
| --- | --- |
| `sysctl vm.swappiness` | Đọc giá trị hiện hành |
| `sudo sysctl -w vm.swappiness=40` | Thay giá trị hiện hành |
| Ghi một dòng vào tệp `.conf` | Chuẩn bị một nguồn cấu hình, chưa tự chứng minh runtime đã đổi |
| `sudo sysctl -p /đường/dẫn/tệp.conf` | Nạp các thiết lập trong tệp được chỉ rõ |
| Cơ chế nạp lúc khởi động | Áp dụng chính sách cấu hình theo dịch vụ và thứ tự của máy |

Trong ví dụ tiếp theo, 40 vẫn chỉ là giá trị đã giả định vượt qua phép đo của môi trường thử nghiệm. Nếu ứng viên thực tế của bạn khác, dùng giá trị đã ghi nhận trong kế hoạch.

### 10.1. Tìm các khai báo hiện có trước

Có thể dùng tìm kiếm chỉ đọc trên các vị trí cấu hình thường gặp. Đoạn sau dùng Bash và `grep` có sẵn trên môi trường Ubuntu thông thường:

```bash
for config_dir in     /etc/sysctl.d     /run/sysctl.d     /usr/local/lib/sysctl.d     /usr/lib/sysctl.d     /lib/sysctl.d
do
    if [ -d "$config_dir" ]; then
        grep -RnsE --include='*.conf'             '^[[:space:]]*-?[[:space:]]*vm[./]swappiness[[:space:]]*='             "$config_dir"
    fi
done

if [ -f /etc/sysctl.conf ]; then
    grep -nE         '^[[:space:]]*-?[[:space:]]*vm[./]swappiness[[:space:]]*='         /etc/sysctl.conf
fi
```

Không có dòng khớp chỉ có nghĩa chưa tìm thấy khai báo theo mẫu tại các đường dẫn đọc được. Nếu có lỗi quyền, ghi lỗi; đừng xem đó là chứng minh không có cấu hình. Đây cũng không phải truy vết toàn bộ các script hoặc công cụ quản lý có thể ghi giá trị lúc chạy.

Một số thư mục có thể liên kết tới nhau, nên kết quả có thể lặp lại cùng một nguồn. Chưa cần xóa khai báo nào chỉ vì thấy hai đường dẫn giống nội dung.

### 10.2. Hiểu thứ tự thay vì đặt thêm số 99

Với `sysctl.d`, tên tệp và thư mục cùng ảnh hưởng thứ tự. Tệp cùng tên ở thư mục có ưu tiên cao hơn có thể che tệp ở thư mục khác; các tệp được chọn còn được sắp theo tên. Một khai báo đọc sau có thể ghi đè khai báo trước. [systemd: thứ tự sysctl.d](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html#Configuration%20Directories%20and%20Precedence).

Không coi `90-local-swappiness.conf` hay `99-custom.conf` là tên đảm bảo luôn thắng. Cần kiểm tra chính sách thực tế và công cụ nạp của máy. Riêng `sysctl --system` của procps còn có quy tắc liên quan `/etc/sysctl.conf`; cơ chế này không nên bị đồng nhất máy móc với mọi dịch vụ khởi động. [sysctl: system file precedence](https://man7.org/linux/man-pages/man8/sysctl.8.html#NOTES).

Nếu thiết lập đã được quản lý tập trung, cập nhật đúng nguồn quản lý đó thay vì tạo một tệp thủ công cạnh tranh. Nếu một tệp quản trị hiện có đã là nơi chủ đích đặt tham số, sửa đúng dòng ở đó và giữ lại nội dung gốc để hoàn tác.

### 10.3. Ví dụ dùng một tệp riêng trên máy thử nghiệm

Giả sử đã xác nhận chưa có nguồn quản lý khác và đường dẫn dưới đây chưa tồn tại:

```bash
swappiness_conf=/etc/sysctl.d/90-local-swappiness.conf
if sudo test -e "$swappiness_conf" || sudo test -L "$swappiness_conf"; then
    printf '%s\n' 'Đường dẫn đã tồn tại; đọc và xử lý cấu hình hiện có trước.'
else
    sudoedit "$swappiness_conf"
fi
```

Không tiếp tục bằng cách ghi đè nếu thông báo cho biết tệp đã tồn tại. `sudoedit` mở trình soạn thảo; nội dung của một tệp mới trong ví dụ là:

```ini
# Gia tri da kiem chung cho tai thu nghiem, xem bien ban do.
vm.swappiness = 40
```

Ghi biên bản thử nghiệm ở nơi quản trị phù hợp để giải thích tại sao chọn giá trị. Không cần nhét tất cả số liệu đo vào tệp sysctl.

Đọc lại trước khi nạp:

```bash
sudo cat /etc/sysctl.d/90-local-swappiness.conf
```

Chỉ nạp tệp sau khi đã xác nhận nội dung đúng và chỉ chứa các thiết lập được dự kiến. Trong ví dụ một tham số:

```bash
sudo sysctl -p /etc/sysctl.d/90-local-swappiness.conf
sysctl vm.swappiness
```

`sysctl -p` nạp các thiết lập có trong tệp, không chỉ riêng swappiness nếu bạn đã thêm các dòng khác. Không dùng `sysctl --system` như một cách kiểm tra chỉ đọc: nó áp dụng nhiều cấu hình hệ thống, có thể vượt quá thay đổi đang thử.

### 10.4. Kiểm tra tính bền vững đúng cách

Sau khi nạp tệp, kiểm tra runtime chỉ xác nhận trạng thái hiện hành. Để xác nhận sau khởi động, kiểm tra trong lần khởi động lại đã được lên lịch cho máy thử nghiệm:

```bash
sysctl vm.swappiness
```

Đối chiếu thêm dịch vụ nạp cấu hình và thông báo của nó nếu giá trị khác dự kiến. Không cần khởi động lại máy chủ đang phục vụ chỉ để hoàn thành bài học.

Nếu máy được quản lý bởi công cụ tự động, cần kiểm tra sau một chu kỳ áp dụng cấu hình của công cụ đó. Một giá trị đúng ngay sau lệnh thủ công vẫn có thể bị đổi sau vài phút.

## 11. Hoàn tác phải xử lý cả runtime và cấu hình lâu dài

Hai tình huống có cách hoàn tác khác nhau.

### 11.1. Chỉ thử runtime, chưa ghi tệp

Khôi phục số gốc đã lưu và đọc lại như phần 8. Không có tệp mới của thử nghiệm để gỡ. Chờ tải phù hợp và tiếp tục kiểm tra hiệu năng nếu đã có tác động.

### 11.2. Đã lưu tệp cấu hình

Nếu đã sửa một tệp quản trị hiện có, khôi phục đúng dòng hoặc nội dung gốc đã ghi nhận, giữ các thiết lập khác. Không xóa cả tệp chỉ để bỏ một dòng swappiness.

Nếu đã tạo riêng tệp một tham số ở ví dụ trên, có thể mở lại:

```bash
sudoedit /etc/sysctl.d/90-local-swappiness.conf
```

và chuyển dòng do thử nghiệm thêm thành chú thích:

```ini
# vm.swappiness = 40
```

Thao tác chú thích ngăn dòng đó đặt giá trị ở lần nạp sau; nó chưa khôi phục runtime. Tiếp theo khôi phục giá trị gốc hiện hành theo biên bản:

```bash
sudo sysctl -w "vm.swappiness=$swappiness_before"
sysctl vm.swappiness
```

Lệnh trên chỉ dùng khi `swappiness_before` vẫn là giá trị số hợp lệ đã lưu của phiên thử. Nếu biến đã mất, dùng số đã ghi, không dùng chuỗi rỗng.

Còn một điểm cần phân biệt: giá trị runtime gốc không luôn giống giá trị mà chính sách khởi động gốc sẽ áp dụng. Hoàn tác đầy đủ cần khôi phục đúng nguồn cấu hình ban đầu, rồi xác minh qua cơ chế quản lý/khởi động của máy khi phù hợp.

Không ghi trạng thái “đã hoàn tác hoàn toàn” chỉ vì tệp đã được sửa. Bản ghi cần nêu giá trị hiện hành, thay đổi cấu hình đã được rút lại và phần xác minh sau khởi động hoặc sau chu kỳ quản lý còn chờ nếu có.

## 12. Các môi trường làm thay đổi cách cân nhắc

### 12.1. Zram

Zram tạo thiết bị khối dựa trên RAM, lưu dữ liệu nén và có thể dùng làm swap. Điều đó thay đổi đường chi phí so với một thiết bị swap lưu trữ thông thường. [Kernel: zram](https://docs.kernel.org/admin-guide/blockdev/zram.html).

Nén có thể tiết kiệm dung lượng nhưng cũng dùng CPU và phụ thuộc khả năng nén dữ liệu. Không lấy dung lượng logic của thiết bị zram để cộng trực tiếp vào RAM vật lý như thể đó là tài nguyên độc lập.

Nếu so swappiness trên máy có zram, giữ nguyên cấu hình zram giữa các lượt và đo cả CPU lẫn hiệu năng. Đổi thuật toán nén cùng lúc sẽ tạo thêm một biến độc lập.

### 12.2. Zswap

Zswap là cache nén cho các trang đang đi ra swap, sử dụng một vùng RAM được cấp phát động và có thể đẩy trang xuống thiết bị swap phía sau. Nó đổi CPU lấy khả năng giảm I/O swap. Zswap không phải tên khác của zram. [Kernel: zswap](https://docs.kernel.org/admin-guide/mm/zswap.html).

Vì có tầng nén, hoạt động swap logic không nhất thiết tương ứng một-một với lượng I/O vật lý quan sát trên thiết bị. Khi diễn giải, ghi rõ có zswap và phương pháp đo.

Không bật/tắt zswap hoặc thay giới hạn vùng nén giữa hai lượt rồi quy kết quả chỉ cho swappiness.

### 12.3. Vì sao có thể xem xét giá trị trên 100?

Tài liệu kernel đề cập những thiết lập mà swap trong RAM hoặc đường swap nhanh hơn việc truy cập lại hệ thống tệp. Đó là lý do phạm vi không nên bị hiểu như một thang phần trăm dừng ở 100. [Cơ sở cân nhắc giá trị trên 100](https://docs.kernel.org/admin-guide/sysctl/vm.html#swappiness).

Điều này không tạo quy tắc “có zram thì đặt 150”. Vẫn cần kernel hỗ trợ, tải đại diện, đo CPU, độ trễ, thông lượng và các tác động khác. Một tỷ lệ tốc độ thiết bị lý tưởng cũng không thay cho chi phí thực tế của toàn bộ đường dữ liệu.

### 12.4. Máy ảo và host

Kernel khách thấy tài nguyên của máy ảo; host còn có thể chịu áp lực riêng. Nếu host đang tranh chấp CPU hoặc lưu trữ, thay đổi bên trong khách có thể không giải quyết nguyên nhân chi phối.

Giữ cùng cấp tài nguyên VM và ghi sự kiện thay đổi tài nguyên nếu có. Không đối chiếu một lượt khi host rảnh với một lượt khi nhiều VM sao lưu rồi gọi chênh lệch là hiệu ứng swappiness.

### 12.5. Container và cgroup

`vm.swappiness` là tham số kernel; không nên coi việc đọc nó trong container là một chính sách riêng chỉ dành cho container đó. Môi trường có thể chỉ cho đọc hoặc từ chối ghi, và không cần vượt hạn chế đó để học phần quan sát.

Trong cgroup v2, `memory.max`, `memory.high` và các giới hạn swap tác động tới phạm vi dịch vụ. `memory.swap.max` giới hạn dung lượng swap của cgroup; nó không cùng ngữ nghĩa với cân nhắc chi phí của swappiness. Giới hạn các cấp cha cũng có liên quan. [Kernel: memory controller cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory).

Không chuyển nguyên hướng dẫn `memory.swappiness` của cgroup v1 sang cgroup v2. Các giao diện chủ động thu hồi mới có thể có tùy chọn swappiness cho một yêu cầu riêng; đó cũng không phải một tệp `memory.swappiness` tương đương để đặt lâu dài theo cách cũ.

Ví dụ, một dịch vụ chạm giới hạn riêng trong khi host vẫn còn RAM cần được điều tra ở đúng cgroup và vòng đời dịch vụ. Giảm tham số toàn host có thể làm ảnh hưởng dịch vụ khác mà vẫn không giải thích được giới hạn đang gặp.

## 13. Ba bộ dữ liệu để luyện quyết định

Mỗi bộ sau là một thử nghiệm giả định độc lập. Không gộp số liệu giữa các bộ.

### Bộ A — Ứng viên đáng để xác minh thêm

Mỗi lượt có cùng tải và cửa sổ 10 phút sau làm nóng; các điều kiện còn lại được giữ theo kế hoạch.

| Lượt | Swappiness | p95 | Thông lượng | Tỷ lệ lỗi | PSI memory some avg60 điển hình |
| --- | ---: | ---: | ---: | ---: | ---: |
| A1 | 60 | 320 ms | 500 yêu cầu/s | 0% | 3.0% |
| B1 | 40 | 240 ms | 500 yêu cầu/s | 0% | 1.2% |
| A2 | 60 | 315 ms | 500 yêu cầu/s | 0% | 2.8% |
| B2 | 40 | 245 ms | 500 yêu cầu/s | 0% | 1.3% |

So riêng B1 với A1:

```text
mức giảm p95 tương đối
= (320 - 240) / 320 × 100
= 25%
```

Bảng có hai lượt mỗi điều kiện, chưa phải toàn bộ phạm vi mọi tải. Dữ liệu hỗ trợ tiếp tục xác minh ứng viên 40 cho tải đã mô tả. Trước khi lưu lâu dài, kiểm tra điều kiện dừng, chỉ số dịch vụ khác và pha tải chưa có trong bảng.

Các giá trị PSI ở đây là tỷ lệ thời gian, không phải tỷ lệ dung lượng RAM. Không cộng p95 và PSI thành một “điểm hiệu năng”.

### Bộ B — Giảm swap nhưng không đạt mục tiêu

Cùng một tải đọc tệp trong hai điều kiện giả định:

| Chỉ số | Nền 60 | Ứng viên 20 |
| --- | ---: | ---: |
| p95 | 300 ms | 420 ms |
| Thông lượng | 500 yêu cầu/s | 420 yêu cầu/s |
| Swap-out trung bình trong cửa sổ | 2 MiB/s | 0.5 MiB/s |
| Tỷ lệ lỗi | 0% | 0% |
| Dấu hiệu đọc lại dữ liệu tệp | Mức nền | Tăng rõ |

Phép tính:

```text
swap-out giảm = (2 - 0.5) / 2 × 100 = 75%
p95 tăng      = (420 - 300) / 300 × 100 = 40%
thông lượng giảm = (500 - 420) / 500 × 100 = 16%
```

Ứng viên giảm hoạt động swap nhưng làm kết quả ứng dụng xấu hơn. Nếu mục tiêu là giữ p95 và thông lượng, ứng viên này chưa đạt.

Dấu hiệu đọc lại tệp là hướng điều tra cơ chế. Bảng vẫn chưa tự chứng minh mọi chênh lệch đều do mất cache; cần dữ liệu đồng thời và phép lặp phù hợp. Không lưu 20 chỉ vì giảm được swap-out.

### Bộ C — Chưa có lý do thay cấu hình

Một máy khác có nhiều bộ nhớ khả dụng trong các pha đại diện; không thấy hoạt động swap đáng kể. p95 nền thường dao động 180–220 ms. Một lượt đổi từ 60 sang 40 đạt 205 ms.

205 ms nằm trong khoảng dao động đã quan sát. Chưa có bằng chứng cải thiện và chưa có nhu cầu thu hồi đủ để phép thử này đánh giá rõ khác biệt.

Quyết định phù hợp có thể là hoàn tác thử nghiệm và giữ mức nền. Ghi nhận “chưa phân biệt được tác động” tốt hơn khẳng định “40 tối ưu” từ một lượt.

## 14. Chẩn đoán những tình huống thường gặp

| Hiện tượng | Kiểm tra tiếp | Điều chưa nên làm |
| --- | --- | --- |
| `sysctl` báo không có khóa | Phạm vi môi trường, `/proc`, kernel và chính sách container | Đoán một tên khóa khác rồi ghi thử |
| Ghi báo lỗi quyền | Quyền quản trị và phạm vi máy thử nghiệm | Cố vượt giới hạn container |
| Giá trị runtime đúng rồi đổi lại | Nguồn quản lý cấu hình hoặc dịch vụ điều chỉnh | Tạo thêm nhiều tệp ghi đè |
| Sau khởi động giá trị khác | Cơ chế nạp, thứ tự tệp, nguồn quản lý | Kết luận kernel bỏ qua tham số |
| SwapUsed không giảm sau khi hạ giá trị | Hoạt động hiện tại, lịch sử trang, tải đang chạy | Tắt swap để làm bảng trông đúng |
| Không thấy khác biệt hiệu năng | Tính đại diện, thời lượng, nhiễu và nhu cầu thu hồi | Khẳng định ứng viên tối ưu |
| Swap ít hơn nhưng p95 xấu đi | Cache, I/O, PSI và phép lặp | Chỉ chọn chỉ số swap có lợi |
| Cả nền lẫn ứng viên đều rất chậm | Tài nguyên, working set, số worker, giới hạn riêng | Quét thêm hàng loạt giá trị trước khi hiểu tải |

### 14.1. Giữ lỗi nguyên nghĩa

`Invalid argument` có thể liên quan giá trị không hợp lệ; `Permission denied` liên quan quyền hoặc môi trường. Đừng ghi chung mọi lỗi thành “máy không hỗ trợ swappiness”.

Nếu phép ghi không thành công, không đưa lượt đó vào nhóm ứng viên như thể đã thay đổi. Đọc lại giá trị và đánh dấu lượt đo không hợp lệ cho phép so sánh dự kiến.

### 14.2. Không nối các cửa sổ khác điều kiện

Nếu ứng dụng được triển khai lại giữa chừng, số worker đổi hoặc host bắt đầu sao lưu, tách cửa sổ. Một nhận định “p95 cải thiện sau tuning” không đủ nếu đồng thời đã giảm một nửa tải.

Đối với dữ liệu tích lũy, một lần khởi động lại cũng tạo đường ranh. Không tính chênh lệch âm giữa bộ đếm trước và sau khởi động như một mức “giảm hoạt động” có lợi.

## 15. Mẫu biên bản điều chỉnh

```text
Môi trường:
- Máy / phạm vi host, VM hoặc container:
- Thời điểm, múi giờ:
- Kernel / phiên bản công cụ:
- RAM, loại swap, zram/zswap nếu đã xác minh:
- Giới hạn dịch vụ có liên quan:

Mục tiêu:
- Chỉ số ứng dụng cần cải thiện:
- Giới hạn không được vượt:
- Triệu chứng và pha tải cần bao phủ:

Mức nền:
- vm.swappiness runtime:
- Nguồn cấu hình lâu dài đã xác định:
- Bộ dữ liệu, tải, làm nóng, thời lượng:
- Các chỉ số ứng dụng và hệ thống:

Giả thuyết và ứng viên:
- Vì sao chọn hướng điều chỉnh:
- Giá trị ứng viên:
- Những điều kiện giữ nguyên:
- Điều kiện dừng:
- Giá trị gốc và cách hoàn tác:

Kết quả từng lượt:
- Giá trị đã đọc lại:
- Thời gian và tải thực tế:
- Chỉ số ứng dụng:
- MemAvailable / hoạt động swap / PSI:
- Sự kiện nền hoặc dữ liệu thiếu:

Quyết định:
- Giữ mức nền / đo thêm / chọn ứng viên:
- Bằng chứng hỗ trợ:
- Phạm vi chưa được kiểm tra:
- Runtime sau cùng:
- Tệp cấu hình đã thay đổi nếu có:
- Xác minh sau khởi động hoặc chu kỳ quản lý:
```

Một đoạn kết luận tốt có thể là:

> Với tải đọc tệp X, ứng viên 20 giảm swap-out nhưng tăng p95 40% và giảm thông lượng 16% trong bộ số thử nghiệm đã mô tả. Ứng viên chưa đạt mục tiêu; đã khôi phục runtime về mức nền đã ghi. Chưa lưu thay đổi lâu dài.

Hoặc:

> Các lượt đại diện chưa cho thấy khác biệt vượt dao động nền. Giữ cấu hình hiện tại và thu thập thêm tại pha cao điểm, thay vì lưu ứng viên từ một lượt thuận lợi.

Không cần che đi kết quả không cải thiện. Nó giúp loại bỏ một giả thuyết và tránh duy trì cấu hình khó giải thích.

## 16. Thực hành theo hai mức

### Mức 1 — Chỉ đọc, phù hợp khi chưa có máy thử nghiệm

1. Ghi thời gian, kernel và giá trị hiện hành.
2. Liệt kê swap bằng `swapon --show`.
3. Đọc `free -m` và một chuỗi `vmstat` có số báo cáo hữu hạn.
4. Đọc PSI nếu có.
5. Mô tả tải đang diễn ra và cửa sổ đã quan sát.
6. Viết một giả thuyết điều chỉnh hoặc nêu rõ chưa có lý do thay đổi.
7. Dùng các bộ dữ liệu trong bài để luyện quyết định.

Sản phẩm: một biên bản quan sát, không có thay đổi runtime hoặc tệp cấu hình. Không cần xin thêm quyền chỉ để xem các kết quả minh họa.

### Mức 2 — Thử tạm thời trên máy ảo do bạn quản trị

1. Chọn tải đã có quy trình và tài nguyên phù hợp; không dùng công cụ ép cạn RAM để tạo sự cố.
2. Ghi giá trị gốc cùng lệnh hoàn tác.
3. Đo mức nền theo cửa sổ đã định.
4. Áp dụng một ứng viên được chọn có lý do và đọc lại.
5. Làm nóng, đo cùng tải và ghi tác động tới các chỉ số khác.
6. Hoàn tác nếu điều kiện dừng xuất hiện hoặc ứng viên không đạt.
7. Đo lại mức nền nếu kế hoạch cần kiểm tra ảnh hưởng thứ tự.
8. Viết quyết định với phạm vi kết luận.

Sản phẩm: bảng so sánh và trạng thái cuối. Lưu lâu dài là bước riêng sau khi có bằng chứng đủ cho mục tiêu; không phải điều kiện bắt buộc để hoàn thành phần thử nghiệm.

### Phần mở rộng — Lưu và rút lại cấu hình

Chỉ thực hiện khi mức 2 có kết quả đủ rõ và bạn muốn luyện quản trị cấu hình trên máy thử nghiệm.

1. Tìm các khai báo và nguồn quản lý hiện có.
2. Chọn nơi sửa phù hợp; giữ nội dung gốc.
3. Ghi giá trị đã được kiểm chứng.
4. Đọc tệp, nạp phạm vi đã xem xét và kiểm tra runtime.
5. Luyện hoàn tác runtime lẫn khai báo vừa thay đổi.
6. Xác minh nguồn chính sách sau chu kỳ quản lý hoặc lần khởi động theo kế hoạch.

Sản phẩm: biết phân biệt “đã ghi tệp”, “đã áp dụng runtime” và “đã xác minh bền vững”. Ba trạng thái không được gộp thành một dấu thành công duy nhất.

## 17. Câu hỏi tự kiểm tra

Trả lời trước khi đọc phần gợi ý.

1. Swappiness 60 có nghĩa kernel chờ RAM dùng 60% rồi mới swap không?
2. Trong mô tả kernel hiện hành, mốc 100 biểu diễn điều gì?
3. Vì sao 0 không thể được dùng như tên khác của “swap đã tắt”?
4. Giảm swappiness có gọi ngay các trang đang ở swap trở lại RAM không?
5. Vì sao cần đọc giá trị gốc thay vì dùng 60 làm số hoàn tác cho mọi máy?
6. Một lượt đổi 60 → 40 trên máy dư RAM không cho khác biệt. Nên ghi nhận thế nào?
7. Nêu ba điều kiện cần giữ khi so mức nền với ứng viên.
8. Vì sao phải bỏ hoặc diễn giải riêng các tốc độ của dòng đầu `vmstat`?
9. PSI `some avg60=2.0` có phải nghĩa 2% RAM đang được dùng không?
10. Ứng viên giảm swap-out từ 2 xuống 0,5 MiB/s nhưng tăng p95 từ 300 lên 420 ms. Các thay đổi tương đối là bao nhiêu, và có đủ lý do chọn ứng viên không?
11. Một lượt p95=205 ms trong khi nền dao động 180–220 ms có chứng minh cải thiện không?
12. Ghi tệp `sysctl.d` có tự chứng minh runtime hiện tại và trạng thái sau khởi động đều đúng không?
13. Vì sao `sysctl --system` không phù hợp làm phép kiểm tra chỉ đọc một tham số?
14. Nếu đã chú thích dòng ứng viên trong tệp, tại sao vẫn cần xử lý runtime?
15. Có zram có đủ để chọn ngay swappiness 150 không?
16. Container chạm giới hạn riêng trong khi host còn RAM: cần xem thêm những gì?
17. Vì sao không thay zswap, số worker và swappiness cùng một lúc trong phép so sánh?
18. Kết quả nào cho phép quyết định giữ mức nền thay vì lưu giá trị mới?

## 18. Gợi ý tự đối chiếu

1. Không. Nó không phải ngưỡng phần trăm RAM để bắt đầu swap.
2. Đó là mốc giả định chi phí I/O tương đương trong mô tả của tham số, không phải mục tiêu dùng 100% swap.
3. Kernel vẫn có thể swap theo điều kiện thu hồi; giá trị không vô hiệu hóa các nguồn swap.
4. Không. Tham số mới không tự làm lại toàn bộ trạng thái bộ nhớ.
5. Máy có thể được đặt một giá trị khác bởi cấu hình hoặc quản trị; cần khôi phục trạng thái gốc đã ghi.
6. Ghi chưa phân biệt được tác động trong điều kiện và cửa sổ đó; không cần ép máy thiếu RAM để tạo khác biệt.
7. Ví dụ: cùng bộ dữ liệu, mức đồng thời, bản ứng dụng, tài nguyên, giai đoạn làm nóng và thời lượng.
8. Tốc độ của báo cáo đầu có ý nghĩa từ lúc khởi động, khác với các khoảng tiếp theo.
9. Không. Đó là tỷ lệ thời gian đình trệ trong cửa sổ PSI tương ứng.
10. Swap-out giảm 75%; p95 tăng 40%. Chưa đạt mục tiêu độ trễ chỉ vì hoạt động swap giảm.
11. Chưa. Giá trị nằm trong khoảng dao động nền; cần phép lặp và thiết kế đủ phân biệt.
12. Không. Cần nạp/đọc lại runtime và xác minh cơ chế lâu dài theo máy.
13. Nó áp dụng nhiều thiết lập từ cấu hình hệ thống, không chỉ đọc hoặc chỉ thay swappiness.
14. Bỏ khai báo không tự trả giá trị kernel hiện hành về số gốc; hai trạng thái phải được xử lý riêng.
15. Không. Cần hỗ trợ kernel, tải đại diện, chi phí CPU/nén và số đo ứng dụng.
16. Giới hạn/hạch toán của đúng cgroup và các cấp cha, sự kiện bộ nhớ, phạm vi swap và vòng đời dịch vụ.
17. Vì không tách được tác động của từng thay đổi khi kết quả khác đi.
18. Chưa có vấn đề cần giải quyết, ứng viên không cải thiện, nằm trong nhiễu, làm xấu chỉ số khác hoặc chưa được kiểm tra đủ đều có thể dẫn đến giữ mức nền.

## 19. Tiêu chí hoàn thành

Bạn đã nắm được bài khi có thể:

- Giải thích swappiness bằng đánh đổi chi phí thu hồi, không biến thành ngưỡng phần trăm RAM.
- Đọc giá trị runtime và phân biệt nó với cấu hình lâu dài.
- Nêu vì sao 0 không tắt swap và vì sao hạ giá trị không xóa SwapUsed ngay.
- Đặt một giả thuyết theo tải, cùng chỉ số ứng dụng và điều kiện dừng.
- Phân biệt dung lượng swap với hoạt động swap và thời gian đình trệ.
- Thử một ứng viên trong phạm vi kiểm soát, đọc lại và hoàn tác về số gốc.
- Nhận ra kết quả tốt ở một chỉ số có thể đi cùng kết quả xấu ở chỉ số khác.
- Lưu cấu hình đúng nguồn quản lý, xử lý thứ tự và xác minh bền vững khi phù hợp.
- Giữ kết luận trong phạm vi tải, thời gian và môi trường thực sự đã đo.

## 20. Tài liệu tra cứu

- [Kernel: swappiness](https://docs.kernel.org/admin-guide/sysctl/vm.html#swappiness): chi phí tương đối, khoảng giá trị và các mốc cần hiểu.
- [proc_sys_vm(5)](https://man7.org/linux/man-pages/man5/proc_sys_vm.5.html): các giao diện điều chỉnh bộ nhớ và những cơ chế khác không nên trộn vào cùng phép thử.
- [sysctl(8)](https://man7.org/linux/man-pages/man8/sysctl.8.html): đọc/ghi runtime, nạp tệp và thứ tự cấu hình của công cụ.
- [systemd: sysctl.d](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html): định dạng và thứ tự nạp cấu hình lúc khởi động.
- [swapon(8)](https://man7.org/linux/man-pages/man8/swapon.8.html): liệt kê swap với các cột rõ ràng.
- [vmstat trong procps-ng 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/vmstat.8): cách lấy mẫu và ý nghĩa nhóm trường.
- [Kernel: PSI](https://docs.kernel.org/accounting/psi.html): đo tác động đình trệ do thiếu tài nguyên.
- [Kernel: /proc](https://docs.kernel.org/filesystems/proc.html): dữ liệu bộ nhớ hệ thống.
- [proc_vmstat(5)](https://man7.org/linux/man-pages/man5/proc_vmstat.5.html): các trường thống kê bộ nhớ ảo.
- [Kernel: zram](https://docs.kernel.org/admin-guide/blockdev/zram.html) và [Kernel: zswap](https://docs.kernel.org/admin-guide/mm/zswap.html): hai cơ chế nén có vai trò khác nhau.
- [Kernel: cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): giới hạn và hạch toán trong phạm vi dịch vụ.

Đối chiếu tài liệu với kernel và công cụ trên máy, nhất là khi gặp hướng dẫn cũ giới hạn thang giá trị ở 100 hoặc hướng dẫn dành cho cgroup v1.
