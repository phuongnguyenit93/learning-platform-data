# Chẩn đoán sai lệch thời gian gây lỗi chứng chỉ và xác thực

## 1. Khi lỗi “bảo mật” bắt nguồn từ đồng hồ

Một Ubuntu VM vừa được khôi phục snapshot. Truy cập HTTPS báo chứng chỉ chưa có hiệu lực; đăng nhập nội bộ báo clock skew; token mới phát hành lại bị xem là đã hết hạn. Người vận hành định tắt kiểm tra chứng chỉ hoặc tăng thời gian chấp nhận token.

Trước các thay đổi đó, cần kiểm tra đồng hồ của những bên **thực hiện xác minh**. Giao thức bảo mật thường đánh giá dữ liệu theo thời điểm, nên cùng một credential có thể hợp lệ trên máy này và bị từ chối trên máy khác có đồng hồ lệch.

Bài này giúp bạn:

1. Phân biệt UTC, múi giờ hiển thị, system clock, RTC và đồng hồ đơn điệu.
2. Nhận diện dấu hiệu thời gian trong lỗi TLS, Kerberos, JWT, TOTP và DNSSEC.
3. Xác định bên nào đang xác minh và đồng hồ nào liên quan.
4. Thu bằng chứng đồng bộ thời gian bằng timedatectl hoặc công cụ daemon thực tế.
5. So sánh thời gian theo dấu, đơn vị, tuổi mẫu và mức tin cậy.
6. Đọc validity của chứng chỉ và phân biệt lỗi thời gian với lỗi chain/hostname.
7. Thực hiện lab phân tích và xác minh offline mà không đổi giờ của hệ điều hành.
8. Lập phương án sửa nguồn thời gian và kiểm chứng phục hồi phù hợp với workload.

Bài không cố ý làm lệch giờ máy đang dùng, không tắt TLS/DNSSEC, không mở rộng clock-skew tùy tiện và không yêu cầu token, mật khẩu, OTP seed hoặc private key thật.

## 2. Các khái niệm thời gian cần tách riêng

### 2.1. Một thời điểm, nhiều cách hiển thị

Hai chuỗi sau có thể chỉ cùng một thời điểm:

~~~text
2030-06-15T12:00:00Z
2030-06-15T19:00:00+07:00
~~~

Chênh 7 giờ trên màn hình không tự chứng minh hai máy lệch 7 giờ. Phải quy về UTC hoặc epoch và giữ rõ offset của chuỗi ban đầu.

Ngược lại, hai màn hình cùng ghi “12:00” nhưng một bên là UTC, một bên là UTC+07 có thể chỉ hai thời điểm khác nhau.

### 2.2. System clock và timezone không là một

System clock cung cấp thời gian thực mà phần mềm dùng theo cơ chế của nó. Timezone chủ yếu quyết định cách chuyển thời điểm thành ngày/giờ hiển thị.

Đổi timezone để làm số giờ trên màn hình giống một máy khác không phải cách sửa offset của system clock.

Một ứng dụng tự parse timestamp không có timezone vẫn có thể sai vì cấu hình timezone/định dạng. Khi đó cần phân biệt:

- Đồng hồ hệ điều hành thật sự lệch.
- Dữ liệu timestamp bị parse hoặc chuyển đổi sai.
- Chỉ cách hiển thị khác nhau.

### 2.3. Wall clock và monotonic clock

Wall clock gắn với lịch/ngày giờ. Nó có thể được điều chỉnh bởi đồng bộ thời gian hoặc thao tác quản trị.

Monotonic clock phục vụ đo khoảng thời gian theo semantics của hệ điều hành; không được coi là một ngày giờ UTC khác. Trên Linux còn có các clock khác với đặc tính riêng, chẳng hạn liên quan suspend.

TLS validity hoặc thời điểm hết hạn token thường cần quan hệ với thời gian thực. Đo latency/timeout nên được hiểu theo clock mà ứng dụng sử dụng; không tự suy ra từ hai timestamp wall clock khi có bước nhảy.

Các clock Linux được mô tả tại [clock_gettime(2)](https://man7.org/linux/man-pages/man2/clock_gettime.2.html).

### 2.4. RTC, host và guest

RTC là nguồn thời gian phần cứng/ảo có thể ảnh hưởng thời gian lúc boot. Nó không phải bằng chứng system clock đang đúng sau khi máy đã chạy.

Trong VM có thể có thêm:

~~~text
Nguồn thời gian hạ tầng
  → Đồng hồ hypervisor/host
  → RTC ảo hoặc guest synchronization
  → System clock của Ubuntu guest
  → Daemon đồng bộ thời gian trong guest
~~~

Chi tiết phụ thuộc nền tảng. Snapshot/resume, host sai giờ hoặc guest agent có thể là dữ kiện cần điều tra. Không tắt guest sync hoặc daemon NTP theo phỏng đoán.

Container thường không có một system clock realtime độc lập để tùy ý sửa như một máy riêng. Khi container báo lỗi thời gian, cần xem host/node và phạm vi namespace/cấu hình thực tế; không cấp thêm quyền đổi giờ cho container chỉ để thử.

### 2.5. Offset, drift và uncertainty

Trong bài, quy ước:

~~~text
offset = thời gian local - thời gian tham chiếu
~~~

- Offset dương: local chạy trước tham chiếu.
- Offset âm: local chạy sau tham chiếu.
- Drift/frequency error: xu hướng tốc độ đồng hồ sai theo thời gian.
- Uncertainty: mức không chắc chắn của phép đo/nguồn, không được bỏ qua khi kết luận gần ranh giới.

Quy ước này dùng cho bài tính. Công cụ có thể trình bày dấu hoặc trường theo quy ước khác; phải đọc chú thích của chính công cụ.

Không cộng các offset từ những thời điểm hoặc nguồn tham chiếu khác nhau mà chưa chuẩn hóa. Một mẫu cũ vài giờ không đại diện chắc đồng hồ hiện tại.

## 3. Giao thức nào so thời gian của ai?

### 3.1. Bản đồ bên xác minh

| Tình huống | Bên có thể dùng đồng hồ để kiểm tra |
|---|---|
| Client xác minh HTTPS server certificate | Client/validator TLS tương ứng |
| Server xác minh client certificate trong mTLS | Server/validator client certificate |
| Kerberos | Client, KDC và service theo trao đổi/chính sách |
| JWT/OIDC/SAML | Issuer tạo thời điểm; verifier đánh giá claims/điều kiện |
| TOTP | Thiết bị tạo mã và verifier cần cửa sổ thời gian phù hợp |
| DNSSEC | Resolver/validator kiểm thời hạn chữ ký theo dữ liệu |
| Request có timestamp ký | Bên xác minh request so timestamp với policy |

Không có quy tắc “chỉ sửa client là mọi xác thực sẽ tốt”. Một identity provider lệch giờ có thể phát token gây lỗi cho nhiều verifier đang đúng giờ.

### 3.2. Local TLS lỗi chưa chứng minh server clock sai

Client thường so validity của certificate nhận được với thời gian mà client tin là hiện tại. Certificate được phát hành với notBefore/notAfter; server không nhất thiết phải đọc giờ của chính nó để client làm phép so đó.

Vì vậy:

~~~text
Client chậm nhiều ngày
  + certificate thật sự đã có hiệu lực
  → client có thể báo chưa có hiệu lực
~~~

Cũng có thể certificate thật sự chưa tới ngày hiệu lực hoặc deployment chọn sai chain. Phải đọc dữ liệu, không kết luận chỉ từ tên lỗi.

Với mTLS, server có thể dùng đồng hồ của nó để đánh giá certificate của client. Cần xác định hướng xác minh đang thất bại.

### 3.3. Không phải mọi lỗi cùng thời điểm đều cùng nguyên nhân

Sau resume có thể đồng thời có:

- Clock lệch.
- DNS/VPN chưa phục hồi.
- Proxy không hoạt động.
- Ticket/token đã hết hạn thật.
- Service chưa sẵn sàng.
- Một certificate vừa được thay sai.

Sai giờ là một giả thuyết mạnh khi có bằng chứng, không là lời giải cho mọi lỗi “authentication failed”.

## 4. Thu thời gian hiện tại trên Ubuntu

### 4.1. Đọc local, UTC và epoch

Các lệnh sau chỉ đọc/định dạng:

~~~bash
date --iso-8601=seconds
date -u --iso-8601=seconds
date +%s
timedatectl status
~~~

Ghi timestamp UTC của lần thu, hostname/node được kiểm tra và nguồn tham chiếu dùng để so. Với các máy phân tán, nên lấy mẫu gần nhau hoặc có log tham chiếu cùng sự kiện.

Không so một ảnh chụp giờ hôm trước với date hiện tại rồi tính offset. Nếu dữ liệu không được lấy đồng thời, phải tính tới độ trễ/tuổi mẫu.

`timedatectl status` thể hiện system/RTC/timezone và trạng thái đồng bộ được cung cấp theo bản cài. Xem [timedatectl](https://www.freedesktop.org/software/systemd/man/latest/timedatectl.html).

### 4.2. Dịch vụ active chưa đủ

Các dòng kiểu:

~~~text
NTP service: active
System clock synchronized: yes
~~~

là dữ liệu hữu ích, nhưng không tự chứng minh:

- Độ lệch hiện tại nằm trong một SLA cụ thể.
- Nguồn tham chiếu thật sự đúng UTC.
- Mẫu đồng bộ còn mới.
- Mọi node khác đồng bộ cùng mức tin cậy.

Ngược lại, việc không có một dòng expected ở một môi trường/container không tự chứng minh đồng hồ sai. Xác định daemon thực tế và bằng chứng của nó.

### 4.3. Nhận diện daemon đang quản lý

Đọc unit và package hiện có, không cài hoặc bật thêm một daemon chỉ để có output:

~~~bash
systemctl list-unit-files 'chrony*' 'systemd-timesyncd*' 'ntp*'
systemctl is-active chrony.service
systemctl is-active systemd-timesyncd.service
~~~

Unit không tồn tại hoặc inactive là dữ liệu; lựa chọn mặc định có thể khác theo release/image và người quản trị.

Không bật đồng thời nhiều bộ điều chỉnh đồng hồ độc lập để “đồng bộ nhanh hơn”. Nếu có nhiều thành phần, cần hiểu vai trò thực và cơ chế phối hợp/hypervisor của hệ thống trước khi sửa.

Tài liệu Ubuntu trình bày vận hành chrony tại [Synchronize Time Using Chrony](https://ubuntu.com/server/docs/how-to/networking/chrony-client/).

### 4.4. Nếu máy dùng systemd-timesyncd

Đọc:

~~~bash
timedatectl timesync-status
timedatectl show-timesync
sudo journalctl -b -u systemd-timesyncd.service --no-pager -n 80
~~~

Các command timesync này dành cho timesyncd theo bản hỗ trợ; không lấy việc command không có dữ liệu trên máy chrony làm bằng chứng chrony hỏng.

Timesyncd có mô hình SNTP và không cung cấp mọi khả năng của một NTP daemon đầy đủ. Việc thời gian đã được khởi tạo gần đúng lúc boot cũng không đồng nghĩa đã đạt đồng bộ nguồn chính xác. Xem [systemd-timesyncd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd-timesyncd.service.html).

Ghi server, tuổi/trạng thái mẫu và offset/delay theo output thật. Không yêu cầu một ảnh output của tài liệu phải giống máy.

### 4.5. Nếu máy dùng chrony

Các lệnh quan sát:

~~~bash
chronyc -n tracking
chronyc -n sources -v
chronyc -n sourcestats -v
~~~

Nếu không có quyền/kết nối tới daemon, ghi lỗi và xác định socket/service; không mặc định phải mở cổng quản trị chrony cho mạng.

Đọc tối thiểu:

| Dữ liệu | Câu hỏi cần trả lời |
|---|---|
| Reference/selected source | Nguồn nào đang được dùng? |
| Ref time, LastRx | Mẫu gần nhất từ khi nào? |
| System time | System clock còn cần điều chỉnh thế nào theo trường? |
| Last/RMS offset | Đặc tính mẫu/lịch sử theo định nghĩa của chrony |
| Root delay/dispersion | Mức đường đi/độ không chắc chắn cần xem |
| Leap status, source selection | Daemon có coi nguồn dùng được không? |
| Reach | Có nhận các phản hồi gần đây theo register không? |

Reach dạng octal không phải số giây. Stratum thấp không là chứng nhận thời gian luôn chính xác hơn mọi nguồn stratum cao.

Dấu của System time, Last offset và Last sample có định nghĩa riêng; không đưa tất cả vào công thức bài tính như cùng một loại offset. Xem [chronyc Manual](https://chrony-project.org/doc/4.6/chronyc.html).

### 4.6. Nguồn tham chiếu cần có độ tin cậy

Một HTTP Date header, đồng hồ điện thoại hoặc giờ của máy bên cạnh có thể hỗ trợ so chéo nhưng không tự là nguồn chuẩn tuyệt đối. Nó có thể bị cache, bị trung gian sửa, hiển thị timezone khác hoặc chính nó lệch.

Dùng nguồn thời gian được tổ chức/lab quản lý và bằng chứng về trạng thái của nguồn. Trong môi trường xác thực quan trọng, ghi rõ nguồn và độ tin cậy thay vì chỉ ghi “so với Internet”.

Nếu đường đồng bộ dùng cơ chế xác thực có TLS/NTS, sai giờ quá lớn có thể còn ảnh hưởng giai đoạn thiết lập tin cậy. Không chuyển qua nguồn không được phép hoặc tắt xác thực để né vấn đề; xử lý bootstrap theo quy trình hạ tầng đã có.



## 5. Chẩn đoán lỗi chứng chỉ TLS theo thời gian

### 5.1. Validity là một điều kiện, không phải toàn bộ trust

Một certificate X.509 có khoảng hiệu lực với `notBefore` và `notAfter`. Bên xác minh cần đánh giá thời điểm theo policy của nó.

Nhưng certificate còn cần đáp ứng các kiểm tra khác, ví dụ:

- Chain/chữ ký tới trust anchor được tin cậy.
- Tên host hoặc IP phù hợp với identity được kiểm tra.
- Mục đích sử dụng/key usage phù hợp.
- Các ràng buộc và policy khác của validator.
- Revocation nếu client/chính sách có kiểm tra.

Thời gian nằm trong validity không tự chứng minh certificate đáng tin. Đồng hồ đúng không sửa được một hostname sai.

Khái niệm khoảng hiệu lực X.509 được chuẩn hóa trong [RFC 5280, mục 4.1.2.5](https://www.rfc-editor.org/rfc/rfc5280.html#section-4.1.2.5).

### 5.2. Bảng phân biệt triệu chứng

| Thông báo/nhóm lỗi | Có thể liên quan thời gian? | Cần phân biệt |
|---|---|---|
| Certificate not yet valid | Có | Client quá chậm, cert được phát hành/deploy với thời điểm tương lai, chain member chưa có hiệu lực |
| Certificate has expired | Có | Client quá nhanh hoặc certificate thật sự hết hạn |
| Unable to get local issuer | Không đủ dữ liệu để quy cho giờ | Chain thiếu hoặc trust store không phù hợp |
| Hostname mismatch | Thường là identity/URL/deployment | SNI, URL, certificate SAN và endpoint thật |
| Self-signed/untrusted issuer | Chủ yếu trust policy | Không cài CA nhận từ nguồn chưa xác minh |
| TLS handshake failure | Rất rộng | Protocol, cipher, mTLS, network, proxy hoặc lỗi khác |
| Client certificate rejected | Có thể | Đồng hồ server xác minh, chain, EKU, revocation, mapping |
| Certificate revoked | Không được “sửa” bằng đổi giờ | Kiểm tra revocation và vòng đời credential theo policy |

Tên lỗi giữa thư viện có thể khác. Đọc error depth hoặc certificate cụ thể nếu được in; đừng chỉ nhìn leaf certificate trong khi intermediate là thành phần hết hạn.

### 5.3. Đọc certificate public đã có

Nếu lab cung cấp tệp public certificate:

~~~bash
openssl version
openssl x509 -in /opt/time-lab/certs/server.pem \
  -noout -subject -issuer -dates
openssl x509 -in /opt/time-lab/certs/server.pem \
  -noout -ext subjectAltName
~~~

Đây là đọc certificate, không cần private key. Không yêu cầu xuất key để xem notBefore/notAfter.

Thực hiện tương tự với intermediate cần kiểm tra. Certificate public vẫn có thể chứa tên nội bộ; khi báo cáo chỉ trích phần cần thiết.

Đọc một tệp certificate chưa chứng minh server đang phục vụ đúng tệp đó. Khi sự cố liên quan deployment, cần đối chiếu fingerprint/chain thật của endpoint ở đúng SNI, node và thời điểm.

### 5.4. Kiểm tra endpoint được phép

Với endpoint lab đã được cấp, không có request có credential:

~~~bash
curl -q --connect-timeout 3 --max-time 10 \
  --fail --show-error --silent \
  https://service.lab.test/health
TIME_TLS_CURL_RC=$?
printf 'tls_probe_rc=%s\n' "$TIME_TLS_CURL_RC"
~~~

Chỉ dùng khi DNS/route/proxy contract của fixture đã biết. Curl có thể chịu proxy environment; không mặc định đây là kết nối direct nếu chưa kiểm tra nguồn proxy.

Không dùng -k để tạo kết quả xanh. Nếu endpoint dùng CA nội bộ đã được lab cấp tin cậy, dùng trust đúng theo hướng dẫn fixture, không tải CA từ chính kết nối chưa xác minh rồi tự tin nó.

### 5.5. OpenSSL s_client không tự giống mọi client TLS

Một lệnh khoanh vùng hữu hạn, khi host lab và trust chain đã được chuẩn bị:

~~~bash
timeout 10s openssl s_client \
  -connect service.lab.test:443 \
  -servername service.lab.test \
  -verify_hostname service.lab.test \
  -verify_return_error \
  -CAfile /opt/time-lab/certs/root-ca.pem \
  -brief </dev/null
TIME_TLS_OPENSSL_RC=$?
printf 'openssl_probe_rc=%s\n' "$TIME_TLS_OPENSSL_RC"
~~~

`-servername` gửi SNI; `-verify_hostname` yêu cầu kiểm identity tương ứng. Không coi chỉ có SNI là đã làm hostname verification.

`-verify_return_error` giúp phép thử dừng/trả lỗi khi verification thất bại. S_client là công cụ thử và có hành vi tiếp tục sau lỗi trong một số cách gọi mặc định; phải đọc output và option đúng. Xem [OpenSSL s_client](https://docs.openssl.org/master/man1/openssl-s_client/).

`timeout` giới hạn thời gian; nếu nó kết thúc vì timeout, exit code đó không là chứng nhận certificate đã pass/fail theo một nguyên nhân duy nhất.

Lệnh này đi trực tiếp theo khả năng OpenSSL, không tự sao chép mọi proxy/config của curl. Nếu hạ tầng yêu cầu proxy, dùng quy trình endpoint được cấp và công cụ hỗ trợ đúng; đừng so hai đường khác nhau mà gọi là kiểm tra tương đương.

### 5.6. Khi nào nghi đồng hồ, khi nào nghi certificate?

Ví dụ:

~~~text
Nguồn tham chiếu đã xác minh: 2030-06-15T12:00:00Z
Client:                       2030-05-31T12:00:00Z
Leaf notBefore:               2030-06-01T00:00:00Z
Leaf notAfter:                2030-07-01T00:00:00Z
~~~

Client đang chậm 15 ngày so với tham chiếu theo dữ liệu này. Leaf nằm trong validity tại thời điểm tham chiếu nhưng chưa có hiệu lực theo client. Đây là bằng chứng hỗ trợ lỗi clock phía client.

Nếu tham chiếu và client đều là `2030-07-02T12:00:00Z`, cùng leaf đã hết hạn thật theo hai nguồn. Sửa clock không phải lời giải; cần quy trình gia hạn/deploy certificate.

Trong cả hai ca, vẫn cần xem chain/hostname và endpoint đang phục vụ certificate nào. Đừng suy ra mọi kiểm tra còn lại đã đạt chỉ từ bảng validity.

## 6. Kerberos và sai lệch giữa các bên

### 6.1. Timestamp là một phần của giao thức

Kerberos dùng ticket và các dữ liệu có thời điểm/giới hạn theo policy. Nếu client, KDC hoặc application server lệch quá ngưỡng cho phép, trao đổi có thể bị từ chối.

Trong MIT Kerberos, có thiết lập `clockskew` với giá trị mặc định được tài liệu nêu, nhưng deployment/library/platform có thể có policy khác. Không lấy một con số mặc định làm SLA toàn bộ hệ thống. Xem [MIT Kerberos: clockskew](https://web.mit.edu/kerberos/krb5-latest/doc/admin/conf_files/krb5_conf.html#libdefaults).

Không tăng tolerance chỉ để che một node chạy sai giờ. Mục tiêu là khôi phục đồng bộ theo nguồn và đánh giá credential còn hợp lệ.

### 6.2. Thu đúng dữ liệu

Trên client được phép, có thể đọc ticket metadata hiện có:

~~~bash
klist
~~~

Chỉ dùng nếu hệ thống đã có Kerberos và bạn có quyền xem credential cache của chính tài khoản. Không xuất cache, keytab hoặc token vào báo cáo.

Dữ liệu có thể cần:

~~~text
Client/KDC/service:
UTC và nguồn đồng bộ của từng bên:
Ticket start/end/renew-until:
Realm/principal liên quan đã được che:
Thông báo lỗi chính xác:
Request/correlation ID và thời điểm:
Clock-skew policy của đúng thành phần:
~~~

Không chạy kinit lặp với password thật để tạo nhiều lỗi/khóa tài khoản. Trong lab dùng dữ liệu giả lập hoặc tài khoản thử được cấp với quy trình riêng.

### 6.3. Ticket hết hạn khác clock skew

Một ticket hết hạn thật có thể cần cấp mới theo quy trình sau khi clock đã đúng. Việc đồng bộ giờ không kéo dài tuổi thọ ticket hoặc làm mọi credential cũ hợp lệ trở lại.

Một cảnh báo skew cần được đối chiếu các bên đang trao đổi, không chỉ giờ desktop. Nếu KDC đúng nhưng một application server chậm, chỉ client sẽ không đủ.

Không xóa toàn bộ credential cache như bước đầu khi chưa cần, vì có thể mất dữ kiện và làm gián đoạn phiên. Không chỉnh replay cache hoặc policy an toàn để né lỗi.

### 6.4. Ví dụ ngưỡng trên giấy

Giả sử một lab quy định cụ thể:

~~~text
Reference/KDC: 12:00:00Z
Client A:     12:07:00Z
Client B:     11:56:00Z
Ngưỡng giả định của lab: |offset| <= 300 giây
~~~

Theo quy ước offset local trừ reference:

- A: +420 giây, vượt ngưỡng.
- B: -240 giây, nằm trong ngưỡng thời gian giả định.

B nằm trong ngưỡng **chỉ** đạt điều kiện thời gian của bài tính. Nó chưa chứng minh ticket, principal, key hoặc authorization đều đúng.

## 7. Token và mã xác thực theo thời gian

### 7.1. JWT: exp, nbf và iat

Các claim thường gặp:

| Claim | Ý nghĩa thời gian cơ bản | Không được suy ra |
|---|---|---|
| `exp` | Thời điểm sau đó token không được chấp nhận theo kiểm tra tương ứng | Token có chữ ký đúng hoặc được phép dùng cho mọi audience |
| `nbf` | Trước thời điểm này token chưa được chấp nhận | Issuer clock chắc chắn đúng |
| `iat` | Thời điểm phát hành | Mọi verifier đều bắt buộc kiểm tuổi theo một rule giống nhau |

JWT NumericDate thường là số giây từ Unix epoch theo định nghĩa. Một timestamp 13 chữ số từ milliseconds có thể bị dùng sai nếu thư viện chờ seconds.

Kiểm tra token không chỉ có thời gian: chữ ký, thuật toán cho phép, issuer, audience và policy ứng dụng vẫn quan trọng. Việc đọc payload không tự xác minh token. Xem [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519).

### 7.2. Verifier quá nhanh hoặc quá chậm

Giả sử token có:

~~~text
nbf = 12:00:00Z
exp = 12:02:00Z
Thời điểm tham chiếu = 12:00:30Z
~~~

Một verifier tự tin rằng hiện tại là `12:07:00Z` có thể báo expired. Verifier cho rằng mới `11:58:00Z` có thể báo not-yet-valid.

Nếu issuer phát nbf trong tương lai vì clock của issuer chạy trước, verifier đang đúng giờ cũng có thể từ chối. Không sửa giờ verifier đúng để chạy theo issuer sai.

### 7.3. Leeway là policy, không phải cách đồng bộ

Một triển khai có thể có leeway nhỏ cho clock skew theo thiết kế. Kích thước, cách áp dụng và claim được kiểm tùy phần mềm.

Không tự nới leeway tới hàng giờ để bù một node lệch hàng giờ. Việc đó thay phạm vi chấp nhận credential và có thể che drift tiếp tục xảy ra.

Sau khi sửa clock, token cũ có thể đã hết hạn thật; cần cấp mới/đăng nhập lại theo quy trình, không phát lại token thu từ log để thử.

### 7.4. Không gửi token lên công cụ giải mã công cộng

JWT có thể mang dữ liệu nhạy cảm hoặc quyền truy cập, kể cả khi payload chỉ là base64url. Không dán bearer token, refresh token hoặc session cookie vào một website để đọc timestamp.

Bài dùng các claim số giả lập, không có token thật, chữ ký hay quyền truy cập. Có thể đổi epoch sang UTC bằng công cụ local chỉ đọc; không cần secret.

### 7.5. TOTP khác HOTP và khác mật khẩu tĩnh

TOTP dùng một time factor chia thời gian thành các bước theo tham số. Kích thước bước và cửa sổ verifier là policy của triển khai; 30 giây là giá trị phổ biến trong chuẩn, không phải mọi hệ thống đều dùng cùng cửa sổ chấp nhận.

Thiết bị tạo mã và verifier lệch có thể rơi vào các bước khác nhau. Mạng chậm, nhập gần ranh giới, replay hoặc tài khoản/seed sai cũng có thể gây từ chối.

Không mở rộng cửa sổ hoặc reset MFA của tài khoản thật chỉ từ một lần nhập thất bại. Không yêu cầu QR, seed hoặc mã OTP thật để làm bài. Xem [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html).

### 7.6. Mô hình tính time factor

Trong một bài tính với `T0 = 0` và `X = 30 giây`:

~~~text
T = floor(epoch_seconds / 30)
~~~

Hai timestamp cách nhau vài giây nhưng ở hai phía ranh giới có thể cho T khác nhau. Hai timestamp cách nhau gần 29 giây trong cùng khoảng có thể vẫn cùng T.

Đạt điều kiện cửa sổ time factor chưa chứng minh OTP đúng: key, thuật toán, account mapping và chống replay vẫn cần được kiểm tra. Bài chỉ tính thời gian, không tạo hoặc thử mã đăng nhập.

## 8. DNSSEC và dữ liệu có thời hạn khác

### 8.1. DNSSEC có thời hạn chữ ký

RRSIG có thời điểm inception/expiration. Một validator sai giờ có thể xem chữ ký chưa có hiệu lực hoặc đã hết hạn dù dữ liệu đang đúng ở thời điểm tham chiếu.

SERVFAIL không tự chứng minh clock sai; chain/trust anchor, dữ liệu zone, network và policy validation cũng có thể gây lỗi. Cần đọc log validator và thời gian trước khi kết luận.

Các trường thời gian RRSIG được mô tả tại [RFC 4034, mục 3.1.5](https://www.rfc-editor.org/rfc/rfc4034.html#section-3.1.5).

Bài không tắt DNSSEC hoặc thêm negative trust anchor để bỏ qua một lỗi chưa được hiểu.

### 8.2. OCSP, CRL và request có chữ ký

Một số dữ liệu revocation có mốc cập nhật/hạn dùng. Một số API ký request bằng timestamp chấp nhận trong cửa sổ giới hạn. SAML cũng có các điều kiện thời gian theo protocol/profile tương ứng.

Chẩn đoán vẫn theo nguyên tắc chung:

~~~text
Ai tạo mốc?
Ai xác minh?
Hai bên dùng clock nào?
Mốc được mã hóa theo đơn vị/timezone nào?
Policy chấp nhận cụ thể là gì?
Sai lệch hiện tại và tuổi mẫu là bao nhiêu?
~~~

Không lấy “token expired” của một hệ thống để giả định semantics exp của JWT cho mọi protocol. Đọc tài liệu của triển khai thực tế trước khi đổi policy.



## 9. Quy trình chẩn đoán có thể kiểm chứng

### 9.1. Bước 1 — giữ thông báo lỗi và phạm vi

Ghi một sự kiện cụ thể:

~~~text
Ứng dụng/node:
URL/service/realm theo phạm vi:
Client và verifier:
Thông báo lỗi nguyên văn đã loại secret:
Lần bắt đầu:
Sự kiện trước đó: boot, resume, snapshot, deploy, NTP change...
Correlation/request ID:
Credential loại gì:
~~~

Không thu password, bearer token, keytab, OTP seed hoặc private key để chứng minh lỗi clock. Metadata thời gian và lỗi đã che thường đủ cho bước đầu.

Một sự cố ở một node sau load balancer cần gắn node thật, không chỉ hostname chung. Nếu một phần request lỗi, có thể một backend lệch giờ hoặc phục vụ chain khác.

### 9.2. Bước 2 — chuẩn hóa timestamp về UTC

Giữ cả chuỗi gốc và giá trị chuẩn hóa. Trên Ubuntu với GNU date, các lệnh sau **không đổi clock**:

~~~bash
date -u -d '2030-06-15T19:00:00+07:00' --iso-8601=seconds
date -u -d '2030-06-15T12:00:00Z' +%s
date -u -d '@1907755200' --iso-8601=seconds
~~~

Dấu `-d` parse/hiển thị một giá trị đầu vào. Không nhầm với lệnh đặt giờ như date -s.

Nếu timestamp không có timezone, ghi đó là dữ kiện thiếu; đừng âm thầm coi nó là UTC theo ý muốn. Đối chiếu nguồn log/ứng dụng hoặc formatter để xác định.

### 9.3. Bước 3 — lấy clock và trạng thái sync của các bên

Thu các lệnh read-only mục 4 trên đúng node. Với server do nhóm khác quản lý, lấy phần dữ liệu cần thiết theo quy trình sự cố; không đăng nhập trái phạm vi hoặc thu credential để tự kiểm.

Mỗi mẫu cần:

~~~text
Node:
Thời điểm thu:
UTC local:
Nguồn tham chiếu:
Daemon/source:
Offset và quy ước dấu:
Tuổi mẫu:
Uncertainty/điều kiện phép đo:
~~~

Không so hai lệnh chạy cách nhau 10 phút như hai mẫu đồng thời khi tolerance chỉ vài giây. Với clock drift nhanh, cần chuỗi mẫu có thời điểm rõ.

### 9.4. Bước 4 — so điều kiện thời gian của dữ liệu

Với certificate:

~~~text
Thời điểm validator:
notBefore/notAfter của thành phần chain lỗi:
Khoảng chênh tới ranh giới:
Chain/hostname/purpose đã kiểm tới đâu:
~~~

Với token:

~~~text
Thời điểm issuer/verifier:
nbf/exp/iat giả lập hoặc metadata đã loại token:
Đơn vị:
Leeway của đúng verifier:
Các kiểm tra signature/iss/aud còn lại:
~~~

Với Kerberos/TOTP, dùng policy cụ thể đã được xác minh. Không đưa một default phổ biến vào tính toán mà không ghi giả định.

### 9.5. Bước 5 — tìm nguyên nhân nguồn thời gian

| Nhóm | Dữ kiện có thể gặp | Kiểm tra theo phạm vi |
|---|---|---|
| Chưa đồng bộ sau boot | Ref time cũ, nguồn chưa chọn | Daemon/log, dependency và tiến độ hội tụ |
| Không tới được NTP source | Reach/LastRx hoặc lỗi network | DNS/route/firewall theo nguồn được cấp |
| Nguồn sai/không đáng tin | Các node cùng lệch theo một source | Đối chiếu nguồn quản lý và độ tin cậy |
| VM snapshot/resume | Clock nhảy sau sự kiện | Host/guest sync và daemon logs |
| Nhiều writer điều chỉnh clock | Log thay đổi lặp, cấu hình cạnh tranh | Chrony/timesyncd/agent/hypervisor roles |
| RTC hoặc boot time không đúng | Sai lớn ngay boot rồi phục hồi | RTC policy/host/image theo nền tảng |
| App parse sai timestamp | OS UTC đúng, dữ liệu lệch đúng offset hoặc sai đơn vị | Seconds/milliseconds/timezone formatter |
| Một node backend lệch | Lỗi theo request/node | Ma trận node, issuer và verifier |
| Credential hết hạn thật | Clock đồng bộ, mốc đã qua | Gia hạn/cấp mới theo vòng đời |
| Certificate sai chain/SNI | Clock đúng nhưng lỗi identity/trust | Deploy và trust đúng endpoint |

Không mở đường tới mọi NTP server trên Internet khi chưa biết nguồn được phép. Không thay một nguồn riêng của hạ tầng bằng một pool đoán để “thử nhanh”.

### 9.6. Bước 6 — lập thay đổi sửa đúng chủ thể

Thay đổi có thể là:

- Khôi phục đường tới nguồn thời gian được phép.
- Sửa cấu hình daemon hiện đang chịu trách nhiệm.
- Sửa clock/source của host hypervisor theo quy trình nền tảng.
- Sửa timestamp serialization của ứng dụng.
- Gia hạn/deploy đúng certificate.
- Cấp lại credential đã hết hạn thật sau khi clock ổn định.

Bài tập trung chẩn đoán, không chạy các thay đổi quản trị trên máy thật. Khi sự cố đã được phân công sửa, cần backup/cửa sổ vận hành, chọn cách điều chỉnh phù hợp và tiêu chí sau thay đổi.

### 9.7. Step và slew là một lựa chọn vận hành

Slew điều chỉnh dần tốc độ, còn step nhảy system clock tới mốc khác theo cơ chế daemon. Một offset lớn có thể cần thời gian lâu để hội tụ nếu chỉ slew.

Step có thể ảnh hưởng timestamp, scheduler, timeout, log và ứng dụng dùng wall clock. Không buộc step theo thói quen trên database, cluster hoặc hệ thống xác thực đang chạy.

Bài không gọi makestep, date -s, timedatectl set-time hoặc tắt NTP để tạo drift. Một kế hoạch khắc phục phải xét yêu cầu workload, không chỉ mục tiêu làm số offset về nhỏ ngay.

### 9.8. Bước 7 — xác minh sau khắc phục

Kiểm chứng hai lớp:

1. **Nguồn thời gian:** daemon chọn nguồn được phép, mẫu mới, offset/uncertainty đạt tiêu chí trong một khoảng theo dõi.
2. **Chức năng:** phép TLS/xác thực ban đầu được chạy lại theo quy trình với credential hợp lệ và không nới kiểm tra.

Nếu token/ticket/OTP đã hết hạn trong quá trình xử lý, dùng credential mới theo quy trình. Không yêu cầu replay credential cũ để buộc nó pass.

Nếu sau khi clock ổn định lỗi vẫn còn, quay lại chain/hostname/issuer/audience/key/network. “Giờ đã đúng” không có nghĩa nguyên nhân duy nhất đã được chứng minh.

## 10. Log khi wall clock đã nhảy

### 10.1. Timestamp nhìn ngược chưa chắc sự kiện đi ngược

Nếu clock được step lùi, hai dòng log theo wall time có thể trông như đảo thứ tự. Nếu clock step tiến, có thể thấy một khoảng trống lịch mà process không thật sự chờ từng đó thời gian.

Đừng xóa log hoặc sửa timestamp lịch sử để làm báo cáo đẹp. Ghi sự kiện điều chỉnh clock và phạm vi ảnh hưởng.

### 10.2. Đọc log theo boot và monotonic

Với journal của máy được phép:

~~~bash
journalctl --list-boots
sudo journalctl -b -o short-iso-precise --no-pager -n 100
sudo journalctl -b -o short-monotonic --no-pager -n 100
~~~

Chọn unit cụ thể khi đã biết để giảm phạm vi. Monotonic display giúp xem thứ tự/độ dài trong boot theo metadata journal phù hợp; không dùng nó làm UTC tuyệt đối.

Không so monotonic timestamp của hai máy hoặc hai boot như cùng một trục chung. Cần boot ID/correlation ID và wall-clock mapping để đối chiếu hệ phân tán.

Journal options được mô tả tại [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

### 10.3. Một ví dụ timeline

~~~text
Boot X:
  monotonic +100s: client gửi request
  monotonic +101s: nhận lỗi certificate not yet valid
  monotonic +110s: daemon điều chỉnh wall clock
  monotonic +115s: phép thử mới đạt

Wall clock:
  trước điều chỉnh: 2030-05-31T12:00:xxZ
  sau điều chỉnh:   2030-06-15T12:00:xxZ
~~~

Đây là dữ liệu mô phỏng, không phải yêu cầu tạo một bước nhảy thật. Timeline hỗ trợ liên hệ lỗi và sự kiện sửa, nhưng vẫn cần chứng minh certificate/đường kết nối không thay ngoài dự kiến.

## 11. Lab A — tính sai lệch và validity, không đổi giờ

### 11.1. Dữ liệu chung

Các ca ở lab là **độc lập**, không cộng offset của ca này vào ca khác.

Mốc tham chiếu của bài:

~~~text
R = 2030-06-15T12:00:00Z
R epoch = 1907755200 giây
~~~

Ngày năm 2030 là dữ liệu học tập để tính, không phải thời gian cần đặt cho máy hiện tại.

Certificate public của lab có:

~~~text
Subject/SAN: service.lab.test
notBefore: 2030-06-01T00:00:00Z
notAfter:  2030-07-01T00:00:00Z
~~~

Giả định riêng cho phần tính: signature/chain/hostname/purpose không có lỗi khác. Khi làm OpenSSL offline sẽ kiểm thêm theo fixture.

### 11.2. Ca A1 — client chạy sau

~~~text
Reference: 2030-06-15T12:00:00Z
Client:    2030-05-31T12:00:00Z
~~~

Yêu cầu:

1. Tính offset theo quy ước local-reference.
2. Certificate nằm trong validity tại reference không?
3. Client sẽ so với vị trí nào của notBefore?
4. Nêu một bước chẩn đoán tiếp theo trước khi sửa.

### 11.3. Ca A2 — client chạy trước

~~~text
Reference: 2030-06-15T12:00:00Z
Client:    2030-07-02T12:00:00Z
~~~

Yêu cầu tương tự A1, chú ý notAfter. Không kết luận certificate phải được gia hạn chỉ từ đồng hồ client đang lệch.

### 11.4. Ca A3 — khác timezone, cùng instant

~~~text
Client A: 2030-06-15T12:00:00Z
Client B: 2030-06-15T19:00:00+07:00
~~~

Yêu cầu:

1. Chuẩn hóa B về UTC.
2. Offset B so A là bao nhiêu?
3. Có cần thay timezone hoặc clock để TLS dùng cùng thời điểm không?
4. Nếu ứng dụng vẫn so sai, cần xem loại lỗi dữ liệu nào?

### 11.5. Ca A4 — certificate hết hạn thật

~~~text
Reference: 2030-07-02T12:00:00Z
Client:    2030-07-02T12:00:00Z
Certificate vẫn là fixture trên.
~~~

Yêu cầu phân biệt với A2: điều gì đã đổi trong bằng chứng? Có được đặt clock lùi về tháng 6 để tiếp tục dùng certificate này không?

### 11.6. Tự tính bằng GNU date

Không đặt system clock. Có thể chuyển các chuỗi sang epoch:

~~~bash
date -u -d '2030-05-31T12:00:00Z' +%s
date -u -d '2030-06-15T12:00:00Z' +%s
date -u -d '2030-07-02T12:00:00Z' +%s
~~~

Kết quả dùng để làm phép trừ trong bài. Dữ liệu có thể đọc/đổi định dạng ngay cả khi clock hệ điều hành đang ở năm khác.

## 12. Lab B — OpenSSL offline với thời gian tham chiếu riêng

### 12.1. Fixture certificate được cung cấp sẵn

Người quản lý lab chuẩn bị hai **tệp public**, không có private key:

~~~text
/opt/time-lab/certs/root-ca.pem
/opt/time-lab/certs/server.pem
~~~

Contract:

- Root CA có validity bao phủ toàn bộ các mốc thử, ví dụ năm 2029 tới 2032.
- Root có CA constraints và mục đích phù hợp với chain của fixture.
- Root trực tiếp ký server certificate, không cần intermediate trong lab này.
- Server certificate có SAN `service.lab.test`, mục đích server phù hợp.
- Server validity đúng dữ liệu mục 11.
- Signature/algorithm và các extension được OpenSSL bản cài chấp nhận.
- Fingerprint/hash được người quản lý xác nhận; hai tệp chỉ là dữ liệu lab.

Nếu chưa có fixture, hoàn thành phần tính và ghi “OpenSSL offline chưa thực hiện”. Không tạo CA/private key thật hoặc tải certificate ngẫu nhiên để lấp chỗ trống.

Root fixture chỉ dùng với `-CAfile` cho command thử, không được cài vào trust store toàn máy.

### 12.2. Đọc tệp trước khi verify

~~~bash
openssl version
openssl x509 -in /opt/time-lab/certs/root-ca.pem \
  -noout -subject -issuer -dates -fingerprint -sha256
openssl x509 -in /opt/time-lab/certs/server.pem \
  -noout -subject -issuer -dates -fingerprint -sha256
openssl x509 -in /opt/time-lab/certs/server.pem \
  -noout -ext subjectAltName
~~~

Xác nhận đúng contract. Nếu validity khác, không sửa số đáp án để giả vờ fixture khớp; dùng dữ liệu thực với bài được điều chỉnh rõ hoặc báo thiếu fixture.

Không cần cấp quyền ghi các tệp. Các command đọc/verify không cần quyền root trong điều kiện tệp public đọc được.

### 12.3. Verify ở mốc trong validity

~~~bash
openssl verify \
  -CAfile /opt/time-lab/certs/root-ca.pem \
  -purpose sslserver \
  -verify_hostname service.lab.test \
  -attime 1907755200 \
  /opt/time-lab/certs/server.pem
TIME_VERIFY_MID_RC=$?
printf 'verify_mid_rc=%s\n' "$TIME_VERIFY_MID_RC"
~~~

`-attime` chỉ đặt thời gian tham chiếu cho phép xác minh OpenSSL đó; nó không đổi giờ OS, NTP daemon hoặc process khác.

Kỳ vọng fixture: verify thành công ở `2030-06-15T12:00:00Z`. Đây là kiểm tra certificate offline, không kết nối HTTPS, không kiểm tra revocation online và không chứng minh server đang phục vụ tệp này.

Cơ chế attime có tại [OpenSSL Verification Options](https://docs.openssl.org/master/man1/openssl-verification-options/).

### 12.4. Verify trước notBefore

~~~bash
openssl verify \
  -CAfile /opt/time-lab/certs/root-ca.pem \
  -purpose sslserver \
  -verify_hostname service.lab.test \
  -attime 1906459200 \
  /opt/time-lab/certs/server.pem
TIME_VERIFY_EARLY_RC=$?
printf 'verify_early_rc=%s\n' "$TIME_VERIFY_EARLY_RC"
~~~

Mốc này là `2030-05-31T12:00:00Z`. Kỳ vọng lỗi thời gian chưa có hiệu lực ở server certificate, theo fixture các thành phần khác đúng.

Đọc error/depth thực tế; không chỉ kiểm command trả khác 0. Một lỗi parse/chain khác cũng có thể trả nonzero nhưng không chứng minh mục tiêu thời gian.

### 12.5. Verify sau notAfter

~~~bash
openssl verify \
  -CAfile /opt/time-lab/certs/root-ca.pem \
  -purpose sslserver \
  -verify_hostname service.lab.test \
  -attime 1909224000 \
  /opt/time-lab/certs/server.pem
TIME_VERIFY_LATE_RC=$?
printf 'verify_late_rc=%s\n' "$TIME_VERIFY_LATE_RC"
~~~

Mốc là `2030-07-02T12:00:00Z`. Kỳ vọng expired theo thời gian tham chiếu của phép thử.

Ba lần dùng cùng tệp/trust/hostname/purpose, chỉ đổi attime, giúp cô lập một biến. Không thay host clock và không cần hoàn nguyên thời gian sau bài.

### 12.6. Chứng minh clock không sửa hostname

Ở mốc trong validity, cố ý dùng một hostname **giả định cho phép thử offline**, không gửi request:

~~~bash
openssl verify \
  -CAfile /opt/time-lab/certs/root-ca.pem \
  -purpose sslserver \
  -verify_hostname wrong.lab.test \
  -attime 1907755200 \
  /opt/time-lab/certs/server.pem
TIME_VERIFY_NAME_RC=$?
printf 'verify_name_rc=%s\n' "$TIME_VERIFY_NAME_RC"
~~~

Kỳ vọng mismatch theo SAN fixture. Điều đó minh họa thời gian đạt vẫn chưa đủ cho identity.

Không sửa SAN/trust store để làm ca sai pass. Ca negative đạt mục tiêu khi lỗi đúng nguyên nhân expected được ghi nhận.

### 12.7. Kết thúc lab offline

Đọc lại UTC của máy nếu muốn đối chiếu trước-sau:

~~~bash
date -u --iso-8601=seconds
timedatectl status
~~~

Clock đã chạy tự nhiên theo thời gian thực; không cần đưa về các mốc năm 2030 vì chưa từng đổi nó.

Không có credential để thu hồi và không có CA được cài toàn hệ thống. Giữ ghi chú kết quả/exit code; dữ liệu fixture vẫn do lab quản lý.



## 13. Lab C — token, Kerberos và TOTP bằng dữ liệu giả lập

Các ca dưới đây độc lập với nhau và không dùng credential thật. Tính điều kiện thời gian không thay việc xác minh mật mã hoặc quyền truy cập.

### 13.1. Ca C1 — token còn hiệu lực nhưng verifier chạy trước

Giả định policy lab:

~~~text
nbf = 1907755200 = 2030-06-15T12:00:00Z
exp = 1907755320 = 2030-06-15T12:02:00Z
Leeway = 0, chỉ dùng cho bài tính

Reference lúc request = 2030-06-15T12:00:30Z
Verifier tự đọc       = 2030-06-15T12:07:00Z
~~~

Yêu cầu:

1. Tính offset verifier so reference.
2. So điều kiện nbf/exp tại reference.
3. So điều kiện tại verifier.
4. Nêu bằng chứng cần có trước khi sửa đồng hồ của bên nào.
5. Liệt kê hai điều thời gian đạt vẫn chưa chứng minh về token.

Không dùng token có thật để “thử lại” trên một endpoint. Đây chỉ là bảng số.

### 13.2. Ca C2 — verifier chạy sau

Giữ claim và reference C1, nhưng verifier đọc:

~~~text
2030-06-15T11:58:00Z
~~~

Tính offset và giải thích lỗi chưa có hiệu lực theo điều kiện lab. Không cộng offset C1 vào C2.

### 13.3. Ca C3 — issuer chạy trước

Giả định:

~~~text
Reference lúc phát hành/kiểm tra: 2030-06-15T12:00:30Z
Verifier clock:                 2030-06-15T12:00:30Z
Issuer clock lúc phát hành:     2030-06-15T12:07:00Z

Token giả lập:
  nbf: 2030-06-15T12:07:00Z
  exp: 2030-06-15T12:09:00Z
Leeway lab: 0
~~~

Yêu cầu xác định bên nào có bằng chứng lệch và vì sao không chỉnh verifier đúng chạy theo issuer sai.

Nếu issuer lỗi phát credential, kế hoạch phục hồi còn phải xem các token đã phát hành, vòng đời và quy trình cấp mới. Sửa NTP không tự thay claim trong token cũ.

### 13.4. Ca C4 — cửa sổ Kerberos giả định

Dùng policy lab `|offset| <= 300 giây` và reference/KDC `12:00:00Z`:

| Client | Local |
|---|---|
| A | `12:07:00Z` |
| B | `11:56:00Z` |

Yêu cầu tính từng offset, so ngưỡng và giải thích giới hạn của kết luận “thỏa điều kiện thời gian”.

Không dùng policy bài tính để sửa krb5.conf của máy đang chạy.

### 13.5. Ca C5 — bước thời gian TOTP

Giả định chỉ cho bài:

~~~text
X = 30 giây
T0 = 0
Verifier chỉ chấp nhận time factor thuộc:
  {T_server - 1, T_server, T_server + 1}

Server:
  2030-06-15T12:00:30Z
  epoch = 1907755230

Device D1:
  2030-06-15T12:00:59Z
  epoch = 1907755259

Device D2:
  2030-06-15T12:01:59Z
  epoch = 1907755319
~~~

Yêu cầu:

1. Tính T của server, D1 và D2.
2. Tính offset mỗi device so server.
3. Xét time factor nào nằm trong cửa sổ giả định.
4. Giải thích vì sao không thể từ bảng này kết luận OTP đã xác thực thành công.

Không có seed/key/OTP trong dữ liệu. Không cần thư viện tạo mã hoặc đăng nhập.

## 14. Hướng dẫn tự đối chiếu cho các lab

### 14.1. Lab A1

`2030-05-31T12:00:00Z` tới `2030-06-15T12:00:00Z` là 15 ngày.

~~~text
Offset client = -15 × 86400 = -1296000 giây
~~~

Certificate nằm trong validity tại reference giữa tháng 6. Theo client, thời điểm còn trước notBefore 12 giờ, nên có thể báo chưa có hiệu lực.

Cần xác minh nguồn tham chiếu, trạng thái sync/tuổi mẫu và đúng certificate/chain được phục vụ. Nếu bằng chứng clock rõ, lập sửa nguồn phía client theo quy trình, không đổi notBefore của credential để bù.

### 14.2. Lab A2

Client đi trước reference 17 ngày:

~~~text
Offset client = +17 × 86400 = +1468800 giây
~~~

Certificate còn trong validity tại reference nhưng theo client đã qua notAfter 36 giờ. Lỗi expired phía client phù hợp dữ liệu này.

Chưa đủ lý do gia hạn certificate nếu nó còn hợp lệ theo thời gian đáng tin và deployment khác đúng. Khắc phục clock, rồi chạy lại phép xác minh đầy đủ.

### 14.3. Lab A3

`19:00:00+07:00` bằng `12:00:00Z`. Offset hai thời điểm là 0.

Không cần đổi timezone/clock chỉ để hai chuỗi hiển thị giống nhau. Nếu app vẫn lệch, kiểm tra timestamp thiếu offset, formatter/parser, cách chuyển local-to-UTC hoặc một nguồn clock khác mà app dùng.

### 14.4. Lab A4

Cả reference và client đều là ngày 2 tháng 7, đã qua notAfter ngày 1 tháng 7 theo fixture. Đây là hết hạn thật theo dữ liệu, khác A2 nơi client chạy trước reference.

Không đặt clock lùi để tiếp tục dùng certificate hết hạn. Cần gia hạn/cấp mới và deploy đúng chain theo quy trình, rồi kiểm chứng endpoint và client trust.

### 14.5. Lab B

| Ca verify | Thời gian tham chiếu | Expected |
|---|---|---|
| Trong validity | `1907755200` | Thành công theo fixture đầy đủ |
| Trước notBefore | `1906459200` | Lỗi chưa có hiệu lực ở leaf |
| Sau notAfter | `1909224000` | Lỗi hết hạn ở leaf |
| Hostname sai ở mốc hợp lệ | `1907755200` | Lỗi identity theo SAN |

Phải kiểm nguyên nhân thông báo/depth, không chỉ chia success/nonzero. Nếu root/leaf fixture không đáp ứng contract, kết quả khác chưa thể được gán cho attime.

Attime không đổi clock hệ điều hành. Vì vậy đây là phép cô lập thời gian validator mà không làm gián đoạn các ứng dụng khác.

### 14.6. Lab C1

Reference `12:00:30Z` có epoch `1907755230`, nằm sau nbf và trước exp trong giả định leeway 0.

Verifier ở `12:07:00Z` có epoch `1907755620`:

~~~text
Offset = 1907755620 - 1907755230 = +390 giây
~~~

Verifier đang đi trước 6 phút 30 giây theo reference. Nó có thể xem token expired dù thời điểm reference còn hợp lệ.

Cần chứng minh reference/issuer/verifier và policy thực, rồi sửa đúng nguồn clock. Thời gian hợp lệ chưa chứng minh chữ ký, issuer, audience hoặc authorization đúng.

### 14.7. Lab C2

Verifier `11:58:00Z` có epoch `1907755080`:

~~~text
Offset = 1907755080 - 1907755230 = -150 giây
~~~

Nó chạy sau reference 2 phút 30 giây và còn trước nbf 2 phút, nên có thể xem token chưa có hiệu lực trong policy bài.

Con số không giống -120 vì reference là `12:00:30Z`, không phải `12:00:00Z`. Giữ đúng mốc so sánh là một phần của bài học.

### 14.8. Lab C3

Verifier khớp reference, còn issuer phát mốc nbf ở tương lai 6 phút 30 giây so thời điểm đó. Dữ liệu hỗ trợ điều tra clock/source của issuer.

Không làm lệch verifier đang đúng. Sau sửa issuer, xem xét token đã phát và cấp mới theo quy trình, đồng thời xác minh những kiểm tra token khác. Không nới leeway để chấp nhận mọi credential do clock sai tạo ra.

### 14.9. Lab C4

A có offset `+420 giây`, vượt ngưỡng `300 giây` của bài.

B có offset `-240 giây`, nằm trong ngưỡng giả định. B chỉ đạt phép kiểm thời gian, chưa chứng minh ticket/key/principal/authorization hay mọi bên trong một trao đổi Kerberos đầy đủ.

Ngưỡng ở lab được cho sẵn. Hệ thống thực phải đọc policy của đúng implementation và thành phần.

### 14.10. Lab C5

~~~text
T_server = floor(1907755230 / 30) = 63591841
T_D1     = floor(1907755259 / 30) = 63591841
T_D2     = floor(1907755319 / 30) = 63591843

Offset D1 = +29 giây
Offset D2 = +89 giây
~~~

Cửa sổ bài là `{63591840, 63591841, 63591842}`. D1 nằm trong cửa sổ; D2 lệch 2 bước và ngoài cửa sổ.

Đây chỉ là so time factor. Không biết key, thuật toán, tài khoản, mã nhập hoặc replay state nên không thể tuyên bố xác thực OTP thành công.

Một offset giây không chuyển thành kết luận cửa sổ độc lập với vị trí ranh giới. Bài đã cung cấp timestamp cụ thể để tính đúng floor.

## 15. Các sai lầm cần tránh khi xử lý sự cố

### 15.1. Dùng timezone để chữa offset

Nếu UTC của máy sai, đổi timezone chỉ có thể làm số giờ hiển thị trông gần một mốc nào đó. Nó không khôi phục đúng thời điểm mà validator phải dùng.

Nếu UTC đúng nhưng log hiển thị khác nhau, chuẩn hóa khi đọc và sửa formatter nếu cần. Không chỉnh đồng hồ đang đúng để làm hai chuỗi thiếu timezone giống nhau.

### 15.2. Tắt kiểm tra thời gian của credential

Những cách như bỏ validity, chấp nhận mọi JWT, tăng skew rất lớn hoặc tắt DNSSEC có thể làm lỗi biến mất ở bề mặt, nhưng thay đổi điều kiện tin cậy của hệ thống.

Không dùng chúng làm kết quả cuối của chẩn đoán. Sửa nguồn clock hoặc vòng đời credential đúng nguyên nhân, rồi giữ kiểm tra như yêu cầu thiết kế.

### 15.3. Bật NTP rồi lập tức kết luận đã xong

Một service được start/enabled chưa đảm bảo đã chọn nguồn và hội tụ. Sự cố có thể là DNS/route tới source, source không đáng tin hoặc guest bị thành phần khác chỉnh lại sau đó.

Đọc mẫu mới, độ lệch, tuổi mẫu và theo dõi trong khoảng phù hợp. Nếu chỉ có snapshot state tại một thời điểm, ghi giới hạn đó.

### 15.4. Step clock mà không xét workload

Một bước nhảy có thể làm thay thứ tự timestamp, các lịch chạy hoặc logic sử dụng wall clock. Không yêu cầu “đưa giờ lùi về trước ticket hết hạn” cho một hệ thống đang vận hành.

Kế hoạch sửa có thể cần phối hợp ứng dụng, đồng bộ các node và kiểm tra sau điều chỉnh. Nếu workload có quy tắc đặc biệt, làm theo quy trình của nó.

### 15.5. Sửa một bên trong khi bên sai là issuer/server

Một token mới lỗi trên nhiều verifier đúng giờ có thể liên quan issuer. Một mTLS failure có thể do server clock hoặc certificate client, không phải browser clock.

Luôn đánh dấu bên phát dữ liệu, bên xác minh và nguồn đồng hồ trên sơ đồ sự cố. Tránh “tất cả máy client phải đổi theo server” khi server không được chứng minh đúng.

### 15.6. Cho rằng NTP source có thể chứng minh chính nó tuyệt đối

Nguồn đồng bộ có thể sai, bị cấu hình nhầm hoặc có độ không chắc chắn không đáp ứng yêu cầu. Các client cùng đồng bộ một nguồn sai có thể khớp nhau mà vẫn sai so UTC đáng tin.

Độ đồng thuận và độ đúng so tham chiếu là hai câu hỏi. Ghi rõ mục tiêu hệ thống cần tương đối giữa node, tuyệt đối với UTC hay cả hai.

### 15.7. Dùng cùng timestamp thiếu đơn vị

JWT seconds, log milliseconds, ISO timestamp và trường hiển thị local không thể trừ trực tiếp chỉ vì đều là số/thời gian.

Giữ đơn vị rõ. Một lỗi nhân/chia 1000 không được chữa bằng đổi clock OS. Đọc schema/serializer và thử bằng dữ liệu giả lập.

## 16. Bài tập tự kiểm tra thêm

Phần này độc lập với các lab đã có đáp án. Làm trước khi đọc mục 17.

### Bài 1. Đồng hồ của ai?

Một client HTTPS báo certificate server chưa có hiệu lực. Server hiển thị giờ đúng. Điều đó có loại trừ lỗi clock phía client không? Với mTLS, ai có thể xác minh certificate của client?

### Bài 2. Hiển thị hay offset?

Hai log ghi `08:00:00Z` và `15:00:00+07:00` cùng ngày. Tính chênh thời điểm. Nếu hai dòng đều ghi `08:00:00` nhưng không có timezone thì đã đủ để tính chưa?

### Bài 3. Trust khác validity

Một certificate nằm trong validity tại thời điểm tham chiếu nhưng URL không khớp SAN. Đồng bộ giờ hoặc attime có sửa được không? Nêu hai kiểm tra khác ngoài thời gian.

### Bài 4. Chain member

Leaf còn hạn nhưng intermediate đã hết hạn theo validator. Có được kết luận đồng hồ client sai chỉ vì chỉ nhìn leaf không? Cần đọc phần nào của lỗi?

### Bài 5. State đồng bộ

Timedatectl báo NTP active. Có đủ chứng minh offset dưới 100 ms không? Cần thêm dữ liệu gì từ daemon đang dùng?

### Bài 6. Chrony fields

Một người đọc Reach 377 và nói “đã đồng bộ được 377 giây”. Nhận xét. Stratum nhỏ hơn có luôn chứng minh độ chính xác tốt hơn không?

### Bài 7. Chọn công cụ theo daemon

Máy dùng chrony nhưng timedatectl timesync-status không có dữ liệu. Có nên cài/bật timesyncd cùng lúc không? Nêu nhóm lệnh đọc phù hợp hơn.

### Bài 8. Snapshot VM

Sau restore snapshot, nhiều lỗi TLS/auth xảy ra. Viết ba giả thuyết cần kiểm tra, trong đó có ít nhất một giả thuyết ngoài đồng hồ.

### Bài 9. Token có iat tương lai

Verifier đúng theo tham chiếu, token có iat/nbf ở tương lai. Có nên đặt clock verifier chạy trước hoặc tăng leeway lớn không? Cần xem bên nào và policy nào?

### Bài 10. TOTP chưa đủ dữ liệu

Thiết bị nằm trong time-factor window nhưng OTP vẫn bị từ chối. Nêu bốn nguyên nhân khác có thể cần phân biệt mà không yêu cầu secret trong báo cáo.

### Bài 11. DNSSEC SERVFAIL

Nhiều tên DNSSEC trả SERVFAIL, clock lệch nhiều ngày. Có thể xem đó là bằng chứng cuối cùng mọi SERVFAIL đều do clock không? Cần kiểm chứng thế nào sau khắc phục?

### Bài 12. Log nhảy lùi

Wall log cho thấy response có timestamp sớm hơn request, trong cùng boot có clock step lùi. Cách đọc journal nào hỗ trợ thứ tự? Có so monotonic giữa hai máy như UTC được không?

### Bài 13. Attime

OpenSSL verify dùng attime để pass ở mốc tháng 6, còn host đang ở thời điểm khác. Điều gì đã được thay cho phép thử, điều gì chưa thay? Có được dùng kết quả đó để kết luận endpoint đang phục vụ đúng cert không?

### Bài 14. Khôi phục chức năng

Sau sửa nguồn thời gian, token cũ expired thật. Có nên tiếp tục đổi clock hoặc yêu cầu hệ thống chấp nhận token đó để chứng minh đã sửa? Nêu cách kiểm tra chức năng phù hợp.

### Bài 15. Nhiều backend

Hai backend sau cùng load balancer có một node lệch +10 phút. Vì sao một hostname chung có thể chỉ lỗi từng lúc? Báo cáo cần gắn dữ liệu nào để tìm đúng node?

### Bài 16. Viết kết luận vừa bằng chứng

Có log not-yet-valid, client chậm 15 ngày so nguồn đã xác minh, certificate đúng ở reference, nhưng chưa chạy lại sau sửa. Viết một kết luận chính xác, nêu điều còn cần kiểm chứng.

## 17. Hướng dẫn trả lời cho bài tự kiểm tra

### Đáp án bài 1

Không loại trừ. Client có thể dùng thời gian của chính nó để kiểm server certificate. Server hiển thị đúng không tự làm client đúng.

Trong mTLS, server/validator có thể kiểm certificate client theo thời gian và policy của nó. Cần xác định hướng xác minh và thành phần thực sự phát lỗi.

### Đáp án bài 2

Hai chuỗi có offset rõ chỉ cùng một thời điểm, chênh 0.

Hai chuỗi thiếu timezone chưa đủ để so instant nếu không biết schema/nguồn hiển thị. Không tự gán UTC hay timezone địa phương theo tên máy.

### Đáp án bài 3

Không. Attime hoặc đồng bộ clock chỉ thay/khôi phục thời gian tham chiếu tương ứng; hostname mismatch vẫn là lỗi identity.

Cần kiểm chain/trust anchor, hostname/SAN, purpose/key usage và các policy khác theo client. Không tắt hostname verification để làm một ca thời gian pass.

### Đáp án bài 4

Không. Phải xem certificate nào và depth nào thất bại, cùng chain thật server phục vụ. Leaf còn hạn không thay được trạng thái intermediate.

Đồng hồ có thể đúng và deployment chain sai/hết hạn thật. Cần đối chiếu với reference trước khi sửa clock.

### Đáp án bài 5

Chưa đủ. Cần source được chọn, tuổi mẫu, offset/System time theo định nghĩa tool, uncertainty/dispersion và trạng thái hội tụ.

Đọc công cụ daemon thực tế. Một ngưỡng 100 ms là tiêu chí được yêu cầu trong đề, không tự suy từ dòng active/synchronized.

### Đáp án bài 6

Reach là reachability register được in octal theo chrony, không phải thời lượng giây. Cần đọc LastRx/Ref time và các trường khác cho độ mới.

Stratum mô tả quan hệ tầng tới nguồn tham chiếu, không là chứng nhận độ chính xác cuối cùng. Network/source/uncertainty vẫn cần xét.

### Đáp án bài 7

Không tự bật daemon thứ hai. Timesync-status phục vụ timesyncd theo bản cài, không phải giao diện đầy đủ cho chrony.

Đọc chronyc tracking, sources và sourcestats cùng chrony service/log. Hiểu chủ quản lý hiện có trước khi thay đổi.

### Đáp án bài 8

Có thể guest clock bị ảnh hưởng bởi snapshot/host/guest sync; daemon chưa có nguồn/mẫu mới; hoặc ticket/token đã hết hạn thật trong khoảng ngừng.

Ngoài ra, DNS/VPN/network chưa phục hồi hoặc endpoint deploy chain khác có thể gây lỗi. Giữ dữ liệu theo node/time và không ép mọi triệu chứng về một nguyên nhân chưa chứng minh.

### Đáp án bài 9

Không làm lệch verifier đúng và không nới leeway lớn để che issuer sai. Xem clock/source của issuer cùng cách nó tính/serialize claims.

iat và nbf có semantics khác; verifier có thể áp policy riêng với tuổi token. Đọc policy thực, signature/issuer/audience, rồi cấp mới theo quy trình nếu cần sau sửa nguồn.

### Đáp án bài 10

Có thể seed/account mapping sai, thuật toán/step tham số khác, mã nhập sai, mã đã dùng/replay hoặc verifier policy khác dữ kiện giả định.

Không yêu cầu người dùng gửi seed/QR hay OTP thật vào báo cáo. Thu metadata/policy và lỗi đã che theo quy trình tài khoản.

### Đáp án bài 11

Chưa phải kết luận cuối. Clock lệch hỗ trợ giả thuyết validity RRSIG, nhưng SERVFAIL có nhiều nguyên nhân khác.

Sau sửa nguồn và đạt thời gian, kiểm query đúng tên/type trên đúng validator, log và trust/zone/network. Không tắt validation làm tiêu chí phục hồi.

### Đáp án bài 12

Đọc journal theo boot và short-monotonic giúp đối chiếu thứ tự/khoảng trong boot theo metadata. Giữ boot ID và thời điểm clock step.

Không so monotonic của hai máy/boot như một UTC chung. Hệ phân tán cần mapping thời gian và correlation/request ID.

### Đáp án bài 13

Thời gian tham chiếu của phép verify OpenSSL đã thay; clock OS, daemon NTP và process khác chưa bị đổi.

Verify offline không kết nối endpoint, không biết deployment thực và không làm đầy đủ mọi kiểm tra online như revocation theo client. Cần phép endpoint riêng nếu mục tiêu là dịch vụ đang chạy.

### Đáp án bài 14

Không. Token cũ có thể đã hết hạn thật; không đưa hệ thống quay về thời gian sai để làm nó pass.

Dùng credential mới theo quy trình sau khi nguồn thời gian ổn định, kiểm chức năng ban đầu với các kiểm tra tin cậy giữ đúng policy. Ghi sự khác nhau giữa sửa clock và vòng đời credential.

### Đáp án bài 15

Load balancer có thể chuyển request tới các backend khác nhau; node lệch giờ đánh giá credential khác node đúng.

Báo cáo cần backend/node ID, request/correlation ID, UTC clock/source của từng verifier, thông báo lỗi và thời điểm cùng credential metadata đã che. Hostname chung không đủ quy nguồn node.

### Đáp án bài 16

Một kết luận phù hợp: “Dữ liệu hỗ trợ mạnh lỗi thời gian phía client: clock chậm 15 ngày và certificate chưa có hiệu lực theo clock đó dù hợp lệ tại reference đã xác minh.”

Còn cần xác minh sửa nguồn clock đạt/ổn định rồi chạy lại kiểm tra TLS đầy đủ trên cùng endpoint/chain. Chưa thể ghi chức năng đã phục hồi khi chưa thực hiện phép thử đó.

## 18. Mẫu báo cáo sự cố thời gian

~~~text
Sự cố:
  Ứng dụng/client:
  Verifier thực:
  Issuer/KDC/server liên quan:
  Loại credential:
  Lỗi chính xác đã loại secret:
  Node/request/boot ID:
  Sự kiện trước lỗi:

Mốc thời gian:
  Timestamp gốc và timezone:
  Timestamp chuẩn UTC:
  Đơn vị epoch nếu dùng:
  Reference và bằng chứng tin cậy:
  Quy ước offset:
  Tuổi mẫu và uncertainty:

Clock từng bên:
  Node:
  UTC local:
  Daemon/chủ quản lý:
  Source được chọn:
  Ref time/LastRx:
  Offset/trạng thái hội tụ:
  Host/guest/container context:

Credential:
  Certificate chain/depth/validity/SAN đã đọc:
  Token claim thời gian giả lập/metadata đã che:
  Ticket hoặc TOTP policy liên quan:
  Những kiểm tra ngoài thời gian đã/chưa làm:
  Không có token/key/OTP seed/private key trong báo cáo:

Giả thuyết:
  Clock sai:
  Timestamp parse/unit/timezone sai:
  Credential hết hạn thật:
  Chain/identity/trust hoặc lỗi khác:
  Bằng chứng ủng hộ/bác bỏ:

Khắc phục được phân công:
  Chủ thể/nguồn cần sửa:
  Phương án slew/step hoặc sửa dữ liệu:
  Tác động workload:
  Backup/cửa sổ vận hành:
  Cách khôi phục nguồn cấu hình:
  Không hoàn nguyên về giờ sai chỉ để chấp nhận credential:

Xác minh:
  Mẫu thời gian mới:
  Offset/uncertainty đạt tiêu chí:
  Theo dõi ổn định:
  Credential hợp lệ mới nếu cần:
  Phép TLS/xác thực ban đầu:
  Các kiểm tra bảo mật vẫn giữ:
  Kết quả thực tế và giới hạn:
~~~

Chẩn đoán thời gian tốt cần đồng thời một nguồn tham chiếu đáng tin, dữ liệu của đúng validator và điều kiện thời gian của credential. Sửa đúng nguồn rồi kiểm lại chức năng giúp phân biệt một clock lệch với certificate/token thật sự hết hạn hoặc một lỗi tin cậy khác.

