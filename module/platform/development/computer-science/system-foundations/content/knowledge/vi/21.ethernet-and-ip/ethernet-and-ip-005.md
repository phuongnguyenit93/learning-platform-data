# Chia subnet, tính địa chỉ và xác định hai máy có cùng mạng

Địa chỉ IP cho biết một giao diện mạng được định danh ở lớp mạng. Nhưng chỉ nhìn vào địa chỉ IP thì chưa đủ để biết một máy sẽ gửi gói tin trực tiếp tới máy kia hay phải chuyển gói tin qua router. Thiết bị cần biết phần nào của địa chỉ biểu thị **network prefix** và phần nào dành cho host. Thông tin đó được biểu diễn bằng subnet mask hoặc độ dài prefix CIDR.

**Subnetting** là chia một mạng IP lớn thành các mạng con nhỏ hơn. Việc chia subnet giúp tổ chức địa chỉ; trong mạng Ethernet, các subnet thường được kết hợp với VLAN và router để phân chia broadcast domain, tách vùng mạng và áp dụng chính sách định tuyến hoặc bảo mật. Để tính đúng, cần xác định prefix, tìm network address, broadcast address, dải host và kiểm tra hai địa chỉ có cùng prefix mạng hay không.

## 1. Địa chỉ IPv4 và prefix CIDR

IPv4 có độ dài 32 bit, thường được viết thành bốn octet thập phân, mỗi octet có giá trị từ 0 đến 255.

Ví dụ:

```text
192.168.10.70
11000000.10101000.00001010.01000110
```

Địa chỉ được chia thành hai phần logic:

- **Network prefix:** xác định mạng hoặc subnet.
- **Host portion:** xác định giao diện trong subnet đó.

Ranh giới giữa hai phần được chỉ ra bằng **prefix length**. Ký hiệu CIDR viết prefix sau dấu gạch chéo, ví dụ `192.168.10.70/26`. Số `26` có nghĩa 26 bit đầu là bit mạng và 6 bit còn lại là bit host.

IPv4 có 32 bit nên số bit host là:

\[
h = 32 - p
\]

Trong đó `p` là prefix length. Subnet mask tương ứng có `p` bit 1 liên tiếp từ trái sang phải, tiếp theo là các bit 0.

## 2. Subnet mask và cách đọc prefix

Subnet mask có cùng độ dài 32 bit với địa chỉ IPv4. Các bit 1 đánh dấu phần mạng; các bit 0 đánh dấu phần host.

| Prefix | Subnet mask | Số bit host | Tổng số địa chỉ |
| ---: | --- | ---: | ---: |
| `/24` | `255.255.255.0` | 8 | 256 |
| `/25` | `255.255.255.128` | 7 | 128 |
| `/26` | `255.255.255.192` | 6 | 64 |
| `/27` | `255.255.255.224` | 5 | 32 |
| `/28` | `255.255.255.240` | 4 | 16 |
| `/29` | `255.255.255.248` | 3 | 8 |
| `/30` | `255.255.255.252` | 2 | 4 |

Ví dụ, `/26` có dạng nhị phân:

```text
11111111.11111111.11111111.11000000
   255      255      255      192
```

Hai bit đầu của octet cuối thuộc network prefix; sáu bit còn lại thuộc host portion.

Prefix có thể bắt đầu hoặc kết thúc ở giữa một octet. Không nên giả định subnet luôn chia đúng tại ranh giới `.`. Các prefix `/20`, `/23`, `/27` đều hợp lệ và thường gặp trong thiết kế mạng.

## 3. Network address được tính bằng phép AND

Để tìm địa chỉ mạng, lấy địa chỉ IP thực hiện phép AND theo từng bit với subnet mask:

\[
\text{Network address} = \text{IP address} \;\text{AND}\; \text{Subnet mask}
\]

AND cho kết quả 1 chỉ khi cả hai bit tương ứng đều là 1. Do các bit host của mask bằng 0, phép AND xóa phần host và giữ lại phần prefix.

Ví dụ `192.168.10.70/26`:

```text
IP:    11000000.10101000.00001010.01000110
Mask:  11111111.11111111.11111111.11000000
       ----------------------------------- AND
Net:   11000000.10101000.00001010.01000000

       192.168.10.64
```

Vậy network address là `192.168.10.64/26`.

## 4. Broadcast address và dải host IPv4

Trong subnet IPv4 thông thường có prefix từ `/1` đến `/30`, hai địa chỉ có ý nghĩa đặc biệt:

- **Network address:** tất cả bit host bằng 0, đại diện cho subnet.
- **Directed broadcast address:** tất cả bit host bằng 1, đại diện cho broadcast tới subnet.

Broadcast address có thể tính bằng cách đặt toàn bộ bit host thành 1. Một cách viết tương đương là:

\[
\text{Broadcast} = \text{Network} \;\text{OR}\; \text{Wildcard mask}
\]

Wildcard mask là phần đảo bit của subnet mask trong 32 bit.

Với subnet thông thường `/1` đến `/30`:

\[
\text{Số địa chỉ host dùng được} = 2^{32-p} - 2
\]

Hai địa chỉ bị trừ là network address và broadcast address. Dải host thường dùng bắt đầu từ `network + 1` và kết thúc ở `broadcast - 1`.

### Ví dụ đầy đủ: `192.168.10.70/26`

Ta đã tính được network address là `192.168.10.64`. Prefix `/26` có 6 bit host, tức tổng cộng \(2^6 = 64\) địa chỉ. Subnet này chạy từ `.64` tới `.127`:

| Thuộc tính | Giá trị |
| --- | --- |
| Địa chỉ đã cho | `192.168.10.70/26` |
| Subnet mask | `255.255.255.192` |
| Network address | `192.168.10.64` |
| Broadcast address | `192.168.10.127` |
| Host đầu tiên | `192.168.10.65` |
| Host cuối cùng | `192.168.10.126` |
| Tổng số địa chỉ | 64 |
| Host IPv4 thông thường dùng được | 62 |

```text
192.168.10.64                              192.168.10.127
       |-------------------------------------------|
       Network     Host addresses        Broadcast
       .64         .65 ... .126           .127
```

Địa chỉ `192.168.10.70` là một host hợp lệ trong subnet này vì nó nằm giữa `.65` và `.126`.

## 5. Cách tính nhanh bằng block size

Khi prefix không kết thúc đúng ranh giới octet, có thể tính nhanh bằng **block size**.

1. Viết subnet mask theo dạng thập phân.
2. Tìm octet đầu tiên có giá trị khác 255 và khác 0.
3. Tính block size của octet đó: `256 - giá trị mask tại octet`.
4. Chia giá trị octet của IP cho block size; lấy bội số thấp nhất không vượt quá giá trị đó để tìm đầu subnet.
5. Broadcast nằm ở cuối block: đầu block cộng block size trừ 1, các octet phía sau bằng 255.

Ví dụ `172.16.35.123/20`:

- `/20` tương ứng mask `255.255.240.0`.
- Octet thứ ba có mask `240`, nên block size là `256 - 240 = 16`.
- Các block của octet thứ ba là `0–15`, `16–31`, `32–47`, `48–63` và tiếp tục.
- Giá trị `35` thuộc block `32–47`.

Kết quả:

| Thuộc tính | Giá trị |
| --- | --- |
| Địa chỉ | `172.16.35.123/20` |
| Subnet mask | `255.255.240.0` |
| Network address | `172.16.32.0` |
| Broadcast address | `172.16.47.255` |
| Host đầu tiên | `172.16.32.1` |
| Host cuối cùng | `172.16.47.254` |
| Tổng số địa chỉ | 4096 |
| Host IPv4 thông thường dùng được | 4094 |

Block size chỉ áp dụng trực tiếp ở octet có ranh giới prefix. Nếu prefix kết thúc đúng ranh giới octet, những octet host phía sau sẽ chạy từ 0 đến 255.

## 6. Chia một mạng thành nhiều subnet

Subnetting thường lấy một số bit host ban đầu để mở rộng network prefix. Số bit lấy thêm gọi là **borrowed bits**.

Nếu một mạng `/p` được chia thành subnet `/q`, với `q > p`:

\[
\text{Số subnet} = 2^{q-p}
\]

Mỗi subnet có:

\[
\text{Số địa chỉ mỗi subnet} = 2^{32-q}
\]

Với subnet IPv4 thông thường `/1` đến `/30`, số host dùng được thường là số địa chỉ mỗi subnet trừ 2.

### Ví dụ: chia `192.168.10.0/24` thành bốn subnet `/26`

Mạng ban đầu `/24` có 8 bit host. Đổi thành `/26` nghĩa là mượn 2 bit để đánh số subnet:

- Số subnet: \(2^2 = 4\).
- Mỗi subnet có \(2^6 = 64\) địa chỉ.
- Mỗi subnet có 62 địa chỉ host IPv4 thông thường dùng được.

| Subnet | Network address | Dải host dùng được | Broadcast |
| --- | --- | --- | --- |
| 1 | `192.168.10.0/26` | `.1 – .62` | `.63` |
| 2 | `192.168.10.64/26` | `.65 – .126` | `.127` |
| 3 | `192.168.10.128/26` | `.129 – .190` | `.191` |
| 4 | `192.168.10.192/26` | `.193 – .254` | `.255` |

Các subnet không chồng lấn và bao phủ toàn bộ dải địa chỉ của mạng `/24` ban đầu.

### Công thức tổng quát

Nếu có `b` bit host được mượn để tạo subnet:

\[
\text{Số subnet} = 2^b
\]

\[
\text{Số bit host còn lại} = h-b
\]

\[
\text{Số địa chỉ mỗi subnet} = 2^{h-b}
\]

Trong các bài tập hiện đại, thường dùng toàn bộ tổ hợp subnet bit. Quy tắc cũ loại bỏ subnet all-zero và all-ones không còn được áp dụng trong CIDR hiện đại.

## 7. VLSM: chia subnet với kích thước khác nhau

**VLSM (Variable Length Subnet Mask)** cho phép chia cùng một mạng thành các subnet có prefix khác nhau. Cách này tránh cấp một subnet lớn cho nhóm chỉ cần ít địa chỉ.

Giả sử mạng `192.168.50.0/24` cần cấp cho ba nhóm:

- Nhóm A cần khoảng 100 host.
- Nhóm B cần khoảng 50 host.
- Nhóm C cần khoảng 20 host.

Chọn subnet nhỏ nhất đáp ứng nhu cầu, tính cả network và broadcast IPv4 thông thường:

- 100 host cần `/25`: 128 địa chỉ, 126 host dùng được.
- 50 host cần `/26`: 64 địa chỉ, 62 host dùng được.
- 20 host cần `/27`: 32 địa chỉ, 30 host dùng được.

Phân bổ từ subnet lớn nhất trước:

| Nhóm | Subnet được cấp | Dải host dùng được | Broadcast | Sức chứa host |
| --- | --- | --- | --- | ---: |
| A | `192.168.50.0/25` | `.1 – .126` | `.127` | 126 |
| B | `192.168.50.128/26` | `.129 – .190` | `.191` | 62 |
| C | `192.168.50.192/27` | `.193 – .222` | `.223` | 30 |

Phần `192.168.50.224/27` còn lại chưa được cấp trong ví dụ. Khi thiết kế VLSM, cần bảo đảm mỗi network address thỏa ranh giới của prefix và các subnet không chồng lấn.

## 8. Xác định hai máy có cùng subnet hay không

Nếu hai máy dùng cùng subnet mask/prefix, có thể tính network address của từng máy rồi so sánh:

\[
N_1 = IP_1 \;\text{AND}\; Mask
\]

\[
N_2 = IP_2 \;\text{AND}\; Mask
\]

Hai địa chỉ thuộc cùng subnet khi:

\[
N_1 = N_2
\]

### Ví dụ 1: cùng mạng `/26`

Máy A: `192.168.10.70/26`  
Máy B: `192.168.10.120/26`

Cả hai đều có network address `192.168.10.64/26`, nên chúng thuộc cùng subnet.

### Ví dụ 2: khác mạng `/26`

Máy A: `192.168.10.70/26`  
Máy C: `192.168.10.130/26`

- Máy A thuộc `192.168.10.64/26`.
- Máy C thuộc `192.168.10.128/26`.

Hai network address khác nhau nên hai máy không thuộc cùng subnet `/26`.

### Khi subnet mask của hai máy khác nhau

Không thể chỉ so sánh địa chỉ IP rồi kết luận. Mỗi máy quyết định đích có nằm trên link cục bộ hay không dựa trên prefix và bảng định tuyến của chính nó. Cấu hình mask không nhất quán có thể khiến một máy gửi trực tiếp qua ARP trong khi máy kia lại gửi qua default gateway.

Ví dụ:

- Máy A: `192.168.10.70/24`.
- Máy B: `192.168.10.130/26`.

Máy A tính mạng cục bộ là `192.168.10.0/24` nên coi địa chỉ B nằm trong mạng trực tiếp. Máy B tính mạng cục bộ là `192.168.10.128/26`; địa chỉ A nằm ngoài subnet đó nên B coi A là đích cần đi qua router. Đây là cấu hình không nhất quán và có thể gây kết nối bất đối xứng hoặc lỗi giao tiếp.

Trong bài tập, hãy dùng cùng prefix nếu đề bài yêu cầu kiểm tra hai host có cùng subnet. Trong hệ thống thật, cần kiểm tra mask của từng giao diện và routing table.

## 9. Cùng subnet thì ARP; khác subnet thì gửi tới gateway

Trên IPv4 Ethernet, host thường dùng subnet mask để quyết định cách gửi gói:

1. Host lấy địa chỉ đích và áp dụng mask của giao diện gửi.
2. Nếu đích thuộc subnet cục bộ, host cần tìm MAC của chính host đích bằng ARP (nếu chưa có trong ARP cache), rồi gửi frame trực tiếp.
3. Nếu đích nằm ngoài subnet, host chọn next hop theo routing table, thường là default gateway.
4. Host dùng ARP để tìm MAC của gateway trên link cục bộ rồi gửi frame tới gateway. Địa chỉ IP đích trong gói vẫn là địa chỉ của máy ở mạng xa.

```mermaid
flowchart TD
    A[Ứng dụng cần gửi IPv4 packet] --> B[Tra địa chỉ đích với prefix của interface]
    B --> C{Đích thuộc subnet cục bộ?}
    C -->|Có| D[ARP tìm MAC của host đích]
    C -->|Không| E[Tra routing table / chọn gateway]
    E --> F[ARP tìm MAC của next-hop gateway]
    D --> G[Đóng Ethernet frame gửi trực tiếp]
    F --> H[Đóng Ethernet frame gửi tới router]
```

ARP phân giải IPv4 address thành địa chỉ MAC trên link cục bộ. ARP không tìm MAC của một máy ở mạng xa; trong trường hợp đó, host tìm MAC của next hop.

Hai máy cùng subnet theo cấu hình IP thường có thể giao tiếp trực tiếp ở lớp liên kết nếu chúng nằm trên cùng broadcast domain và không có chính sách chặn. Ngược lại, hai máy khác subnet thường cần router hoặc thiết bị lớp 3 để chuyển tiếp.

## 10. Network address, broadcast và các prefix đặc biệt

Quy tắc trừ 2 địa chỉ phù hợp với subnet IPv4 thông thường có ít nhất hai bit host, từ `/1` tới `/30`. Một số prefix có cách dùng đặc biệt:

- **`/31`:** có đúng 2 địa chỉ. Theo RFC 3021, trên liên kết point-to-point IPv4, cả hai địa chỉ có thể được dùng làm địa chỉ endpoint; không dành riêng một network và một broadcast address theo cách subnet multi-access truyền thống.
- **`/32`:** chỉ một địa chỉ. Thường dùng làm host route hoặc địa chỉ loopback/định tuyến tới một host; không có dải host nhiều địa chỉ.
- **`/0`:** bao phủ toàn bộ không gian IPv4 và thường được dùng làm default route (`0.0.0.0/0`).

Không nên áp dụng công thức `2^h - 2` máy móc cho `/31` và `/32`. Cách diễn giải phụ thuộc mục đích sử dụng và quy tắc của giao thức.

Các địa chỉ như `127.0.0.0/8` dành cho loopback, `169.254.0.0/16` dành cho IPv4 link-local, và các dải private như `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` có mục đích sử dụng riêng. Một địa chỉ nằm trong dải private không tự xác định subnet cụ thể; vẫn cần prefix được cấu hình.

## 11. Subnetting trong IPv6

IPv6 có địa chỉ dài 128 bit và dùng prefix length tương tự CIDR, ví dụ `2001:db8:1234:5600::10/64`. Phép so sánh prefix vẫn dựa trên các bit đầu tiên của địa chỉ.

Một số điểm khác IPv4:

- IPv6 không dùng broadcast; multicast đảm nhiệm nhiều chức năng phân phối tới nhóm.
- Không áp dụng quy tắc IPv4 trừ network address và broadcast address để tính số host IPv6.
- `/64` rất phổ biến trên LAN IPv6, đặc biệt trong môi trường SLAAC, nhưng không phải mọi loại mạng IPv6 đều bắt buộc dùng `/64`.
- Router quảng bá prefix bằng Router Advertisement (RA); host có thể tạo địa chỉ bằng SLAAC hoặc dùng DHCPv6 tùy thiết kế.

Ví dụ, hai địa chỉ `2001:db8:abcd:1200::10/64` và `2001:db8:abcd:1200::20/64` có cùng 64 bit prefix nên thuộc cùng subnet `/64`. Địa chỉ `2001:db8:abcd:1201::10/64` thuộc prefix khác.

Với prefix `/56`, có thể chia thành \(2^{64-56}=256\) subnet `/64`. Ví dụ các subnet có dạng `2001:db8:1234:5600::/64` tới `2001:db8:1234:56ff::/64`.

## 12. Kiểm tra cấu hình trên hệ điều hành

### Linux

```bash
ip -4 addr show
ip route
ip route get 192.168.10.130
```

- `ip -4 addr show` hiển thị IPv4 address và prefix của các giao diện.
- `ip route` hiển thị routing table và default route.
- `ip route get` cho biết kernel chọn đường đi và next hop nào cho một đích cụ thể.

Nếu có công cụ `ipcalc`, có thể dùng để tính network, broadcast và dải host:

```bash
ipcalc 192.168.10.70/26
```

`ipcalc` là công cụ bổ sung, có thể chưa được cài sẵn trên hệ thống.

### Windows

```powershell
ipconfig /all
route print
```

`ipconfig /all` cho biết IPv4 address, subnet mask và default gateway. `route print` hiển thị routing table để xác định đường đi.

Ping thành công hoặc thất bại không tự chứng minh hai máy cùng hay khác subnet: firewall, VLAN, route, ACL và trạng thái thiết bị đều có thể ảnh hưởng. Cần đọc địa chỉ, prefix và routing table.

## 13. Những lỗi thường gặp khi chia subnet

- **Nhầm số bit prefix với số bit host:** `/26` có 26 bit mạng và 6 bit host, không phải ngược lại.
- **Quên đổi mask sang nhị phân:** điều này dễ gây sai khi prefix kết thúc giữa một octet.
- **Tính block size sai:** dùng `256 - mask_octet` tại octet có ranh giới prefix, không phải tùy ý lấy octet cuối.
- **Coi network address là host:** với subnet IPv4 thông thường, địa chỉ có toàn bit host bằng 0 là network address.
- **Coi broadcast là host:** với subnet IPv4 thông thường, địa chỉ có toàn bit host bằng 1 là broadcast.
- **Trừ 2 với mọi prefix:** `/31` và `/32` có quy tắc sử dụng riêng.
- **Chia subnet không căn biên:** network address của subnet phải nằm đúng bội số block size.
- **Cấp phát VLSM không theo kích thước:** có thể làm các subnet chồng lấn hoặc để lại khoảng trống khó sử dụng.
- **So sánh IP mà bỏ qua mask:** hai IP gần nhau có thể ở hai subnet khác nhau; hai IP cách nhau nhiều vẫn có thể cùng subnet nếu prefix đủ ngắn.
- **Cho rằng cùng subnet luôn có thể ping:** VLAN, firewall, ACL và lỗi lớp liên kết vẫn có thể ngăn kết nối.
- **Nhầm ARP tìm MAC của máy ở mạng xa:** ARP chỉ phân giải địa chỉ IPv4 trên link cục bộ; host tìm MAC của gateway khi gửi tới mạng khác.

## 14. Quy trình giải bài toán subnet

Khi đề bài cho một địa chỉ IPv4 và prefix, hãy thực hiện theo thứ tự:

1. Xác định prefix `p` và tính số bit host `h = 32 - p`.
2. Đổi prefix thành subnet mask.
3. Tính network address bằng phép AND giữa IP và mask.
4. Đặt tất cả bit host bằng 1 để tìm broadcast address (với subnet thông thường `/1` đến `/30`).
5. Tính tổng địa chỉ `2^h` và số host dùng được `2^h - 2` nếu áp dụng quy tắc subnet thông thường.
6. Xác định host đầu tiên và cuối cùng.
7. Nếu chia subnet, tính số bit mượn, số subnet và kích thước mỗi subnet.
8. Nếu kiểm tra hai host, áp dụng cùng mask lên từng địa chỉ rồi so sánh network address.
9. Nếu cấu hình thật có prefix khác nhau, kiểm tra quyết định local/remote theo từng host và routing table.

## 15. Bài tập tự kiểm tra

### Bài 1

Cho `192.168.1.100/27`. Hãy tìm subnet mask, network address, broadcast address và dải host dùng được.

**Lời giải:** `/27` có mask `255.255.255.224`, block size 32 ở octet cuối. Các block là `0–31`, `32–63`, `64–95`, `96–127`, `128–159`... Địa chỉ `.100` thuộc block `96–127`.

- Network: `192.168.1.96`.
- Broadcast: `192.168.1.127`.
- Host range: `192.168.1.97 – 192.168.1.126`.
- Host dùng được: \(2^5 - 2 = 30\).

### Bài 2

Hai máy `10.20.4.10/23` và `10.20.5.200/23` có cùng subnet không?

**Lời giải:** `/23` có mask `255.255.254.0`, block size 2 ở octet thứ ba. Các giá trị octet thứ ba 4 và 5 cùng thuộc block `4–5`. Cả hai có network address `10.20.4.0/23`, nên cùng subnet.

### Bài 3

Chia `192.168.8.0/24` thành 8 subnet bằng nhau. Prefix mới và số host thông thường mỗi subnet là bao nhiêu?

**Lời giải:** cần 3 bit subnet vì \(2^3=8\). Prefix mới là `/27`. Mỗi subnet có 5 bit host, tức \(2^5=32\) địa chỉ và 30 host thông thường dùng được.

## Ghi nhớ

- Prefix CIDR xác định số bit mạng; subnet mask là cách biểu diễn 32 bit của prefix IPv4.
- Network address được tính bằng `IP AND mask`; broadcast address đặt toàn bộ bit host thành 1 trong subnet IPv4 thông thường.
- Với prefix `/1` đến `/30`, số host IPv4 thông thường dùng được là \(2^{32-p}-2\); `/31` và `/32` có quy tắc riêng.
- Block size giúp tìm nhanh network và broadcast khi prefix kết thúc giữa một octet.
- Chia mạng `/p` thành subnet `/q` tạo \(2^{q-p}\) subnet nếu dùng toàn bộ tổ hợp bit subnet.
- VLSM cấp các prefix khác nhau theo nhu cầu; nên phân bổ subnet lớn trước và căn đúng ranh giới.
- Hai máy cùng subnet khi network address tính bằng cùng mask giống nhau; nếu mask khác, cần xem quyết định định tuyến của từng host.
- Cùng subnet IPv4 thường ARP trực tiếp tới MAC đích; khác subnet thì gửi frame tới MAC của next-hop gateway.
- IPv6 dùng prefix tương tự nhưng không có broadcast và không áp dụng công thức trừ hai địa chỉ như IPv4.
