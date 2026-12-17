# Cấu hình Wi-Fi và bảo vệ thông tin xác thực

## 1. Kết nối Wi-Fi có nhiều bước

Một máy Ubuntu có thể nhìn thấy tên mạng nhưng chưa xác thực được. Nó cũng có thể đã kết nối với access point mà chưa nhận IP, hoặc có IP nhưng DNS/ứng dụng vẫn lỗi.

~~~text
Phần cứng, driver và radio khả dụng
  → phát hiện đúng mạng/AP
    → association và xác thực theo chế độ bảo mật
      → cấu hình IPv4/IPv6
        → route và DNS
          → kết nối ứng dụng cần dùng
~~~

Netplan mô tả kết nối; backend và thành phần Wi-Fi thực hiện công việc theo hỗ trợ. Credential có thể tồn tại trong YAML, profile sinh ra, key file, backup và các nguồn quản trị khác.

Sau bài này, bạn có thể:

- Nhận diện interface Wi-Fi thật và backend đang quản lý.
- Viết cấu trúc Netplan cho Wi-Fi Personal theo cấu hình AP đã biết.
- Phân biệt SSID, BSSID, passphrase, PSK và Enterprise.
- Giữ secret khỏi command history, log và tài liệu chia sẻ.
- Đặt quyền đúng cho YAML, backup và private key.
- Áp thử từ console với phương án hoàn nguyên.
- Phân biệt lỗi radio/xác thực với DHCP, route và DNS.
- Xác định dữ kiện bắt buộc trước khi dùng Enterprise có xác minh certificate.

Lab dùng thiết bị Wi-Fi riêng và AP thử được phép, không dùng mật khẩu mạng công ty hay tài khoản cá nhân quan trọng. Không tắt xác minh certificate để làm kết nối thành công.

## 2. Phần cứng và chủ quản cấu hình

### 2.1. Ethernet ảo trong VM chưa phải Wi-Fi

VM trên laptop dùng Wi-Fi thường chỉ thấy Ethernet ảo từ hypervisor. Nó không tự association trực tiếp với AP.

Cần máy thử có wireless card được Linux nhận, hoặc USB Wi-Fi passthrough phù hợp vào VM. Driver/firmware và chế độ kết nối phải được hỗ trợ.

Với công cụ đã có:

~~~bash
ip -br link
iw dev
rfkill list
~~~

Iw giúp nhận diện wireless interface; rfkill cho biết trạng thái radio. Nếu thiếu công cụ, ghi giới hạn thay vì đoán enp1s0 là Wi-Fi vì host ngoài dùng sóng.

Xem [Linux Wireless: iw](https://wireless.docs.kernel.org/en/latest/en/users/documentation/iw.html). Bài không đổi mode card hoặc tạo monitor interface.

### 2.2. Soft block khác hard block

Radio có thể bị chặn bởi phần mềm, công tắc vật lý, firmware hoặc policy. Unblock phần mềm không bảo đảm gỡ hard block.

Không dùng `rfkill unblock all` làm bước mặc định: nó có thể thay nhiều radio ngoài phạm vi. Đọc đúng device và xử lý theo quyền của máy thử. Xem [rfkill(8)](https://man7.org/linux/man-pages/man8/rfkill.8.html).

YAML đúng không thay được công tắc phần cứng hoặc driver không hỗ trợ.

### 2.3. Renderer và thành phần xác thực

| Renderer | Vai trò cần hiểu |
|---|---|
| NetworkManager | Quản lý device/profile, phối hợp thành phần Wi-Fi theo build/config |
| networkd | Quản lý IP/route; association/authentication cần wpa_supplicant và cấu hình/service phối hợp |
| Cơ chế khác | Xác định ownership trước khi thêm Netplan |

Systemd-networkd không tự có native Wi-Fi authentication. Netplan nêu yêu cầu wpasupplicant cho nhánh networkd trong [Wi-Fi Reference](https://netplan.readthedocs.io/en/stable/netplan-yaml/#properties-for-device-type-wifis).

Không chạy thêm wpa_supplicant độc lập trên radio đang do NM hoặc service Netplan quản lý. Không chuyển renderer chỉ để copy ví dụ; chuyển quyền quản lý là thay đổi riêng cần baseline và recovery.

### 2.4. Desktop có thể lưu qua Netplan

Trên Ubuntu có tích hợp phù hợp, thay đổi GUI/nmcli có thể được lưu thành YAML 90-NM theo UUID và sinh profile runtime. Không coi GUI và Netplan luôn tách rời.

Đọc bản gói, profile/ID/match và nguồn bền vững trước khi sửa; xem [Netplan Desktop Integration](https://netplan.readthedocs.io/en/stable/netplan-everywhere/).

File trong /run có thể là output được sinh lại. Một YAML cũng có thể do automation/profile API sinh, không phải file thủ công để ghi đè tùy ý.

## 3. SSID, BSSID và chế độ bảo mật

### 3.1. Tên mạng chưa xác thực danh tính

SSID là định danh mạng, cần đúng nội dung gồm chữ hoa/thường, khoảng trắng và ký tự liên quan. Nhiều AP có thể quảng bá cùng SSID cho roaming; thiết bị khác cũng có thể dùng cùng tên.

BSSID thường xác định một BSS/radio AP theo ngữ cảnh, không phải password, gateway hay UUID profile. Một AP có thể có nhiều BSSID.

Lock BSSID có thể ảnh hưởng roaming và phụ thuộc driver; nó không thay xác thực mật mã. Không coi SSID/BSSID quen thuộc như bằng chứng đủ về trust.

### 3.2. Hidden không phải mã hóa

Hidden SSID thay cách phát hiện/quảng bá tên, không biến mạng open thành mạng được WPA bảo vệ. Client có thể phát probe tên rõ, có tác động riêng tư.

Chỉ dùng hidden true khi mạng thật yêu cầu. Các giới hạn được mô tả trong [NetworkManager Wi-Fi Settings](https://networkmanager.dev/docs/api/latest/settings-802-11-wireless.html).

Band/channel/regulatory-domain phải phù hợp thiết bị và nơi sử dụng. Không lấy countrycode của ví dụ để vượt một hạn chế regulatory.

### 3.3. Các nhóm xác thực

| Nhóm | Thông tin cần | Điều cần kiểm tra |
|---|---|---|
| Open truyền thống | SSID, không shared password Wi-Fi | Không có bảo vệ WPA chỉ vì có IP/captive portal |
| WPA2-Personal/PSK phù hợp | SSID và passphrase/PSK | Mode/cipher/policy tương thích, secret đúng |
| WPA3-Personal/SAE | SSID và SAE passphrase | AP, driver, supplicant/backend, PMF và policy |
| Enterprise/802.1X | EAP method, identity, trust/server identity; password hoặc key/cert tùy loại | Profile tổ chức, xác minh certificate và vòng đời credential |

Password Wi-Fi không phải password captiveportal. Mã hóa link và TLS ứng dụng cũng là hai lớp khác nhau.

AP WPA3-only cần stack/config hỗ trợ; không hạ mode AP hoặc bỏ policy chỉ để mẫu PSK cũ connect được.

### 3.4. Passphrase và PSK đều cần bảo vệ

Trong WPA-PSK truyền thống, có passphrase 8–63 ký tự ASCII hoặc khóa 64 hex theo cơ chế/backend. SAE có quy tắc khác; không dùng định dạng PSK làm luật chung.

PSK suy ra không phải một bản mật khẩu an toàn để công khai. Trong ngữ cảnh PSK/SSID tương ứng, nó là credential dùng được, cần bảo vệ như secret.

Không tráo hash của một EAP method với PSK. Xem [NetworkManager Wireless Security](https://networkmanager.dev/docs/api/latest/settings-802-11-wireless-security.html) theo key management. Lab không in passphrase/PSK vào báo cáo.

## 4. Cấu trúc Netplan cho Wi-Fi Personal

### 4.1. PSK và DHCPv4

Mẫu để đọc và thay giá trị trong editor local, không chạy nguyên placeholder:

~~~yaml
network:
  version: 2
  renderer: networkd
  wifis:
    wlp2s0:
      dhcp4: true
      access-points:
        'LAB_WIFI_SSID':
          password: 'THAY_BANG_PASSPHRASE_LAB_TAI_MAY'
~~~

`wifis` khác `ethernets`. Wlp2s0 là tên/ID ví dụ, phải match đúng device thật. Key của access-points là SSID, không phải BSSID.

Password là shorthand cho Personal PSK theo hỗ trợ. DHCPv4 là bước IP sau link/authentication, không thay association.

Cấu trúc theo [Netplan Examples](https://netplan.readthedocs.io/en/stable/examples/#how-to-connect-to-your-computer-to-your-home-wi-fi-network). Mẫu không tự chứng minh đạt WPA3-only hoặc Enterprise.

### 4.2. Auth block

Dạng biểu diễn PSK tương ứng:

~~~yaml
access-points:
  'LAB_WIFI_SSID':
    auth:
      key-management: psk
      password: 'THAY_BANG_PASSPHRASE_LAB_TAI_MAY'
~~~

Không đặt password shorthand và auth block mâu thuẫn. Chọn cấu trúc đúng schema.

Key-management sae chỉ được triển khai khi đã kiểm tra hỗ trợ AP/driver/supplicant/backend/version. Đổi chữ psk thành sae chưa là nâng cấp hoàn tất.

Generate thành công chưa chứng minh association hay policy cipher/PMF thực. Cần state/log và yêu cầu AP/tổ chức.

### 4.3. Quoting và secret không phải shell variable

Dùng spaces, không tab. Với single-quoted scalar, apostrophe bên trong được viết hai lần:

~~~yaml
password: 'fake-lab-it''s-only-an-example'
~~~

Đây là chuỗi giả để học cú pháp. Không bỏ ký tự trong secret thật để YAML dễ viết.

Netplan không tự thay biến môi trường như shell. `password: '${WIFI_PASSWORD}'` là chuỗi literal ở tầng này, không phải secret injection mặc định.

Không đưa secret vào echo/heredoc, argument netplan set hoặc command line NM để tiện copy. Nhánh sửa file của lab nhập trực tiếp trong editor local có quyền hạn chế.

### 4.4. Open và hidden chỉ khi có chủ đích

Open AP có thể được khai báo:

~~~yaml
access-points:
  'LAB_OPEN_NETWORK': {}
~~~

Nếu không có password/auth, không coi open là fallback phù hợp khi thiếu credential. Hidden nằm trong entry SSID theo schema; không thêm hidden để chữa mọi lỗi không thấy AP.

Bài không tạo AP/hotspot và không dùng open làm lab chính. Thiết bị là client/infrastructure.

### 4.5. IP, route và DNS là lớp sau

Thêm dhcp6/accept-ra theo hạ tầng không sửa sai PSK hoặc lỗi EAP. Sau xác thực, kiểm chứng từng family: address usable, route, resolver và ứng dụng.

IPv6 global thiếu có thể do RA/DHCPv6 chưa được cung cấp, không nhất thiết lỗi Wi-Fi secret. Lab chính dùng DHCPv4 để tập trung cấu hình và credential, không tuyên bố kiểm thử đầy đủ dual stack.

## 5. Bảo vệ credential trong toàn bộ vòng đời

### 5.1. Mode 0600 là kiểm soát local, không phải mã hóa

Netplan có thể lưu password cùng cấu hình YAML. Tài liệu khuyến nghị YAML thuộc root, chỉ root đọc/ghi; xem [Netplan Security](https://netplan.readthedocs.io/en/stable/security/).

Ví dụ kiểm tra đúng file đã xác minh:

~~~bash
sudo stat -c 'name=%n type=%F owner=%U:%G mode=%a' -- "$wifi_cfg"
~~~

Với file quản trị hệ thống của lab, kỳ vọng root:root, mode 600. Nếu cần sửa quyền, chỉ sửa file đó sau khi đã xác minh đúng đường dẫn/loại file:

~~~bash
sudo chown root:root -- "$wifi_cfg"
sudo chmod 0600 -- "$wifi_cfg"
~~~

Không chmod hàng loạt mọi YAML của gói/automation theo một glob chưa kiểm tra. Chính sách với các nguồn khác cần được xử lý đúng chủ quản.

Quyền 0600 không mã hóa dữ liệu trên storage. Root, backup agent hoặc người đọc được đĩa ngoại tuyến theo mô hình bảo vệ của máy vẫn có thể tiếp cận nội dung. Cần bảo vệ storage, backup và thiết bị theo yêu cầu thực.

### 5.2. Không chỉ file nguồn chứa secret

Các vị trí cần xem theo thiết kế:

| Nơi có thể có bản sao | Cách quản lý |
|---|---|
| Netplan YAML | Quyền hạn chế, nguồn có thẩm quyền rõ |
| Profile/supplicant config sinh ra | Không công khai, không sửa như nguồn bền vững |
| Editor swap/backup/temporary files | Dùng môi trường editor được quản lý, tránh sao lưu rộng |
| Bản backup thay đổi | Ngoài thư mục merge, thư mục root-only, retention rõ |
| Image/snapshot/backup hệ thống | Bảo vệ truy cập và khóa theo policy |
| Git, ticket, chat, ảnh chụp | Không đưa credential thật vào |
| Command history/argv/environment | Không dùng như nơi vận chuyển secret tùy tiện |
| Log/debug output | Chọn phạm vi, kiểm tra nội dung trước chia sẻ |

Một secret đã bị đưa vào Git không hết lộ chỉ vì commit sau xóa dòng. Nếu lộ thật, cần thay/revoke credential theo quy trình và xử lý các bản sao; không chỉ đổi mode file hiện tại.

Không đưa secret vào các trường mô tả/passthrough không dành cho secret. Một số output/service metadata có thể được đọc rộng hơn dữ liệu credential chuyên biệt.

### 5.3. Các thao tác đọc có thể làm lộ nội dung

`sudo netplan get` không có nhánh có thể in toàn bộ cây gồm password. `cat` YAML, ảnh editor hoặc bản diff cũng có thể lộ.

Lệnh nmcli `--show-secrets` chủ đích hiển thị secrets theo ngữ nghĩa; không dùng cho báo cáo thông thường. Password không hiện trong một bảng status không chứng minh nó không được lưu.

Khi cần xác minh, đọc tại console riêng, chỉ truy vấn các khóa không nhạy cảm hoặc kiểm tra cấu trúc bằng công cụ phù hợp. Không pipe một output secret qua lệnh redaction đơn giản rồi mặc định mọi secret đã được xóa, nhất là YAML nhiều dòng/key khác nhau.

Báo cáo ghi “credential được nhập cục bộ, không đưa vào báo cáo” và metadata quyền file; không cần chép giá trị để chứng minh đã cấu hình.

### 5.4. Prompt tương tác của NetworkManager

Với NetworkManager đang là chủ quản, `nmcli --ask` có thể hỏi thông tin còn thiếu, giúp tránh đặt password trực tiếp trong argument. Ví dụ ý tưởng trên máy thử được phép:

~~~bash
nmcli --ask device wifi connect 'LAB_WIFI_SSID' ifname "$wifi_if"
~~~

Đây là lệnh thay đổi: có thể tạo/activate profile và đổi đường mạng. Không chạy trong lúc nhánh YAML lab đang dùng networkd hoặc một nguồn khác kiểm soát cùng radio.

Ask giảm một kiểu lộ qua command line, không tự chứng minh secret không được lưu trên đĩa. Cách lưu còn phụ thuộc profile flags, secret agent/keyring, integration và chính sách. Không bật show-secrets cùng lúc.

Xem [nmcli Manual](https://networkmanager.dev/docs/api/latest/nmcli.html) về ask và show-secrets. Nếu dùng GUI/keyring, cần biết profile có thể dùng trước login/ở boot không và account nào sở hữu credential.

### 5.5. Secret agent/keyring không thay mọi yêu cầu headless

Một profile yêu cầu người dùng/agent cung cấp secret có thể không tự kết nối khi chưa đăng nhập. Một server headless cần credential truy cập được theo cơ chế và quyền được thiết kế.

Ngược lại, lưu secret system-wide chỉ để “auto-connect mọi lúc” có thể không phù hợp chính sách của người dùng. Phải chọn theo mục tiêu, không có một cấu hình keyring chung đúng cho mọi máy.

Không giả định YAML hỗ trợ một password-file/environment reference bất kỳ. Chỉ dùng cơ chế được schema/backend chính thức hỗ trợ, và kiểm chứng cả nguồn lẫn file sinh.

### 5.6. Backup và xóa có giới hạn

Giữ backup để hoàn nguyên trong cửa sổ thay đổi, nhưng backup chứa credential cũng là secret. Đặt nó ngoài thư mục Netplan đọc và trong thư mục root-only.

Xóa file không bảo đảm xóa mọi bản dữ liệu khỏi snapshot, SSD hoặc backup. Không chạy wipe trên một thiết bị mạng/hệ thống đang dùng để dọn một bài lab.

Khi không cần nữa, thu hồi file thử theo policy và đổi passphrase AP thử nếu nó đã được chia sẻ rộng hoặc có nguy cơ lộ. Thu hồi/revoke credential quan trọng hơn chỉ xóa một bản cấu hình local khi credential đã bị lộ.

## 6. Enterprise Wi-Fi: trust là một phần của cấu hình

### 6.1. Không dùng mẫu Personal cho mạng 802.1X

Enterprise có thể dùng EAP-TLS, PEAP, TTLS hoặc phương thức khác theo tổ chức. Một identity/password không đủ để chọn đúng EAP method và cơ chế xác minh server.

Trước cấu hình, cần bộ thông số được cấp qua kênh đáng tin:

| Thông tin | Ví dụ vai trò, không phải giá trị để đoán |
|---|---|
| SSID và security mode | Đúng mạng/tập cơ chế được tổ chức triển khai |
| EAP method và inner/phase2 auth | Cách xác thực được chấp nhận |
| Identity/anonymous identity | Danh tính ngoài/trong tunnel theo chính sách |
| CA trust | CA/chain được tin cho authentication server |
| Expected server identity | Tên/domain của server cần được certificate đáp ứng |
| Client certificate/private key nếu dùng | Credential riêng của thiết bị/user |
| Key password/agent/token nếu có | Cách mở/sử dụng private key |
| Validity/time và renewal/revocation | Vòng đời certificate, đồng hồ và thu hồi |
| Backend/version/provisioning | Cách biểu diễn đủ policy trên máy này |

Không nhập account thật vào một SSID giống tên nhưng chưa xác minh profile/trust.

### 6.2. CA và tên server cần được kiểm tra

Một kết nối EAP dùng TLS cần xác minh server theo policy. Tin một CA quá rộng mà không ràng buộc server identity phù hợp có thể chưa đáp ứng yêu cầu tổ chức.

NetworkManager có các thuộc tính CA và domain-match/domain-suffix-match cho server identity theo cơ chế; xem [NetworkManager 802.1X Settings](https://networkmanager.dev/docs/api/latest/settings-802-1x.html).

Đừng bỏ CA, bỏ domain constraint hoặc chấp nhận bất kỳ certificate khi gặp lỗi. Lỗi có thể do clock, chain, tên server, expiration hoặc profile chưa đúng; sửa nguồn có chứng cứ.

Không tải CA từ một trang captive portal/SSID lạ rồi tin nó chỉ để kết nối. Lấy profile/CA/fingerprint qua kênh provisioning được tổ chức chỉ định.

### 6.3. Các field Netplan và giới hạn biểu diễn

Netplan auth block có các field như key-management, method, identity, anonymous-identity, ca-certificate, client-certificate, client-key, client-key-password và phase2-auth theo hỗ trợ.

Tên field Netplan không luôn giống native NetworkManager hoặc wpa_supplicant. Ví dụ một thuộc tính domain của native backend không tự trở thành key Netplan cùng tên.

Nếu schema Netplan của bản cài không biểu diễn trực tiếp đủ server-name policy, dùng phương án provisioning/profile/backend passthrough được hỗ trợ và được tổ chức kiểm chứng. Không lược bỏ kiểm tra đó để có một YAML ngắn.

Bài không đưa mẫu Enterprise “copy là chạy” thiếu expected server identity. Một profile Enterprise hoàn chỉnh phải giữ cả xác thực client lẫn xác minh server, không chỉ ba dòng identity/password/CA.

### 6.4. EAP-TLS và private key

Client certificate không phải private key. Certificate có thể không chứa secret tương đương, nhưng vẫn có metadata danh tính cần được quản lý. Private key phải được hạn chế truy cập và có cơ chế bảo vệ phù hợp.

Không đặt private key trong một thư mục world-readable, Git hoặc ảnh VM dùng chung không được kiểm soát. Key mã hóa bằng password vẫn cần quản lý password/agent và khả năng dùng ở boot.

Không copy private key của người khác để “thử xem mạng có nhận không”. Mỗi identity/device cần theo policy cấp phát và thu hồi của tổ chức.

Đường dẫn key/cert phải tồn tại và đọc được bởi thành phần có trách nhiệm theo quyền. Đừng chmod 0777 để chữa permission error; xác minh đúng owner, path, format và service context.

### 6.5. Anonymous identity không phải một lớp ẩn danh tuyệt đối

Một số EAP tunneled methods hỗ trợ identity ngoài khác identity trong. Anonymous identity có thể giảm lộ username ở một giai đoạn theo cơ chế, nhưng không làm máy vô danh trước AP, backend xác thực hoặc mọi observer.

Nó không thay xác minh server certificate. Gửi thông tin vào một tunnel với server giả vẫn là vấn đề, dù tên ngoài trông ẩn danh.

Giữ outer identity, realm và inner method đúng profile tổ chức; không sáng tạo giá trị để bypass chính sách.

## 7. Lab Wi-Fi Personal với Netplan và networkd

### 7.1. Điều kiện và phạm vi

Nhánh chính dành cho máy thử riêng hoặc VM có USB Wi-Fi thật passthrough. Cần:

- Console local/hypervisor hoạt động và snapshot/recovery nếu phù hợp.
- Radio/driver hỗ trợ client infrastructure.
- AP lab được phép, SSID và security mode đã biết.
- Passphrase lab riêng, không phải credential production.
- Backend hiện tại là networkd cùng wpasupplicant đã cài/phối hợp đúng.
- Một file Netplan đã tồn tại, được quản trị thủ công, dành riêng cho Wi-Fi lab.
- Definition không bị profile/automation khác cùng quản lý.
- Không có workload quan trọng hoặc đường quản trị duy nhất qua radio này.
- Hạ tầng lab có DHCPv4 và đích kiểm tra nội bộ đã được cung cấp.

Không chuyển từ NetworkManager sang networkd để đạt điều kiện. Nếu máy dùng NM/GUI integration, dùng nhánh có chủ quản đó hoặc chỉ phân tích YAML/quan sát; không ghi một file thủ công cạnh tranh.

Netplan try/apply có thể tác động toàn bộ cấu hình được đọc, không chỉ dòng vừa sửa. Baseline của các link khác cũng phải rõ; không nghĩ có dây Ethernet dự phòng là mọi thay đổi Wi-Fi không thể ảnh hưởng route/DNS.

### 7.2. Baseline không chứa secret

~~~bash
date -Is
ip -br link
ip -br address
iw dev
rfkill list
systemctl is-active systemd-networkd.service
systemctl is-active NetworkManager.service
dpkg-query -W netplan.io wpasupplicant
~~~

Nếu thiếu phần cứng/gói hoặc radio bị block, dừng để xử lý đúng phạm vi; không cài/bật nhiều daemon tự động.

Sau xác minh, đặt biến theo máy thật:

~~~bash
wifi_if='wlp2s0'
wifi_cfg='/etc/netplan/60-wifi-lab.yaml'
~~~

Giữ nguyên chỉ nếu đúng interface/file đã tồn tại và thuộc lab. Không tự tạo 60-wifi-lab.yaml để đè một nguồn khác.

~~~bash
iw dev "$wifi_if" link
ip address show dev "$wifi_if"
ip -4 route show
ip -6 route show
sudo stat -c 'name=%n type=%F owner=%U:%G mode=%a' -- "$wifi_cfg"
~~~

Xác minh file thường đúng nguồn, không phải symlink chưa hiểu. Ssid/BSSID và IP vẫn có thể là metadata nhạy cảm; chỉ ghi phần cần vào báo cáo.

### 7.3. Backup root-only ngoài thư mục merge

~~~bash
wifi_backup_dir=$(sudo mktemp -d /var/tmp/netplan-wifi-backup.XXXXXX)
backup_rc=$?
printf 'backup directory exit=%s; path=%s\n' "$backup_rc" "$wifi_backup_dir"
~~~

Chỉ tiếp tục khi mã 0, thư mục mới đúng dưới /var/tmp:

~~~bash
sudo stat -c 'name=%n type=%F owner=%U:%G mode=%a' -- "$wifi_backup_dir"
sudo cp -a -- "$wifi_cfg" "$wifi_backup_dir/original.yaml"
sudo cmp -- "$wifi_cfg" "$wifi_backup_dir/original.yaml"
~~~

Kiểm tra từng lệnh thành công. Kỳ vọng thư mục root:root 700. Bản backup có credential thì cũng phải được bảo vệ, không gửi vào ticket hoặc lưu cạnh YAML với đuôi .yaml để bị merge.

Giữ đường dẫn backup, baseline và snapshot theo policy. Nếu nguồn có thay đổi đồng thời/automation, dừng nhánh đơn file thay vì copy đè.

### 7.4. Nhập SSID và passphrase trong editor local

~~~bash
sudoedit "$wifi_cfg"
~~~

Trong source Wi-Fi lab, giữ đúng ID/match/renderer hiện có và đặt access point Personal theo mẫu phần 4. Thay cả SSID và password placeholder tại local editor bằng dữ liệu lab.

Không dùng secret thật trong dòng lệnh shell, không quay màn hình/ảnh editor có password. Editor có thể tạo temporary/backup file; dùng cấu hình editor được quản lý và kiểm tra vòng đời các bản sao theo policy.

Sau lưu, kiểm tra metadata và chỉnh riêng file đã xác minh nếu cần:

~~~bash
sudo chown root:root -- "$wifi_cfg"
sudo chmod 0600 -- "$wifi_cfg"
sudo stat -c 'name=%n type=%F owner=%U:%G mode=%a' -- "$wifi_cfg"
~~~

Không cat toàn file hoặc netplan get cả nhánh Wi-Fi vào transcript/báo cáo. Tự đọc cục bộ trong editor để bảo đảm không còn placeholder và quoting đúng.

### 7.5. Kiểm tra cấu hình mà không công khai secret

Có thể truy vấn các khóa không chứa password, thay ID đúng:

~~~bash
sudo netplan get network.renderer
sudo netplan get network.wifis.wlp2s0.dhcp4
~~~

Không suy từ hai output này rằng toàn access-point/auth đã đúng; kiểm tra source local và generation. Khi bắt đầu sinh:

~~~bash
sudo netplan generate
generate_rc=$?
printf 'generate exit=%s\n' "$generate_rc"
~~~

Generate ghi đầu ra backend. Chỉ tiếp tục nếu thành công và warning đã được hiểu. Không dùng debug/đổ toàn file sinh chỉ để lấy screenshot PASS.

Parse error có thể in một phần dòng cấu hình; xem ở console riêng và xử lý secret nếu cần chia sẻ lỗi. Một warning quyền phải được giải quyết đúng file/owner, không bỏ qua vì kết nối có vẻ vẫn được.

Generate thành công chưa chứng minh AP reachable, passphrase đúng hay DHCP hoạt động.

### 7.6. Áp thử từ console, không xác nhận chỉ vì thấy SSID

Dùng hai console local. Console thứ nhất:

~~~bash
sudo netplan try --timeout 180
try_rc=$?
printf 'netplan try exit=%s\n' "$try_rc"
~~~

Lệnh áp thử có thể đổi kết nối và chờ xác nhận. 180 giây là cửa sổ của bài, không phải cam kết mọi AP/hạ tầng hội tụ trong thời gian đó.

Console thứ hai đặt wifi_if đúng interface nếu chưa có biến và đọc:

~~~bash
date -Is
iw dev "$wifi_if" link
ip -4 address show dev "$wifi_if"
ip -6 address show dev "$wifi_if"
ip -4 route show
ip -6 route show
networkctl status "$wifi_if" --no-pager
~~~

Xác nhận đúng SSID/AP thử theo dữ kiện được cấp, thành phần xác thực đã hoàn tất theo state/log và address/route theo DHCP lab. Iw báo connected là một lớp chứng cứ, chưa tự bao phủ IP/DNS hoặc mọi giai đoạn bảo mật.

Nếu radio không kết nối, auth thất bại hoặc làm mất đường khác, không xác nhận chỉ để đóng prompt. Hủy/không xác nhận theo cơ chế của try rồi kiểm tra trạng thái thật.

Try có rollback nhưng có giới hạn; sau timeout/cancel phải xác minh runtime và disk config. Xem [Netplan Try](https://netplan.readthedocs.io/en/stable/netplan-try/). Không dựa vào nó để thay console/recovery.

### 7.7. Đọc log có mục tiêu

Với networkd đã active:

~~~bash
sudo journalctl -u systemd-networkd.service -b \
  --since '-5 minutes' --no-pager
systemctl list-units --all 'netplan-wpa-*' --no-pager
~~~

Xác định đúng unit xác thực được dùng trên bản cài từ metadata/listing. Có thể dùng journalctl cho unit đó theo quyền. Không đoán tên từ interface có ký tự cần escape rồi stop mọi service wpa.

State/log có thể chứa SSID, MAC, identity hoặc thông tin nội bộ. Không bật chế độ debug in key/secret hoặc paste log chưa kiểm tra vào chat/ticket.

Một dòng authentication failure cần được đọc cùng security mode, supplicant reason và cấu hình AP. Không lặp thử nhiều credential thật để đoán, tránh khóa account ở Enterprise.

Nếu log đã đủ xác định sai passphrase lab, sửa ở editor local rồi thực hiện lại quy trình có kiểm soát. Không đổi AP sang open để bỏ qua bước xác thực.

### 7.8. Kiểm chứng IP, route, DNS và đích lab

Sau xác thực, kiểm tra:

| Lớp | Bằng chứng phù hợp |
|---|---|
| Wireless link | Interface/AP đúng, trạng thái association và auth theo cơ chế |
| IPv4 | Address/prefix/lease theo hạ tầng lab |
| IPv6 nếu có mục tiêu | Address usable, RA/route theo kịch bản, không chỉ fe80 |
| Route | Next hop/source/interface phù hợp |
| Resolver | DNS runtime theo link và policy |
| Ứng dụng/đích lab | Phép thử hữu hạn tới endpoint được cấp |
| Bảo vệ credential | Owner/mode, nguồn/backups và output không lộ secret |

Nếu systemd-resolved đang active, đọc trạng thái theo link:

~~~bash
resolvectl status "$wifi_if"
~~~

Nếu resolver khác, dùng nguồn phù hợp; không bật thêm daemon để làm output giống bài.

Đích thử phải do lab cung cấp và được phép. Ping không phản hồi có thể do policy; connect TCP chưa chứng minh TLS/nghiệp vụ. Không quét các host lân cận để tìm một endpoint chắc chắn trả lời.

Nếu Ethernet dự phòng có route ưu tiên, một truy cập thành công có thể đi qua Ethernet. Đọc route get cho đích và source/interface theo phép thử; không báo Wi-Fi data path PASS chỉ vì máy vẫn có Internet bằng đường khác.

Không gửi password Wi-Fi trong một request để chứng minh data path. Marker ứng dụng nếu cần phải không nhạy cảm.

### 7.9. Xác nhận và đọc lại trạng thái cuối

Chỉ xác nhận try khi các tiêu chí lab đạt và không có tác động ngoài phạm vi. Một try đã xác nhận là một lần áp; không cần apply ngay thêm chỉ để có đủ tên lệnh.

Đọc lại metadata file, runtime, owner backend và resolver. Ghi secret đã được nhập cục bộ, không ghi giá trị. Không mở show-secrets để hoàn thành bảng.

Nếu muốn kiểm tra reboot/reconnect, đó là nhánh tiếp theo trong máy thử có recovery. Trước reboot, xác minh cấu hình trên đĩa và nguồn quản trị đúng. Một kết nối hiện thành công chưa chứng minh profile sẽ dùng được trước login hoặc keyring sẽ mở ở boot.

Kiểm tra roaming, suspend/resume hoặc credential rotation cũng là các phạm vi riêng, không tự được chứng minh bởi một lần association.

### 7.10. Dừng và hoàn nguyên nếu không đạt

Sau timeout/cancel:

1. Xác minh phiên try đã kết thúc.
2. Đọc association, address/route và backend.
3. Kiểm tra source/merged intent bằng cách không in secret ra báo cáo.
4. Xác định file trên đĩa còn cấu hình mới hay đã về baseline.
5. Không reboot cho tới khi biết disk config sẽ tạo trạng thái gì.

Khi cần restore, chỉ thực hiện nếu backup đúng baseline của đúng file, không có thay đổi đồng thời và ownership vẫn như preflight:

~~~bash
sudo cp -a -- "$wifi_backup_dir/original.yaml" "$wifi_cfg"
sudo cmp -- "$wifi_cfg" "$wifi_backup_dir/original.yaml"
sudo chown root:root -- "$wifi_cfg"
sudo chmod 0600 -- "$wifi_cfg"
sudo netplan generate
~~~

Chạy từng lệnh và kiểm tra thành công. Restore file chưa tự áp runtime; áp lại baseline có kiểm soát từ console, xác minh rồi xác nhận. Nếu trạng thái phức tạp hơn nhánh đơn file, dùng kế hoạch recovery/snapshot của máy thử thay vì copy đè mọi cấu hình.

Không xóa toàn bộ profiles hoặc flush route để dọn một kết nối thử. Nếu file/profile khác do NM/provisioning quản lý, phải dùng đúng chủ quản.

### 7.11. Thu hồi credential thử

Nếu cần giữ kết nối lab, giữ source và backup theo retention được quản lý. Nếu kết thúc lab, khôi phục/xóa profile thử đúng cơ chế, kiểm tra không còn tự kết nối ngoài chủ đích và thu hồi passphrase/account thử theo policy AP.

Backup/file cũ có thể còn secret. Thu hồi theo quy trình storage/backup; không hứa rm là xóa an toàn mọi bản.

Báo cáo cuối nêu trạng thái kết nối và file/profile còn giữ. Không báo dọn xong nếu radio vẫn tự kết nối bằng credential thử ở một profile khác.

## 8. Nhánh NetworkManager: giữ đúng nguồn quản trị

### 8.1. Quan sát trước thay đổi

Nếu NetworkManager là owner thực:

~~~bash
nmcli general status
nmcli device status
nmcli -f NAME,UUID,TYPE,DEVICE connection show --active
nmcli device show "$wifi_if"
~~~

Đây là đọc state không bật show-secrets. Profile name không bắt buộc bằng SSID hoặc interface; UUID định danh profile, không phải password.

Dùng GUI hoặc nmcli theo phương án của hệ thống, giữ identity/profile và integration. Không đồng thời sửa thủ công một YAML do NM đang sinh rồi kích hoạt profile khác để xem cái nào thắng.

### 8.2. Chọn một đường cấu hình

Hai đường hợp lệ tùy môi trường:

| Đường | Khi phù hợp |
|---|---|
| GUI/nmcli/profile provisioning | NM là chủ quản, có secret agent/desktop integration được quản lý |
| Netplan YAML được quản trị trực tiếp | Hệ thống đã thiết kế nguồn YAML và schema biểu diễn đủ yêu cầu |

Đường thứ hai không có nghĩa bỏ qua profile UUID/passthrough cần giữ của NM. Đường thứ nhất cũng có thể tạo YAML trong tích hợp của Ubuntu.

Nếu dùng ask để nhập, thực hiện từ console và hiểu profile có được persist/system-wide hay không. Không coi việc không gõ password trong argv là toàn bộ chính sách bảo vệ secret.

### 8.3. Đọc mức bảo mật thực theo khả năng công cụ

Với profile thử đã xác minh, đọc các field không chứa password theo bản NM, chẳng hạn key management, method/CA/domain policy nếu Enterprise. Không dùng all/show-secrets khi chỉ cần một trường.

Một bảng scan có thể cho security capabilities của AP, không tự chứng minh kết nối hiện tại đã thương lượng đúng policy. Kết hợp active profile, state/log và yêu cầu AP.

Lệnh scan/rescan có thể tạo hoạt động radio. Chỉ dùng nơi được phép, không quét liên tục hoặc dùng deauthentication/monitor mode để thử tính bảo mật của mạng khác.

### 8.4. Không biến lỗi xác minh Enterprise thành thao tác bỏ trust

Nếu profile tổ chức báo certificate/domain error, đọc clock, CA chain, expected server name và policy được cấp. Liên hệ chủ quản profile khi thiếu hoặc mâu thuẫn.

Không chọn “không cần CA certificate”, không chấp nhận mọi server hoặc hạ EAP/TLS tùy ý. Kết nối tạo được sau khi bỏ xác minh không chứng minh đã đạt mục tiêu bảo vệ credential.

## 9. Chẩn đoán theo lớp, không đổi nhiều thứ cùng lúc

### 9.1. Không thấy wireless interface

Có thể do VM chỉ có Ethernet ảo, USB chưa passthrough, driver/firmware thiếu hoặc thiết bị không được nhận.

Đọc hardware/kernel log theo quyền và tài liệu driver. Netplan không tạo một radio thật bằng cách đổi ethernets thành wifis. Không cài các driver ngẫu nhiên chỉ vì tên chip gần giống.

### 9.2. Không thấy SSID

Kiểm tra radio/block, đúng interface, vùng phủ sóng, band/channel hỗ trợ, regulatory policy và SSID chính xác. Hidden SSID cần cơ chế scan phù hợp nhưng không phải giải thích cho mọi mạng không thấy.

Không đổi country code hoặc tăng công suất để vượt quy định. Không lock band/BSSID mà chưa biết AP; nó có thể làm mất một đường hợp lệ.

### 9.3. Có SSID nhưng không xác thực được

Phân biệt Personal PSK, SAE và Enterprise; kiểm tra mode/cipher/PMF hỗ trợ, credential đúng và quoting.

Sai password là một khả năng, nhưng không phải mọi disconnect đều do password. Driver/RF, AP policy, account/cert và timing có thể liên quan.

Không thử liên tiếp danh sách password hoặc hạ AP xuống open. Với account tổ chức, giữ giới hạn thử và quy trình hỗ trợ để tránh khóa account.

### 9.4. Connected nhưng không có IP

Sau association/auth hoàn tất, DHCP có thể còn lỗi vì VLAN/relay/pool/policy hoặc backend config. Static IP tùy đoán không sửa được lớp này.

Đọc DHCP state/log và route. Không chạy thêm dhclient/wpa_supplicant cạnh backend hiện tại để “thử cả hai”.

Địa chỉ169.254 nếu có không tự là lease DHCPv4 thành công. Chỉ fe80 cũng không chứng minh IPv6 ra ngoài link.

### 9.5. Có IP nhưng không tới thiết bị khác trong cùng mạng

AP/client isolation hoặc policy có thể cấm client giao tiếp lẫn nhau, dù DHCP/gateway vẫn dùng được. Đây có thể là thiết kế guest network.

Không tắt isolation/firewall để kết quả ping giống bài. Dùng đích lab được thiết kế cho phép và phối hợp chủ quản AP khi mục tiêu cần giao tiếp ngang.

### 9.6. Có IP/route nhưng truy cập web yêu cầu portal

Captive portal không phải mật khẩu WPA. Một mạng có thể open hoặc có link protection rồi vẫn yêu cầu policy/auth web riêng.

Không tự động nhập credential quan trọng vào portal chưa xác minh. Không báo Wi-Fi secret sai chỉ vì một website bị redirect hoặc chưa có quyền Internet.

TLS của ứng dụng và kiểm tra certificate vẫn cần; không bỏ cảnh báo browser để hoàn thành lab.

### 9.7. Enterprise lỗi certificate

Các câu hỏi cần kiểm tra:

| Nhóm | Cần đối chiếu |
|---|---|
| Clock/validity | Đồng hồ, thời hạn và policy |
| Trust chain | Đúng CA từ tổ chức, intermediate cần thiết, định dạng/path |
| Server identity | Expected name/domain và SAN/certificate thực |
| Client credential | Identity, certificate/key tương ứng, quyền dùng key |
| Method/phase2 | EAP và inner auth đúng profile |
| Backend support | Schema/native profile biểu diễn đủ các yêu cầu |

Không sửa bằng cách bỏ CA/domain check. Không lấy certificate do một AP bất kỳ đưa ra làm gốc tin cậy mới mà chưa xác minh qua kênh tổ chức.

### 9.8. Kết nối được nhưng secret nằm trong báo cáo

Đó là một vấn đề bảo vệ dữ liệu dù đường mạng đã hoạt động. Đổi/revoke credential thử hoặc thật theo mức ảnh hưởng, kiểm tra các bản sao/log/artifact và sửa đường nhập/lưu.

Chmod 0600 hiện tại không thu hồi được secret đã phát ra. Không chỉ xóa một dòng trong bản báo cáo rồi kết luận mọi bản sao đã sạch.

### 9.9. Thay đổi mất sau reboot

Kiểm tra source bền vững, file sinh trong /run, GUI/NM integration, automation và khả năng secret agent hoạt động trước login.

Một profile phụ thuộc user keyring có thể khác profile system-wide. Một file trong /run không tự là nguồn bền; một backup.yaml nằm trong/etc/netplan còn có thể bị merge ngoài dự kiến.

Không tắt cloud-init hoặc NM integration chỉ từ triệu chứng này. Xác định chủ quản và sửa tại điểm thích hợp.

## 10. Kiểm chứng và giới hạn của bài

Một báo cáo lab tốt có:

~~~text
Thiết bị:
  Wireless interface thật, driver/radio context, renderer và owner.

Mạng thử:
  SSID đã xử lý theo yêu cầu riêng tư, mode bảo mật và policy.
  Không ghi passphrase/PSK/password/key.

Cấu hình:
  Source/ID/match, version và phạm vi thay đổi.
  Owner/mode, backup/snapshot có bảo vệ.

Áp:
  Generate result/warning, try result và tiêu chí xác nhận.
  Nếu rollback, disk/runtime đã được kiểm tra thế nào.

Kết quả:
  Association/auth theo chứng cứ.
  Address/route/DNS, source/interface của phép thử.
  Đích ứng dụng hoặc dữ liệu thử đã dùng.

Giới hạn:
  Boot/reconnect, roaming, IPv6, Enterprise và rotation đã thử hay chưa.
  File/profile/credential thử còn giữ hoặc đã thu hồi.
~~~

Personal lab không chứng minh Enterprise trust, WPA3-only, mọi AP cùng SSID, roaming hay khả năng dùng trước login. Một kết nối an toàn cần đúng cơ chế, đúng trust và vòng đời credential, không chỉ một trạng thái connected.

## 11. Bài tập tự thực hành và phân tích

Làm đề trước khi đọc đáp án ở phần 12. Các ca độc lập, không yêu cầu nhập credential thật vào chat, gửi YAML chứa secret hoặc thay chính sách mạng dùng chung.

### Bài 1 — Phần cứng trong VM

VM trên laptop dùng Wi-Fi chỉ thấy ens3 kiểu Ethernet, không có wireless interface trong iw.

Có thể cấu hình ens3 dưới wifis để VM tự association tới AP không? Cần phần cứng/driver/passthrough nào để thực hành thật? Nếu chưa có, báo giới hạn thế nào?

### Bài 2 — Tách các lớp kết nối

Máy thấy SSID và có tín hiệu nhưng chưa có IPv4. Một người kết luận DHCP hỏng rồi gán IP tĩnh.

Nêu các bước radio, association, authentication và IP cần phân biệt. Thấy SSID có chứng minh shared secret đúng không? Vì sao IP tĩnh tùy đoán có thể không giải quyết?

### Bài 3 — Các định danh

Trong mẫu, wlp2s0 là definition, LAB_WIFI_SSID là key access-point; runtime có BSSID và profile UUID của NM.

Giải thích bốn định danh. Định danh nào là password? Cùng SSID có bảo đảm cùng AP đáng tin không?

### Bài 4 — Renderer và supplicant

Máy dùng networkd cho Wi-Fi. Người học nghĩ networkd tự có mọi chức năng xác thực, rồi khi lỗi chạy thêm wpa_supplicant bằng tay trên cùng radio.

Nêu thành phần cần thiết và nguy cơ cạnh tranh. Nếu NM đang là owner thì có nên đổi renderer chỉ để copy ví dụ networkd không?

### Bài 5 — Quoting và biến

Phân tích:

~~~yaml
password: '${WIFI_PASSWORD}'
~~~

Netplan có tự thay biến môi trường theo cú pháp này không? Với single-quoted scalar có apostrophe thật trong password, cách biểu diễn YAML là gì? Có nên bỏ ký tự đặc biệt của password để file dễ parse hơn không?

### Bài 6 — PSK suy ra

Một người dùng công cụ suy ra khóa 64 hex từ passphrase/SSID rồi muốn commit nó vào Git vì không còn là chuỗi password dễ đọc.

Vì sao chưa phù hợp? PSK có cần bảo vệ như credential không? Định dạng WPA-PSK có áp nguyên cho SAE không?

### Bài 7 — Quyền và bản sao

YAML hiện root:root 0600 nhưng cùng secret còn trong backup 644, screenshot và Git.

Đã đủ bảo vệ chưa? Nêu nơi cần xử lý và vì sao chmod file hiện tại không thu hồi secret đã phát ra. Backup nên nằm ở đâu so với thư mục Netplan merge?

### Bài 8 — Lệnh quan sát

Bạn định paste sudo netplan get toàn cây và nmcli --show-secrets vào ticket để chứng minh cấu hình đúng.

Nêu rủi ro và cách báo cáo thay thế. Có cần giá trị secret để chứng minh owner/mode hoặc key management không?

### Bài 9 — Ask và persistence

Nmcli --ask hỏi password tương tác, không đặt secret trực tiếp trong argument. Bạn kết luận secret không lưu ở đĩa và profile sẽ tự kết nối trước login.

Hai kết luận có tự đúng không? Cần xem flags, agent/keyring, scope của profile, integration và mục tiêu headless thế nào?

### Bài 10 — Hidden và BSSID lock

Một người bật hidden true và khóa BSSID vì nghĩ chúng thay được WPA/EAP.

Nêu giới hạn bảo mật, riêng tư và roaming. Khi không thấy SSID, có nên đổi country code/band bừa để phát hiện mạng không?

### Bài 11 — Enterprise thiếu server identity

Mẫu Enterprise chỉ có identity/password/CA, không có ràng buộc tên server theo policy tổ chức. Kết nối được.

Đủ kết luận credential đã gửi tới đúng authentication server chưa? Cần dữ liệu nào từ tổ chức? Nếu schema chưa biểu diễn đủ yêu cầu thì xử lý thế nào?

### Bài 12 — Certificate error

Profile EAP được cấp báo lỗi certificate. Đồng nghiệp đề nghị bỏ CA validation hoặc accept any server để hoàn thành.

Nêu cách điều tra clock, chain, name, client key và EAP method. Có nên lấy CA từ portal/SSID lạ rồi tin ngay không?

### Bài 13 — EAP-TLS và quyền key

Client certificate/private key ở thư mục dễ đọc; service báo permission error. Người học chmod 0777 cả thư mục.

Vì sao không phù hợp? Phân biệt certificate với private key, vòng đời key password/agent và khả năng dùng ở boot.

### Bài 14 — Try và hoàn nguyên

Lab có console, backup đúng file, generate thành công. Try timeout nhưng chưa đọc lại trạng thái. Bạn định reboot ngay.

Cần kiểm tra phiên try, runtime và disk config thế nào? Restore file có tự đổi runtime ngay không? Vì sao không copy đè toàn bộ /etc/netplan từ backup cũ?

### Bài 15 — Connected và client isolation

Link/auth/IP đạt; gateway lab dùng được. Ping một client cùng SSID bị chặn, AP có client isolation theo thiết kế guest.

Có thể kết luận password sai không? Có nên tắt isolation để bài PASS không? Cần chọn đích kiểm chứng thế nào?

### Bài 16 — Báo cáo có giới hạn

Dữ liệu học tập:

~~~text
Máy thử có USB Wi-Fi thật, networkd và wpasupplicant theo cấu hình.
File lab root:root 0600, backup root-only ngoài thư mục merge.
Personal AP được cấp, credential nhập tại editor local.
Generate thành công; try xác nhận sau khi đọc trạng thái.
Association/auth, IPv4 lease/route và đích nội bộ đạt qua Wi-Fi.
Chưa thử Enterprise, WPA3-only, IPv6, boot hoặc roaming.
~~~

Viết 5–7 câu báo cáo, không đưa SSID nhạy cảm, password/PSK hoặc key vào đó. Vì sao không được báo mọi Wi-Fi và bảo mật đều tốt?

## 12. Hướng dẫn đáp án và tự đối chiếu

### Đáp án 1

Không. Ethernet ảo không tự có radio/association vì đổi nhóm YAML. Cần wireless device thật được guest nhận qua cơ chế phù hợp, driver/firmware và mode hỗ trợ.

Nếu chưa có, ghi chỉ phân tích cấu hình, chưa thực hành association. Không tạo một interface giả rồi báo đã nối Wi-Fi thật.

### Đáp án 2

Thấy SSID mới là một phần phát hiện. Cần radio khả dụng, association và quá trình security/auth hoàn tất trước khi xem DHCP/address/route.

IP tĩnh tùy đoán không sửa sai PSK/EAP, không tạo liên kết được ủy quyền và có thể gây trùng IP. Đọc state/log đúng lớp trước khi sửa.

### Đáp án 3

Definition ID chọn/diễn tả thiết bị theo name/match. SSID định danh mạng. BSSID gắn với BSS/AP trong ngữ cảnh. UUID định danh profile NM.

Không giá trị nào tự là password. Cùng SSID chưa đủ xác thực trust; cần cơ chế security và server identity phù hợp.

### Đáp án 4

Networkd quản lý IP/route, cần wpasupplicant và sự phối hợp cấu hình/service cho Wi-Fi. Chạy thêm client tay có thể cạnh tranh với thành phần đang quản lý radio.

Không chuyển renderer để copy ví dụ. Xác định owner/source, giữ đúng đường quản trị hoặc lập kế hoạch chuyển riêng có recovery.

### Đáp án 5

Đó là string literal theo tầng YAML/Netplan, không tự là substitution shell. Nếu có templating ngoài, cơ chế đó phải được thiết kế và quản lý riêng.

Với single-quoted scalar, apostrophe bên trong viết thành hai apostrophe liên tiếp để biểu diễn một ký tự thật. Không bỏ/đổi ký tự secret; chỉ biểu diễn cú pháp đúng và giữ giá trị khớp AP.

### Đáp án 6

PSK suy ra có thể là credential dùng được cho mạng/SSID tương ứng, không phải dữ liệu an toàn để public. Cần quyền/retention như secret và không commit.

SAE có ngữ nghĩa khác; không áp nguyên luật PSK 64 hex hoặc passphrase 8–63 cho mọi mode. Đúng key management và hỗ trợ stack là điều kiện của kết nối.

### Đáp án 7

Chưa. Backup, screenshot, Git/log và các bản sao cần được quản lý. Credential đã lộ cần rotation/revocation theo ảnh hưởng, không chỉ chmod nguồn hiện tại.

Backup nằm ngoài các thư mục Netplan đọc, trong thư mục root-only với retention rõ. Đừng giữ backup.yaml cạnh file thật để bị merge. Xóa file không chứng minh mọi dữ liệu trong storage/snapshot đã mất.

### Đáp án 8

Get toàn cây/show-secrets có thể in password, key hoặc thông tin nhạy cảm. Không paste output chưa kiểm tra.

Báo metadata quyền file, source/renderer, mode bảo mật không chứa giá trị secret và kết quả state/kiểm chứng. Chọn field/nhánh không nhạy cảm. Không cần credential để chứng minh các dữ kiện này.

### Đáp án 9

Không tự đúng. Ask giảm một kiểu lộ qua argv nhưng profile có thể vẫn persist secret theo policy.

Cần biết secret flags, agent/keyring, scope của profile và integration đang dùng. Profile cần user agent có thể chưa dùng được trước login; headless cần thiết kế credential/boot phù hợp.

### Đáp án 10

Hidden không mã hóa hoặc xác thực thay WPA/EAP. Probe có tên rõ có thể ảnh hưởng riêng tư. Lock BSSID không thay trust và có thể ngăn roaming.

Band/country phải phù hợp driver/AP/quy định thực. Không đổi bừa để vượt hạn chế; đọc radio, SSID, băng tần và policy trước.

### Đáp án 11

Chưa đủ. Kết nối thành công chưa chứng minh mọi ràng buộc trust của tổ chức được áp.

Cần EAP/inner auth, CA chain và expected server name/domain, identity/client cert/key nếu có, vòng đời và backend version. Nếu schema không biểu diễn đủ, triển khai profile/provisioning hoặc passthrough được hỗ trợ và kiểm chứng. Không bỏ server identity policy.

### Đáp án 12

Đọc clock/validity, CA/chain, tên server theo policy, client credential/path/format/quyền và method/phase2. Đối chiếu profile chính thức của tổ chức.

Không bỏ CA/domain validation hoặc accept any server. Không tin ngay CA từ portal/SSID lạ; nhận trust material qua kênh đáng tin được chỉ định.

### Đáp án 13

0777 mở quá quyền và không chứng minh đúng key/path/service context. Kiểm tra đúng file, owner, format và thành phần cần đọc; private key phải được hạn chế.

Certificate không phải private key. Key password/agent/token ảnh hưởng khả năng mở key và auto-connect ở boot. Cần vòng đời cấp phát/renew/revoke, không copy key người khác để thử.

### Đáp án 14

Xác nhận try đã kết thúc, association/IP/route/backend và source/disk config hiện tại là gì. Rollback có giới hạn, không reboot khi cấu hình trên đĩa chưa rõ.

Restore đúng file không tự apply runtime. Cần áp baseline có kiểm soát từ console và xác minh. Không copy đè toàn bộ backup cũ vì có thể xóa thay đổi hợp lệ ngoài phạm vi hoặc credential mới.

### Đáp án 15

Không phù hợp kết luận password sai khi link/auth đã đạt. AP isolation có thể là policy guest đúng.

Không tắt policy chỉ để ping PASS. Chọn đích lab được thiết kế cho phép, ghi đúng phạm vi và phối hợp chủ quản AP nếu mục tiêu cần giao tiếp ngang.

### Đáp án 16

Một báo cáo phù hợp:

~~~text
Phân tích dữ liệu lab trên máy có wireless device thật và backend phù hợp.
Credential thử nhập cục bộ, không đưa vào báo cáo.
File nguồn root:root 0600; backup root-only ngoài phạm vi Netplan merge.
Generate thành công; try xác nhận sau khi đọc trạng thái.
Association/auth và IPv4 tới đích nội bộ đã được kiểm chứng qua Wi-Fi.
Chưa kiểm chứng Enterprise, WPA3-only, IPv6, boot hoặc roaming.
~~~

Nếu chỉ đọc đề, không báo đã thực thi lệnh thật. Mục tiêu bảo mật rộng hơn một kết nối: trust, secret storage, vòng đời và policy cần chứng cứ riêng.

## 13. Mẫu ghi nhận thay đổi Wi-Fi

~~~text
Mục tiêu:
  Mạng/thiết bị thử nào và cơ chế bảo mật nào?

Chủ quản:
  Renderer, backend, supplicant/profile và nguồn cấu hình.
  ID/match/interface, version và thiết bị thật.

Credential:
  Được cấp qua kênh nào, không ghi giá trị.
  PSK/password hoặc certificate/key theo cơ chế.
  Với Enterprise: CA và expected server identity theo profile chính thức.

Lưu trữ:
  Source owner/mode, backup và bản sao liên quan.
  Secret agent/keyring/boot requirements nếu dùng.

Áp:
  Baseline, console/recovery, generate và try/apply theo kế hoạch.
  Tiêu chí xác nhận hoặc trạng thái rollback đã đọc lại.

Kiểm chứng:
  Radio/association/auth, IP/route/DNS và đường dữ liệu đúng interface.
  Đích được phép, kết quả và phần chưa kiểm chứng.

Kết thúc:
  Profile/file còn giữ, autoconnect và retention.
  Credential thử đã thu hồi/rotation hay còn dùng có quản lý.
~~~

Cấu hình Wi-Fi đúng cần kết nối được theo cơ chế đã chọn và giữ credential trong đúng phạm vi bảo vệ. Tách từng lớp kiểm chứng giúp sửa lỗi mà không bỏ trust hoặc làm lộ secret để hoàn thành kết nối.
