# Thu dọn cấu hình hoặc công cụ chẩn đoán tạm đã được sử dụng

## 1. Vì sao thu dọn là một phần bắt buộc của xử lý sự cố mạng?

Một sự cố HTTP timeout đã được xác định nguyên nhân và khắc phục. Trong quá trình điều tra, nhóm vận hành từng bật verbose logging cho reverse proxy, mở packet capture bằng `tcpdump`, tạo `kubectl port-forward`, thêm một firewall rule cho luồng thử nghiệm, triển khai debug pod có quyền xem mạng và bật TLS handshake logging trong JVM thử nghiệm. Các lệnh kiểm tra đều hoạt động; API giờ trả HTTP 200. Tuy vậy, sự cố **chưa khép lại an toàn** nếu các thành phần tạm vẫn còn hoạt động.

Những thứ bị bỏ lại có thể gây hậu quả:

- Một rule firewall hoặc NetworkPolicy tạm làm thay đổi đường truy cập và bề mặt bảo mật.
- Một route, DNS override, proxy hoặc traffic-control rule chỉ phục vụ phép thử tiếp tục ảnh hưởng luồng sản xuất.
- Capture và verbose logs tiếp tục ghi dữ liệu nhạy cảm, tiêu tốn CPU, bộ nhớ, I/O hoặc disk.
- Debug pod, port-forward, tunnel, JMX/JDWP port, exporter hoặc agent mở thêm đường truy cập.
- Cấu hình thay đổi thủ công bị GitOps/controller ghi đè sau đó hoặc tạo configuration drift khó nhận ra.
- Một thiết lập được tạm vô hiệu hóa trong phép thử (offload, TLS verification, firewall filter) bị quên và trở thành rủi ro lâu dài.

**Thu dọn chẩn đoán** không có nghĩa là “xóa mọi thứ đã thay đổi”. Đó là quá trình **nhận diện, ngừng, gỡ hoặc khôi phục chính xác các can thiệp tạm đã được phê duyệt**, đồng thời **giữ đủ bằng chứng**, **không đảo ngược bản sửa lỗi chính thức**, và **xác minh chức năng, an toàn, hiệu năng sau thu dọn**.

Bài thuộc chương **Khắc phục và xác minh** trong mô-đun **NETWORK_TROUBLESHOOTING**. Module rèn quy trình từ triệu chứng/phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP; trọng tâm của bài là đóng vòng chẩn đoán dựa trên quan sát/log/packet evidence, thay vì để lại thay đổi không kiểm soát hoặc “dọn sạch” bằng những lệnh phá trạng thái.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân loại **cấu hình tạm, tiến trình/capture tạm, tài nguyên debug, log/trace tăng cường, tài liệu chứng cứ** và **bản sửa lỗi chính thức**.
2. Lập **sổ đăng ký can thiệp (diagnostic change ledger)** ghi owner, mục tiêu, thời điểm, trạng thái gốc, phương án thu dọn, rủi ro và xác minh.
3. Phân biệt **stop**, **remove**, **revert**, **expire**, **retain**, và **promote to permanent**; chọn hành động đúng cho từng loại.
4. Đọc trạng thái và thu dọn an toàn các công cụ mạng trên Linux, Windows, Kubernetes và các nền tảng cloud theo quyền sở hữu.
5. Không nhầm tắt packet capture với xóa file chứng cứ; biết bảo vệ, che dữ liệu và áp dụng retention.
6. Xác minh sau thu dọn bằng phép thử cùng điều kiện, logs, metrics, traces, packet captures và kiểm tra security posture.
7. Phát hiện một bước “thu dọn” thực chất phá cấu hình production, xóa cả rule dùng chung hoặc khôi phục state đã lỗi thời.
8. Viết báo cáo bàn giao có evidence links, drift check, status của mọi mục tạm, rollback plan và quyết định đóng incident.

### 1.2. Những điều tuyệt đối không mặc định

> **Không chạy lệnh xóa/flush/reset hàng loạt để thu dọn.** `iptables -F`, `nft flush ruleset`, `conntrack -F`, `tc qdisc del dev ... root`, xóa toàn bộ pktmon filters, xóa mọi debug pods hay khôi phục toàn bộ cấu hình từ ảnh chụp cũ có thể làm hỏng kết nối đang tốt, mất state của người khác hoặc phá bản sửa lỗi chính thức.

Địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, tên service `api.example.com` và identifiers `INC-EXAMPLE-007` ở đây chỉ là dữ liệu tài liệu. Các lệnh có tác động thay đổi được nêu **để nhận diện và lập kế hoạch**, không được chạy trên production khi chưa có quyền, bằng chứng sở hữu, kế hoạch xác minh và phê duyệt.

## 2. Phân biệt thu dọn, rollback và remediation chính thức

### 2.1. Ba khái niệm không thể đánh đồng

| Khái niệm | Câu hỏi | Ví dụ | Điều kiện để làm |
| --- | --- | --- | --- |
| **Thu dọn công cụ/cấu hình chẩn đoán tạm** | Cái gì được thêm chỉ để quan sát/thử nghiệm và không còn cần? | Dừng tcpdump, bỏ debug-only firewall rule | Đúng owner, đúng artifact, evidence đã lưu |
| **Rollback thay đổi** | Thay đổi nào gây tác dụng xấu và cần hoàn tác có kiểm soát? | Quay lại cấu hình listener sau canary thất bại | Change record, rollback target, đo kết quả |
| **Remediation chính thức** | Thay đổi nào được phê duyệt để sửa root cause lâu dài? | Sửa route, cập nhật CA trust, loại backend lỗi theo kế hoạch | Evidence, review, deploy/monitor/rollback |

Một rule được tạo **trong quá trình điều tra** có thể sau đó được chính thức hóa thành bản sửa lỗi. Nó **không còn thuộc danh sách phải xóa** khi owner/approval, versioning, monitoring và ownership rõ ràng. Ngược lại, một debug rule mở cổng tạm không được “giữ luôn cho tiện” chỉ vì hệ thống đang chạy tốt.

### 2.2. Vòng đời can thiệp

~~~text
Observed incident
      |
      v
Register planned diagnostic action
      |
      v
Capture baseline / owner / scope / expiry / rollback
      |
      v
Approve and apply targeted temporary action
      |
      v
Gather evidence / correlate symptoms
      |
      v
Stop new data collection; preserve relevant evidence
      |
      v
Decide per item: remove / revert / expire / retain-approved
      |
      v
Verify desired state + connectivity + security + resource usage
      |
      v
Audit, handoff and close incident
~~~

Không phải mọi mục sẽ đi đến `remove`. Một số là **read-only probes** và không tạo trạng thái lưu lại; một số là **audit evidence** phải giữ theo retention; một số là **fix chính thức** phải được kiểm soát bằng cấu hình chuẩn.

### 2.3. Dấu hiệu thu dọn chưa hoàn tất

1. Không còn ai nhớ ai đã bật diagnostic flag hay nơi ghi PCAP.
2. Một `port-forward`/SSH tunnel vẫn nghe local port ngoài incident window.
3. Một route/ACL được thêm thủ công nhưng không có change record hoặc expiration.
4. Debug replica/pod có service account hoặc đặc quyền cao chưa được kiểm kê.
5. Capture đang chạy mà không có chủ sở hữu, disk tăng liên tục.
6. Metrics có quá nhiều cardinality labels hoặc Java TLS debug logs vẫn ở mức verbose.
7. Firewall/NetworkPolicy đang ở trạng thái rộng hơn chính sách trước điều tra.
8. Deployment đã sửa chính thức nhưng nhóm cố khôi phục “snapshot trước incident”, vô tình phục hồi root cause cũ.

## 3. Sổ đăng ký can thiệp: phải biết chính xác mình đang dọn cái gì

### 3.1. Mẫu ledger tối thiểu

| Trường | Ý nghĩa |
| --- | --- |
| `incident_id` / `change_id` | Liên kết investigation và phê duyệt |
| `owner` / `operator` | Người chịu trách nhiệm, người thực thi |
| `target` | Host, pod, container, interface, process, cloud resource |
| `scope` | Namespace/zone/env, source/destination IP/port, route |
| `action_added` | Rule, process, flag, capture, config override nào được tạo |
| `before_state_ref` | Baseline hoặc manifest/config đã lưu theo quyền |
| `applied_at_utc` | Khi nào can thiệp có hiệu lực |
| `reason` / `evidence_ref` | Câu hỏi cần trả lời, kết quả đo và chứng cứ |
| `expiry_or_end_condition` | Thời hạn/hành vi kết thúc; không để vô thời hạn |
| `cleanup_method` | Dừng/xóa/khôi phục **đúng mục**, không global reset |
| `risk_and_rollback` | Blast radius, dependency, backup, xác minh phục hồi |
| `cleanup_status` | Pending / in-progress / verified / retained-approved / blocked |
| `verified_at_utc` | Thời điểm và phép đo xác minh sau cleanup |

### 3.2. Ví dụ ledger đã điền

~~~text
incident: INC-EXAMPLE-007
entry: DIAG-04
owner: SRE/on-call + NetworkOps reviewer
target: staging-node-2 / namespace=diagnostics
scope: approved health GET to api.example.com:443
action: tcpdump -i eth0, snaplen=128, max_time=20s
baseline: no packet capture process for this incident
created_at_utc: 2026-12-08T03:00:00Z
evidence: restricted://incident/007/capture-04.pcap
expiry: stop by 03:00:30Z
cleanup: verify own PID/session stopped, move evidence to controlled storage
risk: CPU/IO, secrets in packet metadata, shared interface
validation: process absent, disk stabilized, app p95/error unchanged
status: VERIFIED

entry: DIAG-05
target: production gateway
action: firewall diagnostic allow rule (exact rule ID, handle)
baseline: captured named rule inventory and policy version
cleanup: PENDING until authorized owner confirms rule not promoted
status: BLOCKED (not safe to remove solely from stale snapshot)
~~~

Đây là dữ liệu giả định. `restricted://...` là ký hiệu minh họa cho kho bằng chứng nội bộ, không phải URI công cụ thực. Nếu không có ID/handle rule hoặc baseline, **không suy ra và không xóa nhầm rule** chỉ dựa trên port.

### 3.3. Bảng phân loại theo mục đích và quyền sở hữu

| Loại | Ví dụ | Hành động kết thúc điển hình | Không được làm |
| --- | --- | --- | --- |
| Read-only command | `ip route get`, `ss`, `dig` | Kết thúc process, lưu kết quả cần thiết | “Rollback” cấu hình chưa từng thay |
| Capture session | `tcpdump`, `pktmon`, Wireshark, `netsh trace` | Stop đúng session, flush/export, giữ evidence có kiểm soát | Xóa ETL/PCAP trước khi hoàn tất phân tích |
| Verbose logging/tracing | JSSE debug, proxy debug, eBPF trace, JFR | Trở về approved logging policy, kiểm overhead | Tắt logging bảo mật/audit đang yêu cầu |
| Temporary network state | Route, firewall allow, `tc netem`, DNS override | Revert đúng entry đã thêm theo owner | Flush toàn bộ route/firewall/conntrack |
| Remote access/test tunnel | `kubectl port-forward`, SSH forwarding, debug listener | Đóng đúng process/session, xác minh port không còn listen | Kill mọi SSH/Java/port-forward process |
| Ephemeral workload | Debug pod, container/agent, temporary Service | Xóa đúng resource do incident tạo theo policy | Xóa cả pod ứng dụng vì không xóa được ephemeral container |
| Cloud controls | SG/NACL temporary entry, NAT route, LB rule | Cập nhật qua IaC/owner, reconcile desired state | Xóa rule shared hoặc đảo rollback của fix |
| Evidence | Packet dump, logs, trace exports, before/after measurements | Retain, redact, ACL, expiry | Giữ mãi công khai hoặc xóa mất audit trail |

### 3.4. Gắn dấu thời gian và trạng thái

Một mục được đánh dấu `VERIFIED` khi **(1) can thiệp tạm không còn hoạt động hoặc đã được chính thức hóa**, **(2) phép kiểm về tính năng và bảo mật đạt**, và **(3) chứng cứ/cleanup record đã ghi**. “Lệnh remove trả exit code 0” chưa đủ; phải kiểm trạng thái sau đó tại đúng target và, nếu liên quan, ở control plane/controller.

## 4. Kế hoạch thu dọn có kiểm soát

### 4.1. Trình tự ưu tiên

1. **Đóng phạm vi điều tra:** xác nhận đã đủ evidence cho root cause/giả thuyết hiện tại, có incident owner cho phép ngừng capture.
2. **Liệt kê hoạt động tạm:** process, rules, pods, debug agents, environment flags, files, cloud resources và người sở hữu.
3. **Chụp trạng thái hiện tại:** lưu read-only config/ID/handle/manifest và timestamp vào nguồn an toàn, đối chiếu desired state mới nhất.
4. **Giải quyết thay đổi chồng chéo:** xác định liệu một rule/route tạm đã trở thành fix chính thức hoặc được team khác sử dụng hay chưa.
5. **Ưu tiên đóng đường truy cập và thu thập rủi ro cao:** debug listener, tunnels, capture payload/secret collection (theo phê duyệt).
6. **Thu dọn từng mục có thể đảo ngược:** đúng ID/PID/resource, theo maintenance/change window cần thiết.
7. **Xác minh ngay mỗi mục:** state, connectivity, policy, counter, logs; nếu fail, làm theo rollback plan chứ không đoán.
8. **Làm sạch chứng cứ có kiểm soát:** chuyển storage, redact, quyền, expiry; không phá forensic chain.
9. **Đối chiếu desired state và kiểm drift:** GitOps/IaC/config manager không tái tạo can thiệp, cũng không vô tình đảo remediation.
10. **Bàn giao:** entry nào verified, retained-approved, deferred hoặc blocked, owner và thời hạn xử lý.

### 4.2. Phân biệt “baseline trước thử nghiệm” với “desired state hiện tại”

~~~text
T0: approved configuration = A
T1: incident; thêm diagnostic override X -> A + X
T2: triển khai remediation chính thức R -> A + X + R
T3: cleanup đúng -> A + R

SAI: phục hồi toàn bộ snapshot T0 -> A
     (vô tình xóa R, tái tạo lỗi cũ)
~~~

Một snapshot `before` là chứng cứ lịch sử, **không** nhất thiết là cấu hình nên khôi phục sau khi có change được phê duyệt. Nếu controller/IaC đã thay desired state trong thời gian incident, so đúng version/commit hiện hành, hỏi owner và chỉ loại phần diagnostic X.

### 4.3. Điều kiện dừng và blocker

**Ngừng thao tác dọn** khi: owner chưa rõ; mục đích của rule chưa được xác minh; không có đường khôi phục; lệnh remove có phạm vi lớn hơn mục được giao; state khác baseline nhưng không biết thay đổi từ ai; production đang trong failover; capture evidence chưa được bàn giao; kết quả security verification không chắc chắn.

Ví dụ báo cáo đúng: “DIAG-05 BLOCKED: rule đã được chỉnh bởi một change khác, không thể xóa theo handle cũ một cách an toàn; NetworkOps xác định owner/desired state và cấp phương án update cụ thể.” Đây là **trạng thái kiểm soát**, không phải thất bại của việc chẩn đoán.

### 4.4. Phân biệt mục tiêu phục hồi

Đừng chỉ kiểm “API trả 200”. Hậu thu dọn cần cả: **functionality** (DNS/TCP/TLS/HTTP), **security** (ACL/ports/identities), **performance** (latency/error/CPU/disk), **operability** (logs/traces/metrics baseline vẫn hoạt động) và **drift/convergence** (config persisted, controller không tái thêm debug state).

## 5. Thu dọn packet capture và trace sessions: dừng đúng nơi, giữ đúng bằng chứng

### 5.1. Linux `tcpdump`: kết thúc có kiểm soát

Nếu lúc bắt đầu đã ghi lại PID của **chính capture thuộc incident**, người vận hành có thể:

1. Xác minh PID, command line, thời điểm khởi động, user, interface/filter và file output trùng ledger.
2. Nếu capture chạy trong terminal chuyên dụng, dùng **Ctrl+C/SIGINT** để công cụ kết thúc và in thống kê capture. Không kill ngẫu nhiên các process cùng tên.
3. Đợi process kết thúc, xác nhận file PCAP đã flush; ghi tổng packets captured/received/dropped by kernel theo semantics của hệ điều hành.
4. Kiểm file tồn tại, không rỗng, timestamp và permissions; lưu hash nếu quy trình chứng cứ yêu cầu.
5. Di chuyển/copy bằng chứng vào nơi có ACL, retention và quota; xác nhận nơi đến trước khi xử lý bản tạm.
6. Kiểm lại không còn capture process của incident và filesystem/counters ổn định.

Các bước **đọc-only** hỗ trợ kiểm chứng:

~~~bash
# PID chỉ là ví dụ, thay bằng PID được ghi trong ledger.
ps -p 12345 -o pid,ppid,user,lstart,args

# Tùy quyền và hệ điều hành, không tự coi output là đầy đủ.
ss -tunap

# Nếu file là bằng chứng được phép đọc:
ls -l -- /var/tmp/incident-007.pcap
sha256sum -- /var/tmp/incident-007.pcap
~~~

`kill -9` hoặc `pkill -f tcpdump` không phải phương án thu dọn mặc định: SIGKILL có thể không cho chương trình flush/đóng file bình thường, còn `pkill -f` có thể tác động capture thuộc team khác. Nếu thực sự phải gửi tín hiệu, phải xác minh **PID còn là process ban đầu** (PID reuse), quyền, trạng thái và owner. Ghi signal/exit status thực, không nói “dừng an toàn” khi chưa kiểm file.

### 5.2. Capture bằng `timeout` vẫn cần kiểm

Một capture được bọc bằng `timeout 20s tcpdump ...` thường kết thúc sau thời hạn, nhưng không có nghĩa process child chắc chắn không còn hoặc file đã sẵn sàng. `timeout` có thể gửi SIGTERM rồi trả exit code chỉ thời hạn; container/network namespace và shell wrappers làm vòng đời phức tạp hơn. Kiểm process và file thay vì dựa vào một giá trị exit code.

### 5.3. `dumpcap`, Wireshark và ring buffer

Wireshark GUI có thể sử dụng `dumpcap` làm capture engine. Chỉ đóng đúng phiên capture trong GUI hoặc session đã xác minh; một số users có thể cùng hệ thống nhưng dùng những capture khác. Nếu bật ring buffer (nhiều files xoay vòng), cần xác nhận **tất cả segments** có liên quan, thứ tự và time windows. Khi full-disk gần đầy, dừng capture trước, xử lý files theo retention/forensics; không xóa tùy tiện segments chưa phân tích.

### 5.4. Windows `pktmon`: capture session, ETL và filters là những thứ khác nhau

Trên Windows phiên bản hiện đại, `pktmon` có thể giữ cấu hình filter và xuất ETL. Cú pháp/options khác nhau theo Windows build; đọc help trên đúng host:

~~~powershell
pktmon help
pktmon help stop
pktmon help filter
pktmon filter list
pktmon list
~~~

Phân biệt:

- **Capture session đang chạy**: có thể cần `pktmon stop` để kết thúc *phiên của incident*; trước khi dùng phải kiểm liệu có session khác/owner khác đang dùng công cụ không.
- **Filters**: có thể tồn tại ngoài vòng đời capture. `pktmon filter remove` trên một số builds có khả năng xóa nhiều/toàn bộ filters; không dùng bừa nếu các bộ lọc có chủ sở hữu khác.
- **ETL**: file chứng cứ có thể còn tồn tại sau `stop`. Không xóa ETL gốc trước khi xác minh export/text/PCAPNG và metadata cần lưu.
- **Converted PCAPNG**: có thể không giữ đủ component/drop reason metadata so với ETL; giữ ETL theo retention nếu điều tra packet drop trong Windows stack.

Nếu không xác định ai khởi tạo filter và phiên capture, dừng tại read-only inventory và hỏi owner. Đừng coi mỗi `pktmon filter list` còn vài mục là “bẩn” và xóa tất cả.

### 5.5. Windows `netsh trace`, ETW và event providers

Đọc tình trạng, cú pháp và phạm vi bằng chính command help của Windows build:

~~~powershell
netsh trace help
netsh trace show status
Get-Date -Format o
~~~

`netsh trace stop` kết thúc tracing session theo hành vi tool; chỉ chạy khi phiên thuộc incident và việc dừng đã được điều phối. File ETL/CAB hoặc logs liên quan có thể chứa hostnames/IP/session metadata. ETW providers do công cụ/agent khác bật phải theo owner riêng; **không tắt provider toàn máy** chỉ vì điều tra đã kết thúc.

### 5.6. Capture trong container, pod hoặc namespace

Một `tcpdump` chạy bằng `kubectl exec` có thể vẫn còn sau khi kết nối terminal ngắt (phụ thuộc cách khởi tạo). Kiểm process đúng container/PID namespace và file output trong container/persistent volume; ghi rõ vị trí storage. Nếu capture được triển khai bằng sidecar/debug pod, thu dọn phải xử lý **workload/sidecar ownership** chứ không đơn thuần kill process trên node. Không xóa pod ứng dụng chỉ để loại một file PCAP.

### 5.7. Capture process dừng rồi, dữ liệu vẫn là rủi ro

PCAP/ETL có thể chứa DNS names, TLS SNI, plaintext HTTP nội bộ, cookies, auth headers, IP topology và payload. Việc **dừng capture** giải quyết data collection tiếp diễn, nhưng **chưa** xử lý data-at-rest. Đọc policy retention: file nào lưu, ai được truy cập, cần redact gì, mã hóa/ACL, có legal hold hay không; không tự xóa khi chưa hết thời hạn được quy định.

## 6. Thu dọn process, tunnel, debug port và công cụ phiên làm việc

### 6.1. Phân biệt session dùng để quan sát và listener tạo rủi ro

| Công cụ | Trạng thái tạm có thể còn | Phép đọc an toàn | Cách kết thúc theo owner |
| --- | --- | --- | --- |
| `kubectl port-forward` | Local TCP listener → pod/service | Process args/PID, local listen port, command history incident | Ctrl+C/stop đúng port-forward session |
| `ssh -L` / `ssh -R` / SOCKS tunnel | Local hoặc remote listener, session SSH | Process args/ports; SSH server logs nếu được phép | Đóng đúng SSH session/control socket |
| `nc -l` / `socat` | Debug listener, relay | `ss -ltnp`, process identity | Stop đúng PID/session |
| `grpcurl`, `curl`, `dig` | Thường kết thúc ngay, có thể có script loop | PID/script owner, scheduled job | Dừng loop/scheduled task riêng nếu còn |
| Proxy local debug | Port/listener, environment proxy override | `ss`/`Get-NetTCPConnection` và config | Stop đúng service/process và revert override |
| Java JDWP/JMX debug | JVM debug interface hoặc startup flag | JVM command line/service config/listening socket | Change-approved shutdown/restart/flag removal |

**Lưu ý:** một local listener chỉ bind `127.0.0.1` vẫn có thể tăng rủi ro nếu user khác trên cùng host có quyền truy cập, hoặc tunnel forward sang hệ thống nhạy cảm. Với `kubectl port-forward`, interface bind có thể thay đổi theo options; không giả định mọi trường hợp đều localhost nếu chưa xem command.

### 6.2. Linux: nhận diện đúng PID và socket

~~~bash
# Đọc-only, có thể cần quyền để thấy process của users khác.
ss -ltnp
ss -ltunp
ps -eo pid,ppid,user,lstart,args

# Trong phạm vi đã có PID của incident:
ps -p 12345 -o pid,ppid,user,lstart,args
~~~

Trên server nhiều người dùng, `ps -eo ...` có thể in command arguments chứa token hoặc private URLs; chỉ quan sát trong phạm vi cần thiết và **không dán raw output** lên ticket. Xác nhận PID/parent/start-time để tránh PID reuse; nếu có systemd service hoặc scheduler làm chủ process, stop thủ công một PID có thể bị supervisor khởi động lại.

### 6.3. Windows: listener và process identity

~~~powershell
# Read-only; kiểm port/PID từ ledger, không kill theo process name.
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

Get-Process -Id 1234 |
  Select-Object Id, ProcessName, Path, StartTime
~~~

`Get-NetTCPConnection` không phản ánh mọi kernel/network endpoint hoặc UDP pseudo-flow; có thể dùng `Get-NetUDPEndpoint` cho UDP listeners. Khi đóng debug process, xác minh local/remote port không còn được bind bởi **process tạm**, đồng thời không làm gián đoạn listener production dùng cùng tool name.

### 6.4. `kubectl port-forward`: thao tác ngừng không giống xóa Kubernetes resource

Port-forward thường là một **process ở máy người vận hành** cùng một phiên API tới cluster. Không có nghĩa cluster tạo một Service mới cần delete. Sau khi dừng đúng session, kiểm local listener đã đóng và không còn SSH/control forwarding. Nếu port-forward chạy trong CI, terminal multiplexer hoặc scheduled task, sửa/xóa **đúng launcher** để nó không tự tạo lại. Chỉ có `kubectl get pods` không chứng minh port-forward đã dừng.

### 6.5. Kênh debug trong JVM

Startup flag kiểu `-agentlib:jdwp=transport=dt_socket,...` có thể expose debugger; JMX remote cũng có authentication/TLS policy. Nếu bật tạm bằng deployment/service config, việc xóa flag thường đòi hỏi **deploy hoặc restart**, có thể gây outage và ảnh hưởng connection draining. Không kill JVM để “thu dọn debug”. Kiểm flag trong config và runtime, listener đang mở, binding address, security, owner; lập change-approved rollout với đủ replica/capacity.

### 6.6. Debug tunnel có thể mở cả phía xa

SSH remote forwarding `-R` hoặc công cụ tạo reverse tunnel có thể tạo listener ở host phía xa, không hiện trong `ss` của máy client. Cần kiểm đúng tunnel configuration và remote endpoint state/owner. Đừng đóng mọi SSH sessions trên bastion để chắc chắn “hết tunnel”; thay vào đó dùng session identity và audit logs.

## 7. Thu dọn debug workloads trong Kubernetes

### 7.1. Những đối tượng dễ bị bỏ lại

- Debug pod chạy `curl`, `netshoot`, `tcpdump` hoặc công cụ container đặc quyền.
- Một `kubectl debug` ephemeral container được thêm vào pod hiện có.
- Pod copy do debug tạo ra (ví dụ khi dùng chế độ copy-to).
- Temporary Service, port-forward launcher, ConfigMap, Secret hoặc ServiceAccount có lifecycle tạm.
- RBAC binding, Pod Security exemption hoặc NetworkPolicy tạm được tạo để debug.
- Sidecar instrumentation/debug agent được thêm vào manifest hoặc mutating webhook.

Một số đối tượng không nên tự nhận là “tạm” chỉ vì tên có `debug`; có thể thuộc monitoring/operations chuẩn của đội khác. Cần owner/labels/annotations và evidence của change.

### 7.2. Kiểm đúng namespace và ownership

~~~bash
# Read-only, thay namespace/labels bằng giá trị có thật trong ledger.
kubectl get pods -n diagnostics -o wide
kubectl get pods -n diagnostics -l incident-id=INC-EXAMPLE-007 -o wide
kubectl describe pod -n diagnostics diag-pod-1
kubectl get networkpolicy -n diagnostics
kubectl get rolebinding -n diagnostics
~~~

Đừng xóa tất cả pods theo label rộng như `app=debug`. Nếu cần delete resource tạm sau phê duyệt, xác minh **namespace + name + UID/ownerReferences/creation timestamp** và tác động đến volume, service endpoints, workload dependencies. Một resource tên giống nhau có thể đã bị xóa/recreate, nên chỉ dựa vào tên cũng có thể nguy hiểm.

### 7.3. Ephemeral container không phải pod debug thông thường

Kubernetes ephemeral container được thêm vào **spec của pod đang tồn tại** và thông thường **không thể xóa riêng từng ephemeral container khỏi pod**. Khi process kết thúc, entry vẫn còn trong pod object; không nên xóa/restart production pod chỉ để làm “spec sạch” nếu sự cố đã qua. Ghi entry là **residual metadata, no active debug process**, đánh giá security policy và để nó biến mất theo lifecycle bình thường của pod hoặc trong một rollout đã được phê duyệt.

Ngược lại, pod **copy** tạo để debug (không phục vụ traffic production) có thể có lifecycle riêng; owner có thể xóa đúng resource copy khi đã xác nhận không còn cần bằng chứng và đã chuyển files ra kho bảo mật. Phải phân biệt hai trường hợp.

### 7.4. NetworkPolicy, ServiceAccount và quyền tạm

Nếu để phép thử đi qua firewall, người vận hành thêm một NetworkPolicy allow-all hoặc RBAC rolebinding rộng, đây là **rủi ro bảo mật cao**. Thu dọn phải được security/platform owner phê duyệt, dùng manifest/change record và desired state phiên bản mới nhất. Kiểm sự thay đổi effective policy trên đúng namespace/pods; không chỉ xem một file YAML đã bị xóa khỏi repo. Nhiều policies có semantics kết hợp; xóa một “allow policy” có thể giảm hoặc không đổi effective access tùy các policies khác.

### 7.5. Controller và GitOps có thể tái tạo debug state

Nếu debug sidecar/rule nằm trong Helm values, Kustomize overlays, GitOps repo hay operator custom resource, xóa thủ công pod/rule có thể **không bền**: controller sẽ reconcile lại. Cần thay đổi approved source-of-truth hoặc bỏ override đúng tầng. Không vô hiệu hóa controller/GitOps để giữ một kết quả thủ công; kiểm drift sau ít nhất một reconciliation cycle theo khả năng giám sát.

### 7.6. Thu dọn không đồng nghĩa xóa logs của container

Container logs/traces của incident là bằng chứng có retention riêng. Việc xóa một debug pod có thể đồng thời mất logs hoặc PCAP nằm trên ephemeral filesystem; phải export/copy **trước** khi delete theo quyền. Không upload raw dump chứa token vào kho chung, cũng không giữ một pod chạy mãi chỉ để “giữ file”.

## 8. Thu dọn logging, tracing, profiler và các chế độ đo mở rộng

### 8.1. Logging tạm có thể làm thay đổi hiệu năng

Tăng HTTP access logs, proxy upstream debug, DNS query logs, TLS handshake debug, JVM GC/JSSE logging, OpenTelemetry sampling hoặc packet-level event logging có thể làm tăng I/O/CPU, cardinality, disk và rủi ro lộ dữ liệu. Sau incident, so **logging level hiện tại** với **approved baseline**, không đơn giản đặt tất cả về `ERROR` hoặc tắt access/audit logs.

### 8.2. Những biến cấu hình cần nhận diện

| Lớp | Ví dụ tạm có thể tồn tại | Về cuối incident cần gì? |
| --- | --- | --- |
| Java/JSSE | `-Djavax.net.debug=ssl,handshake` | Bỏ flag trong config đã được phép; rollout có kiểm soát |
| Java JFR | Recording session, disk dump, continuous profile | Stop đúng recording ID theo owner, lưu JFR artifact theo retention |
| OpenTelemetry | Sampling cao, extra span processors/exporters | Khôi phục sampling/exporter config đã phê duyệt và kiểm queue/drops |
| NGINX/Envoy/HAProxy | Access/error debug, per-request extra headers | Hạ chỉ debug verbosity; giữ production security/audit logs |
| Linux network | eBPF/bpftrace/kprobe, per-packet tracing | Detach đúng program/link, xử lý pinned objects nếu thuộc incident |
| Windows | ETW/netsh/pktmon diagnostics | Stop đúng session, filter cleanup có owner, giữ ETL cần thiết |
| Database/backend | Slow query trace, request payload debug | Khôi phục policy, bảo vệ nội dung logs |

### 8.3. Không in secrets khi kiểm JVM

~~~bash
# Chỉ khi có quyền, tool và PID đúng; output có thể nhạy cảm.
jcmd 1234 VM.version
jcmd 1234 VM.flags
jcmd 1234 JFR.check
~~~

`jcmd 1234 VM.command_line` và `VM.system_properties` có thể lộ tokens, passwords hoặc keystore paths; không chia sẻ nguyên văn. `JFR.check` giúp xem recording trên JVM tương thích; nếu cần stop một recording, dùng đúng ID/name và `jcmd help JFR.stop` ở phiên bản JDK thực, có phê duyệt. Không gửi `JFR.stop` mơ hồ làm dừng recording của monitoring team khác; không giả định mọi JVM/JDK có JFR hoặc `jcmd`.

### 8.4. eBPF/bpftrace và kernel hooks

Một program có thể tồn tại dưới dạng trace session còn chạy, BPF link attachment, pinned map/program dưới bpffs, TC/XDP hook hoặc agent-managed instrumentation. Sau khi script bpftrace kết thúc, một số attachments có thể tự detach; những pinned objects hoặc chương trình do service quản lý có lifecycle khác.

~~~bash
# Read-only và cần capabilities phù hợp trên nhiều kernel.
bpftool prog show
bpftool link show
bpftool net show
tc filter show dev eth0 ingress
~~~

Không xóa mọi BPF programs/maps vì Kubernetes dataplane (Cilium, Calico eBPF), observability agents hoặc security filters có thể đang dùng chúng. Thu dọn **theo link/program ID + pin path + owner + attach point** của chính diagnostic deployment; việc detach có thể làm gián đoạn traffic nếu đó là dataplane component.

### 8.5. Metrics labels và tạm tăng sampling

Nếu diagnostic thêm `request_id`/`trace_id`/raw URL làm Prometheus labels, cardinality có thể tăng đột biến. Cần đưa instrumentation config về approved schema, kiểm thời gian TTL/retention và sample ingestion; **đừng xóa time series bằng lệnh admin** như phản xạ đầu tiên vì có thể xóa bằng chứng hoặc chuỗi dữ liệu hợp lệ. Bật sampling thấp lại chưa đủ nếu exporter/collector queue còn backlog hoặc controller sẽ bật lại cấu hình.

### 8.6. Kiểm logging/tracing đã thực sự trở lại baseline

Đo số logs/s, bytes/s, collector queue depth, dropped span/log counters, CPU, memory, disk growth, active JFR/ETW sessions và enabled providers ở đúng instance/zone. Nếu request errors/latency thay đổi sau khi giảm debug, phải phân biệt **observer overhead** với lỗi mạng trước đó. Giữ monitoring tối thiểu cần thiết để xác minh remediation.

## 9. Linux: thu dọn route, DNS, firewall, `tc` và network tuning tạm

### 9.1. Phân loại trạng thái trên host

| Thành phần | Trạng thái tạm phổ biến | Đọc-only để đối chiếu | Rủi ro khi xóa rộng |
| --- | --- | --- | --- |
| Routes | Static host route, multipath override, policy route | `ip route show table all`, `ip rule show` | Mất return path/default route |
| DNS | `/etc/hosts`, resolver config, DNS stub override | `getent`, `resolvectl status` (nếu có), đọc config theo quyền | Mất service discovery, sai DNS policy |
| Firewall | `iptables`/`nftables` accept/drop/mark/redirect | `iptables -S`, `nft -a list ruleset` | Mất security controls và NAT |
| Network impairment | `tc netem` delay/loss, qdisc/filter | `tc qdisc show`, `tc filter show` | Xóa production shaping/QoS |
| Sysctl | `tcp_*`, `ip_forward`, conntrack tuning | `sysctl -n <key>`, file config owner | Đổi kernel-wide behavior |
| NIC offload | GRO/GSO/TSO/checksum settings | `ethtool -k` (nếu hỗ trợ) | Throughput/CPU, ảnh hưởng flows khác |
| Virtual/tunnel | veth, netns, VXLAN/WireGuard debug | `ip link show`, `ip netns list` | Làm hỏng container/dataplane khác |
| Local proxy vars | `HTTP_PROXY`, `NO_PROXY`, application env | Config/process source-of-truth | Egress/TLS path thay đổi |

Các công cụ có thể chưa được cài trong image tối giản. Lệnh đọc-only vẫn cần **đúng namespace và quyền**. Một cấu hình mà host nhìn thấy có thể không giống cấu hình trong pod/container hoặc network namespace của tiến trình.

### 9.2. Routes: không xóa default route theo cảm tính

~~~bash
# Trạng thái hiện tại; không chỉnh route.
ip -br address
ip route show table all
ip -6 route show table all
ip rule show
ip route get 198.51.100.20
~~~

Nếu diagnostic đã thêm một host route tới IP ví dụ, ghi route exact prefix, via, dev, metric, table và owner. Kiểm ứng dụng có đang dùng route này cho remediation chính thức không, có policy rule nào tham chiếu không, và route có bị controller/VPN client quản lý không. Không chạy `ip route flush table main` hoặc thay default gateway để “trả về ban đầu”. Với ECMP, xoá một nexthop có thể rehash nhiều flows; thay đổi phải có network owner và kiểm capacity của các nhánh còn lại.

### 9.3. DNS: khác nhau giữa tệp tạm và resolver do hệ thống quản lý

~~~bash
# Các lệnh đọc-only; file thường có thể do systemd-resolved hoặc K8s tạo.
cat /etc/resolv.conf
getent ahosts api.example.com
ip route get 198.51.100.20

# Nếu sử dụng systemd-resolved:
resolvectl status
~~~

`/etc/resolv.conf` có thể là symlink được network manager/systemd-resolved/DHCP/Kubernetes quản lý. Đừng khôi phục bằng cách ghi đè cả tệp theo ảnh chụp cũ: có thể làm mất nameserver/search domain hiện hành. Nếu debug thêm một dòng vào `/etc/hosts`, cần xác minh **đúng dòng đã thêm, duplicate records và file owner**, khôi phục bằng cơ chế được phê duyệt (configuration management hoặc change được review), kiểm kết quả DNS ở **đúng process/namespace** và DNS cache nếu có. Không mặc định `dig` cùng host tái hiện `InetAddress` cache của Java.

### 9.4. Firewall: `iptables` và `nftables` không xóa bằng “flush”

~~~bash
# Đọc-only; đúng namespace và quyền
iptables -S
iptables -t nat -S
ip6tables -S
nft -a list ruleset
~~~

Một rule có thể nằm trong chain do kube-proxy, container runtime, firewall manager, service mesh hoặc security agent tạo. Nếu diagnostic đã thêm một rule, cần **exact family/table/chain/handle, match conditions, owner và thời điểm**, rồi dùng cơ chế quản lý tương ứng để remove đúng rule. Trong nftables, handle có thể thay sau reload; không lưu một handle hôm qua rồi xóa hôm nay mà không re-read ruleset. Trong iptables, delete theo vị trí dòng có thể bị race nếu rule order thay đổi. Đối chiếu desired configuration hiện tại và change record trước khi thực hiện.

**Tránh dùng:** `iptables -F`, `iptables -t nat -F`, `nft flush ruleset` hoặc xóa toàn bộ chain mặc định. Các lệnh ấy có thể cắt SSH/VPN, lộ cổng, phá NAT/Kubernetes networking hoặc mất security monitoring. Nếu firewall tool là front end (firewalld, UFW, cloud agent), thao tác trực tiếp vào backend tables có thể bị ghi đè hoặc phá state owner.

### 9.5. `tc netem` và qdisc: tuyệt đối không giả định root qdisc là tạm

~~~bash
# Read-only inspection:
tc qdisc show dev eth0
tc class show dev eth0
tc filter show dev eth0 ingress
tc filter show dev eth0 egress
~~~

`tc netem delay/loss` có thể được thêm để mô phỏng packet loss, nhưng qdisc root hiện hữu có thể chứa QoS, fq_codel, cake, shaping hoặc enforcement của dataplane. Một lệnh `tc qdisc del dev eth0 root` có thể xóa toàn bộ root qdisc, ảnh hưởng traffic production. Thu dọn phải biết chính xác **parent, handle, qdisc type, filter/action ID và desired state**; nhiều hệ thống cần khôi phục qua config/IaC chứ không qua lệnh xóa thô. Với network emulation lab, lưu full qdisc tree từ trước khi test để phục hồi đúng.

### 9.6. Sysctl và ethtool: giá trị cũ có thể không còn là giá trị nên giữ

~~~bash
# Chỉ xem ví dụ một số tham số, không tự chỉnh:
sysctl net.ipv4.ip_forward
sysctl net.ipv4.tcp_timestamps
ethtool -k eth0
~~~

Điều chỉnh tạm `rp_filter`, TCP backlog, keepalive, conntrack timeout hoặc NIC offload có thể tác động toàn host. Cần ghi before/after theo interface/namespace, owner của config management và runtime/persistent state. Dòng trong `/etc/sysctl.d/*.conf` có thể còn hiệu lực sau reboot; chỉ đặt runtime value về cũ mà bỏ file persistent sẽ khiến sự cố quay lại. Ngược lại, xóa một file được tạo bởi monitoring hoặc security agent có thể sai.

### 9.7. Network namespace, virtual interfaces và container runtime

Một network namespace chỉ phục vụ debug có thể mang veth pair/route/rules riêng, nhưng cũng có thể thuộc live pod/VM. `ip netns list` không cho thấy mọi anonymous namespace gắn process/container; nếu ứng dụng còn dùng nó, xóa sẽ phá traffic. Không dùng `ip netns delete` hay `ip link delete` theo tên bắt mắt `diag-*` mà thiếu chứng cứ owner/process/namespace ID.

### 9.8. Proxy environment và shell profile

Nếu operator tạm export `HTTPS_PROXY` hoặc `NO_PROXY` trong shell debug, khi shell kết thúc nó thường không persist. Nhưng nếu đã sửa systemd unit, deployment env, Windows machine environment, profile script hoặc application config, thay đổi có thể tồn tại và cần revert có kiểm soát. **Không in toàn bộ environment** lên ticket vì có thể chứa bearer tokens, client secrets hoặc passwords; chỉ kiểm tên biến/giá trị đã khử nhạy cảm và source-of-truth.

## 10. Windows: firewall, route, DNS, proxy và event tracing

### 10.1. Windows PowerShell đọc-only để đối chiếu baseline

~~~powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-DnsClientServerAddress
Get-DnsClientCache
Get-NetFirewallProfile
Get-NetFirewallRule |
  Select-Object Name, DisplayName, Enabled, Direction, Action
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
netsh winhttp show proxy
~~~

Một rule chỉ khác tên `Temporary-Allow-443` không đủ chứng minh thuộc incident; xác minh `Name` (ID ổn định hơn DisplayName), policy store, GPO ownership, program/port/source subnet và creation/change record. `Get-NetFirewallRule` một mình không hiện toàn bộ address/port filters; có thể cần `Get-NetFirewallPortFilter`, `Get-NetFirewallAddressFilter` và effective policy view theo quyền.

### 10.2. Effective state khác configuration source

Windows Firewall rules có thể do local policy, Group Policy, MDM, EDR/security product hoặc cloud/network policy áp đặt. Một rule local có thể bị policy override; xóa rule local không chứng minh effective access đã đổi. Ngược lại, một firewall log không ghi block không chứng minh không có WFP callout drop. Thu dọn phải do đúng owner/source thực hiện, đo cả effective policy và traffic.

### 10.3. Routes và DNS

Windows route có thể thuộc ActiveStore/PersistentStore, VPN client hoặc DHCP. Không chạy `route -f`, reset network stack hay `netsh winsock reset` để “dọn”, vì ảnh hưởng tất cả kết nối và có thể cần restart. Với DNS overrides, phân biệt hosts file, interface DNS server, NRPT policy, VPN DNS và cache. `Clear-DnsClientCache` là thay đổi cache state; không phải thao tác cần làm mặc định để xóa một hosts-file test, và có thể ảnh hưởng incident evidence. Xác minh resolver behavior bằng `Resolve-DnsName`/app checks ở đúng user/process.

### 10.4. WinHTTP proxy khác browser/Java proxy

`netsh winhttp show proxy` chỉ cho WinHTTP settings, không đại diện mọi ứng dụng. Browser/PAC, Java ProxySelector, .NET HttpClient, environment vars hoặc app-specific proxy có thể khác. Nếu một operator đã bật proxy tạm cho WinHTTP trong incident, cần xác minh **chính thay đổi đó** và owner trước khi revert; không đặt tất cả proxy thành direct mặc định. Sau đó kiểm đúng ứng dụng vẫn đi đường egress được phép.

### 10.5. Event logs và session auditing

Windows System/Security/Application events có retention và audit policies. Đừng xóa event logs để giảm disk sau debug; có thể vi phạm forensic/security retention. Nếu diagnostic bật một ETW provider hoặc Schannel debug riêng, trả đúng provider level/session settings theo owner và xác minh event volume đã trở về mức approved; không vô hiệu System/Security logging nền.

### 10.6. Windows process cleanup không được xóa theo tên rộng

`Stop-Process -Name java`, `taskkill /IM java.exe /F` hoặc kill toàn bộ `powershell.exe` có thể làm gián đoạn production. Chỉ thu dọn process được xác minh qua PID, start time, command, owner và service/scheduler, rồi dùng graceful stop đúng cơ chế. Một service manager có thể restart process nếu unit/task chưa được update. Với debug listener thuộc JVM, thay flag startup cần kế hoạch deployment/drain, không kill nóng JVM.

## 11. Cloud và load balancer: thu dọn bằng desired state được quản lý

### 11.1. Đối tượng dễ tồn tại sau incident

- Security group/firewall rule tạm cho source subnet, jump host hoặc diagnostic service.
- Network ACL, route table entry, policy-based route hoặc NAT egress override.
- Temporary load balancer listener/target group/health check, canary header routing hoặc sticky policy.
- Cloud traffic mirroring session, flow logs mức verbose cao, packet broker/tap subscription.
- DNS record override, CDN rule, proxy bypass, health check exceptions.
- Debug VM, bastion tunnel, credential/role binding, temporary service identity.

Không có “một lệnh cloud universal” để dọn. Các API/resource semantics phụ thuộc provider, account/project, region, owner và version của IaC; ưu tiên inventory qua provider console/API được phép, deployment change history và desired state source.

### 11.2. Xem xét quyền và blast radius

| Mục | Cần kiểm trước khi revert | Xác minh sau đó |
| --- | --- | --- |
| SG/NACL rule | Rule ID, ports, CIDR, owner, attached resources, baseline | Effective allowed/denied paths và deny logging |
| Route/NAT gateway | Route table association, subnet/AZ, NAT public IP, connection state | Egress success, source IP/port mapping, return path |
| LB listener/target group | Healthy endpoints, traffic weights, route priority, sessions, canary | Per-backend 5xx, latency, request IDs, capacity |
| DNS/CDN override | TTL, provider record version, client caches, auth/zone | A/AAAA selected IP, TLS/HTTP response across zones |
| Traffic mirror | Source interfaces, mirror session ID, capture destination | Mirror session absent, data pipeline stopped, artifacts secured |
| IAM/access grant | Temporary principal/role, expiry, affected automation | Authorization tests, audit trail, no lingering privileged access |

### 11.3. Không xóa ngay thay đổi có thể đã trở thành remediation

Ví dụ incident do backend B lỗi, NetworkOps đã drain B khỏi LB qua change chính thức. Nếu đầu giờ điều tra cũng từng gắn “debug” label cho B, cleanup không được restore nguyên target group membership trước incident vì điều đó đưa B đang lỗi trở lại pool. Tách **debug traffic-steering rule** (có thể xóa) và **remediation drain/health policy** (cần giữ).

### 11.4. IaC/GitOps reconciliation và cấu hình tạm

~~~text
Approved IaC version N      : desired state A
Temporary manual override X : observed state A+X
Approved fix commit N+1     : desired state A+R
Cleanup should converge to  : A+R (not A, not A+X+R)
~~~

Khi controller nhận state mới, có thể cần vài phút để reconcile; chỉ kiểm một lần ngay sau delete chưa đủ. Ghi commit/change ID, effective resource version, reconciliation status và alert nếu temporary object tái xuất hiện. Nếu một overlay diagnostic đang nằm trong repo, xoá đúng overlay qua code review; không chỉ click delete trên resource vì GitOps sẽ tạo lại.

### 11.5. Vấn đề thay đổi đồng thời

Trong incident dài, nhiều nhóm có thể chỉnh cùng security group/NAT/LB. Trước khi revert một field, kiểm resource version/etag/change history và xác minh không ghi đè thay đổi sau đó của team khác. Cách phục hồi “import toàn bộ snapshot trước T0” dễ gây **lost update**. Khi không có stable ID hoặc authoritative desired state, dừng và phối hợp owner thay vì gỡ theo suy đoán.

## 12. Thu dọn dữ liệu chẩn đoán: giữ evidence, không giữ rủi ro

### 12.1. Bốn nhóm artifact khác nhau

| Artifact | Có thể chứa | Quyết định cuối incident |
| --- | --- | --- |
| Raw PCAP/ETL/JFR | Hostnames, IP, metadata, payload, certificate details | Evidence store hạn chế, retention/ACL |
| Parsed logs/trace exports | Request IDs, route, user/session metadata, errors | Redact, index phù hợp, retention |
| Working copies/temp outputs | Duplicate captures, console dumps, downloaded files | Xác nhận đã lưu bản cần thiết, xử lý theo policy |
| Derived incident report | Tóm tắt/số liệu/causal graph và dẫn chiếu | Giữ kèm change/incident record, không nhúng secrets |

Không xóa raw evidence chỉ vì đã tạo pcap summary: có thể cần kiểm lại packet drop reason, original timestamps, snaplen, TLS metadata hoặc hash verification. Ngược lại, không giữ mọi working copy vô thời hạn vì đó là bề mặt rò rỉ dữ liệu.

### 12.2. Chuyển chứng cứ: thứ tự đúng

1. Dừng **đúng capture session** và để file flush.
2. Ghi file path, host/container, thời điểm, owner, capture command/filter, clock offset và phiên bản công cụ nếu có.
3. Áp dụng storage hạn chế quyền ngay từ đầu; không lưu raw payload ở thư mục public/share.
4. Xác nhận file/size/metadata; tính cryptographic hash nếu quy trình audit yêu cầu.
5. Copy/chuyển vào incident evidence repository có ACL và retention; kiểm integrity của bản đến.
6. Chỉ sau khi nơi lưu đã xác minh và không có legal hold mới xử lý working copies theo policy.
7. Cập nhật ledger: `capture_stopped`, `artifact_verified`, `destination` (không phải secret URL), `retention_owner`.

### 12.3. Hash file chứng cứ

Linux:

~~~bash
# Read-only; chỉ với file được phép truy cập.
sha256sum -- /var/tmp/incident-007.pcap
stat -- /var/tmp/incident-007.pcap
~~~

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "C:\Diagnostics\incident-007.etl"
Get-Item -LiteralPath "C:\Diagnostics\incident-007.etl" |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

Hash dùng để kiểm **nội dung file có giống nhau** tại hai nơi, không chứng minh bản capture đúng interface hay không bị mất packet khi thu. Hash có thể thay nếu bạn chuyển đổi ETL→PCAPNG hoặc redact/normalize nội dung; phải giữ hash của raw và derived artifacts riêng.

### 12.4. Chain of custody trong incident có dữ liệu nhạy cảm

Ghi ai tạo file, ở đâu/khi nào, hash, ai đã đọc/copy, transformations nào đã thực hiện, version của parser, nơi lưu và thời hạn. Khi chia sẻ sang vendor, chỉ gửi dữ liệu cần thiết sau khi đánh giá quyền, NDA/contract và nội dung chứa credentials/PII. Đừng bỏ nguyên raw payload/headers vào email, chat hoặc ticket không được phân quyền.

### 12.5. Xóa bản tạm không đồng nghĩa xóa dữ liệu khỏi mọi bản sao

Việc dùng `rm`/`Remove-Item` có thể xóa directory entry nhưng không đảm bảo secure erase trên SSD, copy-on-write FS, snapshots hoặc cloud object versions. Với dữ liệu đặc biệt nhạy cảm, thực hiện retention/deletion theo storage/security policy, key management và legal hold; không tuyên bố dữ liệu “đã được hủy an toàn” chỉ vì lệnh delete trả 0.

### 12.6. Đừng giữ credentials trong script chẩn đoán

Debug scripts có thể ghi token trong command line, shell history, environment, packet payload, proxy logs hoặc temporary files. Xác minh những nơi đã được phép xem, redact và revoke/rotate credentials qua security owner nếu có lộ thực sự. Không in toàn bộ `env` hoặc `Get-ChildItem Env:` vào báo cáo để “chứng minh đã dọn”.

### 12.7. Snapshot trạng thái và artifact versioning

Giữ `before`, `during` và `after` config snapshots khi được phép, nhưng phân loại: raw output có thể tiết lộ IP, firewall policy, security group IDs. Không để file `rules.before` trong user home/public repository. Bản `after` phải phản ánh **desired state mới** (có remediation R), không nhất thiết trùng từng byte với `before`.

## 13. Xác minh sau thu dọn: test đúng tầng, đúng đường và đúng rủi ro

### 13.1. Năm nhóm kiểm tra bắt buộc

| Nhóm | Câu hỏi sau cleanup | Nguồn chứng cứ |
| --- | --- | --- |
| **Chức năng** | DNS, route, TCP, TLS, HTTP/gRPC theo production path còn đúng không? | Client/app probe, request/trace IDs, logs |
| **Bảo mật** | Cổng debug, temporary allow, credentials/role, tunnels đã đóng chưa? | Firewall policy, port state, IAM audit |
| **Hiệu năng** | Latency/error/CPU/memory/disk/queue có về giới hạn chấp nhận không? | Metrics time series, controlled comparison |
| **Khả năng quan sát** | Monitoring/audit tiêu chuẩn vẫn hoạt động? Debug verbosity đã hạ? | Log rates, trace sampling, alerts, collector metrics |
| **Desired state** | Controller/IaC tái tạo resource tạm không? Remediation có còn hiệu lực? | GitOps status, config versions, effective state |

Một HTTP 200 đơn lẻ chỉ kiểm một endpoint tại một thời điểm. Nếu mới gỡ temporary allow rule, cần kiểm đúng request path sau thu dọn (từ client/zone dùng rule đó), đồng thời security-negative test theo quyền. Nếu vừa gỡ verbose logs, log volume giảm nhưng alerting/audit events phải vẫn có.

### 13.2. Xác minh DNS/IP/routing ở đúng nơi

~~~bash
# Read-only, chạy trong đúng namespace/host được phép.
date -u +%FT%TZ
getent ahosts api.example.com
ip route get 198.51.100.20
ss -tnp 'dport = :443'
~~~

`getent`/`ip route get` có thể khác resolver cache hoặc route của application socket; nếu production client dùng proxy hoặc HTTP/2 connection reuse, phải bổ sung client-side logs/metrics từ process thật. Nếu DNS response có nhiều A/AAAA, ghi actual selected IP và IP family chứ không chỉ một địa chỉ từ `dig` sau incident.

### 13.3. TCP/TLS/HTTP: không dùng test thấp tầng để tuyên bố test cao tầng

~~~bash
# Ví dụ health GET đọc-only đã được owner cho phép.
curl --connect-timeout 3 --max-time 10 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health

# Nếu nghi TLS certificate/SNI và endpoint đã được cấp quyền:
openssl s_client -connect 198.51.100.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com
~~~

`curl` không mặc định fail exit code chỉ vì HTTP 503; phải đọc cả code, exit status và timings. `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là **mốc tích lũy tính từ lúc transfer bắt đầu** theo semantics curl, không phải durations độc lập để cộng lại. `openssl s_client` dùng TLS policy/trust của công cụ và options; không thay thế client JVM JSSE truststore hoặc backend mTLS config. Không dùng `curl -k`, tắt hostname verification hoặc thay production proxy route chỉ để test đạt.

### 13.4. Nếu remediation ảnh hưởng gRPC/HTTP2/QUIC

Một HTTP/1.1 GET /health trả 200 không xác nhận gRPC channel qua HTTP/2 hoặc HTTP/3/QUIC đã tốt. Với gRPC, dùng health service/method được phép, đúng authority/SNI, authentication, deadline và transport stack; đọc server/client gRPC status và trace. Với QUIC, kiểm negotiated protocol và UDP path/connection state, không dùng TCP-only probe để tuyên bố UDP đã phục hồi.

### 13.5. Cặp kiểm nghiệm trước/sau có kiểm soát

~~~text
T0 before cleanup:
  source=pod-A / zone-1 / same client library
  target=api.example.com:443 / selected IP / protocol=HTTP2
  method=GET /health (approved)
  status=200; p95=120ms; error-rate=0.2% [5m]
  debug tracing=ON; debug listener=127.0.0.1:5005

T1 after cleanup:
  source=pod-A / zone-1 / same client library
  target=api.example.com:443 / selected IP / protocol=HTTP2
  method=GET /health (approved)
  status=200; p95=117ms; error-rate=0.2% [5m]
  debug tracing=OFF; debug listener=absent

Quality:
  compare same traffic volume, scrape coverage, clock/time windows
  verify security rule absent and permanent fix remains
~~~

Đây là minh họa, không phải metric thật. Nếu deployment/traffic load hoặc zone thay đổi giữa T0 và T1, không được nói “cleanup khiến p95 cải thiện” từ hai số đơn lẻ. Đặc biệt, p95 trong histogram phải được tính đúng cho population chung; không lấy trung bình các p95 per-pod.

### 13.6. Security validation gồm thử phủ định có cấp quyền

Sau khi gỡ temporary allow rule hoặc debug port, có hai hướng: **positive test** đảm bảo luồng cần thiết vẫn được phép; **negative test** đảm bảo luồng không còn được phép theo policy. Negative testing chỉ thực hiện từ client/namespace/identity được security owner cấp quyền, với endpoint/port cụ thể và giới hạn số thử; không thực hiện port scanning toàn mạng. Nếu một connection bị refused hoặc timeout, chưa đủ để nói firewall deny: có thể listener không tồn tại, route sai hoặc tool filter khác.

### 13.7. So với SLO/error budget và cửa sổ soak

Một phép thử sau cleanup thành công ngay lập tức có thể che lỗi chỉ xuất hiện khi connection idle quá 15 phút, NAT state timeout, route controller reconcile hoặc certificate rotation. Chọn **observation/soak window** dựa vào cơ chế lỗi và cadence của hệ thống: ví dụ theo dõi qua ít nhất một reconciliation cycle, một scrape/rate window đủ mẫu hoặc một chu kỳ idle có liên quan, nếu quy trình và rủi ro cho phép. Không tự tăng traffic chỉ để “đủ mẫu”; dùng logs/metrics passive khi có thể.

### 13.8. Nếu validation thất bại

Đừng nối thêm nhiều thay đổi tạm để che triệu chứng. Dừng cleanup tiếp theo; ghi **entry nào vừa thay**, thời điểm, exact diff, lỗi DNS/TCP/TLS/HTTP, relevant logs và khả năng ảnh hưởng. Xác minh phương án rollback của **cleanup entry đó** với owner; không tự khôi phục mọi debug changes/phiên capture. Sau khi phục hồi, thực hiện root cause analysis của cleanup failure và cập nhật ledger.

## 14. Khi nào một entry được đánh dấu VERIFIED?

### 14.1. Quy trình trạng thái

~~~text
REGISTERED
    |
    v
ACTIVE_DIAGNOSTIC
    |
    +-----------> RETAINED_APPROVED (converted to permanent fix)
    |
    +-----------> BLOCKED (owner/state/conflict not resolved)
    |
    v
CLEANUP_APPROVED
    |
    v
ACTION_APPLIED
    |
    v
POST_CHECKS
    |
    +-----------> FAILED_VALIDATION -> owner-led recovery
    |
    v
VERIFIED
~~~

`VERIFIED` phải có evidence: **không còn trạng thái tạm đang tác động**, **post-checks đạt** và **evidence/retention đã bàn giao**. `RETAINED_APPROVED` phải có owner/change ID/expiry hoặc permanent source-of-truth, không phải mục lỏng lẻo bị bỏ quên. `BLOCKED` có owner, lý do và thời hạn quyết định; không đánh dấu incident “dọn sạch hoàn toàn” khi còn blocker bảo mật quan trọng.

### 14.2. Ma trận mức độ ưu tiên

| Rủi ro còn lại | Ví dụ | Hành động hợp lý |
| --- | --- | --- |
| **Critical security exposure** | Debug listener lộ public interface, temporary unrestricted ingress | Escalate security/incident owner ngay, đóng theo emergency approved process |
| **High service instability** | `tc netem` đang inject loss, route override còn gây timeout | Điều phối change nhanh có rollback và monitoring |
| **Moderate resource/privacy** | Capture/verbose logs còn ghi payload vào disk | Stop session, bảo vệ artifact, kiểm disk/retention |
| **Low residual metadata** | Ephemeral container entry dừng nhưng pod vẫn sống | Ghi nhận, theo pod lifecycle; không restart để “đẹp” |
| **Evidence retention** | PCAP đã checksum trong kho an toàn | Giữ theo retention/legal hold, kiểm quyền |

### 14.3. Cân đối tốc độ và bằng chứng

Khi debug listener bị expose, không trì hoãn hành động an toàn chỉ để hoàn thiện mọi PCAP. Ngược lại, khi capture sắp dừng và không có nguy cơ trực tiếp, xác minh raw evidence/flush trước khi xóa working copy. Ưu tiên theo risk assessment của owner và chính sách tổ chức, không theo thứ tự lệnh trong tài liệu một cách máy móc.

### 14.4. Loại artifact không có hành động “xóa”

Một lệnh `dig`/`ss` đã kết thúc thì thường không có configuration state cần revert; ghi `NO_PERSISTENT_CHANGE` nếu cần. Một ephemeral container entry trong Kubernetes không xóa riêng, chỉ ghi trạng thái process/inactive và để metadata theo pod lifecycle. Một thay đổi chính thức đã merge vào IaC phải giữ, không gọi là “cleanup failed” vì nó còn tồn tại.

## 15. Mười hai tình huống thực hành thu dọn sau điều tra mạng

Các tình huống sau là **mô phỏng**. Mỗi ca được tổ chức theo bốn phần: **đã thêm gì**, **rủi ro và xung đột**, **cách xử lý theo quyền**, **xác minh sau thu dọn**. Không có ví dụ nào cấp quyền để xóa trên một hệ thống thật.

### Tình huống A — Capture `tcpdump` vẫn chạy trên host sau khi sửa lỗi

**Đã thêm:** Người trực ca khởi chạy `tcpdump -i eth0` ghi gói trong 3 giờ để tìm TCP retransmission, file PCAP tăng nhanh. Ứng dụng đã khắc phục bằng cấu hình backend đúng, nhưng disk còn ít dung lượng.

**Rủi ro:** Disk đầy gây lỗi log/app; capture có plaintext nội bộ, địa chỉ IP và DNS metadata. Lệnh `pkill tcpdump` có thể dừng cả capture của NetworkOps đang xử lý sự cố khác.

**Xử lý:** Tìm entry ledger, exact PID, start time, file path, command/filter, owner. Dừng gracefully **chính** phiên được giao; chờ file flush và thống kê capture. Tính hash, chuyển artifact vào kho hạn chế theo retention, xác minh nơi đến và giải quyết working copy theo policy.

**Xác minh:** Process của incident không còn, file sizes không tăng, disk I/O/CPU trở về baseline, ứng dụng vẫn đáp ứng, evidence hash/copy khớp. **Không đánh dấu VERIFIED** nếu file còn được ghi hoặc không biết process nào sở hữu.

### Tình huống B — `pktmon` filters còn tồn tại trên Windows server chia sẻ

**Đã thêm:** Kỹ sư bật Packet Monitor để quan sát WFP drop trên Windows. Sau khi `pktmon stop`, `pktmon filter list` vẫn hiển thị filter IP/port.

**Rủi ro:** Các filters có thể thuộc phiên chẩn đoán khác hoặc được tool monitor sử dụng; `pktmon filter remove` có thể xóa toàn bộ theo build. ETL chưa được export/giữ evidence.

**Xử lý:** Kiểm `pktmon help filter` trên đúng host, ghi filter list, session owner, incident scope; xác minh filter nào **đích xác** được thêm và không có user khác. Chỉ sau phê duyệt mới loại mục tạm theo cú pháp của build/owner. Giữ ETL gốc nếu cần component/drop reasons.

**Xác minh:** Chỉ filter của incident được dọn; các filters dùng chung giữ nguyên, tool không còn capture, ETL evidence và incident record đầy đủ. Nếu không phân định ownership, đánh `BLOCKED` thay vì “dọn sạch” cưỡng bức.

### Tình huống C — Temporary firewall allow rule đã bị sửa bởi NetworkOps

**Đã thêm:** Một rule cho phép nguồn diagnostic tới port 8443 đã được tạo trên gateway. Trong khi điều tra, NetworkOps điều chỉnh điều kiện của rule để hỗ trợ remediation chính thức cho service khác.

**Rủi ro:** Snapshot cũ không còn phản ánh desired state; remove theo line number/handle cũ có thể xóa rule mới được phê duyệt hoặc phá bảo mật.

**Xử lý:** So current rule ID/conditions với change history và owner, xác định phần temporary nào còn tồn tại. Nếu rule đã được chính thức hóa, ghi `RETAINED_APPROVED` và change ID. Nếu còn phần debug exposure, yêu cầu NetworkOps remove **đúng điều kiện/entry** qua config owner, không flush chain.

**Xác minh:** Allowed production flows còn hoạt động; nguồn diagnostic không còn quyền quá rộng; firewall logs/effective policy khớp desired state; version mới không bị GitOps/automation đảo.

### Tình huống D — Kubernetes ephemeral container vẫn hiện trong PodSpec

**Đã thêm:** `kubectl debug` thêm ephemeral container vào production pod để kiểm `tcpdump`. Debug process đã kết thúc, nhưng `kubectl describe pod` còn hiển thị container entry.

**Rủi ro:** Nhóm nghĩ phải delete pod/restart Deployment ngay để xóa metadata, gây gián đoạn không cần thiết.

**Xử lý:** Xác nhận debug process đã exit, không còn listener/capture đang hoạt động; bảo quản logs/pcap đã thu; ghi lại ephemeral container presence như residual metadata và xem pod lifecycle theo platform owner. Kubernetes thông thường không cho remove riêng ephemeral container khỏi pod.

**Xác minh:** Production application containers vẫn healthy, không có debug process/privilege session hoạt động; metadata được ghi nhận và sẽ biến mất khi pod hết lifecycle tự nhiên hoặc rollout đã được phê duyệt. Không xóa pod chỉ để clean spec.

### Tình huống E — Debug pod chứa capture chưa được export

**Đã thêm:** Một pod `net-debug-inc-007` có `tcpdump` và file `/tmp/flows.pcap` trong ephemeral filesystem.

**Rủi ro:** Nếu xóa pod trước khi chuyển bằng chứng, data và timestamps mất; nếu để pod sống vô hạn, có thể còn đặc quyền/network access.

**Xử lý:** Ghi UID/owner/namespace, stop capture, chuyển file theo approved mechanism, hash/copy verification, redaction và retention. Xác minh pod không còn có vai trò trong incident trước khi owner xóa đúng resource; không dùng delete-all theo label mơ hồ.

**Xác minh:** Evidence repository có bản cần thiết, pod UID đúng đã được xóa theo change, không còn Service/RBAC/resource tạm liên quan, monitoring production không bị ảnh hưởng.

### Tình huống F — `kubectl port-forward` để lại cổng local

**Đã thêm:** Một operator mở `kubectl port-forward svc/api 8443:443` trong terminal multiplexer, sau đó đóng tab nhưng session vẫn chạy.

**Rủi ro:** Local listener có thể cho phép một người trên host truy cập API hoặc làm lộ data nếu bind khác loopback; access path không nằm trong audit của production gateway.

**Xử lý:** Xác minh exact command, PID/start time, local bind address và port, Kubernetes context, owner. Dừng đúng process/session hoặc launcher để không tái khởi động. Không kill mọi `kubectl` processes hay delete Kubernetes Service.

**Xác minh:** Listener tạm biến mất, không còn tunnel session, Kubernetes API/auth logs không còn forwarding từ phiên ấy, service production qua ingress/LB vẫn hoạt động đúng.

### Tình huống G — Java TLS debug flag còn trong Deployment

**Đã thêm:** Để chẩn đoán PKIX, team bật `-Djavax.net.debug=ssl,handshake` trong JVM args của một canary. TLS issue đã được sửa bằng truststore chính thức.

**Rủi ro:** Log TLS verbose rất lớn, chứa certificate/hostname metadata; thay JVM args cần rollout. Khôi phục **toàn bộ** old Deployment spec sẽ vô tình xóa truststore remediation.

**Xử lý:** So desired manifest/commit hiện tại, bỏ **chính debug flag** bằng approved deploy; giữ truststore fix. Kiểm số replica/capacity, rollout health, listener/service readiness và log visibility.

**Xác minh:** JVM mới không còn debug flag, production TLS handshake vẫn thành công, JSSE error rate không tăng, log throughput/disk về baseline; truststore remediation vẫn đúng.

### Tình huống H — `tc netem` giả lập 5% loss nhưng qdisc root là production QoS

**Đã thêm:** Kỹ sư dùng `tc` trên NIC lab để mô phỏng packet loss; sau đó ứng dụng chuyển sang môi trường production cùng host, netem vẫn còn trong qdisc tree.

**Rủi ro:** `tc qdisc del dev eth0 root` sẽ xóa cả cấu hình QoS/shaping có trước, làm thay đổi throughput và queue priorities.

**Xử lý:** Network owner đối chiếu full qdisc/class/filter tree hiện tại với baseline và authorized changes, xác định handle/parent của netem diagnostic. Thu dọn đúng component mà không làm mất production qdisc khác; nếu thiếu baseline, dừng để reconstruct state cùng owner.

**Xác minh:** `tc qdisc show`/`class/filter` phản ánh desired tree, packet loss injected không còn, p95 latency/throughput và interface counters ổn định; security/QoS policies vẫn có.

### Tình huống I — DNS hosts override bị bỏ lại và gây kết quả “ổn định giả”

**Đã thêm:** Trong incident, operator thêm `api.example.com 198.51.100.20` vào hosts file của một debug container để bỏ qua DNS.

**Rủi ro:** Test sau incident vẫn ép vào IP cũ trong khi DNS chính thức đã trỏ IP mới; app/curl test có thể luôn 200 từ node cũ hoặc timeout sau khi backend bị thay.

**Xử lý:** Xác minh exact override và source (hosts file, init container, ConfigMap, environment), owner và thời điểm; trả nguồn resolution về desired configuration, không ghi đè toàn bộ `/etc/hosts` hoặc `resolv.conf` nếu do Kubernetes/system quản lý.

**Xác minh:** Resolver từ đúng pod/process trả A/AAAA theo policy và app thực dùng IP/route đúng; DNS/TCP/TLS/HTTP tests trên route production đạt. Nếu JVM đã cache/giữ pooled socket, ghi rằng kết quả `getent` chưa chứng minh JVM đã cập nhật.

### Tình huống J — Cloud Security Group tạm đã được khai báo trong IaC

**Đã thêm:** Một ingress SG rule cho source IP của bastion được tạo thủ công; sau đó engineer thêm cùng rule vào một IaC branch và merge để test debug.

**Rủi ro:** Xóa rule qua console sẽ chỉ tạm thời vì IaC recreate; giữ luôn rule là quyền truy cập không cần thiết. Phục hồi full old policy lại xóa một fix security chính thức khác.

**Xử lý:** Security/IaC owner xác minh rule ID, branch/commit và source-of-truth, tạo change để loại **chính debug rule** khỏi desired state. Đợi reconciliation/convergence và kiểm effective permissions theo tổ chức.

**Xác minh:** Rule không còn trong IaC và resource sau reconcile, không tự tái sinh, production allowed paths còn; negative security test được thực hiện từ nguồn được cấp quyền, không port scan vô tổ chức.

### Tình huống K — NAT/route fix chính thức bị hiểu nhầm là cấu hình tạm

**Đã thêm:** Trong incident, temporary static route để kiểm return path; sau đó NetworkOps phê duyệt route tương đương làm remediation và cập nhật cấu hình router.

**Rủi ro:** Người trực ca nhìn ledger cũ và xóa route, khiến SYN-ACK không quay về client dù source-of-truth mới yêu cầu route đó.

**Xử lý:** Phân biệt route **testing override** có owner/TTL và route **approved permanent** theo destination/prefix/table/metric/next-hop. Khi route đã được promote, không remove. Nếu còn duplicated temporary route entry ở bảng khác, NetworkOps đánh giá loại đúng duplicate.

**Xác minh:** Routing convergence, return-path capture, TCP handshake/HTTP error rate và approved config khớp nhau; không tạo ECMP rehash bất ngờ hoặc mất asymmetric state.

### Tình huống L — Packet capture đã dừng nhưng raw PCAP còn chia sẻ công khai

**Đã thêm:** Trace trên TLS termination host chứa một số HTTP headers nhạy cảm; operator gửi file raw vào thư mục dùng chung để tiện hỗ trợ.

**Rủi ro:** Không có active capture nhưng data-at-rest bị lộ. Việc xóa file khỏi thư mục không đảm bảo không có bản sao/snapshot, và có thể làm mất forensic evidence nếu chưa lưu đúng nơi.

**Xử lý:** Phối hợp security/privacy owner: hạn chế quyền ngay, xác định phạm vi truy cập, lưu bản đúng vào restricted evidence store kèm hash/chain of custody, redaction theo policy, xử lý bản copy/retention và đánh giá rotation credentials nếu có exposure.

**Xác minh:** Bằng chứng còn tại approved location, quyền truy cập đã hạn chế, hành động xử lý bản sao có audit, logs/captures không tiếp tục sinh bản nhạy cảm. Báo cáo không tuyên bố “securely deleted” nếu chưa theo quy trình kỹ thuật/policy thực tế.

### 15.1. Điểm học chung của 12 tình huống

“Thu dọn” không phải thao tác đối xứng cơ học với mọi lệnh đã chạy. Khi có thay đổi đồng thời, stateful resources, controller, peer policy và evidence retention, phải điều tra **ai sở hữu trạng thái hiện tại** và **điều gì đã được chính thức hóa**. Một entry không thể an toàn remove phải có blocker/owner và deadline, không được xử lý bằng lệnh xóa đại trà.

## 16. Ba mươi sai lầm thường gặp khi thu dọn chẩn đoán

1. **Coi HTTP 200 là hết việc.** Debug listener/capture/rule có thể còn.
2. **Xóa mọi thứ “mới hơn incident”.** Các thay đổi remediation đã phê duyệt có thể xảy ra cùng thời gian.
3. **Rollback toàn bộ snapshot trước T0.** Có thể phục hồi root cause cũ và xóa bản sửa R.
4. **Không giữ diagnostic change ledger.** Không biết PID, rule handle, namespace và owner.
5. **Xóa theo tên process** như `java`, `ssh` hoặc `tcpdump`. Dễ dừng service/phiên của người khác.
6. **Dùng SIGKILL trước khi capture flush.** Có thể mất packet/file metadata cần phân tích.
7. **Coi capture tự timeout là đã stop hoàn toàn.** Child process/launcher có thể còn.
8. **Xóa PCAP/ETL trước khi kiểm bản lưu.** Mất forensic evidence.
9. **Chỉ convert ETL thành PCAPNG rồi xóa bản gốc pktmon.** Có thể mất component/drop metadata.
10. **Xóa toàn bộ pktmon filters vì thấy `filter list` còn dữ liệu.** Phá session của owner khác.
11. **Stop ETW/netsh trace không biết shared session owner.** Mất monitoring khác.
12. **Không xem capture loss/clock/time window.** Evidence có thể không đầy đủ.
13. **Để raw PCAP trong public folder hoặc issue tracker.** Tiết lộ credentials/topology.
14. **Tin rằng `rm` bảo đảm secure erase.** SSD/snapshot/versioning có thể còn data.
15. **Đóng local port-forward nhưng launcher tự restart.** Cần kiểm scheduler/multiplexer.
16. **Xóa Kubernetes Service khi chỉ có port-forward.** Port-forward không đồng nghĩa Service tạm.
17. **Xóa production pod để loại ephemeral container entry.** Gây outage không cần thiết.
18. **Xóa debug pod trước khi lấy PCAP trong ephemeral filesystem.** Evidence bị mất.
19. **Xóa Resource theo broad label** như `app=debug`. Dễ xóa tài nguyên của nhóm khác.
20. **Đổi effective policy bằng cách flush `iptables`/`nft`.** Mất security/NAT/forwarding.
21. **Xóa root qdisc khi chỉ thêm `netem`.** Có thể mất QoS production.
22. **Xóa toàn bộ `conntrack` để “dọn NAT state”.** Cắt sessions đang hoạt động.
23. **Sửa `/etc/resolv.conf` trực tiếp trên container managed.** Có thể phá service discovery.
24. **Đặt tất cả logs về ERROR hoặc tắt audit logs.** Mất observability/security baseline.
25. **Không kiểm JFR/BPF/program lifecycle.** Một số hooks tiếp tục chạy hoặc thuộc dataplane.
26. **Không kiểm IaC/GitOps source-of-truth.** Debug config bị recreate sau cleanup.
27. **Chỉ kiểm tên rule, không kiểm source/destination/filter policy.** Có thể xóa nhầm.
28. **Dựa vào một curl localhost để xác minh production path.** Bỏ qua proxy/NAT/TLS/route thực.
29. **Không có negative security test hoặc post-change soak phù hợp.** Exposure/failover vấn đề có thể còn.
30. **Đánh dấu VERIFIED chỉ vì remove command trả 0.** Thiếu evidence, desired-state và security/functionality checks.

## 17. Tám bài thực hành: hoàn tất incident mà không làm hỏng bản sửa lỗi

Các bài thực hành được thiết kế cho **lab, cấu hình mô phỏng hoặc snapshot đã được cấp quyền**. Những bài yêu cầu thay đổi firewall/route/resource phải do giảng viên tạo sandbox riêng; trên production, học viên chỉ dùng commands đọc-only và thiết kế change request, không tự áp dụng lệnh xóa.

### Lab 1 — Lập sổ đăng ký đầy đủ sau một incident

**Đầu vào giả định:**

~~~text
INC-007 solved 03:05 UTC:
  - tcpdump on host-A: PID 4812, output /tmp/inc007.pcap
  - port-forward process on laptop-B: PID 7412, local 127.0.0.1:8443
  - debug pod diag-inc007 in namespace diagnostics
  - temporary firewall allow rule on gateway, ID fw-008
  - approved permanent backend TLS truststore fix, change CHG-501
  - JVM debug flag on canary-2
  - central logs and trace exports in restricted store
~~~

**Yêu cầu:**

1. Phân loại từng mục: stop/remove/revert/retain-approved/retain-evidence.
2. Viết ledger cho mỗi mục: owner, current state, before_state_ref, cleanup method, risk, validation.
3. Chỉ ra thành phần **không được xóa**: truststore fix `CHG-501` và evidence theo retention.
4. Đặt ít nhất hai blocker hợp lý khi chưa biết owner của `fw-008` hoặc file PCAP chưa được verify.

**Gợi ý đáp án:** Capture cần stop rồi giữ PCAP trong kho; port-forward stop đúng process; debug pod chỉ remove sau evidence; firewall rule cần owner; JVM flag cần rollout đúng canary; truststore fix giữ và monitor.

**Tiêu chí đạt:** Không có mục nào bị “xóa tất cả” hoặc revert cả deployment spec; trạng thái cuối của từng entry có evidence path.

### Lab 2 — Thu dọn `tcpdump` và kiểm hash (lab Linux riêng)

Giảng viên cung cấp một PCAP mô phỏng, một process capture chỉ thuộc lab và thư mục lưu evidence có ACL.

1. Kiểm PID/start time/command/filter, file path và quyền sở hữu.
2. Dừng graceful đúng capture process theo quy trình lab.
3. Kiểm capture counters, file size/mtime; tính `sha256sum`.
4. Copy sang evidence store lab, tính hash nơi đến và so với nguồn.
5. Chỉ xử lý working copy sau khi xác nhận retention và không có data cần bảo toàn.
6. Kiểm không còn capture của lab, disk growth dừng, health GET endpoint không lỗi.

**Câu hỏi:** Nếu file output không đọc được sau khi SIGKILL, có thể tuyên bố capture hoàn tất không? Nếu PCAP converted có hash khác raw, có phải file hỏng không?

**Đáp án:** Không tuyên bố completed khi chưa verify; hash raw và converted khác là bình thường do transformation, cần giữ provenance của cả hai.

### Lab 3 — `pktmon` filter owner trên Windows

Giảng viên cung cấp:

~~~text
Windows host:
  filter A: incident INC-007, dst 198.51.100.20 port 443
  filter B: incident INC-008, DNS port 53
  pktmon ETL: INC-007 packet/drop evidence
  active capture: INC-008 (unknown to first operator)
~~~

**Yêu cầu:** Không chạy `pktmon stop`/`filter remove` trong bài. Viết quy trình xác nhận ownership, trạng thái filter/session, help của đúng Windows build, cách giữ ETL gốc và phối hợp với owner INC-008. Xác định điều kiện nào cho phép đánh dấu INC-007 cleanup `VERIFIED`.

**Đáp án định hướng:** Không được dừng session INC-008 hay xóa filter B; filter A chỉ remove khi phương thức và owner đã xác minh; ETL lưu có ACL.

### Lab 4 — Firewall và routing có change chồng chéo

**Đầu vào:**

~~~text
T0 approved:
  network policy A
T1 diagnostic:
  add temporary allow rule X
T2 remediation:
  add permanent route R and change rule Y
T3 current:
  A + X + R + Y
~~~

**Yêu cầu:**

1. Tính desired state sau cleanup: **A + R + Y**.
2. Mô tả vì sao restore snapshot T0 gây outage/đảo remediation.
3. Phân biệt rule ID/handle, owner và resource version trước thao tác.
4. Viết rollback cho cleanup X nếu production allowed traffic bất ngờ bị ảnh hưởng.
5. Thiết kế positive và negative policy tests, không chạy port scan.

**Tiêu chí đạt:** Không xóa R/Y, không dùng `iptables -F` hay `nft flush ruleset`, có change approval và post-checks.

### Lab 5 — Kubernetes ephemeral container so với debug pod

Giảng viên cung cấp metadata:

~~~text
Production pod orders-54:
  app container running
  ephemeral container diag-shell terminated

Debug pod diag-orders-54:
  running in namespace diagnostics
  PCAP saved only in its ephemeral filesystem

Temporary RBAC binding:
  diag-read-binding, owner still unknown
~~~

**Yêu cầu:**

1. Phân biệt lifecycle ephemeral container entry và debug pod độc lập.
2. Nêu vì sao **không xóa production pod** chỉ để xóa ephemeral container metadata.
3. Nêu thứ tự export/copy PCAP, verify, review RBAC, xóa đúng debug pod.
4. Tìm owner RBAC binding; nếu chưa rõ, giữ `BLOCKED` thay vì xóa theo tên.
5. Thiết kế xác minh app pods/service endpoints, debug privilege và audit.

**Đáp án:** Ephemeral entry không remove riêng; debug pod có thể xóa theo UID sau bàn giao PCAP; RBAC không xóa không biết owner; production app vẫn healthy.

### Lab 6 — JVM debug flag và bản sửa truststore chính thức

Một canary pod có cả `-Djavax.net.debug=ssl,handshake` (diagnostic) và `javax.net.ssl.trustStore` trỏ đến truststore mới (approved remediation).

**Yêu cầu:**

1. Đề xuất diff manifest chỉ bỏ debug flag, giữ truststore và TLS verification.
2. Xác định owner, replica capacity, rollout strategy và khả năng drain.
3. Chỉ ra vì sao không chạy kill JVM hoặc restore toàn bộ pre-incident image.
4. Thiết kế post-check: handshake success, PKIX errors, log throughput, CPU/disk, JVM args trong pod mới.
5. Nếu HTTPS curl thành công mà Java lỗi, giải thích cần kiểm chính Java runtime/trust manager chứ không chỉ curl.

**Tiêu chí đạt:** Remediation TLS vẫn hoạt động, logging trả baseline, rollout không gây downtime.

### Lab 7 — Cloud SG/GitOps drift và cleanup sau reconcile

**Đầu vào:** SG rule tạm `sg-rule-diag-01` được tạo từ console; một IaC overlay cũng chứa rule đó. Sau console delete, rule tự xuất hiện lại.

**Yêu cầu:**

1. Phân tích vì sao controller recreate.
2. Tìm resource owner/source-of-truth, version/commit và change history.
3. Đề xuất code review remove đúng overlay/rule tạm, không restore toàn security group.
4. Kiểm effective access sau reconciliation và kiểm API functionality.
5. Thiết kế bảng audit `before/after/desired` và owner signs-off.

**Đáp án:** Console deletion không đủ; phải cập nhật IaC source và xác minh trạng thái đã converge, giữ những rules khác.

### Lab 8 — Xác minh sau cleanup và viết biên bản bàn giao

**Đầu vào mô phỏng:**

~~~text
Before cleanup:
  health requests: 1,000 in 5m, 4 errors
  p95 latency: 125 ms
  capture process: active
  debug port: listening
  approved TLS fix: enabled

After cleanup:
  health requests: 1,050 in 5m, 3 errors
  p95 latency: 123 ms
  capture process: absent
  debug port: absent
  approved TLS fix: enabled
  GitOps reconciliation: pending
~~~

**Yêu cầu:**

1. Tính error rate before = `4/1000 = 0,4%`, after = `3/1050 ≈ 0,286%`; không tuyên bố cải thiện nhân quả chỉ từ hai mẫu nhỏ.
2. Đánh dấu capture và debug port entry là verified **nếu** evidence/ACL/post-checks hoàn chỉnh.
3. Không đánh dấu whole-incident cleanup fully completed khi GitOps reconciliation chưa xác nhận.
4. Liệt kê missing security-negative test và công việc xác minh sau một reconciliation cycle.
5. Hoàn thiện report ở mục 19 với owner, blocker và next action.

**Tiêu chí đạt:** Học viên phân biệt **functional validation**, **cleanup state validation** và **security/desired-state validation**, không chỉ kiểm HTTP status.

### 17.1. Thang đánh giá chung

| Tiêu chí | Chưa đạt | Đạt |
| --- | --- | --- |
| Ownership | Xóa theo tên/port | ID/PID/UID/handle + owner + change reference |
| Bằng chứng | Xóa file ngay | Stop, flush, hash, restricted retention |
| Scope | Flush toàn bộ | Remove đúng can thiệp, không đụng remediation |
| Validation | Lệnh trả 0 | Kiểm effective state, functionality, security và metrics |
| Rủi ro | Không có rollback | Blast radius, stop condition, rollback và sign-off |
| Bàn giao | “Đã dọn” chung chung | Ledger từng mục, retained/blocked/verified rõ ràng |

## 18. Hai mươi lăm câu hỏi tự kiểm tra và đáp án

**Câu 1.** Thu dọn chẩn đoán khác rollback remediation như thế nào?

**Đáp án:** Thu dọn loại/khôi phục can thiệp chỉ phục vụ quan sát/thử nghiệm, còn remediation là thay đổi chính thức sửa root cause phải giữ. Rollback một thay đổi là quyết định riêng có approval; không tự rollback remediation khi dọn debug.

**Câu 2.** Vì sao API trả 200 chưa đủ để đóng cleanup?

**Đáp án:** Tunnel, debug port, capture, firewall allow tạm, verbose logging hoặc config drift có thể còn, gây rủi ro bảo mật/tài nguyên dù request thành công.

**Câu 3.** Diagnostic change ledger cần ghi những gì?

**Đáp án:** Incident/change ID, target/scope, owner, action, baseline, thời điểm, artifact, expiry, cleanup method, risk/rollback, status và post-validation evidence.

**Câu 4.** Khi nào không nên revert toàn bộ snapshot trước incident?

**Đáp án:** Khi remediation chính thức hoặc thay đổi được phê duyệt khác đã xảy ra sau snapshot; restore sẽ làm mất thay đổi đó hoặc tái hiện root cause.

**Câu 5.** Có được dùng `pkill -f tcpdump` để dừng tất cả captures không?

**Đáp án:** Không mặc định. Có thể dừng phiên của owner khác; xác minh PID/start time/command/session của đúng capture rồi dừng graceful.

**Câu 6.** Sau khi dừng `tcpdump`, có thể xóa ngay PCAP không?

**Đáp án:** Không. Cần xác nhận file đã flush, metadata/capture counters, hash/copy vào evidence store, retention/legal hold và quyền xử lý working copy.

**Câu 7.** `pktmon stop` có đồng nghĩa filters đã được xóa không?

**Đáp án:** Không. Session và cấu hình filter là các trạng thái khác nhau; kiểm help/filter list/owner. ETL evidence cũng vẫn cần bảo toàn.

**Câu 8.** Vì sao không xóa ETL gốc ngay khi đã xuất PCAPNG?

**Đáp án:** ETL có thể giữ metadata component/drop reason/event mà PCAPNG không biểu diễn đầy đủ; quy trình retention có thể cần bản gốc.

**Câu 9.** `kubectl port-forward` có tạo Service mới cần xóa không?

**Đáp án:** Không theo cách thông thường; port-forward là process/tunnel của client qua Kubernetes API. Cần đóng đúng session/local listener, không xóa Service production.

**Câu 10.** Có thể remove riêng một ephemeral container đã thêm vào PodSpec Kubernetes không?

**Đáp án:** Thông thường không; entry có thể còn đến hết lifecycle của pod. Không restart/delete production pod chỉ để xóa metadata, xác minh debug process inactive và ghi residual.

**Câu 11.** Nếu debug pod chứa PCAP duy nhất, thứ tự cleanup là gì?

**Đáp án:** Stop capture → copy/export evidence có kiểm soát → verify/hash/ACL → owner xác nhận pod không còn cần → xóa đúng UID/resource theo change.

**Câu 12.** Khi nào có thể đánh dấu một diagnostic firewall rule là `RETAINED_APPROVED`?

**Đáp án:** Khi nó đã được review/chính thức hóa với owner, change ID, source-of-truth, monitoring và phạm vi hợp lệ. “Để lại vì đang chạy tốt” chưa đủ.

**Câu 13.** Tại sao `iptables -F` và `nft flush ruleset` không phải cleanup an toàn?

**Đáp án:** Xóa nhiều rules/chains bao gồm security/NAT/Kubernetes dataplane, gây mất bảo mật hoặc outage. Cần remove đúng entry theo owner và desired state.

**Câu 14.** `tc qdisc del dev eth0 root` có thể xóa gì ngoài netem tạm?

**Đáp án:** Root qdisc/QoS/shaping và filters liên quan, kể cả phần production. Cần reconstruct cây qdisc/handles và chỉ remove đúng component.

**Câu 15.** Vì sao không xóa mọi BPF program khi ngừng bpftrace?

**Đáp án:** Một số programs là dataplane/monitoring/security (XDP/TC/CNI), có pinned links/maps hoặc owner khác. Phải xác minh ID/link/pin/attach point của diagnostic.

**Câu 16.** Vì sao đổi JVM args để bỏ `javax.net.debug` cần kế hoạch rollout?

**Đáp án:** Startup flags có thể cần restart/redeploy, ảnh hưởng capacity/connection draining; phải giữ truststore/TLS remediation và kiểm client behavior sau rollout.

**Câu 17.** `netsh winhttp show proxy` có chứng minh Java/browser đang dùng proxy đó không?

**Đáp án:** Không. WinHTTP settings khác Java ProxySelector, browser/PAC và application-specific proxy. Cần xác minh client thật.

**Câu 18.** Nếu SG rule bị recreate sau console delete, còn phải làm gì?

**Đáp án:** Kiểm IaC/GitOps/controller source-of-truth; remove đúng rule tạm qua approved change và xác minh sau reconciliation.

**Câu 19.** Vì sao phải xác minh security-negative test sau xóa temporary allow rule?

**Đáp án:** Đảm bảo đường truy cập tạm không còn được phép theo policy, trong khi production positive path vẫn hoạt động. Test phải có quyền và phạm vi hẹp.

**Câu 20.** PCAP hash có chứng minh capture không bị packet loss không?

**Đáp án:** Không. Hash chỉ chứng minh bytes file không đổi khi copy; capture quality cần counters, interface, snaplen và thời điểm.

**Câu 21.** Lệnh xóa file trả 0 có chứng minh secure erase trên SSD không?

**Đáp án:** Không. Snapshots, copy-on-write, cloud object versions và physical media semantics có thể giữ bytes; làm theo storage/privacy policy.

**Câu 22.** Khi nào cleanup phải dừng và báo `BLOCKED`?

**Đáp án:** Khi owner/ID/desired state không rõ, can thiệp bị thay đổi bởi team khác, thiếu rollback, chứng cứ chưa giữ hoặc thao tác có nguy cơ xóa remediation/production resource.

**Câu 23.** Vì sao HTTP/1.1 GET /health sau cleanup không xác nhận gRPC/QUIC production?

**Đáp án:** gRPC dùng HTTP/2/deadline/stream/backend semantics khác, QUIC chạy UDP; phải test/giám sát đúng protocol/path và identity.

**Câu 24.** Một entry có lệnh remove thành công nhưng log volume vẫn cao có được `VERIFIED` không?

**Đáp án:** Chưa, nếu diagnostic verbosity vẫn hoạt động hoặc collector queue/backlog chưa về baseline. Cần tìm owner/config/controller và kiểm metrics sau cleanup.

**Câu 25.** Ba điều kiện tối thiểu để kết thúc một mục cleanup là gì?

**Đáp án:** Can thiệp tạm đã ngừng/được remove đúng scope hoặc chính thức hóa; post-validation functionality/security/performance đạt; evidence/retention/owner/status đã được ghi và xác minh.

## 19. Mẫu biên bản thu dọn và xác minh sau incident

Biên bản dưới đây sử dụng cho một incident mạng đã có bước khắc phục, có thể copy vào hệ thống quản lý thay đổi. Không điền raw passwords, tokens, cookies, private keys, full system properties hoặc toàn bộ payload PCAP vào nội dung bàn giao.

~~~text
INCIDENT / CHANGE:
  Incident ID:
  Approved remediation change ID / owner:
  Cleanup ticket ID / operator / reviewer:
  Incident window UTC and last verification time:
  Environment / affected services / user impact:

CURRENT DESIRED STATE:
  Source-of-truth (IaC/manifest/config version):
  Permanent fix that MUST remain active:
  Production firewall/route/DNS/TLS/LB baseline:
  Pending concurrent changes and their owners:

DIAGNOSTIC LEDGER ENTRY [repeat per artifact]:
  Entry ID / type / target / namespace / resource UID:
  Exact process PID/start time or config rule handle:
  Original diagnostic purpose and event timestamps:
  Approved owner / permission / expiry:
  Before-state reference and current-state reference:
  Is it temporary, permanent fix, or evidence?
  Impact / security exposure / resource cost:
  Cleanup decision:
    STOP / REMOVE / REVERT / EXPIRE / RETAIN_APPROVED / BLOCKED
  Exact scope of intended cleanup:
  Rollback / stop condition / coordination:
  Action result and UTC timestamp:
  Independent post-state verification:
  Status:
    VERIFIED / RETAINED_APPROVED / BLOCKED / FAILED_VALIDATION

ARTIFACT CONTROL:
  Raw PCAP/ETL/JFR/log/trace filenames and host origin:
  Capture tool/version, interface, filter, snaplen, time window:
  Hash (SHA-256 if required), destination copy verified:
  Sensitive data classification, access policy:
  Retention/legal hold, deletion/rotation owner:
  Working copies remaining? Location, justification, expiry:

FUNCTIONAL VERIFICATION:
  Source client/pod/zone/process and actual network path:
  DNS answer/selected A-AAAA, route/proxy/NAT mapping:
  TCP handshake / TLS SNI/trust / HTTP or gRPC/QUIC result:
  Request IDs and timestamps, endpoint/method:
  Pre/post error rate, latency, capacity and sample sizes:
  Normal baseline logs/metrics/traces still present:

SECURITY / DRIFT VERIFICATION:
  Debug listeners/tunnels gone on intended endpoints:
  Temporary allow rules/network policy/RBAC absent or retained-approved:
  Production allowed path continues to work:
  Authorized negative test for temporary access path:
  GitOps/IaC controller reconciliation confirmed:
  Permanent remediation remains active:

RISKS AND OPEN ITEMS:
  Owner unknown / policy conflict / external dependency:
  Blocker severity, impact, owner and due date:
  Monitoring/soak window and alert threshold:
  Rollback capability, escalation route:
  Evidence references and sign-off:

FINAL STATUS:
  All critical temporary exposures resolved? YES/NO
  All entries accounted for? YES/NO
  Remaining retained-approved entries listed? YES/NO
  Blockers handed off with owner and due date? YES/NO
  Closure approved by incident/change/security owner:
~~~

### 19.1. Mẫu status ngắn gọn cho từng entry

| Entry | Quyết định | Trạng thái | Bằng chứng | Owner/bước kế tiếp |
| --- | --- | --- | --- | --- |
| DIAG-01: tcpdump | Stop + retain evidence | VERIFIED | PID absent, SHA256 verified, disk stable | SRE / archive until expiry |
| DIAG-02: debug tunnel | Stop session | VERIFIED | Listener absent, process stopped | Operator / no further action |
| DIAG-03: firewall allow | Remove pending | BLOCKED | Rule changed concurrently, ownership unresolved | NetworkOps / review change |
| DIAG-04: TLS trust fix | Retain | RETAINED_APPROVED | CHG-501, handshake verified | App owner / standard monitoring |
| DIAG-05: ephemeral container | No pod deletion | VERIFIED with residual metadata | Process exited, evidence copied | Platform / normal pod lifecycle |

Các trạng thái trên là **ví dụ giả định**. Đừng ghi `VERIFIED` cho DIAG-03 khi chưa giải quyết owner và policy. Một ticket có blocker quan trọng có thể cần tiếp tục mở hoặc escalation; không được che bằng câu “cleanup completed”.

### 19.2. Cách viết kết luận bảo toàn sự thật

**Mẫu tốt:**

> Đã dừng capture INC-007, xác minh PID/session không còn hoạt động; bản ETL/PCAP được lưu tại kho hạn chế với hash và retention theo chính sách. Temporary local port-forward đã đóng, listener 127.0.0.1:8443 không còn. Truststore remediation CHG-501 vẫn hoạt động; HTTP/TLS request từ cùng pod và metrics sau cleanup đạt. Firewall diagnostic rule DIAG-03 chưa gỡ vì state có thay đổi đồng thời; NetworkOps nhận owner, xác minh effective policy và đặt lịch xử lý. Vì vậy việc thu dọn **chưa hoàn tất toàn bộ**.

**Mẫu chưa đạt:**

> Network đã ổn. Xóa log, xóa hết rules và restart server cho sạch.

## 20. Quy trình quyết định nhanh: thu dọn mục nào trước?

### 20.1. Cây quyết định

~~~text
Find diagnostic artifact / config
              |
              v
Was it explicitly created for this incident?
       |                         |
       NO / UNKNOWN             YES
       |                         |
       v                         v
Owner review / BLOCKED      Is it still actively collecting,
                            exposing a port or changing traffic?
                                       |
                             +---------+----------+
                             |                    |
                            YES                  NO
                             |                    |
                             v                    v
                 Risk-based owner approval     Is it evidence or
                 + stop targeted session      approved remediation?
                             |                    |
                             v           +--------+---------+
                  Secure evidence first  |        |         |
                  if capture present     v        v         v
                                      Evidence  Permanent  Residual
                                        |       approved   metadata
                                        v          |         |
                                    Retention     Keep     Record only
                                        |          |         |
                                        +----------+---------+
                                                   |
                                                   v
                                     Verify current desired state
                                                   |
                                                   v
                              Validate function/security/performance/drift
                                                   |
                                    +--------------+-------------+
                                    |                            |
                                  PASS                          FAIL
                                    |                            |
                                    v                            v
                                VERIFIED              STOP cleanup / owner-led
                                                      rollback and investigation
~~~

Cây này không thay thế incident response policy. Nếu có **security exposure đang diễn ra**, ưu tiên escalation/containment theo quy trình được phê duyệt ngay cả khi các bước evidence copy chưa xong; lựa chọn phải được ghi lại.

### 20.2. Checklist vận hành trước khi thực thi

- [ ] Tôi đang làm **đúng một entry**, không phải “dọn cả host”.
- [ ] Tôi biết chính xác PID + start time, resource UID, rule ID/handle hoặc tracing session ID.
- [ ] Tôi xác minh owner và không có team khác đang dùng resource đó.
- [ ] Tôi có current desired state/approved baseline **sau remediation**.
- [ ] Tôi biết sự khác biệt giữa can thiệp tạm và bản sửa lỗi đã phê duyệt.
- [ ] Evidence đã được giữ hoặc có lý do chính sách cho thứ tự containment khác.
- [ ] Hành động thay đổi có phạm vi hẹp, quyền hợp lệ và không dùng global flush/reset.
- [ ] Có rollback/stop condition phù hợp nếu connectivity/security khác kỳ vọng.
- [ ] Có phép xác minh trực tiếp đúng target, network namespace, path và protocol.
- [ ] Có nơi ghi nhận kết quả, thời điểm UTC và sign-off.

### 20.3. Checklist sau mỗi thao tác

- [ ] Process/session/config tạm **thực sự** không còn hoạt động hoặc đã được retain-approved.
- [ ] Không vô tình dừng capture/debug của owner khác.
- [ ] Firewall/route/NAT/DNS/TLS/LB production path còn đúng.
- [ ] Không có port/tunnel/credential/privileged role tạm chưa xử lý.
- [ ] Normal audit logs, metrics, traces và alerts vẫn hoạt động.
- [ ] CPU/disk/network throughput/error rate không xấu đi do cleanup.
- [ ] Evidence/raw artifact vẫn truy cập được trong kho phù hợp, hash/retention đã ghi.
- [ ] IaC/GitOps/controller không tạo lại cấu hình tạm.
- [ ] Status của entry cập nhật với bằng chứng; blocker có owner và deadline.

### 20.4. Những câu cần trả lời trước khi đóng incident

**Câu thứ nhất:** Nếu có một sự cố tương tự xảy ra tuần tới, chúng ta có thể tái dựng timeline và quyết định dựa vào evidence đang giữ không? **Câu thứ hai:** Có còn đường truy cập, config override hoặc profiler/logging tạm nào thay đổi security/performance không? **Câu thứ ba:** Nếu controller hoặc máy restart, cấu hình còn khớp desired state mới với remediation hay không? **Câu thứ tư:** Người chịu trách nhiệm có thể xác minh các mục `VERIFIED` bằng đường dẫn evidence, thời điểm và phép thử cụ thể không?

Nếu bất kỳ câu nào chưa có câu trả lời đáng tin, đánh dấu pending/blocked và bàn giao cho owner; đừng dùng trạng thái “đã xong” như một cách che thiếu dữ kiện.

## 21. Kết luận: hoàn tất điều tra nghĩa là khôi phục khả năng vận hành có kiểm soát

Thu dọn không chỉ là đóng terminal hay xóa file. Sau khi dùng DNS/IP/routing/TCP/TLS/HTTP tools để khoanh vùng lỗi, cần **thu hồi đúng can thiệp tạm, giữ đủ bằng chứng và chứng minh hệ thống vẫn đạt chức năng lẫn chính sách an toàn**. Muốn làm được, phải có ledger, owner, phạm vi, baseline/desired state, thời gian, chứng cứ và điều kiện xác minh.

Một quy tắc đáng nhớ:

1. **Nhận diện trước khi dừng:** đúng PID/session/UID/rule/route, đúng owner.
2. **Giữ bằng chứng trước khi xóa working copy:** capture đã flush, file hash/copy/ACL/retention được xác minh.
3. **Loại can thiệp, không loại bản sửa lỗi:** desired state hiện tại có thể khác snapshot cũ vì remediation R đã được phê duyệt.
4. **Dọn vừa đủ và có rollback:** không flush firewall/NAT, không restart production pod/JVM chỉ để “sạch”.
5. **Kiểm trạng thái thực thay vì tin exit code:** production traffic, TLS, app responses, security-negative checks, logging và controller convergence đều quan trọng.
6. **Bàn giao mọi chỗ chưa rõ:** `BLOCKED` với owner và deadline an toàn hơn việc tự xóa nhầm.

**Thông điệp cuối:** Một cuộc chẩn đoán mạng chỉ thực sự được khép lại khi **cấu hình tạm đã được thu dọn hoặc chính thức hóa đúng thẩm quyền, bằng chứng đã được bảo toàn, và hệ thống được xác minh trở lại trạng thái vận hành mong muốn mà không đánh mất bản sửa lỗi chính thức**.
