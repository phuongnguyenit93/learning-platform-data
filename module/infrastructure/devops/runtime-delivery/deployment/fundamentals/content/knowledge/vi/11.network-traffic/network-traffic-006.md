# Độ trễ cập nhật DNS, bộ nhớ đệm và thay đổi tuyến

Khi chuyển ứng dụng sang máy chủ hoặc load balancer mới, thay đổi bản ghi DNS không đồng nghĩa mọi người dùng lập tức đi đến đích mới. Một số recursive resolver vẫn giữ câu trả lời cũ trong cache; hệ điều hành, thư viện hoặc ứng dụng có thể cache thêm; các kết nối TCP và HTTP đang mở vẫn tiếp tục sử dụng đường truyền đã thiết lập. Vì vậy, trong một khoảng thời gian, người dùng có thể được định tuyến đến cả đích cũ lẫn đích mới.

Trong vòng đời triển khai của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, thay đổi DNS và tuyến mạng cần được xem như một quá trình có độ trễ và có trạng thái trung gian. Nhóm phải hiểu TTL, các lớp cache, cơ chế cập nhật routing, cách kiểm tra kết quả từ nhiều vị trí và cách duy trì khả năng phục vụ trong thời gian chuyển đổi.

## 1. Vì sao thay đổi DNS không có hiệu lực đồng thời?

DNS phân giải tên miền thành thông tin định tuyến như địa chỉ IP hoặc tên đích khác. Khi một bản ghi được cập nhật ở authoritative DNS, thay đổi đó được lưu tại nơi quản lý vùng DNS. Tuy nhiên, người dùng thường truy vấn thông qua recursive resolver. Resolver có thể trả lời từ cache thay vì hỏi lại authoritative server trong mỗi lần truy cập.

Một đường phân giải đơn giản:

~~~text
Application / Browser
        |
        v
Local stub resolver / OS cache
        |
        v
Recursive DNS resolver
        |
        v
Authoritative DNS server
        |
        v
DNS record: name -> destination
~~~

Các lớp khác nhau có thể giữ câu trả lời trong những khoảng thời gian khác nhau. Vì vậy, sau khi đổi bản ghi, một số client đã nhận địa chỉ mới trong khi client khác vẫn nhận địa chỉ cũ. Đây thường được gọi là DNS propagation, nhưng trong nhiều tình huống độ trễ chủ yếu đến từ thời hạn cache và hành vi của resolver, chứ không phải một bản ghi phải được sao chép tuần tự đến mọi máy trên Internet.

Ngoài DNS, đường đi thực tế còn phụ thuộc vào cache của ứng dụng, proxy, CDN, service discovery và các kết nối đã tồn tại. Chỉ kiểm tra một truy vấn DNS từ máy của người triển khai chưa đủ chứng minh toàn bộ người dùng đã chuyển sang đích mới.

## 2. TTL quyết định thời gian cache DNS như thế nào?

TTL (Time To Live) là khoảng thời gian mà một câu trả lời DNS có thể được cache trước khi resolver cần xác minh lại. TTL thường được cấu hình theo giây trên từng bản ghi.

Ví dụ:

~~~dns
api.example.com.  300  IN  A  203.0.113.20
~~~

Trong ví dụ, TTL là 300 giây, tức 5 phút. Resolver nhận câu trả lời có thể dùng bản ghi đã cache trong thời gian còn hiệu lực. Khi TTL hết, resolver cần truy vấn lại để lấy dữ liệu mới nếu client yêu cầu phân giải.

TTL không phải lời hứa rằng mọi client sẽ cập nhật chính xác sau số giây đó. Một số resolver hoặc thư viện có thể áp dụng giới hạn TTL tối thiểu hoặc tối đa; client có thể giữ cache riêng; DNS negative caching cũng có quy tắc riêng. Một số kết nối đã được thiết lập không cần truy vấn DNS lại cho mỗi request.

TTL thấp giúp thay đổi DNS có thể được nhìn thấy sớm hơn, nhưng làm tăng số truy vấn đến hệ thống DNS. TTL cao giảm truy vấn và tận dụng cache tốt hơn, nhưng kéo dài thời gian mà câu trả lời cũ có thể được sử dụng. Cần chọn TTL dựa trên đặc tính dịch vụ, tần suất thay đổi và yêu cầu phục hồi.

## 3. Những lớp cache có thể giữ đích cũ

Không phải mọi cache đều do authoritative DNS kiểm soát. Khi điều tra việc một nhóm người dùng vẫn đến đích cũ, cần xem xét từng lớp:

| Lớp | Dữ liệu có thể được giữ | Điều cần kiểm tra |
|---|---|---|
| Recursive resolver | A, AAAA, CNAME và các bản ghi liên quan | TTL còn lại, resolver nào đang trả lời |
| OS hoặc local DNS cache | Kết quả phân giải gần đây | Cache của hệ điều hành và dịch vụ resolver cục bộ |
| Runtime hoặc thư viện | DNS cache trong JVM, runtime hoặc HTTP client | Chính sách cache và thời gian sống do ứng dụng đặt |
| Browser hoặc client | Kết quả phân giải hoặc kết nối đã mở | Hành vi cache riêng và connection pool |
| Proxy hoặc CDN | Origin, route hoặc cấu hình upstream | Thời gian cache và trạng thái cấu hình của edge |
| Service discovery | Địa chỉ instance hoặc endpoint | Chu kỳ đồng bộ và cache của client |

Một ứng dụng có thể dùng DNS TTL 60 giây nhưng runtime lại giữ địa chỉ lâu hơn theo cấu hình riêng. Trong trường hợp đó, hạ TTL ở authoritative DNS không tự động buộc ứng dụng phân giải lại sau 60 giây.

Các connection pool còn tạo thêm một lớp trạng thái. Một HTTP client có thể tiếp tục dùng TCP connection đã mở đến IP cũ mà không thực hiện DNS lookup mới. Muốn chuyển đường đi, cần hiểu khi nào connection được đóng, hết hạn hoặc tạo mới.

## 4. Phân biệt DNS cache với kết nối mạng đang mở

DNS chỉ giúp tìm địa chỉ khi client cần thiết lập kết nối. Sau khi TCP hoặc QUIC connection đã được thiết lập, request tiếp theo có thể tiếp tục đi trên kết nối đó mà không cần phân giải tên miền lại.

Điều này có ý nghĩa trong quá trình chuyển traffic:

- HTTP keep-alive có thể duy trì kết nối đến target cũ sau khi bản ghi DNS đổi.
- HTTP/2 có thể multiplex nhiều request trên cùng một kết nối lâu dài.
- WebSocket và streaming có thể tồn tại trong thời gian dài.
- Connection pool có thể tái sử dụng kết nối đến địa chỉ đã phân giải trước đó.
- Mobile client hoặc thiết bị IoT có thể duy trì kết nối qua thời điểm thay đổi DNS.

Do đó, thời gian chuyển đổi thực tế có thể dài hơn TTL. Nếu cần ngừng phục vụ ở đích cũ, nhóm phải phối hợp DNS với connection draining, timeout kết nối, chính sách reconnect và khả năng duy trì cả hai đích trong giai đoạn chuyển tiếp.

Không nên tắt máy chủ cũ ngay sau khi thấy một truy vấn DNS trả về IP mới. Cần xác minh lưu lượng đến đích cũ đã giảm về mức chấp nhận được, các kết nối dài đã kết thúc hoặc được chuyển theo kế hoạch, và không còn client quan trọng phụ thuộc vào đích cũ.

## 5. TTL thấp và cao: lựa chọn theo mục tiêu vận hành

TTL thấp phù hợp khi dịch vụ cần khả năng thay đổi đích nhanh hoặc có cơ chế failover dựa trên DNS. TTL cao phù hợp với endpoint ổn định, ít thay đổi và muốn giảm tải truy vấn DNS.

| Đặc điểm | TTL thấp | TTL cao |
|---|---|---|
| Thời gian cache | Ngắn | Dài |
| Tần suất truy vấn resolver | Thường cao hơn | Thường thấp hơn |
| Khả năng nhìn thấy thay đổi DNS | Có thể nhanh hơn | Có thể chậm hơn |
| Tác động khi authoritative DNS lỗi | Resolver cache được ít lâu hơn | Resolver có thể tiếp tục dùng dữ liệu cache lâu hơn |
| Phù hợp với | Đích thay đổi thường xuyên, chuyển đổi có kế hoạch | Tên miền ổn định, ít thay đổi |

TTL rất thấp không bảo đảm chuyển đổi tức thì. Nó cũng không thay thế kiểm tra sức khỏe, routing policy hoặc cơ chế failover ở lớp load balancer. Với các hệ thống yêu cầu chuyển traffic chính xác theo tỷ lệ hoặc trong vài giây, điều khiển tại load balancer, service mesh hoặc gateway thường phù hợp hơn thay đổi DNS.

## 6. Hạ TTL trước khi chuyển đổi

Khi đã lên kế hoạch đổi IP hoặc hostname, nhóm có thể hạ TTL trước thời điểm chuyển đổi. Cần thực hiện đủ sớm để những resolver đã cache TTL cũ có cơ hội hết hạn trước khi thay bản ghi.

Ví dụ:

1. Bản ghi hiện tại có TTL 3600 giây (1 giờ).
2. Trước thời điểm chuyển đổi ít nhất một khoảng tương ứng với TTL cũ, giảm TTL xuống 300 giây.
3. Chờ ít nhất khoảng TTL cũ để phần lớn cache đã nhận giá trị TTL thấp mới.
4. Khi đến cửa sổ phát hành, thay địa chỉ đích.
5. Kiểm tra kết quả phân giải qua nhiều resolver và theo dõi traffic đến cả đích cũ lẫn mới.
6. Giữ đích cũ hoạt động trong thời gian chuyển tiếp đã định.
7. Khi hệ thống ổn định và không còn phụ thuộc vào đích cũ, cân nhắc khôi phục TTL dài hơn.

Ví dụ này giả định resolver tuân thủ TTL đã công bố. Trong thực tế, resolver có thể clamp TTL hoặc client có cache riêng, nên vẫn cần quan sát sau khi thay đổi.

Nếu hạ TTL ngay trước khi đổi bản ghi, các resolver đang giữ câu trả lời theo TTL cũ vẫn có thể dùng địa chỉ cũ đến khi cache hết hạn. Việc giảm TTL không xóa ngay dữ liệu đã cache.

## 7. DNS A, AAAA, CNAME và các bản ghi liên quan

Khi thay đổi đích, cần xem toàn bộ loại bản ghi liên quan đến tên dịch vụ:

- **A:** ánh xạ tên sang địa chỉ IPv4.
- **AAAA:** ánh xạ tên sang địa chỉ IPv6.
- **CNAME:** tạo bí danh trỏ đến một tên miền khác; resolver tiếp tục phân giải tên đích.
- **SRV:** cung cấp thông tin host và port cho một số giao thức hoặc hệ thống service discovery.
- **TXT:** có thể chứa dữ liệu xác minh hoặc cấu hình cho dịch vụ; không dùng thay cho bản ghi định tuyến thông thường.

Một hostname có thể có cả A và AAAA. Nếu chỉ cập nhật A nhưng AAAA vẫn trỏ đến đích cũ, client ưu tiên IPv6 có thể tiếp tục đi đến hệ thống cũ. Cần kiểm tra cả hai họ địa chỉ nếu dịch vụ hỗ trợ IPv6.

Với CNAME, thay đổi có thể liên quan đến TTL của bản ghi CNAME và TTL của các bản ghi tiếp theo trong chuỗi phân giải. Cần kiểm tra cả tên bí danh lẫn tên đích cuối cùng. Một chuỗi CNAME dài làm tăng số bước phân giải và khiến việc điều tra phức tạp hơn.

Không nên chỉ kiểm tra bằng một lệnh truy vấn A. Cần xác minh loại bản ghi thực tế mà client sử dụng và chuỗi phân giải đầy đủ.

## 8. DNS negative caching và lỗi tên miền không tồn tại

Resolver cũng có thể cache câu trả lời âm, chẳng hạn NXDOMAIN (tên không tồn tại) hoặc NODATA (tên tồn tại nhưng không có loại bản ghi được hỏi). Cơ chế này giúp giảm truy vấn lặp lại cho những tên không tồn tại, nhưng có thể làm chậm việc nhìn thấy một bản ghi vừa được tạo.

Thời gian negative caching phụ thuộc dữ liệu SOA của zone và quy tắc resolver. Vì vậy, nếu một hostname mới được tạo ngay trước khi triển khai, một số client từng truy vấn tên đó khi nó chưa tồn tại có thể tiếp tục nhận câu trả lời âm trong một khoảng thời gian.

Để giảm rủi ro:

- Tạo và kiểm tra hostname trước cửa sổ chuyển đổi.
- Xác minh authoritative answer và recursive answer.
- Kiểm tra cả NXDOMAIN và NODATA khi điều tra.
- Không dựa vào việc vừa thêm bản ghi là mọi client lập tức phân giải được.
- Nếu cần hostname mới, cân nhắc đưa vào cấu hình và kiểm thử trước khi cutover.

## 9. Thay đổi tuyến ở lớp load balancer và gateway

DNS thường chọn một đích ở mức hostname. Sau khi request đến load balancer hoặc gateway, thành phần này có thể phân phối request đến nhiều target nội bộ.

Một mô hình phổ biến:

~~~text
Client
  |
  v
api.example.com
  |
  v
DNS -> Load balancer
          |
          +---- Target group A (stable)
          |
          +---- Target group B (new version)
~~~

Trong mô hình này, DNS có thể giữ nguyên và việc chuyển traffic diễn ra bên trong load balancer. Điều này thường cho phép kiểm soát tỷ lệ, health check, connection draining và rollback nhanh hơn so với đổi DNS cho từng phiên bản.

Các cơ chế thay đổi tuyến có thể gồm:

- Thêm hoặc loại target khỏi pool.
- Chuyển một tỷ lệ request sang target group mới.
- Định tuyến theo header, cookie, path hoặc nhóm người dùng.
- Chuyển traffic theo vùng hoặc availability zone.
- Dùng service mesh hoặc gateway để điều khiển route giữa các phiên bản.

Mỗi cơ chế có đặc điểm riêng. Định tuyến theo tỷ lệ request không nhất thiết phân phối đều theo người dùng; định tuyến theo cookie có thể giữ một người dùng ở cùng phiên bản; chuyển theo vùng có thể tạo tác động khác nhau giữa các khu vực.

Khi thay route, cần xác minh health check của target mới, khả năng tương thích giao thức, dung lượng và cách xử lý kết nối đang mở. Một target được thêm vào pool không nên nhận traffic trước khi readiness đạt.

## 10. DNS weighted routing không phải bộ chia tải chính xác

Một số nhà cung cấp DNS hỗ trợ weighted records hoặc weighted routing, cho phép trả về các đích khác nhau theo trọng số. Ví dụ, cấu hình có thể hướng một phần truy vấn đến địa chỉ mới và phần còn lại đến địa chỉ cũ.

Tuy nhiên, trọng số DNS thường áp dụng ở cấp độ câu trả lời DNS, không phải từng request HTTP. Recursive resolver cache câu trả lời và nhiều client dùng chung resolver; một câu trả lời có thể phục vụ rất nhiều request trong suốt thời gian cache. Vì vậy, trọng số 10% không bảo đảm chính xác 10% request hoặc 10% người dùng đến đích mới.

Weighted DNS phù hợp với một số tình huống chuyển đổi ở mức coarse-grained, nhưng không nên dùng như phép đo chính xác tỷ lệ request. Nếu cần canary theo request, người dùng hoặc session, nên dùng load balancer, gateway, service mesh hoặc ứng dụng có khả năng phân nhóm rõ ràng.

## 11. Thay đổi DNS và route theo trình tự có kiểm soát

Một kế hoạch chuyển đích có thể gồm:

1. **Chuẩn bị đích mới:** triển khai artifact, cấu hình, chứng thư và dependency; kiểm tra readiness và capacity.
2. **Kiểm tra đường truy cập:** xác minh địa chỉ mới bằng hostname tạm, host override có kiểm soát hoặc endpoint kiểm thử.
3. **Chuẩn bị DNS:** hạ TTL đủ sớm nếu sẽ thay đổi bản ghi; kiểm tra A, AAAA, CNAME và các record liên quan.
4. **Thay đổi route:** cập nhật target group, gateway hoặc bản ghi DNS theo kế hoạch.
5. **Theo dõi hai phía:** đo request, lỗi và kết nối đến đích cũ và mới; phân đoạn theo version, vùng và client khi có thể.
6. **Giữ khả năng quay lại:** duy trì đích cũ đủ lâu và bảo đảm dữ liệu giữa hai phiên bản tương thích trong giai đoạn chuyển tiếp.
7. **Kết thúc chuyển đổi:** chỉ ngừng đích cũ khi lưu lượng, kết nối dài và các client quan trọng đã chuyển theo tiêu chí.
8. **Ổn định cấu hình:** khôi phục TTL hoặc dọn route tạm sau khi release ổn định.

Đừng thay đổi DNS và tắt đích cũ trong cùng một thao tác không có thời gian chuyển tiếp. Trong giai đoạn cache còn chứa dữ liệu cũ, client vẫn có thể đi đến địa chỉ cũ.

## 12. Xác minh DNS từ nhiều góc nhìn

Sau khi thay bản ghi, cần kiểm tra cả authoritative server lẫn recursive resolver. Một truy vấn đến authoritative server cho biết dữ liệu gốc đã được cập nhật; truy vấn qua resolver công cộng hoặc resolver nội bộ cho biết câu trả lời mà một số client có thể nhận.

Ví dụ trên Linux:

~~~bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME
dig @1.1.1.1 api.example.com A
dig @8.8.8.8 api.example.com A
~~~

Trên Windows có thể dùng:

~~~powershell
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
~~~

Các lệnh trên là ví dụ. Resolver công cộng chỉ đại diện cho một số góc nhìn; người dùng doanh nghiệp có thể dùng resolver nội bộ, VPN, ISP hoặc DNS proxy riêng. Cần kiểm tra từ các mạng và khu vực có liên quan đến người dùng thực tế.

Khi đọc kết quả, chú ý:

- Record data trả về.
- TTL còn lại trong câu trả lời cache.
- Resolver được truy vấn.
- CNAME chain nếu có.
- A và AAAA có nhất quán với kế hoạch không.
- NXDOMAIN hoặc NODATA có xuất hiện ở một số resolver không.

Không nên flush cache trên một máy triển khai rồi kết luận DNS toàn hệ thống đã cập nhật. Flush chỉ tác động đến cache cục bộ trong phạm vi công cụ hoặc dịch vụ được gọi.

## 13. Quan sát traffic để xác nhận route thực tế

DNS lookup là một bằng chứng, nhưng traffic thực tế mới cho biết client đã đến đâu. Sau khi thay đổi, cần quan sát ở load balancer, ingress, gateway và ứng dụng.

Các tín hiệu nên theo dõi:

- Request count theo target, version, region và status code.
- Số kết nối mới và kết nối đang tồn tại ở đích cũ.
- Tỷ lệ request bị reset, timeout hoặc trả lỗi định tuyến.
- Connection draining và deregistration state.
- TLS handshake error và DNS resolution error.
- Độ trễ p50, p95, p99 ở từng đích.
- Tỷ lệ request nghiệp vụ thành công.

Nếu load balancer có access log, có thể phân tích target được chọn cho từng request. Ở ứng dụng, log nên có version hoặc release ID để xác định phiên bản đã xử lý. Tránh ghi thông tin cá nhân hoặc token vào log chỉ để truy vết định tuyến.

Một số client có thể tiếp tục sử dụng đích cũ dù DNS đã đổi vì connection còn mở. Khi đó, log ở tầng ứng dụng và load balancer giúp phân biệt cache DNS với kết nối tồn tại. Nếu cần ngắt kết nối cũ, cần thực hiện theo chính sách drain và reconnect, có xét đến trải nghiệm client.

## 14. Rollback khi thay đổi DNS hoặc tuyến gây lỗi

Rollback route cần có bản ghi cấu hình trước thay đổi, đích cũ còn hoạt động và cách xác minh sau khi chuyển lại. Tuy nhiên, rollback DNS không tức thì hơn lần chuyển ban đầu: resolver có thể cache câu trả lời mới, trong khi client khác vẫn giữ câu trả lời cũ.

Một số nguyên tắc:

- Giữ đích cũ hoạt động trong cửa sổ rollback đã xác định.
- Lưu giá trị DNS và route trước thay đổi, bao gồm TTL và target group.
- Có quyền và quy trình cập nhật lại cấu hình nhanh.
- Không xóa chứng thư, dữ liệu hoặc tài nguyên cũ trước khi kết thúc cửa sổ phục hồi.
- Sau rollback, xác minh cả authoritative DNS, recursive answers và traffic thực tế.
- Kiểm tra dữ liệu được ghi trong giai đoạn hai đích cùng hoạt động.

Nếu phiên bản mới đã ghi dữ liệu theo schema không tương thích với phiên bản cũ, chuyển traffic về đích cũ có thể không an toàn. Cần phối hợp rollback route với khả năng tương thích dữ liệu, forward fix hoặc quy trình đối soát.

Với lỗi chỉ nằm ở một nhóm target, chuyển traffic tại load balancer có thể nhanh và chính xác hơn thay đổi DNS. DNS rollback phù hợp khi chính hostname hoặc đích load balancer cần được khôi phục.

## 15. Ví dụ: chuyển API sang load balancer mới

Một nhóm cần chuyển **api.example.com** từ load balancer cũ sang load balancer mới. Load balancer mới đã có target group chứa phiên bản ứng dụng mới.

**Trước cutover:** nhóm triển khai ứng dụng mới, kiểm tra chứng thư TLS, health check, kết nối database và các API quan trọng. Nhóm hạ TTL DNS từ 3600 xuống 300 giây đủ sớm và chờ qua TTL cũ.

**Trong cutover:** nhóm cập nhật bản ghi A hoặc CNAME theo thiết kế để hostname trỏ đến load balancer mới. Đồng thời kiểm tra câu trả lời qua authoritative DNS, resolver nội bộ và một số resolver bên ngoài.

**Trong thời gian chuyển tiếp:** một số client vẫn có thể đến load balancer cũ. Cả load balancer cũ và mới tiếp tục phục vụ; logs được phân đoạn theo target và version. Nhóm theo dõi lỗi, độ trễ, kết nối đang mở và tỷ lệ nghiệp vụ thành công.

**Khi ổn định:** traffic đến load balancer cũ giảm về mức không đáng kể, các kết nối dài đã được drain theo chính sách và các client quan trọng đã xác nhận hoạt động bình thường. Nhóm mới kết thúc tài nguyên cũ và cân nhắc khôi phục TTL dài hơn.

Nếu load balancer mới phát sinh lỗi, nhóm có thể đưa bản ghi về đích cũ và tiếp tục phục vụ trong khi resolver cập nhật. Vì quá trình rollback DNS cũng có độ trễ, load balancer cũ phải tiếp tục hoạt động cho đến khi lưu lượng quay lại đủ ổn định.

## 16. Checklist thay đổi DNS và tuyến mạng

Trước khi thay đổi, nhóm có thể rà soát:

- [ ] Đích mới đã sẵn sàng, có health check đạt và đủ capacity.
- [ ] Đã xác định toàn bộ record liên quan, bao gồm A, AAAA, CNAME và SRV nếu có.
- [ ] TTL được hạ trước đủ sớm theo TTL cũ nếu cần chuyển đổi nhanh hơn.
- [ ] Đã xem xét negative caching và cache tại OS, runtime, browser hoặc proxy.
- [ ] Đã xác định kết nối dài và connection pool có thể tiếp tục đi đến đích cũ.
- [ ] Load balancer hoặc gateway có chính sách drain và route update rõ ràng.
- [ ] Đã xác minh authoritative answer và recursive answer từ nhiều resolver.
- [ ] Có telemetry để phân đoạn traffic theo target, version và khu vực.
- [ ] Đích cũ vẫn hoạt động trong cửa sổ chuyển tiếp và rollback.
- [ ] Có tiêu chí cụ thể để kết thúc đích cũ và khôi phục TTL sau khi ổn định.
- [ ] Kế hoạch rollback đã xét đến cache DNS, kết nối đang mở và tương thích dữ liệu.

Thay đổi DNS và route là quá trình chuyển trạng thái, không phải thao tác tức thời. TTL kiểm soát một phần thời gian cache; resolver, runtime và client có thể giữ trạng thái riêng; kết nối đang mở tiếp tục dùng đường đi cũ cho đến khi được đóng hoặc thay thế. Khi chuẩn bị TTL sớm, duy trì cả hai đích trong giai đoạn chuyển tiếp, điều khiển traffic ở lớp phù hợp và xác minh bằng dữ liệu lưu lượng thực tế, nhóm có thể chuyển tuyến có kiểm soát và giữ khả năng phục hồi nếu đích mới gặp lỗi.
