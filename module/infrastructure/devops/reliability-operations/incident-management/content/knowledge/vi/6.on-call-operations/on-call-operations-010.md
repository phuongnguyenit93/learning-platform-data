# Giảm mệt mỏi do cảnh báo và bảo vệ thời gian nghỉ của người trực

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **mệt mỏi do cảnh báo (alert fatigue)**, sự gián đoạn giấc ngủ, tình trạng quá tải nhận thức và tác động của chúng đến chất lượng phản ứng sự cố.
- Phân biệt **page cần phản ứng ngay**, **thông báo cần xem trong giờ làm**, **ticket công việc** và **tín hiệu quan sát chỉ dùng để chẩn đoán**.
- Cải thiện tỉ lệ cảnh báo có thể hành động bằng dữ liệu tác động khách hàng, SLI/SLO, ngưỡng duy trì, gom nhóm, loại trùng, ức chế hợp lý và vòng phản hồi từ người trực.
- Thiết kế lịch trực, primary/backup, phân tải, bàn giao, nghỉ bù và cơ chế thay người khi không còn đủ sức khỏe hoặc khả năng phản hồi.
- Giải quyết **page storm**, ca trực bị gián đoạn liên tục, alert lặp không hữu ích và xung đột giữa mục tiêu giảm nhiễu với nghĩa vụ không bỏ sót Sev1.
- Theo dõi số liệu công bằng, diễn tập điều chỉnh alert, thực hiện postmortem không đổ lỗi và đề xuất thay đổi có khả năng kiểm chứng.

Bài thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**, hướng tới năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức tác động, Incident Command, điều tra, giảm thiểu và xác minh khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Một đội chỉ có thể phản ứng tốt với sự cố lớn khi **những lần đánh thức người trực đủ hiếm, đủ có ý nghĩa và được hỗ trợ bằng nghỉ ngơi thực sự**.

> **Nguyên tắc trung tâm:** Pager là một yêu cầu con người phải gián đoạn cuộc sống để hành động, không phải một bảng hiển thị mọi dao động hệ thống. Tối ưu on-call không phải làm số alert về 0 bằng cách tắt giám sát; đó là **đảm bảo tín hiệu quan trọng đến đúng người kịp thời mà không tiêu hao năng lực ứng phó bởi nhiễu**.

## 1. Vì sao alert fatigue là vấn đề độ tin cậy?

**Alert fatigue** xảy ra khi người vận hành liên tục nhận những thông báo trùng lặp, kém liên quan, không có cách xử lý hoặc không xứng đáng đánh thức. Theo thời gian, tín hiệu quan trọng khó phân biệt với tiếng ồn. Người trực có thể bỏ lỡ thông báo, ACK theo thói quen, chậm phân tích, nhầm dữ kiện, hoặc ngại huy động hỗ trợ.

Đây là **rủi ro hệ thống**, không chỉ là việc từng người “thiếu tập trung”. Hệ thống alert, mức tải, lịch trực, công cụ và văn hóa ứng phó tạo ra điều kiện làm việc của họ.

### 1.1. Vòng lặp suy giảm nguy hiểm

~~~mermaid
flowchart TD
    A["Nhiều page không thể hành động / trùng"] --> B["Mất ngủ, gián đoạn, tăng tải nhận thức"]
    B --> C["Giảm khả năng phân biệt và phản ứng"]
    C --> D["Chậm triage, ACK đối phó, sai thao tác"]
    D --> E["Incident kéo dài hoặc thêm cảnh báo thứ cấp"]
    E --> A
    F["Giảm nhiễu + coverage + nghỉ phục hồi"] --> G["Duy trì sự tỉnh táo và phản ứng tốt"]
    G -. "Phá vòng lặp" .-> C
~~~

Rủi ro không chỉ ở thời điểm đang trực: sau đêm có nhiều page, kỹ sư vẫn có thể phải tham gia triển khai và quyết định phức tạp vào sáng hôm sau. Việc thiếu thời gian phục hồi có thể làm tăng khả năng thao tác thiếu thận trọng. **Không biến sức bền chịu page thành thước đo cống hiến**.

### 1.2. Những loại “ồn” thường gặp

| Nguồn ồn | Dấu hiệu | Rủi ro |
| --- | --- | --- |
| **Alert không có hành động** | Page CPU 70% nhưng không có runbook/ảnh hưởng, rồi tự hết | Người trực thức dậy nhưng không có quyết định hữu ích |
| **Trùng cùng nguyên nhân** | Một lỗi database tạo hàng chục page từ nhiều service | Người trực khó nhìn nguyên nhân/tác động chính |
| **Ngưỡng dao động (flapping)** | Metric sát ngưỡng bật/tắt liên tục | Page/resolve lặp lại, giảm tin cậy |
| **Sai severity/kênh** | Công việc tối ưu dung lượng không khẩn cấp lại page 02:00 | Phá giấc ngủ vì việc có thể làm trong giờ |
| **Alert quá nhạy sau rollout** | Một thay đổi chủ đích tạo cảnh báo chưa cập nhật rule | Page dù không phản ánh sự cố cần thức dậy |
| **Sai ownership** | Page đến đội không có quyền hoặc không quản lý thành phần | Mất thời gian chuyển đội, rủi ro không người nhận |
| **Thiếu nhóm tương quan** | Retry, timeout, 5xx và downstream failure phát riêng rẽ | Dồn nhiều notification cho một incident |
| **Lỗi hệ thống paging** | Retry vô hạn, gửi lại notification cũ | Người trực bị đánh thức nhiều lần mà không có sự kiện mới |
| **Thay ca thiếu đồng bộ** | Cả người cũ và mới đều nhận page | Gián đoạn không cần thiết, ownership mơ hồ |

**Không phải mọi alert lặp đều vô nghĩa.** Nếu cùng một lỗi tái diễn sau hồi phục, lan ra region mới hoặc mức ảnh hưởng tăng, cần tín hiệu mới phù hợp. Vì vậy giảm nhiễu phải dựa trên **mối quan hệ nguyên nhân–tác động và khả năng hành động**, không chỉ số lượng.

## 2. Xác định đúng mục đích của các kênh cảnh báo

Một hệ thống giám sát có nhiều cách truyền tín hiệu. Không nên xem mọi sự kiện đủ điều kiện được ghi nhận là đủ điều kiện **page ngoài giờ**.

| Loại | Ý nghĩa | Thời điểm phản ứng | Ví dụ |
| --- | --- | --- | --- |
| **Page / interrupt** | Cần một người có trách nhiệm hành động ngay để ngăn/giảm tác động đáng kể | Theo khung hỗ trợ đã cam kết, có thể 24×7 | Payment API mất khả năng thanh toán ở production |
| **Urgent message nhưng không page** | Cần xem sớm nhưng chưa có lý do đánh thức theo policy | Trong khung hỗ trợ phù hợp | Headroom giảm nhưng vẫn còn nhiều ngày xử lý |
| **Ticket** | Có việc cần chủ sở hữu, ưu tiên và hạn hoàn tất | Được lập lịch, không cần gián đoạn ngay | Nâng dung lượng dự kiến trong một tuần |
| **Dashboard/log/trace event** | Dữ liệu quan sát và điều tra | Khi triage hoặc xem định kỳ | Pod restart một lần nhưng SLI không đổi |
| **Thông báo thay đổi** | Ghi thay đổi có thể liên quan sự cố | Theo quy trình change, thường không page | Rollout hoàn tất, feature flag thay đổi có chủ đích |
| **Incident communication** | Cập nhật trạng thái cho người liên quan | Theo severity và lịch cập nhật | Thông báo đã giảm tác động, còn kiểm tra backlog |

Một cảnh báo nên **page** khi câu trả lời cho các câu hỏi sau hợp lý:

1. **Tác động hoặc rủi ro có đáng kể và đủ cấp bách không?**
2. **Có việc hữu ích phải thực hiện ngay, thay vì đợi giờ làm?**
3. **Có người/đội thực sự có quyền và năng lực làm việc đó không?**
4. **Có đủ ngữ cảnh giúp triage nhanh và quyết định đúng không?**
5. **Nếu không page lúc này, hậu quả nào sẽ xấu đi trước mốc xử lý bình thường?**

Nếu câu trả lời là “không biết”, cần xem lại alert và runbook. Không được mặc nhiên tắt tín hiệu khi có rủi ro nghiêm trọng chưa được hiểu; hãy dùng thử nghiệm và đánh giá với service owner để quyết định.

### 2.1. Severity không hoàn toàn là priority notification

Một metric “critical” ở hệ thống monitoring có thể chưa đáp ứng tiêu chí **Sev1 incident**. Ngược lại, một luồng người dùng thiết yếu bị hỏng nhưng CPU vẫn bình thường có thể là Sev1. Cần phân biệt:

- **Mức độ nghiêm trọng của sự cố:** dựa trên tác động khách hàng, nghiệp vụ, dữ liệu, bảo mật và khả năng phục hồi.
- **Mức ưu tiên xử lý công việc:** thứ tự trong backlog hoặc yêu cầu dịch vụ.
- **Độ khẩn cấp của thông báo:** có cần đánh thức ngay người trực hay không.

Những phân loại này cần có mapping được phê duyệt thay vì suy diễn máy móc từ nhãn alert.

### 2.2. Ví dụ quyết định

| Sự kiện | Chọn kênh theo policy minh họa | Lý do |
| --- | --- | --- |
| 70% thanh toán production lỗi trong nhiều phút, không có workaround | Page / mở incident Sev1 nếu đủ tiêu chí | Ảnh hưởng lớn, cần giảm thiểu ngay |
| Pod restart một lần, tự hồi phục, không đổi SLI | Event hoặc ticket nếu có vấn đề lặp | Không có hành động khẩn cấp đã xác minh |
| Chứng chỉ hết hạn sau 20 ngày | Ticket có owner/hạn và nhắc phù hợp | Có thời gian xử lý; không cần đánh thức tối nay |
| Chứng chỉ của đường thanh toán sắp hết hạn trong 30 phút, nguy cơ gián đoạn lớn | Page khi có đủ bằng chứng và hành động cấp bách | Rủi ro gần, cần giải quyết trước giờ làm |
| Hàng đợi tăng nhưng đang giảm theo kế hoạch sau maintenance | Theo dõi/ticket hoặc page nếu vượt guardrail | Cần xem tốc độ xử lý, nguy cơ dữ liệu và runbook |
| Một request 5xx của client không hợp lệ | Chỉ metric/log | Không chứng minh dịch vụ hỏng |
| Có dấu hiệu dữ liệu giao dịch bị sửa trái phép | Gọi tuyến ứng cứu bảo mật/incident ngay | Không chờ nhiều phút để tăng “độ tin cậy” alert |

Các điều kiện chỉ là ví dụ, không phải ngưỡng áp dụng chung cho mọi dịch vụ.

## 3. Đánh giá “có thể hành động” của mỗi page

Một page tốt nên kích hoạt một **quyết định hoặc hành động có căn cứ**, không chỉ khiến người trực xác nhận rồi quay lại ngủ.

### 3.1. Checklist chất lượng alert

| Thuộc tính | Câu hỏi kiểm tra |
| --- | --- |
| **Mục tiêu** | Alert bảo vệ hành trình người dùng, dữ liệu hoặc SLO nào? |
| **Độ khẩn cấp** | Vì sao không thể đợi đến giờ làm? |
| **Bằng chứng** | Metric/log/trace nào xác minh điều kiện, khoảng thời gian và phạm vi? |
| **Ảnh hưởng** | Bao nhiêu người dùng, request, region hoặc giao dịch bị ảnh hưởng, hay chỉ là giả thuyết? |
| **Owner** | Service/team/lịch primary, backup nào phải nhận? |
| **Hành động** | Bước đầu trong runbook là gì? Khi nào phải gọi SME/IC? |
| **Ngưỡng** | Điều kiện bắt đầu và kết thúc có chống dao động? |
| **Liên kết** | Có dashboard/incident ID/runbook/last change link không? |
| **Bảo mật** | Notification có tránh token, PII và dữ liệu nhạy cảm không? |
| **Kết quả** | Làm thế nào biết đã giảm thiểu/khôi phục? |

Nếu thiếu runbook, không phải alert nào cũng nên tắt; nhưng cần **ưu tiên viết hành động ứng phó tối thiểu và owner** trước khi coi rule là hoàn chỉnh.

### 3.2. Ví dụ cải thiện nội dung

**Page yếu:**

> CRITICAL: database CPU high, cluster-a.

**Page có thể hành động hơn:**

> Payment API production — tỷ lệ giao dịch thành công dưới ngưỡng tác động được phê duyệt trong 5 phút tại region A; trace cho thấy timeout đến database tăng. **Chưa xác định nguyên nhân.** Primary: Core Payment on-call. Mở dashboard giao dịch + dependency, kiểm tra thay đổi gần đây và xác minh phạm vi; gọi Data Platform nếu xuất hiện lỗi kết nối theo runbook. Incident ID/alert fingerprint và link điều tra đính kèm.

Ví dụ thứ hai **không kết luận “database lỗi là nguyên nhân”** nếu chỉ thấy tương quan. Nội dung có thể được dựng từ các nhãn/annotation đã kiểm tra; không chứa số liệu không có nguồn hoặc dữ liệu cá nhân.

## 4. Dùng SLI/SLO và tác động để giảm alert máy móc

Một số cảnh báo hạ tầng chỉ mô tả **triệu chứng**, không mô tả trải nghiệm người dùng. Những alert liên quan SLI/SLO và nguy cơ cạn error budget có thể giúp ưu tiên phản ứng theo hậu quả thực.

### 4.1. SLI nào phản ánh trải nghiệm?

Ví dụ với Payment API:

- **Availability/success rate:** tỷ lệ yêu cầu hoặc giao dịch hợp lệ thành công theo định nghĩa nghiệp vụ.
- **Latency:** tỷ lệ yêu cầu quan trọng nằm trong ngưỡng thời gian chấp nhận.
- **Correctness:** giao dịch không bị ghi nhận trùng/sai hoặc mất dữ liệu.
- **Freshness/backlog:** hàng đợi retry, cập nhật trạng thái và thời gian chờ có còn trong giới hạn.
- **Dependencies:** lỗi nhà cung cấp, dữ liệu hoặc mạng, dùng để hỗ trợ chẩn đoán.

Không nên chỉ dựa vào CPU/pod restart nếu **người dùng vẫn hoàn toàn không bị ảnh hưởng**. Tuy nhiên, các chỉ số dẫn báo như dung lượng còn rất thấp hoặc nguy cơ mất dữ liệu có thể cần page **trước khi SLI suy giảm**, khi biện pháp chủ động là cấp bách và thực sự hiệu quả.

### 4.2. Khái niệm burn rate

Với SLO availability theo một cửa sổ đã chọn, **error budget fraction** là phần lỗi được phép. **Burn rate** cho biết tốc độ tiêu thụ ngân sách lỗi so với tốc độ cho phép trong cùng định nghĩa.

Ví dụ công thức khái niệm:

~~~text
Error budget fraction = 1 - SLO_target

Observed bad-event fraction =
  bad_events_in_window / eligible_events_in_window

Burn rate =
  Observed bad-event fraction / Error budget fraction
~~~

Với SLO 99,9%, error budget fraction = 0,001. Nếu tỷ lệ yêu cầu xấu trong cửa sổ quan sát là 0,01 (1%), burn rate xấp xỉ 10 lần tốc độ tiêu thụ được phép. Đây là **ví dụ toán học**, không phải rule paging hoàn chỉnh. Cần định nghĩa yêu cầu “eligible”, lỗi nghiệp vụ, khoảng thời gian, ngưỡng mẫu tối thiểu và chính sách SLO trước khi dùng.

### 4.3. Vì sao cửa sổ ngắn và dài có thể bổ trợ nhau?

Một spike lỗi vài giây có thể chưa cần page, nhưng lỗi kéo dài hàng chục phút hoặc burn rate cực cao cần phản ứng nhanh. Một chiến lược thường dùng là **đa cửa sổ (multi-window)**:

- **Cửa sổ ngắn** phát hiện biến động tác động nhanh.
- **Cửa sổ dài** xác nhận tác động có ý nghĩa/duy trì, tránh page vì spike thoáng qua.
- **Ngưỡng tác động cực cao hoặc mất dữ liệu** có thể yêu cầu đường phản ứng đặc biệt, không đợi cửa sổ dài.

Đừng sao chép ngưỡng burn rate của một tổ chức khác vào production. Tùy lượng traffic, cửa sổ ít mẫu có thể gây sai số; cần backtest trên dữ liệu và có bài kiểm chứng các incident thật từng xảy ra.

### 4.4. Điều chỉnh nhưng không làm mất tín hiệu quan trọng

| Cách giảm nhiễu | Có ích khi | Rủi ro phải kiểm tra |
| --- | --- | --- |
| Bám sát SLI của người dùng | Metric hạ tầng báo quá nhiều | Bỏ qua dấu hiệu nguy cơ dữ liệu/bảo mật trước khi SLI đổi |
| Yêu cầu điều kiện duy trì | Alert chập chờn trong vài giây | Phát hiện chậm sự cố cần phản ứng tức thời |
| Ngưỡng phục hồi riêng (hysteresis) | Metric dao động quanh ngưỡng | Alert giữ trạng thái lâu hơn cần thiết hoặc reset sai |
| Cửa sổ dài/ngắn | Spike ngắn không tác động, lỗi kéo dài có ý nghĩa | Cấu hình sai làm bỏ lỡ sự cố traffic thấp |
| Tách page với ticket | Việc có thể giải quyết vào giờ làm | Vô tình chuyển tình huống khẩn cấp thành ticket |
| Tối ưu ngưỡng theo giờ hỗ trợ | Dịch vụ không hỗ trợ 24×7 | Không phản ánh đúng cam kết với khách hàng hoặc sự kiện mùa vụ |

## 5. Giảm trùng và tương quan cảnh báo bằng kỹ thuật

Một sự cố thật có thể tạo nhiều triệu chứng. Mục tiêu của xử lý nhiễu là **một bức tranh tác động rõ, đủ tín hiệu mới để xử lý**, không xóa dấu vết.

### 5.1. Deduplication

**Dedup** nhóm những lần lặp của cùng một tín hiệu bằng fingerprint/labels ổn định. Nếu cùng một lỗi chưa hồi phục, retry không nên tạo page mới vô hạn.

Cần lưu ý:

- Fingerprint nên có service/environment/region và điều kiện xác định phù hợp.
- Thay đổi nhãn biến động như request ID hoặc pod ID có thể làm fingerprint đổi liên tục.
- Khi tác động tăng hoặc có một sự cố khác, không được gộp khiến người trực bỏ lỡ tín hiệu nghiêm trọng.
- Hệ thống cần giữ timeline lần xuất hiện, cập nhật và thời điểm khôi phục, thay vì xóa lịch sử.

### 5.2. Grouping/correlation

Khi database mất kết nối tạo 5xx ở ba API, nên nhóm vào một incident có phạm vi rõ, các triệu chứng liên quan nằm trong ngữ cảnh. Tuy nhiên phải kiểm tra hai tình huống:

- Nếu một API mới trở nên critical trong khi nhóm cũ đã ACK, policy có cần **tái page vì mức tác động tăng**?
- Nếu nhiều lỗi không cùng nguyên nhân, gộp quá rộng có thể làm chậm phát hiện một incident thứ hai.

Không coi sự xuất hiện đồng thời của lỗi là chứng cứ chắc chắn chúng có cùng nguyên nhân.

### 5.3. Inhibition và phụ thuộc

Có thể ức chế alert thứ cấp đã được một alert cấp cao hơn bao phủ. Ví dụ khi xác nhận cả region không thể kết nối mạng, nhiều alert từng pod mất kết nối có thể chuyển thành thông tin chẩn đoán thay vì hàng trăm page.

**Điều kiện an toàn:** inhibition phải có **nguồn cha đáng tin cậy**, phạm vi rõ, thời hạn hoặc điều kiện kết thúc, và kiểm thử trường hợp alert cha sai/mất. Nếu chỉ suppress dựa trên giả thuyết chưa xác minh, có thể che một sự cố độc lập nghiêm trọng.

### 5.4. Silence/maintenance window

Silence giúp giảm page trong bảo trì có kế hoạch nhưng nguy hiểm khi áp dụng quá rộng:

- Ghi rõ **owner, lý do, phạm vi nhãn, giờ bắt đầu/hết hạn và cách rollback**.
- Giới hạn đúng alert chịu ảnh hưởng; tránh silence toàn bộ critical của dịch vụ.
- Cần phát hiện **tác động ngoài kế hoạch** trong maintenance nếu người dùng/khách hàng bị ảnh hưởng.
- Kiểm tra sau khi hết silence: alert hoạt động trở lại, không bị kéo dài vô hạn.
- Với incident đang mở, người nhận ca mới phải biết silence và trigger kích hoạt lại.

**Không dùng silence để xử lý mệt mỏi lâu dài** khi chưa sửa nguồn nhiễu. Đó là biện pháp tạm với người chịu trách nhiệm và thời điểm xem lại.

### 5.5. Rate limiting và retry

Giới hạn số lần page cùng một alert có thể giảm cuộc gọi lặp. Nhưng giới hạn phải không chặn:

- Alert **mới và nghiêm trọng hơn**.
- Escalation **no-ACK** tới backup/tuyến cuối.
- Trường hợp severity tăng, dịch vụ mới bị ảnh hưởng hoặc đường paging chính gặp lỗi.
- Những tín hiệu an ninh/dữ liệu cần route chuyên biệt theo policy.

Timer no-ACK phải được giữ từ mốc policy định nghĩa, **không reset với mỗi retry notification**. Nếu người trực không ACK, chống spam không được biến thành “không bao giờ gọi backup”.

## 6. Một cấu hình minh họa để giữ signal và giảm noise

Ví dụ dưới đây là **pseudo-YAML phục vụ học tập**; không phải cú pháp chạy trực tiếp của Alertmanager, PagerDuty hoặc bất kỳ công cụ nào. Các giá trị chỉ minh họa nguyên tắc, cần thiết kế/test cho dịch vụ thực.

~~~yaml
# PSEUDO-CONFIG: KHÔNG triển khai trực tiếp.
service_id: payment-api
environment: production
service_owner: core-payment

notification_classes:
  page:
    if: verified_high_impact_or_urgent_data_risk
    response_window: according_to_severity_policy
  ticket:
    if: actionable_but_can_wait_until_supported_hours
  observe:
    if: diagnostic_signal_only_without_action

alert_quality:
  require_runbook_link_for_paging: true
  include_sli_context_and_environment: true
  require_approved_owner_schedule: true
  allow_emergency_route_for_unknown_critical_owner: true

noise_controls:
  dedup_by: [service_id, environment, impact_scope, alert_class]
  group_related_symptoms: true
  preserve_new_critical_impact: true
  inhibit_only_with_verified_parent_and_scope: true
  silence_requires: [owner, reason, scope, expiry, review]
  retry_does_not_reset_no_ack_timer: true

escalation:
  no_ack_primary: schedule_based
  backup_and_last_resort: approved_policy
  if_responder_overloaded_or_unavailable: assign_backup_with_ack
  if_severity_increases: consider_incident_command_and_repage

rest_protection:
  monitor_page_volume_and_out_of_hours_interruptions: true
  permit_replacement_for_fatigue_or_illness: true
  require_confirmed_handover: true
  apply_local_rest_and_compensation_policy: true

audit:
  record_noise_suppression_decision: true
  record_both_missed_and_actionable_alerts: true
  review_after_sev1_or_suppression_escape: true
~~~

**Mục tiêu:** tách tín hiệu theo mức cần hành động, không “loại bỏ mọi cảnh báo dưới ngưỡng ngẫu nhiên”. Đội phải kiểm tra cả **false pages** (đánh thức không cần thiết) lẫn **missed detections** (không page khi cần).

## 7. Hệ thống nhận phản hồi từ người trực

Người trực thường biết rõ nhất alert nào không mang lại hành động, nhưng một kênh góp ý không có chủ sở hữu sẽ làm tình trạng tiếp diễn.

### 7.1. Ghi nhận từng page

Đối với alert được page, có thể phân loại sau khi ứng phó:

| Nhóm kết quả | Câu hỏi | Hành động cải tiến |
| --- | --- | --- |
| **Actionable / có tác động** | Có biện pháp khẩn cấp giúp giảm/giới hạn ảnh hưởng? | Giữ hoặc tối ưu ngưỡng/độ nhanh |
| **Actionable / ngăn ngừa** | Có xử lý ngay để tránh tác động nghiêm trọng hợp lý? | Giữ tín hiệu dẫn báo, bổ sung runbook |
| **Diagnostic-only** | Chỉ dùng để xem log, không có việc cần làm lúc đó? | Chuyển dashboard/ticket nếu an toàn |
| **Duplicate symptom** | Cùng incident, cùng nguyên nhân và không có thông tin critical mới? | Dedup/group/inhibit có kiểm soát |
| **Flapping** | Sự kiện bật/tắt quanh ngưỡng, không có thay đổi đáng kể? | Duration, hysteresis, sửa metric |
| **Misrouted** | Đến sai đội/người, người nhận không thể xử lý? | Sửa ownership/routing/schedule |
| **Unknown outcome** | Không đủ dữ liệu xác định có nên page? | Điều tra và bổ sung instrumentation; không tự coi là nhiễu |

Một alert **không dẫn tới thay đổi production** chưa chắc vô ích: có thể giúp xác minh sớm dấu hiệu nguy hiểm và quyết định không can thiệp. Phân loại phải dựa **tác động, tính khẩn cấp và chất lượng quyết định**, tránh áp dụng thước đo “có chạy lệnh hay không”.

### 7.2. Quy trình feedback không đổ lỗi

1. Sau ca, chọn các page gây gián đoạn lớn hoặc lặp thường xuyên.
2. Ghi alert ID, số lần, service/severity, thời điểm, nội dung, hành động thực tế và thời lượng gián đoạn.
3. Người sở hữu alert review cùng người trực, product/service owner và SRE khi cần.
4. Chọn một giả thuyết cải tiến có thể kiểm thử: ngưỡng, group, duration, runbook, severity hoặc ownership.
5. Kiểm tra ngược trên các incident lịch sử và trường hợp xấu có thể bỏ lỡ.
6. Áp dụng thay đổi theo quản lý cấu hình; theo dõi signal và alert missed.
7. Duy trì ticket hành động, owner, deadline và tiêu chí kết thúc.

Không cho người trực chịu trách nhiệm cá nhân vì “không quen page nhiều”. Nếu nguyên nhân là alert design hoặc thiếu staffing, biện pháp phải xử lý hệ thống.

## 8. Thiết kế lịch trực để bảo vệ thời gian nghỉ

Giảm noise chỉ giải quyết một phần. Khi một người trực quá nhiều ngày, không có backup hoặc vừa triage suốt đêm vừa trực ban ngày, mức mệt mỏi vẫn có thể cao dù alert có chất lượng.

### 8.1. Các nguyên tắc lịch trực

- **Có primary và backup đủ năng lực:** backup không phải tên trên bảng; người đó có quyền, thiết bị, khả năng liên hệ và có thể nhận trách nhiệm thật.
- **Phân bố công bằng tải và ca khó:** xét đêm, cuối tuần, ngày lễ, số trang sự cố, không chỉ tổng giờ tên trên lịch.
- **Hạn chế trực liên tục không có nghỉ:** giới hạn số ca/đêm liên tiếp theo chính sách tổ chức và quy định lao động áp dụng.
- **Không duy trì một “anh hùng” duy nhất:** sự phụ thuộc vào một chuyên gia khiến pager bị tập trung, rủi ro burnout và mất khả năng dự phòng.
- **Có cơ chế thay ca:** ốm, việc gia đình, mất thiết bị hoặc quá tải không được biến thành lỗi cá nhân; cần người nhận thay có xác nhận.
- **Tránh xếp chồng nhiều dịch vụ critical:** nếu không tránh được, cần backup và điều phối rõ khi nhiều incident xảy ra.
- **Có handover và quyền truy cập trước ca:** không bắt đầu ca độc lập khi pager/runbook/production access chưa được kiểm tra.
- **Theo dõi khoảng hồi phục sau incident:** người vừa thức đêm cần được bố trí công việc phù hợp và nghỉ bù theo chính sách.

### 8.2. Chế độ hỗ trợ thực tế

Không phải mọi dịch vụ đều cần 24×7. Khung giờ hỗ trợ phải dựa trên cam kết khách hàng, mức độ quan trọng, khả năng rủi ro ngoài giờ và nguồn lực. Một dịch vụ nội bộ ít ảnh hưởng có thể dùng **ticket theo giờ làm**, trong khi API thanh toán trọng yếu cần đường ứng phó 24×7.

**Không ghi 24×7 vào SLA chỉ vì hệ thống gửi được notification 24×7.** Nếu không có lịch responder đủ người, quyền và hỗ trợ nghỉ, đó là một cam kết không được vận hành đúng.

### 8.3. Các kiểu lịch và điểm cân nhắc

| Mô hình | Ưu điểm | Rủi ro nghỉ ngơi cần kiểm tra |
| --- | --- | --- |
| **Một tuần primary luân phiên** | Dễ tổ chức và bàn giao | Tuần nhiều page có thể làm gián đoạn nhiều đêm liên tục |
| **Ca ngắn hơn với overlap** | Giảm thời gian chịu tải mỗi người | Tăng số lần bàn giao, cần chuyển bối cảnh tốt |
| **Follow-the-sun** | Có thể giảm page trong giờ ngủ địa phương | Cần nhiều vùng giờ/đội đủ năng lực, các mốc DST/handover phức tạp |
| **Primary + backup** | Có người thay khi primary không đáp ứng | Backup có thể cũng bị gián đoạn; phải ghi tải thực tế |
| **Đội trực chuyên trách** | Năng lực ứng phó tập trung | Nguy cơ tách khỏi kiến thức sản phẩm, phải có SME và phân quyền |
| **Trực chung nhiều dịch vụ** | Sử dụng nguồn lực hiệu quả khi ít alert | Quá tải và phân cấp ưu tiên khó khi sự cố đồng thời |

Không có mô hình mặc định “tối ưu” cho mọi đội. Đo **tần suất bị đánh thức, số incident, năng lực và thời gian phục hồi**, rồi điều chỉnh.

## 9. Bảo vệ giấc ngủ và phục hồi sau incident

### 9.1. Quy tắc vận hành thay vì yêu cầu “cố gắng chịu”

Một chính sách nghỉ ngơi có thể quy định:

1. Người trực được phép báo **không thể tiếp tục ứng phó an toàn** do thiếu ngủ, ốm, lỗi thiết bị hoặc quá tải.
2. Backup hoặc người thay đủ điều kiện **xác nhận tiếp nhận** trước khi người cũ rời vai trò.
3. Sau một đêm incident dài, người quản lý/schedule owner **điều chỉnh ca hoặc công việc tiếp theo** để có thời gian phục hồi theo chính sách và luật áp dụng.
4. Người vừa thiếu ngủ không bị bắt buộc một mình thực hiện thay đổi production rủi ro cao; cần **peer review/paired operation** hoặc chuyển người nếu phù hợp.
5. Đội có cơ chế tránh cuộc họp không thiết yếu ngay sau một ca incident nặng, và có quyền chủ động giảm tải công việc ban ngày.
6. Thông tin sức khỏe cá nhân được giữ riêng; báo cáo vận hành chỉ cần biết **khả năng sẵn sàng và kế hoạch coverage**, không yêu cầu chia sẻ chẩn đoán.

Không đưa một con số “phải ngủ đủ X giờ” như cam kết chung khi không biết chính sách, pháp luật và điều kiện cá nhân. Tổ chức cần định nghĩa **giới hạn thời gian làm việc, thời gian nghỉ, bù trực và quyền quyết định thay người** phù hợp thực tế.

### 9.2. Cách bàn giao sau đêm căng thẳng

Một handover an toàn cần chứa:

| Nhóm | Điều cần biết |
| --- | --- |
| **Tình trạng hệ thống** | Dịch vụ, SLI, tác động còn lại, alert đang hoạt động |
| **Rủi ro tạm thời** | Workaround, failover, silence, headroom thấp, nguy cơ dữ liệu |
| **Công việc còn mở** | Ticket, incident, người giữ trách nhiệm, deadline, mốc xem lại |
| **Vai trò điều phối** | IC, technical lead, SME, communications lead và kế hoạch đổi người |
| **Bước đã thử** | Thay đổi production, kết quả, điều kiện rollback/dừng |
| **Nguồn lực** | Ai cần nghỉ, ai đã xác nhận nhận thay, backup và tuyến cuối |
| **Liên lạc** | Kênh incident/bridge, nhịp cập nhật và cách gọi người hỗ trợ |

Thay người trực **không tự động thay IC hoặc technical lead của incident đang mở**. Những vai trò đó cần bàn giao riêng và xác nhận trong incident. Một người có thể hết ca paging nhưng vẫn được phân công một hạng mục — điều phối cần kiểm tra khả năng nghỉ thực tế, không mặc định trách nhiệm sẽ kéo dài vô hạn.

### 9.3. Không đánh giá sức chịu đựng bằng số page

Số lần page phản ánh **thiết kế alert và điều kiện dịch vụ**, không phải “sự chăm chỉ”. Người trực có thể là người phát hiện alert vô ích và góp phần giảm chúng; đó là công việc cải thiện độ tin cậy đáng ghi nhận.

Cần tránh văn hóa khen việc **chấp nhận thức trắng nhiều đêm** hoặc dùng TTA cá nhân để phán xét mà không xét thiết bị, ca trùng, lỗi routing và quyền truy cập.

## 10. Khi có page storm hoặc nhiều sự cố đồng thời

**Page storm** là tình huống lượng page tăng mạnh trong một thời gian ngắn, thường vì một nguyên nhân hệ thống hoặc event phát tán. Đây là thời điểm cần **giảm nhiễu nhưng tuyệt đối không che mất tác động mới**.

### 10.1. Quy trình ứng phó

1. **Nhận diện mức tác động khách hàng ngay:** có Sev1/Sev2 không? Dữ liệu và bảo mật có nguy cơ gì?
2. **Xác định một nguồn sự thật:** incident ID, bridge và IC khi đạt tiêu chí.
3. **Gom tín hiệu liên quan có bằng chứng:** giữ các metric và link phụ thuộc, tránh tạo hàng trăm nhiệm vụ trùng.
4. **Huy động backup/SME sớm:** primary không cần một mình lọc hết page trước khi được hỗ trợ.
5. **Phân vai:** một người triage/giảm thiểu, một người kiểm tra nguyên nhân phụ thuộc, IC điều phối, communications cập nhật.
6. **Áp dụng giới hạn noise có phạm vi:** dedup/group hoặc silence tạm thời được phê duyệt với owner, expiry, kiểm soát critical mới.
7. **Theo dõi các incident độc lập:** nếu sự kiện ở dịch vụ/region khác có tác động mới, không chặn vì “đang có bão”.
8. **Đặt mốc review:** điều chỉnh triage và trả lại cấu hình alert an toàn sau khi ổn định.
9. **Bàn giao và phục hồi sức khỏe:** theo dõi người trực đã bị gián đoạn nhiều lần, cho phép thay ca và nghỉ.

### 10.2. Ví dụ page storm minh họa

Một cụm database có vấn đề gây:

- 24 page từ các pod ứng dụng vì timeout.
- 16 page từ queue retry và worker lag.
- 8 page từ endpoint 5xx.
- 1 page chính từ SLI thanh toán không đạt.

Không nên đơn giản **tắt 48 alert phụ** mà không kiểm chứng. Có thể tạo một **incident tương quan** với SLI/tác động làm tín hiệu page chính, còn pod/queue/5xx giữ trong dashboard/incident context, và có điều kiện page riêng nếu nguy cơ dữ liệu/độ lớn tác động mới tăng. Đội cần thử trường hợp database ổn nhưng queue tăng vì **một nguyên nhân thứ hai** để bảo đảm inhibition không che mất.

### 10.3. Xử lý tải con người khi bão page

Nếu người trực đang điều tra một Sev1, một alert Sev2 khác đến:

- Không chặn Sev2 chỉ vì primary bận; có thể nhờ backup nhận luồng riêng.
- Nếu primary và backup đều quá tải, IC hoặc tuyến quản lý nguồn lực huy động thêm người theo chính sách.
- Mỗi incident/đầu việc cần owner và mốc cập nhật rõ.
- Bỏ việc không khẩn cấp khỏi lịch làm việc trong thời gian ứng phó để giảm thay đổi ngữ cảnh.
- Sau khi giải quyết, theo dõi thời gian nghỉ phục hồi, không xem page storm là “bình thường phải chịu”.

## 11. Đặt trách nhiệm cải tiến ở đúng cấp

Không người trực nào tự mình sửa được toàn bộ alert, lịch, SLO và cấu trúc nguồn lực. Cần chia trách nhiệm.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Service owner** | Định nghĩa tác động khách hàng, mức severity, hành động page thực sự cần thiết |
| **Alert/runbook owner** | Duy trì rule, annotation, dashboard, ngưỡng và test trước khi thay đổi |
| **Primary on-call** | Góp ý page hữu ích/nhiễu, ACK/triage khi có khả năng, báo cần backup |
| **Backup** | Nhận escalation có xác nhận, hỗ trợ khi tải tăng, không phải danh nghĩa |
| **SRE/Platform** | Cơ chế grouping/dedup, nền tảng paging, số liệu và test đường dự phòng |
| **Incident Commander** | Điều phối nguồn lực khi incident, tránh chia vai mơ hồ và quá tải một người |
| **Schedule owner/manager** | Thiết kế lịch, nghỉ bù, công bằng ca, hỗ trợ người không đủ khả năng tiếp tục |
| **Security/Compliance** | Các tín hiệu an ninh không được suppression sai, dữ liệu và quyền riêng tư |
| **Product/business owner** | Cung cấp bối cảnh tác động, cam kết giờ hỗ trợ và ưu tiên cải tiến |

Khi cần ra quyết định chấp nhận đánh đổi giữa độ nhạy và nhiễu, nên có **đại diện dịch vụ và người hiểu tác động khách hàng**. Một mình người trực không nên chịu rủi ro tùy tiện tắt cảnh báo critical để được ngủ.

## 12. Đo mức tải cảnh báo và chất lượng nghỉ ngơi

Một dashboard on-call có thể theo dõi cả **chất lượng phát hiện** và **gánh nặng con người**, không dùng một chỉ số để che các phần còn lại.

### 12.1. Bộ chỉ số cân bằng

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Pages per on-call shift** | Tổng số page trong một ca, theo severity/đội/ngày đêm | Tách page lặp và page khác incident |
| **Nighttime interruptions** | Số lần ngắt quãng trong khung nghỉ đã định nghĩa | Không suy đoán chính xác giấc ngủ thực tế chỉ từ log |
| **Pages per actionable incident** | Số page tạo ra quanh một incident hữu ích | Thấp hơn chưa chắc tốt nếu che diễn biến mới |
| **Non-actionable page share** | Tỷ lệ page sau review không cần hành động ngay | Có thể phân loại sai nếu dữ liệu thiếu |
| **Duplicate/retry page rate** | Page lặp mà không mang tác động/đầu việc mới | Theo dõi lỗi idempotency, dedup |
| **Misroute rate** | Page gửi sai người/đội hoặc không có quyền xử lý | Sửa catalog, policy và lịch |
| **Time to acknowledge (TTA)** | Thời gian từ mốc page theo policy đến ACK hợp lệ | ACK nhanh không chứng minh được đang xử lý |
| **Time to engage** | Từ page đến khi responder bắt đầu triage/cập nhật có bằng chứng | Giúp phát hiện ACK nhưng không thể hành động |
| **Missed critical detection** | Incident nghiêm trọng bị phát hiện muộn/không page vì cấu hình | Guardrail bắt buộc khi giảm nhiễu |
| **Coverage and backup health** | Primary/backup có người đủ năng lực, kênh và quyền | Cần cả ca đặc biệt, ngày nghỉ, thay người |
| **Rest/recovery coverage** | Sau incident dài có bố trí người thay/ca nghỉ đúng policy | Theo dõi quy trình, không thu thập dữ liệu sức khỏe không cần thiết |
| **Alert improvement closure** | Số lỗi noise có owner và test lại đã đạt | Đếm ticket đóng không đủ chứng minh cải thiện |

### 12.2. Công thức tham khảo

~~~text
Tỷ lệ page không thể hành động (%) =
    Số page được review là không cần hành động khẩn cấp
    --------------------------------------------------- × 100
           Tổng số page trong tập được đánh giá

Pages per shift =
    Tổng số lần page thực tế trong khoảng ca
    ----------------------------------------
               Số ca thuộc phạm vi đo

Missed-critical cases =
    Số incident nghiêm trọng không được alert/định tuyến kịp
    (theo định nghĩa và phạm vi review đã công bố)
~~~

Không có **ngưỡng số page/tuần chuẩn cho mọi tổ chức**. Một đội ít người, một dịch vụ rất critical và nhiều page hữu ích khác hoàn toàn hệ thống test nội bộ. Xem xu hướng, thời gian nghỉ bị gián đoạn, mức cam kết và outcome thay vì áp một con số tiện lợi.

### 12.3. Ví dụ baseline và mục tiêu minh họa

Giả sử trong một kỳ review, đội ghi:

| Chỉ số | Trước cải tiến | Sau thử nghiệm giả định | Cần xác minh |
| --- | --- | --- | --- |
| Page/ca đêm | 20 | 7 | Có giảm trùng thật hay vô tình bỏ tín hiệu? |
| Page lặp trong một incident | 12 | 3 | Alert tác động mới vẫn được page? |
| Page không hành động được | 8/20 | 1/7 | Quy tắc phân loại nhất quán? |
| Sev1 bị bỏ sót | 0 trong mẫu lịch sử | 0 trong mẫu thử | Mẫu có đủ trường hợp xấu không? |
| Nhân sự phải trực sau đêm Sev1 dài | Chưa có quy trình thay | Có backup nhận ca theo policy | Người nhận đủ quyền và xác nhận? |

Đây là **dữ liệu giả định để luyện đánh giá**, không phải kết quả nghiên cứu hay mục tiêu bắt buộc. Tỷ lệ page giảm nhưng Sev1 bị bỏ sót dù chỉ một lần là dấu hiệu phải kiểm tra ngay tính an toàn của thay đổi.

## 13. Quy trình cải tiến alert từng bước có kiểm chứng

### 13.1. Chọn vấn đề theo tác động

1. Lấy mẫu page từ một khoảng thời gian đủ đại diện, gồm giờ làm/ban đêm, ca thường/ngày lễ, incident nhỏ/lớn.
2. Gắn các page vào **incident, user impact, owner và hành động đã thực hiện**.
3. Sắp theo mức gây gián đoạn và khả năng cải thiện, ví dụ rule trùng lặp liên tục.
4. Chọn **một nhóm rule cụ thể** để thay đổi; ghi giả thuyết về nguyên nhân nhiễu.
5. Định nghĩa **guardrail**: Sev1 đã xảy ra trong quá khứ có được phát hiện không? Nguy cơ dữ liệu/bảo mật có bị chặn không?
6. Backtest/mô phỏng và review với service owner trước khi triển khai.
7. Thực hiện change có giám sát, rollback, quan sát trong một kỳ đủ đại diện.
8. Đo lại cả **page load và missed detections**, sửa tiếp khi cần.
9. Cập nhật runbook, phân vai, ticket và chia sẻ kết quả với người trực.

### 13.2. Ma trận tác động của thay đổi

| Thay đổi đề xuất | Lợi ích | Guardrail nên kiểm tra |
| --- | --- | --- |
| CPU 70% chuyển từ page sang ticket | Giảm đánh thức khi không có tác động | CPU quá tải gây mất dịch vụ có tín hiệu SLI/leading indicator khác không? |
| Thêm điều kiện kéo dài 5 phút | Giảm spike ngắn | Có incident dữ liệu/availability cần phản ứng dưới 5 phút không? |
| Group alert pod thành service | Giảm hàng chục thông báo lặp | Pod quan trọng đơn lẻ bị lỗi có thể làm mất dữ liệu không? |
| Silence theo maintenance | Tránh page do thay đổi có kế hoạch | Tác động vượt phạm vi maintenance vẫn page? |
| Dedup cùng fingerprint | Giảm retry | Tăng severity và region mới không bị che? |
| Chuyển capacity planning sang ticket | Tránh đánh thức vì việc không cấp bách | Có trigger khẩn cấp khi thời gian cạn tài nguyên ngắn bất thường? |
| Rút ca trực/đổi rotation | Thêm thời gian hồi phục | Có tăng khoảng trống coverage, ca trùng và handover lỗi không? |
| Thêm backup cho dịch vụ critical | Giảm quá tải một responder | Backup có đủ năng lực, quyền và thiết bị không? |

### 13.3. Thử ngược với incident lịch sử

Một phương án hữu ích là lấy **incident đã xảy ra** và phát lại chuỗi metric/alert trong môi trường mô phỏng:

- Với rule mới, thời điểm phát page đầu sẽ sớm/muộn bao nhiêu?
- Có làm chậm phát hiện Sev1, mất dữ liệu hoặc vi phạm SLO không?
- Alert thứ cấp cần thiết cho chẩn đoán còn trong dashboard/incident context không?
- No-ACK escalation và nhánh backup vẫn hoạt động?
- Khi tín hiệu chính hỏng (monitoring/identity/provider outage), có đường độc lập phát hiện và gọi người đúng không?

Không kết luận “an toàn tuyệt đối” chỉ vì backtest không có lỗi; cần kiểm tra thêm các failure mode chưa từng xuất hiện trong mẫu.

## 14. Case study: ba đêm liên tiếp bị đánh thức bởi alert nhiễu

**Bối cảnh giả định:** Core Payment chịu trách nhiệm Payment API production. Trong ba đêm, primary nhận nhiều page liên quan tăng CPU, pod restart và retry queue; hầu hết tự hết trong vài phút. Một Sev2 thật xuất hiện sáng hôm sau khiến người trực phản ứng chậm vì chưa được nghỉ đủ. Mục tiêu là cải tiến hệ thống, không xác định ai “có lỗi”.

### 14.1. Timeline minh họa

| Thời gian ICT | Sự kiện | Vấn đề vận hành |
| --- | --- | --- |
| **Đêm 1 – 01:20** | Alert CPU chạm ngưỡng, không tác động giao dịch, tự resolve | Page không mang quyết định khẩn cấp |
| **Đêm 1 – 02:05** | Ba pod phát 12 page trùng cùng một rollout | Thiếu dedup/group/maintenance rule phù hợp |
| **Đêm 2 – 03:00** | Queue retry dao động, pager gọi lặp lại | Ngưỡng flapping, chưa có hysteresis |
| **Đêm 3 – 01:40** | 18 page trong một incident dependency thoáng qua | Nhiều triệu chứng của một sự kiện, triage tăng tải |
| **Sáng 3 – 09:10** | Giao dịch ở một region suy giảm thực, primary vẫn làm nhiệm vụ ban ngày | Không có cơ chế nghỉ/nhận thay sau nhiều đêm gián đoạn |
| **Sáng 3 – 09:15** | Backup nhận một phần điều tra, IC điều phối khi đủ tiêu chí | Nhu cầu chia việc và năng lực ứng phó rõ |
| **Sau incident** | Đội phân tích alert, ca trực và handover | Cải tiến đa tầng thay vì chỉ tăng yêu cầu phản hồi cá nhân |

### 14.2. Phân tích nguyên nhân hệ thống

Có ít nhất bốn vấn đề riêng:

1. **Phân loại sai kênh:** CPU spike nên là dữ liệu/ticket nếu không có tác động cấp bách và không có hành động.
2. **Thiếu xử lý nhiễu:** pod restart và queue flapping tạo page lặp.
3. **Thiếu tương quan:** lỗi dependency làm nhiều thành phần cùng phát alert, chưa có incident grouping.
4. **Thiếu phục hồi năng lực con người:** sau nhiều đêm gián đoạn, không có phương án ca sau hoặc người chia tải.

Chỉ giảm ngưỡng/silence không giải quyết lịch nghỉ. Chỉ tăng staffing không giải quyết alert rule. Hai hướng phải **cải tiến đồng thời**.

### 14.3. Phương án thay đổi

| Đầu việc | Người/nhóm sở hữu | Kết quả mong đợi |
| --- | --- | --- |
| Xem lại page CPU không actionable | Core Payment + SRE | Chuyển đúng kênh, vẫn nhận biết tác động thực |
| Điều chỉnh duration/hysteresis queue | Alert owner | Không flapping trong mô phỏng, không bỏ lỡ backlog nguy hiểm |
| Gộp triệu chứng pod cùng rollout | Platform/Observability | Giảm page trùng, giữ tín hiệu biến cố mới |
| Viết runbook về retry queue/rollback | Service owner | Responder biết hành động, owner và khi nào gọi SME |
| Xem lại rotation/backup và nghỉ bù | Schedule owner/manager | Có thay người và phục hồi sau đêm incident dài |
| Chạy test Sev1 + no-ACK + fallback | SRE/Incident Response | Không mất đường gọi quan trọng khi giảm nhiễu |
| Rà soát việc còn mở và truyền thông | IC và đội liên quan | Không bỏ sót đối soát/giao dịch sau giảm thiểu |

### 14.4. Không kết luận quá mức

Giả sử sau thay đổi, số page/đêm giảm. Điều đó **không tự chứng minh** người trực được ngủ tốt hơn, incident sẽ hết nhanh hơn hoặc không có sự cố bị bỏ sót. Cần đo theo thời gian, xem các ca khác nhau, kiểm tra tình huống Sev1 và hỏi phản hồi về chất lượng lịch/on-call theo cách tôn trọng quyền riêng tư.

## 15. Diễn tập giảm nhiễu nhưng vẫn bảo vệ Sev1

### 15.1. Bộ kiểm thử đề nghị

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **AF01** | CPU spike 30 giây không đổi SLI | Không page theo policy mới; vẫn có metric |
| **AF02** | CPU cao kéo dài và user journey lỗi lớn | Page đúng thời hạn, đúng team |
| **AF03** | Một dependency lỗi tạo nhiều pod/5xx/retry alert | Group hợp lý, giữ bối cảnh và ID |
| **AF04** | Alert cha tự resolve nhưng alert con còn critical độc lập | Không mất tín hiệu cần xử lý |
| **AF05** | Silence maintenance hết hạn | Alert hoạt động trở lại; có owner kiểm tra |
| **AF06** | Một region mới bị ảnh hưởng trong nhóm incident đã ACK | Tái đánh giá severity/page theo policy |
| **AF07** | Severity tăng Sev2→Sev1 | IC và responder được kích hoạt ngay khi đủ điều kiện |
| **AF08** | Primary không ACK do ngủ/mất thiết bị | Backup/tuyến cuối nhận và xác nhận trách nhiệm |
| **AF09** | Provider paging lỗi khi đang suppress noise | Kênh fallback độc lập vẫn hoạt động |
| **AF10** | Queue backlog tăng gây nguy cơ dữ liệu nhưng SLI latency chưa đổi | Alert/risk escalation phù hợp không bị chặn bởi rule SLI |
| **AF11** | Người trực vừa xử lý Sev1 xuyên đêm | Bàn giao có xác nhận và bố trí phục hồi đúng policy |
| **AF12** | Hai incident độc lập cùng lúc | Không gộp nhầm; primary/backup chia owner |
| **AF13** | Một page bị phân loại “nhiễu” nhưng có hành động phòng ngừa hữu ích | Review giữ lại hoặc thiết kế điều kiện chính xác hơn |
| **AF14** | Đổi lịch trực khiến page đến sai người | Phát hiện misroute, sửa schedule và test lại |
| **AF15** | Rule mới không page một incident lịch sử nghiêm trọng | Test FAIL; rollback/sửa rule trước triển khai |

### 15.2. Bằng chứng cần lưu

- Alert ID/fingerprint, service/environment, rule version và mốc có timezone.
- Kịch bản, dữ liệu SLI và tác động giả lập, ngưỡng/cửa sổ.
- Kết quả page/ticket/observability; người nào được định tuyến; ACK nếu có.
- Điều gì bị suppress/group, vì sao và còn thấy ở đâu.
- So sánh rule trước/sau trên các incident nghiêm trọng đã biết.
- Mức page load giảm, khả năng phát hiện critical và độ trễ ứng phó.
- Người chịu trách nhiệm đánh giá, trạng thái PASS/FAIL, lộ trình rollback và ticket sửa.

Không dùng bài test như lý do đánh thức người không được thông báo hoặc gây gián đoạn production. Nếu đang có incident thật, ưu tiên ứng phó và dừng thử theo quy trình an toàn.

## 16. Bài thực hành: lựa chọn cách giảm tải mà không làm mù giám sát

### 16.1. Dữ liệu tình huống

Một đội trực Checkout API có ca 19:00–07:00. Trong một đêm giả định:

| Alert | Số page | Tình hình | Hành động thực tế |
| --- | ---: | --- | --- |
| CPU trên 75% trong 30 giây | 12 | Không có suy giảm SLI | Xem dashboard rồi không thay đổi |
| Pod restart trong rollout đã duyệt | 8 | Không ảnh hưởng trải nghiệm | Xác minh rollout hoàn tất |
| Thanh toán thất bại 65% trong 8 phút | 1 | Ảnh hưởng khách hàng nghiêm trọng | Tuyên bố incident, rollback/giảm thiểu |
| Queue retry dao động quanh ngưỡng | 6 | Không có giao dịch mất, tự giảm | Xem đồ thị và ghi chú |
| Cảnh báo số lượng giao dịch trùng tăng đột biến | 1 | Có nguy cơ dữ liệu | Gọi đội nghiệp vụ/dữ liệu kiểm chứng ngay |

**Yêu cầu:**

1. Alert nào nên tiếp tục page, alert nào có thể thành ticket/diagnostic hoặc cần điều chỉnh ngưỡng?
2. Hãy đề xuất **tối thiểu ba biện pháp** chống trùng/flapping và một biện pháp bảo vệ alert mới critical.
3. Vì sao không được tắt toàn bộ alert queue chỉ vì sáu page lần này đều tự hết?
4. Đội nên làm gì nếu primary đã thức nhiều lần, cần quay lại làm rollout lúc 08:00?
5. Với một thay đổi suppression, hãy ghi test case chứng minh **alert dữ liệu/giao dịch nghiêm trọng** vẫn được phát.
6. Một incident Sev1 mới đến khi primary bận xử lý: ai được gọi và ai điều phối?
7. Viết một mẫu phản hồi không đổ lỗi cho 12 page CPU không hữu ích.

### 16.2. Gợi ý đáp án

**Câu 1:** Giữ page đối với suy giảm thanh toán nghiêm trọng và nguy cơ giao dịch trùng đáng tin cậy; mức độ/đường gọi cụ thể theo severity/security/data policy. CPU spike 30 giây và pod restart có thể thành metric/ticket nếu review xác nhận không cấp bách; queue cần rule thể hiện xu hướng backlog, thời gian cạn năng lực hoặc nguy cơ dữ liệu chứ không phải tắt hoàn toàn.

**Câu 2:** Kết hợp dedup theo fingerprint ổn định, grouping theo incident/service, duration hoặc hysteresis có backtest, inhibition có giới hạn và silence maintenance có owner/expiry. Guardrail: khi severity tăng hoặc region/dữ liệu mới bị ảnh hưởng, vẫn tạo page theo policy.

**Câu 3:** Vì lần này không tác động không có nghĩa mọi backlog tương lai đều vô hại. Cần đánh giá nguy cơ trễ nghiệp vụ, mất dữ liệu và thời gian khôi phục, rồi xây rule phản ánh chúng.

**Câu 4:** Kích hoạt cơ chế backup/bàn giao, điều chỉnh lịch công việc và bố trí thời gian nghỉ phục hồi theo chính sách. Không mặc định kỹ sư thiếu ngủ phải tự hoàn thành rollout rủi ro cao.

**Câu 5:** Mô phỏng queue tăng kéo dài, giao dịch trùng, SLI thanh toán suy giảm hoặc mất dữ liệu; xác nhận alert mới vượt guardrail được page đúng người trong thời hạn phù hợp.

**Câu 6:** Huy động backup/SME, phân người chịu trách nhiệm từng incident; khi đạt tiêu chí, IC điều phối. Không suppress alert thứ hai chỉ vì primary bận.

**Câu 7:** “Rule CPU đã page 12 lần trong đêm nhưng không có bằng chứng tác động hoặc bước giảm thiểu; đề nghị alert owner đánh giá chuyển kênh, duration và test ngược trên incident có CPU cao gây lỗi thật. Cần kiểm tra tác động đến coverage và xác nhận không làm mù Sev1 trước khi áp dụng.”

### 16.3. Tiêu chí đánh giá

Bài làm đạt khi:

- Chọn **đúng mức phản ứng** dựa vào tác động/khẩn cấp/khả năng hành động, không chỉ đếm số page.
- Không suppress rủi ro **dữ liệu, bảo mật, Sev1** chỉ để giảm số lượng.
- Có guardrail và bằng chứng kiểm thử thay vì hứa “sẽ không mất alert”.
- Có giải pháp **lịch nghỉ, backup, bàn giao và hồi phục** cho con người.
- Phân biệt sự kiện giám sát, ACK, đang xử lý và xác minh khôi phục.
- Đề xuất cải tiến có owner, tiêu chí đạt và không quy lỗi cá nhân.

## 17. Checklist cho đội vận hành

### Chất lượng cảnh báo

- [ ] Mỗi page liên kết tới tác động, nguy cơ cấp bách hoặc hành động thực tế.
- [ ] Phân biệt page, thông báo trong giờ, ticket và dữ liệu chẩn đoán.
- [ ] Alert có service owner, severity, dashboard, runbook và điều kiện giảm thiểu rõ.
- [ ] Rule SLI/SLO hoặc dẫn báo có ngưỡng/cửa sổ đã backtest, không đặt tùy tiện.
- [ ] Dedup/group/inhibition không che severity tăng hay incident độc lập.
- [ ] Silence có owner, phạm vi, expiry và kiểm tra sau khi hết hạn.
- [ ] No-ACK escalation không bị chặn bởi retry/rate limit.
- [ ] Kênh fallback khẩn cấp và alert chính hệ thống paging đã được kiểm thử.

### Tải trực và nghỉ ngơi

- [ ] Rotation có primary/backup đủ khả năng, không có khoảng hở coverage.
- [ ] Theo dõi page ngoài giờ và incident tải cao theo ca, không chỉ theo người.
- [ ] Có cơ chế gọi hỗ trợ khi người trực không thể tiếp tục xử lý an toàn.
- [ ] Có bàn giao xác nhận cho responder, IC và việc mở khi qua ca.
- [ ] Có quy định nghỉ phục hồi/điều chỉnh nhiệm vụ sau incident đêm theo chính sách áp dụng.
- [ ] Tôn trọng thông tin cá nhân và sức khỏe; không đòi công khai dữ liệu riêng tư.
- [ ] Không xem việc thức nhiều đêm hoặc ACK cực nhanh là minh chứng năng lực duy nhất.

### Vòng cải tiến

- [ ] Review định kỳ các page không hữu ích, flapping, misroute và page storm.
- [ ] Cải tiến alert gắn với chủ sở hữu rule/service, có ticket, deadline và test lại.
- [ ] Đo cả giảm noise và **missed critical detection**, kiểm tra các tình huống xấu.
- [ ] Có bài diễn tập Sev1, backup/no-ACK, kênh dự phòng và nhiều incident đồng thời.
- [ ] Rà soát thời gian nghỉ, staffing và cách phân phối tải cùng với kỹ thuật cảnh báo.
- [ ] Mọi postmortem tập trung vào điều kiện hệ thống, runbook và thiết kế ứng phó, không đổ lỗi.

## Tổng kết

Giảm mệt mỏi do cảnh báo không có nghĩa làm pager im lặng bằng mọi giá. Một hệ thống alert đáng tin cậy **đánh thức đúng người chỉ khi có việc cần làm ngay**, bảo toàn tín hiệu nghiêm trọng, cung cấp runbook/ownership đủ rõ và giảm trùng, flapping cùng nhiễu chẩn đoán bằng các biện pháp đã kiểm thử.

Bảo vệ thời gian nghỉ cũng quan trọng như điều chỉnh rule: **lịch trực có backup thực sự, tải hợp lý, bàn giao được xác nhận, khả năng thay người và nghỉ phục hồi sau đêm sự cố** giúp đội giữ năng lực phản ứng dài hạn. Khi kết hợp chất lượng phát hiện, Incident Command, đo lường cân bằng, diễn tập và postmortem không đổ lỗi, tổ chức vừa giảm rủi ro bỏ lỡ sự cố vừa duy trì con người có đủ sức đưa ra quyết định an toàn.
