# IPv4, IPv6, tiền tố mạng và ký hiệu CIDR

Để các máy tính trao đổi qua mạng IP, mỗi giao diện mạng cần một địa chỉ IP phù hợp với cấu trúc mạng mà nó tham gia. Địa chỉ IP có phần tiền tố mạng (network prefix) để xác định mạng hoặc tuyến đường, cùng phần bit còn lại dành cho địa chỉ giao diện trong phạm vi đó. Ký hiệu CIDR như `192.168.10.77/26` cho biết địa chỉ IPv4 và độ dài tiền tố; từ đó ta có thể xác định subnet mask, địa chỉ mạng, địa chỉ broadcast và dải địa chỉ có thể gán.

IPv4 dùng địa chỉ 32 bit, còn IPv6 dùng địa chỉ 128 bit. Cả hai đều dùng độ dài tiền tố để biểu diễn ranh giới giữa phần mạng và phần còn lại, nhưng cách viết, quy tắc địa chỉ và một số hành vi vận hành khác nhau. Hiểu tiền tố và CIDR là nền tảng để chia subnet, lập kế hoạch địa chỉ, cấu hình giao diện và đọc bảng định tuyến.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối Ethernet và IP với định tuyến, giao diện mạng, hệ điều hành và hệ phân tán. Ta sẽ đi từ biểu diễn nhị phân đến phép tính subnet, rồi áp dụng vào IPv4, IPv6, VLSM, route aggregation và các công cụ kiểm tra thực tế.

## 1. Địa chỉ IP và tiền tố mạng

Địa chỉ IP là định danh logic được gán cho một giao diện mạng hoặc điểm cuối theo kiến trúc IP. Một máy tính có thể có nhiều giao diện, và một giao diện có thể có nhiều địa chỉ IP. Địa chỉ IP không nhất thiết định danh duy nhất một thiết bị vật lý trong mọi tình huống: NAT, anycast, địa chỉ dùng chung và cấu hình nhiều giao diện khiến quan hệ giữa địa chỉ với máy/thiết bị phức tạp hơn.

Một địa chỉ IP cùng độ dài tiền tố có thể được chia thành:

- **Network prefix:** các bit đầu xác định mạng hoặc vùng địa chỉ được định tuyến.
- **Phần còn lại:** các bit sau tiền tố, được dùng theo quy tắc của loại địa chỉ và subnet để xác định giao diện hoặc địa chỉ host.

Ví dụ `192.168.10.77/26` có tiền tố dài 26 bit. Vì IPv4 có 32 bit, còn 6 bit phía sau tiền tố. Trong subnet IPv4 thông thường, các bit này xác định địa chỉ bên trong subnet; mẫu toàn bit 0 biểu diễn địa chỉ mạng và mẫu toàn bit 1 biểu diễn địa chỉ broadcast.

```text
IPv4: 32 bit
+--------------------------+------+
|      Network prefix      | Host |
+--------------------------+------+
          26 bit             6 bit

IPv6: 128 bit
+--------------------------+-----------------------------+
|      Network prefix      | Phần còn lại của địa chỉ    |
+--------------------------+-----------------------------+
          /64                         64 bit
```

Ranh giới tiền tố không nhất thiết nằm ở ranh giới một octet hoặc một hextet. CIDR cho phép tiền tố có độ dài bất kỳ trong phạm vi hợp lệ của địa chỉ.

## 2. IPv4: biểu diễn 32 bit

IPv4 có độ dài 32 bit, thường được viết thành bốn octet thập phân, mỗi octet từ 0 đến 255, ngăn cách bằng dấu chấm:

```text
192.168.10.77
```

Mỗi octet tương ứng 8 bit. Ví dụ:

```text
192       . 168       . 10        . 77
11000000  . 10101000  . 00001010  . 01001101
```

Tổng cộng có 4 × 8 = 32 bit. Máy tính thực hiện các phép AND, OR và dịch bit trên dạng nhị phân; dạng thập phân có dấu chấm chỉ giúp con người đọc dễ hơn.

### Subnet mask

Subnet mask IPv4 có các bit 1 liên tiếp ở đầu để biểu diễn network prefix, theo sau là các bit 0 cho phần host. Ví dụ:

```text
/24
11111111.11111111.11111111.00000000
255.255.255.0
```

Với `/24`, 24 bit đầu là network prefix và 8 bit cuối là phần host. Địa chỉ mạng được tính bằng phép AND giữa địa chỉ IP và subnet mask:

\[
Network = IP \; AND \; Mask
\]

Phần host mask là phép đảo bit của subnet mask trong phạm vi 32 bit. Địa chỉ broadcast của một subnet IPv4 thông thường được tính bằng địa chỉ mạng OR với host mask:

\[
Broadcast = Network \; OR \; HostMask
\]

## 3. CIDR: biểu diễn độ dài tiền tố

CIDR (Classless Inter-Domain Routing) biểu diễn một địa chỉ hoặc một mạng bằng địa chỉ IP kèm dấu gạch chéo và số bit tiền tố:

```text
192.168.10.77/26
10.20.0.0/16
2001:db8:1234:5600::/56
```

Số sau dấu `/` là số bit đầu thuộc tiền tố mạng. Với IPv4, giá trị nằm trong khoảng 0 đến 32; với IPv6, nằm trong khoảng 0 đến 128.

CIDR thay thế cách chia lớp địa chỉ IPv4 cũ (classful) bằng tiền tố có độ dài linh hoạt. Không thể suy ra subnet mask chỉ từ octet đầu của địa chỉ như cách phân lớp A/B/C cũ; phải đọc độ dài tiền tố.

Một số ví dụ:

| CIDR | Subnet mask IPv4 | Số bit host |
|---|---|---:|
| `/8` | `255.0.0.0` | 24 |
| `/16` | `255.255.0.0` | 16 |
| `/24` | `255.255.255.0` | 8 |
| `/25` | `255.255.255.128` | 7 |
| `/26` | `255.255.255.192` | 6 |
| `/27` | `255.255.255.224` | 5 |
| `/28` | `255.255.255.240` | 4 |
| `/29` | `255.255.255.248` | 3 |
| `/30` | `255.255.255.252` | 2 |
| `/31` | `255.255.255.254` | 1 |
| `/32` | `255.255.255.255` | 0 |

Với IPv4, số bit host bằng `32 - prefix_length`. Trong subnet thông thường có địa chỉ network và broadcast riêng, số địa chỉ host có thể gán thường là:

\[
UsableHosts = 2^{(32-prefix)} - 2
\]

Công thức trừ 2 áp dụng cho subnet IPv4 thông thường có network address và directed broadcast. Có ngoại lệ quan trọng: `/31` được dùng trên liên kết point-to-point theo RFC 3021, nơi cả hai địa chỉ đều có thể dùng làm endpoint; `/32` biểu diễn một địa chỉ đơn lẻ, thường dùng cho host route hoặc địa chỉ giao diện. Không nên áp dụng máy móc công thức trừ 2 cho các trường hợp này.

## 4. Tính network, broadcast và dải host bằng bit

Xét địa chỉ `192.168.10.77/26`.

**Bước 1: xác định số bit host.**

\[
32 - 26 = 6\text{ bit host}
\]

**Bước 2: xác định subnet mask.**

26 bit đầu là 1:

```text
11111111.11111111.11111111.11000000
255.255.255.192
```

**Bước 3: tìm địa chỉ mạng.**

Octet cuối của IP là 77 (`01001101`); octet cuối của mask là 192 (`11000000`):

```text
01001101   77
11000000   AND 192
--------
01000000   64
```

Vậy địa chỉ mạng là `192.168.10.64`.

**Bước 4: tìm broadcast.**

6 bit host được đặt thành 1, tức giá trị host mask là 63. Vì vậy broadcast là `192.168.10.64 + 63 = 192.168.10.127`.

**Bước 5: xác định dải địa chỉ host thông thường.**

- Network: `192.168.10.64`
- Host đầu: `192.168.10.65`
- Host cuối: `192.168.10.126`
- Broadcast: `192.168.10.127`
- Số host có thể gán: \(2^6 - 2 = 62\)

Địa chỉ `192.168.10.77` nằm trong subnet này vì nó nằm giữa network và broadcast.

## 5. Tính nhanh subnet bằng kích thước block

Với subnet mask IPv4, có thể tính kích thước block trong octet không đầy đủ bằng:

\[
BlockSize = 256 - MaskOctet
\]

Với `/26`, mask là `255.255.255.192`; octet cuối là 192:

\[
256 - 192 = 64
\]

Các subnet trong dải `192.168.10.0/24` khi chia thành `/26` bắt đầu tại các bội số 64:

| Subnet | Dải host thông thường | Broadcast |
|---|---|---|
| `192.168.10.0/26` | `.1` – `.62` | `.63` |
| `192.168.10.64/26` | `.65` – `.126` | `.127` |
| `192.168.10.128/26` | `.129` – `.190` | `.191` |
| `192.168.10.192/26` | `.193` – `.254` | `.255` |

Mỗi subnet có 64 địa chỉ, trong đó 62 địa chỉ host theo quy tắc subnet thông thường. Bốn subnet `/26` ghép lại đúng phạm vi của mạng `/24` ban đầu.

### Ví dụ với tiền tố không nằm ở octet cuối

Xét `10.20.30.40/20`:

- `/20` gồm 16 bit trọn vẹn ở hai octet đầu và 4 bit đầu của octet thứ ba.
- Subnet mask là `255.255.240.0`.
- Kích thước block ở octet thứ ba là `256 - 240 = 16`.
- Octet thứ ba của IP là 30; subnet chứa nó bắt đầu tại bội số 16 thấp hơn gần nhất là 16.

Kết quả:

- Network: `10.20.16.0/20`
- Broadcast: `10.20.31.255`
- Host thông thường: `10.20.16.1` đến `10.20.31.254`
- Số host có thể gán: \(2^{12} - 2 = 4094\)

## 6. Chia subnet và VLSM

Subnetting chia một mạng lớn thành các mạng nhỏ hơn bằng cách tăng độ dài tiền tố. Mỗi bit mượn từ phần host làm tăng số subnet có thể tạo lên gấp đôi, đồng thời giảm số bit host của mỗi subnet.

Ví dụ, chia `192.168.50.0/24` thành bốn subnet bằng nhau:

- Cần 4 subnet, tức cần mượn 2 bit vì \(2^2=4\).
- Tiền tố mới là `/26`.
- Mỗi subnet có \(2^{6}=64\) địa chỉ, 62 host thông thường.

```text
192.168.50.0/24
        |
        +-- 192.168.50.0/26
        +-- 192.168.50.64/26
        +-- 192.168.50.128/26
        +-- 192.168.50.192/26
```

**VLSM (Variable Length Subnet Mask)** cho phép dùng các độ dài tiền tố khác nhau trong cùng một không gian địa chỉ. Nhờ đó, mạng lớn có thể được chia theo nhu cầu từng nhóm thay vì cấp tất cả subnet cùng kích thước.

Ví dụ, từ `10.10.0.0/24`, một tổ chức cần:

- Một subnet cho khoảng 100 host.
- Một subnet cho khoảng 50 host.
- Một subnet cho khoảng 20 host.
- Một liên kết point-to-point.

Có thể phân bổ từ subnet lớn đến nhỏ:

| Nhu cầu | Tiền tố | Dung lượng host thông thường | Ví dụ phạm vi |
|---|---:|---:|---|
| Khoảng 100 host | `/25` | 126 | `10.10.0.0/25` |
| Khoảng 50 host | `/26` | 62 | `10.10.0.128/26` |
| Khoảng 20 host | `/27` | 30 | `10.10.0.192/27` |
| Point-to-point | `/31` | 2 endpoint theo RFC 3021 | `10.10.0.224/31` |

Các phạm vi trên không chồng lấn và nằm trong `10.10.0.0/24`. Subnet `/31` phù hợp với liên kết point-to-point hỗ trợ RFC 3021; nếu thiết bị hoặc môi trường không hỗ trợ, cần chọn cách đánh địa chỉ phù hợp khác, thường là `/30`.

Nguyên tắc lập kế hoạch VLSM:

1. Liệt kê nhu cầu địa chỉ và dự phòng tăng trưởng.
2. Sắp xếp nhu cầu từ lớn đến nhỏ.
3. Chọn tiền tố nhỏ nhất đủ số địa chỉ theo quy tắc áp dụng.
4. Cấp các block đúng ranh giới căn chỉnh của tiền tố.
5. Kiểm tra không chồng lấn và còn đủ không gian cho các subnet tương lai.

## 7. Địa chỉ IPv4 đặc biệt và không gian riêng

Không phải mọi địa chỉ IPv4 đều có thể gán tùy ý cho giao diện công cộng. Một số dải có ý nghĩa đặc biệt:

| Dải | Ý nghĩa |
|---|---|
| `0.0.0.0/0` | Prefix của default route, khớp mọi địa chỉ đích khi không có tuyến cụ thể hơn; đây là mục định tuyến, không phải dải địa chỉ gán cho giao diện |
| `0.0.0.0/8` | Dải “this network”, xuất hiện trong một số tình huống khởi tạo/cấu hình; không dùng như địa chỉ host thông thường |
| `10.0.0.0/8` | Private-use theo RFC 1918 |
| `172.16.0.0/12` | Private-use theo RFC 1918 |
| `192.168.0.0/16` | Private-use theo RFC 1918 |
| `127.0.0.0/8` | Loopback; `127.0.0.1` thường là localhost |
| `169.254.0.0/16` | Link-local IPv4; thường dùng khi không có cấu hình địa chỉ phù hợp từ nguồn khác |
| `224.0.0.0/4` | Multicast IPv4 |
| `255.255.255.255` | Limited broadcast trên liên kết cục bộ |

Địa chỉ private RFC 1918 có thể được sử dụng trong mạng nội bộ và thường không được định tuyến toàn cục trên Internet. Muốn truy cập Internet, mạng thường dùng NAT hoặc một cơ chế gateway/proxy phù hợp. NAT thay đổi cách các địa chỉ và cổng được ánh xạ; nó không biến địa chỉ private thành địa chỉ public theo nghĩa cấp phát toàn cầu.

## 8. Định tuyến và longest prefix match

Router chuyển packet dựa trên địa chỉ IP đích và bảng định tuyến. Một bảng có thể chứa nhiều tuyến cùng khớp một địa chỉ. Quy tắc phổ biến là **longest prefix match**: chọn tuyến có tiền tố dài nhất, tức tuyến cụ thể nhất trong số các tuyến khớp.

Ví dụ bảng định tuyến:

| Prefix | Next hop / giao diện |
|---|---|
| `0.0.0.0/0` | Gateway mặc định |
| `10.0.0.0/8` | Router A |
| `10.20.0.0/16` | Router B |
| `10.20.30.0/24` | Giao diện LAN C |

Địa chỉ đích `10.20.30.45` khớp cả bốn prefix, nhưng router chọn `10.20.30.0/24` vì `/24` dài nhất. Địa chỉ `10.20.80.9` khớp `/8` và `/16`, nên chọn `/16`. Địa chỉ `8.8.8.8` chỉ khớp default route `/0`.

### Route aggregation / summarization

Các mạng liền kề có thể được gộp thành một prefix lớn hơn nếu chúng căn chỉnh đúng ranh giới và không bao gồm các mạng không mong muốn. Ví dụ bốn mạng:

```text
192.168.10.0/24
192.168.11.0/24
192.168.12.0/24
192.168.13.0/24
```

Dải octet thứ ba từ `10` đến `13` liên tục nhưng không căn chỉnh theo ranh giới `/22`, vì block `/22` phải bắt đầu tại bội số 4 ở octet thứ ba. Có thể tổng hợp chính xác thành hai prefix: `192.168.10.0/23` bao phủ 10–11 và `192.168.12.0/23` bao phủ 12–13. Hai prefix `/23` này cùng đại diện đúng bốn mạng ban đầu.

Aggregation giảm số lượng route cần quảng bá và lưu trữ, nhưng chỉ an toàn khi phạm vi tổng hợp phù hợp với cấu trúc mạng và không làm định tuyến các địa chỉ ngoài phạm vi mong muốn đến sai nơi.

## 9. IPv6: địa chỉ 128 bit

IPv6 dùng địa chỉ 128 bit, viết thành tám nhóm hextet, mỗi nhóm gồm tối đa bốn chữ số thập lục phân và phân cách bằng dấu hai chấm:

```text
2001:0db8:0000:0000:0000:ff00:0042:8329
```

Mỗi hextet có 16 bit; tám hextet tạo thành 128 bit. Chữ cái hex không phân biệt hoa thường.

IPv6 có không gian địa chỉ lớn hơn nhiều so với IPv4, hỗ trợ phân cấp định tuyến và nhiều loại địa chỉ. IPv6 không dùng broadcast; multicast được sử dụng cho các chức năng gửi đến nhóm giao diện.

### Quy tắc rút gọn địa chỉ IPv6

Có hai quy tắc chính:

1. Có thể bỏ các số 0 ở đầu mỗi hextet. Ví dụ `0db8` viết thành `db8`, `0042` viết thành `42`.
2. Một chuỗi liên tiếp các hextet `0000` có thể được thay bằng `::` một lần trong một địa chỉ, thường chọn chuỗi dài nhất. Nếu có nhiều chuỗi bằng độ dài, chọn chuỗi đầu tiên.

Ví dụ:

```text
2001:0db8:0000:0000:0000:ff00:0042:8329
2001:db8::ff00:42:8329
```

`::` chỉ được dùng một lần vì nếu dùng nhiều lần sẽ không thể xác định có bao nhiêu hextet 0 ở mỗi vị trí để khôi phục đủ tám nhóm.

### Tiền tố IPv6

CIDR IPv6 dùng cùng cách ghi độ dài tiền tố:

```text
2001:db8:1234:5600::/56
```

Địa chỉ IPv6 có 128 bit. Với `/56`, 56 bit đầu là tiền tố; còn 72 bit phía sau. Trong nhiều mạng LAN IPv6, `/64` là độ dài subnet phổ biến, để dành 64 bit cuối cho phần interface identifier theo cách cấp địa chỉ được sử dụng. Một số loại liên kết hoặc cấu hình đặc biệt dùng độ dài khác, chẳng hạn `/127` cho liên kết point-to-point hoặc `/128` cho một địa chỉ đơn lẻ.

Ví dụ `2001:db8:1234:5600::/56` có thể được chia thành các subnet `/64`. Có 8 bit để chia subnet vì \(64-56=8\), nên tạo được \(2^8=256\) subnet `/64` nằm trong `/56`. Các subnet bắt đầu bằng hextet thứ tư từ `5600` đến `56ff`.

## 10. Các loại địa chỉ IPv6

IPv6 định nghĩa các loại địa chỉ với phạm vi và mục đích khác nhau:

| Loại | Prefix/dạng nhận diện | Mục đích |
|---|---|---|
| Global Unicast | Thường thuộc `2000::/3` trong không gian hiện được phân bổ phổ biến | Địa chỉ có thể định tuyến toàn cầu theo chính sách mạng |
| Link-local Unicast | `fe80::/10` | Giao tiếp trên liên kết cục bộ; router không chuyển tiếp link-local sang liên kết khác |
| Unique Local Address (ULA) | `fc00::/7` | Địa chỉ dùng trong phạm vi nội bộ, không được định tuyến toàn cầu; dạng cấp phát cục bộ thường bắt đầu bằng `fd` |
| Multicast | `ff00::/8` | Gửi packet đến một nhóm giao diện |
| Anycast | Dùng một địa chỉ unicast được gán cho nhiều giao diện | Định tuyến đến một thành viên phù hợp/gần nhất theo chính sách định tuyến |

Một số địa chỉ IPv6 đặc biệt:

- `::` là địa chỉ unspecified, biểu diễn việc chưa có địa chỉ cụ thể; không dùng làm địa chỉ nguồn thông thường sau khi giao diện đã cấu hình.
- `::1` là loopback, tương tự `127.0.0.1` trong IPv4.
- `fe80::/10` là link-local; giao diện IPv6 thường có địa chỉ link-local.
- `ff02::1` là nhóm multicast all-nodes trên link.
- `ff02::2` là nhóm multicast all-routers trên link.

IPv6 không có địa chỉ broadcast. Những chức năng trước đây thường dùng broadcast được thay bằng multicast hoặc cơ chế tương ứng.

## 11. SLAAC, DHCPv6 và cấu hình địa chỉ IPv6

Một giao diện IPv6 có thể nhận địa chỉ bằng nhiều cách:

- **Static configuration:** quản trị viên cấu hình địa chỉ và tiền tố.
- **SLAAC (Stateless Address Autoconfiguration):** host dùng Router Advertisement (RA) để biết prefix và thông tin cấu hình, sau đó tự tạo địa chỉ theo cơ chế phù hợp.
- **DHCPv6:** máy chủ cấp địa chỉ hoặc thông tin cấu hình bổ sung tùy chế độ.

SLAAC và DHCPv6 có thể cùng xuất hiện trong một mạng. Router Advertisement chứa Prefix Information Option với cờ A để cho phép cấu hình địa chỉ bằng SLAAC; các cờ M và O trong RA cho biết host có thể dùng DHCPv6 để nhận địa chỉ có trạng thái hoặc thông tin cấu hình khác. Không nên giả định mọi mạng IPv6 đều dùng DHCPv6 để cấp địa chỉ.

IPv6 Neighbor Discovery (ND) dùng ICMPv6 để khám phá láng giềng, phân giải địa chỉ tầng liên kết, kiểm tra khả năng tiếp cận và hỗ trợ Router Discovery. ND thay thế nhiều chức năng mà IPv4 thường thực hiện bằng ARP và các cơ chế khác.

## 12. So sánh IPv4 và IPv6

| Đặc điểm | IPv4 | IPv6 |
|---|---|---|
| Độ dài địa chỉ | 32 bit | 128 bit |
| Cách viết | Bốn octet thập phân | Tám hextet hex, có quy tắc rút gọn |
| Tiền tố | CIDR `/0` đến `/32` | CIDR `/0` đến `/128` |
| Broadcast | Có limited và directed broadcast | Không có broadcast; dùng multicast |
| Phân giải láng giềng | ARP trong LAN IPv4 | Neighbor Discovery qua ICMPv6 |
| Cấu hình tự động | DHCPv4, cấu hình tĩnh, link-local | SLAAC, DHCPv6, cấu hình tĩnh, link-local |
| Fragmentation | Có thể được xử lý theo quy tắc IPv4; router có thể phân mảnh nếu được phép | Router không phân mảnh trên đường đi; nguồn có thể tạo fragment |
| Checksum header IP | Có header checksum | Không có header checksum trong IPv6 base header |

IPv4 và IPv6 có thể cùng hoạt động trên một thiết bị theo mô hình dual stack. Việc có IPv6 không tự động loại bỏ IPv4; hai giao thức có không gian địa chỉ và cách định tuyến riêng. NAT phổ biến trong IPv4 không phải yêu cầu bắt buộc của IPv6; IPv6 được thiết kế để có không gian địa chỉ đủ lớn cho định danh toàn cục, nhưng firewall vẫn cần kiểm soát truy cập.

## 13. Đọc và kiểm tra địa chỉ trên Linux

Các lệnh sau giúp xem địa chỉ và tiền tố đang gắn với giao diện:

```bash
ip -br addr
ip addr show
ip route
ip -6 route
```

Ví dụ đầu ra có thể chứa:

```text
inet 192.168.10.77/26 brd 192.168.10.127 scope global eth0
inet6 2001:db8:1234:5601::10/64 scope global
inet6 fe80::a00:27ff:fe12:3456/64 scope link
```

`inet` chỉ IPv4; `inet6` chỉ IPv6. `brd` là địa chỉ broadcast IPv4 được cấu hình cho giao diện. Phần `scope` mô tả phạm vi địa chỉ theo quy ước Linux.

Kiểm tra một địa chỉ IPv4 hoặc IPv6:

```bash
ip route get 192.0.2.10
ip -6 route get 2001:db8::10
```

Hai lệnh này cho biết kernel chọn route/giao diện/next hop nào cho đích tương ứng trong network namespace hiện tại. `192.0.2.0/24` và `2001:db8::/32` là các prefix dành cho tài liệu; khi kiểm tra một kết nối thực, hãy thay bằng địa chỉ đích phù hợp với mạng của bạn.

### Dùng ipcalc để tính subnet IPv4

Nếu đã cài `ipcalc`:

```bash
ipcalc 192.168.10.77/26
ipcalc 10.20.30.40/20
```

Công cụ thường hiển thị network, broadcast, netmask, dải host và số địa chỉ. Cần hiểu phép tính nền tảng để kiểm tra kết quả và nhận ra ngoại lệ như `/31` hoặc `/32`.

## 14. Kiểm tra địa chỉ trên Windows

PowerShell và các tiện ích Windows cung cấp thông tin cấu hình giao diện và route:

```powershell
ipconfig /all
Get-NetIPAddress
Get-NetRoute
Find-NetRoute -RemoteIPAddress 192.0.2.10
```

`ipconfig /all` hiển thị địa chỉ IPv4/IPv6, subnet mask, gateway và DNS server. `Get-NetIPAddress` liệt kê địa chỉ gắn với giao diện; `Get-NetRoute` xem bảng route; `Find-NetRoute` giúp xác định tuyến được chọn đến một địa chỉ đích.

Khi kiểm tra IPv6, hãy phân biệt địa chỉ link-local `fe80::/10` với global unicast hoặc ULA. Một địa chỉ link-local có thể xuất hiện trên nhiều giao diện; khi dùng trong lệnh hoặc ứng dụng, thường cần chỉ rõ scope/interface ID.

## 15. Những lỗi thường gặp khi đọc CIDR và cấu hình IP

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Nghĩ `/24` luôn suy ra từ địa chỉ bắt đầu bằng `192` | CIDR dùng tiền tố ghi rõ; octet đầu không quyết định subnet mask |
| Xem địa chỉ IP là địa chỉ vật lý của máy | IP gắn với giao diện/điểm cuối logic; một máy có thể có nhiều địa chỉ |
| Dùng công thức \(2^h-2\) cho mọi subnet IPv4 | `/31` point-to-point và `/32` host route là các trường hợp đặc biệt |
| Cho rằng `192.168.10.77/26` thuộc `192.168.10.0/26` | Nó thuộc `192.168.10.64/26`; phải tính theo ranh giới block |
| Cho rằng IPv6 có broadcast | IPv6 dùng multicast và không định nghĩa broadcast |
| Dùng `::` nhiều lần trong một địa chỉ IPv6 | `::` chỉ được xuất hiện một lần để việc khôi phục tám hextet là duy nhất |
| Cho rằng MAC đích luôn là MAC của máy đích cuối | Khi đi qua router, MAC đích trên frame là MAC của next hop trên liên kết hiện tại |
| Cho rằng private IPv4 có thể định tuyến công khai trực tiếp | Dải RFC 1918 dùng nội bộ; cần cơ chế gateway/NAT/proxy phù hợp để trao đổi ngoài mạng |
| Cho rằng IPv6 luôn cần DHCPv6 | SLAAC có thể tự cấu hình địa chỉ dựa trên Router Advertisement; DHCPv6 là một lựa chọn hoặc bổ sung |

## 16. Bài tập tổng hợp

### Bài 1: Xác định subnet IPv4

Cho địa chỉ `172.20.35.200/27`. Hãy tính:

1. Subnet mask.
2. Network address.
3. Broadcast address.
4. Dải host thông thường.
5. Số host có thể gán.

Gợi ý: `/27` có 5 bit host, mask là `255.255.255.224`, block size ở octet cuối là 32. Các ranh giới trong octet cuối là 0, 32, 64, 96, 128, 160, 192 và 224. Địa chỉ 200 thuộc block 192–223.

Kết quả:

- Network: `172.20.35.192/27`
- Broadcast: `172.20.35.223`
- Host: `172.20.35.193` đến `172.20.35.222`
- Số host thông thường: \(2^5-2=30\)

### Bài 2: Chia subnet theo nhu cầu

Một mạng `192.168.100.0/24` cần hai subnet cho 60 host và 25 host. Hãy dùng VLSM, phân bổ subnet lớn trước và kiểm tra không chồng lấn.

Một phương án:

- 60 host: `192.168.100.0/26`, có 62 host thông thường.
- 25 host: `192.168.100.64/27`, có 30 host thông thường.

Các block bắt đầu đúng ranh giới và không chồng lấn. Phần còn lại của `/24` có thể được giữ cho các subnet sau.

### Bài 3: Rút gọn và chia prefix IPv6

Rút gọn địa chỉ:

```text
2001:0db8:0000:0000:0000:0000:0000:0042
```

Kết quả:

```text
2001:db8::42
```

Từ prefix `2001:db8:abcd:1200::/56`, hãy xác định số subnet `/64` có thể tạo. Có 8 bit subnet ID, do đó có \(2^8=256\) subnet `/64`.

## 17. Kết nối với Ethernet, định tuyến và hệ điều hành

Địa chỉ IP và tiền tố xác định phạm vi logic của một giao diện và giúp router chọn đường đi. Khi gửi packet đến một địa chỉ ngoài subnet, host thường gửi frame đến default gateway; địa chỉ IP đích vẫn là máy cuối, còn MAC đích của frame là next hop trên liên kết hiện tại. Router dùng bảng định tuyến và longest prefix match để chọn tuyến, rồi đóng gói packet vào frame của liên kết tiếp theo.

IPv4 và IPv6 cùng dùng CIDR để mô tả tiền tố, nhưng khác về độ dài địa chỉ, cách biểu diễn, broadcast/multicast, cấu hình và một số quy tắc xử lý packet. Subnetting và VLSM giúp phân bổ không gian địa chỉ hiệu quả; route aggregation giảm số lượng tuyến; longest prefix match chọn tuyến cụ thể nhất. Khi đọc cấu hình mạng, hãy xác định **địa chỉ giao diện, độ dài tiền tố, network/subnet chứa địa chỉ và tuyến được chọn cho đích**. Những yếu tố này nối cách biểu diễn bit với hành vi truyền packet trên mạng thực tế.
