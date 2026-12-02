# Xây dựng chính sách ứng phó và tiêu chí tuyên bố sự cố

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

Một cảnh báo CPU cao có thể tự hết sau vài phút. Nhưng tỷ lệ thanh toán thành công giảm mạnh trong một sự kiện bán hàng, dữ liệu đơn hàng có dấu hiệu sai lệch hoặc một dịch vụ xác thực không thể cấp phiên cho khách hàng lại cần cơ chế ứng phó có điều phối ngay. Nếu từng người trực tự quyết định theo cảm tính khi nào “đã là incident”, đội kỹ thuật có thể chậm gọi người hỗ trợ, bỏ sót truyền thông hoặc ngược lại kích hoạt báo động lớn cho mọi sự kiện nhỏ.

**Chính sách ứng phó sự cố** (incident response policy) là tập quy tắc đã được tổ chức chấp thuận về **khi nào kích hoạt quy trình incident, ai được tuyên bố và phân cấp, vai trò được huy động, cách truyền thông, các quyền hạn cần thiết, tiêu chí khôi phục và cách học từ sự cố**. Chính sách cần đủ rõ để người trực hành động khi chưa biết nguyên nhân gốc; đủ linh hoạt để điều chỉnh khi bằng chứng mới xuất hiện.

Bài học này tập trung vào việc **thiết kế và áp dụng** chính sách trong bối cảnh dịch vụ DevOps/SRE. Việc phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi và cải tiến runbook đều cần các điểm ra quyết định rõ từ giai đoạn chuẩn bị.

**Sau bài học, người học có thể:**

1. Phân biệt cảnh báo, sự kiện bất thường, incident và hành động **tuyên bố incident**.
2. Đặt tiêu chí kích hoạt theo ảnh hưởng người dùng/nghiệp vụ, rủi ro dữ liệu và tín hiệu kỹ thuật với ngưỡng minh bạch.
3. Xây dựng ma trận severity tham khảo, có cơ chế xử lý trường hợp chưa chắc chắn và thay đổi mức độ theo thời gian.
4. Xác định quyền tuyên bố, quyền điều phối, tuyến trực, leo thang và trách nhiệm của Incident Commander (IC).
5. Quy định nhịp truyền thông, giới hạn quyền thực hiện thay đổi khẩn, tiêu chí khôi phục và đóng incident.
6. Áp dụng chính sách trong tình huống thực tế, ghi nhận quyết định có thể kiểm chứng và diễn tập để cải tiến.

## 1. Chính sách trả lời những câu hỏi nào?

Trong một ca trực, người mới cần tìm được câu trả lời cho các câu hỏi sau trong **một tài liệu chính sách dễ tra cứu**:

| Câu hỏi | Nội dung cần có trong chính sách |
| --- | --- |
| Đây có phải incident cần tuyên bố không? | Định nghĩa phạm vi, điều kiện kích hoạt định lượng và định tính |
| Có cần biết chính xác nguyên nhân rồi mới tuyên bố không? | Quy tắc quyết định khi bằng chứng còn thiếu, khai báo tạm thời |
| Mức nghiêm trọng là gì? | Ma trận severity theo ảnh hưởng hiện tại, không chỉ theo tên dịch vụ |
| Ai được phép tuyên bố và điều chỉnh severity? | Quyền của người trực, IC, người quản lý trực và cơ chế thay thế |
| Nếu không ai phản hồi, ai chịu trách nhiệm tiếp tục? | Primary/backup on-call, giới hạn thời gian và tuyến leo thang |
| Ai chỉ huy, ai điều tra và ai thông báo? | Vai trò, nguyên tắc phân công và quyền quyết định |
| Khi nào cần thông tin cho khách hàng hoặc bộ phận liên quan? | Ngưỡng kích hoạt, người duyệt, kênh và lịch cập nhật |
| Khi nào có thể hạ mức hoặc đóng incident? | Điều kiện bằng chứng khôi phục end-to-end và công việc còn tồn |
| Sau khi đóng thì làm gì? | Lưu timeline, postmortem không đổ lỗi và theo dõi cải tiến |

Chính sách là **quy tắc ra quyết định và trách nhiệm chung**. Runbook là **hướng dẫn thao tác cụ thể** cho một loại lỗi hoặc dịch vụ. Dashboard, alert rule, service catalog và lịch trực cung cấp dữ liệu để thực hiện chính sách. Cần liên kết các phần này nhưng không sao chép thông tin dễ thay đổi thành nhiều nguồn mâu thuẫn.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Signal / Alert (tín hiệu/cảnh báo)** | Một điều kiện giám sát vượt ngưỡng hoặc hành vi bất thường đã được phát hiện | Tỷ lệ 5xx vượt ngưỡng trong 5 phút |
| **Event / Anomaly (sự kiện/bất thường)** | Thay đổi quan sát được, có thể bình thường hoặc cần điều tra | Tải tăng đột ngột do chiến dịch marketing |
| **Incident (sự cố dịch vụ)** | Gián đoạn, suy giảm hoặc rủi ro có ý nghĩa đối với khả năng cung cấp dịch vụ, dữ liệu hay nghĩa vụ vận hành | Người dùng không đặt được đơn; dữ liệu thanh toán không nhất quán |
| **Incident declaration (tuyên bố sự cố)** | Hành động chính thức kích hoạt cơ chế điều phối, ghi nhận và truyền thông theo chính sách | Mở incident, chỉ định IC và thông báo nhóm liên quan |
| **Severity (mức nghiêm trọng)** | Mức độ ảnh hưởng/khẩn cấp của incident đang diễn ra theo tiêu chí tổ chức | SEV-1, SEV-2, SEV-3 |
| **Priority (ưu tiên xử lý)** | Thứ tự phân bổ công việc hoặc ticket; có thể liên quan nhưng không đồng nhất severity | P1 trong backlog có thể chưa phải một incident đang diễn ra |
| **Major incident** | Nhóm sự cố lớn cần quy trình điều phối, truyền thông hoặc phê duyệt đặc biệt | Sự cố trên nhiều vùng làm gián đoạn một chức năng cốt lõi |
| **Mitigated / Recovered / Resolved** | Đã giảm tác động / đã đạt tiêu chí phục hồi / đã hoàn tất điều kiện kết thúc quản lý incident | Rollback giảm lỗi, kiểm thử hành trình thành công, đóng timeline sau khi xác minh |

**Một cảnh báo không tự động là một incident.** Ngược lại, **một incident có thể tồn tại trước khi hệ thống phát cảnh báo**, chẳng hạn khách hàng phản ánh đã bị thu tiền nhưng không nhận đơn. Không yêu cầu biết nguyên nhân gốc mới được tuyên bố; điều đó làm chậm khả năng điều phối khi cần nhất.

### 1.2. Độ trọng yếu của dịch vụ và severity là hai trục khác nhau

**Service criticality** mô tả mức độ quan trọng của dịch vụ để quyết định đầu tư chuẩn bị từ trước: mức giám sát, lịch trực, RTO/RPO, runbook, diễn tập. **Incident severity** phản ánh ảnh hưởng, rủi ro và tính cấp bách **tại thời điểm sự cố**.

Ví dụ, dịch vụ thanh toán được xếp C1 nhưng lỗi chỉ xảy ra trên một giao dịch thử nghiệm không đại diện lưu lượng thật thì có thể chưa cần kích hoạt SEV-1. Trong khi đó, một dịch vụ báo cáo được xếp C2 nhưng mất khả năng xuất dữ liệu đúng thời hạn pháp lý có thể trở thành sự cố nghiêm trọng. Chính sách phải cho phép đánh giá theo **người dùng, phạm vi, thời gian và hậu quả thực tế**.

## 2. Các nguyên tắc thiết kế chính sách khả thi

1. **Ưu tiên ảnh hưởng và tính đúng đắn:** Tính thành công của hành trình người dùng, an toàn và toàn vẹn dữ liệu quan trọng hơn số node đỏ hay CPU cao.
2. **Quyết định sớm khi nguy cơ lớn:** Khi có bằng chứng rủi ro đáng kể dù chưa xác minh đầy đủ, cho phép tuyên bố tạm thời và nâng/hạ mức sau.
3. **Một đầu mối điều phối rõ ràng:** Trong major incident phải có IC được chỉ định; việc phân công không chặn đội kỹ thuật giảm thiểu tác động khẩn theo thẩm quyền.
4. **Phân quyền gần nơi phát hiện:** Người trực phát hiện vấn đề phải có đường kích hoạt quy trình nhanh mà không chờ qua nhiều cấp duyệt.
5. **Dựa trên dữ kiện có ghi thời điểm:** Mỗi quyết định phân cấp, giảm cấp, truyền thông và đóng incident cần lý do kiểm chứng được.
6. **An toàn trước tốc độ khi rủi ro cao:** Không bỏ qua kiểm soát bảo mật, toàn vẹn dữ liệu hoặc quyền thao tác chỉ vì đang có incident; chính sách phải nêu cơ chế phê duyệt khẩn phù hợp.
7. **Kênh thông tin có nhịp rõ:** Khi chưa có kết luận, vẫn cập nhật điều đã biết, điều chưa rõ, tác động và lần cập nhật kế tiếp.
8. **Không đổ lỗi:** Phân tích cách hệ thống, quy trình và tín hiệu dẫn đến quyết định; ghi nhận điều kiện thực tế thay vì quy trách nhiệm cá nhân.
9. **Kiểm thử được:** Mọi bước quan trọng phải sử dụng được trong tabletop, game day hoặc tình huống giả lập; người trực mới đọc được và làm theo.

Không nên chỉ chép mẫu chính sách của tổ chức khác. Quy tắc phải phù hợp quy mô đội trực, giờ hỗ trợ, cam kết với khách hàng, đặc thù dữ liệu và mức độ chấp nhận rủi ro của tổ chức.

## 3. Xác định phạm vi chính sách và đầu vào

### 3.1. Phạm vi dịch vụ, người dùng và môi trường

Trước khi đặt ngưỡng, cần định nghĩa:

- **Dịch vụ chịu quản lý:** Dịch vụ production, nền tảng dùng chung, tích hợp với nhà cung cấp ngoài, pipeline dữ liệu ảnh hưởng kết quả nghiệp vụ.
- **Người dùng bị ảnh hưởng:** Khách hàng, đối tác, nhân viên nội bộ, hệ thống khác gọi API hoặc người phụ thuộc vào dữ liệu đã xuất.
- **Môi trường:** Production là phạm vi chính; staging/pre-production cũng có thể cần quy trình incident nếu làm mất khả năng khôi phục production, chặn phát hành khẩn hoặc chứa dữ liệu có nghĩa vụ bảo vệ.
- **Vùng và đối tượng áp dụng:** Region, tenant, phương thức thanh toán, nhóm khách hàng, phiên bản ứng dụng, thời điểm nhạy cảm.
- **Ranh giới trách nhiệm:** Dịch vụ bên thứ ba vẫn cần owner nội bộ điều phối; sự cố có dấu hiệu an ninh hoặc quyền riêng tư phải kích hoạt kênh chuyên trách theo chính sách riêng.

Danh mục dịch vụ và bản đồ hành trình/phụ thuộc giúp xác định **owner, người dùng bị ảnh hưởng, đường bắt buộc, phụ thuộc chung**. Nếu bản đồ chưa hoàn thiện, chính sách phải có đường xử lý khi không rõ owner: người tiếp nhận ban đầu tiếp tục giữ trách nhiệm phối hợp cho đến khi bên nhận chính thức xác nhận.

### 3.2. Phân loại nguồn phát hiện

| Nguồn | Tín hiệu điển hình | Cách xác minh nhanh |
| --- | --- | --- |
| **Giám sát SLI hành trình** | Tỷ lệ checkout thành công giảm; latency đầu cuối vượt mục tiêu | Đối chiếu phân đoạn, lưu lượng, lỗi client/server |
| **Cảnh báo phụ thuộc** | Payment provider timeout; database commit lỗi; queue age tăng | Kiểm tra upstream, thời điểm bắt đầu, mức lan truyền |
| **Synthetic / canary test** | Kiểm thử đăng nhập hoặc thanh toán thất bại | Kiểm tra tính đại diện, tránh gây giao dịch thật |
| **Hỗ trợ khách hàng** | Nhiều phản ánh không vào được ứng dụng hoặc bị thu tiền trùng | Gom phản ánh theo dấu hiệu, giờ và nhóm khách hàng |
| **Đối tác/nhà cung cấp** | Vendor báo gián đoạn khu vực hoặc quá tải | Xác định lưu lượng của tổ chức sử dụng vendor đó |
| **Bảo mật / toàn vẹn dữ liệu** | Nghi rò rỉ, xóa nhầm, ghi sai, kiểm soát truy cập lỗi | Kích hoạt đúng tuyến chuyên trách, bảo toàn bằng chứng |
| **Thay đổi triển khai** | Rollout hoặc cấu hình mới liên quan tăng lỗi | So sánh trước/sau, định lượng ảnh hưởng và khả năng rollback |

Một signal ở mức thành phần chỉ là **bằng chứng ban đầu**. Ví dụ queue sâu 10.000 message có thể bình thường nếu consumer xử lý kịp hạn; queue age vượt thời hạn giao hàng mới phản ánh tác động người dùng rõ hơn.

## 4. Xây dựng tiêu chí tuyên bố incident

Chính sách tốt thường kết hợp **tác nhân kích hoạt rõ ràng**, **đánh giá theo ảnh hưởng** và **quy tắc dự phòng khi thiếu dữ liệu**. Các ngưỡng số dưới đây là **ví dụ thiết kế cho một hệ thống giả định**, không phải ngưỡng phổ quát hoặc SLA chuẩn ngành.

### 4.1. Nhóm điều kiện cần kích hoạt ngay

Đây là những điều kiện không nên đợi đủ cửa sổ quan sát thông thường:

| Tình huống | Lý do kích hoạt nhanh | Hành động đầu tiên |
| --- | --- | --- |
| Hành trình lõi ngừng hoạt động hoặc suy giảm rất lớn trên phạm vi đáng kể | Tác động đang diễn ra, có thể tăng nhanh | Tuyên bố incident, gọi owner và đánh giá severity |
| Nghi dữ liệu sai lệch, mất mát hoặc giao dịch tính tiền trùng | Hậu quả có thể lan rộng và khó hoàn tác | Kích hoạt điều phối và tuyến chuyên trách dữ liệu; bảo toàn chứng cứ |
| Dấu hiệu xâm phạm an ninh, lộ dữ liệu hoặc sai quyền truy cập | Nguy cơ cho khách hàng, pháp lý, bảo mật | Báo tuyến security/privacy theo quy trình riêng và phối hợp incident dịch vụ |
| Mất hoàn toàn một phụ thuộc dùng chung quan trọng | Nhiều dịch vụ có khả năng bị ảnh hưởng, kể cả khi chưa báo lỗi đồng thời | Huy động owner nền tảng, xem blast radius |
| Lỗi tiến triển nhanh có nguy cơ gây ảnh hưởng diện rộng | Trì hoãn xác minh có thể tăng thiệt hại | Tuyên bố tạm thời nếu hợp lý, kiểm tra theo thời gian thực |
| Vi phạm nghĩa vụ thời gian then chốt sắp xảy ra | Khó bù trừ nếu quá hạn xử lý/đối soát | Gọi owner nghiệp vụ và IC khi cần điều phối nhiều đội |

Điểm chung là **hậu quả lớn hoặc rủi ro khó đảo ngược**. Không nên trì hoãn để chờ “ba lần cảnh báo liên tiếp” trong tình huống nghi mất dữ liệu hoặc gián đoạn rõ ràng của hành trình cốt lõi.

### 4.2. Nhóm tiêu chí định lượng thường dùng

| Chỉ số | Ví dụ điều kiện kích hoạt xem xét | Điều phải xác minh |
| --- | --- | --- |
| **Tỷ lệ hoàn tất hành trình** | Checkout hợp lệ thành công dưới 90% trong 5 phút, khi có đủ lưu lượng | Mẫu số đúng, loại trừ từ chối hợp lệ, nhóm người dùng và xu hướng |
| **Tỷ lệ lỗi** | HTTP 5xx từ API quan trọng trên 10% yêu cầu hợp lệ trong 5 phút | Lỗi có thực sự ngăn kết quả người dùng, hay retry che giấu? |
| **Độ trễ** | p95 latency lớn hơn 3 lần mức tham chiếu trong 10 phút | Có ảnh hưởng tới deadline, timeout client hoặc trải nghiệm không? |
| **Xử lý bất đồng bộ** | Tuổi message chờ lâu nhất vượt thời hạn giao hàng cho tác vụ quan trọng | Backlog có gây mất/trễ kết quả nghiệp vụ không? |
| **Phạm vi địa lý** | Một region không phục vụ được traffic đã được định tuyến | Có failover thực sự và an toàn không? |
| **Tính đúng đắn dữ liệu** | Bất kỳ dấu hiệu lặp thanh toán hoặc ghi nhận đơn không nhất quán đáng tin cậy | Có bao nhiêu bản ghi liên quan, trạng thái giao dịch thực tế? |

Các giá trị 90%, 5 phút, 10% và 3 lần **chỉ là ví dụ**; ngưỡng thực tế phải dựa trên SLO, mức traffic, tính thời vụ, ngân sách lỗi và mức thiệt hại nếu chậm kích hoạt. Có thể dùng nhiều cửa sổ để cân bằng nhiễu với tốc độ phản ứng. Tuy nhiên **không dùng một cửa sổ cứng để cản trở người trực tuyên bố khi ảnh hưởng đã rõ**.

### 4.3. Kết hợp điều kiện định tính và định lượng

Có những sự cố không tạo tỷ lệ lỗi lớn: giao dịch tài chính sai trên một tập khách hàng nhỏ, webhook đối tác mất dữ liệu, hoặc một chức năng chỉ chạy cuối tháng. Bên cạnh alert thresholds, chính sách cần ghi:

- Bằng chứng từ khách hàng/đối tác cho thấy **kết quả nghiệp vụ sai**.
- Tác động tới **dữ liệu, bảo mật, an toàn** dù số request lỗi thấp.
- Nguy cơ một phụ thuộc quan trọng **làm lỗi dây chuyền**.
- Sự cố **chưa có metric đầy đủ** nhưng tác động đã được hai nguồn độc lập xác nhận hoặc có cơ sở đáng tin cậy.
- Trường hợp **không rõ người chịu trách nhiệm** khiến việc ứng phó phải huy động nhiều đội.

Nếu dữ liệu còn thiếu, có thể mở một **incident tạm thời (provisional incident)** kèm ghi rõ “đang xác minh phạm vi và severity”. Người tuyên bố không cần chứng minh giả thuyết nguyên nhân; họ cần nêu **dấu hiệu nào khiến chậm phản ứng trở nên rủi ro**.

### 4.4. Trường hợp chưa cần tuyên bố

Một số tình huống có thể tiếp tục xử lý như cảnh báo hoặc ticket nếu **ảnh hưởng người dùng không đáng kể, không có rủi ro dữ liệu/an toàn, đã có owner xử lý và không cần điều phối khẩn**:

- CPU cao ngắn hạn nhưng SLI hành trình và độ trễ vẫn bình thường, không có xu hướng cạn tài nguyên;
- một lần synthetic test thất bại do chính công cụ kiểm thử, đã đối chiếu bằng tín hiệu độc lập;
- lỗi ở môi trường thử nghiệm không ảnh hưởng production, khả năng phục hồi hoặc nghĩa vụ bảo vệ dữ liệu;
- backlog nền tăng theo lịch xử lý bình thường nhưng vẫn nằm trong thời hạn cam kết.

**Không tuyên bố** vẫn là một quyết định có thể phải ghi nhận: ai đánh giá, thời điểm, dữ liệu quan sát, lý do và ngưỡng xem xét lại. Nếu có tín hiệu mới hoặc vượt ngưỡng, quyết định phải được đánh giá lại. Chính sách không nên tạo áp lực “ít incident là thành tích tốt” vì dễ dẫn tới trì hoãn khai báo.

## 5. Ma trận severity dựa trên tác động

Tổ chức có thể chọn tên khác như P0/P1 hoặc Major/Minor, nhưng phải làm rõ **ý nghĩa của nhãn và hành động đi kèm**. Ma trận ba mức dưới đây là ví dụ dành cho đào tạo.

| Tiêu chí | **SEV-1 — Rất nghiêm trọng** | **SEV-2 — Nghiêm trọng** | **SEV-3 — Giới hạn** |
| --- | --- | --- | --- |
| Tác động người dùng | Hành trình cốt lõi ngừng hoặc suy giảm diện rộng, có nguy cơ tăng nhanh | Một phần đáng kể người dùng hoặc tính năng quan trọng suy giảm | Ảnh hưởng nhỏ, cục bộ, có phương án thay thế được xác minh |
| Dữ liệu, an toàn, bảo mật | Mất/sai dữ liệu đáng kể hoặc nguy cơ cao cần kích hoạt khẩn | Rủi ro có thể kiểm soát nhưng cần điều phối và kiểm tra nhanh | Không có bằng chứng rủi ro nghiêm trọng; vẫn phải theo dõi |
| Khả năng giảm ảnh hưởng | Không có fallback tin cậy hoặc fallback không đủ | Có biện pháp tạm thời, vẫn còn ảnh hưởng | Có hướng khắc phục do một nhóm thực hiện |
| Điều phối | Kích hoạt major incident, chỉ định IC và các vai trò cần thiết | Chỉ định điều phối theo mức ảnh hưởng; mở rộng đội khi cần | Owner trực quản lý, có thể nâng cấp nếu lan rộng |
| Truyền thông | Nội bộ khẩn; đánh giá nghĩa vụ cập nhật khách hàng/đối tác ngay | Cập nhật cho bên bị ảnh hưởng theo quy tắc tổ chức | Ghi nhận nội bộ hoặc thông báo có mục tiêu |
| Theo dõi | Liên tục trong giai đoạn cấp bách; lịch cập nhật rõ | Theo nhịp phù hợp tác động | Theo lịch theo dõi/ticket đã cam kết |

**Severity không phải phép tính thuần túy từ một metric.** Cần xét đồng thời:

1. **Mức độ ảnh hưởng:** Bao nhiêu người, giao dịch, dịch vụ, region hoặc nhóm khách hàng quan trọng bị ảnh hưởng?
2. **Loại ảnh hưởng:** Chậm, không sử dụng được, dữ liệu sai, mất an toàn, gián đoạn quy trình bắt buộc?
3. **Thời gian và xu hướng:** Đã kéo dài bao lâu, đang cải thiện hay lan rộng, có gần hạn nghiệp vụ?
4. **Khả năng giảm thiểu:** Có fallback được kiểm thử và an toàn hay không?
5. **Mức độ chắc chắn:** Có dữ liệu đo đúng không, còn vùng mù nào đáng kể?

Ví dụ, **5% giao dịch lỗi** có thể là SEV-1 nếu là nhóm giao dịch pháp lý không thể bù đắp trong thời hạn vài phút; **30% lỗi** có thể cần phân tích xem đó là request không hợp lệ do bot hoặc giao dịch giả. Không giảm severity chỉ vì “chưa tìm ra nguyên nhân”.

### 5.1. Quy tắc phân loại khi chưa chắc chắn

**Chọn mức tạm thời hợp lý để có thể huy động đúng người**, ghi nhãn mức độ tin cậy và thời điểm phải đánh giá lại. Khi dữ liệu nghiêm trọng có khả năng đáng tin và hậu quả chậm xử lý cao, **ưu tiên kích hoạt** rồi điều chỉnh sau. Nếu một chức năng lớn có rủi ro nhưng chưa ảnh hưởng thực tế, có thể dùng chế độ **điều phối phòng ngừa** thay vì khẳng định sự cố đã gây gián đoạn; cách gọi cụ thể tùy chính sách tổ chức.

**Nâng mức** khi phạm vi ảnh hưởng lan rộng, thời gian vượt dự kiến, fallback thất bại hoặc xuất hiện rủi ro dữ liệu. **Hạ mức** khi có bằng chứng tác động giảm bền vững và rủi ro đã kiểm soát, sau khi IC ghi lý do và thông báo các nhóm liên quan. Nâng/hạ mức không xóa lịch sử severity trước đó.

### 5.2. Tuyên bố, phân cấp và đóng sự cố là ba quyết định khác nhau

- **Tuyên bố:** Kích hoạt cơ chế ứng phó vì có ảnh hưởng/rủi ro đáng kể.
- **Phân cấp severity:** Xác định cường độ điều phối và truyền thông theo tác động hiện tại; có thể thay đổi.
- **Đóng incident:** Xác nhận điều kiện phục hồi và nghĩa vụ cập nhật đã hoàn thành, các việc tồn đọng đã có owner.

Một incident có thể tuyên bố ngay với mức SEV-2, sau đó nâng SEV-1 trong vài phút; sau rollback giảm SEV-2 để theo dõi, rồi đóng khi kiểm tra giao dịch và dữ liệu hoàn tất. Không cần hạ mức về SEV-3 như thủ tục bắt buộc trước khi đóng nếu tổ chức không quy định.

## 6. Quy trình ra quyết định tuyên bố

Một cây quyết định ngắn giúp người trực tránh chờ chỉ thị trong tình huống áp lực.

~~~mermaid
flowchart TD
    A["Nhận tín hiệu hoặc phản ánh"] --> B{"Có bằng chứng rủi ro lớn về dữ liệu, bảo mật, an toàn hoặc gián đoạn diện rộng?"}
    B -->|"Có / đáng tin cậy"| C["Tuyên bố incident ngay; gọi tuyến chuyên trách khi phù hợp"]
    B -->|"Chưa rõ"| D["Xác minh nhanh tác động người dùng và xu hướng"]
    D --> E{"Đã vượt tiêu chí ảnh hưởng hoặc cần phối hợp khẩn?"}
    E -->|"Có"| C
    E -->|"Chưa"| F{"Thiếu dữ liệu nhưng trì hoãn có nguy cơ hậu quả lớn?"}
    F -->|"Có"| G["Tuyên bố tạm thời và đặt mốc đánh giá lại"]
    F -->|"Không"| H["Theo dõi / xử lý alert hoặc ticket với owner và ngưỡng xem xét lại"]
    C --> I["Ghi incident ID, severity ban đầu, owner/IC, ảnh hưởng và kênh cập nhật"]
    G --> I
    I --> J["Điều phối, điều tra, giảm thiểu, truyền thông"]
    J --> K["Đánh giá lại severity và xác nhận khôi phục"]
    H --> L["Nếu xuất hiện tác động mới, quay lại đánh giá"]
    L --> D
~~~

### 6.1. Checklist quyết định trong những phút đầu

1. **Tôi biết chắc điều gì?** Tín hiệu, nguồn, thời điểm, môi trường, dịch vụ hoặc hành trình.
2. **Ai bị ảnh hưởng?** Người dùng, khách hàng, đối tác, chức năng, region, dữ liệu hoặc việc vận hành production.
3. **Nguy cơ lớn không thể trì hoãn?** Mất/sai dữ liệu, quyền truy cập sai, tiền, an toàn hoặc khả năng lỗi dây chuyền.
4. **Chính sách nói gì?** Có ngưỡng định lượng/định tính áp dụng không; cửa sổ đánh giá có được bỏ qua trong trường hợp khẩn?
5. **Tôi có đủ quyền tuyên bố không?** Nếu không, ai là người dự phòng và cơ chế tạm kích hoạt?
6. **Ai điều phối và ai điều tra?** Chỉ định owner chính, IC theo mức; liên hệ downstream/upstream.
7. **Tôi cần ghi gì trước khi đi sâu?** Thời điểm, ảnh hưởng, severity ban đầu, mức độ chắc chắn và lần cập nhật kế tiếp.

Để tránh kéo dài thời gian chờ, chính sách nên có **giới hạn thời gian xác minh ban đầu** phù hợp với hệ thống và quyền “kích hoạt trước, cập nhật thông tin sau”. Một mốc **vài phút** có thể dùng trong diễn tập; con số cụ thể là quyết định của tổ chức, không phải tiêu chuẩn chung.

### 6.2. Khi ai đó tuyên bố nhầm

Một incident được mở sớm rồi hạ mức/đóng vì phát hiện cảnh báo giả là **cơ hội cải thiện tín hiệu và quy trình**. Chính sách không nên trừng phạt người trực vì tuyên bố thiện chí theo thông tin có sẵn. Ghi lại lý do, cách phát hiện false positive và cải tiến alert rule. Ngược lại, nếu liên tục mở incident vì thiếu định nghĩa, cần sửa ngưỡng, điều kiện xác minh và đào tạo thay vì chỉ yêu cầu người trực “cẩn thận hơn”.

## 7. Quyền hạn và trách nhiệm khi kích hoạt ứng phó

Chính sách phải ghi rõ **quyền tuyên bố**, **quyền điều phối**, **quyền thao tác kỹ thuật** và **quyền phê duyệt truyền thông**. Đây là các quyền khác nhau.

| Vai trò | Trách nhiệm khi sự cố diễn ra | Quyền cần làm rõ trong chính sách |
| --- | --- | --- |
| **Người phát hiện / on-call đầu tiên** | Xác minh tín hiệu, bảo toàn dữ kiện đầu tiên, kích hoạt quy trình, gọi đúng owner | Có thể tuyên bố incident theo tiêu chí nào và kích hoạt tạm thời ra sao |
| **Incident Commander (IC)** | Giữ nhận thức tình huống chung, phân công, chọn mục tiêu khôi phục, theo dõi thời gian và quyết định leo thang phối hợp | Chỉ định vai trò, thay đổi severity, quyết định nhịp cập nhật theo chính sách |
| **Technical Lead / Operations Lead** | Điều tra và lựa chọn biện pháp kỹ thuật, điều phối thay đổi và kiểm tra sau thay đổi | Những thao tác được ủy quyền trước; thao tác nào phải xin phê duyệt |
| **Communications Lead** | Soạn và phân phối thông tin đã xác minh cho nội bộ/khách hàng theo quyền | Kênh, lịch, ai duyệt thông báo bên ngoài |
| **Scribe / Timeline Keeper** | Ghi mốc thời gian, giả thuyết, bằng chứng, thay đổi và quyết định | Truy cập ticket/timeline; dữ liệu nào cần bảo vệ |
| **Service Owner / Team On-call** | Chịu trách nhiệm năng lực vận hành của dịch vụ, xử lý trong phạm vi sở hữu | Quyền rollback/failover, route trực và tuyến dự phòng |
| **Product / Business Owner** | Xác nhận tác động và thời hạn nghiệp vụ, hỗ trợ quyết định đánh đổi dịch vụ | Thẩm quyền chấp nhận rủi ro nghiệp vụ, ưu tiên người dùng |
| **Security / Privacy / Legal (khi cần)** | Xử lý rủi ro an ninh, dữ liệu và nghĩa vụ thông báo theo chính sách chuyên ngành | Điều kiện được gọi, quyết định hạn chế truy cập và kênh riêng |

Đối với sự cố nhỏ do một đội xử lý, một người có thể đảm nhận nhiều vai trò. Khi sự cố ảnh hưởng nhiều đội hoặc cần truyền thông liên tục, **tách vai trò IC khỏi người trực tiếp thao tác** để người kỹ thuật không bị gián đoạn trong lúc điều tra. Chính sách cần chỉ định **người thay thế IC** khi IC hết ca hoặc mất liên lạc.

### 7.1. Ví dụ phân định quyền quyết định

| Quyết định | Người có thể khởi xướng | Người chịu trách nhiệm cuối cùng theo ví dụ | Ghi chú |
| --- | --- | --- | --- |
| Tuyên bố incident theo trigger đã công bố | Người trực đầu tiên, owner | IC hoặc người chịu trách nhiệm trực được ủy quyền | Không buộc chờ quản lý nếu tiêu chí khẩn đã rõ |
| Chọn / thay severity | Người trực, technical lead đề xuất | IC hoặc người được giao quyền | Ghi dữ kiện, thời điểm và lý do |
| Rollback bản phát hành theo runbook an toàn | Technical lead / owner | Người phê duyệt thay đổi được định nghĩa | IC điều phối tác động, không mặc nhiên là người có quyền kỹ thuật |
| Cô lập hoặc đổi tuyến traffic làm thay đổi rủi ro dữ liệu | Technical lead đề xuất | Người có quyền vận hành/phê duyệt theo chính sách | Kiểm tra failover, tính nhất quán và phương án hoàn tác |
| Đưa thông báo ra ngoài | Communications lead soạn | Vai trò duyệt theo chính sách truyền thông | Tránh lộ dữ liệu nhạy cảm và suy đoán nguyên nhân |
| Xác nhận khôi phục và đóng incident | Technical lead cung cấp bằng chứng | IC/chủ thể chịu trách nhiệm quy trình | Cần kiểm tra hành trình, dữ liệu và các việc tồn đọng |

Bảng là **minh họa phân quyền**, phải được tổ chức phê duyệt. Không nên dùng nhãn “IC” để mặc định cho phép một người vượt qua quyền hạ tầng, bỏ kiểm soát thanh toán hoặc quyết định thay đổi chính sách an toàn dữ liệu.

### 7.2. Tuyến trực và leo thang

Một policy hoạt động được phải dẫn tới lịch on-call **đang có hiệu lực**, kênh xác nhận và phương án khi người nhận không phản hồi. Ví dụ cấu hình cho một dịch vụ cần hỗ trợ khẩn 24/7:

1. Người trực chính được gọi khi alert hoặc người trực đầu tiên tuyên bố incident.
2. Nếu sau **5 phút** chưa xác nhận, hệ thống gọi tuyến dự phòng.
3. Nếu sau thêm **5 phút** vẫn không có người nhận, leo thang người quản lý trực/đội điều phối.
4. Khi được tiếp nhận, người đầu tiên **chuyển giao rõ ràng** thông tin và trách nhiệm, không âm thầm thoát vai.

Các mốc **5 + 5 phút chỉ là ví dụ**. Với dịch vụ không trực 24/7, cần ghi **khung hỗ trợ, điều kiện kích hoạt ngoài giờ, tuyến xử lý khẩn và trách nhiệm liên hệ**. Một group chat không được giám sát hay một địa chỉ email chung không đương nhiên là kênh paging đáng tin cậy.

## 8. Từ tuyên bố đến vận hành Incident Command

Mục tiêu ngay sau khi tuyên bố là tạo **một điểm phối hợp chính thức** cho điều tra, giảm thiểu, thông tin và quyết định tiếp theo.

### 8.1. Trình tự tối thiểu

~~~mermaid
sequenceDiagram
    participant O as On-call
    participant I as Incident Commander
    participant T as Technical Lead
    participant C as Communications
    O->>I: Tuyên bố / chuyển giao incident ID và tác động ban đầu
    I->>T: Giao điều tra và đề xuất giảm thiểu
    I->>C: Giao thông báo tình trạng ban đầu
    T-->>I: Giả thuyết, bằng chứng, rủi ro thao tác
    I->>I: Đánh giá severity và ưu tiên khôi phục
    C-->>I: Trạng thái đã xác minh và lịch cập nhật
    T-->>I: Kết quả giảm thiểu và kiểm tra hành trình
    I->>C: Cập nhật tình trạng và các phần còn tồn đọng
    I->>O: Xác nhận điều kiện khôi phục, bàn giao theo dõi
~~~

Sơ đồ mô tả **vai trò và điểm phối hợp**, không quy định mọi incident đều có bốn người riêng. Đối với sự cố cần nhiều đội, IC nên đặt một mục tiêu hành động rõ như “khôi phục tạo đơn trả trước an toàn” và giao **một owner cho mỗi đầu việc**, thay vì cùng lúc có nhiều người độc lập thay cấu hình liên quan.

### 8.2. Các giai đoạn và điểm ra quyết định

| Giai đoạn | Quyết định và bằng chứng đầu vào | Đầu ra |
| --- | --- | --- |
| **Detect / Triage** | Tín hiệu, tác động, độ tin cậy, khả năng lan rộng | Đề xuất tuyên bố hoặc tiếp tục theo dõi |
| **Declare** | Điều kiện kích hoạt và quyền của người tuyên bố | Incident ID, severity ban đầu, thời gian, kênh điều phối |
| **Mobilize** | Dịch vụ, phụ thuộc, vai trò và giới hạn quyền truy cập | IC, technical owner, truyền thông, tuyến hỗ trợ |
| **Investigate** | Telemetry, thay đổi gần đây, dấu hiệu từ khách hàng | Các giả thuyết có kiểm chứng và mức tin cậy |
| **Mitigate** | Mức ảnh hưởng, biện pháp trong runbook, rủi ro dữ liệu | Giảm tác động có kiểm soát và ghi lại quyết định |
| **Recover / Verify** | SLI người dùng, giao dịch mẫu, backlog, dữ liệu | Bằng chứng trạng thái ổn định và vấn đề còn tồn |
| **Resolve / Close** | Tiêu chí đóng, người tiếp nhận việc tồn, thông tin cuối | Thời điểm đóng và phạm vi hậu xử lý |
| **Learn** | Timeline, tín hiệu thiếu, điểm nghẽn quy trình | Postmortem không đổ lỗi, action item có owner/hạn |

**Không cần chờ hoàn tất điều tra nguyên nhân gốc trước khi giảm thiểu** nếu có phương án an toàn đã được phép. Nhưng các thao tác có nguy cơ tạo giao dịch trùng, xóa dữ liệu hoặc mở rộng quyền truy cập phải theo quy trình đánh giá và phê duyệt đã định.

### 8.3. Mốc thời gian nên ghi riêng

Trong timeline cần phân biệt:

- **First impact:** Thời điểm sớm nhất có bằng chứng người dùng bắt đầu bị ảnh hưởng.
- **Detected at:** Thời điểm đội/hệ thống phát hiện vấn đề.
- **Declared at:** Thời điểm kích hoạt incident; có thể muộn hơn lúc ảnh hưởng bắt đầu.
- **Mitigation started / effective:** Thời điểm bắt đầu và khi tác động giảm có bằng chứng.
- **Recovered at:** Thời điểm các tiêu chí khôi phục được đáp ứng.
- **Resolved / Closed at:** Thời điểm hoàn tất quyết định đóng theo chính sách.

Các mốc không nên điền ngược từ trí nhớ hoặc giả định tất cả bằng nhau. Với sự cố phát hiện muộn, đánh dấu **ước lượng** và nguồn chứng cứ. Tách mốc thời gian cho phép xem vì sao alert chậm, thủ tục tuyên bố mất thời gian hay phương án giảm thiểu kém hiệu quả.

## 9. Biên bản tuyên bố incident cần ghi gì?

Để người đến sau tiếp nhận nhanh, ngay khi tuyên bố nên tạo bản ghi tối thiểu:

| Trường | Yêu cầu |
| --- | --- |
| **incident_id** | Mã duy nhất, liên kết tới kênh/ticket chính thức |
| **declared_at** | Thời điểm có múi giờ, người tuyên bố |
| **trigger / evidence** | Tín hiệu hoặc phản ánh đủ căn cứ kích hoạt |
| **affected_services / journeys** | Dịch vụ, hành trình, nhóm người dùng, vùng đã biết; đánh dấu phần đang xác minh |
| **severity / confidence** | Mức tạm thời, căn cứ và độ tin cậy của đánh giá |
| **IC / technical_owner** | Người điều phối và người chủ trì điều tra đã xác nhận |
| **channels** | Kênh điều phối nội bộ, link dashboard, runbook và trạng thái công khai nếu có |
| **current_impact** | Mức tác động quan sát được, phân biệt giả thuyết và sự thật |
| **next_update_at** | Thời điểm cập nhật tiếp theo theo nhịp đã cam kết |
| **actions / decisions** | Công việc đang làm, người nhận, thời điểm và rủi ro cần xem xét |

### Mẫu tuyên bố ban đầu

> **INC-2026-042 — SEV-2 (tạm thời)**, tuyên bố lúc 09:08 ICT. Từ khoảng 09:03, tỷ lệ hoàn tất đơn trả trước giảm tại vùng A; đang xác minh mức ảnh hưởng theo nhà cung cấp thanh toán. Checkout và Payment Adapter đã được paging, IC đã được chỉ định. Chưa kết luận nguyên nhân. Ưu tiên hiện tại: xác định giao dịch có trạng thái chưa rõ và giảm ảnh hưởng mà không thu tiền trùng. Cập nhật kế tiếp lúc 09:23 ICT.

Thông điệp mẫu **không yêu cầu biết root cause**. Nó công khai điều đã xác minh và điều còn thiếu, có người điều phối, mục tiêu cụ thể và lịch cập nhật. Trong hệ thống thật, thông tin nhạy cảm, giao dịch hoặc dữ liệu cá nhân phải được ghi ở kênh có quyền phù hợp, không đưa vào thông báo rộng.

## 10. Chính sách truyền thông trong tình huống khẩn cấp

Truyền thông không phải việc thực hiện sau cùng khi “đã sửa xong”. Người chịu tác động cần biết **cái gì không hoạt động, quy mô đã xác minh, biện pháp tạm thời nếu có và khi nào được cập nhật**.

### 10.1. Đối tượng và kênh

| Đối tượng | Nội dung trọng tâm | Trách nhiệm/kênh |
| --- | --- | --- |
| **Đội ứng phó** | Tình trạng tức thời, giả thuyết, lệnh thao tác, bằng chứng và người phụ trách | Kênh incident và timeline chung do IC điều phối |
| **Lãnh đạo/on-call quản lý** | Mức ảnh hưởng, rủi ro, quyết định cần hỗ trợ | Tóm tắt ngắn theo severity và chu kỳ phù hợp |
| **Chăm sóc khách hàng/kinh doanh** | Chức năng bị ảnh hưởng, hướng dẫn tiếp nhận phản ánh, điều chưa được xác minh | Kênh nội bộ có cập nhật rõ nguồn |
| **Khách hàng/đối tác** | Trải nghiệm bị ảnh hưởng, thời gian bắt đầu ước lượng, hướng dẫn an toàn, lần cập nhật tiếp | Status page, email hoặc kênh đã được chấp thuận |
| **Security/privacy/legal** | Bằng chứng và nghĩa vụ chuyên trách, phạm vi dữ liệu, thời điểm phát hiện | Kênh hạn chế quyền theo chính sách liên quan |

Chính sách phải nêu **ai được phép duyệt thông báo bên ngoài**, không phụ thuộc vào việc người kỹ thuật có quyền đăng status page. Với incident về bảo mật hoặc dữ liệu, thông tin cần phối hợp với đội chuyên trách để đáp ứng nghĩa vụ thông báo áp dụng mà không lộ chi tiết điều tra.

### 10.2. Nhịp cập nhật ví dụ

Trong một tổ chức giả định, có thể định nghĩa:

- **SEV-1:** Có thông báo khởi đầu sau khi tuyên bố, cập nhật nội bộ thường xuyên và trạng thái bên ngoài theo lịch đã công bố, ví dụ mỗi 15–30 phút trong giai đoạn cấp.
- **SEV-2:** Cập nhật theo tình hình và các cột mốc quan trọng, ví dụ mỗi 30–60 phút.
- **SEV-3:** Báo tới bên liên quan khi cần, ghi tiến độ trong ticket.

Đây là **ví dụ để thiết kế**, không phải chuẩn áp dụng ở mọi tổ chức. Mốc thật phải dựa trên yêu cầu hợp đồng, pháp lý, đội ngũ và thời gian ứng phó; sự kiện lớn cần cập nhật đột xuất khi phạm vi thay đổi. Nếu chưa có dữ kiện mới, vẫn có thể cập nhật “đang tiếp tục điều tra, mức ảnh hưởng không thay đổi, mốc tiếp theo…”.

### 10.3. Quy tắc nội dung

1. **Không giả định nguyên nhân:** “Đang xem xét ảnh hưởng của Payment Provider” khác “Payment Provider gây lỗi”.
2. **Nêu tác động trước:** Hành trình nào lỗi, nhóm người dùng/vùng nào, từ khi nào nếu có bằng chứng.
3. **Phân biệt đã xác nhận và chưa rõ:** Tránh từ khẳng định mạnh khi dữ liệu chưa đủ.
4. **Không công bố thời gian khôi phục chắc chắn** nếu chưa có cơ sở; có thể nêu lần cập nhật tiếp theo.
5. **Giữ nhất quán:** Nội bộ, CS và status page cần cùng bản ghi nguồn; lưu cả bản cập nhật cũ trong timeline.
6. **Bảo vệ dữ liệu:** Không chia sẻ token, log chứa thông tin cá nhân hoặc chi tiết tấn công trên kênh rộng.

**Ví dụ thông tin sau giảm thiểu:**

> Tỷ lệ hoàn tất đơn trả trước ở vùng A đã cải thiện sau biện pháp giảm ảnh hưởng và đang được theo dõi. Chúng tôi tiếp tục đối soát các giao dịch có kết quả chưa rõ; khách hàng gặp tình trạng đã thanh toán nhưng chưa có mã đơn không nên lặp lại giao dịch trước khi kiểm tra trạng thái qua kênh hỗ trợ. Cập nhật tiếp theo theo lịch đã công bố.

## 11. Phê duyệt thay đổi khẩn và ranh giới an toàn

Chính sách ứng phó cần định nghĩa **những thao tác được thực hiện ngay theo runbook**, **thao tác phải có phê duyệt**, và **cách hoàn tác/kiểm chứng**. Nếu không, đội có thể vừa chậm phản ứng vì không rõ quyền vừa gây thiệt hại khi tự thay đổi cấu hình quan trọng.

| Biện pháp | Điều kiện trước khi thực hiện | Rủi ro cần cân nhắc |
| --- | --- | --- |
| **Rollback bản phát hành** | Có phiên bản ổn định, runbook và quyền thực hiện; kiểm tra migration tương thích | Schema dữ liệu đã thay đổi, phiên bản cũ không đọc được dữ liệu mới |
| **Bật/tắt feature flag** | Rõ nhóm traffic bị ảnh hưởng, người phê duyệt và tác động ngoài ý muốn | Thay đổi hành trình, bỏ bước bắt buộc hoặc sai chính sách |
| **Chuyển traffic vùng khác** | Region dự phòng thật sự sẵn sàng, dữ liệu nhất quán, đủ công suất | Mất dữ liệu, split-brain, tăng tải ngoài dự kiến |
| **Chuyển nhà cung cấp thanh toán** | Đã thử tích hợp, idempotency và trạng thái giao dịch được kiểm soát | Thu tiền trùng, khó đối soát, nghĩa vụ hợp đồng |
| **Giảm tải/cô lập tác vụ** | Có giới hạn đối tượng, ảnh hưởng nghiệp vụ được hiểu | Giảm chức năng thiết yếu hoặc chặn khách hàng không phù hợp |
| **Replay queue / reprocess dữ liệu** | Có idempotency, dead-letter handling và kế hoạch đối soát | Xử lý trùng, thứ tự sai hoặc tăng tải gây tái phát |

**Quyết định giảm thiểu cần ghi:** giả thuyết được kiểm chứng, kết quả mong đợi, giới hạn rủi ro, người thực hiện, người phê duyệt, thời điểm, cách giám sát và điều kiện rollback. IC điều phối nhịp và rủi ro tổng thể nhưng không mặc nhiên thay quyền của chủ sở hữu dữ liệu, bảo mật hoặc người phê duyệt kỹ thuật.

## 12. Tiêu chí khôi phục, hạ mức và đóng incident

Một incident không nên được coi là khôi phục chỉ vì process đã Running, dashboard hết đỏ hoặc giao diện trả HTTP 200. Tiêu chí cần gắn với **người dùng và tính đúng đắn kết quả**.

### 12.1. Bộ bằng chứng khôi phục

- **SLI đầu cuối:** Tỷ lệ hoàn tất hành trình, latency và lỗi theo phân đoạn bị ảnh hưởng đã trở lại mức chấp nhận được.
- **Kiểm thử thực tế/synthetic:** Đăng nhập, tạo đơn, thanh toán hoặc luồng nghiệp vụ có liên quan hoàn tất đúng.
- **Tính nhất quán:** Không còn giao dịch trùng/mất dữ liệu chưa được kiểm soát; các khoản đã thu nhưng chưa có đơn có kế hoạch đối soát.
- **Bất đồng bộ:** Queue age, consumer lag, DLQ, webhook hoặc báo cáo nền đã xử lý đúng trong phạm vi cam kết.
- **Phạm vi địa lý/khách hàng:** Các region, tenant, phiên bản và nhóm người dùng đã bị ảnh hưởng đều được kiểm tra.
- **Độ ổn định:** Theo dõi đủ lâu để phát hiện tái phát hoặc retry storm sau biện pháp giảm thiểu.
- **Tình trạng công việc tồn:** Việc chưa hoàn tất có owner và hạn, tác động còn lại được công bố rõ.

### 12.2. Hạ mức khi nào?

Có thể xem xét **de-escalate** khi tác động đã giảm rõ theo dữ liệu và không còn điều kiện kích hoạt mức cao. IC cần ghi lý do, nhận định rủi ro tái phát, những công việc tiếp tục theo dõi và người chịu trách nhiệm. Không hạ mức chỉ vì đội sắp hết ca hay muốn giảm tần suất báo cáo.

### 12.3. Phân biệt khôi phục dịch vụ và hoàn thành xử lý hậu quả

Ví dụ lưu lượng checkout đã trở lại bình thường sau rollback, nhưng còn 400 giao dịch pending từ giai đoạn lỗi. Có thể tuyên bố **luồng nhận đơn mới đã được khôi phục**, trong khi incident còn mở hoặc chuyển sang **giai đoạn xử lý tồn đọng** theo chính sách. Cần chỉ định đội đối soát, cập nhật khách hàng bị ảnh hưởng và ghi rõ điều kiện đóng cuối cùng.

**Đóng incident** khi: mức ảnh hưởng đã giải quyết theo tiêu chí, các vấn đề tồn đọng có kế hoạch riêng và người nhận việc, thông tin cuối đã gửi cho bên cần biết, timeline có các mốc trọng yếu. **Postmortem và action item cải tiến thường được thực hiện sau khi đóng**, với hạn và owner cụ thể; không phải đợi hoàn thành toàn bộ cải tiến mới được đóng incident.

## 13. Ví dụ chính sách dưới dạng cấu hình có cấu trúc

Mẫu YAML sau nhằm **minh họa cách mô tả chính sách** trong tài liệu hoặc hệ thống nội bộ. Nó **không phải schema được công cụ on-call tự hiểu**, và các ngưỡng chỉ là giả định. Khi áp dụng cần review bởi chủ sở hữu vận hành, sản phẩm, bảo mật và bên có trách nhiệm về hợp đồng.

~~~yaml
policy_id: service-incident-response
version: "1.0-example"
applies_to:
  environments: [production]
  critical_shared_platforms: true
policy_owner: sre-leadership
approved_by:
  - engineering-leadership
  - business-operations
  - security

declaration:
  permitted_initiators:
    - primary-oncall
    - backup-oncall
    - service-owner
    - duty-incident-commander
  allow_provisional_incident: true
  immediate_triggers:
    - credible_customer_data_corruption
    - suspected_security_or_privacy_breach
    - major_core_journey_outage
    - high_risk_shared_dependency_failure
  review_triggers:
    - id: checkout-success
      journey: paid-checkout
      metric: valid_journey_success_ratio
      operator: below
      threshold: 0.90
      observation_minutes: 5
      minimum_sample: "configured_per_service"
    - id: async-deadline
      metric: oldest_critical_message_age
      operator: exceeds
      threshold: "business_deadline_for_journey"
  override_rule: >
    Tuyen bo ngay khi co dau hieu rui ro nghiem trong;
    khong doi du cua so do neu hau qua tri hoan cao.

severity:
  sev1:
    examples: [widespread_core_journey_outage, major_data_integrity_risk]
    require_incident_commander: true
    require_communications_lead: true
  sev2:
    examples: [material_partial_outage, severe_degradation]
    require_incident_commander: "when_multiple_teams_or_required_by_policy"
  sev3:
    examples: [bounded_impact_with_verified_workaround]
    coordination: service_owner

escalation:
  primary_route: "resolve_from_service_catalog"
  backup_after_minutes: 5
  duty_manager_after_additional_minutes: 5
  no_response_rule: "initial_responder_retains_coordination_until_handoff"

communications:
  external_approval_role: communications-authority
  cadence_example_minutes:
    sev1: 15
    sev2: 30
  include:
    - verified_impact
    - what_is_unknown
    - current_action
    - next_update_time
  protect_sensitive_data: true

recovery:
  require_end_to_end_journey_verification: true
  require_data_integrity_review_when_applicable: true
  require_backlog_and_pending_work_review: true
  require_affected_segments_checked: true
  record_remaining_work_owner: true

review:
  after_relevant_incident: true
  scheduled_review_days: 90
  exercise_required_for_major_changes: true
~~~

**Cách dùng mẫu:** Người trực đọc chính sách để biết quyền tuyên bố; hệ thống alert chỉ tham chiếu **policy_id**, **service_id**, nguồn on-call và runbook. Các route/timer phải đồng bộ với hệ thống paging thật. Nhãn cảnh báo “critical” là một chỉ báo để ưu tiên kiểm tra, **không tự thay quyết định severity**. Khi có cập nhật, lưu bản chính sách được áp dụng tại thời điểm incident để phục vụ hậu kiểm.

### 13.1. Một biểu mẫu áp dụng thực tế

Đối với từng dịch vụ hoặc hành trình trọng yếu, cần tối thiểu một **phụ lục chính sách ứng phó**:

| Trường | Ví dụ nội dung |
| --- | --- |
| Dịch vụ/hành trình | checkout-api / paid-checkout |
| Owner và tuyến trực | commerce-reliability / route chính–dự phòng từ hệ thống on-call |
| Kỳ vọng nghiệp vụ | Người dùng tạo được đơn trả trước và không bị thu tiền trùng |
| SLI và điều kiện kích hoạt | Tỷ lệ hoàn tất đơn hợp lệ, sai lệch thanh toán/đơn hàng |
| Dấu hiệu rủi ro phải tuyên bố ngay | Giao dịch bị thu tiền nhưng thiếu đơn, nghi ghi trùng |
| Nhánh suy giảm được phép | Ẩn gợi ý sản phẩm, chuyển provider nếu đã được kiểm thử/phê duyệt |
| Quyền thao tác và phê duyệt | Technical owner quyết định trong giới hạn runbook; escalations cho thao tác rủi ro |
| Tiêu chí khôi phục | Hoàn tất giao dịch mẫu, SLI phục hồi, pending được đối soát |
| Liên kết | Bản đồ phụ thuộc, dashboard, runbook, status page, policy hiện hành |

## 14. Tình huống minh họa: thanh toán suy giảm trong giờ cao điểm

### 14.1. Bối cảnh và dữ kiện ban đầu

Hệ thống đặt hàng có hai phương thức: thanh toán trả trước qua Payment Adapter và trả sau khi nhận hàng. Lúc 09:00 có một thay đổi cấu hình ở tầng Payment Adapter. Đến 09:04, dashboard cho thấy:

- **Tỷ lệ hoàn tất đơn trả trước** giảm từ khoảng 98% xuống 82% trong 5 phút.
- Tỷ lệ timeout tới một payment provider tăng; một số giao dịch được đối tác báo đã chấp thuận nhưng checkout không trả được mã đơn.
- **Trả sau** vẫn hoạt động gần mức bình thường.
- Bộ phận hỗ trợ có nhiều phản ánh “đã trả tiền nhưng chưa thấy đơn”.
- Chưa rõ đây là lỗi payment provider, thay đổi cấu hình hay lỗi ghi Order Database.

Các dữ kiện đủ chỉ ra **nguy cơ tính đúng đắn thanh toán/đơn hàng** và tác động lên hành trình lõi. Không cần kết luận nguyên nhân để tuyên bố.

### 14.2. Áp dụng chính sách theo thời gian

| Mốc minh họa | Quyết định | Lý do hoặc bằng chứng |
| --- | --- | --- |
| **09:04** | Người trực nhận alert, đối chiếu SLI và phản ánh khách hàng | Ảnh hưởng thật; có dấu hiệu giao dịch chưa rõ trạng thái |
| **09:06** | Tuyên bố incident tạm thời, khởi tạo ticket/kênh, paging payments và checkout | Có trigger định tính về sai lệch giao dịch, không chờ đủ xác định root cause |
| **09:08** | Chỉ định IC, technical lead và người theo dõi đối soát; phân loại severity ban đầu | Tác động trên một phương thức thanh toán và nguy cơ dữ liệu cần phối hợp |
| **09:12** | Cập nhật nội bộ/CS, kiểm tra blast radius theo phương thức, vùng, nhóm khách | Truyền thông theo dữ kiện, chưa quy nguyên nhân cho vendor |
| **09:16** | Đánh giá rollback/chuyển provider theo runbook, kiểm tra idempotency và giao dịch pending | Không tạo thêm giao dịch trùng khi trạng thái chưa rõ |
| **09:23** | Sau biện pháp, tỷ lệ tạo đơn mới tăng lại; tiếp tục quan sát | Đã giảm ảnh hưởng nhưng chưa đủ điều kiện kết luận toàn bộ đã khôi phục |
| **09:40** | Kiểm thử trả trước/trả sau và đối chiếu giao dịch pending; báo trạng thái phần còn lại | Có bằng chứng end-to-end, vấn đề tồn đọng có owner |
| **Sau khôi phục** | Quyết định hạ mức/đóng theo chính sách, tạo postmortem không đổ lỗi | Tập trung điều kiện hệ thống và điểm thiếu trong runbook/alert |

Mốc giờ là **ví dụ đào tạo**, không phải SLO hay cam kết phải đạt. Nếu phát hiện giao dịch trùng diện rộng hoặc dữ liệu sai lệch nghiêm trọng, cần **nâng severity và đưa nhóm dữ liệu/bảo mật hoặc các bên phù hợp vào cuộc** theo chính sách.

### 14.3. Phân tích những quyết định dễ sai

**Sai lầm 1 — Chờ tìm đúng nguyên nhân trước khi tuyên bố.** Trong lúc chờ, nhiều giao dịch có thể bị thu tiền nhưng thiếu đơn. Chính sách cho phép tuyên bố bằng **tác động và rủi ro đã quan sát**.

**Sai lầm 2 — Tuyên bố SEV-1 chỉ vì Checkout là dịch vụ C1.** Cần xem tỷ lệ ảnh hưởng, hậu quả giao dịch, phân đoạn khách và mức lan rộng; severity có thể điều chỉnh khi có dữ liệu.

**Sai lầm 3 — Retry mọi giao dịch timeout.** Khi provider đã chấp thuận mà phản hồi tới Checkout bị mất, retry thiếu idempotency có thể thu tiền lần nữa. Cần đối soát bằng định danh giao dịch và quy trình được phê duyệt.

**Sai lầm 4 — Đóng incident khi 5xx về bình thường.** Các khoản thanh toán đang chờ và đơn chưa ghi có thể tiếp tục ảnh hưởng. Cần kiểm tra tính đúng đắn và công việc tồn trước khi đóng.

**Sai lầm 5 — Truyền thông “vendor gây lỗi” ngay từ đầu.** Hai hiện tượng xảy ra cùng lúc không đủ kết luận nhân quả. Cập nhật trạng thái phải phân biệt bằng chứng với giả thuyết.

## 15. Kiểm thử chính sách bằng tabletop và game day

Chính sách dễ tạo ra những câu mơ hồ như “báo cấp quản lý nếu nghiêm trọng” hoặc “thông báo kịp thời”. Diễn tập là cách phát hiện rằng người trực hiểu khác nhau hoặc không thể thực thi trong ca thật.

### 15.1. Một buổi tabletop mẫu

**Người tham gia:** On-call mới, owner dịch vụ, IC dự bị, người truyền thông và đại diện nghiệp vụ. Người dẫn đọc tình huống theo từng mốc mà không cung cấp toàn bộ thông tin ngay.

1. **Inject A:** Một alert 5xx tăng 8% trong 2 phút, chưa thấy phản ánh người dùng. Hỏi quyết định ban đầu, nguồn kiểm chứng và mốc xem lại.
2. **Inject B:** Sau 3 phút, tỷ lệ checkout thành công còn 75%, đã có phản ánh thu tiền không nhận đơn. Hỏi trigger tuyên bố, mức severity tạm thời và ai được quyền kích hoạt.
3. **Inject C:** On-call chính không phản hồi, backup nhận cuộc gọi nhưng không xem được runbook. Kiểm tra tuyến leo thang và quyền truy cập khẩn.
4. **Inject D:** Technical lead đề xuất chuyển traffic sang vùng dự phòng nhưng chưa rõ replication lag. Hỏi ai đánh giá rủi ro, quyền phê duyệt và cách bảo vệ dữ liệu.
5. **Inject E:** Giám đốc hỏi thời điểm khôi phục chắc chắn; khách hàng cần thông báo. Hỏi cách trả lời khi chưa có ETA.
6. **Inject F:** Lỗi mới hết, nhưng queue và pending transaction chưa xử lý xong. Hỏi tiêu chí hạ mức, khôi phục và đóng incident.
7. **Inject G:** Sau khi kết thúc, xem lại điều kiện nào khiến đội do dự hoặc chồng quyền; tạo action item và sửa policy/runbook.

Không dùng diễn tập để “đánh rớt” cá nhân; mục đích là kiểm tra **hệ thống và quy tắc ra quyết định**. Mọi phát hiện cần owner, hạn xử lý và lần thử lại.

### 15.2. Phiếu chấm theo khả năng thực thi

| Tiêu chí | Dấu hiệu đạt | Điều chỉnh nếu chưa đạt |
| --- | --- | --- |
| **Phân biệt alert và incident** | Nêu được trigger tác động/rủi ro, không dựa một metric đơn lẻ | Bổ sung ví dụ biên và quy tắc quyết định |
| **Tuyên bố đúng quyền** | Người trực biết ai có quyền, có thể kích hoạt trong tình huống khẩn | Rút bớt cấp duyệt, bổ sung quyền dự phòng |
| **Chọn severity có căn cứ** | Ghi mức, ảnh hưởng, độ tin cậy và mốc đánh giá lại | Sửa bảng severity và thang ví dụ |
| **Điều phối** | IC, technical owner, communications và backup rõ ràng | Làm rõ vai trò và chuyển giao |
| **Truyền thông** | Thông báo nói điều đã biết/chưa biết, hẹn lần cập nhật | Tạo mẫu và quyền duyệt |
| **Quyết định kỹ thuật** | Có runbook, quyền phê duyệt và kiểm tra an toàn | Bổ sung điều kiện/cơ chế hoàn tác |
| **Khôi phục** | Dùng SLI đầu cuối, dữ liệu, backlog và phân đoạn ảnh hưởng | Thêm phép kiểm tra recovery |
| **Hậu kiểm** | Có timeline và action item có người phụ trách | Gắn review vào vòng đời policy |

### 15.3. Chỉ số cải tiến chính sách

Các chỉ số nên đi kèm cách định nghĩa mẫu số và bối cảnh:

- **Thời gian phát hiện đến tuyên bố:** Declared at – Detected at; xem sự chậm trễ đến từ thiếu quyền, tiêu chí mơ hồ hay không có người trực.
- **Thời gian bắt đầu ảnh hưởng đến phát hiện:** Detected at – First impact; dùng nguồn dữ liệu để đánh giá khả năng quan sát.
- **Tỷ lệ incident có severity được ghi căn cứ:** Có mức, nguồn ảnh hưởng, người quyết định và thời điểm đánh giá lại.
- **Tỷ lệ paging thành công:** Đội cần thiết xác nhận trong thời hạn hỗ trợ của dịch vụ.
- **Độ đúng nhịp cập nhật:** Tỷ lệ bản cập nhật được gửi đúng lịch đã công bố, kèm thay đổi có ý nghĩa.
- **Tỷ lệ đóng incident với bằng chứng khôi phục:** Có kết quả người dùng, tình trạng dữ liệu và owner của vấn đề còn tồn.
- **Tỷ lệ hành động cải tiến hoàn thành:** Action item từ tabletop/postmortem có người chịu trách nhiệm và được kiểm thử.

Không khuyến khích giảm **số lượng incident được tuyên bố** như mục tiêu độc lập: có thể tạo động cơ che giấu gián đoạn. Hãy xem **chất lượng phát hiện, tốc độ phối hợp, tác động người dùng, khả năng khôi phục và mức độ học hỏi**.

## 16. Quản trị, phê duyệt và cập nhật chính sách

Một chính sách đang có hiệu lực cần:

| Thành phần | Yêu cầu |
| --- | --- |
| **Policy owner** | Người/nhóm chịu trách nhiệm cập nhật và giải quyết tranh chấp nội dung |
| **Approver** | Vai trò có thẩm quyền chấp thuận điều kiện và quyền hạn; có phối hợp bảo mật/nghiệp vụ khi liên quan |
| **Version / effective date** | Biết bản nào áp dụng tại thời điểm incident; lưu lịch sử để hậu kiểm |
| **Scope / exceptions** | Phạm vi dịch vụ và ngoại lệ được phê duyệt, kèm thời hạn xem lại |
| **Reference links** | Danh mục dịch vụ, severity matrix, on-call, runbook, status page và tài liệu bảo mật liên quan |
| **Review cadence / triggers** | Rà soát định kỳ và sau thay đổi lớn, incident hoặc diễn tập phát hiện điểm mơ hồ |
| **Training and access** | Người mới trực, IC dự bị và nhóm truyền thông tiếp cận được; có cách truy cập khẩn |

Phải có quy trình xử lý **xung đột giữa các chính sách**: ví dụ tổ chức có quy trình security incident riêng cho nghi lộ dữ liệu, quy trình khôi phục thảm họa và quy định pháp lý/hợp đồng. Chính sách ứng phó dịch vụ cần **chỉ rõ điểm chuyển tuyến và điều phối song song**, không tự ghi đè trách nhiệm của đội chuyên trách.

Khi thay đổi mức severity, lịch truyền thông hoặc quyền thao tác khẩn, nên tổ chức diễn tập ngắn trước ngày có hiệu lực. Tránh chỉ công bố một tệp policy rồi kỳ vọng mọi người nhớ: cần liên kết trực tiếp từ alert, service catalog, runbook và quy trình onboarding trực.

## 17. Bài tập áp dụng

**Bối cảnh:** Bạn xây dựng chính sách cho một nền tảng SaaS gồm **Login, Checkout, Analytics Dashboard và Notification Worker**. Checkout cần Login với người dùng đã đăng nhập; Notification Worker xử lý sự kiện bất đồng bộ; Analytics Dashboard phục vụ báo cáo doanh nghiệp. Giờ cao điểm có các sự kiện:

- **A:** CPU của Checkout 92% trong 4 phút, nhưng tỷ lệ thành công và latency hành trình bình thường.
- **B:** Login lỗi với 25% người dùng ở region A, không có fallback đã được kiểm chứng.
- **C:** Notification Worker trễ email 40 phút; mã xác thực trong email là bước bắt buộc của người dùng mới, còn email xác nhận đơn chỉ là hậu xử lý.
- **D:** Một số doanh nghiệp phản ánh số liệu Analytics Dashboard sai trong ngày cuối kỳ báo cáo, trong khi HTTP response vẫn 200.
- **E:** Một payment provider báo sự cố, nhưng hệ thống chưa đo được ảnh hưởng thực tế do thiếu metric theo phương thức thanh toán.

**Yêu cầu:**

1. Xác định tình huống nào cần tuyên bố incident ngay, tình huống nào cần xác minh và mốc xem lại; nêu rõ lý do theo ảnh hưởng/rủi ro.
2. Đề xuất bảng severity ba mức áp dụng cho SaaS này, nhưng **không gán severity tự động từ tên dịch vụ**.
3. Xác định người được quyền tuyên bố, quy tắc khi người trực chính không phản hồi, và cách chỉ định IC khi cần ba đội cùng phối hợp.
4. Viết một **biên bản tuyên bố tạm thời** cho tình huống D, gồm dữ kiện đã biết, điều chưa rõ, người phụ trách và lịch cập nhật.
5. Với tình huống C, giải thích vì sao cùng một Notification Worker có thể **chặn đăng ký mới** nhưng không chặn tạo đơn đã thành công.
6. Xây dựng điều kiện khôi phục riêng cho B, C và D; đưa thêm tiêu chí dữ liệu hoặc xử lý tồn đọng.
7. Viết bản cập nhật khách hàng cho tình huống E khi chưa rõ provider có thực sự gây lỗi; không suy đoán nguyên nhân hoặc hứa ETA.
8. Tạo ba inject tabletop nhằm kiểm tra quyền phê duyệt rollback/failover, công bố thông tin và quyết định đóng incident.

**Gợi ý tự đối chiếu:**

- A chưa đủ cơ sở tuyên bố nếu không có ảnh hưởng/rủi ro đáng kể; vẫn cần theo dõi xu hướng tài nguyên và SLO.
- B cho thấy ảnh hưởng trực tiếp đến đăng nhập, cần kích hoạt theo chính sách; mức severity dựa trên phạm vi và hậu quả thực tế.
- C yêu cầu phân tách theo **hành trình cần OTP** và **hành trình chỉ gửi email hậu xử lý**.
- D có nguy cơ **sai dữ liệu nghiệp vụ** dù HTTP 200; có thể cần tuyên bố và huy động owner dữ liệu/nghiệp vụ.
- E là tín hiệu đáng chú ý từ vendor; cần đánh giá người dùng thực tế, khai báo tạm thời khi rủi ro cao và tạo thêm tín hiệu đo theo provider.

## 18. Checklist nghiệm thu chính sách ứng phó

- [ ] Định nghĩa rõ **alert, incident, tuyên bố, severity, major incident, khôi phục và đóng sự cố**.
- [ ] Có **phạm vi dịch vụ, môi trường, hành trình người dùng, dữ liệu và phụ thuộc ngoài tổ chức**.
- [ ] Có **tiêu chí tuyên bố định lượng lẫn định tính**, bao gồm trường hợp dữ liệu/an toàn/rủi ro lớn cần kích hoạt ngay.
- [ ] Có quy tắc **tuyên bố tạm thời khi thiếu dữ liệu** và mốc bắt buộc đánh giá lại.
- [ ] Ma trận severity dựa trên **tác động thực tế**, có ví dụ biên, hướng dẫn nâng/hạ mức và không nhầm criticality.
- [ ] Người trực biết **ai có quyền tuyên bố, ai chỉ định IC, ai thay thế và tuyến leo thang** khi không ai xác nhận.
- [ ] Đã phân định **quyền điều phối, thao tác kỹ thuật, phê duyệt thay đổi khẩn và thông báo bên ngoài**.
- [ ] Có **mẫu biên bản tuyên bố**, incident ID, timeline, bằng chứng, severity và lịch cập nhật.
- [ ] Có chính sách **truyền thông khẩn**, chỉ công bố điều đã xác minh và bảo vệ thông tin nhạy cảm.
- [ ] Có tiêu chí **giảm thiểu, xác nhận khôi phục end-to-end, kiểm tra dữ liệu/backlog và đóng incident**.
- [ ] Có kênh phối hợp riêng cho **an ninh, quyền riêng tư, pháp lý hoặc khôi phục thảm họa** khi phù hợp.
- [ ] Chính sách được **phê duyệt, gắn phiên bản, có owner, đường tra cứu và khả năng truy cập khẩn**.
- [ ] Đã qua **tabletop/game day**; điểm mơ hồ được sửa và người trực mới có thể áp dụng độc lập.
- [ ] Postmortem và các số đo chất lượng giúp **cập nhật tiêu chí, runbook, cảnh báo và quy trình ứng phó**.

**Ghi nhớ:** Tuyên bố incident là một hành động **huy động và điều phối dựa trên ảnh hưởng/rủi ro**, không phải kết luận nguyên nhân hay bản án đối với người vận hành. Một chính sách tốt giúp người trực biết **khi nào kích hoạt, ai chịu trách nhiệm, cần thông tin gì và dựa vào bằng chứng nào để giảm thiểu rồi xác nhận khôi phục**. Sự rõ ràng đó tạo nền tảng cho Incident Command hiệu quả, truyền thông đáng tin cậy và học hỏi không đổ lỗi sau mỗi sự cố.
