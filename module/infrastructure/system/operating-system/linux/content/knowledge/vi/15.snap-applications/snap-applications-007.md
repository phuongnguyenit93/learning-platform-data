# Thiết lập thời điểm refresh và kiểm soát cập nhật theo nhu cầu

Cập nhật tự động giúp ứng dụng Snap nhận các bản sửa và cải tiến mà không cần người dùng gọi lệnh mỗi ngày. Tuy nhiên, máy thuyết trình, máy chạy tác vụ dài hoặc máy dùng mạng tính phí có nhu cầu khác nhau về thời điểm áp dụng thay đổi.

Quản trị tốt không chỉ là “bật” hoặc “tắt” cập nhật. Bạn cần chọn lịch phù hợp, hoãn đúng phạm vi khi có lý do, biết thao tác thủ công nào vẫn có thể cập nhật và kiểm tra điều thực tế đã xảy ra.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Đọc thời điểm refresh bằng `snap refresh --time`.
- Giải thích và thiết lập `refresh.timer` với giờ, ngày, khoảng thời gian và phân bố ngẫu nhiên.
- Phân biệt hold theo snap, hold toàn máy và tùy chọn hệ thống `refresh.hold`.
- Hiểu yêu cầu refresh thủ công có thể vượt phạm vi hoãn nào.
- Cân nhắc mạng metered và ứng dụng đang mở.
- Kiểm chứng cấu hình, theo dõi change và khôi phục chính sách trước khi thực hành.

Môi trường minh họa là Ubuntu có snapd hoạt động. Dùng Bash cho các ví dụ shell. Tùy chọn phụ thuộc phiên bản; đặc biệt `snap refresh --hold`/`--unhold` được tài liệu nêu từ snapd 2.58. Tra trợ giúp cục bộ trước khi dùng.

Bài thực hành gồm phần chỉ đọc cho mọi môi trường được phép quan sát và phần thay đổi tùy chọn trên máy ảo thử nghiệm. Không cần cài thêm ứng dụng, ép một revision mới hoặc tắt cập nhật vô thời hạn để hoàn thành.

`demo-editor`, `demo-service` và các mốc log trong tình huống là dữ kiện giả. Không tìm/cài chúng. Các lệnh thay đổi cấu hình được trình bày để học và chỉ dùng khi phạm vi môi trường đã cho phép.

## 1. Chọn đúng loại điều khiển

| Nhu cầu | Cơ chế cần xem | Phạm vi cần nhớ |
|---|---|---|
| Ưu tiên các lần refresh tự động vào giờ phù hợp | `refresh.timer` | Lịch cấp hệ thống |
| Tạm giữ một snap trong thời gian kiểm thử | `snap refresh --hold=... TEN_SNAP` | Có tên snap; khác với hold toàn máy |
| Tránh auto-refresh trong một đợt bảo trì ngắn | `snap refresh --hold=...` không có tên | Toàn máy, nhưng không chặn mọi lệnh thủ công |
| Hoãn tới một mốc ngày/giờ theo cơ chế tùy chọn hệ thống | `refresh.hold` | Có định dạng và giới hạn riêng |
| Hạn chế refresh trên mạng được phát hiện là metered | `refresh.metered` | Phụ thuộc nhận diện mạng và chính sách |
| Chọn nhánh phiên bản ứng dụng | Kênh Tracking | Không phải lịch |
| Giữ số revision cũ | `refresh.retain` | Lưu trữ, không phải giờ cập nhật |

Đừng dùng một điều khiển để mô tả tác dụng của điều khiển khác. Chẳng hạn, tăng số revision giữ lại không hoãn bản mới; chuyển kênh không tạo một khung giờ bảo trì; hold không đóng băng mọi cách người quản trị có thể cập nhật.

Một chính sách thực tế có thể dùng lịch và một hold tạm thời cùng lúc. Khi đọc kết quả, cần biết lớp nào đang tác động, thay vì thấy một `next` trong lịch rồi bỏ qua trạng thái `held`.

### 1.1. Phân biệt truy vấn và yêu cầu thay đổi

~~~bash
snap refresh --time
snap refresh --list
~~~

Hai lệnh trên phục vụ quan sát lịch và thông tin cập nhật. Ngược lại:

~~~bash
sudo snap refresh
sudo snap refresh TEN_SNAP
~~~

là yêu cầu refresh thật. Lệnh không có tên có thể tác động nhiều snap. `TEN_SNAP` là chỗ giữ chỗ; thay bằng tên thật nếu đang thực hiện công việc được phép.

Không gọi refresh thật chỉ để xem “có gì mới”. Bài này dùng truy vấn để lập hồ sơ trước, rồi mới trình bày cách áp dụng trong phạm vi bảo trì phù hợp.

## 2. Đọc lịch và trạng thái trước khi thay đổi

~~~bash
snap version
date '+%Y-%m-%d %H:%M:%S %z %Z'
snap refresh --time
snap list
~~~

Nếu Ubuntu dùng systemd và công cụ có sẵn, có thể đọc thêm:

~~~bash
timedatectl status
~~~

Ghi phiên bản snapd, giờ/múi giờ của máy và môi trường đang quan sát. Lịch trên máy chủ dùng giờ UTC có thể không trùng giờ làm việc của người vận hành ở địa điểm khác.

Ví dụ minh họa:

~~~text
timer: 00:00~24:00/4
last: today at 07:20 +07
next: today at 13:08 +07
~~~

`timer` mô tả quy tắc; `last` và `next` là các mốc được công cụ báo. Một mốc lịch chưa chứng minh có revision mới được cài, có kết nối mạng hay ứng dụng đã được kiểm thử.

Giờ trong ví dụ chỉ để đọc định dạng. Dùng múi giờ/offset mà máy thật hiển thị; không tự gắn nhãn UTC cho một đầu ra đang là giờ địa phương. Khi thay múi giờ hoặc đồng hồ trong công việc khác, cần kiểm tra lại lịch. Không sửa timezone chỉ để làm một ví dụ khớp.

### 2.1. Đọc cấu hình đã đặt

~~~bash
snap get system refresh.timer
snap get system refresh.hold
snap get system refresh.metered
~~~

Một khóa có thể chưa được đặt tường minh. Phân biệt “chưa đặt nên dùng hành vi mặc định” với “đã đặt một chuỗi trông giống mặc định”. Nếu công cụ báo không có khóa, giữ thông báo; không tự ghi chuỗi rỗng vào hồ sơ như thể đó là một giá trị hợp lệ.

`snap refresh --time` cho cái nhìn về lịch hiệu lực, còn `snap get` giúp ghi cấu hình để khôi phục. Cần cả hai khi thực hành thay đổi.

Không in hoặc chia sẻ toàn bộ cấu hình hệ thống nếu chỉ cần vài khóa refresh. Cấu hình khác của môi trường có thể chứa thông tin không liên quan tới bài.

### 2.2. Nếu không đọc được

| Biểu hiện | Cách ghi và bước tiếp theo |
|---|---|
| Không có lệnh `snap` | Chưa thể thực hành trên môi trường đó; dùng phần tình huống |
| Không kết nối được snapd | Giữ lỗi dịch vụ/socket, chưa kết luận ứng dụng hỏng |
| Thiếu quyền đọc cấu hình | Dùng quyền phù hợp nếu được phép, hoặc ghi giới hạn |
| Tùy chọn không được hỗ trợ | Ghi phiên bản, tra `snap help` của máy |
| Truy vấn Store thất bại | Tách lỗi mạng khỏi thông tin lịch cục bộ |
| Có một change đang chạy | Đọc change/tasks trước, không sửa trạng thái nội bộ |

Không cần dừng dịch vụ, xóa cache hoặc tạo hold mới để giải quyết một vấn đề thu thập dữ liệu.

## 3. Hiểu chuỗi refresh.timer

`refresh.timer` dùng cú pháp timer của Snap, không phải cron năm trường. Các giờ dùng định dạng 24 giờ. Một số ký hiệu nhỏ làm thay đổi hẳn ý nghĩa lịch.

| Ký hiệu/thành phần | Cách hiểu |
|---|---|
| `02:00` | Một thời điểm trong ngày |
| `mon`, `fri` | Ngày trong tuần |
| `mon-fri` | Dải ngày từ thứ Hai tới thứ Sáu |
| `02:00-04:00` | Một cửa sổ bắt đầu sự kiện |
| `02:00~04:00` | Cửa sổ có phân bố thời điểm ngẫu nhiên |
| `/2` sau một khoảng | Chia khoảng thành hai cơ hội/sự kiện |
| `,` trong một tập | Liệt kê ngày hoặc giờ của tập đó |
| `,,` | Ghép các tập lịch độc lập |

`/2` không có nghĩa “cứ hai giờ” trong mọi chuỗi. Dải `08:00-16:00/2` chia khoảng tám giờ thành hai phần, khác một yêu cầu lặp đều mỗi hai giờ.

### 3.1. Bảng ví dụ để đọc

| Chuỗi | Diễn giải |
|---|---|
| `23:00` | Mỗi ngày vào mốc 23:00 theo lịch |
| `mon-fri,02:00~04:00` | Ngày làm việc, một cơ hội được phân bố trong cửa sổ 02:00–04:00 |
| `02:00~04:00,14:00~16:00` | Hai cửa sổ mỗi ngày |
| `00:00~24:00/4` | Bốn phần sáu giờ, thời điểm ngẫu nhiên trong từng phần |
| `mon,02:00,,fri,18:00` | Thứ Hai lúc 02:00 và thứ Sáu lúc 18:00 |
| `mon,fri,02:00,18:00` | Cả hai mốc giờ trên cả hai ngày đã liệt kê |

Không cần học mọi dạng lịch tháng để dùng tốt lịch bảo trì cơ bản. Nếu dùng cú pháp phức tạp hơn, giải thích trước bằng lời, rồi đối chiếu lịch mà máy báo. [Cú pháp timer Snap](https://snapcraft.io/docs/reference/administration/timer-string-format/).

### 3.2. Dấu gạch và dấu ngã không có cùng mục đích

Một cửa sổ bằng dấu `-` mô tả cơ hội để sự kiện bắt đầu, với xu hướng ở thời điểm sớm phù hợp. Thay bằng `~` thêm phân bố thời điểm trong cửa sổ.

Điều đó hữu ích khi nhiều máy cùng dùng một chính sách: không cần mọi máy đều bắt đầu tải đúng một phút. Nó không tạo một cam kết rằng mọi máy sẽ nhận cùng revision vào cùng một thời điểm.

Không dùng dấu `~` như ký hiệu “xấp xỉ giờ địa phương” hoặc như ký hiệu home trong trường hợp này. Nó thuộc cú pháp timer, nằm trong chuỗi giá trị được truyền cho snapd.

### 3.3. Cửa sổ bắt đầu không phải hạn kết thúc

Giả sử lịch là `02:00~04:00` và một giao dịch bắt đầu lúc 03:55. Không được suy nó chắc chắn kết thúc trước 04:00. Tải dữ liệu, xử lý hooks hoặc dịch vụ có thể kéo dài.

Lịch cũng không đánh thức bảo đảm một máy đã tắt, không cung cấp mạng và không bảo đảm Store có bản mới. Vì vậy nhu cầu “không có thao tác nào đang chạy sau 04:00” cần kế hoạch vận hành rộng hơn một timer.

Ghi riêng:

- Cửa sổ bắt đầu được phép.
- Khoảng thời gian dự kiến đủ để thao tác hoàn tất.
- Điều kiện máy phải bật và có kết nối.
- Phép kiểm tra sau cập nhật.

Không viết “tắt hoàn toàn cập nhật ngoài cửa sổ” nếu bạn mới chỉ đặt lịch auto-refresh mà chưa xét yêu cầu thủ công, hold và giao dịch đang chạy.

## 4. Đặt lịch và đọc lại ngay

Ví dụ trên máy thử được phép:

~~~bash
sudo snap set system refresh.timer='02:00~04:00'
snap get system refresh.timer
snap refresh --time
~~~

Dấu nháy giúp truyền nguyên chuỗi, nhất là khi có ký tự đặc biệt. Lệnh `set` là thay đổi thật ở cấp hệ thống, không phải bản nháp chỉ dành cho một ứng dụng.

Sau khi đặt, kiểm tra:

1. Lệnh có thành công không?
2. Giá trị được đọc lại có đúng không?
3. Lịch `next` và các dấu hold có phù hợp cách hiểu không?
4. Múi giờ/offset có đúng môi trường cần vận hành không?
5. Có change nào đã bắt đầu từ trước không?

Không cần chờ tới cửa sổ mới để hoàn thành phần học cú pháp. Được máy chấp nhận cấu hình và hiển thị lịch là một mức kiểm chứng; giao dịch thực tế cần bằng chứng riêng khi nó xảy ra.

### 4.1. Khôi phục đúng trạng thái trước

Nếu trước đó khóa có một giá trị tường minh, đặt lại **đúng giá trị đã ghi**:

~~~bash
sudo snap set system refresh.timer='GIA_TRI_TRUOC_DO'
~~~

`GIA_TRI_TRUOC_DO` là chỗ giữ chỗ, không phải chuỗi để chạy nguyên văn.

Nếu trước đó khóa chưa được đặt, gỡ cấu hình bạn vừa thêm:

~~~bash
sudo snap unset system refresh.timer
~~~

Sau đó đọc lại `snap refresh --time` và kiểm tra khóa. Không luôn đặt một chuỗi “mặc định” do nhớ từ Internet: giá trị chưa đặt và cấu hình tường minh là hai trạng thái khác nhau.

`unset` chỉ bỏ đúng tùy chọn; không gỡ snap hoặc ngừng dịch vụ. Cách dùng set/get/unset thuộc giao diện quản lý cấu hình, không cần sửa `/var/lib/snapd/state.json` bằng tay. [Giao diện cấu hình snap(8)](https://manpages.debian.org/bookworm/snapd/snap.8.en.html).

## 5. Hoãn theo nhu cầu bằng refresh --hold

Trên snapd hỗ trợ giao diện này, dùng một thời hạn tường minh thay vì mặc định vô thời hạn. Ví dụ cú pháp với tên giả:

~~~bash
sudo snap refresh --hold=2h demo-editor
~~~

Lệnh tạo/thay đổi hold cho snap đã nêu; không tạo một lịch lặp mỗi hai giờ. Cần biết hold trước đó là gì để tránh thay một chính sách đang được người khác dùng.

Đơn vị thời hạn được tài liệu nêu gồm giây, phút và giờ. Chẳng hạn `90m` hoặc `2h30m` dễ đọc trong một đợt bảo trì ngắn. Đừng mặc định hậu tố `d` được chấp nhận theo mọi phiên bản; dùng trợ giúp cục bộ.

Nếu bỏ phần thời hạn, `--hold` mặc định có thể là `forever`. Vì vậy câu lệnh trông ngắn hơn không có nghĩa phạm vi nhẹ hơn. Bài không dùng hold vô thời hạn làm cấu hình mặc định.

### 5.1. Bảng phạm vi cần nhớ

| Hold được đặt bằng | Auto-refresh | Refresh thủ công chung `snap refresh` | Refresh nhắm đích `snap refresh demo-editor` |
|---|---|---|---|
| `--hold=2h demo-editor` | Giữ snap đó | Giữ snap đó trong yêu cầu chung | Hold này không chặn yêu cầu nhắm đích |
| `--hold=2h` không có tên | Hoãn auto-refresh toàn máy | Hold toàn máy này không chặn | Hold toàn máy này không chặn |

Bảng nói về tác dụng của **hold tương ứng**, không bảo đảm các yêu cầu thủ công sẽ thành công trước mọi điều kiện khác. Mạng, ứng dụng đang mở, quyền, validation hoặc một change xung đột vẫn có thể gây lỗi.

Nếu đồng thời có hold theo snap và hold toàn máy, đọc cả hai phạm vi. Đừng thấy một lệnh thủ công bị bỏ qua rồi quy kết sai cơ chế. [Phạm vi hold trong hướng dẫn Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

### 5.2. Ví dụ một đợt thuyết trình

Giả định ứng dụng `demo-editor` đang phục vụ một buổi trình diễn và bạn cần giữ nó trong hai giờ. Hold theo snap phù hợp hơn với mục tiêu giữ đúng ứng dụng đó so với việc dừng toàn bộ dịch vụ quản lý Snap.

Tuy nhiên, một người quản trị vẫn có thể yêu cầu refresh nhắm đích. Vì vậy hồ sơ thay đổi nên ghi:

~~~text
Đối tượng: demo-editor
Lý do: giữ revision trong buổi trình diễn
Phạm vi: hold theo snap
Hết hạn: mốc được lệnh báo
Trong thời gian đó: không gửi yêu cầu refresh nhắm đích
Người/quy trình rà soát: ...
~~~

Không chạy targeted refresh chỉ để “kiểm tra hold có hoạt động không”. Bạn đang dùng đúng kiểu yêu cầu mà hold này không nhằm chặn.

### 5.3. Đọc lại trạng thái sau khi đặt

~~~bash
snap list
snap info demo-editor
snap refresh --time
~~~

Dùng đúng tên đã cài trên máy thật. Dấu `held` trong Notes, thông tin hold được hiển thị và mốc từ chính lệnh đặt là các đầu mối. Không đoán thời hạn từ một dấu Notes đơn lẻ nếu công cụ chỉ hiện có/không có.

Ghi giờ/offset của đầu ra. Hai người ở hai múi giờ cần cùng hiểu một mốc hết hạn, không chỉ ghi “chiều nay”.

### 5.4. Gỡ đúng hold do bạn tạo

Với hold theo snap:

~~~bash
sudo snap refresh --unhold demo-editor
~~~

Với hold auto-refresh toàn máy do bạn vừa tạo trong công việc đã xác định:

~~~bash
sudo snap refresh --unhold
~~~

Hai lệnh không thay thế nhau. Không dùng lệnh không tên như nút “xóa mọi loại chính sách ở mọi nơi”. Sau thao tác, đọc lại trạng thái để biết hold nào còn tác động.

Nếu hold đã có trước khi bạn bắt đầu, không unhold để “khôi phục bài”. Bài thực hành chỉ tạo hold khi đã xác nhận không có chính sách cần giữ trên đối tượng; nếu chưa biết trạng thái trước, dùng phần chỉ đọc.

### 5.5. Hết thời hạn không đồng nghĩa cập nhật xong ngay

Khi hold hết hạn hoặc bị gỡ, một điều kiện ngăn đã được bỏ. Snapd còn lịch, mạng, kênh và trạng thái máy để xử lý. Muốn biết bản mới có thực sự áp dụng, phải đọc change và revision.

Ngược lại, gỡ hold có thể khiến một tác vụ đang chờ sớm đủ điều kiện chạy. Đừng gỡ vào một thời điểm không sẵn sàng cho thay đổi rồi nói sẽ đợi tới ngày khác.

## 6. refresh.hold dạng mốc ngày/giờ và khác biệt phiên bản

Bạn có thể gặp cấu hình hệ thống như:

~~~text
refresh.hold = một timestamp RFC 3339
~~~

Khác với chuỗi timer lặp, timestamp chỉ một thời điểm tuyệt đối, có ngày và offset múi giờ. Ví dụ giả định:

~~~text
2030-05-14T18:00:00+07:00
~~~

Không chạy mốc cố định trên giấy này. Khi cần một mốc thật trong tương lai trên GNU date của Ubuntu:

~~~bash
hold_until=$(date --date='tomorrow 18:00' '+%Y-%m-%dT%H:%M:%S%:z')
printf '%s\n' "$hold_until"
~~~

Đây mới là tạo và đọc chuỗi trong shell. Chỉ sau khi đã kiểm tra mốc, quyền thay đổi và trạng thái trước, cú pháp đặt có thể là:

~~~bash
sudo snap set system refresh.hold="$hold_until"
snap get system refresh.hold
snap refresh --time
~~~

`refresh.hold` cấp hệ thống và hold không nêu tên ở giao diện refresh có liên quan tới điều khiển auto-refresh toàn máy. Không coi chúng là hai lớp hoàn toàn độc lập để thử đổi luân phiên mà không đọc lại. Gỡ một cấu hình có thể ảnh hưởng chính sách toàn máy đang dùng.

### 6.1. Không áp giới hạn của hướng dẫn cũ cho mọi bản mới

Một số tài liệu lịch sử hoặc đoạn hướng dẫn còn nêu giới hạn hoãn 90 ngày. Trong khi đó, giao diện `--hold` từ snapd 2.58 hỗ trợ thời hạn hoặc `forever`; mã nguồn của bản 2.58 cũng xử lý hold hệ thống theo mốc/forever mà không cắt mốc đó về 90 ngày.

Vì vậy không viết hai quy tắc mâu thuẫn “hold vô thời hạn” và “mọi hold luôn tự mất sau 90 ngày” cho cùng một máy. Ghi phiên bản, cơ chế và trạng thái thật. [Xử lý hold trong snapd 2.58](https://github.com/canonical/snapd/blob/2.58/overlord/snapstate/autorefresh.go).

Bài thực hành ưu tiên một hold ngắn có thời hạn rõ trên giao diện được hỗ trợ. Không cần thử giới hạn nhiều ngày để học cách điều khiển cập nhật.

### 6.2. Khôi phục cấu hình mốc cũng cần trạng thái trước

Nếu bạn đã thay một mốc có trước, phải khôi phục đúng chính sách đã được ghi, không chỉ unset. Nếu khóa trước đó không được đặt và bạn được phép bỏ cấu hình vừa thêm:

~~~bash
sudo snap unset system refresh.hold
~~~

Sau đó kiểm tra `snap refresh --time`, thông tin hold và những snap có hold riêng. Không mặc định bỏ khóa này đồng nghĩa mọi snap đã hết hold.

Không dùng vòng lặp liên tục gia hạn mốc để biến một hold tạm thời thành hoãn không ai chịu trách nhiệm. Nếu cần quản lý bản cập nhật lâu dài, cần hồ sơ kiểm thử, người chịu trách nhiệm và cơ chế triển khai phù hợp.

## 7. Mạng metered: một điều kiện mạng, không phải lịch bảo trì

Máy dùng dữ liệu di động có thể muốn tránh tải tự động khi kết nối được nhận diện là metered. Cú pháp điều khiển:

~~~bash
snap get system refresh.metered
sudo snap set system refresh.metered=hold
~~~

Đây là thay đổi cấp hệ thống. Nó có ý nghĩa khi snapd nhận được thông tin mạng metered, thông thường qua NetworkManager trong quy trình được tài liệu mô tả.

Không phải cứ kết nối tốn tiền là hệ thống tự biết. Một máy chủ dùng bộ quản lý mạng khác hoặc đường truyền không được đánh dấu cần được kiểm tra riêng. Không cấu hình sai trạng thái mạng chỉ để dùng metered như một cách tắt cập nhật.

Nếu muốn bỏ cấu hình bạn vừa đặt và khóa trước đó chưa được đặt:

~~~bash
sudo snap unset system refresh.metered
~~~

Nếu trước đó có giá trị riêng, khôi phục đúng giá trị đã ghi. Tài liệu cũng mô tả giá trị `null` để cho phép lại; cần hiểu đó là xử lý giá trị cấu hình, không phải chuỗi timer.

### 7.1. Không dùng metered làm cam kết “không tải byte nào”

Chính sách metered không thay thế thiết kế kết nối ngoại tuyến, không chặn mọi lệnh cài/refresh do quản trị viên yêu cầu và không là tường lửa cho mọi truy cập mạng của ứng dụng.

Các phiên bản snapd còn có điều kiện chống trì hoãn quá lâu trong xử lý auto-refresh trên metered. Vì thế đừng coi nó là một hold vô thời hạn có cùng ngữ nghĩa với `--hold`. [Xử lý metered trong snapd](https://github.com/canonical/snapd/blob/2.58/overlord/snapstate/autorefresh.go).

Trong bài chỉ cần đọc và giải thích chính sách. Không thay profile mạng của máy đang làm việc hoặc cố tạo một giao dịch tải lớn để kiểm nghiệm.

## 8. Ứng dụng đang mở và dịch vụ cần được tính vào kế hoạch

Refresh awareness có thể trì hoãn/tiếp tục cập nhật của ứng dụng đang chạy và hiển thị thông báo, tùy phiên bản/môi trường. Đó là cơ chế bổ sung cho trải nghiệm ứng dụng, không phải một hold vận hành do quản trị viên đặt.

Không dùng việc giữ cửa sổ mở suốt nhiều ngày như phương pháp kiểm soát lâu dài. Tài liệu mô tả giới hạn trì hoãn cho ứng dụng đang mở; cấu hình và bản snapd có thể ảnh hưởng hành vi. Đọc thông báo cụ thể, lưu công việc và chọn thời điểm đóng phù hợp. [Refresh awareness](https://snapcraft.io/docs/explanation/how-snaps-work/refresh-awareness/).

Với yêu cầu refresh thủ công, công cụ có thể từ chối do ứng dụng vẫn chạy. Điều đó không có nghĩa timer sai. Lưu thông báo/process IDs được nêu rồi xử lý theo quy trình, không kill mọi tiến trình có tên gần giống.

Một snap cung cấp dịch vụ cũng có thể chịu ảnh hưởng khi revision được áp dụng. Cửa sổ bảo trì cần xét người dùng, dữ liệu, kiểm tra dịch vụ và thời gian phục hồi nếu có vấn đề. Đặt timer không chứng minh dịch vụ sẽ không bị gián đoạn.

## 9. Kiểm chứng một chính sách bằng ba lớp bằng chứng

### 9.1. Cấu hình: đã đặt đúng giá trị chưa?

Dùng `snap get` cho đúng khóa vừa thay và `snap refresh --time` cho lịch đang báo. Giữ cả lỗi nếu lệnh không được chấp nhận.

Ví dụ, bạn định đặt `02:00~04:00` nhưng gõ sai tên khóa. Chỉ ghi “đã chạy lệnh set” không chứng minh lịch đã đổi. Bằng chứng cần là giá trị đọc lại và kết quả trạng thái sau đó.

### 9.2. Kế hoạch/trạng thái: điều kiện nào còn giữ?

Đọc các hold theo snap, hold toàn máy, kết nối và thông báo ứng dụng đang chạy. Một `next` vẫn có thể kèm thông tin held; bỏ phần ghi chú có thể làm người đọc hiểu sai.

`snap refresh --list` giúp xem cập nhật đang được báo. Nó không giữ nguyên nội dung Store và không phải mô phỏng đầy đủ hooks/dịch vụ. Có bản mới được liệt kê chưa là bằng chứng đã cài.

### 9.3. Thực tế: revision và change nào đã đổi?

~~~bash
snap list
snap changes --abs-time
~~~

Chọn ID change liên quan rồi đọc:

~~~bash
snap tasks CHANGE_ID
~~~

`CHANGE_ID` là chỗ giữ chỗ. Đây là ID của thao tác, khác với `Rev` trong danh sách ứng dụng.

Ví dụ giả định:

~~~text
ID  Status  Spawn                    Ready                    Summary
81  Done    2030-05-14T02:18:00+07:00 2030-05-14T02:21:00+07:00 Auto-refresh ...
~~~

Cách đọc: snapd ghi một change hoàn tất trong khoảng đó. Muốn biết snap/revision nào liên quan, xem tasks và trạng thái cục bộ. Muốn biết chức năng còn hoạt động, dùng phép kiểm tra ứng dụng phù hợp.

Không gọi timer thành công chỉ vì có một giao dịch thủ công xảy ra đúng giờ tương tự. Loại yêu cầu, Summary và nhiệm vụ cần được xem để phân biệt.

### 9.4. Hoàn nguyên cấu hình không hoàn nguyên revision

Nếu trong lúc thực hành đã có auto-refresh, việc đặt lại timer chỉ đưa chính sách lịch về trạng thái trước. Nó không tự đưa các ứng dụng về revision cũ hay hoàn tác dữ liệu.

Đây là lý do chỉ thay lịch trong một môi trường chấp nhận được các refresh có thể xảy ra, kể cả trước khi bạn kịp đọc lại. Nếu không muốn bất kỳ thay đổi phần mềm nào trên máy, dùng phần chỉ đọc và bài tập trên giấy.

Không chạy revert hàng loạt để “dọn bài”. Quay lui nội dung ứng dụng và dữ liệu là một công việc khác cần được đánh giá riêng.

## 10. Thiết kế chính sách từ nhu cầu thực tế

### 10.1. Máy trạm làm việc theo giờ

Giả định máy thường bật từ 08:00 tới 18:00, làm việc tương tác từ 09:00 tới 17:00. Đặt lịch duy nhất 02:00 mỗi đêm có thể trông hợp lý trên giấy nhưng máy thường không hoạt động vào lúc đó.

Cần cân nhắc một cửa sổ khi máy thực sự bật, không chồng vào công việc quan trọng và đủ thời gian kiểm tra. Không có một chuỗi timer tối ưu cho mọi người dùng.

Hồ sơ nên ghi thời gian sử dụng thật và ai xác nhận sau thay đổi. Đừng chỉ chọn “ban đêm” theo thói quen.

### 10.2. Máy thuyết trình hoặc đo đạc một buổi

Nhu cầu là bảo vệ một khoảng tác vụ hữu hạn. Hold có thời hạn và đúng snap có thể phản ánh mục tiêu rõ hơn sửa lịch toàn máy rồi quên trả lại.

Cần có mốc kết thúc/kiểm tra, đồng thời không dùng targeted refresh trong khoảng đó. Nếu nhiều thành phần cùng phục vụ công việc, xác định chính xác phạm vi cần giữ; một ứng dụng có hold không có nghĩa mọi snap khác đều bị giữ theo.

### 10.3. Máy chủ cung cấp dịch vụ

Một cửa sổ ban đêm vẫn có thể là giờ cao điểm của người dùng ở múi giờ khác. Cần xem tác động dịch vụ, khả năng giám sát và người trực khi có vấn đề.

Timer toàn máy không tạo lịch riêng cho từng dịch vụ. Nếu yêu cầu các nhóm snap có quy trình kiểm thử/cập nhật khác nhau, cần chính sách và công cụ triển khai phù hợp, không chỉ thêm nhiều chuỗi lịch vào một khóa rồi tưởng mỗi chuỗi gắn với một tên snap.

Kênh Tracking, validation và revision mong muốn là các câu hỏi nội dung cập nhật. Chúng khác câu hỏi thời điểm. Bài này không triển khai toàn bộ quản lý đội máy hoặc cụm dịch vụ.

### 10.4. Laptop dùng dữ liệu di động

Nhu cầu có thể là hạn chế tải trên một kết nối metered và vẫn nhận cập nhật khi về mạng phù hợp. Phải xác nhận cơ chế nhận diện kết nối có hoạt động.

Không chọn lịch vào giờ mà người dùng luôn di chuyển rồi chờ hệ thống tự hiểu chi phí mạng. Cũng không dùng mạng metered giả để hoãn mãi mà không có người theo dõi bản vá.

### 10.5. Đợt kiểm thử bản mới

Một hold ngắn có thể tạo khoảng kiểm thử. Nó không tự chọn revision, không tự lưu dữ liệu và không chứng minh bản tiếp theo đã đạt yêu cầu.

Hồ sơ đợt thử nên có:

| Nội dung | Ví dụ dữ kiện cần ghi |
|---|---|
| Đối tượng | Tên snap/instance, Rev, Tracking hiện tại |
| Lý do giữ | Chờ kiểm thử một thay đổi cụ thể |
| Hạn | Mốc hết hold và mốc đánh giá sớm hơn nếu cần |
| Tiêu chí | Tác vụ ứng dụng/dịch vụ cần đạt |
| Người theo dõi | Ai quyết định tiếp tục hoặc dừng giữ |
| Kết thúc | Unhold/refresh theo kế hoạch và xác minh |
| Dữ liệu | Cách bảo vệ/khôi phục dữ liệu nếu ứng dụng thay đổi |

Nếu hết hạn kiểm thử mà chưa có quyết định, phải đánh giá lại có chủ đích. Một lệnh forever không thay thế việc theo dõi.

## 11. Thực hành phần A: đọc chính sách hiện tại

### 11.1. Mục tiêu và điều kiện

Phần này không thay chính sách hoặc yêu cầu refresh thật. Bạn cần quyền quan sát môi trường Ubuntu có snapd. Nếu một truy vấn lỗi, ghi lỗi và giới hạn; không “sửa để làm bài” bằng cách dừng dịch vụ hoặc đổi quyền hệ thống.

Kết quả cần nộp gồm thời gian/múi giờ, phiên bản, lịch đang báo, các khóa refresh liên quan và một đánh giá ngắn về nhu cầu máy.

### 11.2. Bước 1 — Ghi ngữ cảnh

~~~bash
date '+%Y-%m-%d %H:%M:%S %z %Z'
cat /etc/os-release
snap version
snap help refresh
~~~

Tìm xem bản công cụ có các tùy chọn `--time`, `--list`, `--hold` và `--unhold` cần dùng hay không. Không nâng snapd chỉ để làm phần thay đổi nếu môi trường chưa cho phép.

Nếu ở container hoặc một môi trường quản lý tập trung, ghi rõ. Chưa xác định được quyền sở hữu chính sách thì chỉ làm phần đọc.

### 11.3. Bước 2 — Ghi lịch và khóa cấu hình

~~~bash
snap refresh --time
snap get system refresh.timer
snap get system refresh.hold
snap get system refresh.metered
snap list
~~~

Điền:

| Mục | Quan sát | Hạn chế |
|---|---|---|
| Múi giờ/offset | ... | ... |
| Timer hiệu lực | ... | ... |
| Timer đã đặt tường minh hay chưa | ... | ... |
| Last/next | ... | ... |
| Hold toàn máy nhìn thấy | ... | ... |
| Hold theo snap nhìn thấy | ... | ... |
| Chính sách metered | ... | ... |
| Phiên bản có hỗ trợ hold mới không | ... | ... |

Nếu một khóa chưa đặt, ghi đúng “chưa đặt theo kết quả đọc”; nếu có lỗi quyền, ghi “chưa xác định”, không điền hai trường này như nhau.

Không tự kết luận không có hold theo snap chỉ vì `refresh.hold` chưa đặt. Đọc trạng thái đối tượng và hồ sơ cấu hình nếu cần.

### 11.4. Bước 3 — Xem giao dịch liên quan

~~~bash
snap changes --abs-time
~~~

Nếu có một auto-refresh gần đây, chọn đúng ID và xem tasks. Ghi loại thao tác, thời điểm và revision liên quan nếu xác định được.

Không có giao dịch gần đây cũng hợp lệ. Không gửi lệnh refresh thật để tạo bằng chứng mà mục tiêu phần A không yêu cầu.

### 11.5. Bước 4 — Đánh giá phù hợp nhu cầu

Trả lời bằng thông tin của môi trường:

1. Máy thường bật vào những giờ nào?
2. Cửa sổ hiện tại có chồng công việc quan trọng không?
3. Có đủ thời gian xử lý/kiểm tra sau điểm bắt đầu muộn nhất không?
4. Có hold nào chưa biết lý do hoặc người chịu trách nhiệm không?
5. Mạng có yếu tố metered cần xác nhận không?
6. Việc người quản trị chạy refresh thủ công được phối hợp thế nào?

Kết quả có thể là “giữ chính sách hiện có”. Không cần đề xuất thay đổi nếu bằng chứng cho thấy chưa có vấn đề hoặc chưa có đủ yêu cầu.

## 12. Thực hành phần B: đặt rồi khôi phục timer trên máy thử

### 12.1. Chỉ áp dụng khi chấp nhận phạm vi toàn máy

Dùng VM thử nghiệm do bạn quản trị. Cần biết timer trước đó, có/không có khóa tường minh và không có công cụ quản lý tập trung đang ghi lại chính sách.

Nếu timer báo `managed`, có hold chưa rõ hoặc máy đang phục vụ người khác, dừng ở phần A. Không ghi đè cơ chế quản lý đó.

Thay timer có thể làm các snap đủ điều kiện refresh trong lúc thực hành. Chỉ làm phần B khi chấp nhận thay đổi phần mềm có thể xảy ra. Không có lệnh xem trước bảo đảm môi trường sẽ đứng yên giữa set và restore.

### 12.2. Bước 1 — Lập dòng khôi phục trước khi set

Ghi một trong hai trường hợp:

~~~text
A. Khóa refresh.timer đã đặt:
   Giá trị nguyên văn:
   Lệnh đặt lại giá trị này:

B. Khóa refresh.timer chưa đặt:
   Lệnh khôi phục: sudo snap unset system refresh.timer
~~~

Nếu không phân biệt được A/B, chưa thay. Không lấy một giá trị mặc định trên máy khác làm giá trị trước của máy bạn.

Ghi thêm `snap refresh --time` và `snap changes` để biết có thao tác đang xử lý không. Không abort một change đang chạy để tạo điểm bắt đầu “sạch”.

### 12.3. Bước 2 — Đặt một lịch đơn giản

Ví dụ trên VM được phép:

~~~bash
sudo snap set system refresh.timer='02:00~04:00'
set_rc=$?
printf 'snap set exit=%s\n' "$set_rc"
~~~

Giữ mã thoát ngay sau lệnh. Nếu lỗi, đọc lại cấu hình để xác định trạng thái; không giả định một giá trị mới đã được lưu chỉ vì lệnh được nhập.

Đọc:

~~~bash
snap get system refresh.timer
snap refresh --time
~~~

So sánh quy tắc, giờ máy và `next`. Nếu có hold, ghi nó và không gỡ để ép lịch chạy.

### 12.4. Bước 3 — Khôi phục ngay sau phần quan sát

Nếu trường hợp A, dùng giá trị nguyên văn đã ghi:

~~~bash
sudo snap set system refresh.timer='GIA_TRI_TRUOC_DO'
~~~

Nếu trường hợp B:

~~~bash
sudo snap unset system refresh.timer
~~~

Chỉ chạy nhánh phù hợp, không chạy cả hai.

Xác minh:

~~~bash
snap get system refresh.timer
snap refresh --time
snap changes --abs-time
~~~

Nếu khóa trước chưa đặt, thông báo khóa không tồn tại có thể phù hợp với mục tiêu khôi phục; phân biệt nó với lỗi không kết nối snapd.

Không dùng “next giống hệt tới từng giây” làm tiêu chí duy nhất, vì cửa sổ có phân bố ngẫu nhiên và thời gian quan sát đã trôi qua. Tiêu chí chính là chính sách đã được khôi phục đúng và các thay đổi khác, nếu có, được ghi nhận.

### 12.5. Bước 4 — Ghi điều đã và chưa kiểm chứng

Một kết luận mẫu:

> Đã đặt một timer thử và đọc lại giá trị được máy chấp nhận. Sau đó khôi phục khóa về trạng thái trước. Chưa quan sát một auto-refresh chạy theo lịch thử. Trong khoảng thực hành có/không thấy change mới theo phạm vi dữ liệu đã đọc.

Nếu có refresh, nêu revision và trạng thái change đã quan sát, không khẳng định restore timer đã hoàn tác revision.

## 13. Thực hành phần C tùy chọn: hold ngắn cho một snap thử

Phần này chỉ làm trên VM do bạn quản trị, snapd có hỗ trợ và một snap thử đã cài mà bạn được phép thay chính sách. Không cần cài thêm snap để đạt bài.

Chọn đúng một instance ứng dụng. Nếu có hold trước, không xác định được hạn/lý do, hoặc ứng dụng nằm trong quy trình quản lý khác, bỏ qua phần C và dùng bài tập tình huống.

### 13.1. Ghi đối tượng trước khi giữ

~~~bash
snap list TEN_SNAP
snap info TEN_SNAP
snap refresh --time
~~~

Thay `TEN_SNAP` bằng tên thật. Ghi Rev/Tracking và những thông tin hold hiện có. Lưu đầu ra để phân biệt hold do bài tạo với chính sách ban đầu.

Bài này chỉ tạo hold khi đã xác định không có hold cần giữ trên đối tượng. Không ghi đè một hold vô thời hạn bằng hai giờ rồi coi đó là thay đổi không đáng kể.

### 13.2. Tạo hold có thời hạn

~~~bash
sudo snap refresh --hold=2h TEN_SNAP
~~~

Ghi nguyên mốc hết hạn mà lệnh báo và thời điểm bắt đầu thực hành. Sau đó đọc lại list/info.

Không gửi:

~~~text
snap refresh TEN_SNAP
~~~

để “thử giữ”. Yêu cầu nhắm đích là loại hold theo snap không nhằm chặn; nó có thể thực hiện cập nhật thật.

Cũng không gửi refresh chung để kiểm tra nếu chưa chấp nhận thay đổi ở các snap khác. Bạn có thể kiểm chứng việc thiết lập bằng trạng thái và dùng bài tập để hiểu ma trận tác dụng.

### 13.3. Bỏ đúng hold thử nghiệm

Khi kết thúc, bỏ hold do bạn vừa tạo:

~~~bash
sudo snap refresh --unhold TEN_SNAP
~~~

Đọc lại trạng thái. Không dùng lệnh không tên để dọn, vì mục tiêu chỉ là thay đổi theo snap này. Nếu phát hiện một người/công cụ khác đã thay chính sách trong lúc thực hành, dừng hoàn nguyên tự động và đối chiếu trạng thái hiện tại trước.

Bỏ hold có thể khiến cập nhật đủ điều kiện vào một cơ hội sau đó; không coi đó là thao tác chỉ thay nhãn. Không cần chờ hai giờ để hoàn thành phần học.

## 14. Mẫu hồ sơ chính sách refresh

~~~text
Máy / môi trường:
Ngày giờ / offset / múi giờ:
Phiên bản snap và snapd:
Ai/quy trình nào sở hữu cấu hình:

Nhu cầu:
- Công việc cần bảo vệ:
- Giờ máy thường bật:
- Cửa sổ bắt đầu phù hợp:
- Khoảng dành cho hoàn tất và kiểm tra:
- Mạng metered nếu có:

Trước thay đổi:
- refresh.timer tường minh hoặc chưa đặt:
- Lịch hiệu lực last/next:
- Hold toàn máy:
- Hold theo snap:
- refresh.metered:
- Change đang chạy:

Thay đổi dự kiến:
- Lệnh chính xác:
- Toàn máy hay theo snap:
- Thời hạn/mốc hết:
- Điều kiện kết thúc hold:
- Lệnh/trạng thái khôi phục:

Sau thay đổi:
- Mã thoát/thông báo:
- Giá trị đọc lại:
- Lịch/hold được báo:
- Change và task liên quan:
- Revision ứng dụng nếu có thay đổi:
- Kiểm thử chức năng nếu đã cập nhật:

Kết thúc:
- Chính sách cuối:
- Đã khôi phục về trước hay được duy trì có chủ đích:
- Điều chưa kiểm chứng:
- Lần rà soát tiếp theo / người chịu trách nhiệm:
~~~

Ghi “chưa có giao dịch để quan sát” nếu chỉ kiểm tra cấu hình. Không bịa một revision mới hoặc một mốc auto-refresh để hồ sơ trông đầy đủ.

Một chính sách được giữ có chủ đích cần người theo dõi bản vá và hạn rà soát. Lịch phù hợp công việc giúp giảm xung đột thời gian, nhưng không thay quản lý lỗi ứng dụng hoặc nội dung cập nhật.

## 15. Bài tập tự kiểm tra

Các tình huống độc lập. Các giờ đều theo cùng múi giờ của đề, máy được giả định đang bật và các điều kiện khác không cản lịch, trừ khi có nêu khác. Không chạy lệnh thay đổi trên máy thật để giải.

### Bài 1 — Đọc ký hiệu chia khoảng

Timer là:

~~~text
00:00~24:00/4
~~~

a. Một ngày được chia thành mấy phần và mỗi phần dài bao lâu?

b. Có đúng là refresh chắc chắn bắt đầu lúc 00:00, 06:00, 12:00 và 18:00 không?

c. Có đúng là “cứ bốn giờ một lần” không?

### Bài 2 — Dấu phẩy và hai dấu phẩy

So sánh:

~~~text
A: mon,02:00,,fri,18:00
B: mon,fri,02:00,18:00
~~~

a. A có những tổ hợp ngày/giờ nào?

b. B có những tổ hợp nào?

c. Nếu chỉ cần thứ Hai 02:00 và thứ Sáu 18:00, chọn chuỗi nào?

### Bài 3 — Ngẫu nhiên không phải liên tục

Timer:

~~~text
mon-fri,02:00~04:00
~~~

a. Nó có yêu cầu refresh liên tục trong suốt hai giờ không?

b. Có thể hứa mỗi máy trong nhóm đều bắt đầu cùng phút không?

c. Vì sao một cửa sổ ngẫu nhiên có ích khi nhiều máy chia sẻ đường truyền?

### Bài 4 — Kết thúc vượt cửa sổ

Giao dịch bắt đầu 03:55 trong cửa sổ 02:00–04:00 và hoàn tất 04:12.

a. Chỉ từ thời điểm hoàn tất, có đủ để nói timer sai không?

b. Cửa sổ timer nói về khía cạnh nào của sự kiện?

c. Nếu công việc yêu cầu không có cập nhật đang chạy sau 04:00, cần bổ sung điều gì vào kế hoạch?

### Bài 5 — Hold theo snap

Máy chỉ có hold thử cho `demo-editor` được đặt bằng:

~~~bash
sudo snap refresh --hold=2h demo-editor
~~~

Không có hold/chính sách nào khác. Nêu tác dụng của hold này đối với:

a. Auto-refresh `demo-editor`.

b. Refresh chung bằng `sudo snap refresh`.

c. Refresh nhắm đích bằng `sudo snap refresh demo-editor`.

d. Có nên dùng c để kiểm tra rằng hold ngăn cập nhật không?

### Bài 6 — Hold toàn máy

Hold được đặt bằng:

~~~bash
sudo snap refresh --hold=2h
~~~

Không có hold theo snap khác.

a. Nó giữ loại refresh nào?

b. Refresh chung thủ công có bị hold này chặn không?

c. Refresh nhắm đích có bị hold này chặn không?

d. Bỏ hold này có đồng nghĩa mọi ứng dụng đã cập nhật ngay không?

### Bài 7 — Thiếu thời hạn

Một người định giữ snap trong buổi họp nhưng chỉ chạy:

~~~bash
sudo snap refresh --hold demo-editor
~~~

a. Vì sao không nên mô tả đây là hold “tới hết buổi họp”?

b. Cần dùng/ghi gì để phản ánh nhu cầu hữu hạn?

c. Có nên tự unhold một hold đã có từ trước khi chưa rõ ai đặt không?

### Bài 8 — Trạng thái cấu hình trước bài

Máy A chưa đặt khóa `refresh.timer`. Máy B đặt tường minh:

~~~text
mon-fri,01:00~03:00
~~~

Hai máy đều được đặt thử `02:00~04:00`.

a. Khôi phục máy A bằng thao tác gì?

b. Khôi phục máy B bằng thao tác gì?

c. Có nên đặt cùng chuỗi mặc định cho cả hai không?

d. Khôi phục timer có tự đưa revision mới trở lại bản cũ không?

### Bài 9 — Máy không bật trong cửa sổ

Laptop thường tắt lúc 22:00 và mở lúc 08:00. Người dùng đặt lịch duy nhất 02:00 rồi báo “đã bảo đảm cập nhật mỗi đêm”.

a. Kết luận có đủ căn cứ không?

b. Cần xem dữ liệu nào của nhu cầu sử dụng?

c. Có thể chỉ dựa vào `timer` để xác nhận đã cài revision mới không?

### Bài 10 — Metered và mạng không được nhận diện

Máy đang có đường truyền tính phí nhưng hệ thống không nhận diện kết nối là metered. Người quản trị đặt `refresh.metered=hold`.

a. Có đủ cơ sở bảo đảm sẽ không có auto-refresh do metered không?

b. Có nên coi tùy chọn này là tường lửa ngăn mọi tải mạng không?

c. Cần kiểm tra gì trước khi dùng nó cho chính sách dữ liệu di động?

### Bài 11 — Ứng dụng đang chạy

Một targeted refresh bị từ chối với thông báo ứng dụng đang mở. Timer được đặt hợp lệ và không có hold.

a. Điều này có tự chứng minh timer sai không?

b. Cần xử lý công việc người dùng trước khi làm gì?

c. Có nên kill mọi tiến trình gần giống tên để chạy cho xong không?

### Bài 12 — Kiểm chứng bằng change

Sau set timer, `snap get` trả đúng chuỗi. Chưa có change auto-refresh mới.

a. Điều gì đã được kiểm chứng?

b. Điều gì chưa được kiểm chứng?

c. Có cần gửi refresh thật chỉ để “lịch có bằng chứng” không?

### Bài 13 — Tài liệu cũ và phiên bản mới

Một hướng dẫn cũ nói mọi hold tối đa 90 ngày. Máy dùng giao diện mới có `--hold` hỗ trợ `forever`.

a. Có nên áp câu “mọi hold” mà không phân biệt cơ chế/phiên bản không?

b. Khi lập hồ sơ, cần ghi gì?

c. Bài thực hành có cần thử hoãn nhiều tháng để xác định không?

### Bài 14 — Chọn phạm vi theo nhu cầu

Chọn hướng phù hợp, nêu lý do và điều cần kiểm tra:

a. Chỉ một ứng dụng cần giữ hai giờ, các snap khác vẫn nên theo lịch.

b. Toàn bộ máy thử cần hoãn auto-refresh trong một phiên bảo trì ngắn.

c. Muốn thay một cửa sổ auto-refresh lặp hàng ngày.

d. Muốn chọn nhánh 2.x thay cho 3.x, không đổi thời gian.

e. Muốn giữ nhiều revision cũ hơn, không đổi thời gian.

## 16. Hướng dẫn đáp án

### Bài 1

a. Bốn phần, mỗi phần sáu giờ.

b. Không. Dấu `~` phân bố thời điểm trong từng phần, không bắt buộc đúng các mốc đầu phần.

c. Không. `/4` là số phần/sự kiện của khoảng 24 giờ trong chuỗi này; bốn phần không đồng nghĩa chu kỳ bốn giờ.

### Bài 2

a. Thứ Hai 02:00 và thứ Sáu 18:00.

b. Thứ Hai có cả 02:00, 18:00; thứ Sáu cũng có cả hai mốc đó.

c. A. Hai dấu phẩy tách hai tập lịch độc lập, thay vì phối các ngày và giờ trong cùng tập.

### Bài 3

a. Không. Nó cho cơ hội/sự kiện trong cửa sổ, không yêu cầu vòng lặp tải liên tục.

b. Không. Thời điểm được phân bố trong cửa sổ.

c. Phân bố có thể giảm việc nhiều máy cùng bắt đầu một thời điểm. Nó không bảo đảm không có hai máy trùng nhau hoặc bảo đảm băng thông luôn đủ.

### Bài 4

a. Chưa đủ.

b. Quy tắc nói về cơ hội bắt đầu, không phải hạn cưỡng bức hoàn tất.

c. Cần ước tính đủ thời gian, đặt điểm bắt đầu phù hợp hơn, giám sát giao dịch và xác nhận trước khi bắt đầu công việc quan trọng. Không chỉ viết thêm một giờ kết thúc rồi coi mọi tác vụ bị cắt tại đó.

### Bài 5

a. Hold giữ snap đó trước auto-refresh theo phạm vi nêu.

b. Hold giữ snap đó khi refresh chung; các snap khác vẫn có thể đổi.

c. Hold theo snap này không chặn yêu cầu nhắm đích. Các điều kiện khác vẫn có thể gây lỗi.

d. Không. Đó có thể là thao tác cập nhật thật, dùng đúng kiểu yêu cầu có thể vượt hold này.

### Bài 6

a. Auto-refresh toàn máy.

b. Không do chính hold toàn máy này.

c. Không do chính hold toàn máy này.

d. Không. Bỏ hold chỉ bỏ một điều kiện ngăn; cần xem lịch, kết nối, revision và change thực tế.

### Bài 7

a. Vì không có thời hạn tường minh; giao diện có thể mặc định `forever`.

b. Dùng thời hạn phù hợp, ghi mốc hết hạn mà công cụ trả, lý do và người rà soát. Không chỉ ghi “đã hold”.

c. Không. Cần biết chính sách trước và lý do. Hoàn nguyên bài không được xóa một hold thuộc công việc khác.

### Bài 8

a. Bỏ khóa vừa thêm bằng `sudo snap unset system refresh.timer` nếu trạng thái trước đúng là chưa đặt.

b. Đặt lại đúng chuỗi `mon-fri,01:00~03:00` đã ghi.

c. Không. Hai trạng thái trước khác nhau.

d. Không. Khôi phục chính sách lịch khác với hoàn tác phần mềm/dữ liệu đã được cập nhật.

### Bài 9

a. Chưa đủ. Lịch không bảo đảm máy đang bật tại mốc đó.

b. Giờ máy hoạt động, khoảng tác vụ quan trọng, kết nối và khả năng kiểm tra sau refresh. Cần cửa sổ thực tế đáp ứng các điều kiện đó.

c. Không. Xem revision và change/tasks; timer chỉ là một lớp cấu hình.

### Bài 10

a. Chưa đủ. Chính sách phụ thuộc nhận diện kết nối; một đường truyền tốn phí theo thực tế không tự có nhãn metered trong hệ thống.

b. Không. Nó không kiểm soát mọi truy cập của mọi ứng dụng hoặc mọi yêu cầu quản trị.

c. Cơ chế quản lý mạng, trạng thái nhận diện metered, phiên bản và chính sách đang áp dụng. Không dùng nó như một hold vô thời hạn.

### Bài 11

a. Không. Đây là trạng thái runtime của ứng dụng, khác cú pháp/lịch auto-refresh.

b. Lưu công việc và đóng ứng dụng theo kế hoạch phù hợp, rồi đánh giá yêu cầu refresh cần thực hiện.

c. Không. Cần xác định đúng đối tượng và tác động; không kết thúc tiến trình tùy tiện.

### Bài 12

a. Cấu hình đã được máy chấp nhận/đọc lại theo phạm vi quan sát.

b. Chưa kiểm chứng một auto-refresh thực tế theo lịch thử hoặc chức năng ứng dụng sau một lần cập nhật.

c. Không. Refresh thủ công không phải bằng chứng một sự kiện tự động đã chạy theo timer. Ghi đúng mức kiểm chứng là đủ.

### Bài 13

a. Không. Tài liệu cũ và cơ chế mới cần được phân biệt; không biến giới hạn được nêu cho một bối cảnh thành quy tắc chung.

b. Phiên bản snapd, đúng giao diện/cơ chế, thời hạn/mốc đã đặt và trạng thái đọc lại. Khi có khác biệt, nêu nguồn và giới hạn áp dụng.

c. Không. Không cần giữ máy nhiều tháng hoặc thay chính sách dài hạn cho bài học; dùng tài liệu/phần mềm đúng phiên bản và phép kiểm tra ngắn được phép.

### Bài 14

| Nhu cầu | Hướng phù hợp |
|---|---|
| a | Hold có thời hạn theo snap; phối hợp để không gửi targeted refresh ngoài kế hoạch |
| b | Hold auto-refresh toàn máy có thời hạn; hiểu refresh thủ công vẫn có thể chạy |
| c | `refresh.timer`; xét giờ máy bật, múi giờ và thời gian hoàn tất |
| d | Kênh Tracking/track; đánh giá nội dung và dữ liệu khi đổi nhánh |
| e | Chính sách giữ revision; đây là lưu trữ, không phải lịch |

Không có hướng nào tự thay thế kiểm thử ứng dụng hoặc hồ sơ quay lui dữ liệu.

## 17. Tự đánh giá kết quả

Bạn hoàn thành bài khi có thể giải thích bằng dữ liệu của máy:

- Timer, hold và trạng thái mạng là những điều kiện khác nhau.
- Cú pháp lịch phản ánh đúng ngày, giờ, số phần và ngẫu nhiên mong muốn.
- Phạm vi một lệnh có tên khác với lệnh không tên.
- Yêu cầu thủ công nào có thể vượt loại hold đang dùng.
- Cấu hình đã đọc lại khác với giao dịch thực tế đã hoàn tất.
- Chính sách thử đã được khôi phục đúng, hoặc được giữ có chủ đích với người chịu trách nhiệm.

Kiểm soát refresh theo nhu cầu nghĩa là chọn thời điểm và phạm vi có căn cứ, đồng thời giữ được đường nhận cập nhật và cơ chế kiểm chứng. Một cấu hình ngắn gọn, thời hạn rõ và hồ sơ đọc lại thường hữu ích hơn nhiều thay đổi chồng lên nhau mà không biết lớp nào đang tác động.

