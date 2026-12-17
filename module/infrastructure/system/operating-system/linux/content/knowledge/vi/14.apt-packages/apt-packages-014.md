# Phân biệt cập nhật APT theo đợt với gói bị hold, pin phiên bản và xung đột phụ thuộc

Khi APT báo một số gói chưa được nâng cấp, phản ứng thường gặp là chạy một lệnh “mạnh hơn”. Nhưng cùng một biểu hiện có thể đến từ triển khai theo đợt, dấu hold, chính sách chọn phiên bản hoặc giới hạn của kế hoạch phụ thuộc. Mỗi nguyên nhân cần bằng chứng và cách xử lý khác nhau.

Bài học này hướng dẫn cách xác định điều đang ngăn một giao dịch, thay vì coi mọi thông báo “kept back” là cùng một lỗi. Mục tiêu là đọc được trạng thái, chính sách và kế hoạch của máy Ubuntu trước khi quyết định thay đổi.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Giải thích cập nhật theo đợt, hold, pin và xung đột phụ thuộc khác nhau ở đâu.
- Phân biệt phiên bản đã cài, phiên bản có trong kho, ứng viên và phiên bản thực sự được đưa vào kế hoạch.
- Đọc `apt-mark showhold`, `apt-cache policy` và kết quả mô phỏng.
- Kiểm tra ảnh hưởng của chế độ `upgrade` mà không gỡ hold hay ép nhận cập nhật.
- Viết kết luận có mức chắc chắn phù hợp, kể cả khi có nhiều nguyên nhân đồng thời.

Môi trường minh họa là Ubuntu với Bash. Phần thực hành chủ yếu chỉ đọc và mô phỏng. Không cần tạo hold, thêm pin, đổi nguồn, đổi machine ID hoặc thực hiện nâng cấp thật để hoàn thành.

Các tên `demo-view`, `demo-helper`, `libdemo` và phiên bản 1.0/2.0 trong tình huống là giả định học tập. Không tìm/cài chúng. Đầu ra thật có thể khác theo bản Ubuntu, phiên bản APT, ngôn ngữ và cấu hình.

## 1. “Chưa nâng” là kết quả, chưa phải chẩn đoán

Một thông báo có thể trông như:

~~~text
The following packages have been kept back:
  demo-view
0 upgraded, 0 newly installed, 0 to remove and 1 not upgraded.
~~~

Đây là ví dụ rút gọn. Nó cho biết gói chưa nằm trong phần nâng của kế hoạch đang tính; chưa đủ để nói người quản trị đã đặt hold.

Tách bốn câu hỏi:

1. APT đang có metadata nào từ các nguồn?
2. Chính sách phiên bản chọn ứng viên nào?
3. Dấu trạng thái hoặc triển khai theo đợt có tác động gì?
4. Lệnh đang chọn có thể giải quyết tập phụ thuộc theo những giới hạn nào?

| Nhóm nguyên nhân | Điều nó tác động | Bằng chứng thường dùng |
|---|---|---|
| Cập nhật theo đợt, phased updates | Mức triển khai/đủ điều kiện nhận một phiên bản | Thông tin phasing, cấu hình liên quan và kế hoạch |
| Hold | Ngăn thay đổi tự động đối với gói được đánh dấu | `apt-mark showhold` |
| Pin/chính sách ưu tiên | Phiên bản được ưu tiên chọn | `apt-cache policy` và cấu hình preferences liên quan |
| Phụ thuộc và chế độ lệnh | Tập thao tác có thể thực hiện cùng nhau | Mô phỏng, thông báo bộ giải và quan hệ gói |
| Chỉ mục/nguồn chưa đầy đủ | Dữ liệu đầu vào chưa phản ánh nguồn mong đợi | Kết quả update, nguồn và bảng phiên bản |

Không có điều kiện rằng mỗi gói chỉ thuộc một nhóm. Một gói có thể vừa có hold vừa có phiên bản đang phased; một phụ thuộc của nó có thể bị pin. Tìm thấy một dấu hiệu không cho phép bỏ qua các lớp còn lại.

### 1.1. Ví dụ về kết luận ở đúng mức

- “Gói có tên trong showhold” là một quan sát cụ thể.
- “Gói đang bị giữ vì phasing” cần thêm thông tin đủ điều kiện và kế hoạch, không chỉ vì không nâng được.
- “Pin giữ ứng viên ở nhánh 1.x” cần thấy quy tắc áp dụng và ưu tiên thực tế.
- “Full-upgrade đề xuất gỡ X để nâng Y” mô tả một khác biệt kế hoạch, chưa quyết định có nên gỡ X.

Khi chưa đủ dữ kiện, ghi “chưa xác định” có giá trị hơn một nhãn nguyên nhân đoán theo kinh nghiệm.

## 2. Bốn khái niệm phiên bản cần giữ riêng

| Khái niệm | Câu hỏi |
|---|---|
| Installed | Cơ sở dữ liệu dpkg ghi phiên bản nào đang có? |
| Available | Metadata đang có biết những phiên bản nào? |
| Candidate | Theo cách công cụ/chính sách đang truy vấn, ứng viên là gì? |
| Planned action | Lệnh cụ thể dự kiến nâng/thêm/gỡ/giữ những gói nào? |

Ví dụ rút gọn:

~~~text
Installed: 1.0
Candidate: 2.0
~~~

Hai dòng không chứng minh đã cài 2.0. Cũng không hứa một lần `upgrade` cụ thể sẽ đưa 2.0 vào kế hoạch: vẫn còn hold, phasing, phụ thuộc và giới hạn của chế độ lệnh cần xem.

Ngược lại, nếu ứng viên vẫn là 1.0 trong khi bảng phiên bản có 2.0, hãy đọc ưu tiên, nguồn và chính sách. Đừng suy rằng metadata chắc chắn không biết 2.0.

### 2.1. Bộ lệnh quan sát một gói

~~~bash
package_name='apt'
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' "$package_name"
apt-cache policy "$package_name"
apt-mark showhold
~~~

Dùng gói `apt` có sẵn để học cú pháp; khi điều tra thật, thay biến bằng đúng tên gói đã thấy. Nếu tên cần hậu tố kiến trúc như `:amd64`, giữ định danh phù hợp.

Trường trạng thái giúp phân biệt `installed` với bản ghi trong trạng thái khác. Truy vấn phiên bản mà không xem trạng thái có thể làm bạn coi một gói chưa cấu hình hoàn chỉnh là đã hoạt động bình thường. [Định dạng truy vấn dpkg](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

`apt-cache` đọc dữ liệu đang có tại máy và có thể dùng khi ngoại tuyến. Lệnh chạy được không chứng minh chỉ mục vừa được làm mới đầy đủ. [Tham khảo apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

## 3. Cập nhật theo đợt trên Ubuntu

### 3.1. Mục đích và dấu hiệu

Phased updates triển khai một phiên bản tới từng phần tập máy thay vì cùng lúc cho mọi máy. Khi phát hiện vấn đề, đợt triển khai có thể được điều chỉnh; khi tiến triển tốt, phạm vi có thể mở rộng.

Nếu đầu ra chính sách có chú thích:

~~~text
(phased 40%)
~~~

đó là thông tin về tỷ lệ triển khai của phiên bản. Nó không phải tiến độ tải 40%, không phải 40% tệp đã cài và không có nghĩa 40% máy gặp lỗi.

Hai máy cùng bản Ubuntu có thể có kế hoạch khác nhau mà không có cấu hình hỏng. Nhưng khác biệt giữa hai máy cũng có thể đến từ nguồn, dấu gói, phiên bản APT hoặc trạng thái phụ thuộc, nên không được quy mọi khác biệt cho phasing.

### 3.2. Tính đủ điều kiện không phải một lần tung xúc xắc mỗi khi chạy lệnh

APT có cơ chế tính điều kiện theo thông tin gói nguồn, phiên bản và định danh máy. Cùng các đầu vào đó, chạy lại lệnh nhiều lần không phải cách xin một lượt chọn mới.

Tài liệu APT mô tả phiên bản chưa đủ điều kiện có thể nhận mức ưu tiên thấp qua chính sách phasing. Tuy vậy cách công cụ hiển thị Candidate/phần trăm và thông báo có thể khác theo phiên bản; cần giữ toàn bộ đầu ra và xem mô phỏng giao dịch. [Cơ chế phased updates trong apt_preferences](https://manpages.debian.org/bookworm/apt/apt_preferences.5.en.html).

Không thay machine ID hoặc cấu hình ép phasing để làm bài. Thay các đầu vào lựa chọn biến một phép chẩn đoán thành thay đổi chính sách của máy.

### 3.3. Có phần trăm chưa đủ kết luận gói đang bị chặn vì phasing

Một phiên bản có `phased 40%` vẫn có thể được phép trên máy A và chưa được phép trên máy B. Bạn cần phân biệt “phiên bản đang triển khai theo đợt” với “đây là điều đang ngăn kế hoạch trên máy này”.

Ví dụ giả định đơn giản:

| Máy | Phiên bản có metadata phased | Kết quả mô phỏng | Cách ghi phù hợp |
|---|---|---|---|
| A | Có | Có đề xuất nâng gói | Phasing tồn tại nhưng lần mô phỏng vẫn nhận gói |
| B | Có | Không đề xuất nâng; còn cần đối chiếu hold/policy | Có dấu hiệu phasing, chưa loại trừ nguyên nhân khác |
| C | Không nhìn thấy chú thích | Không đề xuất nâng | Chưa thể gọi đó là phasing chỉ từ việc không nâng |

Không đặt một tiêu chuẩn bắt buộc mọi công cụ phải in cùng một câu “deferred due to phasing”. Một số bản ghi rõ hơn, một số chỉ có thông tin trong policy hoặc thông báo chung.

### 3.4. Chờ có phải câu trả lời không?

Nếu đã xác định chỉ là triển khai theo đợt bình thường và không có yêu cầu vận hành khác, theo dõi đợt cập nhật có thể là kết quả đúng. Không cần ép cài chỉ để làm số gói “not upgraded” về 0.

Khi theo dõi lại, làm mới metadata theo quyền/phạm vi được phép và xem chính sách/kế hoạch mới. Không hứa một mốc giờ cố định; phạm vi triển khai có thể thay đổi và các ràng buộc khác vẫn còn.

Tài liệu Ubuntu nêu cập nhật bảo mật không được phased theo chính sách đó. Vì vậy không dùng “cứ chờ phasing” làm câu trả lời mặc định cho một bản vá bảo mật chưa được áp dụng; cần xác định đúng nguồn, phiên bản và nguyên nhân giữ lại. [Giải thích phased updates của Ubuntu](https://ubuntu.com/server/docs/explanation/software/about-apt-upgrade-and-phased-updates/).

## 4. Hold: một dấu giữ gói cụ thể

### 4.1. Kiểm tra trực tiếp thay vì đoán từ chữ “held”

~~~bash
apt-mark showhold
~~~

Nếu tên gói có trong kết quả, bạn đã có bằng chứng về dấu hold. Nếu kết quả rỗng, chỉ kết luận không thấy hold trong kết quả đó; không loại trừ pin, phasing hoặc xung đột.

Hold nhằm ngăn thay đổi tự động đối với gói. Nó không làm gói biến mất khỏi bảng phiên bản và không bắt buộc Candidate phải luôn bằng Installed trong mọi đầu ra truy vấn.

Ví dụ giả định:

~~~text
apt-mark showhold
demo-view
~~~

Cùng lúc `apt-cache policy demo-view` có thể cho biết có bản mới trong metadata. Hai quan sát không mâu thuẫn: một bên là phiên bản được biết/chọn, bên kia là dấu điều khiển hành động. [Tham khảo hold trong apt-mark(8)](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

### 4.2. Phải tìm lý do vận hành của hold

Hold có thể được đặt vì kiểm thử ứng dụng, tương thích driver hoặc chính sách triển khai. Dấu này không tự lưu toàn bộ lý do nghiệp vụ; cần tìm hồ sơ thay đổi/người quản trị phù hợp.

Bài thực hành không gỡ hold. Các yêu cầu cài tường minh hoặc tùy chọn ghi đè có thể thay đổi cách xử lý, nên không gọi hold là khóa bất khả phá. Nhưng cũng không dùng chúng làm cách “sửa” mặc định khi chưa biết tại sao gói được giữ.

### 4.3. Hold khác auto/manual

| Dấu | Mục đích chính |
|---|---|
| Hold | Giữ trước các thay đổi tự động theo cơ chế tương ứng |
| Manual | Thể hiện gói được giữ trực tiếp, liên quan quản lý phụ thuộc/autoremove |
| Auto | Thể hiện gói được cài như phụ thuộc theo dấu APT |

Một gói manual vẫn có thể được nâng trong giao dịch thông thường. Đổi auto sang manual không phải phương pháp chẩn đoán hoặc bỏ hold, và không phải cách tắt phasing.

## 5. Pin phiên bản: chính sách chọn, không phải dấu hold

### 5.1. Pin hoạt động ở mức ưu tiên phiên bản

Các tệp preferences có thể áp dụng ưu tiên cho một gói, một nhánh phiên bản hoặc các nhóm phiên bản theo thông tin nguồn. Câu hỏi là “phiên bản nào được ưu tiên chọn?”, khác với câu hỏi “gói có dấu hold không?”.

Các vị trí thường dùng:

~~~text
/etc/apt/preferences
/etc/apt/preferences.d/
~~~

Không phải máy nào cũng có tệp đầu tiên hoặc có nội dung trong thư mục thứ hai. Không có tệp preferences cục bộ cũng không có nghĩa mọi phiên bản có cùng ưu tiên: mặc định, target release, metadata và phasing vẫn có thể tham gia.

### 5.2. Ví dụ đọc một quy tắc giả định

Giả sử có bản ghi sau, **chỉ để đọc trên giấy, không ghi vào máy**:

~~~text
Package: demo-view
Pin: version 1.*
Pin-Priority: 700
~~~

Cách đọc: các phiên bản gói `demo-view` khớp nhánh 1.x được gán ưu tiên theo quy tắc này. Trong tình huống đơn giản, nếu bản 1.0 có ưu tiên 700 và bản 2.0 có ưu tiên 500, đồng thời bản đang cài là 1.0, ứng viên có thể tiếp tục là 1.0.

Đó không phải một hold. `apt-mark showhold` có thể không có tên gói, vì chính sách đã chọn phiên bản theo cách khác.

Ví dụ này đã giả định không có quy tắc khác, target release hay vấn đề phụ thuộc. Trên máy thật phải xem ưu tiên cuối cùng trong `apt-cache policy`, không chỉ thấy một tệp có số 700 rồi dừng đọc.

### 5.3. Những bẫy thường gặp khi đọc pin

- Phiên bản có chuỗi lớn hơn chưa chắc là ứng viên nếu ưu tiên khác.
- Ưu tiên cao không kiểm thử tương thích ứng dụng.
- Chọn một phiên bản thấp hơn bản đang cài không đồng nghĩa APT sẽ tự hạ trong mọi trường hợp.
- Một pin cho gói mục tiêu không làm mọi phụ thuộc nhận cùng chính sách.
- Không phải cứ tệp có tên đứng cuối là mọi quy tắc trong đó thắng mọi quy tắc trước.

Quy tắc hạ phiên bản và cách kết hợp bản ghi cụ thể/tổng quát có chi tiết riêng. Không tăng ưu tiên lên một giá trị rất cao để “thắng mọi thứ” khi đang chẩn đoán. Hãy đọc quy tắc áp dụng và xác nhận tác động bằng kế hoạch. [Quy tắc APT preferences](https://manpages.debian.org/bookworm/apt/apt_preferences.5.en.html).

### 5.4. Đọc tệp liên quan mà không thay đổi chính sách

Bắt đầu bằng kiểm kê:

~~~bash
ls -l /etc/apt/preferences.d/
~~~

Nếu tệp `/etc/apt/preferences` tồn tại, đọc nó. Sau đó đọc đúng các tệp có thể tác động gói đang xét bằng công cụ văn bản. Ghi tên tệp và nguyên khối `Package/Pin/Pin-Priority` liên quan.

Một lần grep chỉ lấy dòng chứa tên gói có thể bỏ mất phần `Pin` hoặc ưu tiên. Cũng có quy tắc áp dụng cho `Package: *`, nên không có tên gói trong một dòng tìm kiếm chưa loại trừ pin tổng quát.

Cần xem thêm target release hoặc tùy chọn chính sách đã được cấu hình khi kết quả chưa rõ. `apt-config dump` là một cách đọc cấu hình APT; ưu tiên lọc những mục liên quan và không công bố toàn bộ cấu hình nhạy cảm của môi trường nếu không cần.

Không sửa/xóa preferences trong bài để thấy Candidate đổi. Việc đó biến mục tiêu từ “phân biệt nguyên nhân” thành “thay chính sách”.

## 6. Phụ thuộc và giới hạn của lệnh nâng cấp

### 6.1. Phụ thuộc là bài toán của cả tập gói

Giả định bản 2.0 của `demo-view` cần:

~~~text
demo-view 2.0 ---> libdemo >= 2.0
~~~

Nếu ứng viên của `libdemo` chỉ là 1.0 do một pin khác, bản 2.0 của ứng dụng không có được phụ thuộc cần thiết trong kế hoạch hiện tại. Gói bị giữ không nhất thiết là gói có cấu hình pin trực tiếp; nguyên nhân có thể nằm ở phụ thuộc.

Một quan hệ xung đột cũng có thể làm APT không nâng theo chế độ đang dùng. Khi đó phải đọc tên gói và điều kiện phiên bản, không chỉ nhìn dòng tổng kết.

### 6.2. Các chế độ không có cùng phạm vi

Bảng mô tả hành vi mặc định truyền thống trong tài liệu được dẫn; phiên bản và cấu hình trên máy vẫn cần được ghi:

| Lệnh | Thêm gói mới để đáp ứng phụ thuộc | Gỡ gói đã cài để giải quyết chuyển đổi |
|---|---|---|
| `apt upgrade` | Có thể | Không |
| `apt full-upgrade` | Có thể | Có thể |
| `apt-get upgrade` | Không theo hành vi truyền thống nếu không bật tùy chọn thêm gói | Không |
| `apt-get --with-new-pkgs upgrade` | Có thể | Không |
| `apt-get dist-upgrade` | Có thể | Có thể |

Đừng dùng cách nhớ “upgrade không bao giờ cài gói mới” cho cả `apt` và `apt-get`. Giới hạn không thêm mới của `apt-get upgrade` truyền thống có thể giải thích một ca mà `apt upgrade` xử lý được.

`full-upgrade` có khả năng gỡ khi cần; nó không tự bỏ mọi hold, pin hoặc chính sách phasing. Nó cũng không tự thay quy trình sang bản Ubuntu mới chỉ vì có chữ `full`. [Hành vi apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html), [các chế độ apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 6.3. Hai tình huống độc lập

**Có phụ thuộc mới:** giả định `demo-view` 2.0 chỉ cần thêm `demo-helper`, mọi thứ khác đều phù hợp. Chế độ cho phép gói mới có thể đề xuất chuyển đổi; chế độ không cho phép sẽ giữ lại.

**Cần gỡ plugin:** giả định `demo-view` 2.0 không thể cùng tồn tại với `demo-plugin-old` đang cài, và không có phương án khác. `apt upgrade` không gỡ plugin để nâng; mô phỏng `full-upgrade` có thể đề xuất gỡ plugin.

Tình huống thứ hai chưa trả lời có nên chấp nhận hay không. Plugin có thể là chức năng người dùng cần; phải đánh giá tác động trước khi giao dịch thật.

### 6.4. Đọc thông báo phụ thuộc chính xác

Một đầu ra giả định có thể nói:

~~~text
demo-view : Depends: libdemo (>= 2.0) but 1.0 is to be installed
~~~

Nó cho một quan hệ cần điều tra: ứng dụng cần ít nhất 2.0 trong khi kế hoạch chọn 1.0 cho thư viện. Tiếp tục xem chính sách và nguồn của `libdemo`.

Chưa đủ để gọi ứng dụng “hỏng”. Có thể máy đang trộn nguồn không phù hợp, thiếu metadata, giữ một phiên bản phụ thuộc hoặc dùng yêu cầu phiên bản khác.

Một câu tổng kết kiểu “held broken packages” cũng không thay thế `apt-mark showhold`. Chữ “held” trong thông báo bộ giải không luôn là bằng chứng có dấu hold rõ ràng trên tên gói cụ thể.

## 7. Quy trình chẩn đoán theo lớp

Không cần thử các lệnh sửa hệ thống để thu thập bằng chứng đầu tiên. Dùng trình tự sau.

### 7.1. Ghi ngữ cảnh và nguyên lệnh đã gây thông báo

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
cat /etc/os-release
apt --version
dpkg --print-architecture
~~~

Ghi chính xác `apt` hay `apt-get`, các tùy chọn, thời điểm, quyền chạy và tên gói. Câu “đã upgrade” không đủ để phân biệt giới hạn chế độ.

Nếu đang ở container hoặc chroot, ghi đúng môi trường. Kết quả trên host không tự đại diện cho cơ sở dữ liệu gói trong môi trường khác.

### 7.2. Kiểm tra chất lượng metadata

Nếu được phép làm mới chỉ mục trong môi trường:

~~~bash
sudo apt update
update_rc=$?
printf 'apt update exit=%s\n' "$update_rc"
~~~

Lưu mã ngay sau lệnh, đọc cả cảnh báo/lỗi. Một nguồn tải thất bại có thể để APT dùng dữ liệu cũ; khi đó phải ghi giới hạn.

`update` không tự nâng phiên bản gói đang cài. Nếu không được phép chạy hoặc đang ngoại tuyến, vẫn đọc dữ liệu hiện có nhưng đừng tuyên bố đã xác nhận độ mới của nguồn.

Không xóa cache, đổi kho hoặc bỏ kiểm tra chữ ký để làm mất thông báo. Những thao tác đó không xác định nguyên nhân giữ gói.

### 7.3. Ghi Installed, policy và hold

~~~bash
package_name='apt'
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' "$package_name"
apt-cache policy "$package_name"
apt-mark showhold
~~~

Với gói thật đang bị giữ, thay biến phù hợp. Ghi cả bảng phiên bản/nguồn/ưu tiên và chú thích phasing nếu có. Đừng cắt mất nguồn chỉ vì đã có Candidate.

Nếu thấy một phụ thuộc trong thông báo, truy vấn policy của chính phụ thuộc đó. Một hold trên thư viện có thể ảnh hưởng ứng dụng dù ứng dụng không có hold.

### 7.4. Mô phỏng chế độ ban đầu, sau đó so sánh có mục đích

Nếu ca gốc dùng `apt upgrade`:

~~~bash
sudo apt -s upgrade
sudo apt -s full-upgrade
~~~

Nếu ca gốc dùng `apt-get upgrade` truyền thống và cần kiểm tra riêng khả năng thêm phụ thuộc:

~~~bash
sudo apt-get -s upgrade
sudo apt-get -s --with-new-pkgs upgrade
~~~

Không chạy mọi lệnh chỉ để có nhiều đầu ra. Chọn phép so sánh trả lời câu hỏi cụ thể và giữ trạng thái không đổi giữa các lần nếu có thể.

Mô phỏng không thay gói nhưng không khóa trạng thái. Quyền đọc cấu hình khác hoặc hoạt động gói đồng thời có thể khiến kế hoạch khác; ghi mốc và cảnh báo. Các dòng `Inst`, `Conf` và `Remv` là thao tác dự kiến, không phải xác nhận đã thực hiện.

### 7.5. Không thay yêu cầu rồi gọi đó là phép kiểm chứng tương đương

Mô phỏng `install TEN_GOI` là một yêu cầu tường minh khác với nâng toàn bộ bằng `upgrade`. Nó có thể thay cách xử lý một số chính sách và tạo kế hoạch khác.

Nếu cần dùng để điều tra sâu, ghi rõ đã đổi yêu cầu, giữ `-s` và đọc mọi gói thêm/gỡ. Không dùng một kế hoạch `install` thành công để nói hold/phasing chưa từng có tác động với `upgrade`.

Trong bài thực hành cơ bản không cần thử cờ ép nhận phasing, bỏ hold hay chọn phiên bản cưỡng bức. Thay đổi đó có thể làm triệu chứng biến mất mà che nguyên nhân ban đầu.

## 8. Từ bằng chứng tới hành động phù hợp

| Bằng chứng đã xác nhận | Hướng xử lý tiếp theo | Điều chưa nên làm |
|---|---|---|
| Chỉ có phasing bình thường tác động, không có yêu cầu can thiệp | Theo dõi metadata/đợt triển khai và kiểm tra lại | Ép cài chỉ để xóa thông báo |
| Có hold với lý do vận hành | Xác nhận điều kiện bỏ hold theo hồ sơ bảo trì | Tự unhold mọi gói |
| Pin chọn nhánh phiên bản có chủ đích | Kiểm tra yêu cầu đổi nhánh và toàn bộ phụ thuộc | Xóa tất cả preferences |
| Pin vô tình khớp sai nhóm | Xác định đúng bản ghi, tác động và phương án sửa cụ thể | Tăng ưu tiên mọi nguồn để “thắng” |
| Chế độ truyền thống không cho thêm phụ thuộc mới | So sánh mô phỏng chế độ phù hợp và đánh giá gói mới | Gọi mọi ca đó là phasing |
| Chuyển đổi cần gỡ gói | Đánh giá chức năng gói bị gỡ và kế hoạch bảo trì | Xác nhận full-upgrade chỉ vì nâng được nhiều hơn |
| Phụ thuộc không có phiên bản phù hợp | Kiểm tra suite/kiến trúc/nguồn và chính sách liên quan | Trộn kho bản Ubuntu khác một cách tùy tiện |
| Chỉ mục lỗi hoặc chưa mới | Xử lý lỗi nguồn đúng nguyên nhân, rồi truy vấn lại | Kết luận mọi gói đã mới |
| Có nhiều cơ chế đồng thời | Ghi từng cơ chế và quan hệ phụ thuộc | Bỏ một cơ chế rồi cho rằng mọi ràng buộc đã hết |

Bài không yêu cầu thực hiện các thay đổi trong bảng. Nó giúp bạn chọn bước tiếp theo đúng với bằng chứng, trong phạm vi quản trị thật của máy.

### 8.1. Khi nào cần tìm thêm thông tin?

Nếu tên gói xuất hiện trong hold nhưng không có lý do, cần tìm hồ sơ hoặc người phụ trách. Nếu policy có ưu tiên bất thường nhưng chưa tìm thấy quy tắc, đọc cấu hình liên quan và target release. Nếu bộ giải nêu một phụ thuộc mới, chuyển sang điều tra phụ thuộc đó.

Không cần đoán một nguyên nhân duy nhất để làm báo cáo gọn. Ví dụ:

> demo-view có hold; phiên bản 2.0 đồng thời có metadata phased. Chưa xác định tác động riêng của từng cơ chế lên giao dịch vì chưa có phép so sánh cùng trạng thái. Giữ nguyên cấu hình để người quản trị đánh giá lý do hold.

Báo cáo này có ích hơn câu “do phasing, chờ là xong” trong khi hold sẽ không tự mất khi rollout kết thúc.

### 8.2. Chuyển từ chẩn đoán sang thay đổi phải có điểm kiểm tra mới

Khi có kế hoạch thay đổi hold, pin hoặc nguồn thật, ghi trạng thái trước và lý do. Sau thay đổi, làm lại policy và mô phỏng để xác nhận tác động.

Chỉ nhìn danh sách “not upgraded” giảm chưa đủ. Cần đọc gói mới, gói bị gỡ, phiên bản và nguồn. Một cách xử lý khiến bộ giải chấp nhận nhưng thay nhóm thư viện ngoài dự kiến có thể không đạt mục tiêu vận hành.

Đối với nâng thật, kế hoạch tại lời nhắc có thể khác mô phỏng trước đó. Cần đánh giá kế hoạch hiện tại và kiểm thử chức năng sau giao dịch. Không thêm `-y` khi đang học cách đọc các khác biệt này.

## 9. Những dấu hiệu dễ bị đọc quá mức

### 9.1. “Không có hold” không đồng nghĩa “không có hạn chế”

`showhold` chỉ trả lời một lớp dấu. Nó không kiểm tra toàn bộ preferences, phasing, nguồn và phụ thuộc.

Câu nên ghi:

> Không thấy hold theo lệnh đã chạy. Các lớp chính sách và phụ thuộc đang được kiểm tra riêng.

### 9.2. “Có pin” không đồng nghĩa “pin là lỗi”

Một pin có thể là chính sách có chủ đích để duy trì nhánh ứng dụng đã kiểm thử. Cần biết nó khớp phiên bản nào, ưu tiên thực tế và mục đích máy.

Không xóa pin chỉ vì có phiên bản mới hơn trong bảng. Phần cần giải thích là vì sao ưu tiên chọn ứng viên đó và liệu chính sách còn phù hợp mục tiêu vận hành.

### 9.3. “Có phần trăm phasing” không đồng nghĩa “máy bị chặn”

Chú thích mô tả phiên bản đang triển khai theo đợt. Đủ điều kiện trên máy và kế hoạch cụ thể là hai thông tin cần bổ sung.

Nếu mô phỏng vẫn nâng gói, kết luận phải phản ánh điều đó. Không yêu cầu đầu ra phải khớp một ca “chưa nhận đợt” chỉ vì có chữ phased.

### 9.4. “Candidate mới” không đồng nghĩa “cứ cài là đúng”

Ứng viên là kết quả lựa chọn theo dữ liệu/chính sách, không phải quyết định nghiệp vụ. Nếu nó đến từ một kho bên thứ ba, nhánh thử nghiệm hoặc nguồn không mong đợi, phải đánh giá nguồn.

Ngay cả Candidate đúng nguồn vẫn cần kế hoạch phụ thuộc và phép kiểm thử ứng dụng khi giao dịch thật được thực hiện.

### 9.5. “Full-upgrade nâng được” không đồng nghĩa “upgrade bị hỏng”

Hai chế độ có quyền thay đổi khác nhau. Nếu một chế độ không gỡ gói, nó có thể giữ một chuyển đổi cần gỡ. Đó là giới hạn đã thiết kế, không tự là lỗi.

Đầu ra cho thấy gói bị gỡ chính là thông tin quan trọng để quyết định, không phải dòng phụ có thể bỏ qua.

### 9.6. “Kept back” không luôn là “broken”

Gói bị trì hoãn bởi chính sách không nhất thiết ở trạng thái dpkg hỏng. Nếu cần xác định trạng thái chưa hoàn tất, có thể đọc thông tin trạng thái và chạy kiểm tra đọc phù hợp như:

~~~bash
dpkg --audit
~~~

Không tự chạy một lệnh sửa phụ thuộc hay cấu hình lại mọi gói chỉ vì thấy “not upgraded”. Cần có lỗi/trạng thái cụ thể cần sửa.

## 10. Thực hành: lập hồ sơ một gói mà không đổi chính sách

### 10.1. Điều kiện và kết quả cần nộp

Dùng Ubuntu với Bash. Bạn cần quyền đọc trạng thái APT/dpkg. Các mô phỏng có `sudo` chỉ thực hiện khi được phép trong môi trường; nếu không, ghi giới hạn khi mô phỏng bằng tài khoản thường.

Nộp một hồ sơ có ngữ cảnh, tình trạng metadata, Installed/Candidate, hold, policy, phasing và kế hoạch. Không bắt buộc máy phải đang có một gói bị giữ.

Trong bài:

- Không tạo/gỡ hold.
- Không thêm/xóa pin hoặc đổi target release.
- Không đổi nguồn, suite hay kiến trúc.
- Không ép phasing hoặc thay machine ID.
- Không chạy giao dịch nâng/cài/gỡ thật.
- Không tắt cập nhật nền để tạo kết quả giống ví dụ.

### 10.2. Bước 1 — Ghi ngữ cảnh

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
cat /etc/os-release
apt --version
dpkg --print-architecture
~~~

Ghi thêm lệnh ban đầu có thông báo “chưa nâng” nếu có. Phân biệt điều bạn đã quan sát trên máy với một đoạn thông báo do người khác cung cấp.

### 10.3. Bước 2 — Ghi giới hạn metadata

Nếu đã có một lần `apt update` được phép gần thời điểm thực hành, đọc kết quả đầy đủ và ghi thời điểm/cảnh báo.

Nếu được phép làm mới ngay:

~~~bash
sudo apt update
update_rc=$?
printf 'apt update exit=%s\n' "$update_rc"
~~~

Nếu không có quyền/mạng, không cần bỏ bài; ghi “chưa xác nhận độ mới của chỉ mục”. Các bước sau vẫn có thể dùng dữ liệu hiện có với giới hạn đó.

Không chỉ ghi “update đã chạy”. Hãy cho biết nó có lỗi nguồn hay dùng lại chỉ mục cũ không.

### 10.4. Bước 3 — Chọn gói thật

~~~bash
apt list --upgradable
apt-mark showhold
~~~

Nếu có gói chưa được nâng trong ca bạn đang điều tra, chọn đúng gói đó. Nếu không có, chọn `apt` để luyện cách đọc:

~~~bash
package_name='apt'
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' "$package_name"
apt-cache policy "$package_name"
apt policy "$package_name"
~~~

Hai giao diện policy có thể có cách trình bày khác theo phiên bản; không cần tạo một khác biệt để đạt bài. Giữ đầu ra đầy đủ, đặc biệt bảng nguồn/ưu tiên và chú thích phased nếu có.

Điền:

| Trường | Kết quả máy |
|---|---|
| Gói/kiến trúc | ... |
| Phiên bản/trạng thái trong dpkg | ... |
| Candidate được hiển thị | ... |
| Các phiên bản liên quan và nguồn | ... |
| Ưu tiên đáng chú ý | ... |
| Chú thích phasing nhìn thấy | Có/không thấy, kèm nội dung |
| Có tên trong showhold? | ... |
| Độ mới metadata | ... |

“Không thấy chú thích” chỉ là mô tả đầu ra này. Đừng biến nó thành khẳng định rằng mọi công cụ/phiên bản không có cơ chế phasing.

### 10.5. Bước 4 — Kiểm tra preferences khi có lý do

Nếu Candidate hoặc ưu tiên cần giải thích:

~~~bash
ls -l /etc/apt/preferences.d/
~~~

Đọc tệp preferences chính nếu có và các bản ghi liên quan. Ghi đường dẫn và khối quy tắc đã đọc. Nếu không có quyền đọc hết, ghi giới hạn.

Không tạo tệp pin mẫu từ bài vào `/etc/apt`. Không lấy “không có tên gói khi grep” làm kết luận không có pin: quy tắc tổng quát có thể áp dụng.

Nếu chưa tìm được quy tắc giải thích ưu tiên, ghi “chưa xác định nguồn chính sách”, không tự sửa để xem điều gì xảy ra.

### 10.6. Bước 5 — Mô phỏng cùng trạng thái

Đối với thực hành `apt`:

~~~bash
sudo apt -s upgrade
sudo apt -s full-upgrade
~~~

Chạy gần nhau, không thay đổi gói/cấu hình ở giữa. Điền:

| Mục | upgrade | full-upgrade |
|---|---|---|
| Gói mục tiêu được nâng? | ... | ... |
| Gói mới liên quan | ... | ... |
| Gói bị gỡ liên quan | ... | ... |
| Gói còn chưa nâng | ... | ... |
| Thông báo phasing/hold/phụ thuộc | ... | ... |
| Cảnh báo quyền hoặc dữ liệu | ... | ... |

Nếu ca gốc là `apt-get upgrade` truyền thống, bổ sung phép so sánh `--with-new-pkgs` để trả lời riêng câu hỏi thêm phụ thuộc. Không gọi các kết quả này là tương đương tuyệt đối với `apt` nếu công cụ/cấu hình khác.

Nếu kế hoạch chỉ ra một phụ thuộc cụ thể, xem policy của phụ thuộc đó và bổ sung vào hồ sơ. Không cần khảo sát mọi gói trên máy.

### 10.7. Bước 6 — Phân loại kết quả

Chọn một hoặc nhiều nhãn có bằng chứng:

~~~text
[ ] Có hold rõ ràng
[ ] Có pin/chính sách ưu tiên đã giải thích được
[ ] Có metadata phasing
[ ] Có bằng chứng phasing tác động lần nâng trên máy này
[ ] Có khác biệt do chế độ cho phép thêm/gỡ gói
[ ] Có ràng buộc phụ thuộc chưa thỏa
[ ] Metadata chưa đầy đủ/mới
[ ] Chưa đủ dữ kiện
[ ] Không có trường hợp bị giữ trên máy ở thời điểm quan sát
~~~

Hai ô phasing cố ý tách riêng. Đừng đánh dấu tác động đã xác nhận chỉ vì thấy phần trăm triển khai.

Một hồ sơ không có ca bị giữ vẫn đạt nếu bạn đọc và phân biệt được các lớp. Dùng các bài tập tình huống để luyện những ca máy không có.

## 11. Mẫu kết luận cho người quản trị

~~~text
Máy / môi trường:
Thời điểm:
Bản Ubuntu / APT / kiến trúc:
Lệnh gốc và tùy chọn:

Chất lượng metadata:
- Lần update liên quan:
- Cảnh báo/nguồn chưa xác nhận:

Gói mục tiêu:
- Tên/kiến trúc:
- Installed/trạng thái:
- Candidate:
- Nguồn và ưu tiên liên quan:

Hold:
- Quan sát:
- Lý do vận hành đã biết/chưa biết:

Pin/chính sách:
- Bản ghi liên quan:
- Tác động thể hiện trong policy:
- Điều chưa giải thích:

Phasing:
- Metadata/chú thích:
- Dấu hiệu tác động kế hoạch trên máy:
- Điều chưa xác nhận:

Phụ thuộc/chế độ:
- Phiên bản phụ thuộc cần:
- Ứng viên phụ thuộc:
- Khác biệt upgrade/full-upgrade hoặc chế độ thêm gói:
- Gói bị gỡ nếu có:

Kết luận:
- Cơ chế đã xác nhận:
- Cơ chế chỉ mới có dấu hiệu:
- Bước kiểm tra tiếp theo:
- Có thay đổi chính sách/gói thật không:
~~~

Ví dụ diễn đạt:

> Gói X có phiên bản mới trong policy nhưng chưa nằm trong mô phỏng upgrade. Không thấy hold. Bản ghi pin cho thư viện Y chọn nhánh 1.x, trong khi X cần Y từ 2.0. Đã có bằng chứng về ràng buộc phụ thuộc liên quan chính sách của Y. Chưa thay pin hoặc cài thật; cần đánh giá mục đích giữ nhánh Y trước khi thay đổi.

Một ví dụ khác:

> Phiên bản X đang có metadata phased. Mô phỏng trên máy này vẫn đề xuất nâng X và không gỡ gói. Vì vậy không gọi X là bị chặn bởi phasing trong lần mô phỏng đã ghi. Chưa thực hiện nâng thật.

Hai ví dụ cho thấy phân loại phụ thuộc vào quan sát cụ thể, không dựa vào một từ khóa đứng riêng.

## 12. Bài tập tình huống

Làm trước khi đọc đáp án. Các ca độc lập; giả định không có cơ chế khác ngoài những gì mỗi đề đã nêu, trừ khi đề yêu cầu xác định điều còn thiếu. Tên gói đều giả.

### Bài 1 — Có phần trăm nhưng vẫn được nâng

`apt policy demo-view` có chú thích `(phased 30%)`. `apt-mark showhold` không có tên gói. Mô phỏng `apt upgrade` đề xuất nâng `demo-view` từ 1.0 lên 2.0, không gỡ gói.

a. Phiên bản 2.0 có đang được triển khai theo đợt không?

b. Có bằng chứng gói bị chặn bởi phasing trong lần mô phỏng này không?

c. `30%` có nghĩa gói đã tải 30% không?

### Bài 2 — Hold không làm Candidate biến mất

Policy có `Installed: 1.0` và `Candidate: 2.0`. `apt-mark showhold` liệt kê `demo-view`. Mô phỏng nâng thông thường giữ phiên bản cũ.

a. Candidate mới và hold có mâu thuẫn không?

b. Bằng chứng nào xác nhận có hold?

c. Có nên tự gỡ hold chỉ vì có ứng viên mới hơn không?

### Bài 3 — Pin nhánh cũ

Giả định:

~~~text
Installed: 1.0
Phiên bản 1.0: ưu tiên 700
Phiên bản 2.0: ưu tiên 500
Hold: không có
Phasing: không có
Quy tắc liên quan: ưu tiên nhánh 1.*
Không có ràng buộc khác
~~~

a. Theo tình huống, ứng viên hợp lý là phiên bản nào?

b. Gọi đây là hold có đúng không?

c. Cần biết thêm điều gì trước khi sửa quy tắc?

### Bài 4 — Pin nằm ở phụ thuộc

`demo-view` 2.0 cần `libdemo >= 2.0`. Một pin đang giữ ứng viên `libdemo` ở 1.0. Ứng dụng không có hold và không có metadata phasing.

a. Có nên chỉ kiểm tra policy của ứng dụng rồi dừng không?

b. Quan hệ nào giải thích việc không thực hiện được chuyển đổi trong kế hoạch hiện tại?

c. Gỡ hold trên ứng dụng có giải quyết được dữ kiện đã nêu không?

### Bài 5 — Chỉ cần thêm gói mới

Giả định `demo-view` 2.0 cần thêm `demo-helper` chưa cài. Không có hold, pin, phasing, xung đột hay ràng buộc khác. Các gói cần thiết có sẵn.

a. `apt-get upgrade` truyền thống không cho thêm gói mới có thể giữ ứng dụng không?

b. `apt upgrade` có thể đề xuất phụ thuộc mới không?

c. Phép so sánh mô phỏng nào giúp cô lập sự khác biệt của `apt-get`?

### Bài 6 — Chuyển đổi cần gỡ plugin

Giả định `demo-view` 2.0 bắt buộc gỡ `demo-plugin-old` đang cài, không có phương án khác. `apt -s upgrade` giữ app, còn `apt -s full-upgrade` đề xuất nâng app và gỡ plugin.

a. Khác biệt do khả năng nào của chế độ lệnh?

b. Có đủ để gọi upgrade bị hỏng không?

c. Người dùng còn cần plugin. Kết quả nên là chấp nhận ngay hay đánh giá tác động?

### Bài 7 — Nhiều cơ chế cùng lúc

`demo-view` có trong showhold. Phiên bản mới đồng thời có metadata phased. Lý do hold chưa được tìm thấy.

a. Khi tỷ lệ rollout đạt đầy đủ, có thể hứa gói chắc chắn tự nâng không?

b. Có thể gọi toàn bộ trường hợp là “chỉ do phasing” không?

c. Cần ghi những cơ chế nào trong hồ sơ?

### Bài 8 — Hai máy cùng bản Ubuntu

Máy A và B cùng bản Ubuntu. A nâng gói, B chưa nâng. Bạn chỉ biết hai thông tin đó.

a. Có đủ để xác định B bị phasing không?

b. Kể bốn nhóm dữ liệu cần đối chiếu.

c. Có nên thay machine ID của B để nó nhận giống A không?

### Bài 9 — Metadata chưa đầy đủ

`apt update` có cảnh báo một nguồn chưa tải được và có thể dùng lại chỉ mục cũ. Policy không thấy phiên bản mà trang nhà cung cấp vừa công bố.

a. Có thể kết luận phiên bản bị pin hoặc phased chỉ từ đây không?

b. Bước kiểm tra ưu tiên là gì?

c. Cần mô tả giới hạn của kết quả policy ra sao?

### Bài 10 — Một câu từ bộ giải

Một mô phỏng báo “held broken packages”. Người hỗ trợ kết luận chắc chắn có hold đặt bằng `apt-mark`, nhưng chưa chạy showhold hay đọc policy.

a. Kết luận đã đủ bằng chứng chưa?

b. Cần đọc gì tiếp?

c. Vì sao không nên dùng một lệnh bỏ qua hold ngay?

### Bài 11 — Thay yêu cầu trong lúc chẩn đoán

`apt -s upgrade` chưa đưa một gói vào kế hoạch. Sau đó mô phỏng `install` tường minh gói đó đưa ra kế hoạch nâng.

a. Hai phép mô phỏng có cùng yêu cầu không?

b. Kết quả sau có chứng minh phasing/hold không tồn tại ở phép trước không?

c. Cách ghi đúng phép so sánh là gì?

### Bài 12 — Sửa các câu nhớ sai

Đánh dấu đúng/sai và sửa câu sai:

1. Không có hold nghĩa là không có chính sách nào giữ gói.
2. Phần trăm phasing là tỷ lệ máy lỗi đã được xác nhận.
3. Pin và hold là hai tên của cùng một dấu trạng thái.
4. Phụ thuộc bị pin có thể ảnh hưởng ứng dụng không bị pin trực tiếp.
5. Full-upgrade luôn bỏ qua pin và phasing.
6. Mô phỏng không giữ nguyên trạng thái máy cho giao dịch tương lai.
7. Đổi auto thành manual tự tắt phasing.
8. Có thể hoàn thành bài khi máy không có gói đang bị giữ.

## 13. Hướng dẫn đáp án

### Bài 1

a. Có dấu hiệu rõ trong metadata rằng phiên bản đang được triển khai theo đợt.

b. Không trong lần mô phỏng đã nêu: kế hoạch vẫn đề xuất nâng. Phải phân biệt metadata rollout với việc máy cụ thể chưa đủ điều kiện.

c. Không. Đó là thông tin tỷ lệ triển khai, không phải tiến độ tải hay cài.

### Bài 2

a. Không. Candidate và dấu điều khiển hành động là hai lớp khác nhau.

b. Kết quả `apt-mark showhold` có đúng tên gói là bằng chứng về hold.

c. Chưa. Cần tìm lý do vận hành và điều kiện cho phép thay đổi. Một ứng viên mới hơn không tự hủy chính sách giữ.

### Bài 3

a. Phiên bản 1.0 theo các ưu tiên và giả định đã cho.

b. Không. Đây là lựa chọn phiên bản theo pin, không phải dấu hold; showhold rỗng vẫn phù hợp.

c. Cần biết mục đích giữ nhánh 1.x, yêu cầu ứng dụng, nguồn của bản mới và tác động phụ thuộc khi chuyển. Không sửa chỉ để Candidate có số lớn hơn.

### Bài 4

a. Không. Phải xem chính sách của `libdemo` vì đó là điều kiện mà bản mới cần.

b. Ứng dụng yêu cầu ít nhất 2.0 nhưng chính sách hiện chọn thư viện 1.0; tập yêu cầu chưa thỏa trong kế hoạch đó.

c. Không theo dữ kiện: ứng dụng không có hold. Việc gỡ một dấu không có không đổi được pin của phụ thuộc.

### Bài 5

a. Có. Chế độ truyền thống này không thêm gói chưa cài, nên chuyển đổi cần helper có thể bị giữ.

b. Có, `apt upgrade` có thể thêm phụ thuộc mới theo hành vi mặc định được nêu.

c. So sánh `apt-get -s upgrade` với `apt-get -s --with-new-pkgs upgrade` trong cùng trạng thái/cấu hình. Vẫn đọc danh sách gói mới thay vì chỉ xem số lượng.

### Bài 6

a. `full-upgrade` cho phép gỡ gói khi cần giải quyết nâng cấp; `upgrade` không gỡ theo cách đó.

b. Chưa đủ và cũng không cần suy như vậy. Đây là khác biệt phạm vi của chế độ.

c. Đánh giá tác động. Nhu cầu giữ plugin là một ràng buộc vận hành cần xem, không phải điều bộ giải tự biết đầy đủ.

### Bài 7

a. Không. Hold còn có thể tiếp tục giữ gói; các ràng buộc khác cũng cần được xét.

b. Không. Đã có bằng chứng hold và metadata phasing đồng thời.

c. Ghi cả hai, nêu lý do hold chưa biết và phân biệt tác động nào đã xác nhận trong kế hoạch. Không gỡ hold để làm bài có một nguyên nhân duy nhất.

### Bài 8

a. Chưa đủ. Đó mới là một giả thuyết.

b. Ví dụ bốn nhóm: nguồn/độ mới metadata, phiên bản APT/cấu hình, hold/pin/phasing và trạng thái phụ thuộc/phiên bản đã cài. Kiến trúc và yêu cầu lệnh cụ thể cũng có thể cần đối chiếu.

c. Không. Việc đó đổi chính sách chọn của máy, chưa giải thích khác biệt ban đầu và không cần cho chẩn đoán.

### Bài 9

a. Không. Trước hết dữ liệu đầu vào chưa được xác nhận đầy đủ. Cũng cần biết trang công bố có nói đúng suite/kiến trúc/kênh máy đang dùng không.

b. Đọc lỗi nguồn, xác minh nguồn/suite/kiến trúc đúng và xử lý nguyên nhân làm mới trước khi kết luận về một phiên bản không thấy.

c. Nói rằng policy đang phản ánh metadata hiện có tại máy, trong đó một nguồn có thể còn dữ liệu cũ. Chưa xác nhận bản mới có trong chỉ mục hợp lệ cho môi trường này.

### Bài 10

a. Chưa. Câu tổng kết bộ giải không xác nhận một dấu hold cụ thể.

b. Showhold, Installed/Candidate, bảng ưu tiên/nguồn và các dòng phụ thuộc cụ thể trong thông báo. Điều tra gói phụ thuộc bị nêu nếu có.

c. Chưa biết hold có tồn tại hay không, vì sao được đặt và nguyên nhân thật ở đâu. Ghi đè trước khi hiểu có thể thay điều kiện và che vấn đề.

### Bài 11

a. Không. Nâng toàn bộ theo chế độ upgrade khác yêu cầu install tường minh.

b. Không. Một yêu cầu khác có thể được xử lý theo cách khác. Kết quả mới không viết lại các đầu vào của phép trước.

c. Ghi đầy đủ hai lệnh, tùy chọn, quyền, thời điểm và khác biệt kế hoạch; nói rõ đã đổi yêu cầu, không gọi đó là hai phép thử tương đương.

### Bài 12

| Câu | Đáp án | Giải thích |
|---|---|---|
| 1 | Sai | Pin, phasing, phụ thuộc và giới hạn chế độ vẫn có thể tác động |
| 2 | Sai | Tỷ lệ triển khai không phải tỷ lệ lỗi |
| 3 | Sai | Hold điều khiển giữ thay đổi; pin điều khiển ưu tiên phiên bản |
| 4 | Đúng | Bài toán phụ thuộc liên kết lựa chọn của nhiều gói |
| 5 | Sai | Khả năng gỡ gói không tự bỏ các cơ chế chính sách khác |
| 6 | Đúng | Mô phỏng là kế hoạch theo trạng thái lúc tính |
| 7 | Sai | Auto/manual liên quan quản lý phụ thuộc, không tắt phasing |
| 8 | Đúng | Có thể dùng dữ liệu tình huống để luyện các ca máy không có |

## 14. Tự đánh giá trước khi kết thúc

Bạn đạt mục tiêu khi có thể trả lời bằng bằng chứng:

- Tôi đang dùng công cụ, phiên bản và chế độ nào?
- Metadata có đủ mới/đầy đủ để đưa ra kết luận không?
- Gói có hold rõ ràng hay chỉ có thông báo giữ lại?
- Pin nào thật sự áp dụng và ưu tiên nào thể hiện trong policy?
- Phiên bản đang phased hay đã có bằng chứng phasing chặn máy này?
- Phụ thuộc hoặc khả năng thêm/gỡ của chế độ có giải thích kế hoạch không?
- Điều nào còn chưa biết và cần kiểm tra tiếp?

Khi giữ riêng các lớp này, bạn có thể giải thích vì sao một gói chưa nâng mà không vội thay chính sách. Một quyết định chờ, giữ hold hoặc kiểm tra phụ thuộc thêm đều có thể đúng nếu phù hợp bằng chứng và mục đích vận hành của máy.

