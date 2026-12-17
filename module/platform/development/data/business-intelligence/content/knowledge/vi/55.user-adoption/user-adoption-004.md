# Thiết lập kênh hỗ trợ và tiếp nhận câu hỏi về số liệu

> **Chương:** Tiếp nhận sử dụng  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Khi người dùng thấy doanh thu trên dashboard khác với số trong file Excel, không biết một KPI được tính như thế nào, không mở được báo cáo hoặc cần giải thích vì sao dữ liệu chưa cập nhật, họ cần biết phải hỏi ai và gửi thông tin ở đâu. Nếu câu hỏi đến qua nhiều tin nhắn cá nhân, email rời rạc và cuộc họp không có ghi nhận, nhóm BI khó theo dõi trách nhiệm, thời gian phản hồi và kết quả xử lý.

Một kênh hỗ trợ tốt giúp người dùng gửi câu hỏi đúng nơi, cung cấp đủ bối cảnh và nhận được câu trả lời có thể kiểm chứng. Nhóm BI có thể phân loại câu hỏi, giao đúng người phụ trách, ưu tiên theo tác động kinh doanh và lưu lại kiến thức để giảm các câu hỏi lặp lại.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế mô hình kênh hỗ trợ BI với một điểm tiếp nhận chính thức.
2. Phân biệt câu hỏi về định nghĩa KPI, sai lệch số liệu, lỗi báo cáo, quyền truy cập và yêu cầu thay đổi.
3. Xây dựng mẫu ticket giúp người dùng cung cấp đủ thông tin để điều tra.
4. Phân loại, ưu tiên và chuyển yêu cầu đến đúng owner.
5. Thiết lập thời gian phản hồi, thời gian xử lý và quy tắc cập nhật trạng thái.
6. Viết câu trả lời có định nghĩa, kỳ dữ liệu, bộ lọc và bằng chứng đối chiếu.
7. Bảo vệ dữ liệu cá nhân, thông tin kinh doanh và quyền truy cập trong quá trình hỗ trợ.
8. Xây dựng knowledge base và hướng dẫn tự phục vụ.
9. Đo hiệu quả kênh hỗ trợ và cải thiện trải nghiệm người dùng.

## 2. Vì sao cần có kênh hỗ trợ chính thức?

Người dùng BI thường đặt các câu hỏi thuộc nhiều nhóm khác nhau:

- “Doanh thu tháng này đã bao gồm đơn hoàn tiền chưa?”
- “Vì sao dashboard Sales và file đối soát có tổng khác nhau?”
- “Dữ liệu trên báo cáo đang cập nhật đến ngày nào?”
- “Tôi không xem được dữ liệu của khu vực mình phụ trách.”
- “Có thể thêm chỉ số tỷ lệ khách hàng quay lại không?”
- “Báo cáo tải rất lâu khi chọn toàn bộ chi nhánh.”

Những câu hỏi này cần các năng lực xử lý khác nhau. Câu hỏi về định nghĩa KPI cần metric owner; sai lệch số liệu cần data owner và BI analyst; lỗi đăng nhập cần IT/IAM; lỗi refresh cần BI platform operator hoặc data engineering; yêu cầu thay đổi cần được đánh giá phạm vi và đưa vào backlog.

Kênh chính thức giúp:

- Không thất lạc yêu cầu trong tin nhắn cá nhân.
- Có mã yêu cầu và lịch sử trao đổi.
- Xác định người chịu trách nhiệm và người phê duyệt.
- Ưu tiên theo mức ảnh hưởng đến quyết định kinh doanh.
- Theo dõi thời gian phản hồi và thời gian giải quyết.
- Phân biệt lỗi hệ thống với câu hỏi nghiệp vụ.
- Tạo nguồn tri thức dùng lại cho người dùng khác.

## 3. Nguyên tắc thiết kế kênh hỗ trợ

### 3.1. Một điểm tiếp nhận chính thức

Người dùng nên có một địa chỉ hoặc cổng dễ nhớ để gửi câu hỏi. Đó có thể là service desk, biểu mẫu/ticket portal, hộp thư nhóm hoặc một hệ thống quản lý yêu cầu được tổ chức lựa chọn.

Các kênh khác như Teams, Slack, cuộc họp hoặc trao đổi trực tiếp có thể dùng để hỏi nhanh và hướng dẫn, nhưng yêu cầu cần theo dõi phải được ghi nhận vào hệ thống chính thức. Nếu câu hỏi bắt đầu trong chat, người hỗ trợ tạo hoặc yêu cầu người dùng tạo ticket và liên kết nội dung cần thiết.

### 3.2. Hỏi ít nhưng đủ thông tin

Không yêu cầu người dùng hiểu kiến trúc dữ liệu hoặc cung cấp log kỹ thuật phức tạp. Hãy hỏi những điều họ biết: báo cáo nào, trang nào, kỳ nào, bộ lọc nào, họ mong đợi điều gì và điều gì đang xảy ra.

Nhóm BI có trách nhiệm bổ sung thông tin kỹ thuật như model, query ID, refresh run ID hoặc source watermark trong quá trình điều tra.

### 3.3. Có owner và trạng thái rõ ràng

Mỗi yêu cầu cần có:

- Người tiếp nhận hoặc nhóm chịu trách nhiệm.
- Mức ưu tiên và lý do.
- Trạng thái hiện tại.
- Thời điểm cập nhật tiếp theo nếu chưa giải quyết.
- Kết quả và bằng chứng khi đóng.

### 3.4. Câu trả lời phải kiểm chứng được

Khi trả lời một câu hỏi về số liệu, ghi rõ KPI, kỳ dữ liệu, bộ lọc, đơn vị, timezone và nguồn định nghĩa. Tránh trả lời “số đúng rồi” mà không chỉ ra cách kiểm tra.

### 3.5. Không biến chat thành nơi cấp quyền hoặc chia sẻ dữ liệu

Không yêu cầu người dùng gửi mật khẩu, access token, file dữ liệu khách hàng hoặc thông tin nhạy cảm qua chat/email thông thường. Quyền truy cập phải được cấp qua quy trình phê duyệt; dữ liệu cần điều tra phải được chia sẻ qua vị trí được kiểm soát.

## 4. Mô hình các kênh hỗ trợ

Một mô hình tham khảo:

| Kênh | Mục đích | Cách quản lý |
|---|---|---|
| Service desk / ticket portal | Điểm tiếp nhận chính thức cho câu hỏi và sự cố | Có mã ticket, owner, priority và lịch sử |
| Hộp thư BI dùng chung | Phương án tiếp nhận khi chưa có portal | Chuyển email thành ticket, không để trong mailbox cá nhân |
| Teams/Slack channel | Hỏi nhanh, thông báo và hướng dẫn cộng đồng | Yêu cầu cần theo dõi phải được ghi vào ticket |
| Office hours | Giải đáp câu hỏi phức tạp, hướng dẫn sử dụng | Ghi nhận câu hỏi, quyết định và việc cần làm |
| Knowledge base | Hướng dẫn tự phục vụ và câu trả lời đã chuẩn hóa | Có owner, ngày cập nhật và phiên bản |
| Incident channel | Điều phối sự cố nghiêm trọng | Chỉ dùng cho incident; liên kết incident/ticket chính thức |

Không cần triển khai tất cả các kênh cùng lúc. Với nhóm nhỏ, một mailbox chung và ticket board có thể đủ để bắt đầu. Khi số lượng yêu cầu tăng, có thể chuyển sang service desk chuyên dụng mà vẫn giữ nguyên quy tắc phân loại và ownership.

### 4.1. Quy tắc sử dụng từng kênh

- Người dùng gửi câu hỏi qua kênh chính thức đã công bố.
- Người hỗ trợ không hứa xử lý chỉ dựa trên tin nhắn chưa được ghi nhận.
- Câu hỏi phát sinh trong cuộc họp được ghi thành action hoặc ticket.
- Incident bảo mật hoặc ngừng dịch vụ nghiêm trọng đi theo đường escalation khẩn cấp đã công bố.
- Knowledge base là nơi lưu câu trả lời ổn định; ticket là nơi theo dõi một trường hợp cụ thể.

## 5. Phân loại câu hỏi và yêu cầu BI

Phân loại đúng ngay từ đầu giúp tránh chuyển vòng giữa các nhóm.

| Loại | Ví dụ | Nhóm xử lý chính |
|---|---|---|
| KPI / Metric clarification | Doanh thu thuần có trừ hoàn tiền không? | Metric owner, business analyst |
| Data discrepancy | Tổng doanh thu dashboard khác sổ đối soát | BI analyst, data owner |
| Data freshness | Dữ liệu chưa có giao dịch sáng nay | Data engineering, BI operations |
| Report usability | Không biết dùng filter hoặc drill-through | BI support, report owner |
| Access request | Cần quyền xem báo cáo theo Region | Report owner, data owner, IAM |
| Access incident | Người dùng thấy dữ liệu ngoài phạm vi | Security/IAM, BI platform owner |
| Defect / Bug | Visual lỗi, measure sai hoặc report không tải | BI developer, platform team |
| Performance | Dashboard chậm hoặc query timeout | BI developer, data platform |
| Enhancement | Thêm dimension, KPI hoặc trang mới | Product/report owner |
| Training / How-to | Cần hướng dẫn sử dụng Power BI hoặc Tableau | BI enablement, super user |

Một ticket có thể có nhiều nhãn, nhưng nên chọn một loại chính để xác định luồng xử lý. Nếu câu hỏi về số liệu thực chất là lỗi bảo mật hoặc sự cố dữ liệu, cần chuyển sang quy trình incident tương ứng.

## 6. Mẫu thông tin tiếp nhận (intake template)

Biểu mẫu nên có các trường bắt buộc vừa đủ để nhóm BI tái hiện vấn đề:

| Trường | Bắt buộc? | Hướng dẫn cho người gửi |
|---|---|---|
| Tiêu đề | Có | Mô tả ngắn vấn đề hoặc câu hỏi |
| Loại yêu cầu | Có | KPI, sai lệch dữ liệu, refresh, quyền, lỗi, cải tiến hoặc đào tạo |
| Báo cáo / dashboard | Có nếu liên quan | Tên và link nội dung |
| Trang / visual | Khi phù hợp | Tên page, card, bảng hoặc biểu đồ |
| Kỳ dữ liệu | Có với câu hỏi số liệu | Ngày, tuần, tháng hoặc khoảng thời gian |
| Bộ lọc đang chọn | Có với sai lệch | Region, channel, product, status và các filter liên quan |
| Kết quả mong đợi | Có với sai lệch/lỗi | Số liệu hoặc hành vi người dùng mong đợi |
| Kết quả thực tế | Có với sai lệch/lỗi | Số liệu hoặc thông báo đang thấy |
| Thời điểm xảy ra | Có với lỗi | Ngày giờ và timezone |
| Tác động nghiệp vụ | Có | Ai bị ảnh hưởng, quyết định nào bị chậm |
| Mức khẩn cấp đề xuất | Có | Khẩn cấp, cao, bình thường hoặc thấp; nhóm hỗ trợ xác nhận lại |
| Ảnh chụp màn hình | Không | Che thông tin nhạy cảm trước khi gửi |
| Người liên hệ | Có | Người có thể trả lời câu hỏi bổ sung |

Không yêu cầu người dùng tự xác định nguyên nhân kỹ thuật. Nếu họ không biết tên model, query ID hoặc refresh ID, nhóm BI sẽ tra cứu sau khi có tên báo cáo, thời gian và mô tả vấn đề.

### 6.1. Mẫu ticket có thể sao chép

~~~text
Tiêu đề:
Loại yêu cầu:
Báo cáo / dashboard và link:
Trang / visual:
Kỳ dữ liệu:
Bộ lọc đang chọn:
Câu hỏi hoặc vấn đề:
Kết quả mong đợi:
Kết quả thực tế:
Thời điểm xảy ra và timezone:
Tác động nghiệp vụ:
Số người / nhóm bị ảnh hưởng:
Mức khẩn cấp đề xuất:
Ảnh chụp đã che thông tin nhạy cảm (nếu có):
Người liên hệ:
~~~

### 6.2. Ví dụ một ticket đầy đủ

~~~text
Tiêu đề: Doanh thu tháng 11 trên Sales Overview lệch file đối soát
Loại yêu cầu: Data discrepancy
Báo cáo: Sales Overview — link nội bộ của báo cáo
Trang / visual: Executive Summary / Net Revenue card
Kỳ dữ liệu: 01/11 đến 30/11/2026
Bộ lọc: Region = South; Channel = All
Câu hỏi: Vì sao card hiển thị 2,42 tỷ VND?
Kết quả mong đợi: 2,38 tỷ VND theo file đối soát đã duyệt
Kết quả thực tế: 2,42 tỷ VND trên dashboard lúc 09:15 ICT ngày 02/12
Tác động: Báo cáo họp kinh doanh khu vực đang chờ xác nhận
Số người bị ảnh hưởng: Nhóm quản lý South
Mức khẩn cấp đề xuất: Cao
Người liên hệ: Sales Operations
~~~

Ví dụ này cung cấp đủ ngữ cảnh để nhóm BI bắt đầu kiểm tra. Con số trong ticket là dữ kiện minh họa, chưa phải kết luận dashboard sai.

## 7. Hướng dẫn người dùng mô tả câu hỏi về số liệu

Một câu hỏi tốt cần tách ba phần:

1. **Định nghĩa:** người dùng đang hỏi chỉ số nào và hiểu nó ra sao?
2. **Phạm vi:** kỳ dữ liệu, bộ lọc, đơn vị và phạm vi tổ chức nào?
3. **Bằng chứng:** số nào đang thấy, số nào mong đợi và lấy từ nguồn nào?

Ví dụ chưa đủ:

> “Doanh thu sai, kiểm tra giúp.”

Ví dụ có thể xử lý:

> “Trên Sales Overview, trang Executive Summary, Net Revenue tháng 11/2026 với Region = South và Channel = All đang là 2,42 tỷ VND. File đối soát đã duyệt của Sales Operations là 2,38 tỷ VND. Hai số được xem lúc 09:15 ICT ngày 02/12. Nhờ kiểm tra định nghĩa hoàn tiền và thời điểm cập nhật.”

Nhóm BI có thể dùng mẫu hỏi bổ sung:

- Bạn đang xem link báo cáo nào?
- Có thể gửi thời điểm và timezone khi thấy số liệu không?
- Filter nào đang được chọn?
- Bạn đang so sánh với hệ thống hoặc file nguồn nào?
- Hai nguồn có cùng kỳ chốt dữ liệu không?
- Đây là câu hỏi giải thích định nghĩa hay nghi ngờ số liệu bị sai?

## 8. Quy trình tiếp nhận và phân loại (triage)

Quy trình chuẩn:

~~~text
User submits question / issue
            |
            v
Create ticket and acknowledge
            |
            v
Check required context
            |
            v
Classify request type and impact
            |
            v
Assign owner and priority
            |
            v
Investigate / answer / escalate
            |
            v
Validate result with requester or owner
            |
            v
Document resolution and close
            |
            v
Update knowledge base when reusable
~~~

### 8.1. Các bước triage

1. Tạo mã ticket và ghi nhận thời điểm nhận.
2. Gửi xác nhận đã nhận yêu cầu.
3. Kiểm tra các trường tối thiểu: báo cáo, câu hỏi, kỳ dữ liệu, filter và tác động.
4. Phân loại câu hỏi hoặc sự cố.
5. Xác định phạm vi ảnh hưởng và mức ưu tiên.
6. Gán owner chính và nhóm phối hợp.
7. Nếu thiếu thông tin, hỏi bổ sung một lần với danh sách cụ thể.
8. Nếu có dấu hiệu lỗi dữ liệu hoặc bảo mật nghiêm trọng, mở incident và thông báo đúng đầu mối.

Không chuyển ticket chỉ vì chưa biết nguyên nhân. Nhóm tiếp nhận đầu tiên chịu trách nhiệm giữ quyền sở hữu cho đến khi nhóm nhận mới xác nhận tiếp nhận.

## 9. Xác định mức ưu tiên

Mức ưu tiên nên dựa trên tác động và tính khẩn cấp, không dựa vào chức danh hoặc mức độ nhấn mạnh trong tin nhắn.

| Mức | Tiêu chí | Ví dụ |
|---|---|---|
| P1 - Critical | Dữ liệu sai nghiêm trọng ảnh hưởng quyết định lớn; nghi ngờ lộ dữ liệu; dịch vụ BI trọng yếu ngừng hoạt động diện rộng | Dashboard doanh thu điều hành sai do lỗi model; người dùng thấy dữ liệu ngoài quyền |
| P2 - High | Một nhóm hoặc quy trình quan trọng bị ảnh hưởng, không có workaround phù hợp | Báo cáo đóng kỳ không cập nhật trước giờ chốt |
| P3 - Normal | Một người hoặc nhóm nhỏ gặp lỗi có workaround | Một visual không hiển thị nhưng bảng chi tiết vẫn dùng được |
| P4 - Low | Câu hỏi hướng dẫn hoặc đề xuất cải tiến không khẩn cấp | Hỏi cách dùng slicer; đề xuất thêm dimension |

### 9.1. Ma trận tác động và khẩn cấp

| Tác động | Khẩn cấp cao | Khẩn cấp thấp |
|---|---|---|
| Cao | P1/P2 tùy phạm vi và rủi ro | P2 |
| Trung bình | P2/P3 | P3 |
| Thấp | P3 | P4 |

Nhóm BI xác nhận mức ưu tiên cuối cùng và ghi lý do. Sự cố bảo mật, truy cập trái phép hoặc dữ liệu nhạy cảm bị lộ phải theo quy trình incident response, kể cả khi số người bị ảnh hưởng chưa rõ.

## 10. Thời gian phản hồi và SLA

Phân biệt:

- **First response time:** thời gian từ khi ticket được tạo đến phản hồi có ý nghĩa đầu tiên, không chỉ là email tự động.
- **Time to triage:** thời gian để phân loại và giao owner.
- **Time to resolution:** thời gian đến khi có kết quả xử lý được xác nhận.
- **Update interval:** khoảng thời gian tối đa giữa các cập nhật khi ticket còn mở.

Ví dụ SLA khởi điểm cho nhóm BI trong giờ làm việc:

| Mức | Phản hồi đầu tiên | Triage / owner | Cập nhật khi đang xử lý |
|---|---:|---:|---:|
| P1 - Critical | 15 phút | 30 phút | Mỗi 30 phút hoặc khi có thay đổi quan trọng |
| P2 - High | 1 giờ làm việc | 2 giờ làm việc | Mỗi 4 giờ làm việc |
| P3 - Normal | 1 ngày làm việc | 2 ngày làm việc | Mỗi 2 ngày làm việc |
| P4 - Low | 2 ngày làm việc | 5 ngày làm việc | Theo kế hoạch backlog |

Các mốc trên chỉ là ví dụ để thiết kế dịch vụ, không phải cam kết mặc định của mọi tổ chức. Cần được BI service owner và các nhóm liên quan phê duyệt theo số lượng nhân sự, giờ hỗ trợ, mức độ quan trọng và khả năng trực.

### 10.1. Quy tắc tính SLA

- Công bố rõ timezone và lịch ngày làm việc.
- Xác định ngày nghỉ, maintenance window và giờ ngoài ca.
- Ticket chờ người gửi bổ sung thông tin cần có trạng thái riêng; chỉ tạm dừng đồng hồ nếu chính sách SLA quy định.
- Không dừng SLA chỉ vì ticket được chuyển nhóm.
- Tách thời gian phản hồi với thời gian giải quyết.
- Với incident P1, dùng quy trình trực/on-call riêng nếu tổ chức có.

## 11. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Mô tả câu hỏi, phạm vi và tác động; xác nhận kết quả |
| Service desk / L1 | Tiếp nhận, kiểm tra thông tin, phân loại cơ bản và cập nhật ticket |
| BI support / L2 | Điều tra report, filter, KPI, model và hướng dẫn người dùng |
| Data engineering / platform | Điều tra ingestion, pipeline, warehouse, refresh và capacity |
| Metric owner / business owner | Xác nhận định nghĩa nghiệp vụ và quyết định cách diễn giải |
| Data owner | Xác nhận quyền truy cập và cách sử dụng dữ liệu |
| Security / IAM | Xử lý xác thực, phân quyền và sự cố bảo mật |
| BI service owner | Quản lý SLA, backlog, chất lượng hỗ trợ và escalation |

Một ticket có thể cần nhiều nhóm, nhưng phải có một owner chịu trách nhiệm điều phối đến khi đóng. Người thực hiện kỹ thuật không tự quyết định thay đổi định nghĩa KPI nếu chưa có business/metric owner phê duyệt.

## 12. Trạng thái vòng đời ticket

Một workflow gọn có thể gồm:

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
|---|---|---|
| New | Yêu cầu vừa được ghi nhận | Có ticket ID |
| Acknowledged | Đã xác nhận nhận yêu cầu | Có phản hồi đầu tiên |
| Triage | Đang phân loại và xác định tác động | Đủ thông tin tối thiểu |
| Assigned | Đã có owner | Nhóm nhận xác nhận |
| In Progress | Đang điều tra hoặc xử lý | Có kế hoạch kiểm tra |
| Waiting for Requester | Chờ thông tin hoặc xác nhận | Ghi rõ câu hỏi cần trả lời |
| Waiting for Third Party | Chờ nền tảng/nhà cung cấp/nhóm khác | Có owner theo dõi và ngày cập nhật |
| Resolved | Đã có câu trả lời hoặc biện pháp khắc phục | Có bằng chứng và kết quả |
| Closed | Người gửi xác nhận hoặc hết thời hạn phản hồi theo chính sách | Có resolution note |
| Reopened | Vấn đề tái diễn hoặc câu trả lời chưa giải quyết được | Liên kết ticket trước |

Không dùng trạng thái Closed để che giấu ticket đang chờ nhóm khác. Nếu chuyển sang Waiting for Third Party, phải nêu rõ đơn vị đang giữ việc, bước tiếp theo và thời điểm cập nhật.

## 13. Cách trả lời câu hỏi về định nghĩa KPI

Với câu hỏi “chỉ số này có nghĩa là gì?”, câu trả lời nên có:

1. Tên KPI và định nghĩa đã được phê duyệt.
2. Công thức hoặc logic tổng hợp.
3. Đơn vị đo và grain.
4. Điều kiện bao gồm/loại trừ.
5. Kỳ dữ liệu và timezone.
6. Nguồn định nghĩa và metric owner.
7. Link tới glossary hoặc tài liệu liên quan.

Ví dụ:

~~~text
KPI: Net Revenue
Định nghĩa: Doanh thu ghi nhận sau khi trừ giảm giá và hoàn tiền đã được ghi nhận.
Đơn vị: VND
Grain: Order line theo ngày ghi nhận giao dịch
Bao gồm: Đơn hàng đã thanh toán và được ghi nhận trong kỳ
Loại trừ: Đơn pending, cancelled và giao dịch chưa được xác nhận
Timezone: Asia/Ho_Chi_Minh
Owner định nghĩa: Finance Data Owner
Nguồn: Metric Catalogue / Net Revenue
~~~

Ví dụ trên chỉ minh họa cách trình bày; công thức và điều kiện thực tế phải lấy từ metric catalogue đã duyệt. Nếu định nghĩa chưa được thống nhất, ghi rõ “đang chờ owner xác nhận”, không tự chọn cách tính rồi trình bày như quy tắc chính thức.

## 14. Cách xử lý câu hỏi sai lệch số liệu

Khi hai báo cáo cho kết quả khác nhau, không so sánh tổng số trước khi xác nhận hai bên đang dùng cùng phạm vi.

Checklist điều tra:

1. Cùng KPI definition và version chưa?
2. Cùng khoảng thời gian, timezone và ngày chốt chưa?
3. Cùng filter, Region, Channel, Status và loại tiền chưa?
4. Cùng grain và mức tổng hợp chưa?
5. Một nguồn đã trừ refund/cancelled/discount còn nguồn kia chưa?
6. Hai nguồn có cùng watermark hoặc thời điểm refresh không?
7. Có late-arriving data, duplicate hoặc missing partition không?
8. Có khác biệt do RLS hoặc quyền xem dữ liệu không?
9. Có thể tái hiện chênh lệch bằng truy vấn hoặc bảng đối chiếu không?

Kết quả điều tra nên chỉ rõ:

- Chênh lệch là bao nhiêu và ở phạm vi nào.
- Nguyên nhân đã xác nhận hay mới là giả thuyết.
- Nguồn nào là source of truth cho câu hỏi cụ thể.
- Có cần sửa dữ liệu, model, report hay chỉ cần giải thích định nghĩa.
- Ai phê duyệt kết luận và khi nào cập nhật lại người dùng.

Không tự sửa số liệu trên dashboard để khớp một file đối chiếu chưa được xác nhận. Nếu có nguy cơ quyết định kinh doanh dựa trên số sai, báo ngay cho business owner và áp dụng quy trình incident.

## 15. Cách xử lý yêu cầu quyền truy cập

Yêu cầu cấp quyền phải có:

- Người dùng hoặc nhóm cần quyền.
- Báo cáo, workspace, project hoặc dataset cụ thể.
- Mục đích công việc.
- Phạm vi dữ liệu cần xem, ví dụ Region hoặc Business Unit.
- Thời hạn nếu là quyền tạm thời.
- Quản lý, data owner hoặc report owner phê duyệt theo chính sách.

Nhóm hỗ trợ không cấp quyền trực tiếp chỉ vì người gửi mở ticket. Cần kiểm tra danh tính, vai trò, data classification và RLS/access filter. Với lỗi truy cập, phân biệt người dùng không đăng nhập được với người dùng đăng nhập thành công nhưng thiếu quyền nội dung hoặc dữ liệu.

Nếu phát hiện người dùng có thể thấy dữ liệu ngoài phạm vi, xử lý như sự cố bảo mật: bảo toàn bằng chứng, thông báo Security/IAM và data owner, hạn chế phân phối nếu cần, không chỉ gửi hướng dẫn thao tác cho người dùng.

## 16. Phản hồi người dùng và đóng yêu cầu

Một câu trả lời tốt nên có:

- Kết luận trực tiếp.
- Phạm vi đã kiểm tra.
- Bằng chứng hoặc cách tái hiện.
- Hành động đã thực hiện.
- Điều gì chưa thể xác nhận.
- Việc tiếp theo và người phụ trách nếu còn mở.

### 16.1. Mẫu phản hồi khi đã giải thích được số liệu

~~~text
Kết quả kiểm tra: Chênh lệch đến từ khác biệt thời điểm chốt dữ liệu.

Phạm vi: Sales Overview, Net Revenue, Region = South, tháng 11/2026.
Dashboard: dữ liệu đã nạp đến 02/12/2026 08:40 ICT.
File đối chiếu: chốt đến 01/12/2026 23:59 ICT.

Hai nguồn chưa cùng watermark nên chưa thể so sánh trực tiếp.
Nhóm BI sẽ đối chiếu lại sau khi batch cuối hoàn tất và cập nhật ticket.
~~~

### 16.2. Mẫu phản hồi khi cần thêm thông tin

~~~text
Nhóm BI đã nhận yêu cầu và cần bổ sung:
1. Link báo cáo và tên trang/visual.
2. Kỳ dữ liệu và các filter đang chọn.
3. Thời điểm nhìn thấy vấn đề, kèm timezone.
4. Nguồn hoặc số liệu bạn đang dùng để so sánh.

Bạn không cần gửi mật khẩu, token hoặc dữ liệu khách hàng.
Ticket sẽ được phân loại lại sau khi có thông tin trên.
~~~

### 16.3. Điều kiện đóng ticket

- Câu hỏi đã được trả lời bằng định nghĩa hoặc bằng chứng.
- Lỗi đã được khắc phục và kiểm tra lại.
- Yêu cầu thay đổi đã được chuyển sang backlog có owner và quyết định ưu tiên.
- Quyền truy cập đã được phê duyệt và xác minh.
- Người gửi được thông báo kết quả.
- Resolution note có nội dung đủ để người khác hiểu cách xử lý.

Nếu người gửi không phản hồi, áp dụng thời hạn nhắc và tự đóng theo chính sách đã công bố; cho phép mở lại nếu vấn đề còn tồn tại.

## 17. Knowledge base và tự phục vụ

Không nên để cùng một câu hỏi phải được giải thích thủ công nhiều lần. Chuyển câu hỏi lặp lại thành tài liệu ngắn có thể tìm kiếm.

Các nhóm nội dung nên có:

- KPI glossary: tên, định nghĩa, công thức, owner và ví dụ.
- Report guide: mục đích, người dùng, filter và cách đọc.
- Data freshness: lịch cập nhật, data-as-of và thời gian dự kiến.
- Troubleshooting: lỗi đăng nhập, quyền, refresh và query.
- How-to: export, drill-down, subscription và filter.
- Known issues: lỗi đã biết, workaround và ngày dự kiến sửa.
- Change notes: thay đổi KPI, model, dashboard và ngày hiệu lực.

Mỗi bài cần có owner, ngày cập nhật, phạm vi áp dụng, link báo cáo liên quan và ngày rà soát tiếp theo. Không đưa screenshot chứa dữ liệu nhạy cảm vào tài liệu mở cho toàn công ty.

### 17.1. Khi nào tạo bài knowledge base?

- Cùng một câu hỏi xuất hiện nhiều lần.
- Câu trả lời cần thống nhất giữa nhiều nhóm.
- Có quy trình xử lý lặp lại.
- Có thay đổi định nghĩa KPI hoặc cách dùng dashboard.
- Có lỗi đã biết và workaround ổn định.

Ticket ghi lại trường hợp cụ thể; knowledge base lưu cách giải quyết có thể tái sử dụng. Khi đóng ticket, liên kết bài knowledge base liên quan hoặc tạo bài mới nếu cần.

## 18. Office hours và cộng đồng người dùng

Office hours là phiên hỗ trợ định kỳ để người dùng hỏi trực tiếp, học cách đọc báo cáo và trao đổi về nhu cầu phân tích.

Thiết kế phiên:

1. Công bố lịch, chủ đề và cách đăng ký câu hỏi.
2. Yêu cầu người tham dự gửi link báo cáo, câu hỏi và filter trước nếu cần điều tra.
3. Phân biệt câu hỏi có thể trả lời trực tiếp với incident cần ticket riêng.
4. Không trình chiếu dữ liệu nhạy cảm trước người không có quyền.
5. Ghi quyết định, câu hỏi còn mở và người chịu trách nhiệm.
6. Chuyển câu hỏi lặp lại thành FAQ hoặc hướng dẫn.
7. Theo dõi các action sau phiên đến khi hoàn tất.

Office hours không thay thế kênh incident khẩn cấp hoặc quy trình cấp quyền. Mục tiêu là tăng hiểu biết và giúp người dùng sử dụng số liệu đúng cách.

## 19. Đo hiệu quả kênh hỗ trợ

Một số chỉ số vận hành:

| Chỉ số | Cách tính / ý nghĩa |
|---|---|
| Ticket volume | Số yêu cầu theo ngày/tuần/tháng |
| First response time | Thời gian đến phản hồi có ý nghĩa đầu tiên |
| Time to triage | Thời gian đến khi phân loại và giao owner |
| Time to resolution | Thời gian đến khi yêu cầu được giải quyết |
| SLA attainment | Tỷ lệ ticket đạt mục tiêu SLA |
| Reopen rate | Tỷ lệ ticket bị mở lại |
| Backlog age | Tuổi của ticket đang mở |
| Transfer rate | Tỷ lệ ticket phải chuyển nhóm |
| Self-service rate | Tỷ lệ câu hỏi được giải quyết qua tài liệu/tự phục vụ theo định nghĩa đã thống nhất |
| User satisfaction | Đánh giá của người gửi sau khi hỗ trợ |

### 19.1. Phân tích theo loại yêu cầu

Không chỉ xem tổng ticket. Phân tích theo:

- Loại yêu cầu: KPI, data discrepancy, access, refresh, performance, training.
- Báo cáo hoặc sản phẩm dữ liệu.
- Nhóm người dùng và đơn vị kinh doanh.
- Owner xử lý.
- Mức ưu tiên.
- Nguyên nhân gốc.
- Thời gian và số lần chuyển nhóm.

Nếu nhiều ticket tập trung ở một KPI, có thể định nghĩa chưa rõ. Nếu nhiều ticket hỏi dữ liệu cũ, lịch refresh hoặc thông tin data-as-of có thể chưa được truyền đạt tốt. Nếu access ticket tăng, cần xem lại mô hình nhóm và quy trình onboarding.

### 19.2. Chuẩn hóa cách tính chỉ số hỗ trợ

Trước khi so sánh nhóm hoặc tháng, thống nhất định nghĩa:

| Chỉ số | Công thức gợi ý | Lưu ý |
|---|---|---|
| SLA first-response attainment | Ticket có phản hồi đầu tiên trong SLA / ticket đến hạn phản hồi | Tách riêng theo priority |
| SLA resolution attainment | Ticket giải quyết trong SLA / ticket đến hạn giải quyết | Không gộp với first-response attainment |
| Reopen rate | Ticket đã resolved rồi mở lại / ticket đã resolved | Chọn cùng một cửa sổ quan sát |
| Transfer rate | Ticket có ít nhất một lần đổi owner group / ticket được giao | Chỉ tính chuyển nhóm, không tính đổi cá nhân trong cùng nhóm nếu chính sách không yêu cầu |
| Backlog age | Current time - created_at của ticket còn mở | Theo dõi median, P90 và số ticket quá hạn |
| Self-service resolution rate | Câu hỏi được xác nhận giải quyết qua tài liệu mà không cần hỗ trợ trực tiếp / tổng câu hỏi đủ điều kiện đo | Lượt xem bài viết không tự chứng minh câu hỏi đã được giải quyết |
| CSAT | Tổng điểm phản hồi / số phản hồi hợp lệ | Báo kèm response rate và thang điểm |

Quy định rõ ticket nào được tính vào mẫu số, cách xử lý ticket trùng, ticket spam, ticket bị hủy và ticket chờ người gửi. Khi thay đổi định nghĩa chỉ số, ghi version và ngày hiệu lực để không so sánh hai kỳ theo hai cách tính khác nhau.

## 20. Ví dụ vận hành từ lúc nhận câu hỏi đến khi đóng

Sales Operations gửi câu hỏi: “Net Revenue trên dashboard khu vực South khác file đối soát”.

**Bước 1 — Tiếp nhận**

BI support tạo ticket, ghi link dashboard, kỳ tháng 11/2026, Region = South, Channel = All, thời điểm và hai giá trị được so sánh.

**Bước 2 — Triage**

Phân loại Data discrepancy, xác định ảnh hưởng đến cuộc họp kinh doanh sắp tới và tạm xếp P2. BI support là owner điều phối; Metric owner và Data Engineering là nhóm phối hợp.

**Bước 3 — Điều tra**

- Metric owner xác nhận định nghĩa Net Revenue.
- BI analyst kiểm tra filter và công thức measure.
- Data Engineering kiểm tra source watermark và batch cuối.
- Nhóm đối chiếu refund, cancelled orders và duplicate records.

**Bước 4 — Kết luận**

Giả sử nguyên nhân được xác nhận là file đối soát chốt lúc 23:59 ngày 30/11, còn dashboard đã nhận batch điều chỉnh đến 08:40 ngày 02/12. Hai nguồn khác watermark nên chênh lệch chưa chứng minh KPI bị tính sai.

**Bước 5 — Phản hồi**

BI gửi kết quả, ghi rõ hai mốc dữ liệu và thời điểm đối soát lại. Metric owner xác nhận cách diễn giải.

**Bước 6 — Đóng và cải tiến**

Sau khi đối chiếu cùng watermark, ticket được đóng với resolution note. Nhóm BI bổ sung data-as-of lên dashboard và cập nhật FAQ về thời điểm chốt doanh thu.

Các mốc và tình huống trên là ví dụ đào tạo. Khi xử lý thực tế, phải dùng dữ liệu, định nghĩa và owner đã được tổ chức xác nhận.

## 21. Những lỗi thường gặp khi vận hành hỗ trợ

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhận yêu cầu qua chat cá nhân | Mất lịch sử và không đo được SLA | Chuyển yêu cầu vào ticket chính thức |
| Ticket chỉ ghi “số sai” | Không tái hiện được vấn đề | Yêu cầu report, kỳ, filter, expected/actual |
| Không có owner | Ticket bị bỏ quên hoặc chuyển vòng | Chỉ chuyển khi nhóm mới xác nhận nhận việc |
| Ưu tiên theo chức danh | Yêu cầu ít tác động chen hàng | Dùng impact và urgency |
| Trả lời không có định nghĩa | Người dùng tiếp tục hiểu sai KPI | Trích metric definition và owner |
| Sửa report để khớp file chưa duyệt | Tạo sai lệch mới | Xác nhận source of truth và business owner |
| Cấp Admin để sửa lỗi quyền | Tăng rủi ro dữ liệu | Cấp quyền tối thiểu theo quy trình |
| Đóng ticket khi chưa xác minh | Lỗi có thể tái diễn | Kiểm tra kết quả và ghi resolution note |
| Không cập nhật knowledge base | Câu hỏi lặp lại | Tạo FAQ/runbook từ ticket phù hợp |
| Không theo dõi backlog | Yêu cầu cũ bị quên | Review backlog và escalate ticket quá hạn |

## 22. Checklist triển khai kênh hỗ trợ BI

### Kênh và tiếp nhận

- [ ] Có một điểm tiếp nhận chính thức và dễ tìm?
- [ ] Có quy tắc chuyển câu hỏi từ chat/email vào ticket?
- [ ] Có kênh riêng cho incident khẩn cấp?
- [ ] Có thông báo giờ hỗ trợ, timezone và ngày nghỉ?
- [ ] Có mẫu intake với báo cáo, kỳ, filter, expected/actual và tác động?

### Triage và xử lý

- [ ] Có taxonomy cho KPI, sai lệch, refresh, access, defect, enhancement và training?
- [ ] Có mức ưu tiên dựa trên impact/urgency?
- [ ] Mỗi ticket có owner và trạng thái?
- [ ] Có SLA phản hồi, triage, resolution và update interval?
- [ ] Có quy trình escalation cho security/data incident?
- [ ] Có điều kiện xác minh và đóng ticket?

### Chất lượng và cải tiến

- [ ] Câu trả lời có KPI definition, kỳ dữ liệu, filter và bằng chứng?
- [ ] Có kiểm soát dữ liệu nhạy cảm và ảnh chụp màn hình?
- [ ] Có knowledge base với owner và ngày rà soát?
- [ ] Có office hours hoặc kênh đào tạo phù hợp?
- [ ] Có dashboard đo volume, FRT, resolution, SLA, reopen và backlog?
- [ ] Có review định kỳ để xử lý câu hỏi lặp lại và nguyên nhân gốc?

**Ghi nhớ:** Kênh hỗ trợ BI là một phần của sản phẩm dữ liệu. Người dùng cần biết hỏi ở đâu; nhóm hỗ trợ cần biết câu hỏi thuộc loại nào, ai chịu trách nhiệm và khi nào phải phản hồi. Ticket có đủ bối cảnh, câu trả lời có bằng chứng và knowledge base được cập nhật sẽ giúp người dùng tin tưởng số liệu và sử dụng báo cáo hiệu quả hơn.
