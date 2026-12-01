# Thiết kế trạng thái sự cố và điều kiện chuyển trạng thái

Hãy hình dung một sự cố thanh toán: tỷ lệ giao dịch thất bại tăng cao, đội trực rollback bản triển khai và biểu đồ lỗi nhanh chóng xanh trở lại. Nếu hệ thống quản lý incident tự động chuyển ngay sang **Đã giải quyết**, người điều phối có thể ngừng theo dõi dù vẫn còn hàng nghìn giao dịch trong hàng đợi chưa được xử lý. Ngược lại, nếu ticket cứ ở trạng thái **Đang điều tra** trong suốt quá trình ứng phó, nhóm liên quan không biết khi nào đã giảm thiểu, khi nào cần theo dõi ổn định và khi nào có thể đóng.

Trong chủ đề **Vòng đời sự cố** của module **DEVOPS_INCIDENT_MANAGEMENT**, thiết kế trạng thái không chỉ là đặt tên các cột trên bảng công việc. Đó là cách chuyển các quyết định vận hành — phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận phục hồi và đóng sự cố — thành **những chuyển trạng thái có điều kiện rõ ràng, bằng chứng kiểm chứng được và người chịu trách nhiệm**. Truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó cũng cần bám vào các quyết định đó.

**Mục tiêu học tập**

Sau bài này, bạn có thể thiết kế một state machine tối thiểu cho incident; định nghĩa điều kiện vào/ra cho từng trạng thái; phân quyền chuyển trạng thái; kiểm soát trường hợp tái phát, nhầm cảnh báo, xử lý trùng lặp; và ghi lịch sử có thể kiểm toán. Bạn cũng có thể đánh giá một quy trình sẵn có dựa trên các câu hỏi: **trạng thái đang mô tả điều gì, ai được thay đổi, dựa vào bằng chứng nào và hệ quả của thay đổi là gì?**

## 1. “Trạng thái incident” cần đại diện cho điều gì?

Trạng thái incident mô tả **vị trí hiện tại của hoạt động điều phối ứng phó**, không phải chỉ số sức khỏe duy nhất của một thành phần kỹ thuật. Ví dụ:

| Khía cạnh | Câu hỏi trả lời | Ví dụ giá trị |
|---|---|---|
| **Incident workflow state** | Đội ứng phó đang ở bước quyết định nào? | `RESPONDING`, `MONITORING`, `RESOLVED`. |
| **Severity** | Sự cố nghiêm trọng đến đâu, cần huy động ở mức nào? | SEV1, SEV2, SEV3. |
| **User impact** | Người dùng hiện bị ảnh hưởng ở mức nào? | 20% checkout lỗi; ảnh hưởng đã giảm còn 0,4%. |
| **Technical hypothesis** | Điều gì có thể gây ra lỗi? | Đường định tuyến vừa triển khai có dấu hiệu timeout. |
| **Customer communication** | Người dùng đã nhận cập nhật gì? | Investigating, Identified, Monitoring, Resolved trên status page. |
| **Follow-up** | Việc sửa chữa dài hạn đang đến đâu? | Postmortem đang soạn; runbook đang cập nhật. |

Không nên gộp các khía cạnh vào một trường như `SEV1_MITIGATED_WAITING_CUSTOMER_UPDATE`. Làm vậy khiến số lượng trạng thái tăng nhanh, khó tự động hóa và làm mờ ý nghĩa. Một incident **SEV1 vẫn có thể ở trạng thái MONITORING**; một incident **RESOLVED vẫn có hành động postmortem chưa hoàn thành**. Các chiều thông tin nên được lưu độc lập và liên kết trong cùng hồ sơ.

**Nguyên tắc mô hình hóa:** trạng thái thể hiện **cam kết/điểm kiểm soát** của quy trình; còn công việc “đang xem log”, “đang rollback”, “đợi người phụ trách” thường là **hoạt động hoặc hành động**, không nhất thiết là trạng thái mới.

### Những thuộc tính làm nên một trạng thái hữu ích

Một trạng thái nên có đủ bốn thành phần:

1. **Ý nghĩa vận hành**: đọc tên là biết đội đang phải làm gì và điều gì chưa được khẳng định.
2. **Điều kiện vào**: điều gì đã được xác nhận hoặc quyết định để chuyển tới trạng thái đó.
3. **Điều kiện ra**: bằng chứng nào cho phép chuyển sang bước tiếp theo hoặc quay lại ứng phó.
4. **Trách nhiệm và hệ quả**: ai được phép chuyển, cần ghi nhận gì, ai phải được thông báo.

Nếu hai trạng thái có cùng điều kiện vào/ra và cùng trách nhiệm, cần cân nhắc gộp. Nếu một trạng thái không xác định được lúc nào kết thúc, cần sửa lại tiêu chí thay vì thêm vô số nhãn “in progress”.

## 2. Chọn bộ trạng thái tối thiểu

Một mô hình tham khảo cho dịch vụ đang vận hành production:

| Trạng thái | Ý nghĩa | Điều **chưa** được phép kết luận |
|---|---|---|
| **DECLARED** – đã công bố incident | Tác động hoặc nguy cơ đủ để kích hoạt quy trình; incident có ID, mức độ tạm thời và người tiếp nhận. | Chưa cần biết nguyên nhân gốc; chưa thể nói đã phục hồi. |
| **RESPONDING** – đang ứng phó | Incident Command đang điều phối điều tra và hành động giảm thiểu; có kế hoạch, người thực hiện và nhịp cập nhật. | Thực hiện rollback hay deploy xong chưa có nghĩa đã giảm thiểu thành công. |
| **MONITORING** – đang xác minh phục hồi | Tác động đã giảm đến mức cho phép theo dõi; đội đang kiểm chứng ổn định, luồng nghiệp vụ và hậu quả tồn đọng. | Alert tắt chưa đồng nghĩa đã phục hồi hoàn toàn. |
| **RESOLVED** – đã xác nhận phục hồi | Đã thỏa các tiêu chí phục hồi, có bằng chứng và quyết định xác nhận. | Chưa chắc postmortem đã xong hoặc mọi biện pháp dài hạn đã triển khai. |
| **CLOSED** – đã đóng điều phối | Đã hoàn tất việc ghi nhận, truyền thông và bàn giao những việc tồn dư; chế độ điều phối khẩn cấp kết thúc. | Không đồng nghĩa hệ thống đã khắc phục nguyên nhân gốc vĩnh viễn. |
| **CANCELLED** – hủy khai báo không hợp lệ | Bản ghi được xác nhận là false positive, tạo nhầm hoặc trùng và đã được ghi lý do/liên kết. | Không phải cách “đóng nhanh” một sự cố **đã có tác động thật**. |

**Phát hiện/triage trước khi declare** có thể là luồng alert hoặc sự kiện vận hành, chưa phải incident chính thức. Một số tổ chức muốn có `SUSPECTED` hoặc `TRIAGING` trong cùng công cụ; cách đó hợp lý nếu hoạt động tiếp nhận cần được kiểm toán. Nhưng cần xác định rõ đây là **trạng thái trước khi incident được công bố**, không được tính như `DECLARED` trong KPI công bố sự cố.

**DECLARED có thể rất ngắn.** Người trực xác nhận vai trò và chuyển ngay sang `RESPONDING`. Không nên đặt thủ tục nhập liệu dài làm chậm công bố; các trường chưa biết được ghi “unknown” rồi cập nhật sau.

### Các hoạt động có thể đồng thời

Trong `RESPONDING`, một người điều tra log, người khác rollback, Communications Lead cập nhật khách hàng và Scribe ghi timeline. Nếu biến từng hoạt động thành trạng thái, đội sẽ phải lựa chọn một nhãn trong khi nhiều việc đang diễn ra. Mô hình hiệu quả giữ **một state cho điểm kiểm soát** và dùng **action log/task** cho các công việc song song.

Trong `MONITORING`, điều tra nguyên nhân vẫn có thể tiếp tục; trạng thái này chỉ cho biết **đang xác minh điều kiện phục hồi**, không phải đội kỹ thuật đã dừng làm việc.

## 3. Sơ đồ chuyển trạng thái

```mermaid
flowchart TD
    S["Alert / báo cáo / quan sát"] --> T{"Đủ tiêu chí công bố?"}
    T -->|"Chưa"| N["Ghi event, triage và theo dõi"]
    N --> S
    T -->|"Có"| D["DECLARED"]
    D -->|"Chỉ định điều phối, mở ứng phó"| R["RESPONDING"]
    D -->|"Chứng minh khai báo không hợp lệ"| X["CANCELLED"]
    R -->|"Giảm ảnh hưởng có bằng chứng"| M["MONITORING"]
    M -->|"Tái phát hoặc mất điều kiện theo dõi"| R
    M -->|"Đạt tiêu chí xác minh phục hồi"| V["RESOLVED"]
    V -->|"Tái phát trước khi đóng"| R
    V -->|"Đã truyền thông và bàn giao"| C["CLOSED"]
    C -->|"Tác động mới sau khi đóng"| L["Incident mới có liên kết"]
```

Sơ đồ mô tả **luồng mặc định**. Nếu một incident được công bố khi ảnh hưởng đã tự hết, tổ chức có thể cho phép chuyển tắt `DECLARED → MONITORING` với lý do và bằng chứng. Không nên cứng nhắc yêu cầu bấm qua các trạng thái không phản ánh thực tế. Ngược lại, **đường tắt đến RESOLVED/CLOSED** cần kiểm soát chặt vì dễ bỏ qua xác minh tác động tồn dư.

Các chuyển trạng thái phải được nhìn như **sự kiện có thời điểm và điều kiện**; bản thân việc sửa cột của ticket không phải bằng chứng rằng điều kiện đã thỏa.

## 4. Xây dựng bảng điều kiện chuyển trạng thái (transition policy)

Trong thiết kế, mỗi transition có thể mô tả bằng một bộ quy tắc:

`(from_state, to_state, trigger, guards, actor, evidence, side_effects)`

- **Trigger**: sự kiện hoặc yêu cầu mở chuyển trạng thái, chẳng hạn “IC yêu cầu bắt đầu theo dõi”.
- **Guards (điều kiện chặn)**: mệnh đề phải đúng **trước khi** chuyển; thiếu bằng chứng thì không được chuyển.
- **Actor/authority**: người hoặc hệ thống được quyền ra quyết định.
- **Evidence**: số liệu, tài liệu hoặc xác nhận chứng minh guard.
- **Side effects**: hành động đi kèm như ghi timeline, thông báo cho nhóm, mở checklist và cập nhật nhịp trực.

### Bảng chuyển trạng thái tham khảo

| Chuyển | Trigger | Điều kiện cần có | Người quyết định / đầu ra |
|---|---|---|---|
| **Event → DECLARED** | Tác động/đe dọa vượt ngưỡng, cần ứng phó có điều phối. | Có mô tả tác động đã biết, severity tạm thời, người nhận trách nhiệm; không cần nguyên nhân gốc. | On-call có thẩm quyền hoặc cơ chế khai báo tự động; tạo ID, kênh, timestamp. |
| **DECLARED → RESPONDING** | Bắt đầu điều phối thực tế. | Có IC (hoặc người tạm nhận vai trò), Technical Lead/SME phù hợp, ưu tiên và nhịp cập nhật. | IC xác nhận người phụ trách và kế hoạch hành động đầu tiên. |
| **DECLARED → CANCELLED** | Xác minh khai báo không phải incident hợp lệ hoặc trùng bản ghi. | Có lý do, bằng chứng; nếu trùng phải liên kết bản ghi gốc; không có tác động thật bị che giấu. | IC/người được phân quyền hủy; lưu lịch sử, thông báo người đã nhận tín hiệu. |
| **RESPONDING → MONITORING** | Biện pháp giảm thiểu đã có hiệu quả. | Chỉ số tác động cải thiện đáng kể; nguy cơ tức thời được kiểm soát; có kế hoạch quan sát và tiêu chí phục hồi. | IC trên cơ sở xác minh của Technical Lead; ghi mốc và dashboard. |
| **MONITORING → RESPONDING** | Lỗi tái phát, tác động lan rộng hoặc xuất hiện nguy cơ không kiểm soát. | Bằng chứng vi phạm tiêu chí monitoring hoặc điều kiện nghiệp vụ quan trọng. | IC kích hoạt lại ứng phó; cập nhật severity và thông báo nếu cần. |
| **MONITORING → RESOLVED** | Hoàn tất xác minh phục hồi. | SLI/luồng nghiệp vụ đạt ngưỡng, ổn định đủ thời gian, backlog/hậu quả đã xử lý hoặc có phương án riêng phù hợp; bên liên quan xác nhận. | IC quyết định; lưu bằng chứng, thời điểm phục hồi và phạm vi. |
| **RESOLVED → RESPONDING** | Tái phát trước khi đóng. | Tác động mới cùng đợt, vẫn thuộc phạm vi sự cố đang quản lý. | IC ghi sự kiện tái phát, khởi động lại điều phối. |
| **RESOLVED → CLOSED** | Hoàn tất thủ tục đóng. | Đã truyền thông phục hồi, cập nhật timeline, phân công postmortem/follow-up, không còn điều phối khẩn cấp cần duy trì. | IC hoặc người được ủy quyền đóng; lưu owner và thời hạn công việc còn mở. |
| **CLOSED → incident liên kết mới** | Có ảnh hưởng trở lại sau khi đã đóng. | Được xác nhận là sự kiện ảnh hưởng mới theo quy tắc nội bộ. | Tạo ID mới, liên kết với incident trước, mở quy trình công bố mới. |

**Ngưỡng và thời gian trong guard là chính sách của dịch vụ, không phải hằng số cho mọi hệ thống.** Ví dụ, checkout có thể yêu cầu 15 phút ổn định và đối soát giao dịch; hệ thống xử lý batch chạy hàng giờ cần quan sát qua một chu kỳ xử lý đại diện. Nên đặt điều kiện vào runbook gắn với SLO và mức độ rủi ro.

### Không phải chuyển trạng thái nào cũng cần chờ công cụ

Trong SEV1, IC có thể quyết định qua cầu họp: “Chuyển sang MONITORING từ 10:05, xin mọi người kiểm tra backlog”. Nếu công cụ ghi incident đang lỗi, người ghi timeline có thể lưu quyết định vào kênh chính và đồng bộ sau. Cần tách **thời điểm quyết định có hiệu lực** và **thời điểm dữ liệu được đồng bộ** để tránh sai lệch báo cáo.

## 5. Định nghĩa guard để không chuyển nhầm

Guard tốt phải **quan sát được, có thể xác nhận và gắn với tác động**. Đừng viết “mọi người cảm thấy đã ổn” hoặc “không thấy alert đỏ” vì khó kiểm tra.

### 5.1. Guard: từ RESPONDING sang MONITORING

Ví dụ một quy tắc minh họa cho checkout:

- Thao tác rollback, tắt feature flag hoặc chuyển hướng đã hoàn tất và không tạo lỗi thứ cấp rõ ràng.
- Tỷ lệ giao dịch checkout thành công **cải thiện bền vững** so với giai đoạn sự cố; tỷ lệ lỗi và độ trễ không còn ở mức gây gián đoạn nghiêm trọng.
- Chỉ số xử lý nền không tiếp tục suy thoái; nếu còn backlog thì **đang giảm và có người chịu trách nhiệm**.
- Có **cửa sổ theo dõi**, nhóm chỉ số, kiểm tra end-to-end và người phụ trách xác minh.
- Communications Lead biết trạng thái đang được theo dõi; không công bố phục hồi khi chưa xác nhận.

Đây là điều kiện để **chuyển sang theo dõi phục hồi**, không phải để nói đã giải quyết. Nếu backlog vẫn tăng mất kiểm soát dù API hết lỗi, nên giữ `RESPONDING` và tiếp tục giảm thiểu.

### 5.2. Guard: từ MONITORING sang RESOLVED

Đây là **cổng kiểm soát nghiêm ngặt nhất** vì nhiều hệ thống sẽ giảm paging và thông báo phục hồi sau khi đạt trạng thái này.

| Nhóm bằng chứng | Câu hỏi bắt buộc | Cách chứng minh ví dụ |
|---|---|---|
| **SLI/SLO** | Tỷ lệ lỗi, độ trễ, khả dụng đã về ngưỡng chấp nhận? | Dashboard và truy vấn có phạm vi, độ phân giải, cửa sổ thời gian xác định. |
| **Luồng nghiệp vụ** | Người dùng có thực sự hoàn thành tác vụ chính? | Kiểm thử thanh toán end-to-end, kiểm tra tổng giao dịch thành công. |
| **Phạm vi từng ảnh hưởng** | Vùng, tenant, phiên bản, phương thức thanh toán bị ảnh hưởng đều đã được xét? | Đối chiếu kết quả theo từng phân đoạn đủ lưu lượng đại diện. |
| **Xử lý nền và dữ liệu** | Có đơn treo, hàng đợi tồn, xử lý trùng hoặc sai lệch dữ liệu? | Backlog/lag, dead-letter queue, đối soát, trạng thái retry. |
| **Độ ổn định** | Tín hiệu đạt chuẩn trong cửa sổ theo dõi phù hợp? | Ví dụ 15–20 phút, hoặc chu kỳ nghiệp vụ đầy đủ nếu hệ thống ít traffic. |
| **Tác động còn sót** | Tồn tại khách hàng hoặc dữ liệu vẫn bị ảnh hưởng không? | Danh sách ngoại lệ đã giải quyết hoặc có quy trình tiếp tục rõ ràng và không còn vi phạm tiêu chí phục hồi. |
| **Xác nhận** | Ai đã xác minh và ai chịu trách nhiệm quyết định? | Technical Lead, đại diện nghiệp vụ nếu cần, IC ghi quyết định. |

**Chú ý:** “Có ticket xử lý tồn dư” không tự động hợp thức hóa việc declare resolved. Nếu tác động với người dùng vẫn diễn ra và vượt ngưỡng phục hồi, phải giữ incident đang xử lý. Việc bàn giao tồn dư chỉ phù hợp khi phần đó **không còn gây tác động vận hành cần điều phối khẩn cấp** và đã được đánh giá rủi ro có người sở hữu.

### 5.3. Guard: từ RESOLVED sang CLOSED

Đóng sự cố nên kiểm tra:

1. Quyết định `RESOLVED` đã có bằng chứng và thời điểm phục hồi, không còn nghi ngờ tái phát cần quản lý như một sự cố đang hoạt động.
2. Đã gửi thông báo phục hồi tới các bên đã được thông báo sự cố theo chính sách; không dùng `CLOSED` làm thay thế việc gửi thông báo.
3. Timeline và các quyết định quan trọng đã được ghi: ai làm gì, lúc nào, kết quả ra sao.
4. Biện pháp tạm thời đã được ghi rõ, cùng rủi ro còn lại và kế hoạch dỡ bỏ nếu cần.
5. Việc postmortem, sửa lâu dài, kiểm soát alert/runbook đã có **người sở hữu và thời hạn**, không cần đợi toàn bộ hoàn thành.
6. Nhóm trực và stakeholder biết kênh nào nhận vấn đề phát sinh sau khi đóng.

Một hệ thống có thể tổ chức postmortem vài ngày sau khi đóng. Vì vậy, trường `postmortem_status` nên **độc lập** với `incident_state`.

## 6. Invariant: điều luôn phải đúng bất kể chuyển trạng thái nào

Guard trả lời “được chuyển hay không”; **invariant** là nguyên tắc dữ liệu/quy trình không được phá vỡ:

- **Một incident có một trạng thái workflow hiện hành** tại mỗi thời điểm và **một ID bền vững** để mọi hệ thống tham chiếu.
- **Mọi thay đổi trạng thái phải có thời điểm, người/hệ thống thực hiện, trạng thái trước/sau và lý do**; không được xóa lịch sử chuyển cũ.
- **Severity là thuộc tính riêng** và có thể thay đổi trong `RESPONDING` hoặc `MONITORING`; thay severity không tự động chuyển state.
- **Trạng thái và bằng chứng phải tương thích**: một incident `RESOLVED` phải có quyết định xác nhận phục hồi và bằng chứng tương ứng; `CLOSED` phải có điều kiện đóng đạt.
- **Mốc thời gian nghiệp vụ và mốc ghi vào công cụ là hai trường khác nhau khi cần**; không tự viết lại `impact_started_at` bằng `declared_at`.
- **Hành động ảnh hưởng nhiều người** (declare, hồi phục, tái phát, đóng) cần kích hoạt nhịp truyền thông và ghi timeline tương ứng.
- **Trạng thái kết thúc không được biến mất**: hủy nhầm hay gộp trùng cũng cần lịch sử và đường dẫn tới incident đúng.
- **Khi trạng thái không chắc chắn hoặc tiêu chí phục hồi chưa đủ, giữ quyền điều phối đang hoạt động** và ghi rõ người chịu trách nhiệm bước tiếp theo.

Mô hình phải cho phép **lặp lại kiểm tra cùng một điều kiện mà không phát sinh bản ghi trùng**: ví dụ một webhook gửi hai lần `resolve` không được tạo hai thông báo phục hồi hoặc hai timestamp khác nhau.

## 7. Phân quyền và trách nhiệm khi chuyển trạng thái

Nếu mọi người đều có thể tự đổi bất kỳ trạng thái nào, quy trình sẽ mất ý nghĩa. Nhưng nếu chỉ một tài khoản quản trị mới được declare, đội ứng phó có thể mất phút quý giá. Quyền hạn nên đi cùng loại quyết định và mức độ khẩn cấp.

| Vai trò | Quyền/đóng góp hợp lý | Giới hạn nên làm rõ |
|---|---|---|
| **On-call** | Nhận tín hiệu, đánh giá ban đầu và **declare ngay** theo tiêu chí; có thể tạm làm IC. | Không được trì hoãn declare chỉ vì chưa biết nguyên nhân; cập nhật owner khi bàn giao. |
| **Incident Commander (IC)** | Quyết định chuyển `RESPONDING`, `MONITORING`, `RESOLVED`, `CLOSED`; chỉ định vai trò và nhịp truyền thông. | Không nên tự xác minh mọi metric nếu thiếu chuyên môn; cần bằng chứng kỹ thuật. |
| **Technical Lead/SME** | Cung cấp số liệu, kết quả thử nghiệm, đánh giá rủi ro biện pháp và xác nhận kỹ thuật cho guard. | Không đơn phương đánh `RESOLVED` nếu quy trình đòi IC xác nhận. |
| **Communications Lead** | Phối hợp thông báo khi declare, monitoring, hồi phục, tái phát; ghi thời điểm thông báo. | Trạng thái status page không được tự động thay đổi workflow khi chưa thỏa guard. |
| **Scribe** | Ghi timeline, bằng chứng, nguồn và lịch sử quyết định; phát hiện thiếu thông tin. | Ghi nhận sự kiện không đồng nghĩa có quyền phê duyệt transition. |
| **Tự động hóa/bot** | Tạo incident theo rule, yêu cầu xác nhận, gửi notification, kiểm tra guard máy đo được, lưu sự kiện. | Không tự đánh `RESOLVED` chỉ vì một alert đã hết; cần chính sách và xác nhận phù hợp. |

Đối với bảo mật, mất dữ liệu, an toàn hoặc các hệ thống có quy định nghiêm ngặt, có thể cần thêm nhóm chuyên trách phê duyệt hành động rủi ro hoặc thông báo. Tuy nhiên, quyền công bố khẩn cấp vẫn cần rõ để không làm chậm việc phối hợp.

**Bàn giao IC** không nên tạo trạng thái mới “đang chờ bàn giao”: ghi `commander_changed` như một sự kiện có người giao, người nhận, thời điểm và xác nhận; incident vẫn ở trạng thái hiện tại.

## 8. Thiết kế sự kiện chuyển trạng thái và lịch sử kiểm toán

Một state machine đáng tin cậy không chỉ lưu giá trị hiện tại; nó lưu được **chuỗi quyết định**. Trong hệ thống nhỏ có thể dùng bảng lịch sử, trong hệ thống lớn có thể dùng event log. Cách lưu khác nhau nhưng nội dung tối thiểu giống nhau.

### Mẫu event cho một transition

```yaml
incident_id: INC-2026-041
event_id: evt-105
event_type: state_transition
from_state: RESPONDING
to_state: MONITORING
effective_at: '2026-12-01T09:29:00+07:00'
recorded_at: '2026-12-01T09:29:08+07:00'
actor: 'IC-ca-truc'
reason: 'Rollback đã có hiệu quả; tỷ lệ checkout lỗi giảm rõ rệt'
guard_evaluation:
  mitigation_evidence: pass
  monitoring_plan: pass
  recovery_confirmation: not_yet
evidence:
  - 'Dashboard SLI checkout giai đoạn 09:20-09:29'
  - 'Kết quả kiểm tra giao dịch synthetic'
next_review_at: '2026-12-01T09:35:00+07:00'
version_before: 7
version_after: 8
```

Đây là **schema minh họa** do bài học thiết kế, không phải cấu hình sẵn có của bất kỳ công cụ incident cụ thể nào. Khi triển khai, các liên kết evidence phải trỏ tới dữ liệu thật, bảo đảm quyền truy cập và tránh lưu dữ liệu khách hàng nhạy cảm vào thông báo công khai.

### Phân biệt thời điểm thay đổi thực tế và thời điểm ghi hệ thống

`effective_at` cho biết **quyết định vận hành có hiệu lực**; `recorded_at` cho biết **hệ thống đã lưu lúc nào**. Hai mốc có thể khác khi ứng phó qua điện thoại hoặc công cụ sự cố không khả dụng. Khi thống kê thời gian ứng phó, cần dùng quy ước nhất quán, ghi dấu các mốc điều chỉnh thủ công.

Sự kiện nên dùng timestamp ISO 8601 có offset hoặc UTC, kèm liên kết nguồn. Nếu log cho thấy ảnh hưởng bắt đầu trước lúc declare, chỉnh `impact_started_at` bằng **sự kiện hiệu chỉnh có lý do**, không sửa lặng lẽ rồi mất lịch sử. Hệ thống nên đồng bộ đồng hồ để thứ tự trong timeline đáng tin cậy.

## 9. Quy tắc chuyển trạng thái có thể tự động hóa

Ta có thể mô tả policy dưới dạng dữ liệu để các đội cùng kiểm tra, ngay cả khi hệ thống thực tế triển khai bằng Jira, PagerDuty, ServiceNow hay công cụ tự xây. Ví dụ sau là **YAML khái niệm**, không chạy trực tiếp trong các sản phẩm đó:

```yaml
incident_workflow:
  initial_state: DECLARED
  terminal_states: [CLOSED, CANCELLED]
  states:
    - DECLARED
    - RESPONDING
    - MONITORING
    - RESOLVED
    - CLOSED
    - CANCELLED

  transitions:
    - name: start_response
      from: DECLARED
      to: RESPONDING
      authorized_roles: [incident_commander]
      require: [commander_assigned, response_channel, next_update_time]

    - name: enter_monitoring
      from: RESPONDING
      to: MONITORING
      authorized_roles: [incident_commander]
      require: [mitigation_effect_verified, monitoring_plan, technical_owner]

    - name: regression
      from: MONITORING
      to: RESPONDING
      authorized_roles: [incident_commander]
      require: [regression_evidence]

    - name: confirm_recovery
      from: MONITORING
      to: RESOLVED
      authorized_roles: [incident_commander]
      require:
        - service_sli_healthy
        - end_to_end_checks_passed
        - affected_segments_verified
        - backlog_and_data_checked
        - observation_window_completed
        - recovery_evidence_recorded

    - name: resume_after_regression
      from: RESOLVED
      to: RESPONDING
      authorized_roles: [incident_commander]
      require: [same_incident_regression_evidence]

    - name: close
      from: RESOLVED
      to: CLOSED
      authorized_roles: [incident_commander]
      require:
        - recovery_communication_done
        - timeline_recorded
        - follow_up_owner_assigned

    - name: cancel_invalid_declaration
      from: DECLARED
      to: CANCELLED
      authorized_roles: [incident_commander]
      require: [no_qualifying_incident, reason_recorded]
```

Các tên guard ở trên phải được **định nghĩa bằng điều kiện thực tế** của từng dịch vụ. Ví dụ, `service_sli_healthy` có thể được kiểm tra qua bảng SLO/SLI; `backlog_and_data_checked` cần người phụ trách nghiệp vụ nếu hệ thống có đối soát; `observation_window_completed` phải có độ dài và tiêu chí khởi động lại cửa sổ khi tái phát.

### Ví dụ logic kiểm tra trước khi resolve

```text
request_transition(incident, target = RESOLVED, actor):
    require incident.state == MONITORING
    require actor.has_role(INCIDENT_COMMANDER)
    require incident.monitoring_since is known
    require stable_window_has_completed(incident.service_policy)
    require all_affected_segments_have_recovery_evidence()
    require business_flow_and_data_checks_pass()
    require no_unmanaged_active_customer_impact()
    require technical_lead_confirmation_is_recorded()

    atomically:
        append_transition_event(
            from = MONITORING, to = RESOLVED, actor, evidence, time
        )
        update_incident_state(RESOLVED)
    emit_recovery_communication_request()
```

Đây là **pseudocode trình bày ý tưởng**, không phải chương trình triển khai trực tiếp. Việc “đủ cửa sổ ổn định” phải đo trên dữ liệu có độ phủ đại diện. Nếu lưu lượng rất thấp, nên bổ sung synthetic tests hoặc quan sát qua chu kỳ nghiệp vụ thay vì xem vài request thành công là đủ.

### Tránh lỗi kỹ thuật trong tự động hóa

- **Race condition:** hai người bấm hai transition khác nhau; sử dụng phiên bản bản ghi (optimistic concurrency) hoặc cơ chế cập nhật nguyên tử để từ chối chuyển trên trạng thái cũ.
- **Duplicate webhook:** hệ thống gửi lại sự kiện; dùng `event_id` hoặc khóa idempotency để không ghi và thông báo hai lần.
- **Mất thông báo:** commit thay đổi state thành công nhưng gửi notification thất bại; lưu yêu cầu gửi riêng và retry có kiểm soát, thay vì làm mất lịch sử.
- **Dữ liệu quan sát chưa đủ:** metric xanh nhưng chỉ có 2 request; guard nên trả “insufficient evidence” thay vì tự động pass.
- **Tự đóng khi alert tự hết:** rule cảnh báo không còn vi phạm là tín hiệu cho IC xem xét `MONITORING`, chưa đủ thay cho xác nhận nghiệp vụ và backlog.
- **Quyền admin quá rộng:** tài khoản vận hành công cụ có thể sửa state, nhưng policy vẫn phải kiểm tra thẩm quyền quyết định, lưu actor và lý do.

## 10. Tình huống xuyên suốt: rollback tốt nhưng sự cố tái phát

Giả định checkout tại vùng A có tỷ lệ lỗi nền khoảng 0,2%. Một đợt triển khai khiến lỗi tăng lên 18%. Đội trực dùng state machine ở mục 2 và tiêu chí theo dõi **20 phút ổn định, giao dịch end-to-end thành công, backlog được xử lý**. Các ngưỡng và thời gian chỉ nhằm minh họa, không phải chuẩn mặc định.

| Mốc (UTC+07:00) | Tín hiệu hoặc quyết định | State sau sự kiện | Vì sao chuyển / không chuyển |
|---|---|---|---|
| **09:02** | Checkout bắt đầu lỗi. | Chưa declare | `impact_started_at` được ước lượng sau khi điều tra log. |
| **09:07** | Monitoring phát hiện tỷ lệ lỗi tăng. | Chưa declare | On-call tiếp nhận và triage. |
| **09:14** | On-call công bố SEV2, chỉ định IC. | **DECLARED** | Có bằng chứng tác động, ID và người phụ trách. |
| **09:15** | IC mở cầu họp, phân việc Technical Lead và Communications Lead. | **RESPONDING** | Đã có điều phối và nhịp cập nhật. |
| **09:25** | Rollback; lỗi giảm nhanh, queue tồn đọng vẫn lớn. | **RESPONDING** | Chưa đủ bằng chứng biện pháp ổn định; tiếp tục xem queue. |
| **09:29** | Lỗi dưới ngưỡng theo dõi, queue đang giảm, giao dịch mới thành công. | **MONITORING** | Có kế hoạch và chủ sở hữu xác minh; chưa tuyên bố phục hồi. |
| **09:34** | Một dependency lỗi trở lại, 7% giao dịch thất bại. | **RESPONDING** | Guard phục hồi bị vi phạm; IC mở lại ứng phó ngay. |
| **09:37** | Điều chỉnh circuit breaker và giới hạn retry an toàn. | **RESPONDING** | Đang kiểm tra hiệu quả và tác động phụ. |
| **09:42** | Thành công và latency ổn định, backlog tiếp tục giảm. | **MONITORING** | Bắt đầu lại cửa sổ theo dõi 20 phút từ 09:42. |
| **10:02** | Đã đủ 20 phút, kiểm tra giao dịch đầu-cuối và backlog đạt tiêu chí. | **RESOLVED** | IC có xác nhận kỹ thuật và bằng chứng phục hồi. |
| **10:10** | Gửi thông báo phục hồi, bàn giao postmortem và rủi ro còn lại. | **CLOSED** | Đã đạt điều kiện đóng; đầu việc dài hạn có owner. |

Từ ví dụ này rút ra:

- **Tại 09:25**, rollout đã được hoàn tác, nhưng không được chuyển thẳng `RESOLVED`: thao tác hoàn thành khác với tác động đã hết.
- **Tại 09:29**, đủ điều kiện chuyển `MONITORING` dù còn việc xử lý nền, vì tác động đã giảm và queue đang cải thiện có kế hoạch; **chưa** đủ điều kiện xác nhận phục hồi.
- **Tại 09:34**, tái phát làm **cửa sổ ổn định bị mất hiệu lực**. Tự động tính tiếp từ 09:29 sẽ sai.
- **Tại 10:02**, đạt các guard phục hồi dựa trên chất lượng dịch vụ và nghiệp vụ; đến **10:10** mới đóng sau truyền thông/bàn giao.

Nếu lấy `impact_started_at = 09:02` và `recovered_at = 10:02`, thời gian từ ảnh hưởng đến phục hồi là **60 phút**. Đây là một thời lượng của incident cụ thể, **không phải MTTR trung bình**. Mốc bắt đầu phục hồi/đóng trong hệ thống đo lường phải được định nghĩa thống nhất để so sánh giữa các incident.

### Mẫu nhật ký transition cho tình huống

```text
09:14  CREATE    -> DECLARED    IC=oncall; SEV2; impact checkout vùng A
09:15  DECLARED  -> RESPONDING  Bridge opened; TL/Comms assigned
09:29  RESPONDING -> MONITORING Rollback effective; queue draining
09:34  MONITORING -> RESPONDING Regression: checkout failures 7%
09:42  RESPONDING -> MONITORING Stable after circuit breaker
10:02  MONITORING -> RESOLVED  20m stable; E2E+backlog checks passed
10:10  RESOLVED -> CLOSED      Recovery announced; follow-ups assigned
```

Để phân tích chính xác, các dòng này nên có thêm **ngày, múi giờ, actor, liên kết bằng chứng, phiên bản và thời điểm ghi**. Tình huống minh họa rút gọn chúng cho dễ đọc.

## 11. Các trường hợp ngoại lệ cần thiết kế trước

### 11.1. Cảnh báo sai, sự cố trùng và hủy khai báo

**False positive** là khi tín hiệu không phản ánh sự cố cần công bố. Nếu đã `DECLARED`, có thể chuyển `CANCELLED` với lý do và bằng chứng. Việc hủy **không xóa** timeline.

**Duplicate** là hai incident record mô tả cùng một sự cố thật. Nên chọn một bản ghi gốc, liên kết bản ghi trùng và ghi lý do hủy/merge. Không gọi một sự cố thật là “false positive” chỉ vì nó được tạo trùng.

**Sự cố từng ảnh hưởng thật** nhưng đã tự phục hồi trước khi đội kịp xử lý không phải false positive. Vẫn cần ghi nhận tác động, xác minh và đóng theo chính sách (có thể sử dụng lối rút gọn được phê duyệt).

### 11.2. Sự cố đã hết trước khi được công bố

Ví dụ batch làm sai dữ liệu lúc 02:00, tự dừng lúc 02:10, nhưng đến 09:00 đội mới phát hiện qua đối soát. Khi declare lúc 09:15, có thể không cần một giai đoạn `RESPONDING` dài để giảm thiểu lỗi đang chạy; **vẫn phải đánh giá hậu quả dữ liệu, sửa sai và xác nhận phục hồi**. Nếu cho phép đường tắt `DECLARED → MONITORING`, phải có lý do rõ và owner xác minh. Không thay `impact_started_at` bằng giờ declare để giữ thứ tự trạng thái đẹp.

### 11.3. Tái phát sau RESOLVED hoặc CLOSED

- Khi còn `RESOLVED` và đang chờ đóng, **tái phát của cùng đợt** thường có thể chuyển `RESOLVED → RESPONDING` với event giải thích lý do mở lại.
- Khi đã `CLOSED`, tốt nhất tạo **incident mới có liên kết** nếu đó là đợt ảnh hưởng mới, giúp giữ nguyên báo cáo thời lượng của incident trước.
- Một số tổ chức cho phép **reopen CLOSED** trong cửa sổ ngắn vì công cụ hoặc chính sách đặc thù. Nếu dùng, phải có guard, actor, lý do, event lịch sử và quy tắc tính lại KPI được tài liệu hóa.

Không nên âm thầm sửa `CLOSED` thành `RESPONDING` rồi làm mất dấu vết: người dùng có thể đã nhận thông báo phục hồi và cần thông báo về tái phát.

### 11.4. Phục hồi từng phần hoặc nhiều vùng

Một vùng có thể đã phục hồi trong khi vùng khác còn lỗi. Nếu incident bao trùm cả hai, **không chuyển toàn cục sang RESOLVED** khi một nhánh còn vi phạm tiêu chí ảnh hưởng. Giữ `RESPONDING` hoặc `MONITORING` theo mức rủi ro tổng thể, đồng thời ghi trạng thái phục hồi **theo vùng/tenant/luồng nghiệp vụ**.

Nếu hai nhóm ảnh hưởng có nguyên nhân hoặc lịch xử lý độc lập rõ ràng, có thể tách incident và liên kết theo chính sách. Quyết định tách cần bảo toàn timeline, tránh “đóng nhờ tách” để che tác động còn lại.

### 11.5. Incident phòng ngừa và diễn tập

Canary cảnh báo trước khi người dùng chịu ảnh hưởng có thể tạo sự kiện phòng ngừa hoặc near miss. Hệ thống nên có `incident_kind` (ví dụ `production`, `preventive`, `exercise`) độc lập với state để dữ liệu diễn tập không làm méo chỉ số sự cố thực. Nếu chạy diễn tập Incident Command, test các đường quay lại `RESPONDING`, lỗi thông báo và chuyển giao IC theo kịch bản đã chuẩn bị.

### 11.6. Mất công cụ quản lý sự cố

Khi công cụ ghi incident đang lỗi, IC phải tiếp tục điều phối qua kênh dự phòng; ghi các quyết định và timestamp có thể đối chiếu rồi đồng bộ sau. State machine là **quy tắc ra quyết định**, không phụ thuộc tuyệt đối vào một giao diện. Runbook nên định nghĩa nơi lưu thay thế, ai cập nhật bù và cách xử lý bản ghi trùng khi công cụ hồi phục.

## 12. Liên kết trạng thái điều phối với truyền thông

Trạng thái workflow và trạng thái trang thông báo có thể dùng nhãn giống nhau nhưng **không đồng nhất**. Một status page có thể hiển thị `Investigating → Identified → Monitoring → Resolved`, còn quy trình nội bộ dùng `DECLARED → RESPONDING → MONITORING → RESOLVED → CLOSED`.

| Workflow nội bộ | Thông điệp phù hợp | Lưu ý |
|---|---|---|
| `DECLARED` | “Chúng tôi đang điều tra tác động đến…” | Công bố sớm phạm vi đã biết, thời điểm cập nhật kế tiếp; chưa kết luận nguyên nhân. |
| `RESPONDING` | “Đội kỹ thuật đang thực hiện biện pháp giảm thiểu…” | Cập nhật mức ảnh hưởng và bước tiếp; thay đổi severity cần được truyền đúng đối tượng. |
| `MONITORING` | “Chỉ số đã cải thiện, đang theo dõi và xác minh…” | Không viết “đã khôi phục hoàn toàn” nếu backlog/dữ liệu còn cần kiểm tra. |
| `RESOLVED` | “Dịch vụ được xác nhận phục hồi lúc…” | Nêu rõ thời điểm, phạm vi, tác động tồn dư và cách liên hệ nếu cần. |
| `CLOSED` | Thông thường là cập nhật vận hành nội bộ. | Không nhất thiết công bố thêm cho khách hàng nếu đã thông báo phục hồi đầy đủ. |
| `CANCELLED` | Sửa/cập nhật thông tin đã phát trước đó nếu cần. | Không xóa im lặng một thông báo sự cố đã gửi. |

Nên kích hoạt nhắc Communications Lead khi state thay đổi, nhưng nội dung phát ra vẫn phải được kiểm tra theo chính sách. Đặc biệt, **chuyển từ MONITORING quay lại RESPONDING** là sự kiện quan trọng có thể đòi thông báo tái phát ngay, không đợi kỳ cập nhật thông thường.

## 13. Chuyển mô hình thành runbook và kiểm thử bằng diễn tập

State machine chỉ hữu ích nếu người trực có thể dùng dưới áp lực. Mỗi runbook nên trả lời ngắn gọn:

1. **Khi nào declare?** Ngưỡng ảnh hưởng, quyền người trực, cách tạo incident và escalation khi không liên lạc được IC.
2. **Khi nào sang RESPONDING?** Cách chỉ định vai trò, kênh phối hợp, kế hoạch giảm thiểu và nhịp cập nhật.
3. **Khi nào sang MONITORING?** Chỉ số nào chứng minh giảm ảnh hưởng; cách kiểm tra hậu quả tồn đọng; ai theo dõi và trong bao lâu.
4. **Khi nào RESOLVED?** Tiêu chí phục hồi theo SLI/nghiệp vụ/phạm vi; cửa sổ ổn định; người xác nhận; liên kết bằng chứng.
5. **Khi nào CLOSED?** Thông báo, timeline, follow-up có owner/deadline, bàn giao kênh hỗ trợ.
6. **Nếu hồi phục thất bại?** Dấu hiệu tái phát, cách quay về RESPONDING, khởi động lại monitoring window và thông báo stakeholder.
7. **Nếu công cụ lỗi?** Kênh dự phòng, nơi lưu sự kiện và cơ chế đồng bộ sau.

### Bộ tình huống kiểm thử state machine

| Tình huống diễn tập | Kỳ vọng của workflow |
|---|---|
| Cảnh báo thật, IC chưa biết nguyên nhân gốc. | Cho phép `DECLARED`; không chặn vì thiếu root cause. |
| Có hành động rollback hoàn tất nhưng 5xx vẫn cao. | Từ chối `RESPONDING → MONITORING`. |
| Alert hết đỏ nhưng giao dịch nền chưa được xử lý. | Từ chối `MONITORING → RESOLVED` nếu tiêu chí nghiệp vụ còn vi phạm. |
| Mất tín hiệu metric, không rõ hệ thống phục hồi chưa. | Guard trả “chưa đủ bằng chứng”; yêu cầu kiểm tra nguồn khác. |
| Lỗi quay lại giữa cửa sổ theo dõi. | `MONITORING → RESPONDING`, ghi tái phát, cập nhật truyền thông, reset cửa sổ. |
| Hai IC thao tác chuyển trạng thái đồng thời. | Chỉ một transition hợp lệ được commit; thao tác khác phải đọc lại trạng thái mới. |
| Bot gửi cùng sự kiện `resolve` hai lần. | Một thay đổi trạng thái, một thông báo phục hồi; không nhân đôi event. |
| Bản ghi trùng cùng incident. | Liên kết về bản ghi gốc, hủy bản trùng có lý do, không mất timeline. |
| Postmortem chưa hoàn thành nhưng dịch vụ đã phục hồi. | Có thể `CLOSED` sau khi follow-up có owner/deadline theo chính sách. |
| Sự cố tái phát sau khi đã CLOSED. | Mở incident liên kết mới hoặc cơ chế reopen đã quy định, giữ lịch sử. |

Trong diễn tập, nên giao một người quan sát: ghi lại **state nào được yêu cầu, guard nào đã thiếu, ai xác nhận và thời gian chuyển**. Đây là dữ liệu cụ thể để cải tiến runbook, monitoring và phân quyền, thay vì đánh giá bằng cảm giác “diễn tập có vẻ ổn”.

## 14. Checklist thiết kế trước khi đưa workflow vào sử dụng

- [ ] Mỗi state có ý nghĩa vận hành, điều kiện vào/ra và một chủ sở hữu quyết định rõ.
- [ ] Severity, mức ảnh hưởng, trạng thái truyền thông và postmortem được lưu riêng khỏi `incident_state`.
- [ ] Quy tắc declare cho phép khởi động nhanh dù chưa biết root cause.
- [ ] Mọi chuyển trạng thái quan trọng có guard đo được hoặc bằng chứng con người xác nhận.
- [ ] `MONITORING → RESOLVED` xét cả SLI, luồng nghiệp vụ, backlog/dữ liệu, phạm vi ảnh hưởng và độ ổn định.
- [ ] Có đường quay lại `RESPONDING` khi tái phát; quy định rõ cách tính lại cửa sổ theo dõi.
- [ ] Có quy tắc xử lý false positive, duplicate, phục hồi trước khi phát hiện, nhiều vùng và sự cố sau đóng.
- [ ] Có quyền chuyển trạng thái, nguồn chứng cứ, timestamp, event history và cơ chế chống cập nhật đồng thời.
- [ ] Chuyển trạng thái kích hoạt nhịp truyền thông phù hợp; không đồng nhất công bố nội bộ với status page.
- [ ] Thao tác đóng yêu cầu timeline, thông báo và follow-up có owner; không đòi hoàn thành mọi sửa chữa dài hạn.
- [ ] Runbook có kênh dự phòng khi hệ thống quản lý incident không khả dụng.
- [ ] Đã diễn tập ít nhất một đường phục hồi thành công và một đường tái phát, kiểm tra hệ thống ghi nhận đúng.

**Điểm cần nhớ:** State machine cho incident là bản hợp đồng vận hành giữa người trực, Incident Commander, nhóm kỹ thuật và truyền thông. **State** mô tả quyết định hiện tại; **guard** yêu cầu bằng chứng để quyết định được chấp nhận; **event log** cho phép kiểm chứng sau này. Một workflow tốt giúp đội hành động nhanh lúc chưa biết hết thông tin, thận trọng khi xác nhận phục hồi và giữ trách nhiệm rõ ràng sau khi đóng sự cố.
