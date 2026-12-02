# Phân tích sự cố chứng thư và đồng bộ thời gian

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích PKI, CA, certificate chain, trust store, SAN, SNI, EKU và mTLS.
- Phân biệt chứng thư hết hạn, chưa có hiệu lực, sai hostname, thiếu intermediate, CA không được tin cậy, sai key usage, lỗi OCSP/CRL và lỗi private key.
- Nhận diện cách clock skew, drift, NTP/PTP outage, leap smear không nhất quán hoặc VM pause làm hỏng TLS, token, Kerberos, chữ ký request và log correlation.
- Phân biệt **wall clock** dùng ghi thời gian lịch với **monotonic clock** dùng đo khoảng thời gian.
- Chẩn đoán từ nhiều vantage points, so sánh UTC, certificate chain thực tế, issuer, validity window, trust store và TLS handshake.
- Kiểm tra NTP/chrony/Windows Time và chứng thư bằng phép quan sát chủ yếu chỉ đọc, có quyền và không làm lộ private key.
- Tổ chức Incident Command khi lỗi chứng thư hoặc đồng hồ lan qua ingress, service mesh, API, database, identity, Kubernetes và hệ thống bên ngoài.
- Chọn mitigation có kiểm soát: cấp/triển khai chứng thư hợp lệ, sửa trust chain, khôi phục nguồn thời gian tin cậy, xử lý rotation và kiểm soát failover.
- Xác minh recovery bằng handshake thực, mTLS hai chiều, token/authorization, business transaction, thời gian giữa các node, dữ liệu và log.
- Viết runbook, diễn tập và postmortem không đổ lỗi để giảm sự cố lặp lại do certificate lifecycle và time synchronization.

Bài thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp tác động, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập**. Chứng thư và đồng hồ ảnh hưởng trực tiếp tới TLS, danh tính, token, chữ ký, consensus, replication và khả năng đối chiếu timeline.

> **Nguyên tắc:** Một certificate có thể đúng về chữ ký nhưng không hợp lệ tại thời điểm client kiểm tra. Một máy có thể hiển thị giờ đúng trong khi node khác lệch. TLS handshake thành công không chứng minh giao dịch nghiệp vụ thành công; NTP service báo active không chứng minh clock đang đồng bộ. Hãy kiểm tra **certificate identity, validity, trust path, clock source, offset và hành trình người dùng** như những bằng chứng riêng biệt.

## 1. Mô hình PKI và chứng thư số

### 1.1. Certificate xác nhận điều gì?

TLS certificate liên kết public key với danh tính được CA hoặc cơ chế trust tương ứng xác nhận. Khi client kết nối, nó kiểm tra:

- Chữ ký của issuer và chuỗi chứng thư có dẫn tới trust anchor được chấp nhận.
- Thời điểm hiện tại nằm trong khoảng hiệu lực của certificate.
- Tên host được yêu cầu khớp Subject Alternative Name (SAN).
- Key Usage và Extended Key Usage (EKU) phù hợp mục đích sử dụng.
- Thuật toán chữ ký, key size và chính sách crypto được client chấp nhận.
- Yêu cầu revocation/OCSP/CRL theo policy của client và hệ thống.

Certificate không chứng minh ứng dụng phía sau hoạt động tốt, dữ liệu đúng hoặc endpoint được phép truy cập mọi API. Nó là một phần của xác thực danh tính và thiết lập kênh bảo mật.

### 1.2. Thành phần cơ bản

| Thành phần | Vai trò | Lỗi thường gặp |
| --- | --- | --- |
| **Root CA** | Trust anchor được client cài/định cấu hình tin cậy | Root hết hạn, bị gỡ khỏi trust store, trust anchor sai |
| **Intermediate CA** | CA trung gian ký leaf certificate | Thiếu intermediate, intermediate hết hạn hoặc client không tìm thấy |
| **Leaf/server certificate** | Xác thực hostname/service endpoint | Hết hạn, SAN sai, sai EKU hoặc private key không khớp |
| **Client certificate** | Danh tính workload/user trong mTLS | Hết hạn, issuer không được server tin, thiếu clientAuth EKU |
| **Private key** | Chứng minh bên sở hữu public key | Sai key, quyền file sai, bị lộ hoặc không truy cập được |
| **Trust store** | Danh sách CA/root được chấp nhận | Stale bundle, thiếu CA mới, bundle khác giữa image/runtime |
| **CRL/OCSP** | Công bố trạng thái thu hồi | Không truy cập được, stale, revoked hoặc policy fail-closed |
| **Certificate manager** | Cấp, gia hạn, phân phối và theo dõi vòng đời | Renewal fail, secret không reload, inventory thiếu |

### 1.3. Certificate chain

~~~mermaid
flowchart TD
    R["Root CA / Trust Anchor"] --> I["Intermediate CA"]
    I --> L["Leaf certificate"]
    L --> E["Server hoặc workload endpoint"]
    C["TLS client trust store"] -. "Phải tin trust anchor" .-> R
    V["Client validation"] --> S["Signature, time, SAN, EKU, policy"]
    E --> V
~~~

Server thường gửi leaf và intermediate cần thiết; root thường đã nằm trong trust store của client. Nếu server chỉ gửi leaf mà thiếu intermediate, một số client có thể dựng chain nhờ cache/AIA hoặc intermediate đã cài, trong khi client khác thất bại. Không dựa vào việc một browser truy cập được để kết luận mọi runtime đều có chain đầy đủ.

### 1.4. Root, intermediate và leaf có vòng đời khác nhau

- Root CA thường có thời hạn dài và được phân phối qua trust store/OS/image.
- Intermediate CA có thể được rotate hoặc thay đổi khi CA hierarchy cập nhật.
- Leaf certificate thường có thời hạn ngắn hơn và được tự động renew.
- Leaf mới có thể được ký bởi intermediate mới mà một số workload chưa trust.
- Root rotation cần giai đoạn overlap và cập nhật trust bundle có kế hoạch.
- Certificate hết hạn và private key bị compromise là hai loại incident khác nhau, cần playbook khác nhau.

## 2. TLS handshake và nơi phát sinh lỗi

### 2.1. Luồng handshake khái quát

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server / Proxy
    participant CA as Trust Store / PKI
    C->>S: ClientHello (SNI, versions, cipher suites)
    S->>C: ServerHello + Certificate chain
    C->>CA: Validate chain, hostname, validity, policy
    C->>S: Finished / key confirmation
    opt mTLS
        S->>C: CertificateRequest
        C->>S: Client certificate + proof of key
        S->>CA: Validate client chain and identity
    end
    C->>S: Encrypted application request
    S->>C: Encrypted response
~~~

TLS 1.3 có chi tiết handshake khác TLS 1.2; sơ đồ chỉ mô tả các bước logic. Với TLS termination ở CDN/LB/Ingress, client kiểm tra certificate của edge/proxy; proxy có thể tạo kết nối TLS riêng tới backend. Cần xác định **TLS kết thúc ở hop nào** và chứng thư nào đang được kiểm tra.

### 2.2. Những lớp xác minh

1. **DNS và route:** client đến đúng endpoint không?
2. **TCP/transport:** có thiết lập kết nối tới port không?
3. **SNI:** client gửi hostname nào trong ClientHello?
4. **Certificate chain:** server gửi leaf/intermediate nào?
5. **Identity:** SAN có khớp hostname/URI identity không?
6. **Validity:** thời gian hiện tại của client nằm trong notBefore/notAfter?
7. **Trust:** chain có dẫn tới trust anchor được chấp nhận không?
8. **Purpose/policy:** EKU, key usage, algorithm và policy có hợp lệ?
9. **mTLS:** client certificate có hợp lệ và server ánh xạ identity đúng?
10. **Application:** HTTP route, authorization và business logic có hoạt động?

TLS failure ở bước 4–8 không đồng nghĩa DNS hoặc application lỗi. Ngược lại, TLS handshake thành công không chứng minh authorization và transaction đúng.

## 3. Nhận diện các loại lỗi chứng thư

| Lỗi | Triệu chứng thường gặp | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| **Expired** | Certificate has expired, notAfter ở quá khứ theo client clock | Leaf/intermediate dates, clock client/server |
| **Not yet valid** | Certificate is not yet valid | notBefore và clock tại client/proxy |
| **Hostname mismatch** | SAN không khớp hostname/SNI | Requested host, SNI, SAN |
| **Unknown CA** | Unknown issuer, unable to get local issuer | Chain gửi, trust store, CA rollout |
| **Missing intermediate** | Unable to build/verify chain | Certificate list từ server và intermediate bundle |
| **Revoked** | Revocation status báo revoked | OCSP/CRL response và issuer serial |
| **Wrong EKU/Key Usage** | Certificate purpose invalid | serverAuth/clientAuth, key usage |
| **Wrong private key** | Key mismatch, handshake/signature error | Public key fingerprint của cert và key pair metadata |
| **Unsupported algorithm** | Handshake failure hoặc algorithm rejected | Signature algorithm, key size, crypto policy |
| **SNI/default certificate** | Client nhận cert của hostname khác | Listener/virtual host/SNI routing |
| **mTLS client identity rejected** | Client certificate required/unknown | Client chain, EKU, SAN/URI identity, trust bundle |
| **OCSP/CRL failure** | Handshake delay/fail theo revocation policy | Stapling, responder reachability, cache age |
| **Certificate not reloaded** | File đã đổi nhưng process vẫn trình cert cũ | Secret version, mount behavior, proxy active cert |

Không suy từ một error string ngắn ra root cause duy nhất. Thư viện TLS khác nhau có thể diễn đạt cùng lỗi khác nhau; lấy chain, thời gian, hostname và trust store làm bằng chứng.

## 4. SAN, CN, SNI và EKU

### 4.1. SAN là danh tính được client hiện đại kiểm tra

Subject Alternative Name có thể chứa DNS names, IP addresses, URI identities hoặc loại name khác theo profile. Đối với HTTPS, hostname thường được so với DNS SAN; khi kết nối trực tiếp IP, client cần IP SAN phù hợp. Không dựa vào Common Name (CN) như phương thức thay thế phổ quát cho SAN.

Ví dụ: certificate có SAN `api.example.com` không tự động hợp lệ cho `admin.example.com`. Wildcard có quy tắc match giới hạn, thường chỉ khớp một label ở vị trí được phép; không giả định `*.example.com` khớp mọi subdomain nhiều tầng.

### 4.2. SNI là thông tin client gửi để server chọn certificate

Một IP/LB có thể phục vụ nhiều hostname. Server/proxy dùng SNI trong ClientHello để chọn certificate/virtual host. Nếu client không gửi SNI, gửi hostname sai hoặc listener map sai, server có thể trả default certificate. Kết quả là hostname mismatch dù certificate của virtual host khác hoàn toàn hợp lệ.

### 4.3. EKU và Key Usage

- `serverAuth`: certificate được dùng xác thực server TLS theo profile.
- `clientAuth`: certificate được dùng xác thực client trong mTLS.
- `digitalSignature`, `keyEncipherment` và key usage khác phụ thuộc thuật toán/profile.
- Certificate có SAN đúng nhưng EKU không phù hợp vẫn có thể bị từ chối.
- CA policy có thể áp yêu cầu riêng về algorithm, key size, policy OID hoặc name constraints.

Không dùng cùng một leaf certificate tùy tiện cho server, client, signing và mọi workload. Tuân thủ profile của PKI nội bộ và ứng dụng.

## 5. Certificate validity và vai trò của thời gian

### 5.1. notBefore và notAfter

Mỗi certificate có thời điểm bắt đầu hiệu lực `notBefore` và kết thúc `notAfter`. Client so các giá trị này với clock mà nó sử dụng khi validate.

- Clock client chạy **sớm** có thể khiến certificate mới trông như chưa có hiệu lực.
- Clock client chạy **chậm** có thể khiến certificate đã hết hạn vẫn trông còn hạn trong một khoảng thời gian.
- Clock server lệch có thể làm token/signature/log do server phát ra có timestamp không đúng.
- Hai phía lệch theo hai hướng khác nhau có thể làm lỗi xuất hiện không nhất quán theo cohort.

Thời hạn certificate được mã hóa theo chuẩn; hiển thị UTC và cách format của công cụ có thể khác nhau. So sánh thời gian với timezone rõ ràng, ưu tiên UTC.

### 5.2. Phân biệt certificate lỗi và clock lỗi

| Quan sát | Giả thuyết | Cách phân biệt |
| --- | --- | --- |
| Nhiều certificate mới cùng báo not yet valid | Clock client/proxy chạy sớm hoặc cert được cấp với notBefore tương lai | So UTC từ nguồn độc lập, xem notBefore của nhiều cert |
| Nhiều cert khác nhau cùng báo expired | Clock client chậm hoặc issuer/rotation lỗi hàng loạt | So giờ client, server, proxy và cert chain |
| Một hostname lỗi, hostname khác cùng LB tốt | SAN/SNI/listener mapping hoặc cert riêng | Kiểm tra cert nhận được cho từng SNI |
| Một node lỗi, node khác tốt | Trust bundle, clock hoặc secret reload khác nhau | So node image, NTP offset, bundle version |
| Chỉ một runtime/container lỗi | Trust store/JVM bundle hoặc clock namespace khác | So runtime trust store và time source |
| TLS tốt nhưng JWT bị expired/not yet valid | Clock skew hoặc token issuer/validator khác | So iat, nbf, exp và UTC của issuer/consumer |
| Lỗi xuất hiện sau reboot | Time sync/RTC startup hoặc certificate bootstrap | Xem boot time, NTP source, cert validity |

Không sửa certificate trước khi kiểm tra clock, hoặc sửa clock trước khi xác minh certificate; hai thay đổi cùng lúc làm mất khả năng phân biệt nguyên nhân.

## 6. Time synchronization: NTP, chrony, PTP và đồng hồ hệ thống

### 6.1. Wall clock và monotonic clock

- **Wall clock / realtime clock:** biểu diễn ngày giờ lịch, thường đồng bộ theo UTC. Dùng cho certificate validity, token timestamps, audit logs và lịch.
- **Monotonic clock:** tăng đều để đo khoảng thời gian, timeout, latency và deadline trong process; không bị điều chỉnh lùi/tiến như wall clock theo cách thông thường.
- **Hardware RTC:** đồng hồ phần cứng giữ thời gian khi máy tắt; khi boot, hệ điều hành có thể dùng nó làm mốc ban đầu.
- **Virtual clock:** clock do hypervisor/guest kernel cung cấp; pause, migration hoặc host time issue có thể tạo sai lệch.

Ứng dụng nên dùng monotonic clock để đo duration và wall clock để lưu timestamp. Nếu dùng wall clock để tính timeout, bước chỉnh giờ có thể làm duration âm hoặc dài bất thường.

### 6.2. NTP

Network Time Protocol đồng bộ clock qua mạng. NTP client ước lượng offset, delay, jitter và chọn nguồn thời gian theo thuật toán. Các yếu tố cần xem:

- Nguồn NTP nội bộ hay public; nguồn nào là authoritative cho môi trường.
- UDP port 123 và đường mạng tới source.
- Số lượng/đa dạng nguồn, reachability và chất lượng nguồn.
- Offset, frequency drift, root delay/dispersion và stratum.
- Clock stepping hay slewing theo cấu hình.
- Authentication/NTS nếu kiến trúc yêu cầu.
- Khả năng đồng bộ khi VM suspend/resume hoặc host migrate.

NTP thông thường không tự động đồng nghĩa với kênh được xác thực/mã hóa. Network Time Security (NTS) là lựa chọn bảo vệ xác thực cho NTP nếu hạ tầng hỗ trợ và được cấu hình.

### 6.3. chrony và ntpd

`chronyd` là daemon đồng bộ thời gian phổ biến trên Linux; `chronyc` truy vấn trạng thái. Một số hệ vẫn dùng `ntpd` và `ntpq`. Không chạy hai daemon điều khiển cùng clock nếu thiết kế hệ điều hành không hỗ trợ; tránh hai nguồn điều chỉnh cạnh tranh.

### 6.4. PTP

Precision Time Protocol (PTP, IEEE 1588) được dùng khi cần độ chính xác cao hơn NTP trong mạng/thiết bị hỗ trợ, ví dụ telecom, trading, industrial control và một số hạ tầng đo lường. PTP cần thiết kế grandmaster, boundary/transparent clocks, NIC/hardware timestamping và network path phù hợp. Một service chạy NTP không tự trở thành PTP synchronized; cũng không nên dùng PTP nếu yêu cầu ứng dụng không cần và hạ tầng không hỗ trợ.

## 7. Clock offset, drift, jitter và stratum

| Thuật ngữ | Ý nghĩa | Dấu hiệu |
| --- | --- | --- |
| **Offset** | Chênh lệch giữa clock local và nguồn tham chiếu | Clock nhanh/chậm một lượng đo được |
| **Drift** | Tốc độ clock lệch dần theo thời gian | Offset tăng nếu không được điều chỉnh |
| **Frequency correction** | Điều chỉnh tốc độ clock để giảm drift | Daemon điều chỉnh tần số clock |
| **Jitter** | Độ biến thiên giữa các phép đo/độ trễ | Offset dao động, nguồn không ổn định |
| **Delay** | Độ trễ đường truyền tới nguồn thời gian | RTT/path bất thường |
| **Stratum** | Khoảng cách logic tới reference clock trong NTP hierarchy | Stratum cao hơn không tự động nghĩa clock sai |
| **Root dispersion/delay** | Ước lượng sai số tích lũy/độ trễ tới reference | Độ bất định về thời gian |
| **Leap indicator** | Trạng thái liên quan leap second của nguồn NTP | Nguồn chưa đồng bộ hoặc cảnh báo leap |

Không dùng riêng stratum thấp làm tiêu chí chọn nguồn; nguồn stratum thấp nhưng sai, mất ổn định hoặc không đáng tin vẫn có thể gây hại. Đánh giá offset, jitter, dispersion, source diversity và chính sách vận hành.

### 7.1. Step và slew

- **Step:** nhảy clock tiến/lùi ngay một lượng. Có thể làm timestamp không liên tục và ảnh hưởng process dựa trên wall clock.
- **Slew:** điều chỉnh tốc độ clock từ từ để hội tụ, tránh bước nhảy lớn nhưng cần thời gian.
- Cách daemon xử lý offset lớn phụ thuộc cấu hình và thời điểm chạy.
- Không chạy lệnh cưỡng bức step trên production trong incident nếu chưa hiểu ảnh hưởng tới database, consensus, scheduler, logs và application timers.

### 7.2. Không có ngưỡng offset chung cho mọi hệ thống

Một hệ thống token có thể cho phép clock skew trong khoảng cấu hình; hệ thống giao dịch/telecom có yêu cầu khác; consensus/lease có timeout riêng. Runbook phải ghi **ngưỡng của từng protocol/service**, đơn vị, nguồn đo và người sở hữu. Không áp đặt “lệch dưới 1 giây là an toàn” cho mọi dịch vụ.

## 8. Những failure mode đồng bộ thời gian

### 8.1. NTP source unreachable

Nguyên nhân có thể là UDP/123 bị chặn, DNS source không resolve, route/firewall thay đổi, ACL sai, NTP server lỗi hoặc source không được phép. Client có thể giữ thời gian cũ và drift dần; một số daemon giữ nguồn cuối cùng trong khi báo unsynchronized.

### 8.2. Nguồn thời gian sai hoặc không đáng tin

Nếu source bị cấu hình sai, bị compromise hoặc lấy giờ từ upstream không đúng, nhiều node có thể cùng lệch theo một hướng. Nhiều node đồng bộ với cùng một nguồn sai không tạo ra thời gian đúng. Cần kiểm tra source hierarchy và trust, không chỉ thấy các máy “giống nhau”.

### 8.3. Một node lệch so với cluster

Một VM/node có thể bị pause, suspend/resume, host migration, kernel clocksource issue hoặc NTP daemon dừng. Workload trên node đó có thể phát token/log sai và làm lỗi chỉ xuất hiện theo request được route tới node đó.

### 8.4. Nguồn thời gian không đồng nhất

Một phần node dùng NTP nội bộ, phần khác dùng public pool hoặc hypervisor sync. Khi nguồn lệch nhau, clock có thể nhảy giữa các nguồn sau reboot/network change. Kiểm kê cấu hình và source theo cohort.

### 8.5. Leap second và leap smear

Leap second và cách provider “smear” thời gian có thể tạo chênh lệch tạm thời giữa các nguồn nếu hệ thống trộn clock smeared và unsmeared. Nhiều cloud/time providers có chính sách riêng; cần theo cùng chuẩn thời gian trong hệ thống nhạy cảm. Không tự chỉnh giờ thủ công để xử lý sự kiện leap.

### 8.6. RTC/boot-time và VM lifecycle

RTC sai có thể làm máy boot với thời gian quá khứ/tương lai trước khi NTP hội tụ. VM suspend/resume, snapshot restore hoặc host migration có thể tạo offset. Workload khởi động trước khi clock sync có thể gặp TLS not-yet-valid, token invalid hoặc certificate bootstrap failure.

## 9. Các lỗi do clock skew ngoài TLS

| Thành phần | Cơ chế ảnh hưởng | Triệu chứng |
| --- | --- | --- |
| JWT/OIDC/OAuth | iat, nbf, exp so với clock issuer/validator | Token not yet valid/expired |
| Kerberos | Ticket lifetime và timestamp skew | Authentication failure |
| Cloud signed requests | Timestamp trong request signature | Request bị từ chối do clock skew |
| Database | Timestamp, lease, replication/commit ordering | Log/replication bất thường, transaction timeout |
| Distributed consensus | Lease, election timeout, deadline | Leader churn hoặc lease hết hạn tùy implementation |
| Queue/job scheduler | Scheduled time, visibility timeout, retry timestamp | Job chạy sớm/trễ hoặc retry sai |
| Audit/security logs | Timestamp không nhất quán | Khó dựng timeline và điều tra |
| Cache | Expiry/TTL dựa thời gian | Entry hết hạn sớm hoặc tồn tại lâu hơn dự kiến |
| Certificate validation | notBefore/notAfter | TLS handshake fail |
| Monitoring | Window/alert timestamps | False alert, thứ tự sự kiện sai |
| Backup/restore | Timestamp và retention | Snapshot/retention đánh giá sai |
| Idempotency | Key/window expiration | Duplicate hoặc request bị coi cũ |

Không phải mọi distributed system đều dùng wall clock để ordering/consensus; nhiều hệ dùng logical clocks, monotonic timers hoặc protocol riêng. Điều tra theo implementation, không quy mọi lỗi database/consensus cho NTP.

## 10. Certificate lifecycle và rotation

### 10.1. Vòng đời cơ bản

1. Inventory endpoint/workload và owner.
2. Xác định CA, profile, SAN, EKU, algorithm và thời hạn.
3. Tạo private key trong nơi bảo vệ phù hợp.
4. Gửi CSR tới CA/issuer.
5. Xác minh certificate được cấp đúng danh tính và chain.
6. Phân phối certificate/key qua secret manager hoặc cơ chế được duyệt.
7. Reload/restart theo hành vi của ứng dụng/proxy.
8. Kiểm tra certificate thực tế đang được phục vụ.
9. Theo dõi expiry và tự động renew trước hạn.
10. Thu hồi certificate cũ khi cần, quản lý trust bundle và audit.

### 10.2. Overlap khi rotate

Một rotation an toàn thường cần overlap để client/server có thể tin certificate cũ và mới trong giai đoạn chuyển đổi. Với CA/root rotation:

- Phân phối trust anchor mới trước khi chuyển leaf.
- Xác minh client runtime và workload đã nhận trust bundle.
- Cấp leaf theo CA/intermediate mới.
- Triển khai từng cohort/canary.
- Quan sát handshake và mTLS theo cả hai phía.
- Chỉ loại bỏ CA cũ sau khi xác minh không còn client phụ thuộc.
- Có kế hoạch rollback phù hợp với trust chain và private key.

Không xóa root/intermediate cũ ngay sau khi portal báo distribution complete; client có thể dùng trust store stale hoặc image cũ.

### 10.3. Renewal không đồng nghĩa reload

Certificate manager có thể cập nhật Kubernetes Secret/file nhưng process không tự đọc lại. Một số proxy watch file; một số cần signal/reload; một số chỉ đọc lúc startup. Cần kiểm tra **certificate được trình bày trên wire** sau renewal, không chỉ trạng thái resource.

### 10.4. cert-manager trong Kubernetes

Nếu cluster dùng cert-manager, kiểm tra resource và condition theo quyền:

~~~bash
kubectl get certificates -A
kubectl describe certificate <certificate-name> -n <namespace>
kubectl get certificaterequests -A
kubectl get issuers,clusterissuers -A
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
~~~

Resource name và version phụ thuộc cài đặt. Không đọc/hiển thị Secret data để điều tra cơ bản; không in private key hoặc certificate secret đầy đủ vào log/ticket. Có thể xem metadata/condition, issuer, renewal time và kiểm tra leaf certificate public trên endpoint.

### 10.5. Kubeadm và certificate control plane

Với cluster do kubeadm quản lý, `kubeadm certs check-expiration` có thể hỗ trợ inventory một số certificate do kubeadm quản lý. Đây là lệnh chỉ kiểm tra nhưng cần truy cập node control-plane và phù hợp phiên bản. Không áp dụng lệnh này cho managed Kubernetes hoặc mọi cluster tự dựng. Không chạy lệnh renew như bước chẩn đoán; rotation phải theo runbook của nền tảng.

## 11. Revocation, OCSP và CRL

### 11.1. Khi nào cần thu hồi?

- Private key bị lộ/compromise.
- Certificate cấp sai danh tính hoặc sai phạm vi.
- Workload/user bị decommission hoặc quyền bị thu hồi.
- CA/issuer phát hiện issue trong quy trình cấp.
- Incident security yêu cầu vô hiệu hóa credential.

Certificate hết hạn tự nhiên không giống certificate bị thu hồi. Nếu nghi private key compromise, ưu tiên incident security và quy trình rotation/revocation, không chỉ cấp certificate mới rồi bỏ key cũ hoạt động.

### 11.2. OCSP và CRL

- **OCSP:** client hỏi trạng thái certificate theo serial/issuer; có thể dùng stapling.
- **CRL:** danh sách certificate bị thu hồi do CA công bố.
- Client policy quyết định xử lý khi responder không truy cập được: hard-fail, soft-fail hoặc hành vi riêng.
- OCSP stapling stale/missing có thể gây lỗi tùy client.
- CRL lớn hoặc stale có thể ảnh hưởng validation.

Không tắt revocation checking đại trà để khôi phục TLS khi chưa đánh giá rủi ro. Xác minh client behavior, responder availability, cache và security policy.

## 12. Đồng hồ trong Kubernetes và container

### 12.1. Node time và Pod time

Container thường chia sẻ kernel clock với host node; container không có đồng hồ kernel độc lập theo cách thông thường. Tuy nhiên, timezone, thư viện/runtime, time namespace (nếu dùng), image và cách format có thể khiến biểu hiện khác nhau. Một node lệch có thể ảnh hưởng tất cả Pod trên node đó.

### 12.2. Phạm vi kiểm tra

- Node host UTC và NTP source/offset.
- Pod/workload đọc thời gian từ kernel host và runtime.
- Control-plane nodes, worker nodes và external dependencies.
- Container image trust store và certificate bundle.
- Service mesh sidecar/proxy time, certificate rotation và token.
- Kubelet/API server/client certificate validity.

### 12.3. Phép kiểm tra an toàn

~~~bash
# Trên node Linux được cấp quyền.
date -u
timedatectl status
chronyc tracking
chronyc sources -v

# Trong container được phép exec, chỉ đọc UTC.
date -u
~~~

Nếu API server không truy cập được, không dựa vào kubectl exec để kiểm tra Pod time; dùng node agent/host access hoặc telemetry độc lập đã được phê duyệt. Không sửa clock riêng trong container bằng cách thay timezone để chữa clock skew của host.

## 13. Kiểm tra đồng bộ thời gian trên Linux

### 13.1. Lệnh chỉ đọc

~~~bash
# Thời gian UTC và trạng thái đồng bộ hệ thống.
date -u
timedatectl status

# Nếu dùng chrony.
chronyc tracking
chronyc sources -v
chronyc sourcestats -v

# Nếu hệ thống dùng ntpd.
ntpq -pn

# Trạng thái dịch vụ theo distro.
systemctl status chronyd --no-pager
systemctl status ntpd --no-pager

# RTC nếu quyền và nền tảng hỗ trợ.
hwclock --show
~~~

Không phải máy nào cũng cài chrony/ntpd hoặc có cả hai unit; command not found/inactive chỉ cho biết công cụ/daemon đó không dùng tại máy này. Xác định daemon thực tế theo cấu hình chuẩn của môi trường.

### 13.2. Đọc kết quả chrony

- System time/offset cho biết clock local lệch bao nhiêu so với nguồn ước lượng.
- Leap status giúp nhận biết synchronized/unsynchronized theo chrony.
- Reference ID và stratum chỉ ra nguồn được chọn.
- Last offset, RMS offset, frequency và residual frequency cho thấy chất lượng điều chỉnh theo thời gian.
- sources -v thể hiện source, mode, reachability, polling và trạng thái chọn nguồn.
- Dấu * thường biểu thị source được chọn; dấu + là nguồn kết hợp theo trạng thái chrony. Đọc theo phiên bản và tài liệu công cụ.

Một source có reachability nhưng offset/dispersion xấu không đủ tin cậy. Không kết luận đồng bộ chỉ vì service active.

### 13.3. NTP path

Nếu NTP source unreachable:

- Kiểm tra DNS source nếu hostname được dùng.
- Xác minh route/firewall/ACL UDP 123 theo network policy.
- So source từ nhiều node/segment.
- Kiểm tra source có được cấu hình đúng và có authorization.
- Kiểm tra daemon logs và last successful update.
- Xác định local clock đang holdover bao lâu và sai số ước lượng.

Không mở UDP/123 từ mọi mạng tới mọi nguồn. Dùng NTP hierarchy và allowlist được tổ chức quản lý.

## 14. Kiểm tra thời gian trên Windows

### 14.1. Lệnh truy vấn

~~~powershell
# Thời gian UTC hiện tại.
[DateTime]::UtcNow.ToString("o")

# Trạng thái Windows Time service.
Get-Service W32Time

# Nguồn và trạng thái đồng bộ.
w32tm /query /status
w32tm /query /source
w32tm /query /peers

# Đo chênh lệch tới time source được phép.
w32tm /stripchart /computer:<approved-time-server> /samples:5 /dataonly
~~~

stripchart tạo truy vấn đo tới server chỉ định; dùng nguồn đã được phép. Không chạy resync, thay peer hoặc sửa registry trong bước triage chỉ đọc.

### 14.2. Domain-joined systems

Windows domain có thể dùng domain hierarchy/time service; không thay bằng public NTP tùy tiện. Kerberos nhạy với timestamp skew theo policy/domain. Nếu domain controller hoặc upstream time source lỗi, cần AD/Identity SME; thay nguồn thời gian trên một máy lẻ có thể làm sai hierarchy.

## 15. Cookbook kiểm tra certificate trên endpoint

### 15.1. Xem certificate server đang trình bày

~~~bash
# Kết nối đúng hostname để gửi SNI và xem certificate chain.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -showcerts -verify_return_error

# Thử một request HTTPS và quan sát handshake/response.
curl -v --connect-timeout 5 --max-time 10 \
  https://api.example.com/healthz
~~~

Dùng hostname/endpoint được cấp quyền. Output s_client có thể dài; chỉ lưu phần cần thiết, không đưa token/cookie/header nhạy cảm vào ticket. Không dùng -k hoặc --insecure để biến lỗi certificate thành kết quả thành công.

### 15.2. Xem thuộc tính certificate public

Nếu có file certificate public đã được cấp phép:

~~~bash
openssl x509 -in server.crt -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

openssl x509 -in server.crt -noout -ext subjectAltName
openssl x509 -in server.crt -noout -ext extendedKeyUsage
openssl x509 -in server.crt -noout -ext keyUsage
~~~

Certificate public không phải private key. Tuy nhiên vẫn tránh chia sẻ hostname/serial nội bộ ra kênh công khai nếu policy không cho phép.

### 15.3. Kiểm tra chain offline

~~~bash
# server.crt là leaf, intermediates.pem là intermediate chain,
# ca-bundle.pem là trust bundle được phê duyệt.
openssl verify -show_chain \
  -CAfile ca-bundle.pem \
  -untrusted intermediates.pem server.crt
~~~

Kết quả chỉ áp dụng với file, bundle, thời gian và phiên bản OpenSSL tại môi trường test. Nó không chứng minh mọi client production dùng cùng trust store hoặc policy.

### 15.4. Kiểm tra mTLS

Khi mTLS lỗi, xác minh riêng:

- Server yêu cầu client certificate ở listener/route nào?
- Client có certificate đúng issuer, SAN/URI identity và clientAuth EKU?
- Server trust bundle có CA ký client certificate?
- Private key có được workload đọc và có khớp leaf public key?
- Proxy có reload secret/cert mới?
- Authorization policy có chấp nhận identity sau khi TLS xác thực?
- Clock giữa client, proxy, issuer và validator có đồng bộ?

Không copy private key, PKCS#12 password, bearer token hoặc secret ra terminal output/ticket. Không chạy lệnh export key để “xem thử” trong incident.

## 16. TLS termination qua nhiều hop

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS A"| E["CDN / Edge"]
    E -->|"TLS B"| L["Load Balancer"]
    L -->|"TLS C hoặc mTLS"| G["Ingress / Gateway"]
    G -->|"mTLS D"| P["Service proxy"]
    P -->|"TLS / mTLS E"| A["Application"]
~~~

Một hệ thống có thể terminate TLS ở edge rồi dùng TLS khác tới LB/backend. Certificate có thể khác theo từng hop, CA trust và clock cũng có thể khác. Khi điều tra, lập bảng:

| Hop | Client identity | Server certificate | Trust store/CA | Clock cần xem |
| --- | --- | --- | --- | --- |
| Client → CDN | Browser/app client | Edge certificate | OS/browser trust | Client + edge |
| CDN → LB | Edge proxy | LB certificate | CDN trust bundle | Edge + LB |
| LB → Ingress | LB identity nếu mTLS | Ingress certificate | LB trust store | LB + ingress |
| Gateway → service | Gateway workload | Service certificate | Mesh/workload CA | Gateway + service |
| Service → dependency | Service workload | DB/API certificate | Runtime trust bundle | App + dependency |

Nếu chỉ kiểm tra public endpoint, có thể bỏ sót certificate lỗi ở hop nội bộ. Correlate request ID và xác định hop cuối cùng có handshake thành công.

## 17. Phân biệt certificate incident với clock incident

### 17.1. Mẫu so sánh

| Dấu hiệu | Nghiêng về certificate/config | Nghiêng về clock/time |
| --- | --- | --- |
| Chỉ một hostname nhận sai SAN | Có | Ít khả năng |
| Nhiều cert khác nhau báo not yet valid trên một node | Có thể do issuance | Có thể clock node chạy sớm |
| Lỗi chỉ trên một runtime image | Trust store/CA bundle | Runtime clock hoặc timezone/library |
| Nhiều giao thức cùng báo token/ticket expired | Ít khả năng chỉ certificate | Clock skew hoặc issuer/validator time |
| Nhiều node cùng lệch so với independent reference | Không tự giải thích bằng cert | NTP source/common time issue |
| Certificate dates đúng nhưng handshake vẫn fail | Chain, EKU, SNI, policy | Client clock vẫn cần xác minh |
| Cert mới lỗi trên cohort cũ, cert cũ còn chạy | Trust rollout/CA chain | Clock hoặc trust bundle khác nhau |
| Lỗi xuất hiện sau VM resume | Có thể reload/secret issue | Clock jump/time sync là giả thuyết cần kiểm |

### 17.2. Phép thử tách giả thuyết

1. Lấy certificate thực tế trên wire theo đúng SNI.
2. Xem notBefore/notAfter, SAN, issuer và chain.
3. Đọc UTC từ nhiều nguồn độc lập.
4. Đọc time source/offset của client, proxy, node và issuer nếu có quyền.
5. Thử cùng endpoint từ vantage point khác đã đồng bộ.
6. So trust store và cert bundle giữa cohort thành công/thất bại.
7. Kiểm tra JWT/Kerberos/signed request nếu lỗi thời gian xuất hiện đồng thời.
8. Chỉ thay một yếu tố mỗi lần, ghi baseline và kết quả.

## 18. Incident Command cho sự cố chứng thư/thời gian

### 18.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Severity, phân vai, nhịp cập nhật, quyết định theo policy |
| **PKI/Certificate SME** | CA, chain, profile, issuance, rotation, revocation |
| **Time/NTP SME** | NTP/chrony/PTP, source hierarchy, offset, leap policy |
| **Platform/Kubernetes SME** | cert-manager, Secret distribution, ingress, mesh, node time |
| **Network/LB SME** | DNS, listener, TLS termination, UDP/123 path, routing |
| **Application/Identity SME** | Runtime trust, JWT/OIDC, Kerberos, signed request, auth |
| **Data/Storage SME** | DB timestamps, replication, lease, transaction correctness |
| **Security approver** | Private-key compromise, revocation, identity and emergency exception |
| **Communications lead** | Cập nhật điều đã xác minh và tác động |
| **Scribe** | Timeline, serial/fingerprint an toàn, source, offset, decision log |
| **Provider liaison** | CA/NTP/cloud provider status và support ticket |

### 18.2. Kích hoạt incident

Dựa vào user impact và rủi ro:

- Nhiều dịch vụ không thể TLS/mTLS.
- API public, login, payment hoặc service-to-service mất xác thực.
- Clock skew ảnh hưởng token, Kerberos, signed requests hoặc database.
- Certificate/CA có nguy cơ compromise.
- Không thể renew/rotate và nhiều certificate sắp hết hạn.
- Nguồn thời gian dùng chung bị lỗi, nhiều node lệch.
- Monitoring/log timestamps không đáng tin trong incident khác.

### 18.3. Tách workstream

- PKI team xác minh chain/issuer/rotation.
- Time SME đo offset/source và ảnh hưởng theo node.
- App/Identity team kiểm tra token, trust store và authorization.
- Network/Platform xác định TLS termination hop và distribution.
- Data team đánh giá transaction, ordering, replication và audit timeline.

IC giữ một timeline thống nhất nhưng không yêu cầu mọi đội cùng thay certificate và clock cùng lúc.

## 19. Phân cấp tác động và ma trận severity

| Tình trạng | Tác động/rủi ro | Hướng xử lý |
| --- | --- | --- |
| Certificate staging hết hạn | Không có user production | Ticket/renew theo policy |
| Một internal service mTLS lỗi, có fallback an toàn | Một workload/cohort bị ảnh hưởng | Functional escalation và đo blast radius |
| Public API cert hết hạn, client không kết nối được | User-facing outage rộng | Incident Command theo policy |
| Một node lệch giờ, token lỗi theo node | Partial auth failure | Platform/Time/Identity phối hợp |
| NTP source dùng chung mất, offset đang tăng | Chưa có outage nhưng risk lan rộng | Đánh giá holdover, critical services và nguồn dự phòng |
| CA private key nghi bị compromise | Rủi ro danh tính diện rộng | Security incident, authority và PKI response |
| Clock lệch gây database/consensus instability | Rủi ro dữ liệu/availability | Data SME, IC và authority |
| Root rotation khiến client cũ mất trust | Nhiều client/runtime không kết nối | Incident theo cohort và blast radius |
| Certificate renewal API lỗi nhưng cert còn hạn dài | Recovery/operability risk | Theo dõi expiry, chuẩn bị manual path được duyệt |

Không gán Sev1 chỉ theo số lượng certificate hoặc số giây lệch. Dùng ma trận severity của tổ chức, user journey, security impact, data integrity và thời gian tới hạn.

## 20. Quy trình triage có cấu trúc

### 20.1. Giai đoạn A — impact và scope

Ghi:

- Incident ID, severity, timestamp/timezone và người ACK.
- Service, hostname, port, TLS termination hop và client cohort.
- Public/internal, region/AZ, node, runtime, IPv4/IPv6.
- User journey, success rate, handshake error, auth failure và latency.
- Certificate serial/fingerprint/issuer/notBefore/notAfter cần thiết; không ghi private key.
- UTC time, NTP source, offset, last sync và clock uncertainty.
- Thay đổi CA, cert, trust bundle, NTP source, OS image, VM lifecycle hoặc policy gần thời điểm lỗi.

### 20.2. Giai đoạn B — tạo giả thuyết phân biệt được

| Giả thuyết | Bằng chứng ủng hộ | Phép thử tiếp | Owner |
| --- | --- | --- | --- |
| Leaf certificate hết hạn | notAfter đã qua theo nhiều clock tin cậy | Lấy cert trên wire theo SNI | PKI |
| Clock client chạy sớm | Nhiều cert mới báo not yet valid trên client cohort | So UTC và NTP offset | Time |
| Thiếu intermediate | Một số runtime trust chain fail | Xem chain server gửi và verify offline | PKI |
| SAN/SNI sai | Chỉ một hostname/listener fail | So requested host, SNI và SAN | Network/PKI |
| Trust bundle stale | Cohort image cũ fail sau CA rotation | So trust bundle version | Platform |
| NTP source không reachable | Chrony unsynchronized, offset drift | Kiểm tra route/source/UDP 123 | Time/Network |
| JWT expired/not yet valid | TLS thành công nhưng auth fail | So iat/nbf/exp và issuer/validator UTC | Identity |
| Cert manager không reload | Secret mới nhưng endpoint trình cert cũ | So secret version và wire cert | Platform |
| OCSP responder lỗi | Client policy fail khi status unavailable | Kiểm tra stapling/OCSP behavior | PKI/Network |

### 20.3. Giai đoạn C — chọn phép thử ít rủi ro

Ưu tiên:

- Đọc certificate public trên wire.
- So clock từ nhiều nguồn.
- Kiểm tra trạng thái daemon và source.
- Đối chiếu trust bundle version.
- Xem logs/metrics/handshake errors.
- Synthetic GET hoặc mTLS probe đã được duyệt.
- Thử trên canary/non-production trước khi đổi trust/clock.

Mỗi thay đổi cần owner, approver, operator, blast radius, baseline, stop condition và rollback.

## 21. Mitigation khi certificate lỗi

### 21.1. Certificate hết hạn hoặc sắp hết hạn

- Xác minh cert đúng endpoint/SNI và chain.
- Kiểm tra clock trước khi kết luận cert hết hạn.
- Dùng quy trình issuance/renewal đã được phê duyệt.
- Xác minh SAN, EKU, issuer, chain, validity và key pair.
- Triển khai canary, kiểm tra wire certificate và handshake.
- Đảm bảo process/proxy reload certificate.
- Theo dõi client cohorts và mTLS hai chiều.

### 21.2. Chain/trust bundle lỗi

- Xác định leaf, intermediate, root và trust store của từng client class.
- Bổ sung intermediate đúng thứ tự theo profile server.
- Phân phối trust anchor mới trước khi chuyển leaf sang CA mới.
- Kiểm tra Java/JVM, OS, browser, container image và embedded runtime khác nhau.
- Giữ overlap trong giai đoạn migration theo chính sách.
- Không thêm một CA tùy tiện vào trust store toàn hệ thống để chữa một endpoint.

### 21.3. SNI/SAN/listener sai

- Xác minh hostname client gửi và certificate server trình bày.
- Sửa mapping virtual host/listener theo change control.
- Kiểm tra cả IPv4/IPv6, CDN/LB/Ingress và direct backend nếu có.
- Giữ route/cert cũ hoạt động trong thời gian chuyển đổi nếu thiết kế yêu cầu.
- Không dùng --insecure hoặc tắt verification làm biện pháp phục hồi cho khách hàng.

### 21.4. Private key compromise

Đây là security incident:

- Kích hoạt Security/PKI authority.
- Bảo vệ evidence và xác định phạm vi key/serial/identity bị ảnh hưởng.
- Thu hồi certificate theo quy trình và đánh giá client revocation behavior.
- Tạo key mới trong hệ thống bảo vệ phù hợp.
- Rotate certificate/secret theo thứ tự có kế hoạch.
- Kiểm tra log truy cập và dấu hiệu sử dụng key trái phép.
- Không gửi key vào chat/ticket hoặc đưa key vào script chẩn đoán.

Không coi việc cấp leaf mới là đã xử lý xong nếu private key cũ vẫn có thể được dùng hoặc trust policy chưa được cập nhật.

## 22. Mitigation khi clock/NTP lỗi

### 22.1. Trước khi điều chỉnh

- Xác minh UTC bằng nhiều nguồn đáng tin và time hierarchy được phê duyệt.
- Đo offset, dispersion, source, last sync và xu hướng drift.
- Xác định phạm vi node/VM/container/region.
- Kiểm tra workload nhạy với bước nhảy giờ: database, consensus, scheduler, queue, token, Kerberos.
- Xác định daemon và cơ chế step/slew hiện tại.
- Đánh giá liệu nguồn NTP có bị sai hoặc bị compromise không.

### 22.2. Khôi phục nguồn thời gian

- Sửa DNS/route/firewall tới NTP source theo policy.
- Khôi phục NTP service hoặc nguồn upstream đã được xác minh.
- Dùng nguồn dự phòng đã được thiết kế, có đa dạng và trust phù hợp.
- Xác minh chrony/ntpd/Windows Time chọn đúng source và offset hội tụ.
- Theo dõi các node theo cohort, không chỉ một máy đại diện.
- Kiểm tra application errors sau khi clock ổn định.

### 22.3. Không chỉnh giờ thủ công thiếu kiểm soát

Không dùng date -s, timedatectl set-time, chronyc makestep, ntpdate hoặc thay đổi Windows Time configuration như phép thử tùy tiện trên production. Step clock có thể làm timestamp lùi/tiến, ảnh hưởng lease, token, log, database và consensus. Nếu buộc phải step, cần Time SME, Data/Platform owner, approval, thứ tự theo nhóm, monitoring và rollback/recovery plan.

### 22.4. Xử lý leap smear

Nếu provider dùng leap smear, đồng bộ các thành phần liên quan theo cùng chính sách. Không trộn nguồn smeared và unsmeared trong cụm yêu cầu clock consistency chặt mà không có thiết kế. Ghi nguồn thời gian và thời gian áp dụng chính sách; không sửa thủ công để “đưa đồng hồ về UTC” trong lúc smear đang diễn ra.

## 23. Case study A: Certificate hết hạn trên ingress

**Bối cảnh giả định:** Public API dùng certificate trên Ingress/LB. Certificate manager đã tạo certificate mới nhưng proxy vẫn trình certificate cũ đã hết hạn. Nhiều client báo TLS handshake failure; backend Pod vẫn healthy.

### 23.1. Timeline minh họa

| Thời điểm ICT | Quan sát | Diễn giải |
| --- | --- | --- |
| **08:00** | Certificate manager báo renewal complete | Control resource đã cập nhật, chưa chứng minh proxy reload |
| **08:05** | External synthetic báo certificate expired | Data-facing TLS endpoint vẫn trình cert cũ |
| **08:08** | Backend health và Pod metrics bình thường | Lỗi xảy ra trước application |
| **08:12** | openssl s_client cho thấy serial/notAfter của cert cũ | Bằng chứng wire-level |
| **08:16** | Secret version mới tồn tại; ingress controller log reload error | Phân biệt issuance với serving |
| **08:20** | IC phân PKI/Platform/Network | Xác minh key pair, chain và reload behavior |
| **08:28** | Canary listener nạp cert mới và handshake thành công | Chưa rollout toàn bộ |
| **08:35** | Certificate được triển khai theo batch, SLI TLS cải thiện | Mitigated |
| **09:00** | Synthetic nhiều region/client class, mTLS và transaction đạt | Recovered theo policy |

Các mốc và dịch vụ là hư cấu để đào tạo.

### 23.2. Bài học

- Renewal complete ở control plane không đồng nghĩa data plane đã trình certificate mới.
- Kiểm tra certificate trên wire theo SNI là bằng chứng quan trọng.
- Backend Pod healthy không giúp client vượt TLS handshake.
- Cần xác minh key pair, chain, reload và từng ingress/edge cohort.
- Không restart toàn bộ ingress trước khi hiểu reload error và capacity.

## 24. Case study B: Clock skew làm nhiều chứng thư mới bị từ chối

**Bối cảnh giả định:** Một nhóm VM vừa resume sau maintenance. Clock của một số VM chạy nhanh hơn nguồn tham chiếu. CA cấp leaf certificate với notBefore ở thời điểm hiện tại; client trên nhóm VM báo certificate not yet valid. Một số JWT cũng bị validator từ chối.

### 24.1. Timeline

| Thời điểm ICT | Quan sát | Diễn giải |
| --- | --- | --- |
| **14:00** | VM resume sau maintenance | Có sự kiện lifecycle cần đối chiếu |
| **14:04** | Nhiều request TLS lỗi not yet valid trên cùng cohort | Giả thuyết clock hoặc issuance |
| **14:07** | Certificate leaf mới có SAN/chain hợp lệ | Chưa loại trừ validity-time issue |
| **14:10** | UTC trên VM lệch so với independent time source | Bằng chứng clock skew |
| **14:13** | Chrony unsynchronized, NTP source unreachable | Xác định đường nguồn thời gian |
| **14:18** | Network/Time SME khôi phục NTP path theo policy | Theo dõi offset |
| **14:25** | Offset hội tụ trong ngưỡng của service; TLS và token tests tốt | Mitigated/recovered theo tiêu chí |
| **14:40** | Node cohort còn lại được kiểm tra, không còn lệch bất thường | Xác minh phạm vi |

### 24.2. Bài học

- Certificate có thể được cấp đúng nhưng client clock khiến nó chưa có hiệu lực.
- Cùng một clock skew có thể ảnh hưởng JWT/OIDC và các hệ thống khác.
- Không thay certificate hàng loạt trước khi kiểm tra thời gian.
- Chỉ báo chrony service active không đủ; cần source, offset và synchronization status.

## 25. Case study C: mTLS lỗi sau CA rotation

**Bối cảnh giả định:** Mesh chuyển sang intermediate CA mới. Control plane báo cấu hình mới đã phát; một phần sidecar đã nhận trust bundle mới, phần còn lại dùng image/trust bundle cũ. Client workload thuộc cohort cũ không trust certificate server mới.

### 25.1. Dấu hiệu

- Public HTTPS vẫn tốt, nhưng service-to-service mTLS lỗi.
- Lỗi tập trung ở một namespace hoặc image version.
- Proxy có xDS ACK nhưng handshake upstream báo unknown CA.
- Leaf certificate mới có issuer đúng theo kế hoạch.
- Trust bundle trên cohort lỗi chưa có intermediate/root cần thiết.

### 25.2. Giảm thiểu

1. Dừng rollout CA/leaf tiếp theo để tránh tăng cohort lỗi.
2. PKI xác minh chain và trust transition.
3. Platform/mesh xác định trust bundle version theo proxy.
4. Phân phối trust bundle có overlap qua canary.
5. Xác minh hai chiều mTLS và identity authorization.
6. Chỉ chuyển leaf hoàn toàn sau khi cohort cần thiết trust CA mới.
7. Thu hồi CA/cert cũ theo kế hoạch sau khi xác minh migration.

Không tắt mTLS hoặc chuyển sang plaintext như cách giảm thiểu chung. Nếu có ngoại lệ khẩn cấp, cần Security authority, phạm vi hẹp và thời hạn kết thúc rõ.

## 26. Truyền thông trong sự cố chứng thư/thời gian

### 26.1. Mẫu cập nhật stakeholder

> **[INC-EXAMPLE-720 | Public API | 08:25 ICT]** Một số client không hoàn tất được TLS handshake khi truy cập API. Chúng tôi đã xác minh endpoint đang trình certificate có thời hạn không còn hợp lệ theo clock của client; backend application hiện vẫn hoạt động trong các phép đo nội bộ. Đội PKI và Platform đang kiểm tra việc nạp certificate mới ở ingress và xác minh thời gian trên các node liên quan. Chưa kết luận phạm vi client bị ảnh hưởng đầy đủ. Cập nhật tiếp theo sẽ được gửi theo mốc của Incident Commander.

### 26.2. Mẫu cập nhật khi nghi clock skew

> **[INC-EXAMPLE-721 | Service mesh | 14:15 ICT]** Một nhóm workload gặp lỗi xác thực TLS/token sau khi VM resume. Các phép đo hiện tại cho thấy clock trên một số node lệch so với nguồn thời gian tham chiếu và NTP client chưa đồng bộ. Đội Time/Platform đang khôi phục nguồn thời gian theo quy trình và theo dõi offset; PKI/Identity kiểm tra certificate và token bị ảnh hưởng. Chúng tôi sẽ xác nhận lại mTLS và giao dịch end-to-end trước khi công bố phục hồi.

### 26.3. Mức chắc chắn

- **Đã quan sát:** serial, issuer, SAN, notAfter và certificate được trình bày.
- **Có bằng chứng mạnh:** clock của cohort lệch so với nguồn độc lập và lỗi chỉ xuất hiện ở cohort đó.
- **Đang kiểm tra:** cert manager đã renew nhưng proxy có reload hay chưa.
- **Chưa xác minh:** revocation behavior của mọi client hoặc tất cả endpoint.
- **Đã phục hồi trong phạm vi:** handshake và synthetic từ các vantage points được chỉ định thành công.

Không gửi private key, token, full secret, password hoặc dữ liệu khách hàng trong status update.

## 27. Runbook mẫu cho certificate và time incident

~~~markdown
# Certificate / time synchronization incident — <service/environment>

## 1. Impact
- Incident ID, severity, start time/timezone:
- Service, hostname, port, TLS termination hop:
- Client cohort, region/AZ, runtime, node:
- User journey, TLS/auth error rate, SLI:
- IC, PKI owner, Time SME, Platform/App/Data:

## 2. Certificate evidence
- Leaf serial/fingerprint, subject, issuer:
- SAN, EKU, Key Usage:
- notBefore / notAfter (UTC):
- Chain sent by endpoint, intermediate/root:
- SNI/requested hostname:
- Trust bundle/runtime version:
- OCSP/CRL status/policy:
- Cert manager status, Secret version, reload evidence:
- Private key compromise suspected? (yes/no/unknown)

## 3. Time evidence
- UTC wall clock by host/node/runtime:
- Time source and hierarchy:
- NTP/chrony/Windows Time status:
- Offset, delay, jitter, dispersion, last sync:
- UDP/123 path and DNS source:
- PTP/grandmaster/leap smear if applicable:
- Monotonic-time-sensitive workload:

## 4. Hypotheses
| H | Hypothesis | Evidence | Next test | Owner | Result |
| - | - | - | - | - | - |
| H1 | ... | ... | ... | ... | ... |

## 5. Mitigation
- Chosen action and reason:
- Approver, one operator, change ID:
- Blast radius/canary/stop condition:
- Trust overlap, rotation/revocation plan:
- Clock step/slew impact review:
- Rollback/fallback and security guardrails:

## 6. Recovery
- Certificate actually served on wire:
- TLS and mTLS handshake across cohorts:
- Token/Kerberos/signed request checks:
- Time offset/source on all relevant nodes:
- Business transaction, data and queue:
- Monitoring/expiry alerts and owners:
- Mitigated/recovered/fully restored:
- Handover ACK and remaining actions:

## 7. Postmortem
- Timeline and evidence sources:
- PKI/time lifecycle gap:
- Inventory, renewal, NTP redundancy and alerting:
- Action owner, due date, drill and retest:
~~~

## 28. Pseudo-policy cho cảnh báo và guardrail

~~~yaml
# PSEUDO-POLICY — minh họa học tập, không triển khai trực tiếp.
service_id: public-api-production
module: DEVOPS_INCIDENT_MANAGEMENT

certificate_monitoring:
  inventory_all_public_and_internal_endpoints: true
  track_leaf_intermediate_and_root_expiry: true
  probe_certificate_as_served_by_sni: true
  verify_san_eku_chain_and_trust: true
  monitor_renewal_and_reload_separately: true
  monitor_ocsp_crl_when_required: true
  never_export_private_keys_to_logs: true

time_monitoring:
  approved_time_source_hierarchy: true
  track_offset_delay_jitter_dispersion: true
  track_last_successful_sync_and_source: true
  monitor_all_nodes_and_vm_cohorts: true
  record_utc_and_monotonic_duration_separately: true
  document_leap_smear_policy: true

incident_command:
  activate_by_user_impact_security_or_recovery_risk: true
  assign_pki_and_time_specialists: true
  require_security_authority_for_key_compromise: true
  maintain_primary_backup_and_independent_paging: true

safety:
  read_only_evidence_first: true
  no_private_key_or_secret_in_ticket: true
  no_insecure_tls_bypass_as_general_mitigation: true
  no_uncontrolled_clock_step: true
  require_approval_operator_canary_and_rollback: true
  preserve_trust_overlap_during_ca_rotation: true

recovery:
  verify_certificate_on_wire: true
  verify_tls_and_mtls_both_directions: true
  verify_time_offset_against_approved_sources: true
  verify_tokens_identity_and_business_transactions: true
  verify_all_cohorts_and_expiry_alerts: true
~~~

## 29. Ma trận diễn tập certificate và time synchronization

Thực hiện trong tabletop, staging, sandbox hoặc production change window có phê duyệt rõ. Không cố ý làm hết hạn cert public, tắt NTP toàn cụm hoặc thay root trust trên production để thử phản ứng. Mọi bài cần có blast radius, stop condition, rollback và người quan sát.

| ID | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| **CT01** | Leaf certificate hết hạn trên một ingress | Xác định cert thực tế trên wire, SNI và owner |
| **CT02** | Certificate mới có notBefore trong tương lai | Phân biệt clock client với thời điểm issuance |
| **CT03** | SAN thiếu hostname mới | Xác định requested host và cert mismatch |
| **CT04** | SNI gửi sai nên nhận default certificate | Tách listener/SNI mapping khỏi CA trust |
| **CT05** | Server không gửi intermediate | Xem chain thực tế và verify bằng trust bundle |
| **CT06** | Client trust store thiếu root mới | Phân đoạn theo OS/runtime/image |
| **CT07** | Intermediate CA hết hạn | Xác định chain path và kế hoạch CA transition |
| **CT08** | Root CA rotation không overlap | Phát hiện client cohort chưa trust root mới |
| **CT09** | mTLS client cert thiếu clientAuth EKU | Xác minh purpose và identity profile |
| **CT10** | Server trust bundle chưa nhận CA ký client cert | Kiểm tra hai chiều trust và propagation |
| **CT11** | Secret được renew nhưng proxy vẫn trình cert cũ | Phân biệt issuance, distribution và reload |
| **CT12** | cert-manager không renew do issuer lỗi | Kiểm tra Certificate/CertificateRequest/Issuer conditions |
| **CT13** | Kubeadm control-plane certificate gần hết hạn | Dùng đúng inventory tool/phiên bản và owner |
| **CT14** | OCSP responder unreachable | Đánh giá client revocation policy, không tắt kiểm tra đại trà |
| **CT15** | OCSP stapling stale | Kiểm tra response freshness và edge/proxy config |
| **CT16** | CRL không cập nhật sau revoke | Đối chiếu issuer, serial, publication và client cache |
| **CT17** | Private key nghi bị lộ | Kích hoạt Security/PKI, bảo vệ evidence và rotation |
| **CT18** | NTP UDP/123 bị firewall chặn | Tìm source/path và khôi phục allowlist đúng |
| **CT19** | Chrony service active nhưng unsynchronized | Kiểm tra source, offset, leap status và reachability |
| **CT20** | NTP source dùng chung trả thời gian sai | So nhiều nguồn độc lập, kiểm tra hierarchy/trust |
| **CT21** | Một node lệch sau VM resume | So host/node cohort, RTC và NTP convergence |
| **CT22** | Clock client chạy sớm, TLS not-yet-valid | Đối chiếu UTC và cert validity window |
| **CT23** | Clock client chạy chậm, cert expired chưa bị nhận ra | Phát hiện sai lệch và đánh giá security exposure |
| **CT24** | JWT iat/nbf/exp bị từ chối | So clock issuer/validator và token claims |
| **CT25** | Kerberos authentication fail do time skew | Gọi AD/Identity SME, kiểm tra domain time hierarchy |
| **CT26** | Cloud signed request bị clock skew | Xác minh request timestamp và host time |
| **CT27** | Database/consensus lease bất ổn khi clock step | Bảo vệ quorum/writer và dùng time SME |
| **CT28** | Leap smear không đồng nhất giữa provider | Xác minh policy nguồn và cohort |
| **CT29** | Monitoring log timestamps không thể correlate | Dùng UTC, clock offset và source độc lập |
| **CT30** | Certificate renewal API lỗi nhưng cert còn hạn | Tính expiry risk và chuẩn bị approved fallback |
| **CT31** | Một AZ có trust bundle khác | So image/version/rollout và mTLS errors |
| **CT32** | TLS public tốt nhưng backend mTLS lỗi | Xác định TLS termination hop và internal CA |
| **CT33** | Certificate manager báo success, listener không cập nhật | Kiểm tra propagation và certificate on wire |
| **CT34** | NTP source DNS không resolve | Tách DNS resolver path với NTP daemon |
| **CT35** | NTP source có reachability nhưng jitter/dispersion cao | Đánh giá chất lượng, source diversity và policy |
| **CT36** | Windows domain member dùng sai time source | Dùng w32tm query, giữ domain hierarchy |
| **CT37** | PTP grandmaster mất, node chuyển holdover | Đo clock quality và ứng dụng phụ thuộc precision |
| **CT38** | Nhiều cert cùng hết hạn do inventory thiếu | Tìm owner, cấp mới theo batch và alert coverage |
| **CT39** | Clock đã đồng bộ nhưng trust store vẫn stale | Tách hai giả thuyết, xác minh runtime bundle |
| **CT40** | Một Sev1 khác xảy ra trong lúc PKI incident kéo dài | Backup nhận alert, IC phân nguồn lực và handover |
| **CT41** | Rotation làm một phần client nhận cert mới, phần còn lại cert cũ | Đo cohort, overlap và reload |
| **CT42** | Certificate chain đúng nhưng algorithm bị policy từ chối | Kiểm tra crypto policy và client compatibility |
| **CT43** | App dùng wall clock để tính timeout, clock bị step | Phân biệt realtime và monotonic duration |
| **CT44** | OCSP/CRL hard-fail gây outage khi responder lỗi | Đánh giá policy với Security, không bypass tùy tiện |
| **CT45** | Postmortem và retest sau incident cert/time | Action có owner, due date và evidence kiểm tra lại |

### 29.1. Bằng chứng cần lưu

- Scenario ID, service, môi trường, phạm vi và phê duyệt.
- Certificate public metadata: issuer, serial/fingerprint, SAN, EKU, validity.
- Chain thực tế theo SNI và trust bundle/runtime version.
- UTC time, NTP source, offset, jitter/dispersion và last sync.
- TLS/mTLS/token/auth results theo cohort.
- Business transaction, DB/queue và user SLI.
- Incident roles, operator, approver, change ID, guardrail và rollback.
- PASS/FAIL/BLOCKED, việc tồn, owner và ngày retest.

### 29.2. Nguyên tắc an toàn khi diễn tập

Không đưa private key, CSR có thông tin nhạy cảm, token, password hoặc secret vào tài liệu drill. Không revoke CA/certificate production, thay root trust hoặc step clock trên diện rộng khi chưa có change approval. Nếu phát hiện incident thật trong drill, dừng drill và chuyển sang quy trình incident thực.

## 30. Chỉ số đánh giá khả năng vận hành

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| **Certificate inventory coverage** | Tỷ lệ endpoint/workload có owner và expiry | Không chứng minh cert đang được serve đúng |
| **Days to expiry / renewal lead time** | Cảnh báo trước hạn và đo thời gian xử lý | Cần đo theo leaf/intermediate/root |
| **Certificate served vs desired version** | Phát hiện reload/propagation lag | Cần probe theo SNI và từng edge |
| **TLS/mTLS handshake success** | Đo xác thực kết nối | Không chứng minh authorization/business success |
| **Chain validation failure by runtime** | Tìm cohort trust bundle lỗi | Sampling có thể thiếu client |
| **NTP synchronized coverage** | Tỷ lệ node đồng bộ với nguồn được duyệt | Service active không đồng nghĩa synchronized |
| **Clock offset / dispersion** | Đo chất lượng thời gian | Cần threshold riêng theo workload |
| **Time source diversity and availability** | Đánh giá khả năng holdover/failover | Nhiều source cùng upstream vẫn có common failure |
| **Token/Kerberos auth error rate** | Phát hiện tác động clock/identity | Có thể do policy/credential khác |
| **Time to detect expiry/clock drift** | Đo độ sớm cảnh báo | Alert phải tới người ACK |
| **Time to mitigation** | Khi tác động người dùng giảm | Khác verified recovery |
| **Time to verified recovery** | Khi TLS, auth, time và business flow đạt | Cần kiểm tra nhiều cohort/hop |
| **Rotation success and rollback rate** | Đo chất lượng lifecycle | Cần xét scope và client diversity |
| **Private-key incident response time** | Đo escalation/rotation khi compromise | Không khuyến khích đo bằng drill production |
| **Drill retest closure** | Hành động sau sự cố được xác minh | Ticket closed không phải bằng chứng retest |

### 30.1. Không gộp các trạng thái phục hồi

- **Mitigated:** handshake/auth hoặc user impact giảm theo tiêu chí; có thể còn cert/time cohort chưa xử lý.
- **Recovered:** certificate hợp lệ trên wire, clock trong ngưỡng của service, TLS/mTLS/token và business transaction đạt tiêu chí.
- **Fully restored:** inventory/renewal/alerting, trust rollout, NTP hierarchy và redundancy đã trở lại trạng thái thiết kế; các thay đổi cleanup có owner riêng.

## 31. Postmortem không đổ lỗi

### 31.1. Câu hỏi sau sự cố

1. Certificate nào thực sự được trình bày trên wire và ở hop nào?
2. Clock của client, proxy, node, issuer và validator lệch bao nhiêu theo nguồn độc lập?
3. Lỗi do issuance, trust distribution, reload, SNI, validity hay revocation?
4. Vì sao expiry/renewal/clock drift không được phát hiện trước?
5. Inventory có đủ public/internal endpoint, intermediate, root, client cert và secret owner?
6. Có runtime/image nào giữ trust store cũ?
7. NTP hierarchy có đủ source diversity và monitoring offset?
8. VM resume, host migration, reboot hoặc leap smear có góp phần?
9. Ứng dụng dùng wall clock thay cho monotonic clock ở đâu?
10. Token, Kerberos, signed requests, database và log timeline có bị ảnh hưởng?
11. Responder có quyền/approver và break-glass đúng lúc không?
12. Có hành động nào vô tình tắt TLS/revocation hoặc step clock diện rộng?
13. Giao dịch timeout/auth fail có cần retry/reconciliation?
14. Action item nào có owner, deadline và drill retest?

### 31.2. Action items mẫu

| Phát hiện | Cải tiến | Bằng chứng đạt |
| --- | --- | --- |
| Chỉ theo dõi ngày hết hạn trong cert manager | Probe certificate trên wire theo SNI/edge | CT01/33 |
| Secret đổi nhưng proxy không reload | Alert desired vs served fingerprint | CT11 |
| Trust bundle không overlap khi CA rotate | CA migration runbook và cohort test | CT08/31/41 |
| NTP chỉ có một source | Time hierarchy có nguồn dự phòng/độc lập | CT20/35 |
| Node resume bị lệch clock | Kiểm tra sync sau boot/resume và trước workload critical | CT21 |
| App timeout dùng wall clock | Dùng monotonic clock cho duration | CT43 |
| Token failures không được liên hệ với time | Dashboard issuer/validator offset và claims | CT24 |
| Private key không có quy trình ứng phó | Security/PKI key-compromise playbook | CT17 |
| Nhiều cert hết hạn cùng đợt | Inventory, owner, expiry alert và renewal lead time | CT38 |

Postmortem tập trung vào thiết kế lifecycle, inventory, nguồn thời gian, rollout, quan sát và quyền ra quyết định. Không quy lỗi cho người trực vì họ chưa thể phân biệt certificate issue với clock skew khi chưa có bằng chứng.

## 32. Bài thực hành tổng hợp

### 32.1. Tình huống

Một nền tảng API production dùng ingress TLS, service mesh mTLS và JWT/OIDC. Lúc **10:15 ICT**, khách hàng báo lỗi đăng nhập và một phần API trả TLS handshake failure. Dữ liệu giả định:

- External probe từ Region A báo leaf certificate expired.
- External probe từ Region B nhận certificate có serial khác và còn hạn.
- Ingress certificate resource cho thấy renewal đã complete.
- Một nhóm ingress proxy vẫn trình certificate cũ.
- Chrony trên hai worker nodes báo unsynchronized; clock của chúng chạy chậm hơn nguồn độc lập.
- Một số request TLS tới public endpoint fail theo Region A; một số service-to-service JWT báo expired.
- Database commit metrics bình thường, nhưng queue retry tăng.
- CA rotation gần đây đã thêm intermediate mới; một image cũ có thể thiếu intermediate.
- Control plane Kubernetes truy cập được; một số proxy chưa nhận/reload cấu hình mới.

Đây là tình huống hư cấu dùng cho đào tạo.

### 32.2. Câu hỏi

1. Có thể kết luận một nguyên nhân duy nhất là certificate expired không?
2. Vì sao hai region nhận serial khác nhau?
3. Renewal complete trong Kubernetes resource có chứng minh ingress đã trình cert mới?
4. Clock chạy chậm có thể làm certificate nào bị đánh giá ra sao?
5. Clock skew ảnh hưởng JWT exp theo hướng nào tùy issuer/validator?
6. Cần kiểm tra intermediate mới ở runtime/image nào?
7. Có nên restart tất cả ingress proxy cùng lúc không?
8. Cần phân workstream cho PKI, Time, Platform, Identity, App và Data như thế nào?
9. Queue retry tăng có cần Data SME kiểm tra idempotency không?
10. Mitigation nào có blast radius thấp nhất?
11. Điều kiện nào xác nhận TLS và mTLS phục hồi?
12. Vì sao chưa thể đóng incident khi public TLS đã tốt?
13. Viết một status update không suy đoán nguyên nhân duy nhất.
14. Nêu bốn bài drill cần bổ sung sau sự cố.

### 32.3. Gợi ý lời giải

**1.** Không. Có ít nhất ba giả thuyết: proxy chưa reload cert, clock skew trên worker và trust bundle thiếu intermediate. Cần chứng minh phạm vi từng lỗi.

**2.** Có thể do edge/ingress cohort chưa đồng bộ certificate, load balancing theo region hoặc propagation lag. So SNI, endpoint, proxy instance, serial/fingerprint và timestamp.

**3.** Không. Resource renewal chỉ chứng minh control-plane object được cập nhật theo trạng thái báo cáo; phải xem certificate trên wire tại từng proxy/edge.

**4.** Clock chậm làm certificate đã hết hạn có thể bị đánh giá còn hiệu lực lâu hơn theo clock sai. Clock nhanh có thể khiến cert mới chưa đến notBefore. So clock với nguồn độc lập.

**5.** Nếu validator clock chạy nhanh, token có thể bị coi expired sớm; nếu clock chạy chậm, token hết hạn có thể bị chấp nhận lâu hơn hoặc token mới bị coi not yet valid tùy claim và implementation. So clock issuer/validator và claims.

**6.** So trust bundle/runtime của image cũ, JVM/OS container, sidecar và gateway; xác minh chain server gửi và CA được tin.

**7.** Không. Kiểm tra capacity, active config, cert reload behavior và canary trước; restart diện rộng có thể tạo outage mới.

**8.** PKI kiểm tra chain/issuance; Time kiểm tra source/offset; Platform kiểm tra Secret/proxy reload; Identity kiểm tra JWT issuer/validator; App kiểm tra journey/retry; Data kiểm tra queue/commit/idempotency; IC điều phối.

**9.** Có. Timeout/auth failure có thể kích hoạt retry; xác minh transaction đã commit chưa, key idempotency và backlog trước khi replay.

**10.** Xử lý theo cohort: xác minh cert/clock/trust trước, canary reload hoặc khôi phục source thời gian theo approval; không đổi CA, clock và proxy cùng lúc nếu không cần thiết.

**11.** Handshake public theo SNI/region, mTLS hai chiều, chain/EKU/trust, proxy active fingerprint và token/auth test đều đạt.

**12.** Còn JWT, internal mTLS, queue/backlog, clock các node và certificate ở những hop nội bộ cần xác minh.

**13.** Ví dụ: “Một phần client đang gặp TLS/authentication failures. Chúng tôi đã xác minh certificate được trình bày khác nhau giữa hai region; một nhóm ingress chưa dùng certificate mới. Đồng thời một số worker chưa đồng bộ thời gian và đang được Time/Platform kiểm tra. Đội PKI và Identity xác minh trust chain/token; Data theo dõi queue retry và transaction. Chưa kết luận một nguyên nhân duy nhất.”

**14.** Chọn CT08, CT11, CT21, CT24, CT31, CT33, CT35, CT41 hoặc tương đương, có evidence và retest.

### 32.4. Tiêu chí đạt

Người học đạt khi:

- Phân biệt certificate issuance, distribution, reload và certificate thực tế trên wire.
- Đo clock offset từ nguồn độc lập và hiểu hướng ảnh hưởng notBefore/notAfter.
- Phân biệt SAN/SNI/chain/trust/EKU/revocation và TLS termination hop.
- Xác minh JWT/mTLS/business transaction, không chỉ public handshake.
- Mitigation theo cohort, canary, authority và rollback; bảo vệ private key.
- Có IC, owner, data checks, status update và handover rõ.

## 33. Checklist trực vận hành

### Phạm vi và tác động

- [ ] Có Incident ID, severity, timestamp/timezone, primary ACK và IC khi cần.
- [ ] Ghi service, hostname, SNI, TLS termination hop, region/AZ, runtime và cohort.
- [ ] User SLI, handshake/auth error, transaction và queue/backlog được đo.
- [ ] Phân biệt public TLS, internal mTLS, JWT/OIDC, Kerberos và signed request.
- [ ] Nguồn quan sát độc lập được xác định; missing telemetry được ghi unknown.

### Certificate/PKI

- [ ] Certificate thực tế trên wire được lấy theo đúng SNI.
- [ ] Serial/fingerprint, issuer, SAN, EKU, Key Usage và validity được kiểm tra.
- [ ] Chain, intermediate, root và trust bundle của từng runtime được đối chiếu.
- [ ] OCSP/CRL/stapling được kiểm tra theo policy.
- [ ] Renewal, distribution, reload và active certificate được kiểm tra riêng.
- [ ] Private key không xuất hiện trong logs, ticket, chat hoặc output.
- [ ] Nếu nghi compromise, Security/PKI authority và revocation plan được kích hoạt.

### Time synchronization

- [ ] UTC từ nguồn độc lập được so với client, proxy, node, issuer và validator.
- [ ] NTP/chrony/Windows Time/PTP source và trạng thái sync được kiểm tra.
- [ ] Offset, jitter, dispersion, last sync và xu hướng drift được ghi.
- [ ] DNS/route/firewall tới time source và UDP/123 được kiểm tra theo policy.
- [ ] RTC, VM resume/migration, leap smear và source hierarchy được xem khi liên quan.
- [ ] Wall clock và monotonic clock không bị nhầm lẫn.
- [ ] Không step clock production thiếu approval và impact review.

### Điều phối, mitigation và recovery

- [ ] PKI, Time, Platform, Network, Identity, App, Data và Security owner được phân vai.
- [ ] Mỗi change có approver, một operator, scope, canary, stop condition và rollback.
- [ ] Không dùng --insecure, tắt mTLS/revocation hoặc thêm CA tùy tiện làm giải pháp chung.
- [ ] Không restart proxy/node hàng loạt trước khi đánh giá capacity và active config.
- [ ] TLS/mTLS, token, auth, business transaction, queue và data correctness đạt tiêu chí.
- [ ] Clock offset/source trên toàn cohort nằm trong ngưỡng của service.
- [ ] Certificate trên wire, trust bundle, renewal alert và expiry inventory được xác minh.
- [ ] Mitigated/recovered/fully restored được phân biệt.
- [ ] Handover có read-back/ACK, owner và deadline cho việc còn mở.
- [ ] Postmortem không đổ lỗi, có drill retest và bằng chứng đạt.

## Tổng kết

Sự cố chứng thư và đồng bộ thời gian thường có triệu chứng giống nhau nhưng cần phép điều tra khác nhau. Certificate có thể lỗi vì hết hạn, chưa có hiệu lực, SAN/SNI sai, thiếu intermediate, trust bundle stale, EKU không phù hợp, revocation hoặc proxy chưa reload. Clock có thể lỗi vì NTP source unreachable/sai, drift, VM lifecycle, leap smear hoặc nguồn không đồng nhất; tác động lan sang TLS, JWT/OIDC, Kerberos, signed requests, database, queue và log correlation.

Quy trình ứng phó đáng tin cậy là **đo user impact → lấy certificate thực tế trên wire → xác minh chain/identity/validity/trust → đo UTC và offset từ nguồn thời gian độc lập → kiểm tra từng TLS termination hop và runtime cohort → Incident Command chọn mitigation có canary/approval/rollback → xác minh TLS, mTLS, token, transaction, dữ liệu và clock → bàn giao, postmortem và diễn tập**. Không đưa private key vào công cụ chia sẻ, không bypass TLS verification hoặc step clock tùy tiện; mọi thay đổi phải có bằng chứng, phạm vi và người chịu trách nhiệm.
