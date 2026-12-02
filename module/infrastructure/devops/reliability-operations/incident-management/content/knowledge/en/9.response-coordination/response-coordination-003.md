# Tạo bản tóm tắt hiện trạng và mục tiêu xử lý trước mắt

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Soạn một **bản tóm tắt hiện trạng sự cố (situation report, SITREP)** ngắn, có mốc thời gian, nguồn bằng chứng và mức độ chắc chắn để cả nhóm hiểu cùng một tình hình.
2. Phân biệt **điều đã quan sát**, **tác động đã xác nhận**, **ước lượng**, **giả thuyết** và **điều chưa biết**, tránh biến suy đoán kỹ thuật thành thông tin chính thức.
3. Chọn và công bố **mục tiêu xử lý trước mắt** theo thứ tự ưu tiên: an toàn dữ liệu/người dùng, ngăn ảnh hưởng lan rộng, giảm thiểu tác động, rồi kiểm chứng khôi phục.
4. Chuyển mục tiêu thành các hành động có người chịu trách nhiệm, kết quả mong đợi, giới hạn rủi ro và mốc đánh giá tiếp theo.
5. Cập nhật SITREP khi có bằng chứng mới, khi thay đổi mức độ nghiêm trọng, khi phương án giảm thiểu không hiệu quả và khi bàn giao Incident Command.

Bài học thuộc chương **Điều phối ứng phó** của **DEVOPS_INCIDENT_MANAGEMENT**: xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Ở giai đoạn điều phối, một bản tóm tắt đúng giúp người chỉ huy quyết định đúng việc cần làm **ngay bây giờ** mà không chờ có lời giải cho mọi câu hỏi.

> **Nguyên tắc cốt lõi:** SITREP mô tả **tình hình được biết tại một thời điểm** và mục tiêu hành động tiếp theo. Nó phải được cập nhật khi hiểu biết thay đổi; không phải lời khẳng định nguyên nhân cuối cùng hay cam kết trước về thời gian khôi phục.

## 1. SITREP là gì và vì sao cần?

**Situation report (SITREP)** là bản tổng hợp ngắn có cấu trúc về trạng thái sự cố tại một mốc thời gian xác định. Nó là “ảnh chụp” chung mà Incident Commander (IC), Operations Lead, Communications Lead, chuyên gia kỹ thuật, quản lý trực và các nhóm hỗ trợ có thể đọc để biết:

- **Dịch vụ/người dùng nào đang chịu ảnh hưởng?** Phạm vi, biểu hiện, mức độ và xu hướng có bằng chứng.
- **Ta biết điều gì, chưa biết điều gì?** Nguồn số liệu, độ mới của dữ kiện, các giả thuyết còn chờ xác minh.
- **Tình trạng ứng phó hiện tại ra sao?** Severity, trạng thái xử lý, biện pháp đang thực hiện, rủi ro hoặc điểm nghẽn.
- **Trong khoảng thời gian tới cần đạt điều gì?** Kết quả mong đợi, người chịu trách nhiệm, điều kiện dừng và mốc xem lại.
- **Khi nào và ở đâu sẽ cập nhật tiếp?** Lịch cập nhật, kênh điều phối và bản ghi sự cố chuẩn.

Một SITREP tốt giúp giảm thời gian người mới tham gia phải hỏi lại, tránh các nhóm hành động theo những giả định khác nhau, và cung cấp dữ kiện nhất quán cho thông báo nội bộ, khách hàng và postmortem.

### 1.1. Phân biệt với các loại tài liệu gần nhau

| Tài liệu | Chức năng | Khác SITREP ở đâu? |
| --- | --- | --- |
| **Cảnh báo monitoring** | Thông báo một điều kiện vượt ngưỡng hoặc bất thường | Chỉ là tín hiệu, chưa mô tả đầy đủ tác động người dùng và ý định ứng phó. |
| **Thông báo tuyên bố sự cố** | Ghi nhận tổ chức đã kích hoạt ứng phó; cấp incident ID, severity ban đầu, kênh và IC | Là mốc bắt đầu; SITREP tiếp tục tiến hóa trong quá trình xử lý. |
| **SITREP** | Chụp lại bức tranh hiện tại, nêu mục tiêu và bước tiếp theo | Ngắn, định hướng quyết định, có thời điểm hiệu lực. |
| **Timeline/decision log** | Lưu các sự kiện, thao tác, quyết định có thời điểm và tác giả | Chi tiết, theo trình tự; SITREP tóm lược từ dữ kiện và liên kết về timeline. |
| **Technical investigation notes** | Lưu log, trace, phép thử, phân tích giả thuyết | Có thể dài và chuyên sâu; SITREP chỉ kéo lên phát hiện ảnh hưởng đến quyết định. |
| **Thông báo khách hàng/status page** | Cập nhật tác động và tiến độ cho đối tượng bên ngoài | Được biên soạn từ sự thật đã kiểm chứng và phê duyệt; ít chi tiết nội bộ, bảo vệ dữ liệu nhạy cảm. |
| **Postmortem** | Tái dựng toàn bộ sự cố, phân tích các điều kiện góp phần và cải tiến | Viết sau sự cố, với bằng chứng tổng hợp; không thay thế điều phối tức thời. |

SITREP có thể được ghim trong kênh Incident Command, lưu trong incident-management tool hoặc xuất hiện ở mục “Current status” của bản ghi sự cố. **Chỉ một bản hiện hành được xem là nguồn tóm tắt chuẩn cho cùng incident**; các bản cũ vẫn được lưu với timestamp để tái dựng diễn biến.

## 2. Nguồn dữ kiện và mức độ tin cậy

SITREP cần ngắn nhưng không mơ hồ. Trước khi viết, xác định **số liệu đo cái gì**, **ở đâu**, **trong khoảng thời gian nào** và **nguồn nào xác nhận**.

### 2.1. Những nguồn thường cần đối chiếu

| Nguồn | Thông tin hữu ích | Giới hạn phải ghi nhớ |
| --- | --- | --- |
| Metrics/APM | Tỷ lệ lỗi, latency, throughput, saturation, backlog, xu hướng theo vùng/phiên bản | Có thể trễ, bị lấy mẫu, thiếu telemetry khi thành phần giám sát lỗi. |
| Synthetic checks | Khả năng thực hiện luồng chức năng quan trọng, ví dụ đăng nhập/checkout | Chỉ bao phủ kịch bản và khu vực mà test mô phỏng. |
| Log/trace | Lỗi cụ thể, request path, dependency, tương quan theo thời điểm | Mẫu log không tự đại diện cho mọi người dùng; có thể chứa dữ liệu nhạy cảm. |
| Ticket từ hỗ trợ/khách hàng | Dấu hiệu ảnh hưởng người dùng thực tế, phân đoạn bị tác động | Số ticket không phải số người dùng bị ảnh hưởng; báo cáo có độ trễ. |
| Deployment/change log | Thời gian và phạm vi thay đổi hệ thống | Tương quan thời gian **không chứng minh** thay đổi gây sự cố. |
| Runbook, SLO, lịch sử sự cố | Điều kiện kích hoạt, ngưỡng chất lượng, phương án giảm thiểu được phép | Cần kiểm tra phiên bản phù hợp; sự cố hiện tại có thể khác lần trước. |

**Kiểm tra độ mới:** “5xx đang 18%” có thể sai nếu dashboard hiển thị dữ liệu cuối cùng từ 10 phút trước. Nên ghi “18% trong cửa sổ 09:09–09:14 ICT, nguồn dashboard X, truy cập 09:15”. Với ảnh hưởng theo tỉ lệ, nêu mẫu số: số request, giao dịch hay người dùng; không suy diễn chúng bằng nhau.

### 2.2. Gắn nhãn sự thật, ước lượng và giả thuyết

Một cách làm đơn giản là chia mọi câu quan trọng thành năm loại:

| Nhãn | Cách hiểu | Ví dụ đúng |
| --- | --- | --- |
| **CONFIRMED (đã xác nhận)** | Có bằng chứng quan sát được từ nguồn đáng tin cậy, phù hợp phạm vi khẳng định | “Synthetic checkout tại Singapore thất bại 8/10 lần trong 09:10–09:15 ICT.” |
| **ESTIMATED (ước lượng)** | Suy ra từ mẫu dữ liệu hoặc phép tính, có sai số/chưa đủ bao phủ | “Ước khoảng 10–15% yêu cầu checkout APAC thất bại, dựa vào telemetry hiện có.” |
| **HYPOTHESIS (giả thuyết)** | Lời giải thích đang chờ kiểm tra | “Có thể liên quan thay đổi routing lúc 09:05; chưa xác nhận.” |
| **UNKNOWN (chưa rõ)** | Câu hỏi chưa có bằng chứng đủ để kết luận | “Chưa rõ có phát sinh giao dịch ghi nhận hai lần hay không.” |
| **DECIDED / IN PROGRESS** | Quyết định hoặc hành động, không phải dữ kiện nguyên nhân | “IC đã chấp thuận cô lập traffic từ vùng A; Ops đang thực thi.” |

Không dùng ngôn ngữ chắc chắn như “chắc chắn do DB”, “toàn bộ khách hàng đều bị ảnh hưởng” hoặc “đã khôi phục hoàn toàn” khi bằng chứng mới chỉ hỗ trợ một phạm vi hẹp. Có thể nói rõ rằng một ước lượng có độ tin cậy thấp và **ngay lập tức giao người làm rõ**, thay vì bỏ qua hoàn toàn tác động.

### 2.3. Thời gian phải rõ loại và múi giờ

Tối thiểu phân biệt:

- **`started_at`:** thời điểm ảnh hưởng bắt đầu, có thể chỉ là ước lượng.
- **`detected_at`:** thời điểm tín hiệu được phát hiện.
- **`declared_at`:** thời điểm kích hoạt incident chính thức.
- **`observed_window`:** khoảng dữ liệu đang mô tả, ví dụ 09:09–09:14.
- **`as_of`:** thời điểm trạng thái trong SITREP còn được coi là hiện hành.
- **`next_update_at`:** thời điểm cam kết công bố lần cập nhật tiếp theo.

Giữ timestamp ISO 8601 có offset hoặc UTC trong hệ thống; có thể hiển thị **ICT (UTC+07:00)** cho người trực ở Việt Nam. Đừng thay `declared_at` bằng thời điểm bắt đầu ảnh hưởng, cũng đừng coi `as_of` là thời gian của mọi phép đo bên dưới.

## 3. Cấu trúc SITREP đủ ngắn để đọc nhanh

Một mẫu hiệu quả thường trả lời **Tình hình – Hành động – Mục tiêu – Rủi ro – Cập nhật tiếp**. Bản tóm tắt đầu tiên có thể còn thiếu số liệu; ghi **chưa rõ** và người chịu trách nhiệm bổ sung vẫn tốt hơn việc chờ hoàn chỉnh.

| Thành phần | Câu hỏi bắt buộc | Ví dụ minh họa |
| --- | --- | --- |
| **Định danh và thời điểm** | Đây là incident nào? Tóm tắt có hiệu lực lúc nào? | `INC-20260416-0042; as of 09:16 ICT` |
| **Severity và trạng thái** | Đang được ưu tiên và xử lý ở giai đoạn nào? | `SEV-2 (tạm), INVESTIGATING` |
| **Tác động hiện tại** | Người dùng/dịch vụ/vùng nào bị ảnh hưởng, mức độ bao nhiêu? | “Checkout APAC thất bại nhiều; ước 12–18% request lỗi.” |
| **Bằng chứng và xu hướng** | Dữ kiện từ đâu, ở cửa sổ nào, đang tăng/giảm/không rõ? | “Gateway 5xx tăng 09:09–09:15; synthetic checkout lỗi.” |
| **Điều chưa biết / giả thuyết** | Còn khoảng trống quan trọng nào? | “Chưa xác minh ảnh hưởng đến tính toàn vẹn giao dịch.” |
| **Biện pháp hiện tại** | Đã làm, đang làm và kết quả quan sát là gì? | “Ops tạm dừng rollout, đang kiểm tra rollback.” |
| **Mục tiêu trước mắt** | Kết quả ưu tiên cần đạt trong khung đánh giá gần nhất là gì? | “Ngăn tăng thêm yêu cầu thất bại; kiểm tra an toàn dữ liệu.” |
| **Owner và phụ thuộc** | Ai chịu trách nhiệm? Có quyết định/chuyên gia nào đang chờ? | “Ops @payments-oncall; cần DB xác minh idempotency.” |
| **Rủi ro, mốc cập nhật, liên kết** | Điều gì không được làm? Khi nào thông tin tiếp theo xuất hiện? | “Không replay khi chưa chứng minh an toàn; cập nhật 09:26.” |

Không cần ép mọi tình huống vào đúng chín dòng. **Sự rõ ràng và tính hữu dụng cho quyết định** quan trọng hơn việc điền đủ biểu mẫu. Tuy vậy, bỏ incident ID, ảnh hưởng, người chịu trách nhiệm hoặc thời gian cập nhật khiến bản tóm tắt khó sử dụng.

### 3.1. Mẫu SITREP đầu tiên khi chưa rõ nguyên nhân

```text
[SITREP] INC-20260416-0042 | as of 09:16 ICT (UTC+07:00)
Severity: SEV-2 (tạm) | State: INVESTIGATING
Ảnh hưởng đã biết: Checkout APAC lỗi tăng, người dùng có thể không hoàn tất thanh toán.
Dữ kiện: Gateway 5xx ~16% yêu cầu trong 09:11–09:15 ICT;
         synthetic checkout lỗi tại 2 điểm kiểm thử (dashboard: <link>).
Xu hướng: Đang cao hơn baseline, chưa đủ dữ liệu để kết luận đã giảm.
Chưa rõ: Số khách hàng ảnh hưởng; giao dịch đã ghi nhận nhưng client timeout hay không.
Giả thuyết (chưa xác minh): Thay đổi routing gần thời điểm lỗi tăng.
Đang làm: Ops tạm dừng rollout; DB on-call kiểm tra trạng thái ghi giao dịch.
Mục tiêu ưu tiên 1: Ngăn ảnh hưởng tăng và giữ an toàn tính toàn vẹn giao dịch.
Mục tiêu ưu tiên 2: Chọn phương án giảm lỗi có kiểm soát, đo lại checkout.
Owner: IC @ic-oncall; Ops @payments-primary; DB @db-oncall.
Rủi ro/điều cấm tạm: Không replay giao dịch khi chưa kiểm tra idempotency.
Cần quyết định: Có chuyển traffic/rollback theo runbook sau khi đánh giá rủi ro?
Cập nhật tiếp: trước 09:26 ICT | Timeline: <incident record link>
```

Ở giai đoạn đầu, dữ kiện có thể rất ít. Nếu tỷ lệ lỗi hoặc khách hàng bị ảnh hưởng chưa đo được, ghi “chưa định lượng” và nêu nguồn kiểm tra tiếp theo. Tuyệt đối tránh bịa số liệu cho cảm giác mẫu “đầy đủ”.

### 3.2. Ba lớp trình bày theo nhu cầu

Cùng một sự cố có thể cần ba độ chi tiết:

1. **Một câu để gọi chú ý:** “INC-…: checkout APAC tăng lỗi, đang đánh giá giảm thiểu; IC @…, cập nhật tiếp 09:26.”
2. **SITREP 8–15 dòng cho điều phối:** tác động, bằng chứng, mục tiêu, owner, rủi ro và mốc tiếp theo.
3. **Trang incident/timeline cho truy vết:** đồ thị, log đã được xử lý an toàn, các quyết định, thao tác, người thực hiện và kết quả đo.

Không sao chép hàng trăm dòng log vào thông báo chính. Đưa liên kết và một câu diễn giải để người chỉ huy quyết định; phần kỹ thuật chi tiết thuộc ghi chú điều tra có quyền truy cập phù hợp.

## 4. Mục tiêu xử lý trước mắt khác nhiệm vụ kỹ thuật như thế nào?

**Mục tiêu (objective)** mô tả **trạng thái mong muốn** của hệ thống hoặc trải nghiệm người dùng. **Hành động (action/task)** là việc một người hoặc nhóm làm để đạt trạng thái đó. **Giả thuyết (hypothesis)** là lời giải thích cần kiểm tra. **Tiêu chí xác minh (verification)** là bằng chứng cho phép kết luận mục tiêu đã đạt.

Ví dụ:

| Loại | Câu diễn đạt | Vấn đề hoặc giá trị |
| --- | --- | --- |
| Giả thuyết | “Có thể lỗi do thay đổi connection pool.” | Chưa đủ để làm mục tiêu. |
| Hành động | “Rollback bản phát hành Payment API.” | Là một phương án; nếu rollback không giảm lỗi thì mục tiêu vẫn chưa đạt. |
| Mục tiêu mơ hồ | “Sửa lỗi nhanh nhất có thể.” | Không thể kiểm chứng hay chia trách nhiệm rõ. |
| **Mục tiêu tốt** | “Giảm tỷ lệ checkout thất bại về mức chấp nhận được theo ngưỡng vận hành và xác nhận luồng thanh toán an toàn.” | Nêu kết quả đối với người dùng và ràng buộc an toàn. |
| **Bằng chứng xác minh** | “Tỷ lệ lỗi, synthetic checkout và trạng thái xử lý giao dịch đạt tiêu chí khôi phục trong khoảng quan sát quy định.” | Có thể quyết định tiến độ và chuyển trạng thái. |

Vì vậy, IC nên hỏi **“Ta cần kết quả gì trong khoảng tới?”** trước khi hỏi **“Ai sẽ chạy lệnh gì?”**. Nhiều hành động có thể cùng hướng tới một mục tiêu, và cần đổi hành động khi bằng chứng cho thấy chúng không hiệu quả.

### 4.1. Thứ tự ưu tiên khi tình hình còn bất định

Một hướng ưu tiên thường hữu ích trong quản lý sự cố dịch vụ:

1. **Bảo vệ an toàn người dùng và tính toàn vẹn dữ liệu:** tránh mất, lộ hoặc xử lý trùng dữ liệu; ưu tiên yêu cầu bảo mật/pháp lý khi có liên quan.
2. **Chặn ảnh hưởng lan rộng:** dừng rollout rủi ro, cô lập thành phần bất ổn hoặc giữ đường lui an toàn khi được phép.
3. **Giảm tác động người dùng:** khôi phục đường đi tối thiểu, dùng failover/capacity/traffic shift/rollback nếu rủi ro chấp nhận được.
4. **Xác minh khôi phục:** đo người dùng thật và kiểm thử chức năng, kiểm tra backlog/side effects, tránh tuyên bố hồi phục khi lỗi chỉ tạm giảm.
5. **Duy trì thông tin liên lạc:** báo rõ điều đã biết, mốc cập nhật và điều kiện chuyển ưu tiên.

Đây là một **khung suy nghĩ**, không thay thế runbook hoặc quyền phê duyệt. Một hệ thống có yêu cầu an toàn vật lý, an ninh thông tin hay giao dịch tài chính có thể buộc dừng thao tác ngay để giữ bằng chứng hoặc bảo vệ tính toàn vẹn, dù cách đó làm chậm việc giảm 5xx.

### 4.2. Cách viết một mục tiêu có thể điều hành

Một mục tiêu xử lý trước mắt nên có:

- **Kết quả:** chức năng hoặc mức ảnh hưởng cần thay đổi, chẳng hạn “ngừng phát sinh giao dịch lỗi mới” hay “khôi phục khả năng xác thực”.
- **Phạm vi:** dịch vụ, luồng, khu vực, nhóm người dùng nào.
- **Chỉ báo kiểm chứng:** metric, synthetic, kiểm tra dữ liệu hoặc xác nhận người dùng, kèm thời gian quan sát.
- **Owner:** một đầu mối chịu trách nhiệm tổng hợp kết quả; có thể giao thêm người thực hiện.
- **Khung đánh giá:** lúc nào kiểm tra tiến triển và quyết định tiếp.
- **Giới hạn an toàn:** điều kiện không được vi phạm và khi nào phải dừng hoặc leo thang.

Ví dụ đầy đủ:

```text
[OBJECTIVE O1] INC-20260416-0042
Kết quả: Chặn sự gia tăng checkout thất bại tại APAC mà không gây xử lý
         trùng giao dịch.
Ưu tiên: P0 – bảo vệ người dùng và dữ liệu.
Owner: Ops Lead @payments-primary.
Bằng chứng: Tỷ lệ lỗi theo region, synthetic checkout và kiểm tra trạng thái
            transaction/idempotency.
Hành động đang cân nhắc: Tạm dừng rollout; đánh giá rollback có kiểm soát.
Giới hạn: Không replay hoặc sửa dữ liệu giao dịch khi chưa được xác minh
          và phê duyệt theo runbook.
Điểm đánh giá: 09:25 ICT; báo IC ngay nếu có dấu hiệu mất/ghi trùng dữ liệu.
```

Những ký hiệu `P0`/`O1` chỉ là **thứ tự mục tiêu trong một incident**, không phải thay đổi severity toàn hệ thống. Khung thời gian, ngưỡng số liệu và thẩm quyền hành động phải tuân theo chính sách của tổ chức; mốc ví dụ ở đây không phải SLA chung.

## 5. Từ SITREP đến quyết định: chu trình ngắn của Incident Commander

SITREP không phải một bản báo cáo được viết để “cho đủ thủ tục”. Nó tạo dữ liệu đầu vào cho **quyết định hiện tại**, rồi nhận phản hồi từ kết quả hành động để cập nhật bức tranh.

```mermaid
flowchart TD
    A["Thu bằng chứng: tác động, metrics, phản ánh, thay đổi"] --> B["Chốt SITREP theo thời điểm: đã biết / chưa biết"]
    B --> C["Xác định rủi ro, mục tiêu ưu tiên và điều kiện an toàn"]
    C --> D["IC phân công owner và quyết định hành động được phép"]
    D --> E["Ops/SME thực hiện, đo lại và ghi timeline"]
    E --> F{"Mục tiêu đạt hoặc tình hình thay đổi lớn?"}
    F -- "Đạt" --> G["Xác minh bền vững, chuyển mục tiêu hoặc trạng thái"]
    F -- "Chưa hoặc xuất hiện rủi ro" --> H["Điều chỉnh ưu tiên / phương án / escalation"]
    H --> B
    G --> B
```

### Bước 1 — Thu dữ kiện tối thiểu và chốt phạm vi

Operations Lead và các SME trả lời nhanh:

- Luồng người dùng quan trọng nào không hoạt động? Tại vùng, phân đoạn, phiên bản nào?
- Số liệu có nguồn, cửa sổ quan sát và baseline gì? Có độc lập giữa các nguồn không?
- Có dấu hiệu mất dữ liệu, ghi trùng, truy cập trái phép hoặc ảnh hưởng pháp lý không?
- Các biện pháp đang được thực thi có tạo thêm rủi ro hay phụ thuộc lẫn nhau không?
- Incident đã có **ID, severity và người chỉ huy** nào trong hệ thống quản lý?

Trong một sự cố lớn, IC không cần tự truy từng log. IC giao người chịu trách nhiệm tổng hợp và hỏi lại khi thông tin thiếu độ tin cậy.

### Bước 2 — Phát hành bản hiện trạng đầu tiên

IC hoặc Scribe theo ủy quyền đăng SITREP trong kênh điều phối chính, gắn ID và thời gian `as_of`. Comms sử dụng phần đã xác minh để chuẩn bị cập nhật cho các bên liên quan. Nếu IC phải xử lý quá nhiều luồng, giao người chuyên duy trì SITREP, nhưng **IC vẫn chịu trách nhiệm chốt mục tiêu và ưu tiên ứng phó**.

### Bước 3 — Chọn rất ít mục tiêu quan trọng

Trong vòng ứng phó gần nhất, thường nên tập trung **một đến ba mục tiêu rõ ràng**, tránh phân công 12 việc đồng hạng. Mục tiêu có thể song song khi có các owner riêng, chẳng hạn: (1) bảo vệ dữ liệu, (2) giảm lỗi người dùng, (3) xác minh phạm vi. Không để công việc điều tra nguyên nhân gốc chiếm hết năng lực nếu còn cách giảm thiểu an toàn.

### Bước 4 — Chuyển mục tiêu thành hành động có thể kiểm tra

Ví dụ:

| Mục tiêu | Hành động cụ thể | Owner | Dữ liệu báo lại |
| --- | --- | --- | --- |
| Chặn lỗi tăng thêm | Tạm dừng rollout đang diễn ra theo chính sách; đánh giá khả năng rollback | Release/Ops | Thời điểm dừng, version/phạm vi, error rate sau thay đổi. |
| Bảo vệ tính toàn vẹn thanh toán | Kiểm tra xem timeout có tương ứng giao dịch đã ghi sổ không | DB/Payments SME | Mẫu đối soát, kết luận giới hạn, rủi ro replay. |
| Giảm thất bại người dùng | Đề xuất chuyển traffic hoặc rollback có kiểm soát | Ops, quyết định theo runbook/IC | Rủi ro, cửa sổ đo, tỷ lệ thành công sau can thiệp. |
| Duy trì thông tin nhất quán | Soạn cập nhật ảnh hưởng và thời điểm cập nhật kế | Comms | Bản tin nội bộ/đối ngoại đã duyệt, nơi công bố. |

Khi một hành động cần approval, ghi **ai có thẩm quyền** và mốc phản hồi. Vai trò IC điều phối không tự động thay thế quy trình duyệt thay đổi dữ liệu, an ninh hoặc hành động rủi ro cao.

### Bước 5 — Chọn mốc đánh giá và điều kiện đổi hướng

Cập nhật theo cadence của runbook, nhưng khi có dấu hiệu ảnh hưởng lan rộng hoặc phát hiện rủi ro nghiêm trọng thì **thông báo ngay**, không đợi lần cập nhật định kỳ. Tại mốc đánh giá, mỗi owner cần nói:

- Đã thử hoặc triển khai gì, lúc nào và trên phạm vi nào?
- Kết quả đo được là gì, so với baseline hoặc mục tiêu?
- Điều gì vẫn chưa biết? Có dữ kiện mâu thuẫn không?
- Tiếp tục, dừng, đảo ngược hay chuyển phương án?
- Cần IC quyết định hoặc huy động thêm ai?

Sau đó IC chốt lại SITREP và mục tiêu cho vòng tiếp theo. Bản cũ vẫn được giữ để hỗ trợ timeline và học hỏi sau sự cố.

## 6. Chọn ưu tiên khi các phương án cạnh tranh

Trong sự cố, không phải hành động nào có thể “nhanh nhất” cũng an toàn. Dùng một bảng đánh giá ngắn để tránh sự hấp tấp:

| Tiêu chí | Câu hỏi khi xem xét một phương án |
| --- | --- |
| **Lợi ích giảm ảnh hưởng** | Phương án có cải thiện đúng luồng người dùng đang hỏng không? Bao phủ phạm vi nào? |
| **Rủi ro dữ liệu/an toàn** | Có thể gây mất, lặp, lộ dữ liệu, gián đoạn dài hơn hoặc hủy giao dịch không? |
| **Khả năng đảo ngược** | Nếu thất bại, có rollback hoặc dừng nhanh và an toàn không? |
| **Độ tin cậy bằng chứng** | Quyết định dựa trên phép đo, tài liệu đã kiểm tra hay giả thuyết chưa chứng minh? |
| **Thời gian và phụ thuộc** | Mất bao lâu để thực hiện và kiểm chứng? Đang chờ quyền, người hoặc công cụ nào? |
| **Ảnh hưởng đến năng lực đội ngũ** | Có cần nhiều nhóm thao tác đồng thời, tạo xung đột hoặc tăng tải IC không? |

Một ví dụ: với lỗi checkout và nguy cơ xử lý giao dịch hai lần, **replay hàng đợi ngay** có thể làm số liệu thành công cải thiện nhưng gây trùng giao dịch. Mục tiêu bảo vệ dữ liệu phải đặt giới hạn trước; Ops/DB kiểm tra idempotency, cơ chế đối soát và phê duyệt rồi mới cân nhắc replay. Việc trả lại lỗi có kiểm soát trong một khoảng ngắn đôi khi an toàn hơn một thao tác khiến trạng thái dữ liệu không thể phục hồi.

### 6.1. Mục tiêu không nên “khóa chết” vào một biện pháp

Cách viết dễ gây sai lầm:

> “Mục tiêu: rollback release mới trong 5 phút.”

Câu này mô tả một **tác vụ** và ngầm giả định rollback chắc chắn hiệu quả. Cách viết rõ hơn:

> “Mục tiêu: đưa luồng checkout về trạng thái có thể hoàn tất an toàn; Ops đánh giá rollback, chuyển traffic hoặc cô lập thành phần lỗi, báo IC phương án ít rủi ro nhất và cách xác minh.”

Nếu rollback không giảm lỗi, mục tiêu vẫn giữ nguyên; nhóm có thể đổi phương án mà không mất định hướng.

### 6.2. Tránh đặt deadline giả tạo

Đặt mốc **đánh giá lại** (review point) khác với hứa **khôi phục xong** (ETA). Khi chưa có cơ sở, hãy nói “Cập nhật tiếp trước 09:26” thay vì “Dịch vụ sẽ hoạt động lại lúc 09:26”. Mốc đánh giá giúp giữ nhịp mà không tạo áp lực đưa ra tuyên bố sai.

Một mục tiêu có thể dùng tiêu chí định lượng, nhưng phải lấy ngưỡng từ SLO/runbook thực tế và số liệu đáng tin cậy. Không áp một mức “5xx dưới 1% trong 5 phút” cho mọi hệ thống. Dịch vụ giao dịch có thể cần thêm xác minh end-to-end, backlog, đối soát dữ liệu và điều kiện quan sát kéo dài trước khi công bố khôi phục.

## 7. Tình huống xuyên suốt: lỗi checkout và nghi vấn xử lý giao dịch trùng

Giả sử nền tảng thương mại điện tử phục vụ nhiều khu vực qua Checkout API, Payments Service và hàng đợi callback. Lúc 09:09 ICT, tỷ lệ lỗi ở APAC tăng mạnh. Một bản rollout vừa được thực hiện, nhưng quan hệ nhân quả chưa được xác minh. Các mốc thời gian, số liệu, ký hiệu role và incident ID sau đây **là ví dụ huấn luyện**, không phải tiêu chuẩn vận hành chung.

### 7.1. Các sự kiện đã quan sát

| Thời điểm ICT | Dữ kiện hoặc hành động | Cách đưa vào SITREP |
| --- | --- | --- |
| **09:09** | Gateway 5xx tăng từ baseline khoảng 0,4% lên vùng 15–20% trong cửa sổ quan sát ban đầu. | “Lỗi tăng theo dashboard”; nêu nguồn, cửa sổ và chưa kết luận nguyên nhân. |
| **09:11** | Synthetic checkout APAC thất bại liên tiếp; nhóm hỗ trợ nhận phản ánh không hoàn tất thanh toán. | Có bằng chứng chức năng ảnh hưởng người dùng; chưa có số người bị tác động chính xác. |
| **09:12** | Incident được tuyên bố `INC-20260416-0042`, `SEV-2` tạm thời; IC tạm đã nhận. | Gắn ID, severity, thời gian và kênh điều phối chuẩn. |
| **09:16** | Dashboard hiện khoảng 16% 5xx trong 09:11–09:15; chưa xác định giao dịch timeout có được ghi nhận ở backend không. | Tách tác động đã biết với rủi ro dữ liệu chưa rõ. |
| **09:18** | Ops dừng rollout mới; DB kiểm tra idempotency và đối soát giao dịch. | Hai hành động có owner, mục tiêu và điều kiện an toàn khác nhau. |
| **09:23** | DB xác nhận một mẫu giao dịch timeout vẫn được ghi thành công; cần kiểm tra ranh giới retry để tránh charge trùng. | Độ ưu tiên bảo vệ dữ liệu tăng; chưa triển khai replay. |
| **09:27** | Đã thực hiện rollback có kiểm soát sau đánh giá; tỷ lệ 5xx giảm còn khoảng 5%, nhưng mẫu số cần đối chiếu và backlog chưa rõ. | Đã cải thiện nhưng **chưa chứng minh khôi phục hoàn toàn**. |
| **09:39** | Sau quan sát, synthetic checkout đạt và lỗi về ngưỡng runbook; nhóm đối soát hoàn tất phần kiểm tra bắt buộc. | Ops đề xuất xác nhận khôi phục, IC cân nhắc dựa trên toàn bộ tiêu chí. |

SITREP phải thay đổi khi dữ kiện thay đổi. Lúc 09:16, câu hỏi lớn là **có làm mất/ghi trùng dữ liệu hay không**; đến 09:27, mục tiêu chuyển từ tìm phương án giảm thiểu sang **xác minh ổn định và xử lý hệ quả còn lại**.

### 7.2. Bản tóm tắt vòng đầu

```text
[SITREP #1] INC-20260416-0042 | as of 09:16 ICT
Severity: SEV-2 (tạm) | State: INVESTIGATING
Impact: Checkout APAC lỗi tăng; customer impact đã xác nhận qua synthetic
        và ticket, chưa định lượng được số người ảnh hưởng.
Evidence: 5xx ~16% request từ 09:11–09:15 ICT, dashboard <link>.
Known unknown: Có thể request timeout nhưng payment đã commit; chưa đối soát.
Hypothesis: Có liên quan thay đổi routing, chưa chứng minh.
Objective 1: Bảo vệ tính toàn vẹn giao dịch; tránh retry/replay không an toàn.
  Owner: @db-oncall + @payments-primary | Review: 09:23.
Objective 2: Chặn lan rộng và chọn phương án giảm lỗi.
  Owner: @ops-lead | Review: 09:25.
In progress: Dừng rollout; kiểm tra idempotency và điều kiện rollback.
Risk/guardrail: Không replay batch khi chưa xác minh an toàn và được phê duyệt.
Next update: 09:26 ICT hoặc ngay khi tác động/rủi ro thay đổi.
Incident timeline: <link>
```

Nó không khẳng định nguyên nhân dù có deployment gần đó, đồng thời cung cấp **hai mục tiêu song song với người chịu trách nhiệm rõ ràng**.

### 7.3. Bản cập nhật sau khi thực hiện biện pháp giảm thiểu

```text
[SITREP #2] INC-20260416-0042 | as of 09:28 ICT
Severity: SEV-2 | State: MITIGATING / MONITORING (theo trạng thái công cụ)
Impact: Checkout APAC vẫn có lỗi; tỷ lệ 5xx đang giảm.
Evidence: Dashboard 09:25–09:27 ghi ~5% 5xx sau rollback;
          synthetic đang cải thiện, chưa đủ cửa sổ xác minh khôi phục.
Completed: Dừng rollout; rollback có kiểm soát 09:24–09:26 theo quyết định IC.
Still unknown: Trạng thái backlog callback và phạm vi giao dịch timeout đã commit.
Decision: Không replay backlog cho đến khi hoàn tất kiểm tra an toàn.
Objective 1 (tiếp tục): Đối soát toàn vẹn giao dịch, owner @db-oncall,
                        báo lại trước 09:35.
Objective 2 (chuyển trọng tâm): Xác minh checkout ổn định theo runbook,
                                owner @ops-lead, đo mọi vùng ảnh hưởng.
Risks: Sự cải thiện tạm thời có thể che lỗi còn tồn tại; chú ý backlog.
Next update: 09:38 ICT hoặc ngay khi phát hiện ảnh hưởng tăng trở lại.
Timeline: <link>
```

Nếu công cụ có trạng thái `MITIGATING` hoặc `MONITORING`, chọn **một trạng thái chính thức hiện hành** theo quy ước nội bộ; dòng ở trên nêu hai khả năng để minh họa điểm chuyển pha, không nên để dạng “MITIGATING / MONITORING” trong bản phát hành thật.

### 7.4. Đối chiếu mục tiêu và kết quả sau mỗi vòng

| Mục tiêu | Bằng chứng cần để đánh giá | Kết luận tại 09:28 | Bước tiếp |
| --- | --- | --- | --- |
| Giảm checkout thất bại | Error rate theo khu vực, synthetic, so sánh với baseline | **Cải thiện, chưa đủ xác minh** | Theo dõi thêm theo cửa sổ runbook. |
| Giữ an toàn giao dịch | Đối soát transaction, dấu hiệu ghi trùng, điều kiện retry/replay | **Chưa hoàn tất** | Không replay; DB tiếp tục kiểm tra. |
| Ngăn tác động lan rộng | Phạm vi request lỗi, traffic/rollout thay đổi, vùng liên quan | **Có tiến triển** sau rollback | Ops xác minh vùng và phiên bản còn hoạt động. |
| Cập nhật các bên liên quan | SITREP hiện hành và thông điệp đã phê duyệt | **Đủ điều kiện cập nhật tiến độ**, chưa đủ xác nhận kết thúc | Comms thông báo đang cải thiện, chưa hứa giờ hoàn tất. |

Từ đây, IC quyết định nhịp theo dõi, người giữ trách nhiệm và khi nào trạng thái được chuyển sang “recovered/resolved” theo chính sách. **“Error rate giảm” không tương đương “đã khôi phục”** nếu checkout vẫn thất bại với một số nhóm hoặc còn rủi ro giao dịch.

## 8. Giữ SITREP nhất quán qua các kênh và người tham gia

### 8.1. Một bản chuẩn, nhiều bản diễn giải phù hợp đối tượng

SITREP kỹ thuật có thể lưu các thông tin như component, giả thuyết, công cụ nội bộ và thao tác rollback. Communications Lead lấy phần **đã xác nhận** để soạn thông báo cho CS, quản lý, đối tác và khách hàng.

Một thông báo nội bộ hướng vận hành:

```text
[INTERNAL UPDATE] INC-20260416-0042 | 09:28 ICT
Checkout tại APAC vẫn có lỗi nhưng tỷ lệ lỗi đang giảm sau hành động
giảm thiểu. Nhóm đang xác minh tính ổn định và tình trạng giao dịch
còn tồn đọng. Chưa xác nhận thời điểm khôi phục hoàn toàn.
Đầu mối phối hợp: <kênh incident>; cập nhật tiếp: 09:38 ICT.
```

Một bản thông báo khách hàng có thể là:

```text
Chúng tôi đang xử lý tình trạng một số giao dịch thanh toán không hoàn tất
ở một số khu vực. Hệ thống đã có dấu hiệu cải thiện; chúng tôi tiếp tục
theo dõi và kiểm tra kết quả xử lý giao dịch. Chúng tôi sẽ cập nhật tiến độ
trong thông báo tiếp theo.
```

Mẫu khách hàng chỉ dùng khi đã được kiểm chứng và phê duyệt theo quy trình truyền thông. Không công bố tên tài khoản nội bộ, giả thuyết bảo mật, URL dashboard riêng tư hoặc số liệu không phù hợp với đối tượng nhận. Tùy quy định, thông điệp cũng có thể cần hướng dẫn an toàn cho người dùng, ví dụ tránh thử lại một giao dịch không chắc trạng thái; hướng dẫn phải được nhóm nghiệp vụ xác nhận trước.

### 8.2. Khi hai nguồn dữ kiện không khớp

Ví dụ APM báo error rate đã giảm, trong khi synthetic checkout tại một vùng vẫn lỗi. Không “lấy trung bình” để có con số trông nhất quán. Viết:

```text
[CONFLICTING EVIDENCE] as of 09:32 ICT
APM Gateway: 5xx giảm ở toàn APAC (cửa sổ 09:28–09:31).
Synthetic Singapore: checkout vẫn thất bại 4/5 lần lúc 09:30–09:32.
Chưa kết luận khôi phục. Owner @ops-lead kiểm tra phân đoạn, routing
và độ trễ telemetry; báo kết quả 09:36 ICT.
```

Một nguồn có thể đo request tầng gateway, nguồn kia đo hành trình người dùng hoàn chỉnh. Sự khác biệt tạo ra **một nhiệm vụ xác minh**, không phải lý do gạt bỏ dữ kiện bất tiện.

### 8.3. Thay đổi severity hoặc mất tính chính xác của số liệu

Khi phát hiện tác động lớn hơn, IC cập nhật severity **theo định nghĩa của tổ chức**, ghi lý do và mốc thời gian. SITREP kế tiếp phải phản ánh cấp độ mới và hành động liên quan. Khi số liệu bị thiếu hoặc hệ thống giám sát lỗi, ghi “telemetry không đầy đủ kể từ…” và tìm chỉ số thay thế; đừng tự suy diễn “không có lỗi” từ “không thấy dữ liệu”.

### 8.4. Nhịp cập nhật và bản nào là hiện hành

Kênh chính nên có **một nguồn liên kết đến SITREP mới nhất**. Mỗi lần phát hành:

1. Ghi incident ID, số phiên bản hoặc mốc `as_of`.
2. Nêu thay đổi quan trọng so với trước: tác động tăng/giảm, sự thật mới, quyết định, mục tiêu đổi, rủi ro mới.
3. Đặt lại owner và mốc cập nhật.
4. Lưu bản trước trong timeline, tránh sửa âm thầm những kết luận đã phát hành.
5. Đồng bộ đầu mối truyền thông để tránh khách hàng thấy các trạng thái mâu thuẫn.

Nếu chưa có dữ kiện mới nhưng đến kỳ cập nhật, vẫn có thể ghi **“không có thay đổi đã xác minh; các hành động A/B đang tiếp tục; cập nhật tiếp…”**. Im lặng kéo dài làm người liên quan khó phân biệt đang điều tra với đã mất phối hợp.

## 9. Bàn giao IC, thay đổi mục tiêu và quyết định dưới áp lực

### 9.1. Bàn giao cần đưa theo bản trạng thái hiện hành

Khi thay IC hoặc Ops Lead, SITREP là điểm vào nhưng chưa đủ một mình. Bản bàn giao nên nêu:

- ID, severity, state, phạm vi và xu hướng tác động.
- Nguồn dữ liệu chính và điều còn chưa rõ.
- Các **mục tiêu đang mở**, owner, hành động chạy dở và thời gian cần quyết định.
- Quyết định đã chốt, điều kiện rollback/dừng và các rủi ro chưa khép.
- Lịch cập nhật, vai trò đang đảm nhiệm và người được gọi nhưng chưa ACK.
- Link tới timeline, công cụ, cầu điều phối và các cuộc liên lạc nhạy cảm theo quyền hạn.

Người nhận cần xác nhận đã nắm trạng thái và quyền truy cập; người cũ hoặc người điều phối tạm tiếp tục chịu trách nhiệm cho đến khi bàn giao có hiệu lực. Không chỉ nhắn “@B tiếp quản nhé” và rời kênh.

### 9.2. Mục tiêu cần đổi khi giả định bị bác bỏ

Nếu ban đầu mục tiêu là “giảm checkout thất bại bằng rollback”, nhưng số liệu chứng minh rollback không cải thiện, **không tiếp tục rollback lặp lại để hoàn thành một chỉ tiêu hành động**. IC trở về mục tiêu gốc “giảm ảnh hưởng an toàn”, cập nhật bằng chứng phản bác, chọn giả thuyết/phương án khác và gắn mốc đo lại. Timeline ghi rõ lý do đổi phương án.

### 9.3. Incident kéo dài qua nhiều ca

Với sự cố kéo dài nhiều giờ hoặc ngày, có thể đặt mục tiêu theo các chân trời khác nhau:

| Chân trời | Ví dụ mục tiêu | Trách nhiệm |
| --- | --- | --- |
| **Ngay lập tức** | Chặn lan rộng, bảo vệ dữ liệu và giữ một đường dịch vụ an toàn | IC và Ops trực tiếp, được đánh giá liên tục. |
| **Vòng cập nhật gần nhất** | Đo hiệu quả phương án giảm thiểu, loại trừ rủi ro chính | Owners báo lại theo cadence, IC điều chỉnh. |
| **Khi tình hình ổn định hơn** | Xử lý backlog có kiểm soát, xác nhận độ ổn định, lập kế hoạch bàn giao | Ops/SME và người nhận ca mới. |
| **Sau khi khôi phục** | Tái dựng timeline, điều tra nguyên nhân góp phần, hoàn thiện action items | Nhóm postmortem và chủ sở hữu cải tiến. |

Không đẩy các mục tiêu postmortem dài hạn thành ưu tiên cao hơn việc bảo vệ người dùng trong thời gian sự cố còn ảnh hưởng. Cũng không bỏ quên công việc sau sự cố: gắn owner/ticket rõ ràng sau khi chuyển trạng thái.

## 10. Biểu mẫu có cấu trúc để tự động hóa và truy vết

Các tổ chức có thể dùng incident-management tool, bot hoặc mẫu ticket để điền SITREP. Dưới đây là **ví dụ YAML vận hành** minh họa nội dung; nó **không phải** metadata của bài học và không buộc mọi hệ thống dùng cùng tên trường.

```yaml
incident_id: INC-20260416-0042
sitrep_version: 2
as_of: "2026-04-16T09:28:00+07:00"
severity: SEV-2
state: MITIGATING
impact:
  summary: "Một phần checkout APAC vẫn không hoàn tất"
  estimated_scope: "Chưa định lượng số khách hàng ảnh hưởng"
  data_window: "2026-04-16T09:25:00+07:00/2026-04-16T09:27:00+07:00"
  source: "Gateway metrics và synthetic checkout"
  trend: improving
facts:
  - "Gateway 5xx giảm sau rollback có kiểm soát"
  - "Synthetic checkout cải thiện, còn cần xác minh theo runbook"
hypotheses:
  - description: "Thay đổi routing có thể liên quan"
    status: unverified
unknowns:
  - "Tính toàn vẹn của giao dịch timeout"
  - "Backlog callback có cần đối soát thủ công hay không"
objectives:
  - id: O1
    outcome: "Xác minh giao dịch không bị ghi trùng trước khi replay"
    owner: db-oncall
    review_at: "2026-04-16T09:35:00+07:00"
    guardrail: "Không replay khi chưa có xác nhận an toàn"
  - id: O2
    outcome: "Xác minh checkout ổn định ở toàn bộ vùng ảnh hưởng"
    owner: ops-lead
    review_at: "2026-04-16T09:38:00+07:00"
next_update_at: "2026-04-16T09:38:00+07:00"
coordination_url: "<kênh nội bộ>"
timeline_url: "<incident record>"
```

Khi triển khai thật, cần xác định owner được nhận diện theo cơ chế tổ chức, kiểm tra dữ liệu từ nguồn có thẩm quyền, lưu timestamp đúng và phân quyền đọc/ghi. Việc tự động điền không miễn cho IC kiểm tra câu chữ: bot có thể lấy số liệu sai vùng, nhầm cửa sổ hoặc sử dụng telemetry cũ.

### 10.1. Cơ chế kiểm soát chất lượng bản SITREP

Có thể thêm những kiểm tra đơn giản trong quy trình phát hành:

- **Tính nhất quán:** incident ID, severity, state khớp incident record mới nhất.
- **Thời gian:** có `as_of` và `next_update_at` hợp lệ, nguồn số liệu nêu rõ cửa sổ.
- **Tác động:** mỗi số phần trăm có đại lượng và phạm vi, tránh “20% khách hàng” khi chỉ đo 20% request.
- **Trạng thái sự thật:** nguyên nhân chưa được chứng minh không xuất hiện như kết luận.
- **Khả năng hành động:** có ít nhất một mục tiêu còn mở với owner và cách đánh giá.
- **An toàn:** những rủi ro trọng yếu và điểm cần phê duyệt được nêu rõ; không lộ dữ liệu nhạy cảm.
- **Truy vết:** quyết định lớn liên kết timeline; bản cũ không bị xóa mất lịch sử.

Nếu công cụ cảnh báo SITREP đã “stale” vì quá hạn cập nhật, đó là tín hiệu để nhắc người phụ trách xác minh, **không tự tạo ra số liệu hoặc kết luận**.

## 11. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ viết “đang điều tra, chưa rõ ETA” | Người trực khác không biết phạm vi, người phụ trách hoặc hành động hiện tại | Thêm ảnh hưởng, chứng cứ, mục tiêu, owner và mốc cập nhật. |
| Chép nguyên log và tất cả giả thuyết | IC bị ngập thông tin, khó thấy quyết định cần đưa ra | Tóm lược 1–2 phát hiện quan trọng, dẫn liên kết tới điều tra chi tiết. |
| Coi dấu hiệu giảm lỗi là đã phục hồi | Khách hàng tiếp tục gặp lỗi, backlog hoặc side effects bị bỏ qua | Xác minh chức năng end-to-end và dữ liệu theo tiêu chí runbook. |
| Đo request lỗi rồi báo tỉ lệ khách hàng bị ảnh hưởng | Sai phạm vi và làm mất lòng tin vào thông báo | Nêu rõ request/transaction/user, thời gian, vùng và giới hạn đo. |
| Lấy mốc cập nhật làm ETA khôi phục | Tạo cam kết thiếu căn cứ và áp lực hành động vội | Cam kết **lần cập nhật tiếp**, chỉ cung cấp ETA khi có cơ sở. |
| Liệt kê hàng chục task nhưng không có kết quả ưu tiên | Đội ngũ làm nhiều việc mà không biết điều gì quan trọng nhất | Chọn ít mục tiêu có kết quả, owner, điều kiện an toàn và điểm đánh giá. |
| Tự ghi mọi việc vào SITREP nhưng không cập nhật timeline | Không có dấu vết đầy đủ cho handoff/postmortem | Đưa quyết định và thao tác chi tiết vào bản ghi chuẩn; SITREP dẫn liên kết. |
| Sửa SITREP cũ để giấu kết luận đã sai | Khó tái dựng hiểu biết theo thời gian | Phát hành bản mới, nêu điều đã được điều chỉnh và lý do. |
| Thông báo một giả thuyết ra ngoài như nguyên nhân | Gây hiểu nhầm, rủi ro truyền thông và lệch hướng điều tra | Phân tách CONFIRMED/ESTIMATED/HYPOTHESIS, phối hợp Comms. |
| Đặt mục tiêu không xét an toàn dữ liệu | Giảm lỗi trước mắt nhưng tạo mất/ghi trùng dữ liệu | Nêu guardrail rõ và làm kiểm tra an toàn trước hành động không đảo ngược. |

## 12. Checklist trước khi phát hành và khi cập nhật

**Bản SITREP hiện tại có đủ để một người vừa vào ca hiểu phải làm gì không?**

- [ ] Có **incident ID**, severity hiện hành, trạng thái và thời điểm `as_of` kèm múi giờ.
- [ ] Nêu ảnh hưởng với dịch vụ, luồng người dùng, phạm vi và mức độ có thể kiểm chứng.
- [ ] Số liệu có nguồn, khoảng quan sát, đơn vị/mẫu số; cảnh báo nếu telemetry trễ hoặc không đủ.
- [ ] Đã tách sự thật đã xác minh khỏi ước lượng, giả thuyết và điều chưa biết.
- [ ] Ghi những biện pháp đang làm, owner và kết quả đã quan sát, không đồng nhất task với mục tiêu.
- [ ] Có **một vài mục tiêu ưu tiên** nhắm vào kết quả cần đạt cho người dùng/hệ thống.
- [ ] Mỗi mục tiêu có owner, bằng chứng xác minh, mốc xem xét, rủi ro/giới hạn cần giữ.
- [ ] Các quyết định đang chờ người phê duyệt được nêu rõ; không mặc định IC có mọi quyền.
- [ ] Có lần cập nhật tiếp theo và người chịu trách nhiệm phát hành.
- [ ] Liên kết kênh điều phối, dashboard và timeline đúng với incident ID chuẩn.
- [ ] Comms nhận bản hiện hành để các bên nghe một thông điệp nhất quán.
- [ ] Bản mới ghi rõ thay đổi lớn so với bản cũ; lịch sử cũ được giữ để phục vụ postmortem.

## 13. Bài tập thực hành

### Bài tập A — Từ dữ kiện rời rạc đến SITREP

Bạn nhận được những dòng sau vào 14:08 ICT:

- “Auth API lỗi nhiều!”
- “Grafana báo 5xx khoảng 9%, vùng EU, cửa sổ 14:02–14:07.”
- “Synthetic login tại Frankfurt thất bại 7/10 lượt.”
- “Có deploy 14:00; chắc do deploy.”
- “Chưa biết mobile có ảnh hưởng hay không.”
- “Đã khai báo incident `INC-20260416-0081`, SEV-2 tạm, IC @sre-primary.”

**Yêu cầu:** Viết bản SITREP tối đa 12 dòng, nêu ảnh hưởng, nguồn, điều chưa rõ, hai mục tiêu ưu tiên, owner đề xuất, giới hạn an toàn và mốc cập nhật. Không giả định deployment là nguyên nhân.

*Gợi ý đáp án:* Tóm tắt Auth API tại EU đang lỗi 5xx ~9% (đơn vị: request, cửa sổ 14:02–14:07), synthetic login Frankfurt thất bại 7/10; ảnh hưởng mobile và nguyên nhân chưa rõ. Mục tiêu ưu tiên là bảo vệ đường đăng nhập an toàn và giảm lỗi tại EU; giao Ops kiểm tra phương án cô lập/rollback có kiểm soát, SME xác minh tác động theo client/region. Đặt mốc báo lại và điều kiện dừng nếu phương án gây ảnh hưởng rộng hơn. Không cần tự bịa ngưỡng phục hồi.

### Bài tập B — Phân biệt mục tiêu với hành động

Cho ba câu:

1. “Restart toàn bộ Auth API ngay.”
2. “Khôi phục khả năng đăng nhập bình thường tại EU, xác minh trên synthetic và traffic thật.”
3. “Lỗi có thể do connection pool bị cạn.”

**Yêu cầu:** Gắn nhãn *hành động*, *mục tiêu* và *giả thuyết*; bổ sung một rủi ro cần đánh giá trước khi thực hiện câu 1.

*Gợi ý đáp án:* Câu 1 là hành động; câu 2 là mục tiêu; câu 3 là giả thuyết. Restart đồng loạt có thể làm giảm capacity, xóa trạng thái hoặc làm lỗi lan rộng. Cần xem runbook, tính sẵn sàng và phương án thực thi từng phần an toàn.

### Bài tập C — Khi dữ kiện mâu thuẫn

09:30 dashboard cho thấy 5xx giảm dưới ngưỡng cảnh báo ở tất cả region, nhưng CS tiếp tục nhận báo cáo thanh toán bị ghi nhận mà giao diện báo thất bại. Ops muốn đóng incident.

**Yêu cầu:** Đề xuất câu SITREP và quyết định của IC.

*Gợi ý đáp án:* Ghi **gateway 5xx đã cải thiện theo metric** nhưng trải nghiệm và tình trạng giao dịch có dấu hiệu bất nhất; **chưa xác nhận khôi phục**. Giao chủ sở hữu thanh toán/DB đối soát dữ liệu, kiểm tra end-to-end và trạng thái giao dịch, đánh giá mức độ nghiêm trọng lại nếu rủi ro dữ liệu tăng; giữ liên lạc và đặt điểm đánh giá tiếp theo. Không sử dụng việc hết cảnh báo làm điều kiện duy nhất để đóng.

### Bài tập D — Diễn tập nhóm

Chia thành IC, Ops, Communications Lead và Scribe. Người hướng dẫn đưa ba gói thông tin cách nhau vài phút: (1) cảnh báo lỗi tăng, (2) giả thuyết kỹ thuật mới, (3) bằng chứng giảm lỗi nhưng có nghi vấn dữ liệu tồn đọng. Sau mỗi gói, nhóm phải:

1. Phát hành SITREP mới trong tối đa một trang ngắn và nêu điều gì thay đổi.
2. Chọn tối đa ba mục tiêu trước mắt, gắn owner và tiêu chí kiểm chứng.
3. Ra một quyết định hoặc giao nhiệm vụ có mốc báo lại.
4. Đưa quyết định quan trọng vào timeline và tạo thông tin cho Comms.

Nhóm quan sát đánh giá: người vừa tham gia có biết **tình hình hiện tại**, **nguyên nhân nào mới chỉ là giả thuyết**, **đích ưu tiên**, **ai chịu trách nhiệm** và **khi nào đánh giá lại** không?

### Câu hỏi tự kiểm tra

1. Tại sao SITREP cần `as_of` khác với `detected_at` và `declared_at`?
2. Câu “5xx giảm xuống 2%” còn thiếu gì để một IC quyết định đã khôi phục?
3. Khác biệt giữa mục tiêu, hành động kỹ thuật và giả thuyết là gì?
4. Khi có một phương án giảm lỗi nhanh nhưng có nguy cơ mất dữ liệu, cần đặt mục tiêu và giới hạn thế nào?
5. Nếu dashboard và báo cáo khách hàng mâu thuẫn, có nên chọn một nguồn làm “sự thật duy nhất” để đóng incident?
6. Khi đến kỳ cập nhật mà chưa có phát hiện mới, nhóm nên thông báo gì?
7. Điều gì cần giữ lại để SITREP hỗ trợ bàn giao và postmortem không đổ lỗi?

**Kết quả mong đợi:** Người học có thể dựng một bức tranh hiện trạng **có thể kiểm chứng**, đồng thời công bố các mục tiêu ngắn hạn **hướng vào giảm ảnh hưởng một cách an toàn**, với người chịu trách nhiệm, bằng chứng đánh giá và nhịp cập nhật rõ ràng. SITREP khi đó trở thành công cụ ra quyết định của Incident Command, thay vì một bản tin thụ động.
