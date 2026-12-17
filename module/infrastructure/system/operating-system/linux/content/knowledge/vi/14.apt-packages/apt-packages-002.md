# Cập nhật chỉ mục và phân biệt update, upgrade, full-upgrade

Một máy Ubuntu có thể biết rằng có phiên bản gói mới nhưng vẫn đang chạy phiên bản đã cài từ trước. Muốn đọc đúng tình huống này, cần tách hai việc: làm mới thông tin về gói và thực hiện giao dịch cài đặt. Bài học này hướng dẫn cách kiểm tra từng việc, so sánh chế độ nâng cấp và đọc một kế hoạch trước khi chấp nhận thay đổi.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Giải thích vì sao `apt update` không đồng nghĩa với nâng cấp phần mềm.
- Phân biệt `apt upgrade`, `apt full-upgrade` và các lệnh `apt-get` thường gặp.
- Đối chiếu phiên bản đã cài, phiên bản ứng viên và kết quả mô phỏng.
- Nhận diện các trường hợp chỉ mục chưa được làm mới đầy đủ hoặc gói bị giữ lại.
- Lập báo cáo đủ căn cứ để quyết định có thực hiện một giao dịch nâng cấp hay chưa.

Môi trường thực hành là Ubuntu trên máy thử nghiệm hoặc máy ảo. Cần biết mở terminal, dùng `sudo` và hiểu khái niệm gói phụ thuộc: gói A cần gói B với điều kiện phiên bản nhất định để hoạt động.

Bài thực hành chính chỉ đọc trạng thái, cập nhật chỉ mục khi được phép và mô phỏng nâng cấp. Không cần nâng cấp gói thật để hoàn thành bài. Các tên `demo-app`, `demo-helper` và `old-plugin` bên dưới là tên giả phục vụ suy luận; không tìm hoặc cài chúng từ Internet.

Các lệnh minh họa dùng Bash trên Ubuntu. Nội dung đầu ra có thể khác theo ngôn ngữ, bản Ubuntu, phiên bản APT, nguồn gói và cấu hình máy. Khi tra cứu hành vi trên máy của mình, ưu tiên `man apt`, `man apt-get` và các tùy chọn thực tế của phiên bản đang dùng.

## 1. Bốn loại thông tin thường bị gọi chung là “gói”

Hãy hình dung một cửa hàng có danh mục hàng, kho hàng và sổ giao hàng. Có danh mục mới chưa có nghĩa hàng đã được giao. APT cũng có các lớp trạng thái khác nhau.

| Lớp | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Nguồn gói và chính sách | Máy được phép tìm gói ở đâu, chọn phiên bản theo quy tắc nào? | Các kho Ubuntu, thành phần, kiến trúc, ưu tiên phiên bản |
| Chỉ mục gói tại máy | Theo dữ liệu đã tải, kho có những gói và phiên bản nào? | Metadata APT, thường được lưu dưới `/var/lib/apt/lists/` |
| Gói đã cài | Cơ sở dữ liệu dpkg ghi nhận phiên bản và trạng thái nào? | `apt` phiên bản X, trạng thái `installed` |
| Tệp gói tải xuống | Tệp `.deb` nào đã được tải hoặc còn trong cache? | Tệp trong cache tải xuống, nếu được giữ lại |

Trong bài này, “chỉ mục” là dữ liệu mô tả gói từ nguồn đã cấu hình; “gói đã cài” là trạng thái do dpkg quản lý. Đừng dùng việc nhìn thấy một tệp `.deb` để kết luận phần mềm đã được cấu hình thành công.

Ví dụ giả định:

| Thời điểm | Phiên bản được biết trong chỉ mục | Phiên bản đã cài |
|---|---|---|
| Trước khi làm mới chỉ mục | 1.0 | 1.0 |
| Sau khi làm mới và thấy bản mới | 1.1 | 1.0 |
| Sau một giao dịch nâng cấp thành công | 1.1 | 1.1 |

Dòng giữa hoàn toàn bình thường. Máy đã biết về bản 1.1 nhưng chưa cài bản đó. Cũng có trường hợp sau `update` hai cột vẫn bằng nhau vì không có metadata mới, hoặc chính sách hiện tại vẫn chọn phiên bản cũ.

Không cần tự sửa hay xóa các thư mục dữ liệu để chứng minh mô hình này. Dùng lệnh truy vấn và đối chiếu trước/sau sẽ rõ hơn, đồng thời giữ nguyên bằng chứng để chẩn đoán.

## 2. Ba lệnh chính có ba nhiệm vụ

~~~bash
sudo apt update
sudo apt upgrade
sudo apt full-upgrade
~~~

Đây là ba lệnh riêng để đọc và phân biệt, không phải một chuỗi phải chạy hết.

| Lệnh | Việc chính | Thêm gói phụ thuộc mới? | Gỡ gói đã cài để giải quyết nâng cấp? |
|---|---|---|---|
| `apt update` | Làm mới thông tin từ các nguồn đã cấu hình | Không phải giao dịch cài gói | Không phải giao dịch gỡ gói |
| `apt upgrade` | Nâng các gói trong giới hạn của chế độ này | Có thể | Không |
| `apt full-upgrade` | Giải quyết cả các chuyển đổi phụ thuộc phức tạp hơn | Có thể | Có thể |

Bảng mô tả hành vi mặc định được tài liệu `apt` nêu. Điểm quan trọng là `apt upgrade` có thể thêm gói mới để đáp ứng phụ thuộc; “upgrade chỉ đụng các gói đã có” là cách nhớ thiếu chính xác. `full-upgrade` mở thêm khả năng gỡ gói khi cần, không có nghĩa giao dịch nào cũng sẽ gỡ gói. [Tham khảo apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

### 2.1. update: làm mới dữ liệu để đưa ra quyết định

Khi chạy `update`, hãy hỏi: “APT đã lấy được thông tin từ các nguồn cần thiết chưa?”. Chưa nên hỏi: “Ứng dụng đã được nâng cấp chưa?”.

Một lần `update` có thể làm thay đổi danh sách gói có thể nâng cấp và phiên bản ứng viên, trong khi phiên bản đã cài không thay đổi. Ngược lại, không thấy danh sách mới không tự chứng minh máy đã dùng mọi phiên bản mới nhất trên Internet. Kết quả bị giới hạn bởi các nguồn, chính sách và metadata máy có.

Quy trình Ubuntu thông thường làm mới chỉ mục trước khi nâng gói. Điều này giảm nguy cơ tính kế hoạch từ thông tin cũ, nhưng vẫn cần đọc kết quả làm mới thay vì chỉ nhớ rằng lệnh đã được gọi. [Hướng dẫn quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

### 2.2. upgrade: nâng cấp trong giới hạn không gỡ gói

Giả sử `demo-app` bản 2 cần thêm `demo-helper`. Nếu các điều kiện khác cho phép, `apt upgrade` có thể đề xuất nâng `demo-app` và cài `demo-helper`.

Nếu bản 2 lại bắt buộc gỡ một gói đã cài để giải quyết xung đột, chế độ này không thực hiện chuyển đổi đó. Khi thấy gói chưa được nâng, cần tìm lý do cụ thể. Không có quy tắc rằng mọi gói có bản mới đều phải xuất hiện trong phần “sẽ nâng cấp”.

### 2.3. full-upgrade: đọc kỹ phần gỡ bỏ

Giả sử `demo-app` bản 2 xung đột với `old-plugin` đã cài. Một kế hoạch `full-upgrade` có thể đề xuất gỡ `old-plugin` để nâng ứng dụng.

Câu hỏi quản trị lúc này là: plugin đó có phục vụ công việc nào không, ứng dụng nào cần nó, và thay đổi có nằm trong phạm vi bảo trì không? Không thể trả lời chỉ bằng tổng số gói được nâng.

`full-upgrade` không phải tên gọi của “nâng cấp an toàn hơn”, “chỉ cài bản bảo mật” hay “bỏ qua mọi hạn chế”. Đó là một chế độ giải phụ thuộc có phạm vi thay đổi rộng hơn. Hãy đánh giá kế hoạch cụ thể.

### 2.4. Nâng gói khác với nâng bản Ubuntu

Một máy có thể nâng nhiều gói mà vẫn ở cùng bản Ubuntu. Các lệnh trên làm việc với nguồn và chính sách hiện có; chúng không tự chuyển toàn bộ quy trình sang một bản phát hành Ubuntu khác chỉ vì tên có chữ `full` hay `dist`.

Nâng bản phát hành cần quy trình riêng, bao gồm kiểm tra đường nâng cấp và điều kiện hệ thống. Không sửa tên mã bản Ubuntu trong nguồn gói để tạo tình huống cho bài thực hành này. [Quy trình nâng bản phát hành Ubuntu](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

## 3. Đừng đánh đồng apt và apt-get

Hai công cụ cùng thuộc hệ APT nhưng có thể dùng mặc định khác nhau. Tên tiểu lệnh giống nhau chưa đủ để suy ra hành vi hoàn toàn giống nhau.

Bảng sau trình bày hành vi `apt-get` truyền thống theo tài liệu được dẫn, với giả định không có tùy chọn hay cấu hình đổi hành vi:

| Lệnh | Điểm cần nhớ |
|---|---|
| `apt-get update` | Làm mới chỉ mục |
| `apt-get upgrade` | Không thêm gói chưa cài và không gỡ gói đã cài |
| `apt-get --with-new-pkgs upgrade` | Cho phép thêm gói để đáp ứng phụ thuộc, không gỡ gói |
| `apt-get dist-upgrade` | Xử lý chuyển đổi phụ thuộc; có thể gỡ gói |

Cặp `apt full-upgrade` và `apt-get dist-upgrade` gần nhau về mục đích. Không nên hứa rằng mọi phiên bản, cấu hình và bộ giải sẽ luôn tạo đầu ra giống từng dòng. Khi viết tài liệu vận hành, ghi rõ công cụ, phiên bản và tùy chọn. [Tham khảo apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

`apt` hướng tới thao tác tương tác. Với script, dùng công cụ chuyên biệt như `apt-get` và `apt-cache`, xác định rõ tùy chọn, mã thoát và cách đọc kết quả. Không xây dựng script bằng cách đếm dòng tiêu đề của `apt list` hoặc dựa vào màu sắc của terminal.

Ví dụ, hai câu “đã chạy upgrade” và “đã mô phỏng `apt-get upgrade` không có `--with-new-pkgs` trên APT phiên bản X” cung cấp mức chứng cứ rất khác nhau. Câu thứ hai cho phép người khác hiểu giới hạn của phép kiểm tra.

## 4. Installed, Candidate và kế hoạch thực hiện

Ba câu hỏi sau cần ba loại bằng chứng:

1. **Đã cài gì?** Đọc trạng thái dpkg.
2. **APT đang chọn phiên bản nào làm ứng viên?** Đọc chính sách phiên bản.
3. **Lệnh đã chọn sẽ làm gì với toàn bộ phụ thuộc?** Đọc kết quả mô phỏng.

### 4.1. Ghi nhận công cụ và phiên bản đã cài

~~~bash
apt --version
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
~~~

Lệnh đầu cho biết phiên bản công cụ đang được gọi. Lệnh sau truy vấn bản ghi của gói `apt` trong cơ sở dữ liệu dpkg. Đầu ra minh họa:

~~~text
apt    X.Y.Z    installed
~~~

`X.Y.Z` là chỗ giữ chỗ, không phải phiên bản bắt buộc phải có. Trường trạng thái giúp phân biệt gói đang `installed` với bản ghi còn tồn tại trong trạng thái khác. Không nên bỏ qua trạng thái rồi coi mọi kết quả truy vấn là phần mềm đã cài hoàn chỉnh.

Dấu nháy đơn giữ nguyên các trường `${...}` để `dpkg-query` xử lý; `\t` tạo dấu tab và `\n` tạo xuống dòng. Định dạng truy vấn này hữu ích khi cần bảng bằng chứng thay vì chỉ nhìn danh sách dài. [Tham khảo dpkg-query(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

### 4.2. Xem ứng viên và nơi cung cấp phiên bản

~~~bash
apt-cache policy apt
~~~

Ví dụ rút gọn, chỉ minh họa hai trường:

~~~text
Installed: 1.0
Candidate: 1.1
~~~

Diễn giải: bản ghi đang cài là 1.0; theo dữ liệu và chính sách hiện có, ứng viên là 1.1. Chưa có giao dịch nâng cấp nào được chứng minh bằng hai dòng này.

`apt-cache` có thể truy vấn metadata ngay cả khi đang ngoại tuyến. Vì vậy lệnh chạy được không chứng minh metadata vừa mới tải. Đọc thêm bảng phiên bản, nguồn và mức ưu tiên trong đầu ra đầy đủ; đừng chỉ chép hai dòng đầu rồi kết luận nguồn của bản mới. [Tham khảo apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Ứng viên không đơn giản là phiên bản có chuỗi số lớn nhất ở bất cứ kho nào. Ưu tiên phiên bản, nguồn và chính sách lựa chọn ảnh hưởng kết quả. Phụ thuộc, hold và chế độ lệnh tiếp tục ảnh hưởng việc có thực hiện nâng hay không. [Quy tắc ưu tiên phiên bản APT](https://manpages.debian.org/bookworm/apt/apt_preferences.5.en.html).

### 4.3. Xem danh sách có thể nâng

~~~bash
apt list --upgradable
~~~

Dùng danh sách này để chọn gói cần điều tra. Nếu có tên gói, tiếp tục xem `apt-cache policy` và mô phỏng. Nếu không có tên gói, ghi đúng giới hạn: không thấy gói có thể nâng theo dữ liệu/chính sách hiện tại.

Không suy ra rằng hệ thống chắc chắn không còn lỗi bảo mật, mọi phần mềm ngoài APT đã mới, hay mọi nguồn đều được làm mới thành công. Các ứng dụng cài bằng Snap, tệp nhị phân riêng hoặc công cụ ngôn ngữ có cơ chế quản lý khác.

## 5. Đọc kết quả update trước khi tin vào danh sách mới

Ví dụ rút gọn:

~~~text
Hit:1 ...
Get:2 ...
Reading package lists... Done
Building dependency tree... Done
Reading state information... Done
...
~~~

Các tiền tố như `Hit`, `Get`, `Ign` mô tả quá trình lấy hoặc xử lý metadata. Chúng không phải số gói đã nâng cấp. Một dòng `Ign` cũng chưa đủ để kết luận toàn bộ lần chạy thất bại; phải đọc các dòng tiếp theo và thông báo cuối.

Hãy xem toàn bộ đầu ra, đặc biệt là `Err`, `W:` và `E:` nếu xuất hiện. Một nguồn có lỗi trong khi các nguồn khác vẫn được làm mới tạo ra trạng thái khác với “mọi nguồn đều được làm mới”.

### 5.1. Thành công một phần vẫn có thể cho ra danh sách

Ví dụ thông báo giả định:

~~~text
W: Failed to fetch ...
W: Some index files failed to download. They have been ignored, or old ones used instead.
~~~

Tình huống này cho phép đặt giả thuyết rằng một phần dữ liệu đang dùng vẫn là bản cũ. Không nên viết “đã đồng bộ đầy đủ” rồi bỏ thông báo khỏi báo cáo.

Cách ghi chính xác hơn:

> Lần làm mới chỉ mục lúc ... có cảnh báo với nguồn .... Các kết quả truy vấn và mô phỏng sau đó có thể dùng dữ liệu cũ của nguồn này. Chưa xác nhận được chỉ mục đầy đủ.

Đầu ra “All packages are up to date”, nếu có, vẫn cần được đọc cùng cảnh báo trước đó và cấu hình máy. Nó không thay thế việc xác nhận tình trạng nguồn dữ liệu.

### 5.2. Ghi mã thoát ngay sau lệnh

~~~bash
sudo apt update
update_rc=$?
printf 'apt update exit=%s\n' "$update_rc"
~~~

`$?` phản ánh lệnh vừa kết thúc. Lưu nó ngay sau `apt update`; nếu chạy một lệnh khác rồi mới đọc, bạn sẽ lấy mã của lệnh khác. Tài liệu `apt` nêu mã 0 cho hoạt động bình thường và 100 cho lỗi, nhưng một báo cáo vẫn phải giữ các cảnh báo có trong đầu ra. [Mã thoát apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

Trong ví dụ này không đặt `tee` ở cuối pipeline. Nếu dùng pipeline, `$?` thông thường là mã của lệnh cuối pipeline; muốn đánh giá đúng cần hiểu `pipefail` hoặc `PIPESTATUS` của Bash. Không thêm kỹ thuật lưu log khi chưa hiểu nó có làm mất mã lỗi cần quan sát hay không.

Không xem “mã 0” như bằng chứng độc lập rằng mọi kho đều vừa cung cấp metadata mới. Với công cụ, phiên bản và loại lỗi khác nhau, cần đọc đồng thời mã thoát và thông báo của lần chạy.

### 5.3. Phân loại vấn đề, không sửa bằng cách bỏ kiểm tra

| Biểu hiện trong thông báo | Hướng kiểm tra phù hợp | Kết luận cần tránh |
|---|---|---|
| Không phân giải được tên máy chủ | DNS và kết nối tới tên kho được báo | “Gói đã cài bị hỏng” |
| Hết thời gian chờ hoặc kết nối bị từ chối | Mạng, proxy, tình trạng máy chủ kho | “Phải full-upgrade ngay” |
| Sai thời gian hoặc metadata hết hạn | Đồng hồ hệ thống và thời hạn metadata | “Tắt kiểm tra thời hạn là xong” |
| Không có Release file hoặc sai suite | Địa chỉ, bản phân phối và nguồn được cấu hình | “Đổi sang suite bất kỳ để tải được” |
| Lỗi xác thực/chữ ký | Nguồn gốc kho, khóa và cấu hình được nhà cung cấp hướng dẫn | “Cho phép mọi kho không xác thực” |

APT kiểm tra tính xác thực của metadata kho. Cơ chế này bảo vệ chuỗi phân phối gói; nó không bảo đảm phần mềm không có lỗi. Khi gặp lỗi chữ ký, giữ nguyên thông báo để xử lý đúng nguồn, thay vì tắt xác thực hay nhập khóa không rõ nguồn chỉ để làm hết lỗi. [Cơ chế apt-secure](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

Bài này không yêu cầu thay nguồn, thay khóa hoặc sửa cấu hình mạng. Nếu `update` gặp lỗi, kết quả học tập hợp lệ là mô tả đúng phạm vi dữ liệu chưa xác nhận và chỉ ra bước kiểm tra tiếp theo.

## 6. Mô phỏng trước khi quyết định

Mô phỏng cho biết kế hoạch mà APT tính từ trạng thái hiện có. Dùng `-s` để xem trước:

~~~bash
sudo apt -s upgrade
sudo apt -s full-upgrade
~~~

Hai lệnh này phục vụ so sánh kế hoạch, không cài/gỡ gói như giao dịch thật. Có thể kiểm tra thêm sự khác nhau giữa các chế độ `apt-get`:

~~~bash
sudo apt-get -s upgrade
sudo apt-get -s --with-new-pkgs upgrade
sudo apt-get -s dist-upgrade
~~~

Dùng cùng người dùng và quyền phù hợp khi so sánh để giảm khác biệt do cấu hình không đọc được. Nếu không có quyền quản trị, có thể thử mô phỏng không `sudo` nhưng phải giữ cảnh báo về quyền đọc cấu hình và ghi hạn chế đó.

Theo tài liệu `apt-get`, mô phỏng không khóa trạng thái; một trình quản lý gói khác vẫn có thể thay đổi hệ thống trong lúc đó. Vì vậy kế hoạch chỉ là ảnh chụp tại thời điểm tính toán, không giữ chỗ cho giao dịch sau. [Tùy chọn mô phỏng apt-get](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 6.1. Đọc tên gói trước khi đọc số lượng

Ví dụ giả định, không phải đầu ra cần tái tạo trên máy:

~~~text
The following NEW packages will be installed:
  demo-helper
The following packages will be upgraded:
  demo-app
1 upgraded, 1 newly installed, 0 to remove and 0 not upgraded.
~~~

Đọc thành câu: kế hoạch nâng một gói và thêm một gói; không có gói bị gỡ trong kế hoạch này. Chưa có gói nào được nâng chỉ vì đoạn mô phỏng xuất hiện.

Ví dụ khác:

~~~text
The following packages will be REMOVED:
  old-plugin
The following packages will be upgraded:
  demo-app
1 upgraded, 0 newly installed, 1 to remove and 0 not upgraded.
~~~

Một gói bị gỡ có thể quan trọng hơn nhiều gói được nâng. Nếu `old-plugin` phục vụ một chức năng cần dùng, bạn phải đánh giá ảnh hưởng trước khi thực hiện. Không lấy “chỉ một gói” làm lý do mặc định chấp nhận.

Các chữ `Inst`, `Conf` và `Remv` trong mô phỏng biểu diễn thao tác dự kiến: giải nén/cài phiên bản gói, cấu hình và gỡ. Đây là dấu hiệu để đối chiếu kế hoạch, không phải nhật ký xác nhận các thao tác đó đã xảy ra.

### 6.2. Phiếu đọc kế hoạch

Với mỗi lần mô phỏng, ghi lại:

| Mục cần đọc | Nội dung cần ghi |
|---|---|
| Lệnh và thời điểm | Chính xác `apt` hay `apt-get`, các tùy chọn và thời gian |
| Gói được nâng | Tên gói, phiên bản liên quan nếu được hiển thị |
| Gói được thêm | Phụ thuộc mới nào xuất hiện? |
| Gói bị gỡ | Tên nào bị gỡ và chức năng nào có thể bị ảnh hưởng? |
| Gói chưa được nâng | Thông báo, tên gói và nguyên nhân đã xác nhận hoặc chưa rõ |
| Dung lượng | Ước tính tải xuống và thay đổi đĩa, nếu có |
| Hạn chế | Chỉ mục cũ, cảnh báo quyền, trạng thái thay đổi đồng thời hoặc thiếu thông tin |

Dung lượng trong kế hoạch là thông tin để đánh giá, không phải bằng chứng máy chắc chắn có đủ mọi tài nguyên trong toàn bộ quá trình. Kế hoạch cũng chưa kiểm thử việc tải gói, chạy script cài đặt hay sức khỏe dịch vụ sau thay đổi.

### 6.3. Khi hai chế độ cho cùng kết quả

Hai lần mô phỏng có thể cùng đề xuất 0 gói bị gỡ và cùng danh sách nâng cấp. Đây là kết quả bình thường khi tập gói hiện tại không cần đến khả năng khác nhau giữa hai chế độ.

Không tạo xung đột nhân tạo, sửa kho hoặc cài thêm gói chỉ để buộc `full-upgrade` xuất hiện phần gỡ. Bài học cần bạn hiểu giới hạn của chế độ, không cần máy thật tái tạo mọi tình huống.

Một kế hoạch không gỡ gói hôm nay cũng không biến `full-upgrade` thành lệnh “không bao giờ gỡ”. Phạm vi được phép và hành động thực tế của một lần chạy là hai điều khác nhau.

## 7. Vì sao gói chưa được nâng?

Thông báo “kept back” hoặc “not upgraded” là điểm bắt đầu chẩn đoán. Không có một nguyên nhân duy nhất áp dụng cho mọi máy.

| Khả năng | Bằng chứng nên xem |
|---|---|
| Chế độ lệnh không cho phép thêm phụ thuộc mới | So sánh `apt-get upgrade` với chế độ cho phép gói mới, theo phiên bản/cấu hình |
| Chuyển đổi đòi hỏi gỡ gói | Phần khác nhau giữa mô phỏng `upgrade` và `full-upgrade` |
| Gói có hold rõ ràng | `apt-mark showhold` |
| Chính sách ưu tiên chọn phiên bản khác | `apt-cache policy TEN_GOI` và chính sách liên quan |
| Ubuntu đang triển khai theo đợt | Thông tin phasing khi được hiển thị và tài liệu Ubuntu |
| Phụ thuộc/xung đột khác | Thông báo bộ giải và quan hệ giữa các gói liên quan |

`TEN_GOI` là chỗ giữ chỗ. Thay bằng đúng tên gói nhìn thấy trong kết quả; không gõ nguyên chữ đó để mong tìm ra nguyên nhân chung.

### 7.1. Hold là một loại bằng chứng cụ thể

~~~bash
apt-mark showhold
~~~

Lệnh này liệt kê các gói có đánh dấu hold. Hold khác với đánh dấu tự động/thủ công dùng để quản lý phụ thuộc. Không có đầu ra nghĩa là không thấy hold trong kết quả của lệnh; không có nghĩa mọi nguyên nhân giữ lại khác đều biến mất. [Tham khảo apt-mark(8)](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

Nếu thấy một hold trên máy làm việc, ghi lại tên gói và tìm lý do vận hành đã đặt nó. Bài thực hành không yêu cầu gỡ hold. Việc giữ một phiên bản có thể liên quan tới tương thích ứng dụng, kiểm thử hoặc chính sách triển khai.

### 7.2. Phased updates trên Ubuntu

Ubuntu có thể phát hành một bản cập nhật theo nhiều đợt. Hai máy có cùng bản Ubuntu và cùng nguồn gói vẫn có thể chưa nhận cùng tập nâng cấp ở cùng thời điểm.

Nếu `apt policy TEN_GOI` hiển thị `(phased 40%)`, phần trăm này liên quan tới mức triển khai của phiên bản; không phải tiến độ tải xuống và không có nghĩa “40% người dùng đã gặp lỗi”. Phasing có thể giải thích một số gói bị giữ lại, nhưng không được dùng để giải thích mọi trường hợp mà không kiểm tra. [Giải thích phased updates của Ubuntu](https://ubuntu.com/server/docs/explanation/software/about-apt-upgrade-and-phased-updates/).

Một gói có phiên bản mới trong bảng chính sách vẫn có thể chưa được đưa vào kế hoạch cụ thể. Đọc kết quả mô phỏng để biết tác động của chế độ lệnh đang chọn. Không mặc định rằng `full-upgrade` bỏ qua hold hoặc mọi chính sách phasing.

Trong bài này, không ép cài riêng từng gói để vượt qua triển khai theo đợt, không đổi machine ID và không thêm cấu hình vô hiệu hóa phasing. Mục tiêu là giải thích sự khác nhau, không làm mọi máy có cùng danh sách bằng mọi cách.

### 7.3. Giữ kết luận ở đúng mức bằng chứng

Ba cách ghi dưới đây có mức độ chắc chắn khác nhau:

- “Gói chưa được nâng; chưa xác định nguyên nhân.”
- “Gói có trong `apt-mark showhold`; cần xác nhận lý do hold với người quản trị.”
- “Mô phỏng `full-upgrade` đề xuất gỡ X để nâng Y, trong khi `upgrade` giữ Y; đã tìm thấy một khác biệt về kế hoạch, chưa xác nhận ảnh hưởng nghiệp vụ của X.”

Một báo cáo tốt không cần đoán cho đủ câu trả lời. Nó cần cho biết điều đã quan sát, điều đã suy ra và điều còn phải kiểm tra.

## 8. Từ kế hoạch tới giao dịch thật

Trên máy được quản trị, nâng cấp thật phải phù hợp với phạm vi bảo trì của máy đó. Tối thiểu cần biết gói nào đổi, dịch vụ nào có thể chịu ảnh hưởng và cách kiểm tra sau thay đổi.

Một quy trình dễ kiểm chứng:

1. Ghi nhận máy, thời điểm, phiên bản APT và phiên bản gói đang xét.
2. Làm mới chỉ mục, đọc toàn bộ cảnh báo và ghi mã thoát.
3. Xem danh sách có thể nâng, ứng viên và hold liên quan.
4. Mô phỏng chế độ định dùng, đọc cả phần thêm và gỡ.
5. Đánh giá kế hoạch trong ngữ cảnh công việc của máy.
6. Chỉ thực hiện giao dịch thật khi phạm vi thay đổi phù hợp.
7. Đối chiếu trạng thái gói và chức năng cần dùng sau giao dịch.

`update` cũng ghi dữ liệu chỉ mục vào hệ thống và có thể chịu ảnh hưởng của hook được cấu hình cục bộ. Vì vậy không gọi nó là lệnh “chỉ đọc”; điều cần phân biệt là nó không tự thực hiện việc nâng phiên bản gói đã cài như `upgrade`.

### 8.1. Đừng bỏ qua lời nhắc xác nhận

Nếu đã có kế hoạch bảo trì phù hợp, lệnh nâng thật có thể là:

~~~bash
sudo apt upgrade
~~~

Hoặc, khi đã đánh giá rõ một kế hoạch cần chế độ đó:

~~~bash
sudo apt full-upgrade
~~~

Không phải chạy cả hai để hoàn thành một lần bảo trì. Trong bài học, không thêm `-y` để bỏ qua cơ hội đọc kế hoạch. Trước khi xác nhận, so sánh phần sẽ thực hiện với kết quả mô phỏng. Nếu khác đáng kể, dừng để đánh giá lại.

Nâng cấp có thể chạy script của gói, xử lý cấu hình và tác động dịch vụ. “Không gỡ gói” không đồng nghĩa với “không ảnh hưởng dịch vụ”. Cũng không có cam kết rằng mô phỏng thành công thì mọi script trong giao dịch thật sẽ thành công.

### 8.2. Cài xong khác với đang sử dụng phiên bản mới

Sau một giao dịch, kiểm tra lại gói đang xét:

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
apt-cache policy apt
~~~

Kết quả dpkg giúp trả lời phiên bản/trạng thái gói. Chức năng thực tế của máy cần phép kiểm tra phù hợp với ứng dụng, chẳng hạn mở ứng dụng hoặc kiểm tra yêu cầu tới dịch vụ đã chọn trong kế hoạch bảo trì.

Một tiến trình có thể vẫn đang dùng mã đã nạp trước khi gói được cập nhật. Tương tự, `uname -r` cho biết nhân đang chạy; chỉ nhìn thấy một gói nhân mới trong cơ sở dữ liệu không chứng minh máy đã khởi động vào nhân đó.

Không tự khởi động lại chỉ để làm đầu ra “đẹp”. Nếu có yêu cầu khởi động lại, đặt nó vào kế hoạch bảo trì và xác minh sau đó. Bài thực hành chính dưới đây không cần khởi động lại.

### 8.3. Nhật ký và thay đổi đồng thời

Khi cần điều tra một giao dịch đã thực hiện, các vị trí thường dùng gồm:

- `/var/log/apt/history.log`: lịch sử giao dịch APT được ghi.
- `/var/log/apt/term.log`: đầu ra terminal của giao dịch được lưu.
- `/var/log/dpkg.log`: các sự kiện xử lý gói do dpkg ghi.

Đọc chúng trong phạm vi tệp còn tồn tại và quyền truy cập cho phép. Log có thể đã xoay vòng hoặc cấu hình khác; không thấy sự kiện trong một tệp hiện tại không đủ để kết luận không có giao dịch nào.

Nếu phiên bản gói đổi giữa hai phép đo dù bạn chỉ chạy `update`, cần xem thời gian và hoạt động khác trên máy, chẳng hạn cập nhật tự động hoặc người quản trị khác. Không vội kết luận `update` đã nâng gói.

Khi gặp thông báo khóa của trình quản lý gói, không xóa tệp khóa hoặc kết thúc tiến trình tùy tiện. Xác định ai đang dùng trình quản lý gói và đợi hoạt động hợp lệ kết thúc. Nếu có lỗi giao dịch bị gián đoạn, lưu thông báo cụ thể và chẩn đoán trạng thái; đó là một bài toán khác với chọn `upgrade` hay `full-upgrade`.

## 9. Thực hành: làm mới chỉ mục và so sánh kế hoạch

### 9.1. Điều kiện và kết quả cần nộp

Dùng một máy Ubuntu thử nghiệm. Bạn cần quyền thực hiện `sudo apt update` và mô phỏng có `sudo` trong môi trường đó. Việc làm mới chỉ mục cần kết nối tới các nguồn được cấu hình.

Nếu không có quyền hoặc không có mạng, vẫn thực hiện được phần đọc trạng thái và có thể thử mô phỏng không `sudo`. Ghi rõ rằng không xác nhận được độ mới của chỉ mục và giữ cảnh báo quyền đọc cấu hình, nếu có. Không dùng cách bỏ xác thực hay thay kho để vượt qua giới hạn môi trường.

Kết quả cần nộp gồm bảng trước/sau, thông tin lần `update`, hai kế hoạch mô phỏng và một nhận xét về giới hạn kết luận. Không yêu cầu số gói nâng cấp phải lớn hơn 0.

Trong toàn bộ phần thực hành chính:

- Không sửa nguồn gói, ưu tiên phiên bản, hold hoặc cấu hình phasing.
- Không cài thêm gói để tạo ra phụ thuộc mới hay xung đột.
- Không chạy lệnh nâng thật, gỡ thật hoặc `autoremove`.
- Không tắt cơ chế cập nhật nền để ép kết quả ổn định; nếu có thay đổi đồng thời, ghi nhận và giải thích.

### 9.2. Bước 1 — Ghi ngữ cảnh và trạng thái ban đầu

Chạy từng lệnh trong Bash:

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
cat /etc/os-release
apt --version
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
apt-cache policy apt
apt-mark showhold
~~~

Ghi bản Ubuntu, phiên bản APT và thời điểm. Dùng gói `apt` làm đối tượng quan sát vì nó có sẵn trong môi trường đang dùng. Việc chọn gói này không có nghĩa bài học yêu cầu nâng chính APT.

Từ đầu ra, điền:

| Trường | Trước update |
|---|---|
| Thời điểm quan sát | ... |
| Phiên bản công cụ APT | ... |
| Phiên bản gói `apt` trong dpkg | ... |
| Trạng thái gói | ... |
| Candidate của `apt` | ... |
| Nguồn phiên bản ứng viên theo đầu ra đầy đủ | ... |
| Có hold liên quan không? | ... |
| Độ mới chỉ mục đã biết hay chưa? | ... |

Nếu không thấy ứng viên mới hơn, vẫn tiếp tục. Điều cần kiểm chứng là mỗi lệnh trả lời câu hỏi gì.

### 9.3. Bước 2 — Làm mới chỉ mục và lưu bằng chứng

~~~bash
sudo apt update
update_rc=$?
printf 'apt update exit=%s\n' "$update_rc"
~~~

Đọc hết đầu ra rồi ghi:

- Mã thoát được lấy ngay sau `apt update`.
- Có nguồn nào gặp cảnh báo hoặc lỗi không?
- Nếu có, nguồn nào và nội dung chính xác của thông báo là gì?
- Có đủ căn cứ nói mọi nguồn cần thiết đã được làm mới không, hay chỉ xác nhận được một phần?

Không chép riêng dòng cuối nếu phía trước có cảnh báo. Nếu nguồn không truy cập được, không tiếp tục một giao dịch thật; bài thực hành vẫn có thể tiếp tục bằng truy vấn/mô phỏng trên dữ liệu hiện có, với hạn chế được ghi rõ.

### 9.4. Bước 3 — Đối chiếu trạng thái sau update

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
apt-cache policy apt
apt list --upgradable
~~~

Thêm cột “Sau update” vào bảng của bước 1.

Trả lời bằng dữ liệu của máy:

1. Phiên bản đã cài của gói quan sát có đổi không?
2. Candidate có đổi không?
3. Danh sách có thể nâng có gói nào cần điều tra không?
4. Nếu các giá trị không đổi, có đủ bằng chứng nói lệnh không làm việc gì không?
5. Nếu có thay đổi ngoài dự kiến, có cần kiểm tra giao dịch nền hoặc thời điểm quan sát không?

Không mặc định Candidate phải đổi. `update` thành công mà không có metadata mới cũng là tình huống hợp lệ.

### 9.5. Bước 4 — Mô phỏng hai chế độ

~~~bash
sudo apt -s upgrade
sudo apt -s full-upgrade
~~~

Không chạy một giao dịch thay đổi gói giữa hai lần mô phỏng. Ghi thời điểm nếu máy có hoạt động cập nhật nền hoặc nếu hai lần chạy cách nhau lâu.

Điền bảng từ đầu ra thực tế:

| Mục | `apt -s upgrade` | `apt -s full-upgrade` |
|---|---|---|
| Gói được nâng | ... | ... |
| Gói được thêm | ... | ... |
| Gói bị gỡ | ... | ... |
| Gói chưa được nâng | ... | ... |
| Cảnh báo hoặc lỗi | ... | ... |
| Dữ liệu chưa xác nhận do bước update | ... | ... |

Nếu không có tên gói thuộc một nhóm, ghi “không được đề xuất trong lần mô phỏng này” thay vì biến kết quả đó thành quy tắc vĩnh viễn.

Nếu hai cột giống nhau, giải thích rằng trạng thái hiện tại không cần khả năng gỡ của `full-upgrade`. Nếu khác nhau, chỉ ra tên gói liên quan; không tự chấp nhận phần gỡ để kiểm tra xem máy có còn chạy hay không.

### 9.6. Bước 5 — Điều tra một gói, nếu có

Chọn đúng một gói từ danh sách có thể nâng hoặc phần chưa được nâng. Giả sử tên bạn chọn đã được gán vào biến Bash:

~~~bash
package_name='apt'
apt-cache policy "$package_name"
apt-mark showhold
~~~

Trong ví dụ biến mang giá trị `apt`. Nếu chọn gói khác, thay bằng tên gói thật đã quan sát. Không dùng một đoạn tên mơ hồ để suy luận về tất cả gói.

Ghi ứng viên, phiên bản đang cài, nguồn và thông tin hold/phasing nhìn thấy. Nếu chưa đủ dữ kiện, ghi “chưa xác định nguyên nhân”. Không yêu cầu mọi máy phải có một gói bị giữ lại để hoàn thành bước này; khi không có, dùng gói `apt` để thực hành cách truy vấn và ghi “không có trường hợp giữ lại để điều tra”.

### 9.7. Bước 6 — Viết nhận xét cuối bài thực hành

Mẫu báo cáo:

~~~text
Máy / môi trường:
Thời điểm UTC:
Bản Ubuntu:
Phiên bản APT:

Gói quan sát:
Installed trước:
Installed sau update:
Candidate trước:
Candidate sau update:

Lần update:
- Mã thoát:
- Cảnh báo/lỗi:
- Nguồn chưa xác nhận:
- Giới hạn về độ mới của dữ liệu:

Mô phỏng upgrade:
- Nâng / thêm / gỡ / chưa nâng:
Mô phỏng full-upgrade:
- Nâng / thêm / gỡ / chưa nâng:
Khác biệt cụ thể:
Hold hoặc phasing đã quan sát:
Điều chưa xác định:

Kết luận:
- Đã làm mới metadata ở mức nào?
- Có thực hiện giao dịch cài/gỡ thật không?
- Kế hoạch nào cần đánh giá thêm và vì sao?
~~~

Một kết luận đạt yêu cầu có thể là:

> Gói quan sát vẫn có cùng phiên bản đã cài trước và sau update. Chỉ mục được làm mới không có cảnh báo trong lần chạy đã ghi. Hai mô phỏng cùng đề xuất nâng A và không gỡ gói; đây là kết quả của trạng thái tại thời điểm kiểm tra. Chưa thực hiện nâng cấp thật.

Nếu có cảnh báo nguồn, phải thay phần kết luận về chỉ mục cho phù hợp. Không dùng mẫu ví dụ để ghi một kết quả trái với điều máy thực tế hiển thị.

## 10. Bài tập tự kiểm tra

Làm phần này trước khi đọc hướng dẫn đáp án. Các tình huống độc lập; không ghép tên gói và phiên bản giữa các câu. Những quan hệ phụ thuộc được nêu là giả định của đề bài, không phải mô tả gói Ubuntu có thật.

### Bài 1 — Chọn đúng loại trạng thái

Trước `update`, dữ liệu cho biết:

~~~text
Installed: 1.0
Candidate: 1.0
~~~

Sau `update` thành công, truy vấn cho biết:

~~~text
Installed: 1.0
Candidate: 1.1
~~~

a. Việc gì đã thay đổi và việc gì chưa được chứng minh là đã xảy ra?

b. Có cần chạy thêm một lệnh nâng cấp chỉ để làm cho hai trường bằng nhau trong bài thực hành không?

c. Muốn biết `apt upgrade` dự kiến xử lý các phụ thuộc như thế nào, cần xem gì?

### Bài 2 — Có phụ thuộc mới

Giả định `demo-app` bản 1 đã cài, bản 2 cần `demo-helper` chưa cài. Không có hold, phasing, pin, xung đột hoặc ràng buộc nào khác; mọi gói cần thiết đều có trong nguồn hợp lệ.

So sánh khả năng nâng `demo-app` trong các chế độ:

1. `apt upgrade`.
2. `apt-get upgrade` theo hành vi truyền thống, không bật cho phép gói mới.
3. `apt-get --with-new-pkgs upgrade`.

Giải thích vì sao câu “mọi lệnh upgrade đều không thêm gói” sai.

### Bài 3 — Kế hoạch có gỡ bỏ

Giả định bản mới của `demo-app` cần gỡ `old-plugin` đã cài. Không có phương án phụ thuộc nào khác. Mô phỏng `full-upgrade` hiển thị:

~~~text
1 upgraded, 0 newly installed, 1 to remove and 0 not upgraded.
~~~

a. `apt upgrade` có tự gỡ `old-plugin` để làm chuyển đổi này không?

b. Số “1 to remove” có đủ để chấp nhận giao dịch không?

c. Cần ghi ít nhất ba thông tin nào trước khi quyết định?

### Bài 4 — Một nguồn chưa làm mới được

`apt update` in ra cảnh báo một nguồn không tải được và chỉ mục cũ có thể được dùng. Sau đó `apt list --upgradable` không có tên gói.

Một người ghi: “Không còn bản cập nhật nào vì update đã chạy”. Hãy sửa thành một nhận xét phản ánh đúng bằng chứng, rồi nêu bước kiểm tra tiếp theo.

### Bài 5 — Kept back và phasing

Máy không có đầu ra từ `apt-mark showhold`. Một gói vẫn chưa được nâng. Thông tin chính sách của phiên bản liên quan có chú thích `(phased 40%)`.

a. Có thể nói gói không chịu bất kỳ hạn chế nào vì không có hold không?

b. `40%` có nghĩa gói đã tải được 40% không?

c. Có nên đổi sang `full-upgrade` với giả định chế độ này chắc chắn bỏ qua phasing không?

d. Cách hoàn thành bài thực hành phù hợp là gì nếu chưa có lý do vận hành phải can thiệp?

### Bài 6 — Mô phỏng và thời gian

Lúc 09:00, mô phỏng không đề xuất gỡ gói. Lúc 14:00, trước khi xác nhận giao dịch thật, kế hoạch có thêm một gói bị gỡ.

a. Có phải mô phỏng lúc 09:00 đã cam kết giữ nguyên kế hoạch tới 14:00 không?

b. Bạn cần làm gì tại lời nhắc xác nhận?

c. Kể hai loại thay đổi có thể khiến kế hoạch khác, không cần khẳng định chúng đã xảy ra.

### Bài 7 — Phát hiện cách nhớ sai

Đánh dấu đúng/sai và sửa câu sai:

1. `full-upgrade` luôn gỡ ít nhất một gói.
2. `full-upgrade` tự thực hiện quy trình nâng sang bản Ubuntu tiếp theo.
3. `full-upgrade` đồng nghĩa với `autoremove`.
4. Gói đã được cập nhật nghĩa là mọi tiến trình chắc chắn đang dùng mã mới.
5. Hai mô phỏng cho cùng kết quả là một kết quả học tập hợp lệ.
6. Mã thoát và cảnh báo cần được đọc cùng nhau khi đánh giá lần làm mới chỉ mục.

## 11. Hướng dẫn đáp án

### Bài 1

a. APT đã biết ứng viên 1.1 thay vì 1.0 theo dữ liệu sau lần làm mới. Phiên bản đã cài trong đầu ra vẫn là 1.0. Chưa có bằng chứng một giao dịch cài bản 1.1 đã diễn ra.

b. Không. Bài thực hành cần giải thích được sự khác nhau giữa dữ liệu và trạng thái cài đặt. Hai trường khác nhau không phải lỗi cần sửa để đạt bài.

c. Xem `sudo apt -s upgrade` và đọc kế hoạch đầy đủ. Hai dòng `Installed`/`Candidate` không thể thay thế thông tin giải phụ thuộc của toàn bộ giao dịch.

### Bài 2

1. `apt upgrade` có thể thêm `demo-helper` để nâng `demo-app` trong các giả định của đề.
2. `apt-get upgrade` truyền thống không thêm gói chưa cài; chuyển đổi cần phụ thuộc mới sẽ không được thực hiện bằng chế độ đó.
3. `apt-get --with-new-pkgs upgrade` cho phép phụ thuộc mới, nên có thể thực hiện chuyển đổi trong các giả định đã nêu.

Điểm khác biệt nằm ở công cụ, tùy chọn và hành vi cụ thể. Chỉ nhìn chữ `upgrade` rồi suy ra “không thêm gói” sẽ bỏ mất khả năng của `apt upgrade` và tùy chọn `--with-new-pkgs`.

Trên máy thật vẫn phải đọc mô phỏng thay vì dùng giả định đơn giản của bài tập để dự đoán mọi trường hợp.

### Bài 3

a. Không. `apt upgrade` không gỡ gói đã cài để hoàn thành chuyển đổi này.

b. Chưa đủ. Cần biết tên gói bị gỡ và tác động của nó. Số lượng nhỏ không bảo đảm tác động nhỏ.

c. Ví dụ ba thông tin cần có:

- Chính xác gói nào bị gỡ và phiên bản/chức năng liên quan.
- Ứng dụng hoặc quy trình đang cần plugin đó.
- Phạm vi bảo trì, phương án thay thế và phép kiểm tra sau thay đổi.

Có thể bổ sung lý do xung đột, nguồn của bản mới và sự khác nhau giữa hai mô phỏng. Kết luận hợp lý khi chưa rõ tác động là chưa thực hiện giao dịch.

### Bài 4

Nhận xét phù hợp:

> Không thấy gói có thể nâng theo dữ liệu APT hiện có. Lần update có cảnh báo với nguồn X, nên chưa xác nhận được dữ liệu mới của nguồn đó; có thể đang dùng chỉ mục cũ.

Bước tiếp theo là kiểm tra lỗi cụ thể của nguồn X theo thông báo, chẳng hạn kết nối, DNS, suite hoặc xác thực. Sau khi xử lý đúng nguyên nhân, làm mới lại và đọc kết quả. Không tắt kiểm tra chữ ký chỉ để có đầu ra không báo lỗi.

### Bài 5

a. Không. Kết quả `showhold` chỉ giúp kiểm tra hold rõ ràng, không loại trừ phasing, phụ thuộc hoặc chính sách khác.

b. Không. Đây là thông tin triển khai theo đợt của phiên bản, không phải tiến độ truyền dữ liệu.

c. Không đưa ra giả định đó. Khả năng gỡ gói của `full-upgrade` khác với chính sách triển khai theo đợt; đổi chế độ không phải bằng chứng sẽ giải quyết nguyên nhân.

d. Ghi nhận thông tin phasing, giữ kết quả mô phỏng và giải thích vì sao gói có thể chưa nằm trong kế hoạch. Không cần vượt phasing hay cài riêng gói để hoàn thành bài.

### Bài 6

a. Không. Mô phỏng mô tả trạng thái và cấu hình lúc tính, không giữ khóa hay giữ nguyên kho cho một giao dịch sau nhiều giờ.

b. Chưa xác nhận giao dịch; đọc tên gói mới bị đề xuất gỡ, kiểm tra lại dữ liệu và đánh giá kế hoạch hiện tại. Chỉ tiếp tục khi kế hoạch mới được hiểu và phù hợp phạm vi bảo trì.

c. Hai khả năng là metadata/phiên bản ứng viên đã thay đổi, hoặc trạng thái gói/cấu hình máy đã đổi do hoạt động khác. Đây là giả thuyết cần kiểm tra theo mốc thời gian, không phải kết luận có sẵn.

### Bài 7

| Câu | Đáp án | Cách hiểu đúng |
|---|---|---|
| 1 | Sai | `full-upgrade` có thể gỡ khi cần, không bắt buộc gỡ |
| 2 | Sai | Nâng gói từ nguồn hiện tại khác với quy trình nâng bản Ubuntu |
| 3 | Sai | `autoremove` xử lý các gói phụ thuộc tự động không còn cần; đó là hành động khác |
| 4 | Sai | Trạng thái gói và mã đang được tiến trình/nhân sử dụng cần được kiểm tra riêng |
| 5 | Đúng | Trạng thái hiện tại có thể không cần khả năng khác nhau giữa hai chế độ |
| 6 | Đúng | Cần giữ cả mã thoát và thông báo để mô tả mức thành công của lần làm mới |

Với `autoremove`, vẫn phải xem danh sách được đề xuất trước khi dùng trong công việc phù hợp. Bài thực hành này không yêu cầu dọn phụ thuộc; không thêm bước đó vào một kế hoạch chỉ vì vừa chạy nâng cấp. [Phân biệt các hành động APT](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

## 12. Tự đánh giá kết quả

Bạn hoàn thành bài khi có thể dùng bằng chứng của máy để trả lời rõ:

- Đã quan sát phiên bản cài đặt nào, bằng lệnh nào?
- Chỉ mục đã được làm mới thành công đến mức nào?
- Ứng viên và nguồn nào đang được nhìn thấy?
- Hai chế độ mô phỏng đề xuất thêm, nâng và gỡ những gì?
- Nếu có gói chưa được nâng, nguyên nhân nào đã xác nhận và điều gì còn chưa rõ?
- Có giao dịch thật nào đã thực hiện không, hay mới dừng ở mô phỏng?

Tiêu chí quan trọng là giải thích đúng điều mỗi lệnh chứng minh. Một bài thực hành không có gói cần nâng vẫn có thể đạt đầy đủ; một danh sách nâng rất dài nhưng không đọc cảnh báo và phần gỡ thì chưa đủ căn cứ để quyết định.

