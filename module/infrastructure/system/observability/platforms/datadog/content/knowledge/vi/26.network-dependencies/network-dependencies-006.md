# DNS Monitoring và phân biệt timeout với lỗi phân giải

Một ứng dụng báo “timeout” chưa đủ để kết luận DNS hỏng. Yêu cầu có thể đang chờ kết quả phân giải tên, kết nối TCP, hoàn tất TLS hoặc phản hồi ứng dụng. Ngược lại, DNS có thể trả ngay một mã lỗi, khiến ứng dụng không có địa chỉ để kết nối dù không có timeout ở tầng DNS.

Bài học thuộc chương **Mạng và phụ thuộc**, sử dụng Datadog DNS Monitoring cùng logs, traces và phép kiểm tra có kiểm soát để tìm đúng giai đoạn thất bại. Ví dụ tập trung vào ứng dụng trên host hoặc Kubernetes có CNM được hỗ trợ. Tên miền, địa chỉ, số liệu và tình huống trong bài là minh họa; các lệnh không được thực thi trong quá trình viết bài.

## 1. Đặt DNS vào dòng thời gian của request

```mermaid
flowchart LR
    A[Ứng dụng cần gọi tên dịch vụ] --> B[Resolver và cache cục bộ]
    B --> C[DNS server nếu cần truy vấn]
    C --> D[Kết quả tên và địa chỉ]
    D --> E[Kết nối tới đích]
    E --> F[TLS nếu dùng]
    F --> G[Gửi request và chờ ứng dụng]
```

Sơ đồ là các giai đoạn cần kiểm tra, không khẳng định mỗi request luôn phát một DNS query mới. Cache hoặc connection reuse có thể bỏ qua một số bước. Các thư viện cũng có thể chạy song song nhiều truy vấn hoặc nhiều thử kết nối.

Khi có lỗi, ghi giai đoạn cuối đã xác nhận thành công. “Đã nhận A record đúng nhưng TCP không kết nối được” khác “không nhận được phản hồi DNS trong cửa sổ quan sát”. Một HTTP 504 còn có thể do gateway hết thời gian chờ upstream; cần xem gateway đã chờ ở đâu.

Mỗi tầng có deadline khác nhau. Một giới hạn tổng của SDK có thể hết trong lúc DNS vẫn đang được resolver xử lý. Đừng dùng thời gian timeout cấu hình ở một tầng để suy giá trị timeout của mọi tầng còn lại.

## 2. Phân biệt phân giải tên với một DNS exchange

Ứng dụng thường gọi API phân giải tên của runtime/hệ điều hành. Đường này có thể dùng file hosts, cache, search suffix, local stub, resolver nội bộ hoặc cơ chế riêng của thư viện. Một lần gọi phân giải tên có thể không tạo packet DNS nào hoặc tạo nhiều exchange.

Ví dụ đường truy vấn có cache miss:

```text
Ứng dụng -> local stub -> DNS nội bộ -> upstream/authoritative
```

Nếu DNS nội bộ cache hit, phần upstream không chạy. Nếu không tìm thấy tên ngắn, search list có thể tạo thêm query trước khi resolver thử tên tuyệt đối. Vì vậy số DNS requests không mặc nhiên bằng số HTTP requests.

Khoanh **đoạn** đang được quan sát: app→stub, pod→CoreDNS hoặc recursive resolver→upstream. Một đoạn khỏe chưa chứng minh toàn bộ đường phân giải khỏe. Agent ở một vị trí cũng có thể chỉ quan sát được một phần.

Kết quả phân giải còn có thể không phù hợp nhu cầu client dù nhận phản hồi hợp lệ, chẳng hạn nhận địa chỉ không truy cập được từ network hiện tại. Đó là tình huống cần tách tính đúng của bản ghi khỏi khả năng kết nối.

## 3. Hiểu kết quả DNS trước khi đọc nhãn lỗi

| Quan sát | Ý nghĩa cơ bản | Không được suy ra ngay |
| --- | --- | --- |
| `NOERROR` và có dữ liệu cần thiết | Exchange không báo lỗi, có câu trả lời liên quan | Ứng dụng đích khỏe |
| `NXDOMAIN` | Tên được hỏi không tồn tại theo câu trả lời | DNS server không phản hồi |
| `SERVFAIL` | Server không xử lý hoàn tất query vì vấn đề ở quá trình phân giải | Packet query bị mất hoàn toàn |
| `REFUSED` | Server từ chối thao tác theo chính sách | Tên không tồn tại |
| NODATA | Tên tồn tại nhưng thiếu loại record được hỏi | Có một RCODE riêng mang tên NODATA |
| Không thấy phản hồi kịp | Exchange chưa có câu trả lời trong ranh giới đo | Nguyên nhân chắc chắn ở server |

NODATA cần đọc nội dung phản hồi, không chỉ header `NOERROR`. Một empty answer cũng cần được phân biệt với referral hoặc chuỗi alias chưa cho dữ liệu cuối. [RFC 9499: DNS Terminology](https://www.rfc-editor.org/rfc/rfc9499.html).

SERVFAIL là **một phản hồi có mã lỗi**. Nó có thể liên quan upstream, delegation, xác thực DNSSEC hoặc vấn đề xử lý khác tùy bằng chứng. Không diễn giải SERVFAIL thành “không có gói phản hồi” chỉ vì một mô tả ngắn dùng chữ “server failure”.

## 4. Timeout là quan sát về thời gian và vị trí

Một timeout cần có chủ thể và giới hạn rõ:

```text
Client X hỏi resolver Y về name/type Z.
Tại vị trí quan sát P, không có kết quả cần thiết
trước deadline D của cơ chế đo M.
```

Có thể ứng dụng hết ngân sách trước resolver, probe hết ngưỡng trước phản hồi hoặc một công cụ ghép query/response không thấy phần phản hồi do phạm vi thu. Những kết quả này liên quan nhưng không nhất thiết giống nhau về số lượng.

Cũng có trường hợp query tới resolver, resolver thử upstream nhiều lần rồi trả SERVFAIL. Ở phía app→resolver có một phản hồi lỗi; ở đoạn resolver→upstream có các lần không nhận phản hồi. Không gộp hai đoạn thành cùng một loại sự kiện.

Để điều tra, lấy timestamp bắt đầu/kết thúc, tên, QTYPE, resolver, protocol và điểm quan sát. Chỉ nói “DNS timeout 5 giây” sẽ thiếu dữ liệu để người khác dựng lại tình huống.

## 5. DNS Monitoring trong CNM cho biết gì?

Datadog DNS Monitoring trong CNM cho góc nhìn client→DNS server, hỗ trợ tìm nhóm workload phát truy vấn và đọc tốc độ yêu cầu, thời gian phản hồi cùng các loại lỗi được thu. Bắt đầu bằng điều kiện Agent/CNM theo hướng dẫn hiện hành, rồi xác nhận một exchange mẫu. [Datadog: DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

Tài liệu lưu ý metric DNS timeout của CNM được tính nội bộ và có thể không khớp timeout do client hoặc server báo. Vì vậy cần đối chiếu nguồn, cửa sổ và định nghĩa trước khi kết luận số liệu mâu thuẫn. [Datadog: DNS metrics](https://docs.datadoghq.com/network_monitoring/dns/#metrics).

Không coi giao diện DNS là nhật ký đầy đủ từng lần gọi API resolver trong ứng dụng. Cache hit, tên lấy từ nguồn khác, đường phân giải khác hoặc điểm thu không phủ đều có thể làm thiếu quan sát mong đợi.

Trong báo cáo, đặt tên số liệu theo nguồn: “timeout do CNM ghi nhận”, “resolver query timeout” hoặc “SDK hết deadline”. Không dùng một nhãn chung rồi cộng chúng như các tập lỗi độc lập.

## 6. Xác minh phạm vi thu và protocol

Đảm bảo thành phần thu mạng hoạt động ở đúng host/namespace và nền tảng được hỗ trợ. Nếu DNS chạy ở cổng khác thông thường, kiểm tra cấu hình tương ứng; Datadog có option theo phiên bản cho DNS ports không chuẩn. [Datadog: CNM Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Ví dụ khái niệm cho cổng lab đã được phép:

```yaml
network_config:
  enabled: true
  dns_monitoring_ports:
    - 53
    - 5353
```

Ví dụ không bao gồm cài Agent, quyền, runtime hay cách áp dụng cấu hình. Chỉ thêm cổng khi tại đó có DNS phù hợp cơ chế hỗ trợ; thêm 443 vào danh sách không biến HTTPS thành dữ liệu DNS giải mã được.

DNS over HTTPS mang query/response trong HTTPS. Với DNS mã hóa như DoH hoặc DoT, không mặc định quan sát packet mạng sẽ thấy QNAME/RCODE. Cần xác nhận tính năng nguồn đang dùng hoặc bổ sung logs/metrics từ resolver, instrumentation hay phép kiểm tra phù hợp. [RFC 8484: DNS Queries over HTTPS](https://www.rfc-editor.org/rfc/rfc8484.html).

## 7. Khoanh theo client rồi theo resolver

Chọn khoảng thời gian tuyệt đối và môi trường. Lọc service/pod/host đang bị ảnh hưởng trước, rồi xem resolver nào nhận query. Ví dụ tìm kiếm client trong CNM:

```text
client_service:orders-api
```

Đây là ví dụ query ở giao diện CNM, không phải cú pháp dán nguyên vào mọi metric monitor. Giá trị service và field dùng để group resolver phải được xác nhận trên dữ liệu thực/facets.

Một luồng đi sâu hữu ích:

1. Service nào tăng lỗi hoặc thời gian phân giải trong ứng dụng?
2. Các pod/host ấy đang hỏi resolver nào?
3. Resolver đó có vấn đề với mọi client hay chỉ một nhóm?
4. Query name/type nào liên quan và có thay đổi sau deploy không?
5. Bất thường nằm ở một zone/node hay xuất hiện rộng?

Giữ phần chưa phân giải metadata thành nhóm riêng. Không lọc chỉ resolver có tag đẹp rồi bỏ qua local stub, managed resolver hoặc endpoint hiển thị bằng IP.

## 8. Đọc requests, response time và failures cùng nhau

Một tỷ lệ lỗi tăng cần số lượng và loại query đi kèm. Hai lỗi trên hai query khác bối cảnh với hai nghìn lỗi trên một triệu query. Average response time của các phản hồi được nhìn thấy cũng có thể không đại diện nhóm không phản hồi.

Ví dụ giả định:

| Giai đoạn | Response time quan sát | Timeout quan sát | Cách đọc |
| --- | --- | --- | --- |
| Bình thường | 5ms | Thấp | Đường cơ sở của phạm vi ấy |
| Sự cố | 4ms | Tăng mạnh | Phần có phản hồi vẫn nhanh; chưa chứng minh DNS khỏe |
| Hồi phục | 6ms | Giảm | Cần xác nhận ứng dụng cũng hồi phục |

Đối chiếu tooltip/định nghĩa tỷ lệ ở nguồn đang dùng, nhất là mẫu số và thời gian gom. Không tự cộng phần trăm từ các nhóm hoặc từ hai nguồn đo để thành tỷ lệ toàn hệ thống.

Xem cả query rate. Một client retry hoặc cache miss tăng có thể làm resolver chịu tải lớn hơn; resolver chậm lại lại làm client retry nhiều hơn. Timeline và lượng gọi giúp phát hiện vòng lặp này thay vì chỉ tăng timeout.

## 9. NXDOMAIN có thể là kết quả hợp lệ

NXDOMAIN cho biết tên được hỏi không tồn tại theo câu trả lời. Nó có thể phát sinh từ hostname cấu hình sai, tài nguyên đã bị xóa, typo hoặc suffix được thêm trong quá trình search. Cũng có kiểm tra ứng dụng chủ động hỏi một tên dự kiến không tồn tại.

Khi thấy NXDOMAIN tăng, lấy tên query thực tế thay vì chỉ đọc hostname trong file cấu hình ứng dụng. Resolver có thể đã hỏi nhiều biến thể. Xác nhận domain/private zone mà workload được phép dùng và thời điểm thay đổi bản ghi.

Một tỷ lệ NXDOMAIN cao không tự chứng minh resolver hỏng. Nếu mọi query sai tên đều được trả lời nhanh và đúng, resolver có thể đang làm đúng; lỗi nằm ở nhu cầu/tên mà client gửi. Ngược lại, một tên nghiệp vụ bắt buộc nhận NXDOMAIN có thể là sự cố nghiêm trọng dù tổng tỷ lệ toàn cụm thấp.

Đừng sửa bằng wildcard hoặc tạo record tùy ý để làm tỷ lệ lỗi giảm. Thay đổi phải giữ đúng hợp đồng đặt tên và truy cập dịch vụ.

## 10. NOERROR và NODATA cần đọc đúng QTYPE

Một hostname có A record nhưng không có AAAA record có thể là cấu hình IPv4 hợp lệ. Hỏi AAAA không có dữ liệu không đồng nghĩa hostname hoàn toàn không phân giải được. Client dual-stack còn có chính sách chọn địa chỉ và thử kết nối riêng.

Cũng cần xem CNAME/alias chain và kết quả cuối mà client cần. Nhìn thấy một CNAME không tự chứng minh đã có địa chỉ kết nối cuối cùng. Với SRV hoặc kiểu record khác, ứng dụng có thể phải thực hiện thêm các bước theo giao thức.

Trong phép thử, ghi nguyên name, type và class phù hợp. Kết quả A thành công không trả lời tình huống ứng dụng đang hỏi SRV, hoặc đang nhận AAAA rồi gặp vấn đề mạng IPv6.

Không chuyển mọi empty answer thành timeout. Có phản hồi hợp lệ, có phản hồi lỗi và không nhận phản hồi là ba nhóm bằng chứng khác nhau; cần giữ riêng khi tạo biểu đồ và quyết định điều tra.

## 11. SERVFAIL và REFUSED dẫn tới các hướng khác nhau

Với SERVFAIL, kiểm tra resolver có đủ thông tin để trả lời hay đang thất bại ở upstream/zone/validation. Lấy resolver logs hoặc extended error nếu nguồn hỗ trợ để thu hẹp. Một mã chung không xác định riêng được database cấu hình DNS hay đường mạng nào hỏng.

Với REFUSED, kiểm tra client có thuộc phạm vi được phép recursion/truy vấn không, hỏi đúng resolver không và policy vừa thay đổi không. Một resolver từ chối nguồn ngoài phạm vi có thể là hành vi dự kiến.

So sánh các client có cùng quyền và đường đi. Một laptop quản trị dùng VPN có thể được phép truy vấn private zone trong khi pod lab không có cùng chính sách. “Chạy ở máy tôi được” không loại trừ lỗi của nhóm workload.

Không tắt DNSSEC validation hoặc mở recursion rộng chỉ để phép thử hết lỗi. Kết quả điều tra cần nêu được cơ chế thất bại trước khi thay đổi cấu hình có phạm vi lớn.

## 12. Search suffix và ndots trong Kubernetes

Tên ngắn hoặc tên chưa được coi là tuyệt đối có thể được thử với search domains. Trong Kubernetes, kiểm tra `/etc/resolv.conf`, `dnsPolicy`, `dnsConfig`, namespace và DNS service của đúng pod. Hướng dẫn Kubernetes đề xuất bắt đầu từ cấu hình client rồi kiểm tra thành phần DNS liên quan. [Kubernetes: Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/).

Ví dụ tên `inventory` trong namespace hiện tại không phải cùng câu hỏi với `inventory.team-b.svc.cluster.local.`. Domain cluster không nhất thiết luôn là `cluster.local`; dùng giá trị thực tế.

Nếu search list tạo nhiều query không tồn tại trước query cuối thành công, CNM có thể thấy NXDOMAIN trong khi ứng dụng vẫn nhận được địa chỉ. Cần đọc cả chuỗi theo thời gian, không biến một phản hồi trung gian thành lỗi cuối cùng của request.

Dấu chấm cuối hữu ích khi muốn kiểm tra tên DNS tuyệt đối bằng công cụ, nhưng không áp mù quáng vào mọi URL/config ứng dụng. Runtime, HTTP Host và TLS có quy tắc cần giữ đúng. Khi điều chỉnh ndots/search, thử tác động tới tên nội bộ lẫn bên ngoài trong phạm vi kiểm soát.

## 13. Cache khiến trạng thái trước và sau khác nhau

Cache có thể nằm trong runtime, hệ điều hành, local resolver và recursive resolver. Có cache trả kết quả mà không phát query trên đoạn đang quan sát; có cache lỗi hoặc negative answer khiến thay record chưa làm mọi client đổi ngay.

TTL và chính sách cache ảnh hưởng thời gian hiệu lực. RFC mô tả cả negative caching và caching resolution failures; không chỉ câu trả lời thành công mới được giữ. [RFC 9520: Negative Caching of DNS Resolution Failures](https://www.rfc-editor.org/rfc/rfc9520.html).

Khi một client đã hồi phục còn client khác chưa, ghi cache layer, thời điểm query, answer/TTL và cách runtime thực sự dùng kết quả. Không gọi chung mọi trường hợp là “DNS propagation” mà chưa xác định lớp nào còn trả dữ liệu cũ.

Không flush toàn bộ cache production chỉ để tái hiện. Một phép thử có thể làm cache nóng, đổi tải resolver hoặc che sự cố trước đó. Trong lab, ghi thứ tự chạy và trạng thái cache đã biết; khi không biết, giữ kết luận tương ứng mức quan sát.

## 14. UDP, TCP và phản hồi lớn

DNS truyền thống có thể dùng UDP và TCP. Một phản hồi bị đánh dấu truncated có thể khiến client dùng TCP theo cơ chế hỗ trợ; thành công ở truy vấn nhỏ chưa kiểm chứng được toàn bộ đường đi của phản hồi lớn.

Khi nghi vấn theo kích thước/protocol, so cùng query trên UDP/TCP trong môi trường được phép và kiểm tra cờ/status. TCP thành công còn UDP thất bại là đầu mối để xem đường UDP, kích thước, fragmentation/MTU hoặc policy; chưa xác định được ngay thiết bị gây vấn đề.

Ngược lại, UDP có phản hồi nhưng TCP không kết nối được có thể ảnh hưởng những query cần fallback. Không chỉ kiểm tra “cổng 53 mở” bằng một giao thức rồi coi DNS hoạt động đầy đủ.

Một điểm capture thiếu response cũng có thể do vị trí hoặc filter thu. Nếu cần packet capture, chuẩn bị phạm vi, thời gian và dữ liệu được phép; không bật thu payload rộng như bước mặc định của mọi incident DNS.

## 15. Chạy phép kiểm tra ở đúng vị trí

Kiểm tra từ cùng host/pod/network namespace hoặc một vị trí đại diện được xác nhận. Giữ resolver, policy, search list và đường mạng cần tái hiện. Một pod chẩn đoán mới có thể khác runtime, image hoặc quyền của ứng dụng thật; ghi sự khác biệt ấy.

Với Linux, `getent ahosts` có thể kiểm tra đường phân giải theo chính sách hệ thống, nhưng chưa chắc tái hiện toàn bộ resolver riêng của runtime. `dig` kiểm tra DNS exchange trực tiếp, không thay mọi đường NSS, hosts hoặc cache mà ứng dụng dùng.

Ví dụ lệnh đọc trong môi trường lab được phép:

```bash
getent ahosts api.lab.example

dig @192.0.2.53 api.lab.example. A +time=2 +tries=1
dig @192.0.2.53 api.lab.example. AAAA +time=2 +tries=1
dig @192.0.2.53 api.lab.example. A +tcp +time=2 +tries=1
```

Địa chỉ `192.0.2.53` là minh họa, phải thay bằng resolver lab được phép. Lệnh vẫn phát traffic thật nếu chạy. `+time` và `+tries` giới hạn phép kiểm tra của dig; chúng không phản ánh mặc định của ứng dụng. [BIND: dig manual](https://bind9.readthedocs.io/en/v9.20.22/manpages.html#dig-dns-lookup-utility).

Giữ query ít và có kế hoạch; không dùng loop dày hoặc tên random tới resolver thật để ép có timeout/NXDOMAIN.

## 16. Đọc output kiểm tra ngoài dòng địa chỉ IP

Ghi ít nhất status/RCODE, answer, loại record, server được hỏi, protocol, thời gian, cờ liên quan và lỗi công cụ. Một dòng địa chỉ IP không cho biết tên đã qua alias gì hoặc có đi đúng resolver không.

Không coi exit code công cụ là RCODE DNS. Có công cụ hoàn thành việc trao đổi bình thường dù server trả NXDOMAIN; có công cụ thất bại do không nhận response. Đọc cả nội dung và exit/error theo hướng dẫn công cụ.

`dig @resolver` thành công nhưng ứng dụng vẫn lỗi có thể do ứng dụng dùng đường khác, cache khác hoặc thất bại ở bước sau. Cần đối chiếu timestamp và query thực của ứng dụng, không dùng phép thử sau incident làm bằng chứng quá khứ chắc chắn tốt.

Không gửi tên private hoặc dữ liệu khách hàng tới public resolver chỉ để có “đối chứng”. Một resolver khác có thể không có quyền/thông tin split-horizon tương ứng, nên kết quả vừa không tương đương vừa có thể làm lộ tên nội bộ.

## 17. Đối chiếu timing kết nối mà không cộng lặp

Nếu DNS đã trả địa chỉ đúng, chuyển sang đường kết nối. Có thể dùng timing từ client/tracer phù hợp. Ví dụ curl cho một endpoint lab chỉ đọc:

```bash
curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.lab.example/health
```

Phải xác nhận URL an toàn để gọi và thay tên minh họa bằng lab. Không dùng `--insecure` để làm bước TLS “thành công”. Không mặc định `/health` của một dịch vụ bất kỳ không có tác động.

Các timing trên là mốc tích lũy từ lúc bắt đầu, không phải năm khoảng độc lập để cộng. Proxy, redirect, connection reuse và protocol có thể đổi cách diễn giải; `time_connect` có thể nói về kết nối tới proxy. [curl: write-out timing](https://curl.se/docs/manpage.html).

Một lần curl nhanh chưa chứng minh runtime ứng dụng không có vấn đề. Nó là phép kiểm tra bổ sung từ vị trí, resolver và hành vi riêng cần được ghi lại.

## 18. Liên kết với logs và traces của ứng dụng

Tìm error/trace có timestamp và định danh request phù hợp. Phân biệt lỗi resolve, connect, TLS, read và deadline tổng theo API mà runtime cung cấp. Những nhãn như `UnknownHostException`, `EAI_AGAIN` hoặc `context deadline exceeded` cần được đọc trong stack/context, không ánh xạ một-một sang một RCODE DNS bất biến.

Một cấu trúc log tự thiết kế để chẩn đoán có thể ghi:

```json
{
  "message": "outbound_call_failed",
  "service": "orders-api",
  "env": "staging",
  "stage": "name_resolution",
  "target_class": "inventory_internal",
  "elapsed_ms": 1200,
  "attempt": 1,
  "error_class": "temporary_resolution_failure"
}
```

Schema không phải field bắt buộc của Datadog. Stage phải đến từ cơ chế đo thực, không đoán bằng cách grep chữ timeout. Không ghi token, URL có credential hoặc dữ liệu người dùng trong hostname để hỗ trợ tìm kiếm.

Một span HTTP dài có thể bao gồm nhiều bước và retry. Nếu không có span riêng cho DNS, ghi rõ chưa thấy phân đoạn đó; không tự gán toàn bộ thời gian trống cho resolver.

## 19. Chọn giả thuyết từ phạm vi ảnh hưởng

| Quan sát | Hướng giả thuyết | Bằng chứng cần thêm |
| --- | --- | --- |
| Một service NXDOMAIN sau deploy | Tên/config/search path đổi | Query thực, version và cấu hình hiệu lực |
| Nhiều client hỏi một resolver đều chậm | Resolver hoặc đường chung | Tài nguyên, logs, upstream và mạng |
| Chỉ pod một node gặp timeout | Client/node hoặc đường tới resolver | So node, policy, collector coverage |
| Một domain SERVFAIL trên nhiều resolver nội bộ | Zone/upstream/validation liên quan | Resolver logs và chuỗi phân giải được phép |
| DNS thành công, connect timeout | Giai đoạn sau phân giải | Địa chỉ nhận được, route, policy và listener |
| QPS DNS tăng mạnh theo app | Cache/retry/search hoặc lượng tải đổi | Requests nghiệp vụ, resolver config và attempt |

Bảng chỉ định hướng bước tiếp. Một node bất thường không chứng minh lỗi kernel; một resolver bận không chứng minh cần thêm replica. Cần phân biệt nhu cầu thật, query sai tên, retry và sự cố nguồn thu.

Kiểm tra phản chứng. Nếu cùng client phân giải tên khác bình thường nhưng chỉ một zone nội bộ sai, giả thuyết toàn bộ mạng client hỏng yếu hơn. Nếu mọi domain thất bại ngay cả resolver lab cùng đường, phạm vi lại rộng hơn.

## 20. Tình huống: ứng dụng timeout nhưng DNS vẫn trả nhanh

Sau rollout, orders-api báo nhiều request timeout. Trong DNS Monitoring, tên inventory có phản hồi nhanh, không thấy tăng lỗi tương ứng trong phạm vi được thu. Logs ứng dụng ghi đã resolve IP, nhưng connect kéo dài tới deadline.

Kết luận có căn cứ là DNS exchange quan sát được chưa giải thích nhóm lỗi; bước connect cần điều tra. Kiểm tra địa chỉ có đúng và còn hợp lệ, network policy, route, port listener, proxy và thay đổi endpoint. DNS trả nhanh một địa chỉ sai hoặc không truy cập được vẫn cần sửa, nên không chỉ dựa vào response time.

Nếu telemetry không phủ toàn bộ pod lỗi hoặc app có cache riêng, phải giữ giới hạn ấy. Không nói “DNS hoàn toàn tốt” từ một đồ thị trung bình. Chọn một request cụ thể và nối các mốc đã xác nhận.

Tăng timeout DNS trong trường hợp connect đang thất bại không xử lý nguyên nhân. Thay đổi cần khớp giai đoạn và cơ chế lỗi, rồi đo lại latency, lỗi và kết quả nghiệp vụ.

## 21. Tình huống: NXDOMAIN tăng nhưng request vẫn thành công

Một service sau đổi image phát nhiều query có suffix nội bộ không tồn tại trước khi hỏi domain ngoài đúng. CNM thấy NXDOMAIN tăng; phần lớn request ứng dụng vẫn thành công nhưng số query và độ trễ có thể tăng.

Tìm query name thực, QTYPE, search list và runtime resolver trước/sau. Xác định các phản hồi âm là trung gian hay kết quả cuối. So lượng query trên một đơn vị công việc có cùng loại tải để biết đây là thay đổi hiệu quả hay chỉ do traffic tăng.

Nếu muốn điều chỉnh cách đặt tên hoặc search, thử trong staging với cả tên nội bộ và ngoài. Giữ kết quả đúng và hành vi TLS/HTTP. Không chỉ tối ưu tỷ lệ NXDOMAIN bằng cách đổi cách đo hoặc loại các query bất lợi khỏi biểu đồ.

Nếu một tên quan trọng thực sự nhận NXDOMAIN cuối cùng, ưu tiên tác động đó riêng; tỷ lệ thành công trung bình toàn service không làm mất sự cố của nhóm request liên quan.

## 22. Dashboard và monitor cần giữ nguồn đo rõ

Một view điều tra hữu ích gồm: client/resolver, query rate, response time, loại error/timeout theo nguồn; cạnh đó là latency/lỗi ứng dụng và mốc thay đổi. Khi cần, thêm tài nguyên resolver, upstream hoặc mạng theo đúng thời gian.

Chọn monitor theo domain/resolver hoặc nhóm workload quan trọng, cùng điều kiện đủ dữ liệu. Error theo response code khác timeout và khác việc không có telemetry. Không biến query rỗng thành “không có lỗi” nếu tuyến thu đang mất dữ liệu.

Phân tích phần trăm cùng số lượng, tránh ngưỡng đồng loạt cho query bắt buộc và query dự kiến có negative answer. Nếu giám sát khả năng phân giải chủ động, Synthetic DNS test có thể kiểm tra từ managed/private location được chọn; vị trí thử quyết định private name nào có ý nghĩa. [Datadog: DNS Testing](https://docs.datadoghq.com/synthetics/api_tests/dns_tests/).

Một test chủ động thành công không phủ mọi client thật; dữ liệu thụ động chỉ thấy nhu cầu đã xảy ra. Hai nguồn có thể bổ sung nhau khi phạm vi, resolver, record type và điều kiện cảnh báo được ghi rõ.

## 23. Thực hành có kiểm soát

Chuẩn bị client lab, resolver được quyền dùng, một tên có record đúng và một tên âm trong zone do mình quản lý. Giữ hạn mức query, thời gian thử và khả năng thu hồi. Không làm nghẽn resolver production hoặc chặn DNS của workload đang phục vụ người dùng để tạo ví dụ.

### Bước 1: Lập đường cơ sở

Ghi client/runtime, resolver, search policy, query/type và cache đã biết. Xác nhận CNM thấy exchange cần thiết, cùng timestamp và tag đúng.

### Bước 2: So phản hồi dương và âm

Hỏi record có thật, tên không tồn tại được chuẩn bị và một type không có dữ liệu nếu lab hỗ trợ. Ghi status, answer và ứng dụng phản ứng thế nào. Không gọi cả ba là timeout.

### Bước 3: Tạo timeout chỉ trong lab cô lập

Dùng endpoint/resolver thử mà cơ chế không phản hồi được kiểm soát, hoặc dữ liệu mẫu nếu không có lab phù hợp. So deadline của công cụ, app và quan sát CNM. Không yêu cầu ba con số phải bằng nhau.

### Bước 4: Tách bước sau DNS

Cho tên lab phân giải đúng rồi dùng một dịch vụ lab có trạng thái kết nối được kiểm soát. Ghi DNS thành công nhưng bước connect/read khác nhau. Chỉ gọi endpoint an toàn, số lần giới hạn.

### Bước 5: Đọc dashboard và viết kết luận

Lọc client, resolver, domain/type và thời gian; đối chiếu logs/traces. Nêu điều đã xác nhận, phần chưa quan sát và giả thuyết tiếp theo. Không suy trạng thái quá khứ từ một query thủ công chạy sau đó.

### Bước 6: Kết thúc

Khôi phục cấu hình lab, dừng nguồn tạo query, tắt debug bổ sung và kiểm tra không có thay đổi DNS ngoài phạm vi. Nếu cần giữ logs, giảm dữ liệu nhạy cảm và thời gian lưu theo quy trình môi trường.

## 24. Mẫu ghi nhận một sự cố phân giải

```text
Tác động:
  Service/version, client/pod/host, thời gian và request liên quan:
  Giai đoạn lỗi đã đo, deadline và số attempt:

Đường phân giải:
  Runtime/OS, cache, search policy và resolver:
  QNAME/QTYPE, protocol, vị trí quan sát:

Kết quả:
  Response code/answer hoặc không thấy response kịp:
  Dữ liệu CNM và định nghĩa metric:
  Kết quả công cụ/ứng dụng, thời điểm và khác biệt môi trường:

Giai đoạn sau DNS:
  Địa chỉ nhận được, connect/TLS/read nếu đã kiểm tra:

Kết luận:
  Điều xác nhận, giới hạn và nguyên nhân cần kiểm chứng:
  Thay đổi thử, phạm vi, owner và điều kiện dừng:
```

Phân biệt đúng lỗi phân giải và timeout cần giữ rõ chủ thể đo, đoạn đường, query/type và giai đoạn request. DNS Monitoring giúp khoanh client/resolver cùng mẫu lỗi; logs, traces và phép thử từ đúng vị trí giúp xác định ứng dụng có nhận được kết quả cần thiết hay đang thất bại ở bước khác. Kết luận nên theo bằng chứng đó, cùng các khoảng trống quan sát còn tồn tại.
