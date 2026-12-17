# Dọn cache, autoremove và kiểm tra lịch sử thay đổi gói

Sau nhiều lần cài và nâng cấp, máy Ubuntu có thể giữ các tệp gói đã tải hoặc có các gói phụ thuộc không còn được APT xem là cần thiết. Đây là hai loại đối tượng khác nhau: xóa tệp tải xuống không giống gỡ phần mềm đang cài.

Trước khi dọn, cần đo đúng nơi đang chiếm dung lượng, xem kế hoạch thay đổi và giữ đủ bằng chứng để biết máy đã thay đổi những gì. Bài học này kết hợp ba kỹ năng đó: dọn cache, đánh giá `autoremove` và đọc lịch sử quản lý gói.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt cache archive `.deb`, metadata chỉ mục, gói đã cài và nhật ký.
- Chọn đúng giữa `clean`, `autoclean` và `autoremove`.
- Giải thích vai trò của đánh dấu `auto`/`manual` trong quyết định gỡ phụ thuộc.
- Đọc mô phỏng trước khi gỡ và nhận diện gói cần giữ theo mục đích sử dụng.
- Tìm một giao dịch trong lịch sử APT, đối chiếu với đầu ra terminal và sự kiện dpkg.
- Viết kết luận có giới hạn rõ ràng khi log đã xoay vòng, thiếu quyền hoặc thiếu dữ liệu.

Môi trường minh họa là Ubuntu với Bash. Phần thực hành chính chỉ đọc dung lượng, trạng thái và log, đồng thời mô phỏng `autoremove`. Không cần cài/gỡ gói hoặc xóa cache thật để hoàn thành.

Các tên `demo-app`, `demo-helper`, `demo-tools` và số phiên bản 1.0/2.0 trong tình huống là dữ kiện giả. Không tìm hoặc cài các gói đó. Đầu ra thực tế có thể khác theo bản Ubuntu, phiên bản APT, ngôn ngữ và cấu hình.

## 1. “Dọn APT” có thể đang nói tới những gì?

| Đối tượng | Vị trí thường gặp | Nó đại diện cho điều gì? |
|---|---|---|
| Tệp gói đã tải | `/var/cache/apt/archives/` | Archive `.deb` còn được giữ tại máy |
| Chỉ mục kho | `/var/lib/apt/lists/` | Metadata về các gói/phiên bản mà APT biết |
| Trạng thái gói | Cơ sở dữ liệu dpkg | Phiên bản và trạng thái gói được quản lý |
| Dấu auto/manual | Trạng thái mở rộng của APT | Lý do gói được giữ theo mô hình phụ thuộc |
| Lịch sử APT | `/var/log/apt/` theo cấu hình thông thường | Các giao dịch/đầu ra được lưu |
| Nhật ký dpkg | `/var/log/dpkg.log` theo mặc định | Sự kiện xử lý và trạng thái gói |

Một tệp `.deb` là archive để phân phối gói. Sau khi gói đã được giải nén/cấu hình, chương trình dùng các tệp đã cài tại vị trí tương ứng; nó không cần mở lại archive cache mỗi lần chạy.

Vì vậy, dọn cache có thể giảm tệp tải xuống nhưng không làm danh sách gói đang cài ngắn đi. Ngược lại, gỡ một gói có thể thay đổi ứng dụng/dịch vụ mà không nhất thiết xóa mọi archive đã tải trước đó.

Chỉ mục kho lại là một lớp riêng: nó giúp APT tìm và lựa chọn phiên bản. Không tự xóa metadata hoặc cơ sở dữ liệu trạng thái để thực hiện việc vốn chỉ cần dọn archive. [Các lớp cache trong hệ APT](https://www.debian.org/doc/manuals/debian-handbook/sect.apt-cache.en.html).

### 1.1. Chọn theo mục đích cụ thể

| Mục đích | Thao tác cần xem |
|---|---|
| Xóa archive gói còn trong cache | `apt-get clean` |
| Chỉ dọn archive mà APT xem không còn tải được theo dữ liệu hiện có | `apt-get autoclean` |
| Gỡ các gói phụ thuộc tự động không còn được cần theo mô hình APT | Mô phỏng rồi đánh giá `apt-get autoremove` |
| Biết một gói được cài/nâng/gỡ khi nào | Đọc lịch sử và đối chiếu trạng thái |
| Giải phóng `/boot` do gói nhân cũ | Đánh giá kế hoạch quản lý gói và chính sách giữ nhân, không chỉ dọn archive |
| Biết phần nào của ổ đang đầy | Đo filesystem và thư mục trước |

Không có yêu cầu phải chạy tất cả thao tác theo một thứ tự cố định sau mỗi lần nâng cấp. Mỗi thao tác cần một lý do và phạm vi được hiểu.

## 2. Đo trước khi dọn

~~~bash
df -h / /var /boot
du -sh /var/cache/apt/archives
ls -lh /var/cache/apt/archives/
~~~

`df` mô tả filesystem chứa các đường dẫn được hỏi; `du` ước tính dung lượng cây thư mục; `ls` cho cái nhìn về các mục ngay trong thư mục archive.

Nếu `/` và `/var` cùng một filesystem, `df` có thể lặp cùng filesystem ở các dòng. Nếu `/boot` là phân vùng riêng, giải phóng chỗ trong `/var/cache/apt/archives` không làm tăng chỗ trống của `/boot`.

Nếu `du` báo thiếu quyền với một thư mục con, giữ thông báo và chưa coi con số là phép đo đầy đủ. Có thể dùng quyền đọc phù hợp khi được phép, hoặc ghi hạn chế. Không đổi quyền của thư mục hệ thống để làm số đo dễ lấy hơn.

### 2.1. Không nhầm kích thước archive với phần mềm đã cài

Archive nén, các tệp sau cài và tệp dữ liệu sinh thêm có kích thước khác nhau. Một cache 100 MiB không nói rằng phần mềm trên máy chỉ chiếm 100 MiB.

Cũng không lấy tổng dung lượng “sẽ giải phóng” từ kế hoạch gỡ gói rồi cộng máy móc với một số `du` khác mà chưa hiểu phạm vi. Số trong giao dịch thường liên quan tới tập tệp gói, không phải phép kiểm kê mọi dữ liệu hoặc tệp đang mở trên filesystem.

Ví dụ độc lập:

| Tình huống | Kết luận phù hợp |
|---|---|
| Cache nhỏ, filesystem gần đầy | Dọn cache có thể không giải quyết phần lớn vấn đề |
| Cache lớn, filesystem chứa cache thiếu chỗ | Dọn archive có thể có ích nếu không cần giữ chúng |
| `/boot` đầy, cache nằm trên filesystem khác | Cần đánh giá gói nhân và chính sách giữ nhân |
| `du` không đọc được một phần cây | Chưa có số đo toàn bộ, cần ghi hạn chế |

### 2.2. Cache có thể đã gần rỗng

Các giao diện, cấu hình và tác vụ nền có thể áp dụng chính sách giữ archive khác nhau. Không mặc định mọi lần `apt install` đều để lại cùng một tập `.deb`.

Nếu thư mục chỉ có tệp khóa, thư mục `partial` hoặc rất ít dữ liệu, đó có thể là trạng thái bình thường. Không cần tải thêm gói chỉ để bài thực hành có dung lượng dọn.

Cache cũng không phải bản sao lưu đáng tin cậy cho việc quay lui. Archive cũ, nếu còn, có thể hữu ích trong một quy trình cụ thể; nó không lưu đầy đủ cấu hình, dữ liệu, trạng thái phụ thuộc và mọi thay đổi do script đã thực hiện.

## 3. clean: dọn archive đã tải

~~~bash
sudo apt-get clean
~~~

Lệnh này dọn vùng cache archive của APT. Với đường dẫn mặc định, tài liệu mô tả việc bỏ nội dung tải xuống trong `/var/cache/apt/archives/` và `partial/`, giữ tệp khóa. Nó không phải giao dịch gỡ các gói đang cài. [Tham khảo clean trong apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

Điều bạn có thể kỳ vọng, trong điều kiện không có hoạt động khác xen vào:

- Tệp tải xuống trong phạm vi cache giảm hoặc không đổi nếu vốn đã ít.
- Phiên bản/trạng thái các gói đã cài không đổi chỉ vì dọn archive.
- Nếu sau này cần archive tương ứng, có thể phải tải lại từ nguồn còn cung cấp nó.

`clean` thường không có danh sách xác nhận kiểu gỡ gói. Vì vậy việc không thêm `-y` không biến nó thành một phép xem trước. Quyết định dọn phải có trước khi gọi lệnh thật.

### 3.1. Khi nào cần cân nhắc giữ archive?

Nếu máy có yêu cầu ngoại tuyến hoặc cần một bộ cài có kiểm soát, phải đánh giá trước khi xóa archive đang giữ. Không giả định luôn tải lại được cùng phiên bản sau này: nguồn có thể thay đổi hoặc bản cũ không còn được công bố.

Đây không phải lý do tích trữ cache vô hạn. Cần có chính sách lưu gói riêng khi công việc yêu cầu, thay vì coi một thư mục cache được nhiều công cụ dọn như kho lưu trữ lâu dài.

### 3.2. Đo sau và đối chiếu đúng mục tiêu

Sau một lần dọn thật đã được phép:

~~~bash
du -sh /var/cache/apt/archives
df -h /var/cache/apt/archives
~~~

Giá trị được làm tròn và hoạt động đồng thời có thể khiến mức tăng chỗ trống không khớp tuyệt đối con số bạn tính. Nếu cache trước đã nhỏ, kết quả không đổi nhiều là bình thường.

Không dùng việc “ổ vẫn gần đầy” để kết luận `clean` đã gỡ thiếu gói. Nó dọn một lớp dữ liệu cụ thể; cần quay lại xác định nơi đang chiếm dung lượng.

## 4. autoclean: dọn chọn lọc archive theo khả năng tải

~~~bash
sudo apt-get autoclean
~~~

`autoclean` dọn các archive mà APT xem không còn tải được, thay vì xóa toàn bộ cache như `clean`. Việc xác định dựa trên dữ liệu và cấu hình APT hiện có, nên không thể tách khỏi tình trạng chỉ mục và nguồn đang dùng.

Không đồng nhất “cũ” với “không còn tải được”. Một phiên bản cũ vẫn có thể được nguồn cung cấp; một archive khác có thể mất nguồn dù ngày tải chưa lâu.

`autoclean` vẫn là dọn archive, không gỡ gói đang cài. Cấu hình có thể ảnh hưởng lựa chọn giữ archive; khi kết quả khác kỳ vọng, đọc tài liệu và cấu hình trên máy, không chuyển ngay sang xóa thủ công toàn bộ thư mục.

### 4.1. clean hay autoclean?

| Câu hỏi | clean | autoclean |
|---|---|---|
| Có nhằm gỡ chương trình đang cài không? | Không | Không |
| Có nhằm xóa mọi archive cache trong phạm vi của nó không? | Có | Không, chọn lọc |
| Có thể không giải phóng đáng kể dung lượng không? | Có, nếu cache nhỏ | Có, nếu ít archive đủ điều kiện |
| Có thay thế autoremove không? | Không | Không |
| Có thay thế quản lý log không? | Không | Không |

Nếu dự định dùng `autoclean` vì một thay đổi nguồn vừa diễn ra, trước hết phải hiểu chỉ mục hiện tại. Đừng cố tình phá nguồn hay xóa chỉ mục để làm nhiều archive bị coi là không còn cần.

Trong bài thực hành, bạn chỉ cần giải thích khác biệt và đo trạng thái; không cần chạy cả hai lệnh thật để so số.

## 5. autoremove: đây là giao dịch gỡ gói

`autoremove` dùng mô hình phụ thuộc và đánh dấu tự động/thủ công để tìm các gói không còn cần theo mô hình đó. Nếu thực hiện thật, nó có thể gỡ phần mềm, chạy script của gói và ảnh hưởng chức năng máy.

Bắt đầu bằng mô phỏng:

~~~bash
sudo apt-get -s autoremove
~~~

Chưa dùng lệnh không có `-s` trong bài thực hành chính. Đọc cả danh sách tên gói, không chỉ số lượng hay dung lượng.

Ví dụ giả định:

~~~text
The following packages will be REMOVED:
  demo-helper demo-runtime
0 upgraded, 0 newly installed, 2 to remove and 0 not upgraded.
After this operation, ... disk space will be freed.
~~~

Kết luận phù hợp: trong lần mô phỏng này, APT đề xuất gỡ hai gói theo trạng thái và chính sách hiện có. Không có giao dịch gỡ nào đã được chứng minh bằng đoạn đầu ra mô phỏng.

Không gọi chúng là “rác” chỉ vì được đề xuất. Một công cụ được cài tự động từ trước có thể đã trở thành công cụ mà người dùng muốn sử dụng trực tiếp.

### 5.1. auto và manual mô tả lý do giữ gói

~~~bash
apt-mark showauto
apt-mark showmanual
~~~

Có thể giới hạn câu hỏi vào một gói cụ thể:

~~~bash
apt-mark showauto apt
apt-mark showmanual apt
~~~

Lệnh sẽ hiển thị tên gói nếu nó thuộc nhóm được hỏi. Việc không thấy gói trong một nhóm cần được đọc cùng kết quả nhóm còn lại và trạng thái cài đặt, không lấy đó làm bằng chứng gói đã biến mất.

`manual` không có nghĩa gói được biên dịch/cài bằng tay ngoài APT. `auto` không có nghĩa phần mềm đang tự chạy nền. Đây là các dấu mà APT dùng trong quản lý phụ thuộc. [Tham khảo apt-mark(8)](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

Một gói được người dùng yêu cầu cài thường được đánh dấu thủ công; các gói kéo theo để đáp ứng phụ thuộc thường được đánh dấu tự động. Các thao tác và công cụ sau đó có thể đổi dấu, nên muốn biết hiện tại phải truy vấn hiện tại.

### 5.2. Ví dụ phụ thuộc đơn giản

Giả định tình huống chỉ có:

~~~text
demo-app (manual) ---> demo-helper (auto)
~~~

Khi `demo-app` còn cần `demo-helper`, helper được giữ theo quan hệ đó. Sau khi gỡ app, nếu không có quan hệ hay chính sách nào khác giữ helper, helper có thể trở thành ứng viên `autoremove`.

Nếu một gói khác vẫn cần helper, nó không trở thành “không cần” chỉ vì app thứ nhất đã bị gỡ.

Mô hình trên cố ý đơn giản. Trên máy thật, quan hệ phụ thuộc, Recommends, trạng thái và quy tắc bảo vệ có thể phức tạp hơn. Đừng dự đoán toàn bộ kế hoạch bằng một sơ đồ hai gói; xem mô phỏng.

### 5.3. Phụ thuộc trong metadata khác nhu cầu trực tiếp của người dùng

Giả sử helper cũng là một tiện ích dòng lệnh bạn thường dùng độc lập. Sau khi app gốc bị gỡ, metadata có thể không còn phản ánh nhu cầu đó.

Nếu đã xác định rõ một gói đang cài cần được giữ vì bạn sử dụng trực tiếp, có thể đánh dấu nó là thủ công:

~~~bash
sudo apt-mark manual demo-helper
~~~

Tên giả này minh họa một **thay đổi trạng thái**, không phải lệnh phải chạy trong bài. Trước khi làm thật, ghi dấu trước và lý do giữ. Sau đó mô phỏng lại để xem kế hoạch thay đổi ra sao.

Không đánh dấu mọi gói thành manual để làm danh sách `autoremove` rỗng. Cách đó làm mất thông tin phân biệt phụ thuộc. Cũng không đánh dấu hàng loạt gói thành auto để “dọn mạnh hơn”: bạn đang đổi đầu vào quyết định gỡ, không chỉ đổi một nhãn trang trí.

### 5.4. Hold là một cơ chế khác

~~~bash
apt-mark showhold
~~~

Hold liên quan tới việc ngăn các thay đổi tự động theo cơ chế giữ gói. Nó khác dấu manual dùng trong quản lý phụ thuộc.

Nếu một gói có lý do cần giữ, chọn cơ chế phù hợp với mục tiêu và chính sách của máy. Không dùng `unhold` hoặc cờ bỏ qua hold chỉ để làm `autoremove` gỡ thêm. Mọi thay đổi dấu trong công việc thật cần được hiểu và ghi nhận.

## 6. Những nhóm gói cần đọc kỹ trong kế hoạch gỡ

### 6.1. Metapackage và nhóm chức năng

Metapackage thường dùng quan hệ phụ thuộc để kéo một tập chức năng. Bản thân nó có thể nhỏ, nhưng vai trò của nó nằm ở quan hệ giữ các gói khác.

Ví dụ tên thường gặp như `ubuntu-desktop` hoặc `linux-generic` chỉ áp dụng khi gói đó thật sự có trên môi trường đang xét. Không mặc định máy chủ nào cũng có bộ desktop hay mọi máy đều theo nhánh nhân generic.

Nếu gỡ một metapackage hoặc đổi sai dấu auto/manual, danh sách ứng viên `autoremove` sau đó có thể thay đổi đáng kể. Khi xuất hiện nhiều gói thuộc desktop, mạng, driver hoặc công cụ quản trị cần dùng, hãy tìm nguyên nhân trước khi chấp nhận.

Kích thước rất nhỏ của một metapackage không có nghĩa chức năng nhóm đó không quan trọng. Danh sách gói và mục đích triển khai mới là căn cứ.

### 6.2. Gói nhân Linux

Một kế hoạch có thể gồm các gói nhân/header/module cũ. APT và bản phân phối có các quy tắc giữ/bảo vệ nhân, nhưng chính sách và phiên bản khác nhau có thể cho kết quả khác nhau.

Trước khi đánh giá, ghi nhân đang chạy:

~~~bash
uname -r
~~~

Điều đó chỉ cho biết nhân hiện tại, chưa cho biết toàn bộ tập nhân được giữ hay bản nào đã kiểm thử khởi động. Cần xem tên gói đầy đủ trong mô phỏng và kế hoạch khởi động/quay lui của máy.

Không suy ra rằng mọi gói có số phiên bản thấp hơn nhân mới nhất đều được phép xóa. Cũng không tự xóa `vmlinuz`, `initrd` hoặc cây module để giải phóng `/boot`: cách đó bỏ qua trạng thái quản lý gói.

Đối với bài này, chỉ đọc đề xuất và nhận diện các gói liên quan nhân nếu có. Không thay các quy tắc bảo vệ để tạo thêm gói cần gỡ. [Các quy tắc cấu hình APT](https://manpages.debian.org/bookworm/apt/apt.conf.5.en.html).

### 6.3. Dịch vụ, thư viện và công cụ đang dùng

Một tên thư viện không quen thuộc vẫn có thể liên quan đến một ứng dụng ngoài APT. Một công cụ được đánh dấu auto vẫn có thể đang được người dùng gọi trực tiếp.

Nếu không hiểu một gói trong danh sách, xem mô tả và quan hệ liên quan:

~~~bash
apt-cache show TEN_GOI
apt-cache rdepends --installed TEN_GOI
~~~

`TEN_GOI` là chỗ giữ chỗ. Quan hệ ngược từ metadata là một đầu mối, không phải phép theo dõi mọi script, phần mềm tự biên dịch hoặc công việc nghiệp vụ trên máy.

Không dùng “không có gói ngược được in” làm chứng nhận tuyệt đối rằng không ai dùng phần mềm đó. Kết hợp thông tin gói với mục đích máy và mô phỏng toàn bộ giao dịch.

## 7. Mô phỏng, remove và purge

### 7.1. Mô phỏng có giới hạn thời gian

`-s` cho kế hoạch từ trạng thái hiện có. Nó không giữ khóa; một trình quản lý gói khác có thể thay đổi trạng thái sau lần mô phỏng. Khi thực hiện thật, phải đọc lại kế hoạch tại thời điểm xác nhận.

Nếu chạy không có quyền root, công cụ có thể không đọc được toàn bộ cấu hình. Giữ cảnh báo đó; không mô tả một mô phỏng thiếu cấu hình như chắc chắn trùng giao dịch root.

Các dòng `Remv` biểu diễn thao tác gỡ dự kiến. `Inst`/`Conf`, nếu xuất hiện trong một kế hoạch, cũng cần được đọc; không lược bỏ vì tên lệnh có vẻ chỉ nhằm gỡ. [Mô phỏng apt-get](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 7.2. Purge mở rộng phạm vi cấu hình bị bỏ

`autoremove` thông thường khác với:

~~~bash
sudo apt-get -s autoremove --purge
~~~

Đây là một mô phỏng để hiểu khác biệt, không phải bước bắt buộc. `--purge` yêu cầu xử lý cấu hình gói theo chế độ purge đối với các gói bị gỡ.

Remove có thể để lại conffile; purge đi xa hơn đối với cấu hình do gói quản lý và các bước dọn của script. Không diễn giải purge thành “xóa sạch mọi dữ liệu ở mọi nơi” hoặc “bảo đảm không chạm dữ liệu ngoài danh sách”. Cần biết hành vi gói cụ thể.

Một bản ghi trạng thái `config-files` sau remove không có nghĩa chương trình vẫn được cài hoàn chỉnh. Ngược lại, còn tệp người dùng trong thư mục riêng không chứng minh remove/purge thất bại. [Trạng thái và hành động dpkg](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html).

Không tự động purge mọi gói còn cấu hình bằng một pipeline liệt kê hàng loạt. Cấu hình có thể là bằng chứng hoặc dữ liệu cần giữ cho công việc khác.

### 7.3. Khi nào mới chạy autoremove thật?

Nếu danh sách đã được hiểu, nằm trong phạm vi bảo trì và dữ liệu cần thiết đã được bảo vệ theo quy trình máy, thao tác thật có thể là:

~~~bash
sudo apt-get autoremove
~~~

Lệnh này thay đổi máy. Trong bài thực hành chính, bạn không cần chạy nó.

Không thêm `-y` khi học cách đọc kế hoạch. Nếu phần gỡ thực tế khác với mô phỏng, chưa xác nhận trước khi đánh giá lại. Một con số dung lượng lớn không thay thế việc biết chính xác gói nào sẽ mất.

Sau giao dịch thật, xác minh trạng thái các gói mục tiêu và chức năng còn cần. “Lệnh đã kết thúc” chưa đủ thay cho kiểm tra máy vẫn đáp ứng công việc.

## 8. Ba loại log trả lời các câu hỏi khác nhau

| Nguồn thường dùng | Câu hỏi chính | Giới hạn |
|---|---|---|
| `/var/log/apt/history.log` | Giao dịch APT nào được ghi, với lệnh và các gói nào? | Tóm tắt, không phải toàn bộ chẩn đoán hay mọi thao tác trên máy |
| `/var/log/apt/term.log` | Có thông báo gì trong quá trình xử lý gói được lưu? | Có thể dài; cần gắn đúng mốc giao dịch |
| `/var/log/dpkg.log` | dpkg ghi hành động và chuyển trạng thái nào? | Không tự cho biết đầy đủ ý định/ngữ cảnh của người yêu cầu |

Các đường dẫn là thông lệ/mặc định trong môi trường Ubuntu thường gặp; cấu hình có thể thay đổi. Không có một lệnh “đọc lịch sử” duy nhất bảo đảm gom mọi thông tin từ mọi công cụ.

APT và dpkg có các lớp ghi log khác nhau. Một công cụ gọi dpkg trực tiếp có thể tạo sự kiện dpkg mà không tạo cùng một bản ghi giao dịch APT. Do đó cần đối chiếu khi điều tra thay đổi. [Vị trí các log APT thường dùng](https://help.ubuntu.com/community/ListInstalledPackagesByDate), [định dạng log dpkg](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html).

### 8.1. Kiểm tra tệp nào thật sự có trên máy

~~~bash
ls -lh /var/log/apt/
ls -lh /var/log/dpkg.log*
~~~

Lệnh thứ hai có mẫu do shell mở rộng. Nếu không có tệp khớp hoặc không đọc được thư mục, thông báo đó cần được giữ trong báo cáo. Không suy ra “không có thay đổi gói nào” từ việc một tệp mặc định không tồn tại.

Các bản cũ có thể mang hậu tố `.1`, `.2.gz` hoặc kiểu tên khác theo cấu hình xoay vòng. Không mặc định luôn có đúng 12 tháng lịch sử. Xoay vòng có thể đổi tên, nén và bỏ bản cũ. [Cơ chế logrotate](https://manpages.debian.org/bookworm/logrotate/logrotate.8.en.html).

Không xóa log để đạt mục tiêu dọn cache. Log là loại dữ liệu khác và có thể cần cho chẩn đoán/lưu vết.

## 9. Đọc một giao dịch APT trọn vẹn

Nếu tệp đọc được và `less` đã có:

~~~bash
less /var/log/apt/history.log
~~~

Trong `less`, dùng `/` rồi nhập chuỗi cần tìm, `n` để tìm tiếp và `q` để thoát. Nếu không có pager, dùng công cụ đọc văn bản sẵn có; không cần cài một ứng dụng chỉ để có log mẫu.

Một khối giả định:

~~~text
Start-Date: 2026-06-01  10:00:00
Commandline: apt install demo-app
Requested-By: learner (1000)
Install: demo-app:amd64 (2.0), demo-helper:amd64 (1.0, automatic)
End-Date: 2026-06-01  10:00:20
~~~

Đây là dữ liệu hư cấu để học cách đọc; không phải sự kiện trên máy của bạn.

| Trường | Diễn giải phù hợp |
|---|---|
| `Start-Date` | Mốc bắt đầu được log ghi |
| `Commandline` | Dòng lệnh được ghi cho giao dịch |
| `Requested-By` | Thông tin người yêu cầu khi công cụ có ghi trường này |
| `Install` | Các gói/phiên bản được liệt kê trong phần cài |
| `automatic` | Gói đó được ghi là tự động trong ngữ cảnh giao dịch |
| `End-Date` | Mốc kết thúc được ghi cho khối đó |

Trường có thể khác hoặc không có trên mọi bản/công cụ. Không viết bộ phân tích bằng giả định mỗi giao dịch luôn dài đúng năm dòng.

### 9.1. Một dòng nâng cấp có thể chứa hai phiên bản

Ví dụ độc lập:

~~~text
Upgrade: demo-app:amd64 (1.0, 2.0)
~~~

Cặp phiên bản trong trường upgrade giúp xác định chuyển đổi được ghi. Không chép 1.0 rồi gọi đó là phiên bản sau giao dịch, hoặc chỉ ghi 2.0 mà bỏ mốc và loại hành động.

Tương tự, `Remove` và `Purge` cần được phân biệt khi đọc. Một câu “đã dọn app” không cho biết chỉ xóa archive, remove hay purge.

### 9.2. Tìm dòng để định vị, rồi đọc cả khối

~~~bash
grep -n -F 'demo-app:amd64' /var/log/apt/history.log
~~~

Tên giả này cần thay bằng tên/kiến trúc đã quan sát. `-F` tìm chuỗi cố định; `-n` hiển thị số dòng. Kết quả chỉ giúp định vị, không cung cấp toàn bộ giao dịch.

Một dòng có tên gói chưa đủ trả lời nó thuộc lệnh nào, lúc nào hoặc các gói nào khác đổi cùng. Mở lại đoạn từ `Start-Date` tới phần kết thúc liên quan và xem thông báo chi tiết nếu cần.

Không dùng một số cố định như “lấy ba dòng trước/sau” rồi mặc định đã có đủ giao dịch. Khối có thể dài, thiếu trường hoặc chứa nhiều loại hành động.

### 9.3. Log không phải chứng nhận sức khỏe ứng dụng

Ngay cả có `End-Date` và danh sách gói, vẫn cần xem đầu ra và trạng thái nếu nghi ngờ lỗi. Sự tồn tại của một mốc kết thúc không chứng minh mọi chức năng nghiệp vụ của ứng dụng đã được kiểm thử.

`Requested-By`, nếu có, là một đầu mối do công cụ ghi. Nó không thay thế hệ thống xác thực/kiểm toán để quy trách nhiệm đầy đủ trong mọi hoàn cảnh. Đừng suy danh tính từ một trường log rồi bỏ qua ngữ cảnh thực thi.

## 10. Đối chiếu term.log và dpkg.log

### 10.1. term.log: tìm thông báo quá trình xử lý

~~~bash
less /var/log/apt/term.log
~~~

Tìm mốc thời gian phù hợp với giao dịch đã chọn. Đọc thông báo quanh thao tác gói và lỗi, chẳng hạn lỗi cấu hình, script hoặc trigger nếu có.

Không tìm thấy một từ như `error` không bảo đảm toàn bộ thao tác đúng. Ngôn ngữ/thông báo của từng công cụ có thể khác; cần đọc ngữ cảnh liên quan thay vì chỉ đếm từ khóa.

`term.log` thường hữu ích khi biết “giao dịch nào” nhưng cần hiểu “quá trình đã in thông báo gì”. Không nên coi nó là bản ghi đầy đủ mọi lệnh người dùng gõ trong shell.

### 10.2. dpkg.log: hành động và trạng thái

~~~bash
less /var/log/dpkg.log
~~~

Ví dụ giả định, rút gọn từ một chuỗi sự kiện:

~~~text
2026-06-01 10:00:10 upgrade demo-app:amd64 1.0 2.0
2026-06-01 10:00:18 status installed demo-app:amd64 2.0
~~~

Dòng hành động cho biết chuyển đổi phiên bản; dòng trạng thái cho biết dpkg đã ghi trạng thái đó ở thời điểm đó. Đây chưa phải khẳng định trạng thái hiện tại sau nhiều giao dịch khác.

Có thể định vị bằng:

~~~bash
grep -n -F 'demo-app:amd64' /var/log/dpkg.log
~~~

Giữ đủ các dòng cùng khoảng thời gian cần điều tra. Một lần xử lý có thể tạo nhiều dòng trạng thái; không đếm số dòng thành số lần cài.

Nhật ký dpkg mặc định ghi timestamp, hành động/chuyển trạng thái và gói/phiên bản. Nó không tự giải thích đầy đủ vì sao APT chọn gói đó hoặc người dùng còn cần nó cho công việc gì.

### 10.3. Đọc các bản xoay vòng hoặc nén

Sau khi `ls` xác nhận tên tệp thật:

~~~bash
less /var/log/dpkg.log.1
zless /var/log/apt/history.log.2.gz
~~~

Đây là ví dụ tên, không phải yêu cầu chúng phải có. Chọn tệp tồn tại trên máy. Với tệp nén, dùng công cụ đọc gzip phù hợp sẵn có; không cần giải nén đè lên log đang hoạt động.

Nếu cần tìm trong nhiều bản, giữ tên tệp nguồn của từng kết quả để biết vị trí và mốc. Không ghép theo thứ tự từ điển của tên hậu tố rồi tự coi đó là thứ tự thời gian; `.10` và `.2` không được xếp đúng tuổi chỉ nhờ cách sắp chuỗi.

Kiểm tra mốc thời gian trong nội dung. Các log có thể dùng giờ địa phương hoặc quy ước khác; không tự gắn nhãn UTC cho timestamp không có múi giờ. Khi lập báo cáo, ghi rõ cách đối chiếu với thời gian máy.

### 10.4. Trường hợp cập nhật tự động

Nếu máy có `unattended-upgrades` hoạt động, có thể cần xem thêm log trong:

~~~text
/var/log/unattended-upgrades/
~~~

Đây là nguồn bổ sung khi nghi có giao dịch nền. Không phải máy nào cũng có cùng cấu hình hoặc cùng tập tệp. [Nhật ký cập nhật tự động Ubuntu](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

Không tắt cập nhật tự động để làm lịch sử “dễ đọc” cho bài. Hãy đối chiếu mốc, dòng lệnh và trạng thái. Nếu gói đổi trong lúc bạn đang quan sát, ghi lại khả năng có hoạt động đồng thời thay vì quy ngay thay đổi cho lệnh đo cache.

## 11. Từ lịch sử tới kết luận có giới hạn

Để trả lời “gói này đã thay đổi gì?”, dùng ba mốc:

1. Bản ghi giao dịch hoặc sự kiện lịch sử.
2. Thông báo quá trình xử lý nếu cần điều tra lỗi.
3. Trạng thái hiện tại của gói.

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
~~~

Thay `apt` bằng gói đang xét khi phù hợp. Kết quả phản ánh cơ sở dữ liệu hiện tại, không tái dựng toàn bộ lịch sử.

### 11.1. Những kết luận cần tránh

| Quan sát | Chưa đủ để kết luận |
|---|---|
| Không thấy tên gói trong log hiện tại | Gói chưa từng được cài |
| Có dòng upgrade phiên bản 2.0 | Máy hiện tại chắc chắn vẫn dùng 2.0 |
| Có trạng thái installed trong log | Ứng dụng hiện đang hoạt động đúng |
| Không có bản ghi clean trong history | Chưa từng dọn cache |
| Cache không có archive của gói | Gói chưa được cài hoặc đã bị gỡ |
| Có tên người yêu cầu trong log | Đã xác minh đầy đủ mọi yếu tố về danh tính |
| Log cho thấy thay đổi trước khi có lỗi | Thay đổi đó chắc chắn là nguyên nhân của lỗi |

Các thao tác không đi qua cùng công cụ, cấu hình log, xoay vòng, thời gian giữ và quyền đọc đều tạo giới hạn. Ghi giới hạn là một phần của kết quả, không phải lỗi cần che bằng một kết luận chắc chắn hơn.

### 11.2. Không có nút hoàn tác lịch sử tổng quát

Lịch sử giúp xác định điều cần kiểm tra hoặc phiên bản liên quan. Nó không phải bản sao lưu gói, cấu hình và dữ liệu.

Cài lại một phiên bản cũ chưa tự hoàn tác migration cơ sở dữ liệu, lựa chọn cấu hình hoặc thay đổi do script. Nếu cần quay lui thật, lập kế hoạch phiên bản/phụ thuộc và dữ liệu riêng, kiểm thử phù hợp với ứng dụng.

Không dùng danh sách tên gói trong log làm đầu vào trực tiếp cho một lệnh xóa hàng loạt. Cần hiểu từng giao dịch và trạng thái hiện tại trước.

## 12. Thực hành: đo, mô phỏng và tìm một thay đổi

### 12.1. Chuẩn bị và kết quả cần nộp

Dùng một máy Ubuntu thử nghiệm hoặc môi trường được phép quan sát. Phần đọc log có thể cần quyền đọc phù hợp. Nếu không có quyền, ghi lỗi và dùng dữ liệu tình huống ở phần bài tập để luyện đọc; không đổi quyền tệp log.

Nộp một báo cáo có:

- Thời điểm, bản Ubuntu và phiên bản APT.
- Dung lượng filesystem liên quan và cache archive.
- Phiên bản/trạng thái một gói đang quan sát.
- Kết quả mô phỏng `autoremove`.
- Một giao dịch/sự kiện từ log, hoặc giới hạn vì chưa tìm được dữ liệu.
- Điều đã xác nhận và điều chưa xác nhận.

Không cần chạy `apt update` để làm phần đo. Nếu metadata hoặc trạng thái có hạn chế, ghi rõ. Không sửa nguồn hay đánh dấu gói để tạo kết quả mong muốn.

### 12.2. Bước 1 — Ghi ngữ cảnh và trạng thái gói

~~~bash
date '+%Y-%m-%d %H:%M:%S %z'
cat /etc/os-release
apt --version
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
~~~

Thời gian có offset giúp ghi ngữ cảnh hiện tại; không tự áp offset đó cho mọi log cũ nếu chưa biết cấu hình thời gian lúc log được tạo.

Gói `apt` được chọn vì có sẵn trong môi trường đang dùng. Nó không bắt buộc phải có một giao dịch gần đây trong log.

### 12.3. Bước 2 — Đo đúng phạm vi cache

~~~bash
df -h / /var /boot
du -sh /var/cache/apt/archives
ls -lh /var/cache/apt/archives/
~~~

Điền:

| Mục | Kết quả |
|---|---|
| Filesystem chứa archive | ... |
| Dung lượng/trống theo df | ... |
| Dung lượng archive theo du | ... |
| Có lỗi quyền hoặc mục chưa đọc được? | ... |
| Có nhiều archive nhìn thấy không? | ... |
| `/boot` có chung filesystem với cache không? | ... |

Nếu cache rất nhỏ, giải thích vì sao `clean` không hứa giải phóng nhiều. Không cài thêm gói để làm cache lớn hơn.

### 12.4. Bước 3 — Đọc dấu và mô phỏng gỡ

~~~bash
apt-mark showauto apt
apt-mark showmanual apt
apt-mark showhold
sudo apt-get -s autoremove
~~~

Nếu không có quyền `sudo`, có thể thử mô phỏng không `sudo` và giữ cảnh báo về cấu hình không đọc được. Không mô tả hai chế độ quyền là chắc chắn tương đương.

Ghi danh sách gói bị đề xuất gỡ, số lượng và dung lượng dự kiến nếu được hiển thị. Chọn tối đa ba gói để tìm hiểu vai trò, nếu có. Dùng mô tả và quan hệ phụ thuộc như đầu mối, rồi liên hệ mục đích của máy.

| Gói được đề xuất | Vai trò đã xác định | Có nhu cầu dùng trực tiếp không? | Điều chưa rõ |
|---|---|---|---|
| ... | ... | ... | ... |

Nếu không có gói nào được đề xuất, ghi đúng điều đó. Đây là kết quả hợp lệ; không đổi dấu auto/manual để buộc danh sách có nội dung.

Nếu có gói liên quan nhân, chỉ ghi nhân đang chạy bằng `uname -r` và nêu phần cần đánh giá. Không thực hiện gỡ nhân trong bài.

### 12.5. Bước 4 — Xác định phạm vi log đang có

~~~bash
ls -lh /var/log/apt/
ls -lh /var/log/dpkg.log*
~~~

Ghi tệp hiện tại, bản xoay vòng/nén nhìn thấy và các lỗi quyền. Tên/hậu tố chỉ giúp chọn tệp đọc; mốc thời gian nội dung mới giúp xác định khoảng lịch sử có thể tra.

Chọn một tệp đọc được. Không cần đọc toàn bộ mọi log nếu đã tìm đủ dữ kiện cho một giao dịch nhỏ.

### 12.6. Bước 5 — Chọn và đối chiếu một giao dịch

Mở `history.log` hoặc một bản lưu có thật:

~~~bash
less /var/log/apt/history.log
~~~

Chọn một giao dịch nhìn thấy, không bắt buộc liên quan gói `apt`. Ghi:

- Tệp nguồn và khoảng thời gian.
- Dòng lệnh được ghi.
- Một gói và loại thay đổi.
- Phiên bản cũ/mới nếu có.
- Những gói khác liên quan trong cùng khối.
- Trường kết thúc hoặc thông báo cần lưu ý.

Nếu cần chi tiết, mở `term.log` cùng khoảng thời gian. Sau đó tìm sự kiện tương ứng trong `dpkg.log`, khi có dữ liệu.

Cuối cùng, truy vấn hiện tại của đúng gói đã chọn bằng `dpkg-query -W`. Giữ tên có hậu tố kiến trúc nếu cần phân biệt. Kết luận xem trạng thái hiện tại có cùng phiên bản với mốc lịch sử hay không; không bắt buộc hai mốc phải giống.

Nếu chưa có giao dịch đọc được, ghi giới hạn rõ và sử dụng khối giả trong bài tập. Không chạy một giao dịch thật chỉ để tạo log cho bài.

### 12.7. Bước 6 — Viết báo cáo và quyết định hợp lý

Mẫu:

~~~text
Máy / môi trường:
Thời điểm và múi giờ:
Bản Ubuntu / APT:

Đo cache:
- Filesystem:
- Dung lượng và hạn chế:
- Dọn cache có thể giải quyết mục tiêu nào:

Mô phỏng autoremove:
- Lệnh/quyền/thời điểm:
- Gói bị đề xuất:
- Dung lượng dự kiến:
- Gói cần điều tra thêm:
- Có giao dịch thật không:

Lịch sử:
- Tệp và mốc:
- Dòng lệnh/hành động:
- Gói/kiến trúc:
- Phiên bản được ghi:
- Thông báo đối chiếu:
- Trạng thái hiện tại:

Giới hạn:
- Quyền đọc:
- Log còn giữ:
- Trạng thái thay đổi đồng thời:
- Điều chưa thể kết luận:

Quyết định:
- Chưa cần dọn / chỉ cân nhắc clean hoặc autoclean /
  cần đánh giá danh sách autoremove / cần điều tra dung lượng nơi khác.
~~~

Một báo cáo tốt có thể kết luận “chưa dọn gì” nếu cache nhỏ hoặc danh sách gỡ còn chưa hiểu. Mục tiêu là quyết định đúng theo bằng chứng, không phải làm các con số giảm bằng mọi cách.

## 13. Bài tập tự kiểm tra

Các ca độc lập. Không cộng dung lượng hoặc ghép tên gói giữa các ca.

### Bài 1 — Chọn đúng lớp dữ liệu

Một máy đang cài `demo-app` 2.0. Cache có archive của bản 1.0 và 2.0. Người quản trị chạy `apt-get clean` trong điều kiện không có giao dịch khác.

a. Lệnh này có phải yêu cầu gỡ `demo-app` không?

b. Phiên bản đã cài có tự trở về 1.0 không?

c. Lớp dữ liệu nào là mục tiêu dọn?

### Bài 2 — clean và autoclean

Giả định APT biết archive A vẫn có thể tải từ nguồn hiện có; archive B được APT xem không còn tải được. Bỏ qua cấu hình đặc biệt có thể thay đổi việc giữ archive.

a. `autoclean` hướng tới archive nào?

b. `clean` có phạm vi giống vậy không?

c. Có thể xác định mục tiêu `autoclean` chỉ bằng ngày sửa tệp không?

### Bài 3 — Giải phóng sai filesystem

`/var/cache/apt/archives` nằm trên filesystem chứa `/`. `/boot` là filesystem riêng và gần đầy.

a. Dọn cache có trực tiếp tăng chỗ trống trong filesystem `/boot` không?

b. Cần đánh giá nhóm dữ liệu/gói nào liên quan tới `/boot`?

c. Có nên xóa thủ công các tệp nhân có số phiên bản nhỏ nhất không?

### Bài 4 — Phụ thuộc được dùng trực tiếp

Giả định `demo-tools` có dấu auto vì ban đầu được kéo theo `demo-app`. Sau khi gỡ app, mô phỏng `autoremove` đề xuất gỡ tools. Người dùng hiện cần tools cho công việc độc lập.

a. APT có tự biết nhu cầu công việc này không?

b. Nếu đã xác minh cần giữ, dấu nào phù hợp để thể hiện nhu cầu trực tiếp?

c. Có nên đổi mọi gói thành manual để danh sách không còn gì không?

### Bài 5 — Hai ứng dụng cùng dùng helper

Giả định chỉ xét các quan hệ đơn giản sau:

~~~text
demo-app-a (manual) ---> demo-helper (auto)
demo-app-b (manual) ---> demo-helper (auto)
~~~

Sau khi gỡ app A, app B vẫn cài và vẫn cần helper. Có thể kết luận helper không còn cần chỉ vì một app đã bị gỡ không? Giải thích và nêu bằng chứng cần xem trên máy thật.

### Bài 6 — Lịch sử và hiện tại

Một khối APT cho biết `demo-app` được nâng từ 1.0 lên 2.0 vào ngày X. Truy vấn hiện tại cho phiên bản 3.0, trạng thái `installed`.

a. Có nhất thiết một nguồn dữ liệu bị sai không?

b. Muốn giải thích đoạn giữa 2.0 và 3.0, cần làm gì?

c. Có thể dùng riêng dòng upgrade ngày X để gọi 2.0 là phiên bản hiện tại không?

### Bài 7 — Đọc khối giả định

~~~text
Start-Date: 2026-06-05  09:10:00
Commandline: apt autoremove
Remove: demo-helper:amd64 (1.0), demo-runtime:amd64 (2.0)
End-Date: 2026-06-05  09:10:12
~~~

a. Có bao nhiêu tên gói được ghi trong trường `Remove`?

b. Đoạn này nói về xóa archive hay gỡ gói?

c. Có đủ để nói mọi ứng dụng của máy đều được kiểm thử thành công sau đó không?

d. Nêu hai nguồn bổ sung có thể đọc khi cần điều tra một lỗi sau giao dịch.

### Bài 8 — Không thấy log

Tệp `history.log` hiện tại không có tên gói cần tìm. Thư mục có một số bản nén cũ, còn một phần log không đọc được do quyền.

a. Có thể kết luận gói chưa từng được cài không?

b. Cần ghi những giới hạn nào?

c. Có nên xóa log cũ để việc tìm kiếm đơn giản hơn không?

### Bài 9 — Dự đoán và xác nhận

Mô phỏng lúc 08:00 đề xuất gỡ hai gói. Tới 11:00, giao dịch thật hiển thị bốn gói.

a. Mô phỏng có cam kết giữ nguyên danh sách không?

b. Cần làm gì tại lời nhắc xác nhận?

c. Có thể kết luận ngay có lỗi APT chỉ từ số lượng khác nhau không?

### Bài 10 — Sửa câu nhớ sai

Đánh dấu đúng/sai và sửa câu sai:

1. `autoremove` chỉ xóa tệp tải xuống nên không ảnh hưởng chương trình.
2. `manual` nghĩa là gói được cài bằng phương pháp thủ công ngoài APT.
3. `clean` cũng xóa mọi chỉ mục và lịch sử gói.
4. Một dòng `status installed` trong log là bằng chứng về một mốc trạng thái, không phải mọi thời điểm sau đó.
5. Purge là bản sao lưu cấu hình trước khi gỡ.
6. Không có gói cần autoremove là một kết quả thực hành hợp lệ.
7. Không có archive cache không chứng minh gói chưa được cài.
8. Lịch sử gói tự động hoàn tác được mọi migration dữ liệu ứng dụng.

## 14. Hướng dẫn đáp án

### Bài 1

a. Không. `clean` dọn cache archive, không yêu cầu gỡ gói đang cài.

b. Không. Dọn archive không đổi phiên bản đã cài thành bản cũ.

c. Các tệp gói tải xuống trong phạm vi cache của APT. Muốn biết trạng thái gói sau thao tác, truy vấn dpkg riêng.

### Bài 2

a. Archive B theo các giả định đã cho.

b. Không. `clean` nhằm dọn toàn bộ archive cache trong phạm vi của nó; `autoclean` chọn lọc.

c. Không. Khả năng tải theo dữ liệu/chính sách APT không được quyết định chỉ bằng tuổi tệp. Một tệp cũ vẫn có thể còn ở nguồn.

### Bài 3

a. Không. Hai đường dẫn nằm trên hai filesystem khác nhau.

b. Xem dung lượng và các gói nhân/header/module liên quan, nhân đang chạy, chính sách giữ nhân và kế hoạch quản lý gói. Không suy ra một tên gói chỉ từ một số `df`.

c. Không. Cần hiểu tập gói và khả năng khởi động/quay lui, dùng quy trình gói phù hợp. Số phiên bản thấp nhất không tự là tiêu chí đủ để xóa.

### Bài 4

a. Không. Mô hình metadata không biết mọi cách người dùng sử dụng trực tiếp.

b. Dấu manual có thể thể hiện nhu cầu giữ trực tiếp đối với gói đã xác định. Ghi dấu trước, lý do thay và mô phỏng lại sau thay đổi.

c. Không. Đổi hàng loạt làm mất ý nghĩa theo dõi phụ thuộc; chỉ sửa gói có nhu cầu cụ thể đã được xác minh.

### Bài 5

Không. Theo giả định, app B vẫn cần helper nên gỡ app A chưa làm helper dư thừa.

Trên máy thật, đọc dấu hiện tại, quan hệ liên quan và mô phỏng đầy đủ. Sơ đồ trên chỉ mô tả một mô hình nhỏ, không bao gồm mọi chính sách hoặc quan hệ khác.

### Bài 6

a. Không nhất thiết. Hai nguồn mô tả hai thời điểm khác nhau.

b. Tìm các giao dịch/sự kiện sau ngày X trong log hiện tại và bản xoay vòng, đồng thời xem giới hạn thời gian giữ và công cụ đã dùng. Có thể đã có lần nâng khác.

c. Không. Trạng thái hiện tại đã có bằng chứng riêng là 3.0; mốc 2.0 chỉ phản ánh lịch sử tương ứng.

### Bài 7

a. Hai tên gói: `demo-helper:amd64` và `demo-runtime:amd64`.

b. Gỡ gói theo trường `Remove` trong giao dịch `apt autoremove` được ghi, không phải chỉ dọn archive.

c. Chưa đủ. Khối lịch sử không thay thế phép kiểm tra ứng dụng.

d. Ví dụ `term.log` để đọc thông báo quá trình xử lý và `dpkg.log` để đối chiếu sự kiện/trạng thái. Có thể bổ sung trạng thái hiện tại và log của dịch vụ liên quan khi điều tra lỗi cụ thể.

Không kết luận quan hệ nhân quả chỉ vì lỗi xuất hiện sau mốc gỡ. Đó là đầu mối để kiểm tra.

### Bài 8

a. Không. Một tệp hiện tại không đại diện toàn bộ lịch sử.

b. Ghi các bản chưa đọc, lỗi quyền, khoảng thời gian nội dung đã xác nhận và khả năng log đã xoay vòng/bị bỏ theo cấu hình.

c. Không. Xóa bằng chứng không làm kết luận đáng tin hơn, và không phải mục tiêu dọn cache.

### Bài 9

a. Không. Trạng thái, dấu gói hoặc hoạt động quản lý gói khác có thể thay đổi giữa hai mốc.

b. Chưa xác nhận. Đọc tên hai gói bổ sung, kiểm tra lý do và đánh giá kế hoạch hiện tại.

c. Không. Khác biệt cần được giải thích bằng trạng thái/cấu hình và mốc thời gian; số lượng khác không tự chứng minh lỗi công cụ.

### Bài 10

| Câu | Đáp án | Sửa hoặc giải thích |
|---|---|---|
| 1 | Sai | `autoremove` gỡ các gói được chọn, có thể ảnh hưởng phần mềm/dịch vụ |
| 2 | Sai | Manual là dấu lý do giữ gói trong APT, không phải phân loại phương pháp cài ngoài APT |
| 3 | Sai | Clean dọn archive cache; metadata và lịch sử là các lớp khác |
| 4 | Đúng | Phải đối chiếu sự kiện sau đó và trạng thái hiện tại |
| 5 | Sai | Purge mở rộng việc bỏ cấu hình theo hành vi gói, không tạo bản sao lưu |
| 6 | Đúng | Không cần tạo gói dư để đạt bài |
| 7 | Đúng | Chính sách giữ archive và trạng thái gói không đồng nhất |
| 8 | Sai | Log là bằng chứng lịch sử, không lưu đủ dữ liệu để hoàn tác mọi thay đổi |

## 15. Tự kiểm tra trước khi dọn thật

Trước một thao tác bảo trì, bạn cần trả lời được:

- Dung lượng nằm trên filesystem nào và đối tượng nào đang chiếm chỗ?
- Tôi định xóa archive hay gỡ gói?
- Nếu gỡ, danh sách cụ thể có những gì và mục đích máy còn cần gì?
- Có thay dấu hoặc chính sách nào khiến danh sách thay đổi không?
- Nếu có nhân/metapackage, đã hiểu vai trò và kế hoạch giữ chưa?
- Log nào hỗ trợ kết luận, log nào còn thiếu và trạng thái hiện tại ra sao?

Dọn đúng nghĩa là thay đổi đúng lớp dữ liệu để đạt mục đích đã xác định. Đọc kế hoạch và lịch sử giúp bạn biết điều đã xảy ra, giữ được căn cứ khi cần chẩn đoán và tránh biến một thao tác giải phóng dung lượng thành một thay đổi phần mềm chưa được đánh giá.

