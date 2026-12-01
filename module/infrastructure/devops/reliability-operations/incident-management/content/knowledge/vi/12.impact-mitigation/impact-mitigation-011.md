# Xác định tiêu chí thành công, điều kiện dừng và phương án hoàn nguyên

Trong một sự cố dịch vụ, nhiều thao tác giảm thiểu được triển khai khi đội ứng trực **chưa biết chắc nguyên nhân gốc**: tắt tính năng, chuyển lưu lượng, giảm số worker, giới hạn retry, tăng replica hoặc tạm chặn một luồng ghi. Mỗi thao tác đều là một giả thuyết: *nếu thay đổi X, ảnh hưởng Y sẽ giảm mà không làm phát sinh tác động Z nghiêm trọng hơn*. Nếu không xác định trước **thành công trông như thế nào, khi nào phải dừng và làm sao trở về trạng thái an toàn**, đội ứng trực có thể kéo dài một phương án vô hiệu, thay đổi chồng chéo hoặc gây lỗi thứ hai.

Trong chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`, kỹ năng này kết nối phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra và giảm thiểu với xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Trọng tâm là **ra quyết định có tiêu chuẩn kiểm chứng**, không phải chỉ thực thi thành công một lệnh quản trị.

**Sau bài học, người học có thể:**

1. Viết tiêu chí thành công đo được theo kết quả nghiệp vụ, thay đổi kỹ thuật và an toàn dữ liệu.
2. Chọn chỉ số quan sát, mẫu so sánh, khoảng thời gian, phạm vi và ngưỡng phù hợp thay vì dựa vào một đồ thị toàn cục.
3. Phân biệt *stop condition*, *rollback trigger*, *timebox*, *escalation* và điều kiện kết thúc sự cố.
4. Thiết kế phương án hoàn nguyên an toàn cho thay đổi stateless, queue, routing và hệ thống stateful.
5. Điều phối quyết định qua Incident Command, ghi lại bằng chứng và xử lý trường hợp phương án không thể đảo ngược hoàn toàn.

## 1. Ba câu hỏi cần trả lời **trước** khi thao tác

Mọi biện pháp giảm thiểu quan trọng nên có câu trả lời ngắn, rõ cho ba câu:

> **Thành công:** “Chúng ta cần thấy điều gì thay đổi, ở người dùng và ở hệ thống, để biết biện pháp có hiệu quả?”
>
> **Dừng:** “Tín hiệu nào cho thấy giả thuyết sai, tác dụng phụ vượt mức chấp nhận hoặc không còn đủ bằng chứng để tiếp tục?”
>
> **Hoàn nguyên:** “Nếu phải dừng, quay về trạng thái an toàn nào, bằng cách nào, ai chịu trách nhiệm và làm sao biết đã hoàn nguyên đúng?”

Ví dụ, thay vì ghi “Tắt Recommendation API để giảm tải”, hãy ghi:

- **Giả thuyết:** Lời gọi gợi ý đang giữ connection của luồng xem sản phẩm; tắt nhánh gọi ở backend sẽ giảm tải mà không ảnh hưởng dữ liệu giá/đặt hàng.
- **Thành công:** Lời gọi tới Recommendation thực tế giảm; kết quả xem sản phẩm và checkout hợp lệ phục hồi; connection pool bớt bão hòa; không có lỗi mới ở nhóm không bị ảnh hưởng.
- **Dừng:** Sau một cửa sổ đủ đại diện, luồng chính không cải thiện hoặc xuất hiện lỗi giá, quyền truy cập, dữ liệu/giao dịch.
- **Hoàn nguyên/đổi phương án:** Giữ lại trạng thái flag trước thao tác và cách đảo flag, nhưng **chỉ bật lại nếu phụ thuộc đã an toàn**. Nếu bật lại làm tái xuất hiện tải xấu, duy trì chế độ suy giảm và chọn biện pháp khác; không đảo cờ chỉ vì đến giờ.

Ở đây, hoàn nguyên là **đưa hệ thống về trạng thái an toàn đã xác định**, không phải lúc nào cũng “đặt lại toàn bộ cấu hình như cũ”.

## 2. Phân biệt thành công của thao tác, giảm tác động và khôi phục

Một thao tác có thể thành công về mặt điều khiển nhưng thất bại về mặt người dùng. Ví dụ load balancer chấp nhận trọng số mới, song client vẫn dùng kết nối cũ; hoặc tăng replica thành công nhưng database bị quá tải vì số connection tăng.

| Mốc trạng thái | Điều đã xảy ra | Bằng chứng cần có | Điều **chưa** được suy ra |
|---|---|---|---|
| **Thao tác được chấp nhận** | API quản trị ghi nhận yêu cầu thay đổi | Lệnh thành công, configuration revision/timestamp được lưu | Config đã lan truyền tới mọi nơi hay chưa |
| **Thao tác có hiệu lực** | Hành vi hệ thống thực tế thay đổi đúng phạm vi | Lời gọi giảm, route đổi, worker ngừng lấy job, replica thật sự phục vụ | Tác động người dùng đã giảm hay chưa |
| **Impact mitigated** | Thiệt hại hiện tại được giảm và không tạo hậu quả lớn hơn | SLI nghiệp vụ tốt lên; phụ thuộc bớt áp lực; dữ liệu vẫn an toàn | Đã xử lý mọi nhóm người dùng, backlog hoặc nguyên nhân gốc |
| **Core service recovered** | Luồng quan trọng đạt ngưỡng chấp nhận trong cửa sổ theo dõi | Tỷ lệ hoàn tất, latency, correctness và năng lực ổn định | Mọi chức năng thứ yếu đã trở lại |
| **Fully restored** | Toàn bộ chức năng và công việc tồn đạt tiêu chí đã xác định | Không còn suy giảm bắt buộc, tồn đọng/đối soát được kiểm soát | Nguyên nhân lâu dài nhất thiết đã được sửa |
| **Permanent fix verified** | Sửa lỗi hoặc kiểm soát cơ chế gốc đã được kiểm thử và giám sát | Bản sửa/test/rollout, quan sát sau thay đổi, action item phù hợp | Không thể xảy ra loại lỗi tương tự trong tương lai |

Trạng thái **mitigated** và **resolved** thường được định nghĩa riêng trong quy trình của từng tổ chức; khi cập nhật sự cố phải dùng định nghĩa nội bộ và nói rõ phần còn suy giảm.

### Một công thức tư duy

Xem thành công của biện pháp là **giao của nhiều điều kiện**, không phải một điểm số trung bình:

\[
\text{Mitigation success} =
\text{effect applied}
\;\land\;
\text{user impact reduced}
\;\land\;
\text{safety preserved}
\;\land\;
\text{no unacceptable regression}.
\]

Đây là **biểu thức logic khái niệm**, không phải thuật toán tự động đánh giá sự cố. Một đồ thị latency đẹp không thể bù cho việc thanh toán trùng; một vùng khỏe lên không thể bù cho việc một vùng khác bị sập vì chuyển tải.

## 3. Thiết kế tiêu chí thành công đo được

### 3.1. Viết theo cấu trúc “phạm vi – chỉ số – mốc so sánh – cửa sổ”

Một tiêu chí tốt cần mô tả:

1. **Phạm vi:** hệ thống, endpoint, region, tenant, phiên bản, loại yêu cầu hoặc hành trình người dùng.
2. **Chỉ số:** tỷ lệ hoàn tất nghiệp vụ, latency, 5xx, số request bị từ chối, queue age, transaction integrity hoặc tải hạ nguồn.
3. **Mốc:** so với mức trước sự cố, SLO hoặc trạng thái ổn định đã đo; ngưỡng được chủ sở hữu dịch vụ xác nhận.
4. **Cửa sổ và mẫu:** quan sát bao lâu, cần đủ bao nhiêu yêu cầu/sự kiện đại diện, có bao gồm đỉnh tải không.
5. **An toàn:** điều kiện bất biến về dữ liệu, quyền, tiền, thứ tự và trách nhiệm đối soát.

Ví dụ:

> “Đối với checkout production tại region A, trong **cửa sổ quan sát đã thống nhất** sau khi chuyển route, tỷ lệ hoàn tất đơn hợp lệ trở về phạm vi chấp nhận của SLO, p95 không vượt ngưỡng ứng cứu, tỷ lệ thanh toán trùng bằng 0 theo kiểm tra khả dụng, và số connection tới writer database không tiến gần giới hạn nguy hiểm.”

Tiêu chí trên cần được điền **giá trị cụ thể từ SLO/telemetry của hệ thống thật** khi thực thi. Đừng dùng ngưỡng mặc định chung vì mỗi dịch vụ có thời gian đáp ứng, rủi ro và mô hình tải khác nhau.

### 3.2. Bốn lớp bằng chứng

| Lớp | Cần biết điều gì? | Ví dụ metric/bằng chứng | Vì sao quan trọng? |
|---|---|---|---|
| **Cấu hình** | Thao tác đã được hệ thống quản trị ghi nhận? | Flag revision, routing weights, deployment generation, queue policy | Tránh nhầm “đã gửi lệnh” với “đã đổi thành công” |
| **Hành vi thực tế** | Request/job có đi theo cấu hình mới? | RPS tới phiên bản lỗi, consumer dequeue, in-flight, breaker rejects | Config cache, sticky session và các worker khác có thể vẫn hoạt động |
| **Nghiệp vụ người dùng** | Người dùng có đạt mục đích chính? | Checkout completion, thành công tìm kiếm, đơn đúng trạng thái, end-to-end latency | 200/5xx hoặc CPU không phản ánh đầy đủ tác động |
| **An toàn và lan rộng** | Biện pháp có phá dữ liệu hoặc làm vùng khác xấu đi? | Duplicate/missing transactions, DB lock, queue TTL, quota, vùng/tenant khác | Tránh “cứu A bằng cách làm hỏng B” |

**Tín hiệu kỹ thuật là chỉ số dẫn hướng**, nhưng kết luận giảm thiểu nên được hậu thuẫn bằng **kết quả người dùng và rủi ro dữ liệu**. Cả bốn lớp cần được kiểm tra ở mức phù hợp với sự cố.

### 3.3. Đọc mẫu số đúng

Một ví dụ dễ gây hiểu sai:

- Trước thay đổi: 1.000 yêu cầu checkout gốc, 800 đơn hợp lệ được hoàn tất.
- Sau thay đổi: 1.000 yêu cầu gốc, 300 bị rate limit ở ingress, 690/700 yêu cầu **được nhận** hoàn tất.

Tỷ lệ thành công trên request được nhận đã tăng từ \(800/1.000=80\%\) lên khoảng \(690/700=98{,}6\%\), nhưng **tỷ lệ hoàn tất trên toàn bộ nhu cầu gốc chỉ còn \(690/1.000=69\%\)**. Đây không phải bằng chứng tác động người dùng đã giảm.

Khi đo, hãy phân biệt:

- **Original requests:** nhu cầu của người dùng, chưa tính retry.
- **Attempts:** số lần gọi thực tế sau retry/fan-out.
- **Admitted:** số yêu cầu được hệ thống nhận để xử lý.
- **Rejected/deferred:** số bị giới hạn, shed hoặc đặt ở trạng thái chờ.
- **Completed correctly:** số thao tác hoàn tất đúng nghiệp vụ.

**Thành công do giảm mẫu số** là một bẫy đo lường. Không loại bỏ 429/503, pending hay request không tới server khỏi đánh giá tác động người dùng nếu chúng đại diện cho nhu cầu chưa được phục vụ.

### 3.4. Đo theo lát cắt có ý nghĩa

Dashboard tổng thể có thể xanh trong khi một nhóm tenant hoặc một region vẫn lỗi. Phân tích theo **endpoint, journey, region/AZ, tenant, release, phiên bản client và loại tác vụ**, với nhãn có cardinality hợp lý và không chứa dữ liệu cá nhân. So sánh nhóm bị thay đổi với nhóm còn khỏe để phát hiện hiệu ứng phụ.

Khi đã chuyển 100% lưu lượng khỏi một phiên bản lỗi, error rate của phiên bản đó có thể về 0 đơn giản vì **không còn request**. Cần đo người dùng có thật sự được phục vụ ở nơi nhận và nơi nhận có chịu nổi traffic hay không.

## 4. Điều kiện dừng (*stop conditions*) là gì?

**Điều kiện dừng** là tín hiệu buộc đội ứng trực **không tiếp tục mở rộng hoặc lặp lại một thay đổi hiện tại** trước khi đánh giá lại. Dừng không tự động đồng nghĩa **hoàn nguyên về cấu hình cũ**; trạng thái trước đó có thể đang gây hại.

Ví dụ, sau khi failover traffic sang region B, nếu B bắt đầu quá tải, phải dừng chuyển thêm. Nhưng chuyển ngay về region A vốn đang mất mạng có thể khiến người dùng hoàn toàn mất dịch vụ. Cần chọn trạng thái an toàn dựa trên tình hình lúc đó.

### Năm nhóm điều kiện dừng

| Nhóm | Tín hiệu cảnh báo | Hành động cần cân nhắc |
|---|---|---|
| **Không đạt hiệu quả** | Đã đủ thời gian/mẫu mà SLI người dùng không cải thiện hoặc tải nguồn không giảm | Dừng mở rộng, xem lại giả thuyết, đổi biện pháp |
| **Hệ quả thứ cấp** | Downstream DB/quota/cụm khác bắt đầu lỗi, latency lan ra nhóm người dùng mới | Dừng tăng tải, cô lập hoặc giảm tải tại nguồn |
| **Sai dữ liệu/an toàn** | Giao dịch trùng/thiếu, writer ownership không rõ, bỏ qua xác thực, trạng thái thanh toán sai | Ngăn nguồn gây hại ngay, điều tra/đối soát, escalation đúng owner |
| **Không còn khả năng quan sát** | Dashboard/trace mất dữ liệu quan trọng, không biết cấu hình có hiệu lực | Tạm ngừng bước rủi ro cao, bổ sung bằng chứng hoặc chọn phương án bảo vệ an toàn hơn |
| **Vượt timebox/giới hạn công việc tồn** | Queue sắp hết TTL, nhiệm vụ đến hạn, workaround kéo dài quá mức đã chốt | IC đánh giá lại với owner nghiệp vụ, chuyển phương án hoặc mở phục hồi có giới hạn |

Tách ba loại ngưỡng:

- **Ngưỡng cảnh báo:** có tín hiệu bất thường, cần xác minh; không nhất thiết dừng ngay.
- **Ngưỡng dừng:** không tiếp tục thay đổi; IC/on-call đánh giá lại trước bước kế tiếp.
- **Ngưỡng hành động khẩn cấp:** có dấu hiệu mất/sai dữ liệu hoặc tác động lan rộng nghiêm trọng; áp dụng biện pháp ngăn hại đã phê duyệt ngay theo quyền hạn.

Ngưỡng dừng cần có giá trị cụ thể, nguồn đo và người nhận thông báo. Một dòng “nếu thấy xấu thì rollback” không đủ vì không nói **xấu theo metric nào, trong bao lâu, với bao nhiêu request và có thể rollback an toàn không**.

### Hysteresis: tránh dao động qua lại

Trong sự cố quá tải, điều kiện **bật bảo vệ** có thể nhạy hơn điều kiện **gỡ bảo vệ**. Ví dụ khi DB connection đến gần giới hạn nguy hiểm thì ngừng tăng concurrency; để mở lại cần quan sát đủ thời gian có headroom và không có retry storm. Điều này giúp tránh bật/tắt liên tục (*flapping*).

Không dùng thời gian chờ chống dao động như lý do để trì hoãn việc **ngăn ghi sai dữ liệu đang xảy ra**.

## 5. Timebox, cửa sổ quan sát và thời điểm xem xét lại

Một biện pháp giảm thiểu có ba mốc khác nhau:

1. **Thời điểm bắt đầu thao tác:** lưu dấu mốc thay đổi cấu hình hoặc lệnh vận hành.
2. **Thời điểm có hiệu lực:** xác minh traffic/job/worker thật sự đã thay đổi, kể cả độ trễ propagation.
3. **Thời điểm đủ bằng chứng:** đã có lượng mẫu và thời gian quan sát phù hợp để quyết định tiếp tục, dừng hoặc thay phương án.

Không lấy thời điểm chạy lệnh làm mốc mặc định cho phép đo nếu route/flag cần thời gian lan truyền. Ngược lại, không chờ một cửa sổ cố định dài khi sai lệch dữ liệu đã xuất hiện và cần chặn ngay.

### Ví dụ về độ trễ đánh giá

Giả sử ứng dụng có các phiên WebSocket dài, load balancer không nhận request mới ở pod lỗi nhưng client cũ vẫn giữ kết nối. Ngay sau khi đặt trọng số pod bằng 0, tỷ lệ lỗi trên **request mới** có thể giảm, song số người dùng còn gắn kết nối lỗi chỉ giảm khi họ reconnect hoặc được drain. Tiêu chí cần đo **cả người dùng ở kết nối tồn dư**, không kết luận mọi người đã được phục hồi sau đúng một chu kỳ cập nhật routing.

Với backlog, một queue được pause vài phút có thể chưa vượt giới hạn nhưng tốc độ thêm job lớn hơn tốc độ xử lý khi mở lại; cần **dự báo tuổi công việc lâu nhất so với retention/deadline** và đặt mốc kiểm tra sớm hơn thời điểm rủi ro phát sinh.

### Cách ước lượng thời gian tiêu backlog

Với tốc độ nhập công việc trung bình \(\lambda\), tốc độ xử lý an toàn \(\mu\) và số job tồn \(B\), nếu \(\mu>\lambda\), thời gian xử lý hết backlog theo mô hình tuyến tính đơn giản:

\[
T_{\mathrm{drain}}\approx \frac{B}{\mu-\lambda}.
\]

Ví dụ: backlog 120.000 job, producer thêm 300 job/giây và consumer xử lý an toàn 500 job/giây; công suất ròng 200 job/giây, thời gian dọn hết tồn đọng lý thuyết khoảng \(120.000/200=600\) giây. **Đây không phải dự báo chắc chắn:** retry, lỗi, khác biệt chi phí job và load biến thiên có thể làm thời gian dài hơn. Nếu \(\mu\leq\lambda\), backlog không giảm trong điều kiện giả định ấy.

Tiêu chí thành công khi pause consumer phải gồm **cả giảm tải lên luồng chính và khả năng xử lý việc tồn trước thời hạn**.

## 6. Phân biệt “dừng”, “quay lui”, “hoàn nguyên” và “tiến lên sửa lỗi”

| Hành động | Ý nghĩa | Ví dụ | Rủi ro cần hiểu |
|---|---|---|---|
| **Stop / hold** | Không làm thêm bước tiếp theo; giữ trạng thái hiện tại để đánh giá | Không tăng thêm traffic từ A sang B | Trạng thái hiện tại có thể vẫn không an toàn |
| **Rollback cấu hình** | Trả giá trị cấu hình/route về một trạng thái trước đó | Từ 30% canary về 0%, bật lại quota cũ | Trạng thái cũ có thể tái tạo lỗi |
| **Revert deployment** | Đưa code/artefact về revision trước | Rollback bản phát hành có lỗi | Schema hoặc dữ liệu mới có thể không tương thích |
| **Restore dữ liệu** | Đưa dữ liệu từ snapshot/backup hoặc thực hiện phục hồi có kiểm soát | Khôi phục bảng hoặc index từ bản sao | Có thể mất các ghi mới, vi phạm RPO hoặc ghi đè dữ liệu hợp lệ |
| **Failback** | Chuyển phục vụ về hệ thống/vùng ban đầu | Từ region dự phòng về primary | Cần đồng bộ dữ liệu, xác nhận writer duy nhất và capacity |
| **Roll forward** | Áp dụng bước sửa mới thay vì quay lại | Fix tương thích schema, hạn chế retry tại nguồn | Thay đổi mới có thể thất bại, cần kiểm chứng riêng |
| **Compensating action** | Tạo thao tác bù vì không thể xóa lịch sử tác động | Hoàn tiền giao dịch đã ghi hợp lệ nhưng sai nghiệp vụ | Không phải phép đảo ngược hoàn hảo; phải có đối soát/audit |

**Hoàn nguyên an toàn** là đưa hệ thống tới trạng thái được kiểm chứng có thể phục vụ hoặc ít nhất không tiếp tục gây hại, với dữ liệu nhất quán theo giới hạn chấp nhận. Đôi khi đó chính là **tiếp tục giữ feature flag OFF**, không phải bật lại như trước sự cố.

### Tính đảo ngược có nhiều cấp độ

- **Dễ đảo ngược:** thay đổi trọng số routing trên dịch vụ stateless, khi đích cũ vẫn khỏe và dữ liệu tương thích.
- **Đảo ngược có điều kiện:** tăng replica, giảm concurrency, pause queue; cần drain, xử lý in-flight, kiểm tra backlog và quota.
- **Khó hoặc không đảo ngược đầy đủ:** schema migration mất tương thích, chuyển quyền ghi database, giao dịch tài chính, xóa dữ liệu, xử lý batch với side effect ngoài hệ thống.

Không được xếp một hành động vào nhóm “có rollback” chỉ vì console có nút **Revert**. Cần xác minh **tác dụng dữ liệu, công việc còn chạy, hệ thống phụ thuộc và tình trạng hiện tại**.

## 7. Thiết kế phương án hoàn nguyên **trước** khi thay đổi

Một kế hoạch hoàn nguyên tối thiểu cần có:

1. **Trạng thái ban đầu:** phiên bản, trọng số, flag, quota, replica, queue status và writer ownership; ghi lại một cách truy vết được.
2. **Điều kiện được phép quay về:** đích cũ còn khỏe, dữ liệu/schema tương thích, headroom đủ, không có rủi ro tác dụng phụ trùng.
3. **Người thực thi và phê duyệt:** IC, on-call, owner dữ liệu hoặc nghiệp vụ khi thích hợp.
4. **Thứ tự thao tác:** chặn request mới, drain, rollback config, khởi động/giảm worker, theo dõi; với stateful có quy trình riêng.
5. **Rủi ro của chính rollback:** traffic dồn, cache lạnh, queue replay, database connection, session và giao dịch chưa rõ.
6. **Bằng chứng hoàn nguyên thành công:** config và hành vi thực tế, SLI đầu cuối, tải hạ nguồn, dữ liệu và các nhóm người dùng.
7. **Phương án thay thế:** nếu rollback không an toàn thì giữ trạng thái bảo vệ, từ chối ghi có chủ đích, roll forward hoặc chuyển sang runbook phục hồi khác.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Thao tác giảm thiểu đã có hiệu lực"] --> B["Đo user SLI, nguồn lỗi, downstream và dữ liệu"]
    B --> C{"Đạt tiêu chí thành công và guardrails?"}
    C -->|Có| D["Duy trì, quan sát đủ cửa sổ, truyền thông"]
    C -->|Chưa / Không| E{"Xuất hiện tín hiệu gây hại khẩn cấp?"}
    E -->|Có| F["Chặn nguồn gây hại, escalation, bảo toàn bằng chứng"]
    E -->|Không| G["Dừng mở rộng, kiểm chứng giả thuyết"]
    F --> H{"Quay về trạng thái cũ có an toàn?"}
    G --> H
    H -->|Có| I["Hoàn nguyên theo runbook và đo lại"]
    H -->|Không / Chưa rõ| J["Giữ chế độ bảo vệ, cô lập sâu hơn hoặc roll forward"]
    I --> K["Đối soát dữ liệu, xác nhận outcome"]
    J --> K
    D --> L["Xử lý nguyên nhân gốc và khôi phục có kiểm soát"]
    K --> L
```

### Một nguyên tắc quan trọng

**Không hoàn nguyên mù quáng khi hệ thống đang biến đổi trạng thái.** Ví dụ một quá trình failover đã promote region B thành writer; việc chỉ đảo DNS về region A không đưa A thành writer hợp lệ, có thể gây split-brain hoặc đọc dữ liệu cũ. Cần runbook database chuyên biệt với fencing, replication, quyền ghi và đối soát.

## 8. Tiêu chí theo từng loại biện pháp giảm thiểu

| Biện pháp | Bằng chứng thành công | Điều kiện dừng quan trọng | Hoàn nguyên/đường thoát |
|---|---|---|---|
| **Feature flag OFF** | Lời gọi nhánh lỗi giảm, luồng chính phục hồi, kết quả bắt buộc đúng | Vẫn có backend/job gọi phụ thuộc, tính giá/quyền hoặc checkout lỗi | Không tự bật ON; chỉ bật lại có kiểm soát khi nguồn lỗi an toàn, hoặc đổi điểm cô lập |
| **Chuyển traffic khỏi revision** | Traffic thực tế khỏi revision lỗi, đích nhận khỏe, SLI phục hồi | Đích thiếu capacity, session lỗi, nhóm khác bắt đầu bị ảnh hưởng | Đổi weights khi đường đích cũ an toàn; drain in-flight và kiểm tra compatibility |
| **Failover region** | Luồng người dùng hoạt động, writer duy nhất, dữ liệu trong giới hạn RPO | Replication không đủ, không thể fencing, vùng đích quá tải | Không đảo route tùy tiện; thực hiện runbook failback dữ liệu hoặc tạm dừng ghi |
| **Rate limit/load shedding** | Giảm nghẽn, giao dịch chính hoàn tất nhiều hơn, từ chối đúng nhóm | Từ chối khách hàng hợp lệ hàng loạt, retry storm hoặc outcome xấu | Nới/tái phân bổ quota theo capacity, giữ bảo vệ downstream |
| **Pause consumer/job nền** | DB/IO giảm, checkout phục hồi, queue an toàn | Backlog gần retention/deadline, mất/trùng việc, job bắt buộc bị dừng | Mở lại từng mức, đối soát in-flight/lease; không xóa queue để đẹp metric |
| **Điều chỉnh timeout/retry** | Attempts giảm, thời gian chờ hợp lý, downstream phục hồi, dữ liệu đúng | False timeouts tăng, breaker reject sai, giao dịch trùng | Quay về policy an toàn đã kiểm chứng, điều chỉnh từng mức |
| **Scale replicas/workers** | Ready/serving thực sự tăng, completed valid requests tăng, downstream còn headroom | DB connection, quota, hot shard, backlog hoặc tỷ lệ lỗi xấu hơn | Dừng tăng, giảm concurrency/drain trước khi hạ replica khi cần |

Bảng chỉ nêu ví dụ; mỗi dịch vụ cần ngưỡng, cửa sổ và owner cụ thể theo SLO, topology và nghĩa vụ nghiệp vụ.

## 9. Kết hợp thành công và điều kiện dừng với Incident Command

### Bước 1 — IC nêu mục tiêu giảm thiểu, không nêu sẵn một lệnh

Mục tiêu nên là **kết quả**: “Tỷ lệ thanh toán hoàn tất đúng trở về mức chấp nhận; không phát sinh giao dịch trùng; giữ database dưới giới hạn nguy hiểm”. Lệnh “scale thêm 10 pod” chỉ là một phương án đạt mục tiêu, không phải định nghĩa của thành công.

### Bước 2 — Technical lead lập giả thuyết và hợp đồng thay đổi

Viết rõ:

- **Hiện tượng:** tín hiệu nào cho thấy lỗi đang lan truyền?
- **Giả thuyết:** đường lỗi nào sẽ được cắt hoặc capacity nào được bổ sung?
- **Phạm vi:** dịch vụ, region, tenant, workload, revision và thời gian áp dụng.
- **Dự kiến thành công:** chỉ số kỹ thuật và nghiệp vụ nào thay đổi, trong cửa sổ nào?
- **Safety guardrails:** điều bất biến nào không được phá?
- **Điều kiện dừng:** khi nào không tiếp tục, ai được quyền quyết định?
- **Hoàn nguyên/đổi phương án:** làm gì nếu giả thuyết sai hoặc dữ liệu có rủi ro?

Nếu có thời gian, chuẩn bị kịch bản “nếu A đúng thì tiếp tục, nếu B xuất hiện thì dừng, nếu C xuất hiện thì gọi owner dữ liệu”; không cần đợi có root cause hoàn chỉnh mới bắt đầu giảm thiểu.

### Bước 3 — Phân vai

- **Incident Commander:** chốt ưu tiên, quy tắc dừng, phạm vi, mốc đánh giá và quyết định tiếp tục/đổi phương án.
- **Technical lead / on-call:** sở hữu thay đổi, xác minh config thực sự có hiệu lực, quan sát SLI, guardrails và đường hoàn nguyên.
- **Communications lead:** thông báo thay đổi trạng thái phục vụ, nhóm bị ảnh hưởng và thời điểm cập nhật tiếp.
- **Owner nghiệp vụ/dữ liệu/bảo mật:** đánh giá khi phương án liên quan thanh toán, quyền truy cập, writer, retention hoặc hành động khó đảo ngược.
- **Scribe / người ghi nhật ký (nếu có):** ghi timestamp, giả thuyết, bằng chứng, lệnh/config trước–sau và quyết định.

Không cần tạo vai trò hình thức cho một sự cố nhỏ, nhưng **phải rõ ai quyết định và ai thực hiện**. Trong sự cố lớn, tránh nhiều on-call đồng thời thay flag, routing, quota và database mà không có điều phối.

### Bước 4 — Chọn thời điểm đánh giá lại

IC cần xác định:

- **Mốc kiểm tra propagation:** cấu hình đã thực sự tới instance/client chưa.
- **Mốc kiểm tra tác dụng:** metric kỹ thuật có thay đổi theo giả thuyết chưa.
- **Mốc kiểm tra nghiệp vụ:** đủ số request/giao dịch và thời gian chưa để kết luận.
- **Mốc review workaround:** trạng thái suy giảm, backlog/TTL, quota, owner và thời điểm bàn giao ca.

Nếu thấy **dữ liệu sai hoặc hệ thống đích quá tải nghiêm trọng**, không chờ đến mốc review đã hẹn mới dừng.

### Bước 5 — Ghi quyết định giữ, dừng hay đổi phương án

Một log quyết định có thể ngắn nhưng phải truy vết được:

> “14:12: IC duyệt tắt gợi ý ở backend, phạm vi product API production. Kỳ vọng request tới recommender giảm và checkout p95 phục hồi; guardrail là giá và trạng thái đơn đúng. 14:16: nhánh gọi đã giảm, DB pool còn cao do retry khác. 14:20: checkout chưa cải thiện; dừng mở rộng các thay đổi flag, technical lead chuyển điều tra retry. Tiếp tục giữ flag OFF vì bật lại sẽ tái tạo tải không thiết yếu. Cập nhật người dùng: gợi ý còn tạm ngừng.”

Đây là ví dụ ghi nhật ký, không chứng minh quyết định đúng cho mọi hệ thống. Giá trị của nó là **liên kết giả thuyết → bằng chứng → quyết định tiếp theo**.

## 10. Ví dụ xuyên suốt: tắt tính năng phụ để bảo vệ checkout

**Bối cảnh giả định:** Một dịch vụ thương mại điện tử có Recommendation API là tính năng tùy chọn. Recommendation bị timeout, làm Product API giữ connection lâu và ảnh hưởng chung đến checkout. Nhánh backend không gọi recommendation đã được kiểm thử; đội trực có feature flag để tắt nhanh. Mọi số liệu sau chỉ để **diễn tập cách đặt tiêu chí**, không phải chuẩn cho production.

### Hợp đồng thay đổi trước khi thực thi

| Thành phần | Ví dụ đã điền |
|---|---|
| **Thay đổi** | Đặt `recommendations_enabled=false` ở backend trong phạm vi production |
| **Giả thuyết** | Bỏ lời gọi tùy chọn sẽ giảm in-flight và connection pressure |
| **Thành công kỹ thuật** | Request mới sang Recommendation giảm rõ rệt sau propagation, không còn nhánh nội bộ gọi ngoài dự kiến |
| **Thành công người dùng** | Tỷ lệ checkout hoàn tất hợp lệ phục hồi về phạm vi mục tiêu của đội; latency p95 giảm có bằng chứng trên request gốc |
| **An toàn** | Giá, tồn kho, tính tiền, quyền truy cập và trạng thái thanh toán không bị thay đổi trái hợp đồng |
| **Không lan rộng** | Database, vùng/tenant còn khỏe không tăng lỗi; không tạo backlog ngoài kiểm soát |
| **Dừng** | Checkout tiếp tục xấu đi sau đủ mẫu; phát sinh lỗi dữ liệu; hoặc feature OFF không chặn được lời gọi |
| **Hoàn nguyên** | Lưu trạng thái flag cũ, nhưng **chỉ bật lại** khi Recommendation phục hồi và canary được xác minh; nếu phương án thất bại, đổi hướng cô lập thay vì bật lại bừa |
| **Owner** | IC chốt quyết định; Product on-call thao tác; Checkout/Data on-call kiểm chứng; Comms cập nhật |

### Chuỗi quan sát

| Mốc | Bằng chứng minh họa | Kết luận / hành động |
|---|---|---|
| 10:00 | Checkout success giảm, Product p95 tăng, DB connection gần trần | Mở sự cố, xác định tác động người dùng |
| 10:04 | Trace chỉ ra Product chờ Recommendation, hai luồng cùng chia sẻ tài nguyên | Giả thuyết rõ hơn, chốt phương án OFF |
| 10:07 | IC phê duyệt flag OFF, lưu cấu hình trước | Bắt đầu thao tác |
| 10:09 | Console báo flag OFF, nhưng request Recommendation vẫn còn từ một nhóm worker | **Chưa thể kết luận có hiệu lực đầy đủ** |
| 10:12 | Đã xác minh client/backend rollout; request Recommendation gần như hết, trừ số in-flight đã biết | Điều kiện kỹ thuật đạt trong phạm vi đã chốt |
| 10:16 | DB connection giảm, checkout hoàn tất hợp lệ cải thiện, không có bất thường dữ liệu | Bước đầu có bằng chứng giảm tác động |
| 10:25 | Cửa sổ theo dõi đủ đại diện, vùng khác ổn định; gợi ý vẫn bị tắt | Có thể báo core service phục hồi **với suy giảm tính năng phụ** |
| Sau đó | Sửa timeout/retry của Recommendation, kiểm thử bật lại 1 phần | Tiếp tục khôi phục đầy đủ và xử lý nguyên nhân lâu dài |

### Nếu sau OFF, checkout vẫn lỗi thì sao?

Không lặp lại thao tác OFF hay tuyên bố thành công chỉ vì request Recommendation giảm. Cần kiểm tra **retry ở tầng khác, connection bị giữ bởi request cũ, lock wait hoặc một dependency khác**. Có thể giữ flag OFF vì nó đã cắt tải phụ một cách an toàn, đồng thời áp dụng phương án khác. **Dừng đánh giá phương án đầu tiên khác với buộc phải đảo toàn bộ thay đổi.**

## 11. Ví dụ có thể hoàn nguyên một phần: tăng worker xử lý backlog

**Bối cảnh giả định:** Hệ thống xuất hóa đơn xử lý công việc độc lập qua queue bền vững. Backlog tăng, CPU worker gần trần, storage API còn headroom. Đội trực cân nhắc tăng worker từ 8 lên 12.

**Tiêu chí thành công** có thể gồm: completed invoices/minute tăng, tuổi message lâu nhất giảm, storage quota không bị vượt, không có hóa đơn trùng và luồng giao dịch khác không bị chậm. **Điều kiện dừng**: storage bắt đầu 429/503, worker mới không tăng throughput, DLQ tăng bất thường hoặc queue xử lý sai thứ tự nếu nghiệp vụ đòi hỏi thứ tự.

**Phương án hoàn nguyên:** không nhất thiết kill 4 worker mới ngay. Trước hết **dừng nhận job mới ở những worker cần rút**, cho job đang chạy hoàn tất/checkpoint theo semantics của queue, bảo đảm ACK/lease/idempotency đúng, sau đó hạ concurrency/replica. Giảm quá nhanh có thể tạo xử lý trùng và mất trạng thái công việc. Nếu mỗi worker đều gọi chung một API có quota, việc siết concurrency trước khi scale down cũng có thể an toàn hơn.

### Trường hợp backlog giảm không đủ kết luận

Queue có thể giảm vì message bị **xóa, hết TTL hoặc chuyển DLQ**, không phải do hóa đơn đã được tạo đúng. Cần đối soát giữa số job đã nhận, đã hoàn tất, đã bị từ chối và trạng thái đầu ra. Với tác vụ có tác dụng phụ, một lời gọi thành công nhưng ACK thất bại vẫn có thể bị chạy lại; phải kiểm tra chống trùng.

## 12. Ví dụ không thể quay lui đơn giản: failover database và region

**Bối cảnh giả định:** Region A là writer chính, region B nhận bản sao bất đồng bộ. Region A mất liên lạc với hệ thống điều phối; người dùng không tạo được đơn hàng. Đội ứng trực cân nhắc chuyển traffic và writer sang B.

Những tiêu chí **quan trọng hơn latency**:

- Có bằng chứng cơ chế **writer fencing/quorum** bảo đảm chỉ một nơi được quyền ghi.
- Có đánh giá replication lag, RPO/RTO, các giao dịch ACK nhưng chưa được sao chép và quyền ghi mới.
- Đích B có khả năng phục vụ, dữ liệu/schema/config hợp lệ và đủ capacity.
- Có phương án xử lý request trạng thái chưa rõ và đối soát hậu quả sau failover.
- Có người phụ trách dữ liệu phê duyệt bước stateful, IC điều phối thời điểm mở traffic.

**Điều kiện dừng trước khi promote:** không thể chứng minh writer A đã bị fencing, replication không đạt mức chấp nhận, B chưa có dữ liệu bắt buộc hoặc capacity, hoặc chưa có cơ chế đối soát. Khi đó có thể cần tạm từ chối ghi có giải thích, phục vụ đọc đã kiểm chứng nếu phù hợp, và tiếp tục runbook DR.

**Hoàn nguyên:** Sau khi B đã nhận ghi, việc đảo DNS về A **không phải** rollback an toàn. Cần quyết định failback dựa trên đồng bộ dữ liệu, writer ownership, fencing, trạng thái giao dịch và kiểm tra capacity. Đôi khi an toàn nhất là giữ B làm primary cho tới khi một quy trình failback riêng được hoàn tất.

Đây là lý do phải đánh giá **tính đảo ngược trước khi thao tác**, thay vì chỉ chuẩn bị một lệnh “undo”.

## 13. Ví dụ khó: sửa lỗi dữ liệu bằng thay đổi không đảo ngược

Một batch job đã ghi dữ liệu không đúng vào nhiều bản ghi, một phần thao tác còn gọi hệ thống thanh toán bên ngoài. Đội đề nghị rollback deployment và restore snapshot ngay lập tức.

Rollback code có thể **ngăn bug tiếp tục chạy**, nhưng không làm các giao dịch đã thực hiện biến mất. Restore snapshot toàn bộ có thể xóa các bản ghi hợp lệ được thêm sau snapshot. Một số tác dụng bên ngoài chỉ có thể được **bù trừ** (ví dụ hoàn tiền theo nghiệp vụ), và việc đó cũng cần audit, phê duyệt, đối soát.

Trong trường hợp này:

1. **Ngăn nguồn ghi sai** và bảo toàn log, ID giao dịch, timestamp, bằng chứng đối soát.
2. **Xác định phạm vi dữ liệu sai** theo khóa nghiệp vụ và lịch sử thay đổi.
3. **Phân loại thao tác có thể đảo**, không thể đảo và cần action bù.
4. **Chọn kế hoạch sửa dữ liệu** với owner nghiệp vụ/dữ liệu, kiểm thử trên tập mẫu và theo dõi ảnh hưởng trước khi mở rộng.
5. **Xác minh** dữ liệu sau sửa và kết quả với hệ thống bên thứ ba; không dùng “script chạy exit code 0” làm bằng chứng duy nhất.

Quy tắc chung: **không áp dụng “restore” như rollback mặc định cho hệ thống ghi dữ liệu sống**. Nếu cần phục hồi dữ liệu, thực hiện theo quy trình chuyên biệt bảo vệ các ghi hợp lệ và nghĩa vụ nghiệp vụ.

## 14. Xây dựng một “hợp đồng giảm thiểu” ngắn gọn

Khi sự cố đang diễn ra, không cần viết tài liệu dài. Một đoạn thống nhất trong incident channel có thể đủ để tránh quyết định mơ hồ:

> **Thao tác:** giảm concurrency report worker từ mức hiện tại xuống quota đã kiểm thử, trong production region A.
>
> **Giả thuyết:** report đang tranh DB connection với checkout; giảm report query sẽ cải thiện completed checkout.
>
> **Thành công:** report QPS giảm, DB connection/lock wait trở về mức an toàn, tỉ lệ giao dịch checkout hoàn tất đúng tăng, queue age báo cáo còn trong giới hạn.
>
> **Dừng:** checkout không cải thiện sau cửa sổ đủ đại diện, hoặc queue báo cáo gần deadline/retention, hoặc dữ liệu có dấu hiệu bị mất/trùng.
>
> **Hoàn nguyên/đi tiếp:** nếu phải tăng lại report, tăng từng bước theo DB headroom; nếu chưa an toàn, giữ quota thấp và xử lý backlog có ưu tiên, với owner và mốc review rõ ràng.

Tài liệu phải có **giá trị trước–sau và mốc thời gian thật** khi thao tác. Một thay đổi không có trạng thái ban đầu thường khó truy vết và càng khó quay về chính xác.

## 15. Mẫu runbook YAML cho tiêu chí, điều kiện dừng và hoàn nguyên

Mẫu này dùng để **ghi quyết định**, không phải cấu hình thực thi và không thay quy trình chuyên biệt của hệ thống. Các ngưỡng dưới dạng chuỗi là chỗ cần điền bằng số liệu dịch vụ đã kiểm chứng:

```yaml
incident_id: "INC-EXAMPLE-911"
service: "checkout-platform"
phase: "impact_mitigation"
chapter: "Giảm thiểu tác động"
incident_commander: "IC ca trực"
technical_owner: "On-call backend"
communications_owner: "Communications lead"
data_owner: "Owner dữ liệu khi có thao tác stateful"
decision:
  hypothesis: "Đường Recommendation đồng bộ làm tăng thời gian chờ checkout"
  desired_change: "Tắt backend recommendation call bằng feature flag"
  scope: "Production, endpoint product/checkout đã xác minh"
  previous_state: "Lưu giá trị flag, revision, rollout, thời gian"
  proposed_state: "recommendations_enabled=false"
  reversibility: "Có thể đảo cấu hình; phải xác minh an toàn khi bật lại"
evidence_before:
  - "SLO/SLI checkout, p95/p99 và tỷ lệ hoàn tất trên request gốc"
  - "Request thực tế tới Recommendation, attempts và in-flight"
  - "DB pool, queue age và lỗi theo region/tenant"
  - "Giao dịch trùng/thiếu và trạng thái chưa rõ"
success_criteria:
  configuration:
    - "Flag revision mới có hiệu lực ở đúng client/backend"
  behavior:
    - "Lời gọi mới tới Recommendation giảm theo phạm vi dự kiến"
    - "Connection/in-flight ở bottleneck giảm"
  business:
    - "Checkout hoàn tất hợp lệ đạt ngưỡng được owner dịch vụ xác nhận"
    - "Latency/tỷ lệ lỗi người dùng hồi phục trong cửa sổ đủ mẫu"
  safety:
    - "Không bỏ kiểm tra giá, tồn kho, quyền hoặc thanh toán"
    - "Không có giao dịch trùng/thiếu do biện pháp này"
    - "Region/tenant khỏe không bị kéo lỗi"
evaluation:
  propagation_check: "Mốc xác nhận flag thực sự áp dụng"
  minimum_window: "Cửa sổ theo chu kỳ tải và lỗi thực tế"
  sample_requirement: "Số request đủ đại diện, theo scope"
  review_at: "Mốc do IC ấn định"
stop_conditions:
  - "Checkout success rate không cải thiện sau khi đủ mẫu"
  - "Bottleneck không giảm dù đã áp dụng thay đổi"
  - "Xuất hiện lỗi giá, quyền, dữ liệu hoặc giao dịch"
  - "Lỗi lan sang tenant/region hoặc downstream khác"
  - "Mất khả năng quan sát điều kiện an toàn"
immediate_protection:
  - "Nếu ghi sai hoặc dữ liệu không an toàn, chặn nguồn gây hại"
  - "Escalate owner dữ liệu/nghiệp vụ theo runbook"
reversal:
  owner: "On-call được IC chỉ định"
  preconditions:
    - "Trạng thái cũ còn an toàn và phụ thuộc đã đủ năng lực"
    - "Dữ liệu/phiên giao dịch còn tương thích"
    - "Có kế hoạch kiểm chứng khi bật lại"
  actions:
    - "Chọn giữ flag OFF nếu bật lại sẽ tái tạo lỗi"
    - "Nếu an toàn, bật lại theo canary và quan sát"
    - "Không đảo config stateful khi chưa có runbook riêng"
  validate:
    - "Config/hành vi thực sự trở về phạm vi dự định"
    - "Luồng người dùng, downstream và dữ liệu còn an toàn"
alternative_if_not_reversible:
  - "Giữ trạng thái bảo vệ và chọn cách cô lập khác"
  - "Roll forward bằng bản sửa đã kiểm thử"
  - "Thực hiện đối soát hoặc bước bù theo owner nghiệp vụ"
remaining_risk:
  - "Recommendation vẫn không khả dụng khi flag OFF"
  - "Request cũ hoặc backlog cần được theo dõi"
handoff:
  - "Trạng thái hiện tại, owner, mốc review và điều kiện gỡ"
  - "Các giao dịch pending, job tồn và hậu quả dữ liệu"
follow_up:
  - "Điều tra nguyên nhân gốc và kiểm thử đường OFF/ON"
  - "Cải thiện SLI, guardrails, runbook và diễn tập"
  - "Postmortem không đổ lỗi"
```

Runbook vận hành thật phải liên kết đến dashboard, công cụ thực hiện, quyền phê duyệt, hướng dẫn rollout/rollback và cơ chế cảnh báo. Không đưa secret, token, dữ liệu cá nhân hoặc khóa khách hàng vào nhật ký công khai.

## 16. Khi metric và bằng chứng mâu thuẫn

Trong sự cố thường gặp các tình huống:

| Dấu hiệu | Kết luận vội vàng cần tránh | Cách kiểm tra |
|---|---|---|
| CPU giảm sau tắt worker | “Biện pháp đã thành công” | Checkout có phục hồi? DB lock còn không? Backlog và deadline thế nào? |
| 5xx giảm sau bật breaker | “Phụ thuộc khỏe lại” | Bao nhiêu lời gọi bị chặn trước khi gửi? User success rate thế nào? |
| Queue giảm sau scale consumer | “Đã xử lý hết việc” | Có message bị xóa, hết TTL, vào DLQ hoặc xử lý trùng không? |
| Route weight về 0 | “Không còn người dùng bị lỗi” | Sticky session, WebSocket, direct traffic và worker nền còn không? |
| Pod Ready tăng | “Năng lực phục vụ tăng tương ứng” | Có Serving traffic thật? DB connection và vendor quota có sát trần? |
| Latency p95 giảm | “Người dùng nhanh hơn” | Các request timeout/từ chối có còn trong mẫu số không? |
| Error budget còn đủ | “Có thể tiếp tục thay đổi không giới hạn” | Dữ liệu có đúng, blast radius có lan, rủi ro khó đảo ngược? |

**Không quy tất cả vào một “health score”.** Những tiêu chí về an toàn dữ liệu và quyền truy cập thường là *hard guardrails*: không được bù bằng điểm latency hoặc CPU tốt. Nếu quan sát thiếu một guardrail thiết yếu, ghi trạng thái chưa xác minh và chọn bước phù hợp với rủi ro.

### So sánh trước–sau có thể bị nhiễu

Traffic ban ngày khác ban đêm, các request có chi phí khác nhau, một lần giảm tải do khách hàng tự bỏ cuộc có thể trùng với lúc thay đổi flag. Vì vậy:

- Gắn **timestamp** rõ cho từng bước, lấy dữ liệu của cùng loại request và cùng nhóm người dùng.
- Xem cả **lượng request gốc** và thông lượng hoàn tất, không chỉ phần trăm lỗi.
- Ghi yếu tố khác đổi cùng lúc: rollout, autoscaler, traffic shift, thay đổi ở vendor.
- Nếu cần, so sánh nhóm không chịu thay đổi để phát hiện xu hướng toàn hệ thống.
- Nêu mức độ chắc chắn của kết luận: “sau thay đổi có cải thiện phù hợp giả thuyết” khác với “đã chứng minh một nguyên nhân gốc duy nhất”.

## 17. Quản lý rollback trong các hệ thống tự động

Hệ thống có HPA, autoscaling, service mesh, auto-healing, canary controller hoặc feature flag propagation có thể **tự thay đổi cấu hình** trong lúc on-call thao tác.

Ví dụ:

- On-call giảm số replica, nhưng HPA lại tăng vì CPU cao.
- Đội ứng trực hạ trọng số revision lỗi, nhưng rollout controller tiếp tục tăng tỷ trọng theo lịch.
- Breaker mở ở một instance nhưng các instance khác vẫn gửi request.
- DNS được đổi, nhưng một phần client còn dùng cache hoặc kết nối cũ.

Phương án giảm thiểu phải kiểm tra **chủ sở hữu của trạng thái mong muốn** và thứ tự áp dụng giữa các controller. Nếu cần tạm ngừng một automation, ghi rõ owner, điều kiện gỡ và phạm vi. Tránh để hai bộ điều khiển tranh nhau liên tục rồi dùng “cấu hình đã lưu” làm bằng chứng thành công.

**Rollback tự động** chỉ nên dựa vào tín hiệu đủ đáng tin và hành động có tính đảo ngược đã kiểm thử. Với migration dữ liệu, chuyển writer, chi trả hoặc xóa dữ liệu, cơ chế rollback tự động ngây thơ có thể gây hại hơn thao tác ban đầu.

## 18. Truyền thông: nói rõ mức độ đã xác nhận

Thông điệp ứng cứu không nên chỉ nói “đã rollback” hay “đã giảm tải”. Bên liên quan cần biết **trạng thái phục vụ hiện tại, tác động còn lại và bước xác minh tiếp theo**.

Ví dụ cập nhật khi vừa thực hiện:

> “Đội ứng trực đã chuyển request mới khỏi revision nghi lỗi. Thay đổi routing đã được ghi nhận; chúng tôi đang xác minh lưu lượng thực tế, tình trạng checkout và các kết nối đang mở. Chưa xác nhận dịch vụ khôi phục. Bản cập nhật tiếp theo theo mốc do Incident Commander thống nhất.”

Ví dụ cập nhật khi đã giảm tác động:

> “Tỷ lệ đặt hàng hợp lệ và độ trễ đã cải thiện trong cửa sổ theo dõi. Một phần tính năng gợi ý đang tạm tắt; đội tiếp tục kiểm tra giao dịch pending và tính ổn định của database. Hiện có bằng chứng khôi phục luồng chính, nhưng chưa khôi phục đầy đủ mọi tính năng.”

Ví dụ khi phải dừng/đổi phương án:

> “Thay đổi vừa thực hiện chưa mang lại mức cải thiện mong đợi và tạo áp lực bổ sung lên hạ nguồn. Đội đã dừng mở rộng thay đổi, đang giữ cấu hình bảo vệ an toàn trong khi đánh giá phương án thay thế. Chúng tôi sẽ cập nhật khi có bằng chứng mới về phạm vi ảnh hưởng.”

Không công bố ETA thiếu cơ sở. Khi có rủi ro trạng thái thanh toán chưa rõ, hướng dẫn người dùng kiểm tra trạng thái qua kênh tin cậy thay vì gửi lại cùng thao tác liên tục.

## 19. Bài tập thực hành

### Bài tập A — Biến câu nói mơ hồ thành tiêu chí đo được

Một on-call đề nghị: “Scale từ 10 lên 20 pod, nếu CPU đẹp hơn là thành công”.

**Yêu cầu:** Viết tối thiểu ba tiêu chí, một điều kiện dừng và một cách quay lui.

*Gợi ý:* Cần nêu tình trạng Ready/Serving của pod, tỷ lệ hoàn tất hành trình người dùng và độ trễ; kiểm tra connection pool, quota hạ nguồn và dữ liệu. Dừng nếu downstream xấu đi hoặc completed transactions không tăng; giảm replica sau drain an toàn nếu cần, không kill job đang xử lý chỉ để trả số pod về 10.

### Bài tập B — Error rate giảm do loại request khỏi mẫu

Trước rate limit: 10.000 yêu cầu gốc, 8.500 giao dịch hoàn tất. Sau rate limit: 10.000 yêu cầu gốc, 2.500 bị 429, 7.200/7.500 yêu cầu được nhận hoàn tất.

**Câu hỏi:** Tỷ lệ thành công trên nhóm được nhận tăng hay giảm? Tỷ lệ hoàn tất trên nhu cầu gốc tăng hay giảm? Có đủ để báo khôi phục không?

*Gợi ý:* Trước là \(8.500/10.000=85\%\). Sau, nhóm được nhận là \(7.200/7.500=96\%\) nhưng trên nhu cầu gốc là \(7.200/10.000=72\%\). Không thể báo cải thiện trải nghiệm tổng chỉ dựa trên nhóm được nhận; phải đánh giá lớp ưu tiên, tác dụng rate limit và SLO thực tế.

### Bài tập C — Pause consumer và TTL

Consumer được pause giúp DB ổn định, nhưng queue có 200.000 job tồn, tuổi message lâu nhất đang tiến gần thời hạn lưu giữ. Producer vẫn tạo 300 job/giây; tốc độ xử lý an toàn khi mở lại 400 job/giây.

**Câu hỏi:** Điều kiện dừng nào nên kích hoạt? Khôi phục ra sao?

*Gợi ý:* Backlog chỉ tiêu chậm theo công suất ròng 100 job/giây, lý thuyết cần khoảng 2.000 giây chỉ để xử lý số job tồn, chưa tính lỗi. Nếu TTL không cho phép, cần escalation và chiến lược giảm nguồn/ưu tiên/thay đổi capacity đã kiểm chứng. Không xóa queue; cần đo age, hạn nghiệp vụ, ACK và idempotency.

### Bài tập D — Flag OFF không giảm timeout

Recommendation flag đã OFF trên dashboard; p95 checkout không cải thiện và log còn cho thấy service nền vẫn gọi Recommendation.

**Câu hỏi:** Đây là thất bại ở lớp nào? Có nên bật flag ON ngay?

*Gợi ý:* Config được ghi nhận nhưng hành vi không đầy đủ vì một đường gọi còn hoạt động. Dừng mở rộng kết luận, điều tra phạm vi flag và worker, có thể giữ OFF nếu đang giảm phần tải khác; chỉ bật lại khi an toàn. Cần bằng chứng request thực tế và outcome checkout.

### Bài tập E — Đảo DNS sau failover writer

Region B đã trở thành writer và nhận giao dịch mới. Region A hoạt động trở lại, đội muốn đảo DNS về A để giảm chi phí.

**Câu hỏi:** Vì sao đây không phải rollback đơn giản? Điều kiện an toàn là gì?

*Gợi ý:* Dữ liệu A/B có thể khác nhau; writer ownership phải rõ. Cần fencing, replication/đối soát, quy trình failback, kiểm tra capacity, RPO và tác động request in-flight. Không chỉ đảo DNS hoặc mở ghi song song.

### Bài tập F — Điều kiện kết thúc sự cố và hậu quả còn tồn

Checkout đã phục hồi sau khi giới hạn job báo cáo, nhưng 50.000 job chưa chạy và một số giao dịch thanh toán chưa được đối soát.

**Câu hỏi:** Có thể báo core service recovered không? Có thể báo fully restored không?

*Gợi ý:* Có thể báo luồng chính phục hồi nếu có số liệu đủ và dữ liệu an toàn trong phạm vi đã xác minh, **đồng thời nêu rõ các giới hạn**. Không kết luận khôi phục đầy đủ khi backlog và giao dịch chưa rõ chưa có kế hoạch/xác nhận. Cần owner, thời hạn xử lý và mốc thông tin tiếp.

## 20. Checklist quyết định trước–trong–sau thay đổi

**Trước khi thao tác**

- [ ] Xác định mức nghiêm trọng, đối tượng bị ảnh hưởng và rủi ro dữ liệu.
- [ ] Viết giả thuyết: biện pháp cắt đường lỗi hoặc bổ sung capacity nào?
- [ ] Chốt **SLI nghiệp vụ**, metric kỹ thuật, guardrail và phạm vi theo region/tenant/endpoint.
- [ ] Xác định baseline, ngưỡng chấp nhận, cửa sổ quan sát và lượng mẫu tối thiểu.
- [ ] Ghi **điều kiện dừng**, trigger escalation và mức nguy cơ buộc chặn ngay.
- [ ] Ghi trạng thái cấu hình trước, lệnh/quy trình hoàn nguyên và tính đảo ngược của dữ liệu.
- [ ] Chỉ định IC, người thực hiện, người xác minh và mốc cập nhật truyền thông.

**Trong khi thao tác**

- [ ] Ghi timestamp, actor, cấu hình trước–sau, phạm vi và những thay đổi đồng thời.
- [ ] Xác nhận cấu hình đã **thực sự có hiệu lực**, không chỉ console báo thành công.
- [ ] Đo hành trình người dùng, nhu cầu gốc, retry, load downstream và tác động dữ liệu.
- [ ] So sánh với guardrails; nếu tín hiệu gây hại xuất hiện, **dừng hoặc chặn nguồn nguy hiểm ngay**.
- [ ] Nếu chưa đạt mục tiêu, đánh giá lại giả thuyết; không hoàn nguyên mù quáng khi trạng thái cũ không an toàn.

**Sau khi giảm tác động**

- [ ] Ghi rõ trạng thái mitigated/core recovered/fully restored theo định nghĩa nội bộ.
- [ ] Theo dõi đủ cửa sổ đại diện, kể cả kết nối tồn dư, queue age và tải theo chu kỳ.
- [ ] Đối soát giao dịch pending, job thiếu/trùng, dữ liệu và nhóm khách hàng còn chịu ảnh hưởng.
- [ ] Giữ owner và timebox cho mọi workaround; mở lại/failback theo giai đoạn có ngưỡng dừng.
- [ ] Cập nhật runbook, dashboard, cảnh báo, postmortem không đổ lỗi và kịch bản diễn tập.

## Ghi nhớ

**Mỗi biện pháp giảm thiểu là một thử nghiệm vận hành có rủi ro.** Trước khi thực hiện, hãy định nghĩa **thành công bằng kết quả người dùng và tính đúng đắn**, **dừng bằng các guardrail và tín hiệu không đạt**, còn **hoàn nguyên bằng một trạng thái an toàn đã được kiểm chứng**. Đừng đánh đồng lệnh chạy thành công với dịch vụ khôi phục, hay nút Undo với khả năng đảo ngược các tác dụng lên dữ liệu.

Trong Incident Command, việc ghi giả thuyết, metric, ngưỡng, owner và mốc kiểm tra giúp đội ứng trực phản ứng nhanh mà vẫn kiểm soát được hậu quả. Sau sự cố, các bằng chứng và quyết định này trở thành đầu vào trực tiếp cho postmortem không đổ lỗi, cải tiến runbook, kiểm thử khả năng quay lui và diễn tập ứng phó lần tiếp theo.
