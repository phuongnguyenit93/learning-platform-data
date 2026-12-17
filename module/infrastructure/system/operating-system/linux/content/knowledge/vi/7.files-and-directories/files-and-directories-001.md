# Cấu trúc thư mục Linux và vai trò của /etc, /var, /usr, /home

## Mục tiêu và phạm vi

Khi làm việc với Ubuntu, bạn thường gặp một cây thư mục có nhiều tên ngắn như `/etc`, `/var` hoặc `/usr`. Hiểu vai trò của chúng giúp bạn tìm đúng cấu hình, xác định dữ liệu cần sao lưu và tránh xóa nhầm trạng thái hệ thống khi xử lý ổ đĩa đầy.

Sau bài học, bạn có thể:

- Giải thích cách cây thư mục bắt đầu tại `/` và mở rộng qua các điểm gắn hệ thống tệp.
- Phân biệt vai trò chính của `/etc`, `/var`, `/usr` và `/home`.
- Nhận diện những thư mục liên quan như `/root`, `/run`, `/tmp`, `/boot`, `/dev`, `/proc` và `/sys`.
- Hiểu vì sao một ứng dụng có thể đặt tệp ở nhiều nhánh khác nhau.
- Khảo sát cấu trúc thật trên Ubuntu bằng các lệnh chỉ đọc.
- Phân loại dữ liệu để chọn hướng quản trị phù hợp mà chưa sửa hoặc xóa tệp hệ thống.

Bài này học về vị trí và mục đích. Các ví dụ không yêu cầu chỉnh cấu hình mạng, sửa phân vùng, cài phần mềm hay thay quyền. Khi một thư mục ví dụ không có trên máy, hãy ghi nhận theo cấu hình thực tế thay vì tự tạo cho giống tài liệu.

## 1. Một cây thư mục bắt đầu tại /

Dấu `/` riêng là thư mục gốc của cây đường dẫn đang nhìn thấy. Một đường dẫn tuyệt đối bắt đầu tại đây, chẳng hạn `/etc/hosts` hoặc `/home/linh/Documents`.

Cây minh họa trên một máy Ubuntu có thể gồm:

```text
/
├── bin       → có thể là liên kết đến usr/bin
├── boot/
├── dev/
├── etc/
├── home/
│   └── linh/
├── lib       → có thể là liên kết đến usr/lib
├── media/
├── mnt/
├── opt/
├── proc/
├── root/
├── run/
├── sbin      → có thể là liên kết đến usr/sbin
├── srv/
├── sys/
├── tmp/
├── usr/
│   ├── bin/
│   ├── lib/
│   ├── local/
│   ├── sbin/
│   └── share/
└── var/
    ├── cache/
    ├── lib/
    ├── log/
    ├── spool/
    └── tmp/
```

Đây là sơ đồ học tập, không phải danh sách bắt buộc mọi máy đều có giống hệt. Bản cài tối giản, máy chủ, container, kiến trúc CPU và phương pháp cài ứng dụng có thể tạo những khác biệt.

Các quy ước phổ biến được mô tả trong [Filesystem Hierarchy Standard, gọi tắt là FHS](https://specifications.freedesktop.org/fhs/latest/). Khi quản trị một phần mềm cụ thể, vẫn phải kiểm tra tài liệu của phần mềm và cách đóng gói trên bản phân phối đang dùng.

### Cây đường dẫn không đồng nghĩa một ổ đĩa

Một hệ thống tệp khác có thể được gắn vào một thư mục, gọi là mount point hay điểm gắn. Ví dụ minh họa:

```text
/             nằm trên hệ thống tệp A
/home         là điểm gắn của hệ thống tệp B
/mnt/archive  là điểm gắn của hệ thống tệp C
```

Người dùng vẫn truy cập bằng một cây bắt đầu tại `/`. Không cần có ký hiệu ổ kiểu `C:` hoặc `D:` trong đường dẫn Linux thông thường.

Tuy nhiên, nhìn tên `/home` không chứng minh nó đang nằm trên một phân vùng riêng. Nó có thể chỉ là thư mục trong cùng hệ thống tệp với `/`, một hệ thống tệp khác hoặc vùng lưu trữ mạng. Phải kiểm tra trạng thái mount thực tế.

Nếu một volume dự kiến gắn ở `/home` nhưng chưa gắn, thư mục nền bên dưới có thể không chứa dữ liệu bạn mong đợi. Đừng kết luận dữ liệu đã bị xóa chỉ từ việc nhìn thấy một thư mục trống; cũng không tự gắn hoặc định dạng thiết bị trong bài khảo sát này.

## 2. Bốn nhánh chính trả lời bốn câu hỏi khác nhau

| Nhánh | Câu hỏi hữu ích | Nhóm dữ liệu điển hình |
|---|---|---|
| `/etc` | Máy này được cấu hình hoạt động thế nào? | Cấu hình hệ thống và cấu hình dịch vụ của máy |
| `/var` | Những dữ liệu nào phát sinh hoặc thay đổi khi hệ thống chạy? | Trạng thái ứng dụng, log, cache, hàng đợi |
| `/usr` | Hệ thống đã cài những tài nguyên phần mềm nào? | Chương trình, thư viện, tài liệu và tài nguyên dùng chung |
| `/home` | Dữ liệu và cấu hình cá nhân của người dùng nằm ở đâu? | Các thư mục nhà của người dùng thông thường |

Đây là cách định hướng, không phải phép phân loại mọi tệp chỉ bằng tên. Một cấu hình có thể là liên kết đến nơi khác; ứng dụng có thể hỗ trợ nhiều cách triển khai. Luôn đọc đường dẫn đầy đủ và nhận diện loại đối tượng thực tế.

Một chương trình vừa có tệp thực thi, vừa có cấu hình, dữ liệu và log. Vì vậy, “thư mục của ứng dụng” thường không phải một nơi duy nhất chứa tất cả thành phần.

## 3. /etc: cấu hình dành cho hệ thống hiện tại

`/etc` chủ yếu chứa cấu hình điều khiển hoạt động của hệ thống và các chương trình trên máy. Cấu hình có thể nằm trong một tệp hoặc trong thư mục con theo thành phần. Vai trò này được mô tả tại [FHS: /etc](https://specifications.freedesktop.org/fhs/latest/etc.html).

Các ví dụ thường gặp trên Ubuntu:

| Đường dẫn | Vai trò để nhận diện |
|---|---|
| `/etc/hosts` | Ánh xạ tên máy tĩnh theo cấu hình cục bộ |
| `/etc/fstab` | Khai báo hệ thống tệp cần gắn theo cấu hình |
| `/etc/apt/` | Cấu hình liên quan trình quản lý gói APT |
| `/etc/netplan/` | Nơi có thể chứa các khai báo Netplan của máy |
| `/etc/systemd/system/` | Cấu hình unit và tùy biến systemd do quản trị viên đặt tại tầng hệ thống |

Chỉ có đường dẫn chưa đủ để kết luận cấu hình có hiệu lực. Chẳng hạn một tệp Netplan có thể được công cụ quản lý khác sinh ra; sửa bản sinh tự động có thể bị ghi đè. Một dịch vụ cũng có thể đọc nhiều tệp với thứ tự ưu tiên riêng.

### Khi nào nên tìm trong /etc?

Ví dụ máy Ubuntu cần kiểm tra một tên máy được khai báo cục bộ. Bạn có thể bắt đầu từ tệp liên quan thay vì tìm trong toàn bộ `/usr`:

```bash
ls -l /etc/hosts
```

Lệnh cho biết thông tin đối tượng, không sửa nội dung. Nếu cần đọc một cấu hình để chẩn đoán, hãy chọn đúng tệp và xem xét độ nhạy cảm trước khi chia sẻ. Không chép toàn bộ `/etc` vào báo cáo công khai: nó có thể chứa khóa, thông tin tài khoản hoặc cấu hình nội bộ.

### Cấu hình hệ thống và cấu hình cá nhân

Một ứng dụng có thể có cấu hình hệ thống ở `/etc` và cấu hình người dùng trong thư mục nhà. Nếu chỉ một tài khoản gặp hành vi khác, nên so sánh tầng cấu hình cá nhân trước khi thay một tệp ảnh hưởng mọi người dùng.

Ngược lại, cất tệp cấu hình mạng của máy trong Documents không khiến dịch vụ tự đọc nó. Vị trí hợp lệ phải do công cụ cấu hình quy định, không do tên tệp trông có vẻ phù hợp.

Trước khi sửa cấu hình thật, cần biết ai quản lý tệp, cách kiểm tra cú pháp, cách áp dụng và cách hoàn tác. Bài này chỉ nhận diện các đường dẫn, chưa thực hiện những thay đổi đó.

## 4. /var: dữ liệu biến đổi, nhiều loại cần được giữ

`/var` dành cho những dữ liệu thay đổi trong quá trình hoạt động, chẳng hạn log, trạng thái ứng dụng và hàng đợi. Đặc điểm “thay đổi” không đồng nghĩa “không quan trọng” hoặc “sẽ bị xóa khi reboot”. Xem khái quát tại [FHS: cây /var](https://specifications.freedesktop.org/fhs/latest/varHierarchy.html).

### 4.1. /var/log: lịch sử và thông tin chẩn đoán

`/var/log` chứa các tệp hoặc thư mục log theo cấu hình hệ thống. Không phải log nào cũng là văn bản để đọc bằng `cat`; định dạng và công cụ đọc phụ thuộc nguồn log. Vai trò chung được nêu trong [FHS: /var/log](https://specifications.freedesktop.org/fhs/latest/varLog.html).

Một log đang lớn cần được điều tra: thành phần nào đang ghi, tốc độ tăng, chính sách luân chuyển và thời gian lưu. Xóa cả thư mục log chỉ vì nó nằm trong `/var` có thể mất bằng chứng của sự cố và gây vấn đề cho chương trình đang dùng nó.

Ví dụ khảo sát cấp đầu:

```bash
ls -ld /var/log
ls -l /var/log
```

Một số nội dung có thể không được phép đọc bằng tài khoản thường. Ghi nhận giới hạn quyền thay vì mặc định dùng `sudo` để mở mọi tệp.

### 4.2. /var/lib: trạng thái bền vững của ứng dụng và hệ thống

`/var/lib` chứa trạng thái mà các chương trình duy trì qua những lần chạy. Nó có thể bao gồm dữ liệu quan trọng hoặc thông tin hỗ trợ quản lý gói. FHS phân biệt loại trạng thái này với log và hàng đợi tại [mục /var/lib](https://specifications.freedesktop.org/fhs/latest/varLib.html).

Trên Ubuntu, `/var/lib/dpkg` là ví dụ điển hình về thông tin do công cụ quản lý gói duy trì. Nó không phải nơi để người dùng tự chỉnh cấu hình một gói bằng cách xóa hoặc sửa các tệp tùy ý.

Nếu một dịch vụ lưu cơ sở dữ liệu trong nhánh trạng thái, xóa nó có thể làm mất dữ liệu của dịch vụ. Sao lưu dữ liệu đang hoạt động còn cần cơ chế nhất quán của ứng dụng; chép một thư mục vào bất kỳ thời điểm nào chưa chắc tạo ra bản sao có thể khôi phục.

### 4.3. /var/cache: dữ liệu có thể tái tạo theo thiết kế ứng dụng

Cache giúp tránh tính toán hoặc tải lại dữ liệu. Theo vai trò được mô tả trong [FHS: /var/cache](https://specifications.freedesktop.org/fhs/latest/varCache.html), ứng dụng cần có khả năng tạo lại dữ liệu cache phù hợp.

Điều này không biến mọi thao tác xóa thủ công thành bước dọn dẹp tốt. Cần phân biệt đúng cache với dữ liệu trạng thái, biết công cụ nào sở hữu và ưu tiên phương thức dọn được công cụ hỗ trợ. Dọn cache có thể làm lần chạy sau chậm hơn hoặc cần tải lại dữ liệu.

### 4.4. /var/spool và /var/tmp

Hàng đợi trong `/var/spool` có thể biểu thị công việc chưa được xử lý, chẳng hạn một hệ thống in hoặc thư có cấu hình hàng đợi tương ứng. “Đang chờ xử lý” không phải “rác”.

`/var/tmp` dành cho dữ liệu tạm có nhu cầu tồn tại lâu hơn những tệp tạm ngắn hạn. Không coi nó là kho lưu trữ vĩnh viễn: hệ thống vẫn có thể áp dụng chính sách dọn theo thời gian.

Khi thấy `/var` chiếm nhiều dung lượng, phải tách các nhánh trước khi quyết định. Log, database, cache và hàng đợi có yêu cầu xử lý khác nhau.

## 5. /usr: chương trình và tài nguyên phần mềm dùng chung

`/usr` là nhánh lớn chứa tài nguyên phần mềm của hệ thống, thường không được ứng dụng ghi dữ liệu làm việc thường xuyên vào đó. Cài đặt và cập nhật phần mềm vẫn có thể làm thay đổi nội dung. Không suy ra rằng `/usr` luôn được mount chỉ đọc; cần kiểm tra hệ thống cụ thể. FHS mô tả vai trò thiết kế của nhánh này tại [The /usr Hierarchy](https://specifications.freedesktop.org/fhs/latest/usrHierarchy.html).

`/usr` không phải cách viết ngắn của thư mục cá nhân mà bạn nên dùng thay `/home`. Một tài khoản tên `linh` không nên tự tạo `/usr/linh` để lưu tài liệu.

### Các nhánh thường cần nhận diện

| Nhánh | Mục đích điển hình |
|---|---|
| `/usr/bin` | Nhiều chương trình gọi từ dòng lệnh |
| `/usr/sbin` | Các chương trình quản trị hệ thống theo cách tổ chức của bản phân phối |
| `/usr/lib` và các nhánh liên quan kiến trúc | Thư viện, thành phần nội bộ và tài nguyên của phần mềm |
| `/usr/share` | Dữ liệu phần mềm không phụ thuộc kiến trúc theo quy ước tương ứng |
| `/usr/share/doc` | Tài liệu đi kèm các gói |
| `/usr/local` | Nhánh dành cho phần mềm hoặc tài nguyên được quản trị cục bộ |

`/usr/share` không có nghĩa đây là nơi người dùng được tùy ý chia sẻ mọi tài liệu cho nhau. Nó có quy ước cho tài nguyên phần mềm; xem [FHS: /usr/share](https://specifications.freedesktop.org/fhs/latest/usrShare.html).

Quyền chạy một công cụ không chỉ phụ thuộc nó nằm trong `bin` hay `sbin`. Một chương trình quản trị có thể cho phép tài khoản thường xem trạng thái nhưng đòi thêm quyền khi thay đổi hệ thống. Vị trí hỗ trợ nhận diện mục đích, còn quyền và hành vi phải được kiểm tra riêng.

### /usr/local dành cho quản lý cục bộ

Nhánh `/usr/local` cho phép tách tài nguyên do quản trị viên cài và quản lý cục bộ khỏi những vị trí tiêu chuẩn do bản phân phối quản lý. Có thể có `/usr/local/bin`, `/usr/local/lib` và các thư mục con khác. Tham khảo [FHS: /usr/local](https://specifications.freedesktop.org/fhs/latest/usrLocal.html).

Đây không phải yêu cầu chép mọi phần mềm tải về vào đó. Trước khi cài, cần chọn phương pháp được phần mềm hỗ trợ, kiểm tra nguồn và lập cách cập nhật hoặc gỡ. Phần mềm đóng gói theo dạng khác cũng có thể sử dụng những vị trí khác.

Không sửa trực tiếp một chương trình hoặc tài nguyên do gói quản lý chỉ để thay cấu hình: cập nhật gói có thể ghi lại tệp đó. Nếu muốn tùy biến một dịch vụ, tìm cơ chế cấu hình hoặc override được dịch vụ hỗ trợ.

### Vì sao /bin và /usr/bin có thể cùng dẫn đến một nơi?

Nhiều hệ Debian/Ubuntu dùng cách tổ chức merged-/usr: các đường dẫn như `/bin`, `/sbin` hoặc `/lib` có thể là liên kết đến nhánh tương ứng dưới `/usr`. Mục đích là thống nhất vị trí thực và giữ các đường dẫn tương thích. Cơ chế được mô tả tại [Debian Wiki: UsrMerge](https://wiki.debian.org/UsrMerge).

Kiểm tra bằng thao tác chỉ đọc:

```bash
ls -ld /bin /sbin /lib
readlink -f /bin
```

Ví dụ, nếu `/bin` là liên kết tới `usr/bin`, đó không phải thư mục bản sao cần xóa để tiết kiệm dung lượng. Không thay liên kết hoặc tự di chuyển tệp hệ thống để làm cấu trúc giống một sơ đồ cũ. Kết quả có thể khác theo bản cài và kiến trúc; ghi lại đối tượng thực tế trên máy.

## 6. /home: dữ liệu và cấu hình của người dùng

`/home` thường chứa các thư mục nhà của người dùng thông thường, ví dụ `/home/linh`. Vị trí nhà có thể được quản trị khác đi, nên chương trình không nên mặc định mọi tài khoản đều có nhà tại `/home/ten_tai_khoan`. FHS nêu điều này ở [mục /home](https://specifications.freedesktop.org/fhs/latest/home.html).

Trong shell hiện tại, kiểm tra vị trí nhà bằng:

```bash
printf '%s\n' "$HOME"
ls -ld -- "$HOME"
```

Thư mục nhà có thể chứa tài liệu, mã nguồn, tải xuống và cấu hình cá nhân. Những tên bắt đầu bằng dấu chấm như `.bashrc` hoặc `.config` thường không hiện trong danh sách mặc định của `ls`.

```bash
ls -A -- "$HOME"
```

Chỉ xem cục bộ; không cần đưa toàn bộ danh sách cá nhân vào báo cáo. Dấu chấm đầu tên không mã hóa hoặc tự bảo vệ tệp. Quyền, cơ chế bảo mật và nội dung vẫn cần được xử lý riêng.

### Một số nhóm dữ liệu trong thư mục nhà

| Nhóm | Ví dụ để nhận diện |
|---|---|
| Tài liệu cá nhân | Documents, mã nguồn dự án hoặc các thư mục do bạn tạo |
| Cấu hình người dùng | `.bashrc`, các nhánh cấu hình của ứng dụng |
| Dữ liệu và trạng thái ứng dụng | Lịch sử, hồ sơ hoặc dữ liệu do ứng dụng lưu cho tài khoản |
| Cache cá nhân | Dữ liệu ứng dụng có thể tạo lại theo thiết kế của nó |

Không đồng nhất “tệp ẩn” với “cache có thể xóa”. Một thư mục cấu hình hoặc hồ sơ ứng dụng bị xóa có thể làm mất tùy chỉnh, lịch sử hoặc dữ liệu quan trọng.

Các thư mục như Documents có thể mang tên khác theo cách cấu hình desktop. Dùng `$HOME` hoặc cơ chế xác định thư mục của ứng dụng thay vì gõ cứng tên tài khoản và tên thư mục từ máy mẫu.

### /root khác / và khác /home

`/root` thường là thư mục nhà của tài khoản quản trị root. `/` là gốc cây đường dẫn. `/home` là nơi thường chứa thư mục nhà người dùng thông thường. Ba khái niệm này không thay thế nhau.

Chạy `cd /` không chuyển bạn thành root. Một tài khoản thường có thể liệt kê nhiều thư mục gốc nhưng không được phép ghi vào chúng. Ngược lại, có quyền ghi ở một vị trí không có nghĩa vị trí ấy phù hợp để lưu một loại dữ liệu bất kỳ.

## 7. Những nhánh khác giúp đọc đúng bản đồ hệ thống

Các đường dẫn bổ sung có vai trò khác với bốn nhánh chính. Tổng quan hiện đại cho hệ dùng systemd có tại [file-hierarchy của systemd](https://www.freedesktop.org/software/systemd/man/256/file-hierarchy.html).

| Đường dẫn | Vai trò cần nhớ ở mức định hướng |
|---|---|
| `/boot` | Tài nguyên phục vụ khởi động theo cách cài của máy |
| `/run` | Dữ liệu thời gian chạy, thường được tạo lại sau khởi động |
| `/tmp` | Tệp tạm; không dựa vào nó để giữ dữ liệu bền vững |
| `/dev` | Các nút thiết bị và đối tượng giao tiếp liên quan |
| `/proc` | Giao diện thông tin tiến trình và kernel qua hệ thống tệp ảo |
| `/sys` | Giao diện về thiết bị và các thành phần kernel qua hệ thống tệp ảo |
| `/media` | Vị trí thường dùng cho điểm gắn thiết bị rời theo môi trường desktop |
| `/mnt` | Vị trí thường dùng cho điểm gắn do quản trị viên bố trí |
| `/opt` | Nhánh có thể dùng cho các gói ứng dụng bổ sung |
| `/srv` | Dữ liệu phục vụ bởi các dịch vụ theo tổ chức của máy |

Không coi các tệp trong `/proc` hay `/sys` như tài liệu văn bản bình thường cần chép hết vào một bản sao lưu. Một số đối tượng ở các nhánh giao tiếp với kernel có tác dụng khi ghi; bài này không ghi vào chúng.

`/tmp` không nhất thiết luôn là RAM và không phải mọi máy đều dọn nó theo cùng một lịch. `/run` và `/var` cũng không nên bị gộp thành một loại chỉ vì cùng chứa dữ liệu thay đổi: dữ liệu thời gian chạy và trạng thái cần giữ qua reboot có vòng đời khác nhau.

Với máy UEFI, ESP có thể được gắn ở một đường dẫn con như `/boot/efi` tùy cách cài. Chỉ nhìn `/boot` chưa xác định được cấu trúc phân vùng; dùng thông tin mount để đối chiếu. Không sửa hoặc dọn tệp khởi động trong bài học này.

## 8. Một ứng dụng có thể trải ra nhiều nhánh

Giả sử bạn đang thiết kế cách bố trí cho một dịch vụ giả lập tên `demo-agent`. Bảng sau là phương án minh họa theo loại dữ liệu, không khẳng định có gói Ubuntu thật tên đó:

| Thành phần giả lập | Vị trí minh họa | Lý do phân loại |
|---|---|---|
| Chương trình do gói cài | `/usr/bin/demo-agent` | Tệp thực thi thuộc tài nguyên phần mềm |
| Cấu hình riêng của máy | `/etc/demo-agent/agent.conf` | Điều khiển hoạt động theo cấu hình máy |
| Trạng thái cần giữ | `/var/lib/demo-agent/` | Dữ liệu sống qua những lần chạy |
| Log | `/var/log/demo-agent/` | Ghi nhận hoạt động theo cách cấu hình logging |
| Dữ liệu thời gian chạy | `/run/demo-agent/` | Chỉ cần cho phiên hoạt động hiện tại |
| Cấu hình cá nhân của tiện ích đi kèm | Trong thư mục nhà, theo quy ước tiện ích | Không nhất thiết áp dụng cho toàn hệ thống |

Nếu muốn sao lưu dịch vụ, chỉ chép chương trình dưới `/usr` chưa đủ. Bạn cần xem cấu hình, dữ liệu trạng thái và phương pháp sao lưu mà dịch vụ hỗ trợ. Nếu muốn đổi hành vi, sửa log không thay đổi cấu hình. Nếu muốn gỡ dịch vụ, xóa tệp thực thi riêng lẻ không tương đương quy trình gỡ gói.

Đường dẫn cụ thể phải do tài liệu và cách triển khai quyết định. Một phần mềm cài riêng cho tài khoản có thể có bố trí khác một dịch vụ được APT cài cho toàn máy. Cách phân loại dữ liệu vẫn giúp bạn đặt đúng câu hỏi khi gặp cấu trúc mới.

## 9. Khảo sát Ubuntu bằng các lệnh chỉ đọc

### 9.1. Nhận diện các thư mục và liên kết

```bash
pwd
ls -ld / /etc /var /usr /home
ls -ld /bin /sbin /lib
printf 'Thu muc nha: %s\n' "$HOME"
ls -ld -- "$HOME"
```

`ls -d` hiển thị thông tin về chính thư mục được nêu, thay vì liệt kê nội dung bên trong. Kết hợp `-l`, bạn có thể thấy loại đối tượng, quyền và liên kết nếu có.

Nếu `/home` không tồn tại trong một môi trường tối giản hoặc container, ghi nhận điều đó. Không tự tạo thêm thư mục hệ thống để làm đầu ra giống ví dụ.

### 9.2. Kiểm tra hệ thống tệp chứa một đường dẫn

Nếu có công cụ `findmnt`, dùng:

```bash
findmnt -T /etc -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt -T /var -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt -T /usr -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt -T "$HOME" -o TARGET,SOURCE,FSTYPE,OPTIONS
```

`-T` tìm hệ thống tệp bao phủ đường dẫn được chỉ định. Nếu kết quả cho `/etc` có TARGET là `/`, điều đó có thể cho thấy `/etc` nằm trong hệ thống tệp gốc chứ không phải một mount riêng.

Để hỏi đúng một thư mục có phải điểm gắn riêng đang hoạt động hay không:

```bash
findmnt --mountpoint /home
```

Không có kết quả cần được đọc trong ngữ cảnh công cụ và trạng thái máy; nó không tự chứng minh `/home` bị hỏng hoặc dữ liệu người dùng không tồn tại. Trên hệ thống dùng automount hoặc môi trường cô lập, kết quả còn phụ thuộc nơi và thời điểm kiểm tra.

### 9.3. Xem dung lượng của hệ thống tệp

```bash
df -h / /var /usr "$HOME"
```

`df` báo dung lượng của hệ thống tệp chứa đường dẫn, không phải tổng kích thước nội dung riêng của từng thư mục. Nhiều dòng có thể cùng trỏ tới một hệ thống tệp. Không cộng những dung lượng lặp đó để tính tổng ổ đĩa.

Nếu `/home` ở một volume khác với `/var`, dọn tài liệu trong `/home` có thể không giải phóng chỗ ở volume đang chứa `/var`. Đây là lý do cần biết cả loại dữ liệu lẫn cấu trúc mount trước khi xử lý dung lượng.

Việc đo nội dung thư mục bằng `du` là một phép khảo sát khác, có thể tốn I/O và gặp giới hạn quyền. Bạn không cần quét đệ quy toàn bộ `/` để hoàn thành bài này.

## 10. Thực hành lập bản đồ máy của bạn

### Yêu cầu A — Khảo sát không ghi thay đổi

Trên máy Ubuntu được phép sử dụng, thực hiện các lệnh ở phần 9 bằng tài khoản thường. Lập bảng của riêng bạn:

| Đường dẫn | Có tồn tại? | Thư mục hay liên kết? | Hệ thống tệp bao phủ | Vai trò chính |
|---|---|---|---|---|
| `/etc` | Tự điền | Tự điền | Tự điền | Tự giải thích |
| `/var` | Tự điền | Tự điền | Tự điền | Tự giải thích |
| `/usr` | Tự điền | Tự điền | Tự điền | Tự giải thích |
| `/home` | Tự điền | Tự điền | Tự điền | Tự giải thích |
| Giá trị `$HOME` | Tự điền | Tự điền | Tự điền | Tự giải thích |

Nếu công cụ không có hoặc bị giới hạn, ghi nguyên nhân quan sát được; không cài thêm gói chỉ để làm bảng này. Không đưa khóa, mật khẩu hoặc toàn bộ thông tin cá nhân vào báo cáo.

### Yêu cầu B — Xem một ví dụ cho mỗi loại

Chọn các đối tượng có sẵn, dùng `ls -ld` hoặc `ls -l` để nhận diện:

- Một cấu hình trong `/etc`, chẳng hạn `/etc/hosts` nếu có.
- Một nhánh trong `/var` như `/var/log` hoặc `/var/lib`.
- Một nhánh tài nguyên phần mềm như `/usr/bin` hoặc `/usr/share/doc`.
- Thư mục nhà của chính tài khoản.

Với mỗi đối tượng, viết một câu giải thích vì sao vị trí của nó hợp với vai trò. Không cần mở nội dung nhạy cảm và không suy luận rằng mọi đường dẫn ví dụ đều bắt buộc tồn tại.

### Yêu cầu C — So sánh cây và thiết bị lưu trữ

Dựa vào `findmnt` và `df`:

1. `/etc` và `/var` có đang được bao phủ bởi cùng một hệ thống tệp không?
2. Thư mục nhà có trên hệ thống tệp khác với `/` không?
3. Nếu hai dòng `df` có cùng nguồn và số liệu, bạn có nên cộng chúng không?
4. Có thể xác định `/home` là một phân vùng riêng chỉ từ kết quả `ls /` không?

Trình bày dựa trên bằng chứng máy của bạn. Không đổi mount để làm kết quả giống một mô hình nhất định.

## 11. Bài tập phân loại và tình huống

### Bài 1 — Ghép loại dữ liệu với nhánh

Chọn nhánh phù hợp nhất trong mô hình học tập, rồi giải thích:

1. Tài liệu học tập riêng của một người dùng thông thường.
2. Tệp cấu hình áp dụng cho một dịch vụ của máy.
3. Dữ liệu trạng thái của dịch vụ cần giữ sau khởi động lại.
4. Tài liệu hướng dẫn do một gói phần mềm cài kèm.
5. Bản ghi hoạt động phục vụ điều tra lỗi.
6. Dữ liệu cache có thể tái tạo theo thiết kế của ứng dụng.

Câu trả lời cần nêu loại dữ liệu, không chỉ chép tên một đường dẫn.

### Bài 2 — /var đang đầy

Một máy chủ có nhiều dữ liệu dưới `/var/lib` và `/var/log`. Một người đề nghị xóa toàn bộ `/var` vì cho rằng tên này nghĩa là “tệp tạm”. Chỉ ra hai vấn đề trong lập luận và nêu bước khảo sát tiếp theo trước khi chọn phương án dọn.

### Bài 3 — Thư mục nhà và root

Người dùng chuyển từ `/home/linh` sang `/` bằng `cd /`, rồi cho rằng đã có quyền quản trị vì đang ở “root”. Giải thích sự nhầm lẫn giữa vị trí và danh tính tài khoản. Thư mục `/root` có vai trò gì?

### Bài 4 — Hai đường dẫn bin

`ls -ld /bin` cho biết `/bin` là liên kết đến `usr/bin`. Có nên xóa `/bin` để tránh lưu chương trình hai lần không? Hãy giải thích ý nghĩa kết quả và tác động có thể có nếu tự thay cấu trúc này.

### Bài 5 — Sao lưu ứng dụng

Một dịch vụ giả lập có chương trình trong `/usr`, cấu hình trong `/etc` và dữ liệu trạng thái trong `/var/lib`. Bạn chỉ chép chương trình sang máy mới. Vì sao chưa đủ để khôi phục hoạt động và dữ liệu cũ? Ngoài đường dẫn, còn cần biết điều gì về cách sao lưu?

### Bài 6 — Volume còn trống

`/home` nằm trên một volume còn nhiều chỗ trống. `/var` nằm trên hệ thống tệp gốc đang gần đầy. Một người xóa tệp tải xuống trong thư mục nhà nhưng dung lượng khả dụng của hệ thống tệp gốc không tăng. Kết quả này có nhất thiết là lỗi công cụ không? Giải thích dựa trên cấu trúc mount.

## 12. Hướng dẫn tự đối chiếu

### Đối chiếu thực hành

Bảng khảo sát đạt yêu cầu khi phân biệt được tên đường dẫn, loại đối tượng và hệ thống tệp chứa nó. Nếu một thư mục là liên kết, cần ghi đúng điều quan sát được thay vì coi nó là bản sao dữ liệu.

Với các thư mục chính, hãy dùng mô tả ngắn:

| Nhánh | Trọng tâm cần nhớ |
|---|---|
| `/etc` | Cấu hình của hệ thống hoặc dịch vụ trên máy |
| `/var` | Dữ liệu thay đổi, có nhiều loại và vòng đời khác nhau |
| `/usr` | Tài nguyên phần mềm, không phải nơi chứa nhà người dùng |
| `/home` | Vị trí thường dùng cho thư mục nhà người dùng thông thường |

Không bắt buộc máy của bạn phải có `/home` riêng hoặc phải cho cùng đầu ra với một máy khác. Một báo cáo trung thực ghi “chưa xác định” khi thiếu bằng chứng sẽ hữu ích hơn kết luận đoán theo tên.

### Gợi ý bài tập

**Bài 1.** Tài liệu riêng thường nằm trong thư mục nhà; cấu hình dịch vụ thường tìm ở `/etc`; trạng thái bền vững thường thuộc `/var/lib`; tài liệu gói thường thuộc `/usr/share/doc`; log thường thuộc `/var/log`; cache hệ thống thường thuộc `/var/cache`. Với phần mềm thật, kiểm tra cách cài và cấu hình vì vị trí có thể được thay đổi theo cơ chế được hỗ trợ.

**Bài 2.** `/var` không đồng nghĩa toàn bộ dữ liệu tạm, và có thể chứa trạng thái quan trọng hoặc log cần giữ. Trước khi dọn, xác định hệ thống tệp đang đầy, nhánh tăng dung lượng, ứng dụng sở hữu và yêu cầu lưu/sao lưu. Chọn công cụ dọn phù hợp với đúng loại dữ liệu; không xóa cả cây.

**Bài 3.** CWD thay đổi không làm danh tính hay quyền của tiến trình đổi theo. `/` là gốc cây, tài khoản root là một danh tính quản trị, còn `/root` thường là thư mục nhà của tài khoản đó. Ba nghĩa cần được phân biệt khi đọc hướng dẫn.

**Bài 4.** Không. Liên kết cho phép đường dẫn tương thích cùng dẫn tới vị trí thực, không tự nhân đôi toàn bộ nội dung chương trình. Xóa nó có thể làm các đường dẫn mà script hoặc chương trình sử dụng không còn hoạt động. Việc bố trí hệ thống phải theo cơ chế quản lý của bản phân phối.

**Bài 5.** Tệp thực thi không chứa đầy đủ cấu hình cục bộ và trạng thái dữ liệu đã sinh. Cần biết phiên bản, phụ thuộc, cấu hình, quyền, dữ liệu cần giữ và cách tạo bản sao nhất quán theo ứng dụng. Sao chép một cơ sở dữ liệu đang chạy có thể không thay thế được cơ chế backup của nó.

**Bài 6.** Không nhất thiết là lỗi. Hai vị trí thuộc hai vùng dung lượng khác nhau; giải phóng chỗ ở volume `/home` không tự làm volume chứa `/var` có thêm chỗ. Phải xử lý theo hệ thống tệp đang thiếu dung lượng, đồng thời giữ đúng dữ liệu cần thiết.

Khi gặp một đường dẫn mới, hãy xác định loại dữ liệu, công cụ sở hữu, vòng đời và nơi lưu trữ thực tế. Bốn thông tin đó giúp chuyển từ việc thuộc tên thư mục sang quyết định quản trị có căn cứ.