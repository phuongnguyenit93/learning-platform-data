# Kiểm tra YAML và cấu hình sinh ra bằng netplan generate

Một file Netplan nhìn có vẻ đúng vẫn có thể sai kiểu dữ liệu, dùng thuộc tính không được phiên bản hiện tại hỗ trợ hoặc tạo cấu hình khác với ý định. `netplan generate` giúp đi xa hơn việc nhìn dấu cách: nó đọc khai báo Netplan và sinh cấu hình cho backend được chọn.

Kết quả thành công của bước sinh là một mốc kiểm tra trước khi triển khai. Nó chưa xác nhận card mạng đã được chọn đúng, địa chỉ không trùng, gateway có thể liên lạc hay DNS hoạt động.

Bài học dùng Ubuntu làm môi trường thực hành và tập trung vào công việc của người quản trị Linux: biết chính xác đầu vào nào được đọc, hiểu lỗi ở lớp nào, xem file backend sinh ra và ghi lại giới hạn của kết luận. Phần lab chính sử dụng một thư mục gốc riêng. Không yêu cầu áp dụng cấu hình lên mạng đang phục vụ phiên làm việc.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt YAML hợp lệ, khai báo Netplan hợp lệ và mạng thực tế hoạt động đúng.
- Xác định tập file đầu vào thay vì chỉ kiểm tra file vừa mở.
- Chạy `netplan generate` với đầu ra chẩn đoán và ghi đúng mã thoát.
- Đọc các file sinh cho networkd hoặc NetworkManager để đối chiếu ý định.
- Dùng `--root-dir` trong môi trường hỗ trợ để kiểm tra một bộ cấu hình lab.
- Phân loại lỗi cú pháp, schema, hợp nhất, renderer và lỗi vận hành.
- Viết kết luận có bằng chứng, không coi “lệnh không báo lỗi” là nghiệm thu toàn bộ mạng.

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24` và tên interface trong ví dụ là dữ kiện minh họa. Không chép chúng vào cấu hình máy đang dùng.

## 1. Ba lớp cần kiểm tra trước khi nói cấu hình đúng

Hãy xem Netplan như một chuỗi chuyển đổi:

```text
Các file YAML nguồn
        |
        v
Phân tích cú pháp + kiểu/cấu trúc Netplan + hợp nhất
        |
        v
Sinh cấu hình cho renderer được chọn
        |
        v
Backend nạp cấu hình và tác động lên thiết bị
        |
        v
Địa chỉ, route, DNS và dịch vụ thực tế
```

Bài này đi sâu vào ba dòng đầu. Các dòng sau cần quy trình triển khai và kiểm chứng riêng.

### Lớp A: Văn bản có biểu diễn YAML hợp lệ không?

Một parser YAML xem được cấu trúc mapping, sequence và scalar hay không? Ví dụ thiếu dấu đóng ngoặc trong danh sách có thể khiến parser không đọc tiếp được.

Trình tô màu của editor hữu ích để phát hiện nhanh một số bất thường, nhưng không phải chứng nhận rằng Netplan hiểu đúng tài liệu.

### Lớp B: Cấu trúc ấy có hợp lệ đối với Netplan không?

YAML là định dạng dữ liệu chung. Nó không tự biết `dhcp4` là khóa Netplan hay `addresses` phải chứa dữ liệu theo dạng nào.

Một tài liệu có thể là YAML hợp lệ nhưng sai đối với Netplan:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp44: true
```

`dhcp44` là lỗi gõ khóa trong ví dụ này. Một parser YAML chung vẫn có thể đọc nó như một cặp khóa–giá trị bình thường. Cần bộ đọc Netplan để biết khóa đó không thuộc khai báo mong muốn.

### Lớp C: Cấu hình được sinh có diễn đạt đúng ý định không?

Ngay cả khi Netplan chấp nhận đầu vào, người quản trị vẫn cần đối chiếu:

| Ý định | Điều cần tìm trong kết quả |
|---|---|
| Cấu hình đúng NIC | Match/name/MAC và ID liên quan |
| Chỉ dùng địa chỉ tĩnh trong ca lab | Địa chỉ, DHCP và các cơ chế tự động đã khai báo |
| Có default route dự kiến | Đích, gateway, metric, table nếu có |
| Dùng DNS đã chọn | DNS server và search/routing domain phù hợp |
| Giao cho đúng backend | File và cấu trúc của renderer dự kiến |
| Một thành viên của bridge | Quan hệ master/member đúng |

Ví dụ, `enp1s9` có thể là một tên hợp lệ trong khai báo nhưng không phải NIC bạn định cấu hình. Việc sinh file không chứng minh vai trò của nó.

### Bảng giới hạn của từng phép kiểm tra

| Phép kiểm tra | Có thể giúp xác nhận | Không tự xác nhận |
|---|---|---|
| Editor/YAML linter | Một số lỗi văn bản và kiểu trình bày | Schema Netplan, backend, kết nối |
| `netplan get` | Góc nhìn khai báo đã hợp nhất | Cấu hình đã được áp dụng |
| `netplan generate` | Đầu vào được công cụ xử lý và sinh backend theo khả năng phiên bản | Kết nối, IP không trùng, đúng VLAN |
| Đọc file backend | Bản dịch cụ thể của ý định | Backend đã nạp file đó |
| Đọc runtime sau triển khai | Trạng thái địa chỉ/route/link hiện tại | Toàn bộ dịch vụ đầu cuối đều đúng |

Không có một dòng lệnh duy nhất thay thế cả bảng.

## 2. netplan generate làm gì?

Trong phiên quản trị thông thường trên hệ thống đã khởi động, `netplan generate` chuyển YAML thành cấu hình dành cho networkd hoặc NetworkManager; lệnh không thực hiện bước apply cấu hình đó. Tuy nhiên, nó **có ghi file sinh**, vì vậy không nên mô tả là lệnh chỉ đọc. [Tài liệu netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Dạng lệnh cơ bản:

```bash
sudo netplan generate
```

Dạng có thông tin chẩn đoán:

```bash
sudo netplan --debug generate
```

`--debug` giúp nhìn thêm quá trình xử lý. Nó không nâng cấu hình sai thành đúng và không tự kiểm tra đường mạng đầu cuối.

### Không dùng generate thay cho apply hoặc try

Ba hành động có mục đích khác nhau:

| Hành động | Mục đích trong quy trình |
|---|---|
| `generate` | Sinh cấu hình backend để kiểm tra và chuẩn bị |
| `apply` | Triển khai khai báo tới hệ thống đang chạy |
| `try` | Thử áp dụng với cơ chế xác nhận/khôi phục của công cụ |

Đừng chạy tiếp `apply` hoặc `try` chỉ để làm bài kiểm tra file. Hai lệnh đó có thể thay đổi mạng đang hoạt động.

Nếu sau generate, `ip addr` vẫn chưa có IP mới, điều này phù hợp với việc bạn mới hoàn thành bước sinh. Không cần sửa lại YAML chỉ vì đã nhầm kỳ vọng về giai đoạn.

### Ràng buộc về bối cảnh thực thi

Bài này giả định CLI Netplan của gói Ubuntu được chạy trong phiên quản trị bình thường, không ở giai đoạn early boot và không chạy bên trong một quy trình orchestration đang thay mạng.

Tài liệu hiện hành mô tả ngoại lệ trong giai đoạn systemd đang khởi tạo đối với tính năng sinh đúng thời điểm. Do đó câu “generate không áp dụng” phải được hiểu trong bối cảnh CLI thông thường của bài, không dùng làm bảo đảm cho mọi luồng khởi động hoặc wrapper. [Tham chiếu bối cảnh thực thi generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

### Không gọi trực tiếp generator để thay thế phép kiểm tra CLI

Netplan cũng có generator được gọi lúc boot. Tài liệu giải thích luồng systemd generator có thể bỏ qua lỗi phân tích theo mặc định, khác với việc dùng CLI để phát hiện và sửa lỗi. Có file đầu ra sau boot không chứng minh toàn bộ YAML đã hợp lệ. [Giải thích Netplan Generator](https://netplan.readthedocs.io/en/stable/generator/).

Trong bài, dùng giao diện `netplan generate` được hỗ trợ. Không tìm cách ép bỏ qua lỗi để có file đầu ra.

## 3. Chốt phiên bản và phạm vi trước khi kiểm tra

Một câu trả lời kỹ thuật phải gắn với phiên bản công cụ và bộ đầu vào. “Máy A generate được” không chứng minh máy B cũng có đủ tính năng.

Các lệnh đọc thông tin hữu ích trên Ubuntu dùng gói Debian:

```bash
command -v netplan
dpkg-query -W -f='${Package} ${Version}\n' netplan.io
netplan generate --help
netplan get --help
```

Nếu cài bằng một cơ chế khác, ghi lại cơ chế và phiên bản tương ứng. Không mặc định tên lệnh `netplan --version` tồn tại trên mọi bản Netplan.

Xem trợ giúp cục bộ để xác nhận `--root-dir` và cú pháp đang được hỗ trợ trước phần lab. Tài liệu web có thể mô tả phiên bản mới hơn bản Ubuntu LTS của bạn.

### Xác định renderer theo khai báo thực tế

Netplan có thể giao các thiết bị cho networkd hoặc NetworkManager. Cần đọc renderer ở đúng phạm vi cấu hình có hiệu lực, không đoán chỉ từ việc máy có giao diện desktop.

Một máy có thể chứa cả hai bộ công cụ. Việc lệnh `nmcli` tồn tại không tự chứng minh NIC của ca lab phải sinh profile NetworkManager.

Trong báo cáo, ghi renderer theo từng định nghĩa liên quan nếu cấu hình có sự phân chia. Việc đọc output phải theo backend của đối tượng đích.

### Tách kiểm tra bộ nguồn thật và kiểm tra một đề xuất

Có hai câu hỏi khác nhau:

1. Bộ cấu hình hiện đang nằm trên máy có xử lý được không?
2. Bộ cấu hình đề xuất trong lab có xử lý và sinh đúng ý định không?

Phần lab dùng thư mục gốc riêng trả lời câu thứ hai. Nó không tự kiểm tra mọi file còn lại ở root thật của máy. Ngược lại, chạy generate ở root thật sẽ đọc tập cấu hình thật, không chỉ đoạn YAML bạn đang nghĩ tới.

Phải ghi rõ phạm vi trong kết luận để tránh dùng kết quả của một lab nhỏ làm chứng nhận cho cả hệ thống.


## 4. Kiểm tra đúng bộ file đầu vào

Một lỗi rất thường gặp là sửa `/etc/netplan/90-local.yaml` rồi chỉ đọc lại file đó. Netplan có thể còn đọc cấu hình từ các vị trí khác.

### Vị trí và thứ tự cần biết

Tập cấu hình thông thường gồm các file `*.yaml` trong:

```text
/lib/netplan/
/etc/netplan/
/run/netplan/
```

Với cùng tên file, ưu tiên lần lượt từ `/run`, `/etc` rồi `/lib`; file ở vị trí ưu tiên hơn che toàn bộ file cùng tên bên dưới. Với các tên khác nhau, thứ tự tên theo từ điển quyết định thứ tự xử lý, không phải cứ ở `/run` là mọi nội dung đều thắng. [Quy tắc nhiều file của Netplan](https://netplan.readthedocs.io/en/stable/netplan-generate/#handling-multiple-files).

Khi kiểm tra máy thật, chỉ đọc trong phạm vi được cấp quyền:

```bash
sudo find /lib/netplan /etc/netplan /run/netplan \
  -maxdepth 1 -type f -name '*.yaml' -print
```

Nếu một thư mục không tồn tại, `find` có thể báo lỗi cho đường dẫn đó. Ghi nhận điều này; không tạo file hay thư mục cấu hình thật chỉ để làm danh sách trông giống ví dụ.

Danh sách này phục vụ kiểm kê. Nó không thay thế chính bộ nạp Netplan khi cần xác định hiệu lực.

### Hai tình huống độc lập về thứ tự

**Tình huống 1: Cùng tên.**

```text
/etc/netplan/50-site.yaml
/run/netplan/50-site.yaml
```

File ở `/run` che file cùng tên ở `/etc`. Không xem đây là phép ghép từng khóa của hai file cùng tên đó.

**Tình huống 2: Khác tên.**

```text
/run/netplan/10-base.yaml
/etc/netplan/90-local.yaml
```

Hai tên khác nhau tham gia xử lý theo thứ tự tên. Trong ví dụ, `90-local.yaml` được xét sau `10-base.yaml`. Muốn biết kết quả, cần xét loại giá trị và dữ liệu cụ thể, không suy luận chỉ theo tên thư mục.

### Scalar, sequence và mapping không hợp nhất giống nhau

Trong cách hợp nhất được Netplan mô tả, scalar/boolean mới thay giá trị cũ, sequence được nối, mapping được xét theo từng phần tử. [Tham chiếu cách hợp nhất Netplan](https://netplan.readthedocs.io/en/stable/netplan-generate/#handling-multiple-files).

Ví dụ tự tạo dưới đây dùng hai file tên khác nhau cùng khai báo một interface:

```yaml
# 10-base.yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: true
      addresses:
        - 192.0.2.10/24
```

```yaml
# 90-extra.yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.11/24
```

Điểm cần kiểm tra:

- `dhcp4` là giá trị đơn: khai báo về sau yêu cầu `false`.
- `addresses` là danh sách: đừng mặc định địa chỉ ở file sau làm địa chỉ cũ biến mất.
- Cần đọc cây hợp nhất để thấy đầy đủ địa chỉ dự kiến sinh.

Ví dụ này minh họa quy tắc hợp nhất cơ bản; các phiên bản mới có thể hỗ trợ cơ chế ghi đè đặc biệt. Không đưa cú pháp mở rộng của bản mới vào một bản LTS cũ mà chưa kiểm tra hỗ trợ.

### Dùng netplan get để nhìn cây hợp nhất

```bash
sudo netplan get
```

Hoặc đọc đúng nhánh liên quan:

```bash
sudo netplan get ethernets.enp1s0
```

Kết quả là khai báo hợp nhất, không phải trạng thái IP/route đang chạy. Nó giúp trả lời “Netplan đang hiểu đề xuất là gì?”. [Tài liệu netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Nếu thấy địa chỉ hoặc route không mong đợi, hãy truy nguyên nguồn và quy tắc hợp nhất. Đừng sửa ngẫu nhiên file sinh ra để che một đầu vào chưa hiểu rõ.

### File backup có thể vẫn là đầu vào

Ví dụ:

| Tên file trong thư mục Netplan | Cách xử lý khi kiểm kê |
|---|---|
| `10-main.yaml` | Là ứng viên đầu vào thông thường |
| `10-main-backup.yaml` | Vẫn có đuôi `.yaml`, không coi là đã vô hiệu hóa |
| `10-main.yaml.bak` | Không khớp mẫu `*.yaml` thông thường |
| `notes.txt` | Không phải YAML đầu vào theo mẫu trên |

Giữ bản sao có đuôi `.yaml` trong chính thư mục cấu hình có thể làm nó tham gia hợp nhất ngoài ý định. Thực hành sao lưu nên có vị trí và quy ước rõ ràng.

Một lỗi nằm trong file khác vẫn có thể khiến lệnh kiểm tra toàn bộ bộ nguồn thất bại. Vì thế phải đọc đường dẫn trong thông báo, không khăng khăng sửa file vừa thay đổi.

### Xác định chủ sở hữu cấu hình nguồn

Một file có thể do cloud-init, trình cài đặt hoặc công cụ quản lý cấu hình tạo ra. Đọc chú thích và quy trình sở hữu trước khi đề xuất chỉnh sửa bền vững.

Đừng vô hiệu hóa cloud-init hoặc một hệ thống quản lý cấu hình chỉ để lệnh generate hết báo lỗi. Bước kiểm tra cần chỉ ra nguồn nào tạo ra dữ liệu sai và nơi thay đổi cần thực hiện.

## 5. Kiểm tra YAML theo cấu trúc

### Dấu cách biểu diễn quan hệ cha–con

Một cấu trúc mẫu:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.10/24
```

Trong ví dụ:

- `version`, `renderer` và `ethernets` là con của `network`.
- `enp1s0` là một định nghĩa dưới `ethernets`.
- `dhcp4` và `addresses` thuộc định nghĩa đó.
- Dòng bắt đầu bằng `-` là phần tử của danh sách địa chỉ.

Bài dùng hai dấu cách cho mỗi mức để dễ đọc. Điều quyết định là quan hệ thụt lề nhất quán; không phải YAML bắt buộc mọi tài liệu phải dùng đúng hai dấu cách.

Không dùng tab cho phần thụt lề. Editor có thể cấu hình phím Tab chèn dấu cách. [Đặc tả YAML về thụt lề](https://yaml.org/spec/1.2.2/#61-indentation-spaces).

### Sai cấp có thể vẫn là YAML đọc được

Đoạn sai đối với mục đích của ví dụ:

```yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: false
    addresses:
      - 192.0.2.10/24
```

`addresses` đang nằm cùng mức với `enp1s0`. Cây dữ liệu không còn nói địa chỉ thuộc interface đó. Việc tài liệu trông ngay ngắn không làm quan hệ cha–con đúng.

Khi gặp thông báo về kiểu hoặc cấu trúc lạ, vẽ lại cây bằng mắt từ `network` xuống. Không chỉ đếm số dấu cách ở dòng được đánh dấu.

### Mapping và sequence phải đúng vai trò

Dạng danh sách dễ đọc:

```yaml
addresses:
  - 192.0.2.10/24
  - 192.0.2.11/24
```

Dạng flow tương ứng:

```yaml
addresses: [192.0.2.10/24, 192.0.2.11/24]
```

Đối với địa chỉ tĩnh đơn giản của bài, `addresses` vẫn là một danh sách dù chỉ có một phần tử. Đừng thay bằng một scalar chỉ vì máy chỉ cần một IP:

```yaml
# Sai kiểu cho mục đích ví dụ
addresses: 192.0.2.10/24
```

Cách chữa là trả về đúng loại dữ liệu, không phải thêm dấu ngoặc kép cho scalar ấy.

### Khóa và giá trị phải được đọc riêng

Trong:

```yaml
dhcp4: false
```

`dhcp4` là khóa, `false` là giá trị. Đừng viết `false` thành một kiểu dữ liệu phức tạp hoặc thêm dấu gạch đầu dòng ở nơi cần boolean.

Bài dùng `true`/`false` tường minh để giảm mơ hồ giữa công cụ. Không dựa vào cách một parser YAML riêng diễn giải các từ kiểu `yes`/`no` để suy ra hành vi của mọi phiên bản Netplan.

### Một dấu ngoặc thiếu có thể làm vị trí lỗi trông xa nguyên nhân

Ví dụ cố ý sai:

```yaml
addresses: [192.0.2.10/24
nameservers:
  addresses: [192.0.2.53]
```

Parser có thể báo tại dòng nó không thể tiếp tục, trong khi nguyên nhân bắt đầu ở dấu `[` chưa được đóng phía trước.

Khi đọc line/column, xem thêm vài dòng trước và sau. Con trỏ lỗi là manh mối, không phải lời hứa rằng chỉ cần sửa đúng một ký tự ở vị trí đó.

### Không dùng khóa trùng để biểu diễn “giá trị sau thắng”

Ví dụ không nên viết:

```yaml
enp1s0:
  dhcp4: true
  dhcp4: false
```

Trong cùng một mapping, tránh khóa trùng hoàn toàn. Đừng xây dựng quy trình dựa vào việc một parser có thể im lặng giữ một giá trị. Muốn biểu đạt ý định, giữ một khai báo rõ ràng hoặc quản lý các lớp file có chủ đích.

Đây khác với việc Netplan hợp nhất các tài liệu nguồn khác nhau theo quy tắc đã mô tả. Không trộn hai cơ chế thành một.

### Comment phải phản ánh giá trị, nhưng không tham gia cấu hình

Ví dụ:

```yaml
# Không dùng DHCP
dhcp4: true
```

Comment và dữ liệu mâu thuẫn. Công cụ xử lý giá trị `true`, không suy luận từ câu chú thích.

Khi đối chiếu đầu ra, kiểm tra các giá trị thật. Comment hữu ích cho người đọc nhưng không phải một ràng buộc được generator thực thi.


## 6. Kiểm tra schema, ý nghĩa giá trị và khả năng backend

Sau khi văn bản đọc được, cần xem các khóa ở đúng vị trí và có ý nghĩa hợp lệ trong phiên bản đang dùng.

### Bắt đầu từ một cấu hình nhỏ, tường minh

Ví dụ DHCP tối thiểu để đọc cấu trúc:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
```

Trong ca thực hành, khai báo `version: 2` và renderer tường minh giúp người đọc hiểu mục tiêu. Đây không phải lời khuyên thay renderer trên một máy thật mà chưa biết ai đang quản lý mạng.

Tài liệu Netplan mô tả các loại thiết bị, kiểu dữ liệu và giới hạn backend của từng thuộc tính. Một trường xuất hiện ở tài liệu mới không có nghĩa bản Netplan cũ trên máy đã hiểu nó. [Tham chiếu YAML của Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

### Những lỗi cần phân biệt

| Nhóm | Ví dụ tự tạo | Hướng kiểm tra |
|---|---|---|
| Khóa không biết | `dhcp44` thay vì `dhcp4` | Đối chiếu tên và cấp của khóa |
| Giá trị enum không hợp lệ | Renderer gõ sai chữ hoa/thường | Đọc giá trị được hỗ trợ |
| Kiểu dữ liệu sai | Danh sách đặt vào nơi cần boolean | Đọc kiểu trong tài liệu cục bộ |
| Giá trị địa chỉ sai | `192.0.2.999/24` | Kiểm tra địa chỉ và prefix |
| Quan hệ tham chiếu sai | Bridge nhắc một ID chưa được định nghĩa | Kiểm tra định nghĩa và liên kết |
| Không hỗ trợ | Thuộc tính mới hoặc chỉ dành cho backend khác | Kiểm tra phiên bản và renderer |
| Ý định sai dù dữ liệu hợp lệ | Gán IP hợp lệ cho NIC sai | Đối chiếu inventory và thiết kế |

Không nên xử lý mọi lỗi bằng cách sửa thụt lề. Cũng không nên xử lý mọi lỗi bằng cách nâng cấp gói: trước hết xác định nhóm lỗi.

### Địa chỉ hợp lệ chưa chắc là địa chỉ đúng

Giả sử generator chấp nhận:

```yaml
addresses:
  - 192.0.2.10/24
```

Điều đó chưa cho biết:

- Địa chỉ này đã được cấp cho host hay chưa.
- Có một máy khác đang dùng nó hay không.
- NIC có nối đúng VLAN/subnet không.
- Gateway dự kiến có ở đúng lớp mạng không.
- Prefix có đúng với thiết kế của tổ chức không.

Tương tự, một nameserver là IP hợp lệ không có nghĩa máy chủ ấy đang phục vụ DNS hoặc có thể truy cập từ mạng đích.

### Hợp lệ với renderer nào?

Một thuộc tính có thể hợp lệ trong một nhánh nhưng không được backend kia hỗ trợ. Bước sinh có thể phát hiện một số trường hợp như vậy; không nên cam kết nó mô phỏng đầy đủ mọi quyết định của daemon khi chạy.

Khi gặp lỗi backend, ghi đủ ba thông tin: thuộc tính, renderer, phiên bản. Đổi renderer để lệnh qua được có thể tạo một thiết kế mạng hoàn toàn khác.

Một quyết định đúng có thể là dùng cú pháp được phiên bản hiện tại hỗ trợ, đổi cách biểu đạt cùng ý định hoặc chuẩn bị nâng cấp có kế hoạch. Chọn cách nào cần dựa trên yêu cầu vận hành, không chỉ màu xanh của một lệnh.

## 7. Chạy generate và giữ bằng chứng đúng

### Lần chạy đơn giản trên VM lab

Trong một VM lab có bộ nguồn được phép kiểm tra:

```bash
sudo netplan generate
NETPLAN_GENERATE_RC=$?
printf 'netplan generate rc=%s\n' "$NETPLAN_GENERATE_RC"
```

Phải ghi `$?` ngay sau lệnh cần đo. Nếu chạy thêm `echo`, `cat` hoặc một lệnh khác trước khi lấy giá trị, bạn sẽ đọc mã thoát của lệnh mới nhất.

Giá trị `0` cho biết lệnh hoàn thành theo quy ước thành công. Nó không biến toàn bộ thiết kế mạng thành đúng. Giá trị khác `0` cần được điều tra cùng thông báo, không chỉ ghi “fail”.

### Chạy có debug và lưu cả hai luồng

Đối với bài lab ở phần sau, log nằm trong thư mục lab riêng. Mẫu Bash:

```bash
if sudo netplan --debug generate \
  --root-dir "$NETPLAN_LAB_ROOT" \
  >"$NETPLAN_LAB_ROOT/generate.log" 2>&1
then
  NETPLAN_GENERATE_RC=0
else
  NETPLAN_GENERATE_RC=$?
fi

printf 'netplan generate rc=%s\n' "$NETPLAN_GENERATE_RC"
cat "$NETPLAN_LAB_ROOT/generate.log"
```

Biến `NETPLAN_LAB_ROOT` chỉ được dùng sau khi đã tạo và xác nhận ở phần lab. Không chạy riêng đoạn này với một biến rỗng hoặc sai đường dẫn.

Dạng `if` cũng tránh việc chế độ shell tự thoát khi có lỗi làm mất cơ hội ghi nhận mã thoát. Log giúp xem thông báo sau lần chạy; cần gắn log với bộ nguồn đã dùng ở đúng lần đó.

### Cẩn thận khi nối qua tee

Mẫu sau dễ bị diễn giải sai trong shell thông thường:

```bash
sudo netplan generate 2>&1 | tee generate.log
echo "$?"
```

Mã thoát mặc định của pipeline có thể là mã của `tee`, không phải mã của Netplan. Một file log được ghi thành công không chứng minh generator thành công.

Nếu chưa nắm rõ `pipefail` hoặc cách lấy trạng thái từng phần tử pipeline trong shell đang dùng, hãy dùng mẫu chuyển hướng và `if` bên trên. Đây là lỗi thu thập bằng chứng, không phải lỗi của YAML.

### Không xóa ý nghĩa của lỗi bằng hậu tố bỏ qua

Không dùng:

```bash
sudo netplan generate || true
```

để rồi lấy mã thoát cuối làm “PASS”. Dạng này che thất bại nếu báo cáo chỉ nhìn trạng thái lệnh tổng.

Một hệ thống tự động có thể xử lý lỗi có chủ đích, nhưng phải giữ nguyên trạng thái của bước kiểm tra và lý do xử lý. Bài lab không cần che lỗi.

### Lưu log cũng cần giữ đúng phạm vi dữ liệu

Thông tin chẩn đoán hoặc file nguồn có thể chứa địa chỉ, tên mạng và bí mật của cấu hình Wi-Fi/VPN. Lab của bài chỉ dùng Ethernet không có mật khẩu.

Khi làm với dữ liệu thật, lưu bằng chứng theo quyền truy cập của nhóm và che bí mật trước khi chia sẻ. Không dùng `cat` toàn bộ cấu hình nhạy cảm vào một kênh công khai chỉ để chứng minh đã kiểm tra.

## 8. Đọc thông báo trước khi sửa

### Cấu trúc hữu ích của một lỗi

Một thông báo có thể cung cấp:

- File nguồn.
- Dòng và cột.
- Khóa hoặc định nghĩa liên quan.
- Lý do parser/validator không tiếp tục.
- Backend hoặc tính năng không hỗ trợ.

Văn bản chính xác thay đổi theo phiên bản. Trong bài, các mô tả lỗi là minh họa nhóm nguyên nhân; không yêu cầu máy phải in đúng từng chữ.

Trình tự xử lý nên là:

1. Giữ log của lần thất bại.
2. Xác nhận đường dẫn thuộc bộ nguồn đang kiểm tra.
3. Mở vùng lân cận dòng lỗi.
4. Sửa một nguyên nhân rõ ràng.
5. Chạy lại trên cùng phạm vi.
6. Khi thành công, đối chiếu cây hợp nhất và file backend.

Sửa nhiều nhóm lỗi cùng lúc khiến bạn khó biết thay đổi nào giải quyết nguyên nhân và thay đổi nào làm lệch thiết kế.

### Error và warning không có cùng kết luận

| Kết quả | Kết luận hợp lý |
|---|---|
| Mã khác 0, có error | Bước kiểm tra/sinh chưa hoàn tất thành công |
| Mã 0, có warning | Lệnh hoàn thành nhưng còn vấn đề cần đánh giá |
| Mã 0, không thông báo | Lệnh hoàn thành; tiếp tục kiểm tra đúng đầu ra |
| Có file cũ, lệnh mới thất bại | Không dùng file tồn tại làm bằng chứng cho lần mới |
| Không có file ở nơi đoán trước | Kiểm tra renderer, phạm vi, log và đường dẫn thực |

Đừng phân loại chỉ bằng màu terminal hoặc số dòng đầu ra. Cũng không biến mọi warning thành cùng một mức độ: đọc nội dung và tác động thật.

### Quyền file quá rộng

Netplan khuyến nghị YAML do root sở hữu và chỉ root được đọc/ghi, tương ứng quyền `600`. Lý do là file nguồn có thể chứa credential. [Hướng dẫn bảo vệ cấu hình Netplan](https://netplan.readthedocs.io/en/stable/security/).

Lệnh đọc quyền của một file lab cụ thể:

```bash
sudo stat -c '%a %U:%G %n' \
  "$NETPLAN_LAB_ROOT/etc/netplan/10-lab.yaml"
```

Nếu cần sửa quyền trong chính lab đã tạo, dùng đúng đường dẫn file đó:

```bash
sudo chown root:root \
  "$NETPLAN_LAB_ROOT/etc/netplan/10-lab.yaml"
sudo chmod 600 \
  "$NETPLAN_LAB_ROOT/etc/netplan/10-lab.yaml"
```

Không dùng `chmod 777` để chữa lỗi truy cập. Không áp dụng lệnh đổi owner/quyền hàng loạt lên các thư mục hệ thống không liên quan.

### Thuộc tính cũ hoặc khuyến nghị chuyển cú pháp

Một warning có thể chỉ ra thuộc tính bị thay thế bằng cách biểu đạt mới. Ví dụ các tài liệu Netplan hiện hành đánh dấu `gateway4`/`gateway6` là deprecated và hướng tới khai báo route. [Thuộc tính gateway trong Netplan YAML](https://netplan.readthedocs.io/en/stable/netplan-yaml/#properties-for-all-device-types).

Đừng thay một gateway bằng route theo trí nhớ mà chưa đọc ý định, các route khác và phiên bản. Ca lab bên dưới dùng `routes` để biểu đạt rõ đích và gateway.

### Lỗi ghi file hoặc môi trường không giống lỗi YAML

Nếu thông báo là không tạo/ghi được file, không có đủ quyền hoặc một thành phần môi trường thiếu, hãy kiểm tra lớp đó trước.

Lệnh có thể đọc và chấp nhận YAML nhưng vẫn thất bại ở giai đoạn đầu ra. Sửa tên khóa sẽ không chữa được filesystem hết chỗ hoặc một root lab không ghi được.

Ghi rõ “lỗi tạo đầu ra” thay vì kết luận “YAML sai” khi bằng chứng cho thấy nguyên nhân nằm ở I/O.


## 9. Thực hành sinh cấu hình trong thư mục gốc riêng

### Vì sao dùng --root-dir?

Trong một phiên bản hỗ trợ, `--root-dir` cho Netplan tìm và tạo cấu hình dưới một root được chỉ định thay vì root `/` thông thường. Đây là cách hữu ích để học cấu trúc đầu ra của một bộ YAML đề xuất. [Trợ giúp và cách xử lý root-dir trong CLI Netplan](https://github.com/canonical/netplan/blob/main/netplan_cli/cli/commands/generate.py).

Đây là lựa chọn đường dẫn của công cụ, không phải một máy ảo, chroot đầy đủ hay ranh giới bảo mật. Nó vẫn dùng binary, thư viện và môi trường của máy thực hành.

Lab giả định Ubuntu chạy bình thường, dùng CLI được cài theo gói hệ thống và có hỗ trợ tùy chọn này. Nếu trợ giúp cục bộ không phù hợp, thực hiện trên VM lab thích hợp; không tự thay lệnh bằng một wrapper không hiểu rõ.

### Bước 1: Tạo vùng lab mới

Các lệnh sau dùng Bash:

```bash
NETPLAN_LAB_ROOT="$(mktemp -d /tmp/netplan-generate-lab.XXXXXX)"
printf 'Lab root: %s\n' "$NETPLAN_LAB_ROOT"
test -d "$NETPLAN_LAB_ROOT"
```

Chỉ tiếp tục nếu `mktemp` thành công và đường dẫn in ra là thư mục lab mới. Không dùng `/` hoặc một thư mục chứa hệ thống thật làm root thực hành.

Tạo thư mục nguồn:

```bash
sudo install -d -o root -g root -m 700 \
  "$NETPLAN_LAB_ROOT/etc/netplan"
```

Đường dẫn `etc/netplan` ở đây nằm **bên trong** thư mục lab, không phải `/etc/netplan` thật.

### Bước 2: Tạo đúng một file nguồn cho ca độc lập

```bash
sudo tee "$NETPLAN_LAB_ROOT/etc/netplan/10-lab.yaml" >/dev/null <<'YAML'
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
          metric: 100
      nameservers:
        addresses:
          - 192.0.2.53
        search:
          - lab.example
YAML

sudo chmod 600 \
  "$NETPLAN_LAB_ROOT/etc/netplan/10-lab.yaml"
```

`enp1s0` là tên giả định dùng để xem bản dịch cấu hình. Nó không cần được coi là NIC đích của host thật, và lab không áp dụng cấu hình này.

Đề xuất của ca:

| Thành phần | Giá trị phải đối chiếu |
|---|---|
| Renderer | networkd |
| Tên được cấu hình | `enp1s0` |
| DHCPv4 | Tắt theo khai báo |
| IPv4 tĩnh | `192.0.2.10/24` |
| Default route IPv4 | Qua `192.0.2.1`, metric `100` |
| DNS | `192.0.2.53` |
| Search domain | `lab.example` |

Đây là ý định IPv4 của ca lab. Đừng suy ra rằng chỉ `dhcp4: false` đã tắt toàn bộ cơ chế IPv6.

### Bước 3: Đọc lại nguồn và cây hợp nhất

```bash
sudo nl -ba \
  "$NETPLAN_LAB_ROOT/etc/netplan/10-lab.yaml"

sudo netplan get --root-dir "$NETPLAN_LAB_ROOT"
```

Đọc số dòng giúp nối thông báo lỗi với văn bản. `netplan get` phải được chạy với cùng root lab; nếu bỏ tùy chọn, bạn sẽ đọc bộ cấu hình khác.

Kiểm tra trong lab có đúng bộ file bạn định đưa vào thử. Với root mới của bài, chỉ có một YAML do bạn tạo; nếu thêm các ca hợp nhất sau này, phải cập nhật danh sách đầu vào.

### Bước 4: Chạy generate và ghi mã thoát

```bash
if sudo netplan --debug generate \
  --root-dir "$NETPLAN_LAB_ROOT" \
  >"$NETPLAN_LAB_ROOT/generate.log" 2>&1
then
  NETPLAN_GENERATE_RC=0
else
  NETPLAN_GENERATE_RC=$?
fi

printf 'netplan generate rc=%s\n' "$NETPLAN_GENERATE_RC"
cat "$NETPLAN_LAB_ROOT/generate.log"
```

Nếu mã khác `0`, xử lý log trước khi đi tiếp. Không lấy file sinh còn lại làm kết luận PASS cho một lần chạy thất bại.

Nếu mã `0` nhưng có warning, ghi warning và giải thích. Việc hoàn thành về mặt lệnh và việc bộ đề xuất đạt yêu cầu là hai ô đánh giá riêng.

### Bước 5: Liệt kê đầu ra của chính root lab

```bash
sudo find "$NETPLAN_LAB_ROOT/run" \
  -maxdepth 5 -type f -print
```

Với networkd, nơi cần xem thường là:

```text
<lab-root>/run/systemd/network/
```

Đối với định nghĩa Ethernet đơn giản, một tên thường gặp là `10-netplan-enp1s0.network`. Tên chính xác và các file phụ thuộc phiên bản, ID và loại thiết bị; hãy lấy từ danh sách thực tế. [Bộ sinh cấu hình networkd của Netplan](https://github.com/canonical/netplan/blob/main/src/networkd.c).

Nếu tìm thấy file đó:

```bash
sudo sed -n '1,220p' \
  "$NETPLAN_LAB_ROOT/run/systemd/network/10-netplan-enp1s0.network"
```

Không chuyển sang đọc `/run/systemd/network` thật rồi dùng dữ liệu đó làm kết quả của root lab. Hai đường dẫn khác nhau là hai phạm vi bằng chứng.

### Bước 6: Đối chiếu bằng ý nghĩa

Ghi bảng:

| Ý định nguồn | Dữ kiện đầu ra thực tế | Đạt/chưa đạt |
|---|---|---|
| Chọn `enp1s0` | Trường match tương ứng | |
| IPv4 `192.0.2.10/24` | Dòng địa chỉ | |
| DHCPv4 tắt | Không có yêu cầu bật DHCPv4 trái ý định; đọc theo mặc định backend | |
| Default route qua `192.0.2.1` | Đích/gateway/metric | |
| DNS `192.0.2.53` | Trường DNS | |
| Search `lab.example` | Trường domain | |

Một số giá trị có thể được biểu đạt bằng mặc định backend hoặc tên trường khác YAML. Không bắt buộc mỗi dòng YAML xuất hiện thành một dòng tên giống hệt.

### Bước 7: Kết thúc ở bước sinh

Lab hoàn thành khi bạn có nguồn, cây hợp nhất, mã thoát, log và bảng đối chiếu output. Không chạy apply hoặc try để hoàn thành mục tiêu này.

Giữ thư mục lab và tên đường dẫn trong biên bản nếu cần xem lại. Việc dọn vùng lab có thể thực hiện theo quy trình môi trường thực hành sau khi đã xác nhận đúng đường dẫn; bài không yêu cầu thao tác xóa đệ quy.

## 10. Đọc file networkd sinh ra

File `.network` dùng cấu trúc INI, không còn là YAML. Những khối như `[Match]`, `[Network]` và `[Route]` có vai trò khác nhau. [Tài liệu systemd.network](https://www.freedesktop.org/software/systemd/man/latest/systemd.network.html).

Một trích đoạn minh họa đã rút gọn cho ca trên:

```ini
[Match]
Name=enp1s0

[Network]
Address=192.0.2.10/24
DNS=192.0.2.53
Domains=lab.example

[Route]
Destination=0.0.0.0/0
Gateway=192.0.2.1
Metric=100
```

Đây không phải cam kết về toàn bộ nội dung hoặc thứ tự dòng trên mọi phiên bản. File thật có thể chứa thêm mục, giá trị mặc định và cách biểu đạt tương đương.

### Đọc Match trước Address

Một địa chỉ đúng nằm trong file match sai thiết bị vẫn là kết quả không đạt ý định.

Trong ca đơn giản không có `match`/`set-name`, tên định nghĩa `enp1s0` chỉ ra tên thiết bị mong muốn. Với ca phức tạp hơn, phải đọc điều kiện thực tế được sinh thay vì đoán từ tên file.

Tên file chứa ID cấu hình hữu ích cho truy vết, nhưng không thay thế nội dung `[Match]`.

### Đọc địa chỉ với đầy đủ prefix

`192.0.2.10/24` và `192.0.2.10/25` cùng một địa chỉ host nhưng diễn đạt subnet khác nhau. Khi đối chiếu, chép cả prefix, không chỉ phần trước dấu `/`.

Nếu nguồn có nhiều địa chỉ hợp nhất, kiểm tra toàn bộ danh sách. Thấy một địa chỉ đúng không đủ nếu còn địa chỉ thừa ngoài ý định.

### Đọc route theo bộ thuộc tính

Đối chiếu ít nhất đích, gateway và các thuộc tính được khai báo như metric/table. Đừng chỉ tìm chuỗi IP gateway rồi đánh dấu route đúng.

Nếu đang kiểm tra ca có nhiều bảng hoặc policy routing, cần đọc cả quan hệ giữa route và policy. Ví dụ đơn giản của bài không thiết lập một thiết kế nhiều đường ra.

### Đọc DNS và domain riêng

DNS server và search domain là hai loại thông tin. Có `DNS=192.0.2.53` chưa thay cho `Domains=lab.example`, và ngược lại.

File chứa giá trị DNS đúng mới xác nhận bản dịch ở mức cấu hình. Khả năng phân giải tên cần kiểm tra ở giai đoạn runtime sau một triển khai được chuẩn bị riêng.

### Không có mọi dòng không đồng nghĩa bị bỏ qua

Một thuộc tính có thể trùng mặc định backend và được biểu đạt bằng cách không ghi một khóa. Vì vậy, tránh yêu cầu “phải có DHCP=no” như một luật chung cho mọi bản dịch.

Để kết luận, cần đọc cú pháp và mặc định của backend phù hợp. Nếu không chắc, ghi điểm chưa xác nhận thay vì tự thêm dòng vào file sinh.

### File sinh không phải nơi sửa bền vững

Không chỉnh trực tiếp file dưới `/run/systemd/network` để chữa YAML rồi báo rằng cấu hình nguồn đã đúng. Một lần sinh lại hoặc khởi động có thể tạo lại các file đó.

Thay đổi phải quay về nguồn được quản lý, sau đó chạy lại kiểm tra và sinh. [Giải thích luồng YAML nguồn và file runtime của Netplan](https://netplan.readthedocs.io/en/stable/structure-id/).


## 11. Nhánh tùy chọn: xem đầu ra NetworkManager

Không tìm file `.network` rồi kết luận thất bại nếu đối tượng được giao cho NetworkManager. Hai backend có định dạng đầu ra khác nhau.

### Tạo một root lab khác

Để giữ kết quả networkd trước đó, tạo root mới thay vì ghi chồng ca cũ:

```bash
NETPLAN_NM_ROOT="$(mktemp -d /tmp/netplan-generate-nm.XXXXXX)"
printf 'NetworkManager lab root: %s\n' "$NETPLAN_NM_ROOT"
test -d "$NETPLAN_NM_ROOT"

sudo install -d -o root -g root -m 700 \
  "$NETPLAN_NM_ROOT/etc/netplan"
```

Chỉ tiếp tục khi thư mục mới đã được tạo thành công. Đây là ca độc lập.

Ghi nguồn:

```bash
sudo tee "$NETPLAN_NM_ROOT/etc/netplan/10-lab.yaml" >/dev/null <<'YAML'
network:
  version: 2
  renderer: NetworkManager
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
          metric: 100
      nameservers:
        addresses:
          - 192.0.2.53
        search:
          - lab.example
YAML

sudo chmod 600 \
  "$NETPLAN_NM_ROOT/etc/netplan/10-lab.yaml"
```

Chạy với cùng root của ca:

```bash
if sudo netplan --debug generate \
  --root-dir "$NETPLAN_NM_ROOT" \
  >"$NETPLAN_NM_ROOT/generate.log" 2>&1
then
  NETPLAN_NM_RC=0
else
  NETPLAN_NM_RC=$?
fi

printf 'NetworkManager generate rc=%s\n' "$NETPLAN_NM_RC"
cat "$NETPLAN_NM_ROOT/generate.log"
```

Việc sinh profile chưa yêu cầu bạn kích hoạt nó lên NIC của host. Không gọi `nmcli connection load`, `reload` hay `up` để hoàn thành bài.

### Tìm đúng loại file

Một vị trí thường gặp cho đầu ra Netplan của NetworkManager là:

```text
<lab-root>/run/NetworkManager/system-connections/
```

Với ID đơn giản `enp1s0`, có thể thấy `netplan-enp1s0.nmconnection`. Hãy kiểm tra danh sách thực tế sau lần sinh thành công. [Bộ sinh cấu hình NetworkManager của Netplan](https://github.com/canonical/netplan/blob/main/src/nm.c).

```bash
sudo find "$NETPLAN_NM_ROOT/run" \
  -maxdepth 5 -type f -print
```

Nếu file tương ứng tồn tại:

```bash
sudo sed -n '1,240p' \
  "$NETPLAN_NM_ROOT/run/NetworkManager/system-connections/netplan-enp1s0.nmconnection"
```

Định dạng keyfile gồm các section và cặp khóa–giá trị. Một số danh sách dùng dấu chấm phẩy; địa chỉ hoặc route có thể dùng các khóa đánh số như `address1`, `route1`. [Tài liệu keyfile của NetworkManager](https://networkmanager.dev/docs/api/latest/nm-settings-keyfile.html).

### So sánh ý nghĩa thay vì so sánh tên khóa

Một trích đoạn minh họa:

```ini
[connection]
id=netplan-enp1s0
type=ethernet
interface-name=enp1s0

[ipv4]
method=manual
address1=192.0.2.10/24
dns=192.0.2.53;
dns-search=lab.example;
```

Đoạn này đã rút gọn; phải đọc file thật để kiểm tra cả route và các thuộc tính khác. Không lấy đoạn rút gọn làm một profile hoàn chỉnh để cài lên hệ thống.

Bảng ánh xạ để đọc:

| Ý định | networkd | NetworkManager keyfile |
|---|---|---|
| Chọn interface | Khối `[Match]` phù hợp | Ràng buộc thiết bị trong profile |
| Địa chỉ tĩnh | Giá trị địa chỉ trong cấu hình | Thiết lập IPv4 manual và địa chỉ |
| DNS | Thiết lập DNS của network | Danh sách DNS của IPv4/IPv6 tương ứng |
| Route | Khối route | Thiết lập route trong profile |
| Tên cấu hình | Tên file/ID hỗ trợ truy vết | Connection ID, UUID và file profile |

Không yêu cầu hai backend sinh ra văn bản giống nhau. Chúng cần biểu đạt cùng ý định trong phạm vi được hỗ trợ.

### Profile được sinh chưa phải profile active

Một file trong root lab không tự xuất hiện thành kết nối đang hoạt động trên máy. Nếu bạn đọc `nmcli connection show --active` mà không thấy profile lab, điều đó không làm phép sinh thất bại.

Ngay cả trên root thật, việc file đã được tạo và việc NetworkManager đã nạp/kích hoạt nó là các sự kiện cần phân biệt. Bài kiểm tra file dừng trước các thao tác nạp/kích hoạt.

## 12. Đầu ra có thể gồm nhiều loại file

Một file YAML không nhất thiết tương ứng đúng một file đầu ra. Các định nghĩa thiết bị, lựa chọn renderer và tính năng được dùng có thể tạo nhiều file.

| Loại đầu ra thường gặp | Mục đích cần hiểu |
|---|---|
| `.network` | Cấu hình networkd cho link phù hợp |
| `.netdev` | Định nghĩa thiết bị mạng ảo do networkd tạo |
| `.link` | Thiết lập ở lớp link như chính sách/thuộc tính thiết bị |
| `.nmconnection` | Profile của NetworkManager |
| Quy tắc hoặc unit phụ trợ | Hỗ trợ tính năng cụ thể theo phiên bản/cấu hình |

Danh sách này không phải cam kết mọi ca đều có đủ loại. Ethernet tĩnh đơn giản không cần có cùng tập đầu ra với bridge, bond hoặc Wi-Fi.

### Kiểm tra quan hệ giữa các file

Nếu một ca có bridge, địa chỉ host có thể nằm ở file cấu hình bridge còn cổng Ethernet chỉ có quan hệ tham gia bridge. Không tìm IP trong file cổng rồi kết luận Netplan đã làm mất địa chỉ.

Tương tự, khi có thiết bị ảo, cần kiểm tra cả định nghĩa tạo thiết bị và cấu hình mạng của nó. Cách đọc phải theo cấu trúc mạng đã thiết kế.

### Đừng dùng số lượng file làm tiêu chí duy nhất

“Có ba YAML nên phải có ba file sinh” là một tiêu chí không đáng tin. Ngược lại, có nhiều file sinh hơn dự kiến không tự chứng minh lỗi.

Tiêu chí đúng là mỗi ý định quan trọng đã được biểu đạt đúng và không có phần thừa gây lệch hành vi. Danh sách file phục vụ truy vết; nội dung và quan hệ mới quyết định kết luận.

## 13. Tránh dùng nhầm đầu ra cũ hoặc đầu vào đã thay đổi

### File tồn tại không chứng minh lần chạy mới thành công

Giả sử:

1. Lần A sinh thành công.
2. Bạn làm YAML lỗi.
3. Lần B thất bại.
4. Một file đầu ra vẫn nhìn thấy ở nơi bạn đang đọc.

Không được lấy sự tồn tại đó để ghi “lần B PASS”. Hãy đối chiếu mã thoát và log của B, đồng thời xác nhận bạn đang đọc đúng root.

Không dựa vào một cam kết rằng mọi lỗi đều để lại hoặc xóa cùng một tập file. Thứ tự xử lý và điểm thất bại có thể khác nhau theo phiên bản. Thư mục lab mới cho mỗi ca giúp giảm nhầm lẫn này.

### Nguồn thay đổi sau lần generate làm bằng chứng lệch nhau

Nếu sửa YAML sau khi sinh mà chưa chạy lại, file backend bạn đọc có thể mô tả phiên bản trước của nguồn.

Trong ca chỉ có một file lab, có thể ghi checksum của nguồn trước lần chạy:

```bash
sudo sha256sum \
  "$NETPLAN_LAB_ROOT/etc/netplan/10-lab.yaml" \
  >"$NETPLAN_LAB_ROOT/source.sha256"
```

Sau lần chạy và trước khi kết luận:

```bash
sudo sha256sum -c \
  "$NETPLAN_LAB_ROOT/source.sha256"
```

Checksum không đánh giá chất lượng cấu hình. Nó chỉ giúp biết file nguồn có còn giống lần bạn chụp mốc hay không. Với bộ nhiều file, phải quản lý cả danh sách nguồn và mọi file liên quan, không chỉ một file đại diện.

### Mốc thời gian hữu ích nhưng không đủ

`stat` hoặc tên log có thời điểm giúp truy vết. Tuy nhiên, timestamp không thay thế việc xác nhận nội dung và phạm vi. Một file vừa được copy có thể mang thời điểm mới nhưng nội dung cũ.

Kết luận nên nối đủ: bộ nguồn → lần chạy → mã thoát/log → tập output → bảng đối chiếu ý định.


## 14. Quy trình kiểm tra dùng được trong công việc

Một quy trình ngắn có thể giữ các mốc sau. Trên hệ thống thật, việc sinh và việc triển khai vẫn phải theo phạm vi thay đổi đã được cho phép.

### Mốc 1: Xác định đề xuất

Viết một bảng ý định trước khi chạy lệnh:

| Mục | Câu trả lời cần có |
|---|---|
| Phạm vi | Root thật hay root lab nào? |
| Thiết bị | Tên/ID và bằng chứng đúng NIC |
| Renderer | Backend dự kiến |
| Địa chỉ | DHCP/tĩnh, địa chỉ và prefix |
| Route | Đích, gateway, metric/table theo yêu cầu |
| DNS | Server và domain cần cấu hình |
| Nguồn | Danh sách file và công cụ sở hữu |

Bảng này là chuẩn để so sánh output. Nếu không có ý định rõ, chỉ có thể kết luận công cụ đã xử lý dữ liệu, chưa biết dữ liệu có đúng yêu cầu hay không.

### Mốc 2: Đọc văn bản và cây hợp nhất

Kiểm tra thụt lề, kiểu dữ liệu, khóa lạ và file tham gia hợp nhất. Dùng `netplan get` với đúng root để đối chiếu cây khai báo.

Nếu cần xem ký tự khó thấy trong file lab:

```bash
sudo sed -n '1,100l' \
  "$NETPLAN_LAB_ROOT/etc/netplan/10-lab.yaml"
```

Dạng hiển thị này giúp nhìn ký tự escape và cuối dòng. Không coi mọi dấu hiệu định dạng khác editor là lỗi: mục tiêu là phát hiện tab thụt lề, dấu ngoặc hoặc ký tự ngoài ý định.

Một YAML linter đã được cài có thể bổ sung kiểm tra định dạng. Các quy tắc kiểu trình bày như độ dài dòng hoặc yêu cầu marker tài liệu không hoàn toàn trùng với tiêu chí Netplan chấp nhận. Kết quả linter là nguồn bổ sung, không thay thế generator.

### Mốc 3: Sinh và phân loại kết quả

Chạy lệnh phù hợp, giữ mã thoát và log. Tách ba câu:

- Lệnh có hoàn thành thành công không?
- Có warning/error nào cần xử lý không?
- Đầu ra có đúng ý định không?

Ba câu có thể có ba câu trả lời khác nhau. Ví dụ mã `0`, warning về quyền file và output đúng địa chỉ vẫn cần ghi việc sửa quyền trong phạm vi phù hợp.

### Mốc 4: Đọc các file cần thiết

Xem match, địa chỉ, DHCP, route, DNS và quan hệ thiết bị. Đọc theo backend, không áp tên khóa của networkd lên file NetworkManager.

Chỉ grep thấy một chuỗi IP không đủ nghiệm thu. Nó có thể nằm ở comment, route khác, interface khác hoặc file cũ. Hãy đọc section và ngữ cảnh.

### Mốc 5: Chốt trạng thái kiểm tra

Một kết luận đạt ở mức bài này có thể viết:

> Bộ nguồn trong root lab X, với phiên bản Netplan Y, đã được CLI sinh thành công. Cây hợp nhất và các file backend được đối chiếu với bảng ý định. Chưa thực hiện áp dụng hoặc kiểm chứng kết nối runtime.

Nếu còn điểm chưa rõ, ghi đúng điểm đó. Không thay câu cuối bằng “mạng đã hoạt động tốt”.

Triển khai tiếp theo, nếu có, cần một kế hoạch riêng về kênh quản trị, khả năng khôi phục và các phép kiểm chứng sau áp dụng. Bài này không yêu cầu thực hiện giai đoạn đó.

## 15. Bài tập tình huống

Các tình huống sau độc lập. Hãy trả lời trước khi xem phần tự đối chiếu.

### Ca A: YAML đọc được nhưng khóa sai

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp44: true
```

Một công cụ YAML chung đọc được tài liệu.

**Yêu cầu:** Có thể kết luận đây là cấu hình Netplan hợp lệ không? Lỗi thuộc lớp nào và nên sửa gì trước?

### Ca B: Lấy nhầm mã thoát

Một người thực hiện:

```bash
sudo netplan generate >generate.log 2>&1
cat generate.log
printf '%s\n' "$?"
```

Log có error nhưng số cuối là `0`.

**Yêu cầu:** Vì sao không được dùng số cuối để chứng minh Netplan thành công? Viết lại cách lấy mã thoát đúng, không cần chạy lệnh.

### Ca C: Kiểm tra đúng source nhưng đọc sai root

Một lab sinh thành công bằng:

```bash
sudo netplan generate --root-dir /tmp/netplan-case-a
```

Sau đó người thực hiện đọc:

```bash
sudo cat /run/systemd/network/10-netplan-enp1s0.network
```

File chứa IP khác đề xuất.

**Yêu cầu:** Đã đủ căn cứ nói generator dịch sai chưa? Cần kiểm tra đường dẫn nào và bằng chứng nào?

### Ca D: Địa chỉ cũ không biến mất

Hai file tên khác nhau được đọc theo thứ tự:

```yaml
# 10-base.yaml
network:
  version: 2
  ethernets:
    enp1s0:
      addresses: [192.0.2.10/24]
```

```yaml
# 90-extra.yaml
network:
  version: 2
  ethernets:
    enp1s0:
      addresses: [192.0.2.11/24]
```

Người viết nghĩ file thứ hai chỉ để giữ địa chỉ `.11`, nhưng cây hợp nhất vẫn có cả hai.

**Yêu cầu:** Giải thích theo quy tắc danh sách. Có nên xóa địa chỉ `.10` trực tiếp trong file sinh để coi nguồn đã được sửa không?

### Ca E: Không thấy file .network

Đề xuất sử dụng `renderer: NetworkManager`. Lệnh generate thành công trong root lab mới. Người thực hiện chỉ nhìn `run/systemd/network` và không thấy file dự kiến.

**Yêu cầu:** Nên kiểm tra loại file/vị trí nào? Việc không có file `.network` đã đủ là lỗi chưa?

### Ca F: Warning nhưng mã 0

Một lần chạy mã `0`, output đúng địa chỉ tĩnh dự kiến, nhưng có cảnh báo quyền file nguồn quá rộng.

**Yêu cầu:** Báo cáo nào chính xác hơn: “không có vấn đề” hay “sinh thành công, còn cảnh báo cần xử lý”? Cần kiểm tra gì về quyền trong chính root lab?

### Ca G: Sinh thành công cho tên không có trên máy

Một đề xuất dùng ID không có match:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp9s9:
      dhcp4: true
```

Generate thành công, nhưng inventory của máy đích chỉ có `enp1s0` và `enp7s0`.

**Yêu cầu:** Có thể kết luận NIC sẽ được cấu hình đúng không? Đầu vào nào còn thiếu trong kết luận?

### Ca H: File cũ tồn tại sau lần lỗi

Lần đầu sinh thành công. Sau đó một file nguồn khác bị thêm danh sách chưa đóng ngoặc. Lần chạy mới trả mã khác `0`. Một thành viên thấy file backend vẫn tồn tại và đánh dấu PASS.

**Yêu cầu:** Vì sao kết luận sai? Cần gắn file đầu ra với lần chạy nào và bằng cách nào?

### Ca I: Route đúng cú pháp, gateway không trả lời

Generate thành công, file backend có default route đúng như YAML. Sau một triển khai được thực hiện trong quy trình khác, gateway không thể liên lạc.

**Yêu cầu:** Điều này có tự chứng minh bước generator đã dịch sai không? Phân biệt việc đã xác nhận ở bài này với phần cần chẩn đoán runtime.

## 16. Tự đối chiếu đáp án

### Ca A

Chưa thể kết luận hợp lệ với Netplan. `dhcp44` là khóa sai trong mục đích của ví dụ; YAML chung không biết schema ứng dụng.

Sửa tên khóa thành thuộc tính đúng theo tài liệu và ý định, rồi kiểm tra lại toàn bộ bộ nguồn. Không sửa thụt lề ngẫu nhiên nếu cấu trúc đang đọc được và vấn đề là tên khóa.

### Ca B

`$?` được đọc sau `cat` nên là trạng thái lệnh vừa chạy, không còn là trạng thái của Netplan.

Một cách đúng:

```bash
if sudo netplan generate >generate.log 2>&1
then
  NETPLAN_GENERATE_RC=0
else
  NETPLAN_GENERATE_RC=$?
fi

printf 'rc=%s\n' "$NETPLAN_GENERATE_RC"
cat generate.log
```

Mã thoát chỉ là một phần bằng chứng; vẫn đọc log và kiểm tra output.

### Ca C

Chưa đủ. Lần sinh dùng `/tmp/netplan-case-a` nhưng lần đọc lấy file ở root thật.

Cần tìm output bên dưới `/tmp/netplan-case-a/run`, xác nhận renderer, mã thoát và log của lần sinh. Chỉ sau khi nối đúng bộ nguồn với đúng output mới đánh giá bản dịch.

### Ca D

Với cơ chế hợp nhất cơ bản của ví dụ, danh sách được nối; địa chỉ mới không tự thay danh sách cũ chỉ vì file được đọc sau.

Không sửa file sinh để tuyên bố nguồn đúng. Cần chỉnh tổ chức/khai báo nguồn theo cách được phiên bản hỗ trợ, đọc lại cây hợp nhất rồi sinh lại.

### Ca E

Kiểm tra dưới `<lab-root>/run/NetworkManager/system-connections` và tìm profile `.nmconnection` tương ứng. Đọc danh sách file thực tế thay vì đoán cứng một tên.

Không có `.network` chưa đủ là lỗi khi renderer không phải networkd.

### Ca F

Báo cáo đúng là sinh thành công nhưng còn cảnh báo. Cần xem owner/quyền của file nguồn và sửa đúng file lab về quyền theo chính sách phù hợp; trong hướng dẫn Netplan, cấu hình nhạy cảm nên do root sở hữu và chỉ root đọc/ghi.

Không bỏ qua cảnh báo chỉ vì mã `0`. Cũng không nói generator thất bại nếu thực tế bước sinh đã hoàn thành.

### Ca G

Không. Công cụ chấp nhận một khai báo không có nghĩa tên đó tồn tại hoặc tương ứng với NIC đích ở máy triển khai.

Cần nhận diện interface và đối chiếu inventory, vai trò, tên runtime hoặc điều kiện match phù hợp. Nếu sai tên đích, output có thể đúng bản dịch nhưng đề xuất vẫn sai yêu cầu.

### Ca H

File tồn tại không chứng minh lần mới thành công. Nó có thể thuộc mốc cũ hoặc người đọc đang ở phạm vi khác.

Giữ log/mã thoát của từng lần, dùng root mới cho ca độc lập và chốt bộ nguồn của lần sinh. Không dùng một file chưa gắn với lần chạy thành công làm bằng chứng PASS.

### Ca I

Không tự chứng minh generator dịch sai. Nếu output biểu đạt đúng đề xuất, lớp chuyển đổi đã có bằng chứng phù hợp trong phạm vi kiểm tra.

Cần chẩn đoán các lớp runtime như đúng NIC/VLAN, trạng thái link, địa chỉ, route thực tế, khả năng tới gateway và chính sách mạng. Một gateway không trả lời một phép thử cụ thể cũng cần diễn giải theo môi trường, không lập tức quy thành lỗi YAML.

## 17. Mẫu biên bản kiểm tra

```text
Host/VM thực hành:
Thời điểm:
Phiên bản Netplan / nguồn cài:
Backend dự kiến:

Phạm vi:
- Root thật hay root lab:
- Danh sách file nguồn:
- Công cụ/chủ sở hữu tạo nguồn:

Ý định:
- Interface/điều kiện chọn:
- Địa chỉ và prefix:
- DHCP hoặc cơ chế tự động liên quan:
- Route/gateway/metric/table:
- DNS/domain:

Kiểm tra:
- Đã đọc cây hợp nhất:
- Lệnh generate đã dùng:
- Mã thoát:
- Log:
- Warning/error và cách xử lý:
- Đường dẫn các file backend đã đọc:
- Kết quả đối chiếu từng ý định:
- Nguồn có thay đổi sau lần sinh hay không:

Kết luận:
- Thành công/thất bại ở bước sinh:
- Đúng/chưa đúng ý định:
- Dữ kiện còn thiếu:
- Đã áp dụng hay chưa:
- Đã kiểm chứng runtime hay chưa:
```

Một biên bản tốt giữ riêng trạng thái của lệnh, chất lượng đề xuất và trạng thái triển khai. Nhờ đó người tiếp nhận biết chính xác bước nào đã có bằng chứng và bước nào cần được thực hiện tiếp.
