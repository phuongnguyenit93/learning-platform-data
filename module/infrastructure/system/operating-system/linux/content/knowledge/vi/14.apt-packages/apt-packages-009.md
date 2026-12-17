# Thêm kho bên thứ ba hoặc PPA và đánh giá khả năng tương thích

Một ứng dụng có thể chưa có trong kho Ubuntu đang dùng, hoặc nhà phát triển phát hành bản cần thiết qua kho riêng. Thêm kho giúp APT nhìn thấy các phiên bản đó, đồng thời thay đổi tập nguồn có thể cung cấp gói cho máy trong những lần cài và nâng cấp sau.

Vì vậy, công việc không kết thúc khi `apt update` hết lỗi. Cần biết ai phát hành gói, gói có dành cho môi trường này không, và APT sẽ thay đổi những gì nếu cài. Bài học này hướng dẫn cách đánh giá và cấu hình một nguồn có phạm vi rõ ràng trước khi dùng nó.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt kho Ubuntu, kho bên thứ ba và PPA trên Launchpad.
- Đối chiếu bản phân phối, tên mã, kiến trúc và yêu cầu phụ thuộc.
- Giải thích vai trò của khóa ký, `Signed-By` và kiểm tra metadata APT.
- Đọc và soạn cấu hình `.sources` hoặc `.list` đúng kiểu.
- Kiểm tra ứng viên, nguồn phiên bản và kế hoạch cài trước khi giao dịch thật.
- Phân biệt vô hiệu hóa nguồn với hoàn tác các gói đã được cài từ nguồn đó.

Môi trường minh họa là Ubuntu với Bash. Bài thực hành chính chỉ ghi nhận môi trường và soạn cấu hình vô hiệu hóa trong thư mục tạm; không yêu cầu thêm một kho thật hay cài ứng dụng.

Các miền có đuôi `.example`, tên `vendor-example`, gói `demo-client` và PPA `ppa:example-owner/example-archive` là dữ kiện giả. Chúng không phải địa chỉ để sử dụng. Mọi thao tác với kho thật phải lấy giá trị từ tài liệu chính thức hiện hành của chính nhà phát hành và đối chiếu với máy đang dùng.

## 1. Thêm nguồn là thay đổi đầu vào của hệ quản lý gói

APT quyết định dựa trên nhiều dữ liệu cùng lúc: nguồn được cấu hình, metadata đã tải, gói đã cài và chính sách ưu tiên. Một nguồn mới có thể cung cấp không chỉ ứng dụng bạn đang tìm mà cả các gói trùng tên với gói đang có.

Hãy tách bốn bước:

| Bước | Kết quả chính | Chưa chứng minh điều gì? |
|---|---|---|
| Thêm cấu hình nguồn và khóa | APT có một đầu vào mới để truy cập/xác thực | Chưa biết metadata có tải được không |
| Làm mới chỉ mục | Máy có thêm dữ liệu phiên bản từ nguồn | Chưa có nghĩa đã cài các phiên bản đó |
| Giải phụ thuộc/mô phỏng | Có một kế hoạch từ trạng thái hiện tại | Chưa kiểm thử ứng dụng chạy đúng |
| Cài và kiểm tra | Gói được xử lý, chức năng được kiểm chứng trong phạm vi đã chọn | Chưa bảo đảm mọi lần nâng sau đều không có ảnh hưởng |

Nguồn đang bật có thể ảnh hưởng đến các giao dịch sau, kể cả khi lần này bạn chưa cài gì từ nguồn đó. Trên máy có cập nhật tự động, cần xem chính sách cho phép nguồn nào; không giả định mọi kho mới đều tự động được cập nhật, cũng không giả định chúng hoàn toàn không thể tác động quy trình bảo trì.

### 1.1. Ba loại nguồn thường gặp

| Loại | Ai cung cấp nội dung? | Điều cần xác định |
|---|---|---|
| Kho Ubuntu được cấu hình cho bản đang dùng | Hệ sinh thái phân phối Ubuntu theo thành phần và chính sách tương ứng | Đúng bản, thành phần, phạm vi hỗ trợ của gói |
| Kho của nhà phát triển/nhà cung cấp | Tổ chức hoặc dự án vận hành kho đó | Chủ thể, lịch bảo trì, bản Ubuntu và kiến trúc được hỗ trợ |
| PPA | Cá nhân/nhóm xuất bản gói qua Launchpad | Đúng chủ sở hữu, đúng archive và các bản build dành cho máy |

PPA là một hình thức kho bên thứ ba. Dịch vụ lưu trữ/build không biến mọi gói trong đó thành gói thuộc kho chính thức Ubuntu. Một PPA có thể do chính dự án phần mềm vận hành hoặc do người đóng gói độc lập duy trì; phải đọc thông tin của PPA cụ thể. [Khái niệm Personal Package Archives](https://ubuntu.com/docs/launchpad/user/explanation/feature-highlights/personal-package-archives/).

Không phân loại độ phù hợp chỉ bằng vẻ ngoài của URL. Một URL hoạt động và một logo quen thuộc không thay thế danh tính chủ thể, chính sách cập nhật và hỗ trợ bản phát hành.

## 2. Đánh giá tương thích trước khi viết nguồn

“Tương thích” gồm nhiều lớp. Gói có đuôi `.deb` chỉ cho biết định dạng, không nói rằng gói dùng được trên mọi hệ Debian/Ubuntu.

### 2.1. Ghi đúng bản phân phối và tên mã

~~~bash
cat /etc/os-release
apt --version
~~~

Ghi ít nhất `ID`, `VERSION_ID` và `VERSION_CODENAME` nếu có. Nếu đang dùng bản dẫn xuất, ghi cả thông tin liên quan tới bản nền khi được cung cấp; không tự coi tên mã của bản dẫn xuất là suite mà nhà cung cấp hỗ trợ.

Ubuntu và Debian có chung nhiều công cụ nhưng không có nghĩa có thể tráo kho cho nhau. Cũng không dùng kho cho một bản Ubuntu khác chỉ vì số phiên bản “gần nhau”.

Nếu hướng dẫn nhà cung cấp chỉ nêu một danh sách bản được hỗ trợ, hãy đối chiếu đúng danh sách. Không tự thay tên mã trong URL hoặc trường `Suites` để biến “chưa hỗ trợ” thành “đã cấu hình được”.

### 2.2. Kiến trúc Debian khác cách gọi phần cứng

~~~bash
dpkg --print-architecture
dpkg --print-foreign-architectures
uname -m
~~~

`dpkg --print-architecture` cho kiến trúc gói chính mà hệ quản lý gói dùng. `uname -m` mô tả kiến trúc máy/nhân theo cách gọi của nó; các tên như `x86_64` và `amd64` không phải lúc nào dùng thay nhau trong cấu hình kho.

Đối chiếu tài liệu và gói đã xuất bản cho đúng kiến trúc. Việc nhà cung cấp có bản `amd64` không chứng minh có bản `arm64`. Có gói `Architecture: all` cũng không có nghĩa mọi phụ thuộc đi kèm đều độc lập kiến trúc.

Không thêm kiến trúc ngoại chỉ để làm thông báo thiếu gói biến mất. Multiarch là một thay đổi riêng, cần mục đích và đánh giá tương ứng.

### 2.3. Bản build có tồn tại và có phù hợp không?

Đối với kho thật hoặc PPA, cần tìm:

- Gói nhị phân đúng tên có được xuất bản cho suite và kiến trúc cần dùng không?
- Trạng thái build có thành công và phiên bản đã được publish không?
- Bản đó là stable, testing, daily hay một kênh khác?
- Hướng dẫn có yêu cầu thêm kho phụ hoặc thay một nhóm thư viện không?
- Có ghi chú về kernel, driver, runtime, phiên bản cơ sở dữ liệu hoặc cấu hình không?

“Có mã nguồn trên trang dự án” khác với “có gói nhị phân phù hợp trong kho”. Một PPA tồn tại nhưng chưa có gói cho tên mã của bạn vẫn không đáp ứng yêu cầu cài trên máy đó.

### 2.4. Phụ thuộc được giải không đồng nghĩa ứng dụng đã phù hợp

Mô phỏng APT giúp phát hiện thiếu phụ thuộc và kế hoạch thêm/nâng/gỡ gói. Nó không kiểm thử định dạng dữ liệu của ứng dụng, plugin riêng, thiết bị, dịch vụ hay tải công việc thực tế.

Ví dụ giả định: `demo-client` cài được nhưng phiên bản plugin nghiệp vụ chỉ hỗ trợ nhánh cũ. Bộ giải gói có thể không biết ràng buộc nghiệp vụ đó. Cần một phép kiểm tra ứng dụng cụ thể sau cài trong môi trường thử nghiệm.

### 2.5. Vòng đời và cách nhận cập nhật

Một nguồn phù hợp hôm nay vẫn cần được bảo trì sau đó. Ghi rõ:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Người duy trì | Có xác định được chủ thể và kênh thông báo không? |
| Sửa lỗi | Bản vá đến từ đâu, ai chịu trách nhiệm theo dõi? |
| Vòng đời | Nguồn hỗ trợ bản Ubuntu này đến khi nào? |
| Chuyển bản | Khi nâng Ubuntu, có hướng dẫn chuyển/vô hiệu hóa nguồn không? |
| Quay lui | Có phiên bản cũ, bản sao dữ liệu và cách khôi phục đã kiểm chứng không? |

Không dùng ngày đăng gần đây như bằng chứng duy nhất rằng toàn bộ gói được bảo trì. Cũng không thêm nhiều PPA cho cùng một nhu cầu chỉ để tăng cơ hội tìm thấy bản mới: các nguồn có thể đưa ra các phiên bản và nhóm phụ thuộc khác nhau.

## 3. Chuỗi tin cậy: khóa đúng vẫn cần quyết định tin nhà phát hành

APT xác thực metadata kho và dùng chuỗi checksum tới các tệp gói. Kết quả xác thực giúp kiểm tra rằng dữ liệu tương ứng với khóa mà bạn đã cho phép, thay vì chấp nhận dữ liệu bị thay đổi tùy ý trên đường truyền.

Điều đó không phải một cuộc kiểm toán mã nguồn hay bảo đảm gói không có lỗi. Cho phép một kho nghĩa là bạn quyết định tin chủ thể phát hành trong phạm vi đã cấu hình. [Mô hình apt-secure](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

### 3.1. HTTPS và chữ ký có vai trò khác nhau

HTTPS giúp bảo vệ kết nối tới máy chủ theo cơ chế chứng chỉ của TLS. Chữ ký metadata APT liên kết dữ liệu kho với khóa được chấp nhận. Hai lớp này bổ sung nhau.

Một URL bắt đầu bằng `https://` không tự chứng minh khóa ký đúng chủ thể bạn cần. Một khóa có tên giống dự án cũng không đủ để xác minh danh tính; cần đối chiếu fingerprint đầy đủ với thông tin xác thực của nhà phát hành.

### 3.2. Nhận và kiểm tra khóa

Quy trình nên gồm:

1. Bắt đầu từ trang chính thức mà bạn đã xác định của nhà phát hành.
2. Tìm hướng dẫn cho đúng bản phân phối/bản phát hành.
3. Tải khóa từ địa chỉ được công bố.
4. Hiển thị fingerprint đầy đủ và kiểm tra các khóa thực tế trong tệp.
5. Đối chiếu với fingerprint mà nhà phát hành công bố qua kênh đáng tin cậy.
6. Chỉ sau đó đưa khóa vào đường dẫn được nguồn sử dụng.

Ví dụ cú pháp đọc một tệp khóa đã tải:

~~~bash
gpg --show-keys --with-fingerprint --keyid-format long ./vendor-archive-key.asc
~~~

Chạy lệnh này không có nghĩa đã chứng minh khóa thuộc nhà phát hành; nó chỉ cho bạn dữ liệu để đối chiếu. Không chỉ nhìn key ID ngắn, tên người dùng hoặc email. Nếu tệp chứa nhiều khóa, phải hiểu những khóa nào sẽ được chấp nhận; không xác minh một khóa rồi mặc định tin mọi khóa còn lại.

Không có một fingerprint chung dùng cho mọi kho. Bài học không cung cấp một chuỗi giả để người học đối chiếu với kho thật. Nếu chưa xác minh được, ghi “chưa xác minh” và chưa bật nguồn.

### 3.3. Giới hạn khóa bằng Signed-By

Với khóa do người quản trị cục bộ quản lý, có thể đặt trong `/etc/apt/keyrings/` rồi tham chiếu từ nguồn. Khóa được một gói keyring quản lý thường nằm trong `/usr/share/keyrings/`. Đuôi `.asc` dùng cho khóa ASCII-armored, `.gpg` cho khóa không armored theo định dạng được APT hỗ trợ. [Cấu hình khóa APT](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html).

`Signed-By` giúp một nguồn dùng tập khóa xác định để xác thực, thay vì toàn bộ tập khóa tin cậy chung. Tệp và các thư mục cha phải cho phép tiến trình APT đọc/truy cập; khóa công khai không cần quyền ghi cho mọi người.

Điểm rất quan trọng: **`Signed-By` không phải danh sách các tên gói mà kho được phép cung cấp.** Kho được xác thực vẫn có thể công bố gói trùng tên với gói hệ thống. Muốn hiểu lựa chọn gói phải xem chính sách phiên bản và kế hoạch phụ thuộc.

Không dùng cách thêm khóa vào vùng tin cậy chung như một mẫu mặc định cho kho mới. Không thêm `trusted=yes`, bỏ qua xác thực hay cho phép kho không an toàn để xử lý lỗi chữ ký. Lỗi cần được điều tra theo đúng nguồn, khóa và thông báo.

## 4. Đọc cấu hình nguồn trước khi thêm

APT có thể đọc tệp nguồn chính và các tệp trong `/etc/apt/sources.list.d/`. Hai kiểu phổ biến là một dòng với đuôi `.list` và deb822 với đuôi `.sources`. Không đổi đuôi tùy ý rồi giữ nguyên cú pháp bên trong.

### 4.1. Ví dụ deb822 đã vô hiệu hóa

Ví dụ dưới đây chỉ để học cấu trúc, sử dụng miền giả và suite giả định. `Enabled: no` giữ stanza ở trạng thái vô hiệu hóa:

~~~text
Types: deb
URIs: https://packages.vendor.example/ubuntu
Suites: noble
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/vendor-example.asc
Enabled: no
~~~

`noble` và `amd64` là dữ kiện của ví dụ, không phải yêu cầu áp dụng cho mọi máy.

| Trường | Ý nghĩa cần đọc |
|---|---|
| `Types` | `deb` cho gói nhị phân; không cần thêm `deb-src` nếu không có mục đích dùng chỉ mục nguồn |
| `URIs` | Gốc kho theo cấu trúc nhà phát hành công bố |
| `Suites` | Tên suite/codename hoặc đường dẫn đặc biệt theo bố cục kho |
| `Components` | Thành phần trong kho, không mặc định mọi nhà cung cấp đều có cùng tên |
| `Architectures` | Giới hạn kiến trúc chỉ mục cần lấy |
| `Signed-By` | Đường dẫn/tập khóa để xác thực nguồn |
| `Enabled` | `no` để vô hiệu hóa stanza, `yes` hoặc bỏ trường để bật theo cú pháp được hỗ trợ |

Một tệp có thể có nhiều stanza ngăn bằng dòng trống. Không vô hiệu hóa cả tệp chứa nhiều nguồn chỉ vì muốn dừng một stanza. Kiểu deb822 hỗ trợ các trường nhiều giá trị phân tách bằng khoảng trắng; cú pháp khác tùy chọn nhiều giá trị trong kiểu một dòng. [Cú pháp sources.list(5)](https://manpages.debian.org/bookworm/apt/sources.list.5.en.html).

### 4.2. Dạng một dòng tương ứng

Ví dụ minh họa, chưa phải cấu hình để chạy:

~~~text
# deb [arch=amd64 signed-by=/etc/apt/keyrings/vendor-example.asc] https://packages.vendor.example/ubuntu noble main
~~~

Dòng được comment bằng `#` nên không bật nguồn. Với kiểu này, đặt `signed-by=` trong dấu ngoặc vuông sau `deb`. Không viết trường `Enabled: no` riêng bên dưới một dòng `deb` rồi mong nó hoạt động như deb822.

Chỉ dùng một định nghĩa phù hợp cho cùng nguồn. Để cả hai bản minh họa cùng hoạt động có thể tạo nguồn trùng hoặc tùy chọn xung đột.

### 4.3. Không suy diễn cấu trúc kho từ ví dụ

Một số kho dùng suite như `stable`; một số dùng codename Ubuntu; một số có bố cục đường dẫn chính xác với quy tắc khác về suite/component. Vì vậy, lấy `VERSION_CODENAME` tự động điền vào mọi URL là cách triển khai thiếu căn cứ.

Tương tự, không thêm `main` vào mọi kho vì ví dụ có trường đó. Hãy đọc cấu trúc chính thức. Nếu nhà cung cấp dùng một tệp cấu hình riêng hoặc gói keyring, cần xem nó tạo những nguồn, khóa và tùy chọn nào.

## 5. Quy trình thêm một kho nhà cung cấp trên máy thử nghiệm

Đây là quy trình vận hành có điều kiện, không phải chuỗi lệnh cần chạy toàn bộ để đạt bài. Chỉ dùng trên môi trường mà bạn được phép thay đổi và với một kho thực đã được đánh giá. Không dùng miền `.example` trong các bước thật.

### 5.1. Lập hồ sơ trước thay đổi

Trước khi thêm, lưu trong hồ sơ công việc:

- Bản Ubuntu, kiến trúc và thời điểm.
- URL hướng dẫn chính thức cùng ngày kiểm tra.
- Gói mục tiêu và lý do cần nguồn ngoài.
- URI, suite, component, kiến trúc và fingerprint dự kiến.
- Các gói hệ thống có thể bị thay thế.
- Những tệp nguồn/khóa hiện có liên quan.
- Điểm khôi phục hoặc bản sao dữ liệu phù hợp với máy.

Ghi phiên bản gói đang quan tâm:

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
apt-cache policy apt
~~~

`apt` chỉ là gói có sẵn để minh họa câu lệnh. Với công việc thật, bổ sung gói ứng dụng, runtime và thư viện mà bạn cần theo dõi. Không coi một danh sách tên gói là bản sao của dữ liệu ứng dụng.

### 5.2. Đọc cấu hình hiện tại

Xem tệp nguồn chính nếu có và kiểm kê tệp nguồn:

~~~bash
ls -l /etc/apt/sources.list.d/
~~~

Đọc những tệp có liên quan bằng công cụ văn bản. Nếu dùng `grep`, phải nhớ một bản trích các dòng `URIs`/`Suites` chưa đủ thể hiện toàn bộ stanza, đặc biệt `Signed-By` và `Enabled`.

Không chỉnh sửa mọi tệp dưới thư mục nguồn cùng lúc. Xác định một tên tệp riêng cho nguồn mới và bảo đảm không ghi đè cấu hình đã có. Khi tệp được công cụ/gói khác quản lý, phải xem quy trình của công cụ đó trước khi sửa.

### 5.3. Tải khóa về tệp trước, kiểm tra trước khi đặt vào hệ thống

Nếu `curl` và `gpg` đã có, cú pháp tải có thể như sau. Đây vẫn là **mẫu có địa chỉ giả**:

~~~bash
key_url='https://packages.vendor.example/keys/archive.asc'
curl --fail --show-error --location \
  --proto '=https' --proto-redir '=https' \
  --output ./vendor-archive-key.asc "$key_url"
gpg --show-keys --with-fingerprint --keyid-format long ./vendor-archive-key.asc
~~~

Chỉ chạy sau khi thay bằng URL thực đã xác minh, trong thư mục làm việc phù hợp và khi tên tệp đầu ra chưa chứa dữ liệu cần giữ. Nếu tải thất bại, dừng; không dùng lại một tệp cũ có cùng tên rồi nghĩ đó là khóa vừa tải.

Không chạy một script tải từ mạng trực tiếp bằng quyền root chỉ để thêm kho. Tải tệp khóa và đọc nội dung hướng dẫn riêng giúp bạn biết chính xác cấu hình nào sẽ được thêm.

Nếu nhà cung cấp hướng dẫn chuyển khóa armored sang dạng binary, có thể dùng:

~~~bash
gpg --dearmor --output ./vendor-archive-key.gpg ./vendor-archive-key.asc
~~~

Chuyển định dạng không xác minh danh tính khóa. Không đổi đuôi `.asc` thành `.gpg` bằng đổi tên rồi coi như đã chuyển định dạng. Không dùng tệp keybox nội bộ của GnuPG làm keyring APT theo suy đoán.

### 5.4. Đặt đúng tệp khóa đã xác minh

Sau khi xác minh fingerprint và quyết định dùng khóa armored:

~~~bash
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 ./vendor-archive-key.asc /etc/apt/keyrings/vendor-example.asc
~~~

Đường dẫn đích là tên minh họa; dùng tên riêng của kho thực. Trước khi chép, xác nhận đích chưa là khóa khác hoặc do một gói quản lý. Lệnh `install` có thể thay nội dung nếu tên đích đã tồn tại, vì vậy việc chọn đúng đường dẫn là bắt buộc.

Nếu dùng bản binary đã chuyển đúng, chép tệp `.gpg` và tham chiếu chính tệp đó. Không chép cả hai rồi trỏ nguồn tới một tên chưa biết.

### 5.5. Soạn nguồn ở trạng thái chưa bật

Ví dụ mở một tệp mới đã xác nhận không tồn tại:

~~~bash
sudoedit /etc/apt/sources.list.d/vendor-example.sources
~~~

Điền các giá trị thật theo nhà phát hành, giữ `Enabled: no` trong lúc kiểm tra. Đọc lại tệp đã lưu: URI, suite, component, kiến trúc và đường dẫn khóa phải khớp hồ sơ.

Tệp nguồn riêng giúp theo dõi phạm vi thay đổi. Không sửa các nguồn Ubuntu đang hoạt động để trỏ sang máy chủ của một nhà cung cấp ứng dụng.

Khi mọi trường đã được kiểm tra và có thời điểm phù hợp để áp dụng, đổi đúng stanza sang `Enabled: yes`. Đây là thời điểm nguồn có thể tham gia các lần làm mới và quyết định gói; phải tính tới các tiến trình quản lý gói khác trên máy.

### 5.6. Làm mới và kiểm tra toàn bộ kết quả

~~~bash
sudo apt update
update_rc=$?
printf 'apt update exit=%s\n' "$update_rc"
~~~

Đọc cả cảnh báo và lỗi, không chỉ dòng cuối. Xác nhận nguồn mới được lấy đúng URI/suite và không có lỗi xác thực.

`update` làm mới metadata, không tự cài phiên bản mới của gói. Tuy nhiên nó có thể làm thay đổi ứng viên mà một giao dịch tiếp theo chọn. Nếu một chỉ mục tải thất bại và bản cũ được dùng, kết quả truy vấn sau đó phải được ghi với hạn chế đó.

Không xử lý “không có Release file” bằng cách bỏ kiểm tra chữ ký. Đó có thể là URI/suite sai hoặc nguồn không hỗ trợ bản đang dùng. Tương tự, khóa hết hạn cần hướng dẫn xoay khóa đúng chủ thể; không lấy một khóa bất kỳ trên keyserver theo mẩu ID trong lỗi.

## 6. Quy trình riêng cho PPA

PPA trên Launchpad có trang tổng quan của một cá nhân hoặc nhóm, danh sách gói và các bản build. Trước khi thêm, đọc đúng trang của PPA đó: tên hiển thị hoặc tên archive gần giống không đủ để xác định đúng chủ sở hữu.

### 6.1. Kiểm tra trên trang PPA

Ghi:

1. Chủ sở hữu và mục đích của PPA.
2. Các bản Ubuntu có gói được xuất bản.
3. Gói nhị phân và kiến trúc cần dùng.
4. Kênh stable/thử nghiệm/daily nếu có.
5. Các chỉ dẫn đặc biệt, phụ thuộc và khóa ký được công bố.
6. Lịch hoạt động và kênh hỗ trợ.

Một dòng build thành công cho bản Ubuntu khác chưa chứng minh có gói cho máy bạn. Đừng sửa nguồn PPA sang bản cũ hơn hoặc mới hơn để vượt qua lỗi thiếu suite.

### 6.2. Dùng công cụ thêm PPA sau khi đã đánh giá

Nếu `add-apt-repository` có sẵn và hỗ trợ theo phiên bản trên máy, cú pháp điển hình là:

~~~bash
sudo add-apt-repository ppa:example-owner/example-archive
~~~

Đây là tên giả, chỉ minh họa dạng `ppa:CHU_SO_HUU/TEN_ARCHIVE`. Dùng đúng câu lệnh của trang PPA đã xác minh trong công việc thật. Công cụ có thể thêm nguồn, xử lý khóa và làm mới chỉ mục tùy phiên bản/tùy chọn; đọc đầu ra và `man add-apt-repository` thay vì giả định nó chỉ sửa một dòng.

Nếu máy chưa có công cụ, `software-properties-common` thường cung cấp nó trên Ubuntu. Việc cài công cụ cũng là một giao dịch cần đọc kế hoạch; bài thực hành không yêu cầu cài chỉ để chạy một PPA giả. [Hướng dẫn cài từ PPA của Launchpad](https://ubuntu.com/docs/launchpad/user/how-to/packaging/ppa-install/).

Không nhập khẩu khóa thủ công lần nữa chỉ vì hướng dẫn cũ có một bước riêng, khi công cụ đã tạo cơ chế xác thực phù hợp. Đọc cấu hình được sinh ra và kiểm tra khóa đang được tham chiếu.

### 6.3. Thêm PPA chưa phải cài ứng dụng

Sau khi nguồn được thêm và chỉ mục hợp lệ, tiếp tục kiểm tra `apt-cache policy` và mô phỏng như với kho nhà cung cấp. Không nối ngay một `full-upgrade` vào lệnh thêm PPA chỉ để “lấy hết bản mới”.

PPA có thể chứa nhiều gói hơn ứng dụng mục tiêu. Phạm vi thực tế do các gói xuất bản, ưu tiên và phụ thuộc tạo ra, không do ý định ban đầu của người thêm kho.

## 7. Đọc ứng viên và mô phỏng trước khi cài

Giả sử kho thật bạn đã đánh giá cung cấp một gói mục tiêu. Trong các ví dụ sau, `demo-client` chỉ là tên giả.

### 7.1. Xem phiên bản đang cài và các nguồn phiên bản

~~~bash
apt-cache policy demo-client
~~~

Đọc đầu ra đầy đủ:

- `Installed`: phiên bản đã được ghi là đang cài, hoặc không có.
- `Candidate`: ứng viên theo dữ liệu/chính sách hiện có.
- Bảng phiên bản: các phiên bản, mức ưu tiên và nguồn được hiển thị.

Ví dụ giả định:

~~~text
Installed: 1.0
Candidate: 2.0
Version table:
     2.0 500
        500 https://packages.vendor.example/ubuntu noble/main amd64 Packages
 *** 1.0 100
        100 /var/lib/dpkg/status
~~~

Đọc thành câu: đang ghi nhận phiên bản 1.0; ứng viên là 2.0; bản 2.0 được biết từ nguồn hiển thị. Chưa có giao dịch cài 2.0 được chứng minh.

Metadata được cache tại máy có thể cũ; `apt-cache policy` chạy được khi ngoại tuyến không có nghĩa nó vừa xác nhận trạng thái máy chủ. [Cách hoạt động của apt-cache](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

### 7.2. Không chọn nguồn chỉ theo thứ tự tệp

APT không đơn giản lấy “kho thêm sau cùng”. Ưu tiên phiên bản, phiên bản gói, target release, pinning và các chính sách khác có thể tác động lựa chọn.

Nếu hai kho cung cấp các phiên bản khác nhau của cùng tên gói, hãy đọc ứng viên và kế hoạch. Không dùng cách đổi tên tệp thành `00-...` hoặc `99-...` như một phương pháp tổng quát để ép nguồn mong muốn.

Pinning là công cụ điều khiển lựa chọn phiên bản, cần hiểu trường khớp và mức ưu tiên. Nó không làm một gói vốn không tương thích thành tương thích. Bài này không áp một pin có quyền ưu tiên cao cho toàn bộ kho chỉ để hoàn thành cài đặt. [Quy tắc apt_preferences](https://manpages.debian.org/bookworm/apt/apt_preferences.5.en.html).

### 7.3. Mô phỏng đúng yêu cầu cài

~~~bash
sudo apt-get -s install demo-client
~~~

Nếu đã quyết định cần một phiên bản cụ thể và nó có trong metadata:

~~~bash
sudo apt-get -s install 'demo-client=2.0'
~~~

Đây là ví dụ giả về tên/phiên bản. Cố định phiên bản của gói đích không có nghĩa mọi phụ thuộc cũng được lấy từ cùng nguồn; phải đọc kế hoạch của chúng.

Dùng quyền quản trị cho mô phỏng khi được phép giúp công cụ đọc cùng cấu hình với giao dịch thật. Mô phỏng không giữ khóa trạng thái; hoạt động khác có thể thay đổi máy hoặc chỉ mục sau đó. Kết quả là kế hoạch tại thời điểm tính, không bảo đảm tải gói hay script cài sẽ thành công. [Tùy chọn mô phỏng apt-get](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 7.4. Những mục phải đọc trong kế hoạch

| Nhóm | Điều cần xác nhận |
|---|---|
| Gói mục tiêu | Đúng tên, phiên bản, kiến trúc và mục đích |
| Gói mới | Phụ thuộc hoặc dịch vụ nào được thêm? |
| Gói nâng | Có thay runtime/thư viện dùng chung không? |
| Gói gỡ | Mất chức năng nào, có vượt phạm vi ứng dụng không? |
| Hạ phiên bản | Có yêu cầu dữ liệu/cấu hình riêng để quay lui không? |
| Gói giữ lại/xung đột | Nguyên nhân đã xác định hay còn thiếu dữ kiện? |
| Tài nguyên | Tải xuống, thay đổi đĩa và yêu cầu vận hành |
| Kiểm thử | Hành vi nào cần kiểm tra sau cài? |

Nếu mục tiêu chỉ cài một ứng dụng nhưng kế hoạch gỡ môi trường desktop, thay một nhóm thư viện cốt lõi hoặc kéo gói từ suite khác, chưa xác nhận giao dịch. Trở lại kiểm tra đúng phiên bản hướng dẫn, nguồn và phụ thuộc.

Không thêm cờ ép hạ phiên bản, bỏ hold hay bỏ xác thực chỉ để bộ giải cho phép tiếp tục. Mỗi cờ đó làm thay đổi điều kiện bài toán, không chứng minh gói đã phù hợp.

### 7.5. Cài thật là bước tùy thuộc kế hoạch đã chấp nhận

Chỉ khi ứng viên, nguồn và phạm vi đã phù hợp, lệnh thật mới có thể là:

~~~bash
sudo apt install demo-client
~~~

Tên gói giả này không phải yêu cầu cài trong bài. Khi thao tác thật, đọc kế hoạch ngay tại lời nhắc; nó có thể khác mô phỏng trước đó. Không dùng `-y` trong quá trình học để bỏ qua cơ hội xem phần gỡ và nâng.

Sau cài, xác minh phiên bản/trạng thái và kiểm thử chức năng liên quan. Nếu có dịch vụ hoặc thay đổi dữ liệu, thực hiện trong điều kiện bảo trì đã chọn. Cài gói có thể chạy maintainer script; một chữ ký hợp lệ không giới hạn những thay đổi nghiệp vụ của phần mềm.

## 8. Thử nghiệm tương thích cần một tiêu chí cụ thể

Một bản cài thành công là một mốc, chưa phải toàn bộ bài kiểm thử. Chọn phép thử từ nhu cầu thực tế.

Ví dụ với ứng dụng giả `demo-client`:

| Mục cần kiểm | Ví dụ tiêu chí |
|---|---|
| Chạy chương trình | Mở được, hiển thị đúng phiên bản |
| Cấu hình | Đọc được cấu hình thử nghiệm; không tự đổi dữ liệu sản xuất |
| Kết nối | Kết nối được tới dịch vụ thử nghiệm đúng giao thức |
| Plugin | Plugin cần dùng được nạp và thực hiện tác vụ mẫu |
| Dịch vụ | Trạng thái và yêu cầu kiểm tra phù hợp sau cài |
| Quay lui | Khôi phục được dữ liệu thử nghiệm và phiên bản đã dự kiến |

Không dùng dữ liệu duy nhất đang phục vụ công việc làm vật thử cho một phiên bản chưa đánh giá. Máy ảo có snapshot hoặc môi trường thử tách biệt giúp kiểm tra đường quay lui, nhưng snapshot không thay thế chính sách sao lưu của dữ liệu nằm ngoài máy ảo.

Nếu gói có thành phần kernel/driver, cần thêm tương thích nhân đang chạy, quá trình build module và cơ chế khởi động của máy. Những yêu cầu đó không được kiểm chứng chỉ bằng `apt update` hay một bảng phụ thuộc không lỗi.

Đối với nhiều máy, ghi phiên bản đã kiểm thử và nguồn cụ thể. “Đã thêm PPA” không đủ để người khác tái hiện vì nội dung PPA có thể thay đổi theo thời gian.

## 9. Lỗi thường gặp và hướng chẩn đoán

| Thông báo/tình huống | Điều cần kiểm tra | Cách suy luận cần tránh |
|---|---|---|
| Không có Release file | URI, suite, đường dẫn kho và bản được hỗ trợ | Đổi ngẫu nhiên sang bản Ubuntu khác |
| Không có khóa công khai phù hợp | Đúng khóa, fingerprint, đường dẫn `Signed-By`, quyền đọc | Tin một khóa theo key ID ngắn từ nguồn bất kỳ |
| Chữ ký hết hạn hoặc không hợp lệ | Thông báo xoay khóa chính thức, thời gian hệ thống, tính toàn vẹn tệp | Vô hiệu hóa kiểm tra để cài tiếp |
| Xung đột `Signed-By` | Các định nghĩa trùng nguồn nhưng tùy chọn khác nhau | Xóa mọi nguồn để lỗi biến mất |
| Không có gói cho kiến trúc | Kiến trúc chính, giới hạn trong nguồn và bản build đã publish | Thêm multiarch không có kế hoạch |
| Không tìm thấy gói | Tên nhị phân, component, suite, chỉ mục tải được | Cho rằng khóa ký có thể sửa mọi lỗi |
| Phụ thuộc không thỏa | Phiên bản đích, các nguồn liên quan và trạng thái gói | Gọi `full-upgrade` như giải pháp mặc định |
| Cảnh báo nguồn trùng | Định nghĩa bằng công cụ và định nghĩa thủ công có bị lặp không | Bỏ cảnh báo vì vẫn tải được một phần |
| Metadata nguồn đổi thông tin | Chủ thể, codename/suite/origin mới và thông báo phát hành | Chấp nhận mọi thay đổi tự động |

Khi xử lý lỗi, ghi đúng thông báo và các tệp liên quan. Không dùng một script “sửa APT” không rõ nội dung để thay toàn bộ cấu hình. Nếu vấn đề nằm ở nguồn mới, có thể giữ nó ở trạng thái vô hiệu hóa trong khi kiểm tra mà không đụng các nguồn hoạt động khác.

Đặc biệt, không diễn giải “gói chưa được nâng” thành “PPA hỏng”. Hold, pinning, phasing và ràng buộc phụ thuộc có thể tạo kết quả khác; cần bằng chứng cụ thể.

## 10. Dừng dùng nguồn và hoàn tác gói là hai việc khác nhau

### 10.1. Vô hiệu hóa nguồn

Với deb822, đổi đúng stanza:

~~~text
Enabled: no
~~~

Với nguồn một dòng, comment đúng dòng. Sau đó làm mới chỉ mục và kiểm tra kết quả:

~~~bash
sudo apt update
apt-cache policy demo-client
~~~

Không mặc định tên tệp hoặc đường dẫn được sinh bởi `add-apt-repository` luôn giống một hướng dẫn cũ; xác định tệp thực tế trên máy.

Công cụ thêm PPA thường có tùy chọn gỡ nguồn tương ứng, nhưng phải đọc `--help`/man của bản đang dùng và đúng tham chiếu PPA. “Gỡ nguồn” không được mô tả như đã gỡ/hạ mọi gói từng lấy từ đó.

### 10.2. Gói đã cài có thể vẫn còn nguyên phiên bản

Sau khi tắt nguồn, một gói đã cài từ nguồn đó có thể vẫn ở phiên bản đang có. Phiên bản trong kho Ubuntu có thể thấp hơn; APT không tự hoàn tác mọi thứ chỉ vì nguồn biến mất.

Ví dụ giả định:

| Thời điểm | Nguồn bên ngoài | Gói đã cài |
|---|---|---|
| Trước cài | Bật | 1.0 |
| Sau cài bản ngoài | Bật | 2.0 |
| Sau tắt nguồn | Tắt | Vẫn có thể là 2.0 |

Đây là lý do cần ghi trạng thái trước thay đổi và có phương án quay lui. Nếu đã nâng nhiều phụ thuộc, hoàn tác không còn là thao tác với duy nhất gói ứng dụng.

### 10.3. Hạ gói không tự khôi phục dữ liệu ứng dụng

Một bản mới có thể đổi schema dữ liệu hoặc định dạng cấu hình. Cài lại binary cũ chưa bảo đảm bản cũ đọc được dữ liệu sau chuyển đổi.

Kế hoạch hoàn tác phải xét cả gói, cấu hình và dữ liệu. Nếu cần hạ phiên bản, phải xác định các phiên bản còn có sẵn, phụ thuộc tương ứng, mô phỏng và kiểm thử; không thêm `--allow-downgrades` như một bước chung cho mọi máy.

`ppa-purge` là công cụ có thể hỗ trợ một số quy trình quay về phiên bản phân phối khi dừng PPA. Nó có thể tạo thay đổi đáng kể và phụ thuộc vào trạng thái nguồn/gói; không phải bản sao lưu hay nút hoàn tác mọi dữ liệu. Không chạy trong bài thực hành chỉ để “dọn sạch” mà chưa đọc kế hoạch.

### 10.4. Chỉ xóa khóa khi không còn nguồn nào cần

Một khóa có thể được nhiều stanza hoặc công cụ quản lý dùng chung. Chỉ xóa khi đã xác nhận không còn tham chiếu cần thiết và hiểu ai quản lý tệp.

Nếu khóa thuộc một gói keyring, không xóa thủ công mà bỏ qua cơ chế của gói đó. Nếu là khóa cục bộ riêng, giữ dấu vết thay đổi để biết đã dừng dùng khóa nào, khi nào và vì sao. Không dọn bằng mẫu rộng khớp tất cả khóa.

## 11. Thực hành: đánh giá một cấu hình trước khi bật

Phần này dùng miền giả và một stanza vô hiệu hóa trong thư mục tạm. Không chép tệp thực hành vào `/etc/apt`, không thêm PPA thật và không cài gói mục tiêu giả.

### 11.1. Kết quả cần nộp

Nộp:

- Bản phân phối, tên mã và kiến trúc máy quan sát.
- Bảng đánh giá một nguồn giả định.
- Tệp nguồn ở dạng văn bản, có `Enabled: no`.
- Nhận xét về những điều chưa đủ dữ kiện để cho phép dùng nguồn.
- Các lệnh sẽ dùng để kiểm tra sau khi nguồn thật được xác minh, nhưng không chạy chúng với miền giả.

### 11.2. Bước 1 — Ghi ngữ cảnh thực tế

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
cat /etc/os-release
dpkg --print-architecture
dpkg --print-foreign-architectures
apt --version
~~~

Không tự thay đổi máy để khớp dữ kiện nguồn giả. Nếu máy là bản dẫn xuất hoặc container, ghi rõ. Trong báo cáo, phân biệt dữ kiện thực tế của máy với dữ kiện giả của tình huống tiếp theo.

### 11.3. Bước 2 — Đọc tình huống nguồn giả định

Giả sử một nhà cung cấp giả có mô tả:

~~~text
Sản phẩm: demo-client
Loại nguồn: kho của nhà cung cấp, không phải PPA
URI: https://packages.vendor.example/ubuntu
Suite được công bố trong tình huống: noble
Component: main
Kiến trúc có gói: amd64
Kênh: stable
Khóa: tệp ASCII-armored
Đường dẫn khóa dự kiến: /etc/apt/keyrings/vendor-example.asc
Fingerprint: chưa được cung cấp
Tuyên bố tương thích plugin nghiệp vụ: chưa có
~~~

Đây là dữ kiện trên giấy, không phải thông tin về một nhà cung cấp có thật.

Điền bảng:

| Mục | Dữ kiện tình huống | Dữ kiện máy quan sát | Kết luận |
|---|---|---|---|
| Bản phân phối | Ubuntu | ... | Khớp/chưa khớp/chưa rõ |
| Suite | noble | ... | ... |
| Kiến trúc | amd64 | ... | ... |
| Khóa/fingerprint | Chưa đủ | Không suy từ máy | Chưa xác minh |
| Plugin cần dùng | Chưa có tuyên bố | ... | Chưa đánh giá |
| Nguồn thực đang hoạt động | Không có, miền giả | Không áp dụng | Không bật |

Nếu máy không phải `noble/amd64`, kết quả là không khớp dữ kiện hỗ trợ của tình huống. Không sửa tên mã giả định để che sự khác nhau. Ngay cả nếu máy khớp hai trường đó, vẫn chưa đủ điều kiện tin khóa hay xác nhận plugin.

### 11.4. Bước 3 — Soạn tệp ngoài cấu hình hệ thống

Tạo thư mục tạm trong Bash:

~~~bash
lab_dir=$(mktemp -d /tmp/apt-source-lab.XXXXXXXX)
~~~

Chỉ tiếp tục nếu lệnh thành công và đường dẫn thư mục mới đã được xác nhận:

~~~bash
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"
~~~

Nếu tạo thư mục thất bại, dừng phần ghi tệp. Không dùng một thư mục hệ thống có sẵn để thay thế.

Soạn đúng dữ kiện tình huống bằng heredoc có dấu nháy ở delimiter:

~~~bash
cat > "$lab_dir/vendor-example.sources" <<'EOF'
Types: deb
URIs: https://packages.vendor.example/ubuntu
Suites: noble
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/vendor-example.asc
Enabled: no
EOF
cat "$lab_dir/vendor-example.sources"
~~~

Tệp nằm trong thư mục tạm; APT mặc định không đọc nó như một nguồn hệ thống. Tệp khóa được tham chiếu cũng chưa được tạo. Đây là bản nháp để đánh giá, không phải một nguồn đã xác minh.

Heredoc được quote giúp shell không tự mở rộng biến trong nội dung. Không thay bằng đoạn tải hoặc thực thi script từ mạng.

### 11.5. Bước 4 — Kiểm tra từng trường

Đọc lại văn bản và trả lời:

1. Đuôi `.sources` có đi với cú pháp deb822 không?
2. Suite có đúng dữ kiện tình huống, dù có thể không khớp máy thật không?
3. Đuôi khóa có phù hợp dữ kiện “ASCII-armored” không?
4. Nguồn có được bật không?
5. `Signed-By` có tự chứng minh fingerprint đúng không?
6. Có thể dùng stanza này để khẳng định nhà cung cấp không thay thế thư viện hệ thống không?

Không chạy `apt update` với miền giả để “xem lỗi gì”. Lỗi kết nối tới một ví dụ không cung cấp bằng chứng về khả năng tương thích của phần mềm thật.

### 11.6. Bước 5 — Ghi kế hoạch kiểm tra cho một nguồn thật

Viết ra, không chạy với các tên giả:

~~~text
Trước khi bật:
- Xác minh đúng nhà phát hành và URL hướng dẫn.
- Đối chiếu bản phân phối/suite/kiến trúc.
- Kiểm tra fingerprint đầy đủ.
- Xác nhận đường dẫn nguồn/khóa không ghi đè dữ liệu hiện có.
- Xác định gói và dữ liệu cần kiểm thử.

Sau khi bật trên máy thử được phép:
- apt update và đọc mã thoát/cảnh báo.
- apt-cache policy <gói mục tiêu>.
- apt-cache policy <các phụ thuộc quan trọng>.
- apt-get -s install <gói mục tiêu>.
- Đánh giá toàn bộ phần thêm/nâng/gỡ.
- Kiểm thử ứng dụng nếu kế hoạch cài thật được chấp nhận.
~~~

Thay “kiểm thử ứng dụng” bằng một tác vụ cụ thể theo nhu cầu của bạn. Ví dụ “mở được tài liệu mẫu và dùng được plugin X” có giá trị hơn “chạy ổn”.

### 11.7. Bước 6 — Kết luận và dọn tệp thực hành

Một kết luận phù hợp:

> Đã soạn một stanza deb822 vô hiệu hóa ngoài cấu hình APT. Dữ kiện suite/kiến trúc có kết quả đối chiếu .... Chưa có fingerprint và chưa có bằng chứng tương thích plugin; chưa thể bật nguồn. Không thêm kho thật và không thay đổi gói.

Sau khi đã lưu kết quả cần nộp, dọn đúng tệp/thư mục vừa tạo trong cùng phiên Bash:

~~~bash
rm -- "$lab_dir/vendor-example.sources"
rmdir -- "$lab_dir"
~~~

Không dùng xóa đệ quy và không thay biến bằng mẫu rộng. Nếu mất giá trị biến hoặc thư mục có thêm dữ liệu, kiểm tra lại trước khi dọn.

## 12. Mẫu hồ sơ cho một lần thêm nguồn thật

Khi thực hiện công việc thật trên máy thử hoặc máy được quản trị, có thể dùng mẫu sau:

~~~text
Mục đích:
Máy / môi trường:
Thời điểm:
Bản phân phối / phiên bản / tên mã:
Kiến trúc gói:

Nhà phát hành:
URL hướng dẫn chính thức:
Ngày kiểm tra hướng dẫn:
Kho nhà cung cấp hay PPA:
URI hoặc tham chiếu PPA:
Suite / component / kiến trúc:
Kênh phát hành:
Gói mục tiêu:

Khóa:
- Nơi tải:
- Fingerprint đối chiếu:
- Kênh xác nhận fingerprint:
- Đường dẫn / định dạng:
- Các nguồn tham chiếu khóa:

Trước thay đổi:
- Các phiên bản liên quan:
- Tệp nguồn/khóa liên quan:
- Dữ liệu/cấu hình cần khôi phục:
- Cách quay lui đã kiểm chứng:

Sau khi bật:
- Kết quả update, mã thoát, cảnh báo:
- Candidate và nguồn phiên bản:
- Kế hoạch thêm / nâng / gỡ:
- Khác biệt ngoài phạm vi dự kiến:

Kiểm thử:
- Tác vụ và tiêu chí:
- Kết quả:
- Điều chưa xác nhận:

Trạng thái cuối:
- Nguồn bật hay tắt:
- Gói đã cài/thay đổi:
- Theo dõi bản vá bằng cách nào:
- Người/quy trình chịu trách nhiệm:
~~~

Không đưa token, mật khẩu hoặc URL chứa thông tin xác thực vào một báo cáo chia sẻ công khai. Với kho riêng, dùng cơ chế xác thực phù hợp của môi trường và chỉ ghi thông tin cần để người được phép tái hiện.

## 13. Bài tập tự kiểm tra

Các tình huống độc lập. Không gộp dữ kiện hoặc thay đổi máy để tái tạo đề.

### Bài 1 — Đúng định dạng chưa đủ tương thích

Máy quan sát là Ubuntu `noble`, kiến trúc `arm64`. Kho giả chỉ có `noble/amd64`. Khóa ký đã đối chiếu đúng fingerprint.

a. Chữ ký đúng có giải quyết khác biệt kiến trúc không?

b. Nên chọn kết luận nào: “cài được”, “chưa phù hợp dữ kiện hỗ trợ” hay “chắc chắn mã độc”?

c. Có nên tự thêm kiến trúc ngoại chỉ để tiếp tục bài không?

### Bài 2 — Tên mã chưa được hỗ trợ

Máy dùng suite A. Trang PPA chỉ có gói cho suite B. Một hướng dẫn trên diễn đàn đề nghị thay A bằng B trong tệp nguồn.

a. Vì sao cách này không phải bằng chứng tương thích?

b. Cần hỏi hoặc kiểm tra gì trước khi dùng?

c. Nếu chưa có gói cho A, kết quả đánh giá hợp lệ là gì?

### Bài 3 — Signed-By có phạm vi nào?

Một nguồn dùng `Signed-By` trỏ tới khóa riêng đã xác minh. Nguồn cung cấp ứng dụng đích và một thư viện trùng tên với thư viện Ubuntu.

a. `Signed-By` có ngăn nguồn cung cấp thư viện đó không?

b. Cần xem hai loại đầu ra nào để hiểu thư viện có thể bị thay trong giao dịch?

c. Vì sao “khóa riêng nên kho chỉ tác động ứng dụng riêng” là nhận định sai?

### Bài 4 — Có chữ ký nhưng thiếu đánh giá người phát hành

Bạn tải khóa từ chính kho cần thêm. Tên khóa giống tên ứng dụng, nhưng chưa có fingerprint được đối chiếu với thông tin chính thức đã xác định.

a. Việc `gpg --show-keys` hiển thị khóa có tự chứng minh danh tính không?

b. Thiếu bước gì?

c. Có nên bật nguồn trước rồi kiểm tra danh tính sau không?

### Bài 5 — Mô phỏng có thay đổi ngoài dự kiến

Mục đích là cài `demo-client`. Mô phỏng đề xuất thêm ứng dụng, nâng ba thư viện dùng chung và gỡ một gói đang phục vụ công việc.

a. Mục tiêu “chỉ cài một ứng dụng” có bảo đảm kế hoạch chỉ đổi một gói không?

b. Cần làm gì trước lời nhắc xác nhận?

c. Mô phỏng không báo xung đột có thay thế kiểm thử plugin nghiệp vụ không?

### Bài 6 — Tắt nguồn không hạ gói

Máy ban đầu có `demo-client` 1.0. Sau khi dùng kho ngoài, máy có 2.0. Người quản trị đổi nguồn thành `Enabled: no` và làm mới chỉ mục.

a. Có đủ cơ sở nói máy đã trở về 1.0 không?

b. Cần truy vấn gì?

c. Nếu định quay về 1.0, dữ liệu ứng dụng có cần được xét không?

### Bài 7 — Nguồn trùng và lỗi Signed-By

Một nguồn được thêm bằng công cụ, sau đó người dùng thêm thủ công cùng URI/suite với đường dẫn khóa khác. `apt update` báo tùy chọn `Signed-By` xung đột.

a. Có nên tắt xác thực để hai định nghĩa cùng chạy không?

b. Bằng chứng nào cần thu thập?

c. Phạm vi sửa hợp lý là gì?

### Bài 8 — Mốc bằng chứng

Ghép mỗi quan sát với điều nó thực sự hỗ trợ:

1. `apt update` tải metadata nguồn mới không có cảnh báo.
2. `apt-cache policy` cho ứng viên từ kho mới.
3. `apt-get -s install` in kế hoạch không có lỗi bộ giải.
4. Kiểm thử ứng dụng hoàn thành tác vụ mẫu.

Các kết luận:

A. Theo metadata/chính sách hiện có, phiên bản đó đang là ứng viên.

B. Tác vụ đã chọn hoạt động trong môi trường kiểm thử tại thời điểm kiểm tra.

C. Chưa thấy lỗi lấy/xác thực metadata trong lần chạy đã ghi.

D. Bộ giải tính được kế hoạch cho yêu cầu từ trạng thái đang có.

Giải thích vì sao không quan sát đơn lẻ nào là cam kết mọi lần nâng cấp tương lai đều tương thích.

## 14. Hướng dẫn đáp án

### Bài 1

a. Không. Xác thực nguồn và kiến trúc gói là hai điều kiện khác nhau.

b. “Chưa phù hợp dữ kiện hỗ trợ”. Đề không cung cấp gói `arm64`. Không có căn cứ suy ra mã độc chỉ từ khác biệt kiến trúc.

c. Không trong bài này. Multiarch cần đánh giá riêng và không tự bảo đảm một ứng dụng cho kiến trúc khác chạy đúng trên máy.

### Bài 2

a. Bản build cho suite B có thể phụ thuộc vào thư viện, ABI hoặc chính sách gói khác. Đổi chuỗi trong cấu hình chỉ đổi nơi APT tìm metadata; không chuyển đổi bản build thành bản cho A.

b. Kiểm tra hướng dẫn chính thức, bản build cho A và tuyên bố hỗ trợ của người duy trì. Nếu có phương án khác được nhà phát hành hỗ trợ, đánh giá phương án đó trên môi trường thử.

c. Ghi rằng chưa có đường cài được hỗ trợ theo dữ kiện đã xác minh. Hoàn thành đánh giá không có nghĩa phải cài bằng mọi cách.

### Bài 3

a. Không. `Signed-By` giới hạn khóa dùng để xác thực nguồn, không giới hạn danh sách tên gói mà nguồn có thể xuất bản.

b. Xem `apt-cache policy` cho thư viện và đầu ra mô phỏng yêu cầu cài đầy đủ.

c. Cùng tên gói có thể xuất hiện ở nhiều nguồn; lựa chọn phiên bản và phụ thuộc mới quyết định kế hoạch. Không suy phạm vi gói từ phạm vi khóa.

### Bài 4

a. Không. Lệnh hiển thị dữ liệu khóa, chưa xác minh mối liên hệ với chủ thể.

b. Xác định đúng nhà phát hành và đối chiếu fingerprint đầy đủ với thông tin được công bố qua kênh đáng tin cậy. Chỉ so tên hoặc key ID ngắn là chưa đủ.

c. Chưa bật. Thêm lòng tin trước rồi mới kiểm tra đi ngược mục đích của bước xác minh.

### Bài 5

a. Không. Một yêu cầu cài có thể kéo theo cả nhóm phụ thuộc.

b. Đọc tên/phiên bản/nguồn của các thư viện, tên gói bị gỡ và chức năng bị ảnh hưởng. Nếu vượt phạm vi, chưa xác nhận; kiểm tra lựa chọn phiên bản và cấu hình nguồn.

c. Không. Bộ giải không biết mọi yêu cầu nghiệp vụ hoặc ràng buộc plugin ngoài metadata. Cần tác vụ kiểm thử cụ thể.

### Bài 6

a. Chưa đủ. Gói 2.0 có thể vẫn được cài sau khi nguồn bị tắt.

b. Xem phiên bản/trạng thái với `dpkg-query -W` và chính sách phiên bản hiện có với `apt-cache policy`.

c. Có. Hạ binary không tự hoàn tác migration dữ liệu hay cấu hình. Phải có phương án khôi phục phù hợp và kiểm chứng.

### Bài 7

a. Không. Lỗi do định nghĩa nguồn cần được giải quyết ở cấu hình, không bằng bỏ xác thực.

b. Ghi các tệp/stanza cùng URI/suite, giá trị `Signed-By`, nguồn tạo mỗi tệp và khóa đang có.

c. Sửa đúng các định nghĩa trùng để còn cấu hình có chủ đích theo hướng dẫn đã xác minh. Giữ nguyên các nguồn khác và không xóa mọi khóa theo mẫu rộng.

### Bài 8

| Quan sát | Kết luận tương ứng |
|---|---|
| 1 | C |
| 2 | A |
| 3 | D |
| 4 | B |

Nội dung kho, trạng thái máy, phụ thuộc và ứng dụng có thể đổi. Một tác vụ mẫu cũng chỉ kiểm tra phạm vi đã định, không bao phủ mọi hành vi tương lai.

### Tự đối chiếu thực hành chính

- Tệp `.sources` đi với các trường deb822.
- `Suites: noble` giữ đúng dữ kiện giả; nếu máy khác, phải ghi không khớp.
- Tệp armored dùng đuôi `.asc` theo dữ kiện.
- `Enabled: no` giữ nguồn ở trạng thái vô hiệu hóa.
- `Signed-By` chỉ chỉ định cơ chế/khóa xác thực; không tạo fingerprint còn thiếu.
- Không có dữ kiện chứng minh kho chỉ cung cấp ứng dụng đích.
- Không có cơ sở bật một miền giả, chưa có fingerprint và chưa đánh giá plugin.

Bạn hoàn thành bài khi biết khi nào có thể tiến tới bước tiếp theo và khi nào phải ghi “chưa đủ dữ kiện”. Kết quả quan trọng là một cấu hình có nguồn gốc rõ, kế hoạch gói được hiểu và phép kiểm thử phù hợp với công việc của máy.

