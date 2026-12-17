# Chọn nơi ghi nhận sự kiện ở ứng dụng hoặc máy chủ và xác định nguồn chuẩn

## 1. Vì sao chọn sai nơi ghi nhận sẽ làm sai phân tích?

Một nền tảng đặt thuê có thể ghi nhận sự kiện ở **ứng dụng/web (client-side)**, ở **máy chủ (server-side)** hoặc từ **dịch vụ nghiệp vụ bên ngoài** như hệ thống thanh toán. Nếu cùng nhìn một hành trình đặt sản phẩm, các nguồn này có thể báo số lượng khác nhau:

- Ứng dụng ghi **màn hình “Đặt thành công” đã hiển thị**.
- API ghi **yêu cầu tạo booking đã được chấp nhận**.
- Hệ thống nghiệp vụ ghi **booking thực sự chuyển sang CONFIRMED**.
- Hệ thống kế toán ghi **khoản tiền thực tế đã thu và đối soát**.

Không có lý do để các số ấy bằng nhau. Mỗi số là một **sự thật khác nhau**. Sai lầm phổ biến là đặt tên tất cả thành “booking_success” rồi cộng lại, hoặc lấy số lần ứng dụng mở màn hình thành công làm KPI doanh thu/booking đã xác nhận.

Trong phạm vi **DATA_ANALYTICS**, trách nhiệm của analyst là biến câu hỏi kinh doanh thành **định nghĩa đo lường có nguồn chuẩn, grain, timestamp, quy tắc khử trùng và độ đầy đủ dữ liệu**. Chỉ sau đó mới dùng Python, R, SQL, phân tích funnel, A/B test hoặc mô hình dự báo để đề xuất hành động.

**Nguyên tắc cốt lõi:** không có một “client là nguồn chuẩn” hay “server là nguồn chuẩn” cho tất cả. **Nguồn chuẩn (source of truth) phải được chọn theo sự thật nghiệp vụ mà event đại diện.** Client thường là nơi biết **tương tác thực tế của giao diện**; máy chủ hoặc hệ thống sổ cái thường là nơi xác nhận **trạng thái nghiệp vụ đã được xử lý**. Có những bước cần **hai sự kiện riêng**, không phải một event do hai nơi cùng phát.

Mọi số liệu, tình huống và ID trong bài là **giả định phục vụ đào tạo**, không phải dữ liệu của một hệ thống thực.

## 2. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân loại các sự kiện thành **ý định của người dùng, tiếp xúc giao diện, yêu cầu gửi đi, quyết định của hệ thống, thay đổi trạng thái nghiệp vụ và thay đổi tài chính**.
2. Chọn client, server hoặc nguồn đối soát bên ngoài làm **nguồn chuẩn cho từng sự thật**, không dùng một quy tắc chung mơ hồ.
3. Thiết kế bảng **event contract**: tên, ý nghĩa, producer, owner, schema, thời điểm xảy ra, ID, grain và điều kiện phát event.
4. Nhận diện các lỗi: **client offline, retry, duplicate, event đến muộn, mất log, thay đổi danh tính, đánh dấu thành công quá sớm**.
5. Tách **booking intent, booking created, booking confirmed, payment captured, client success screen rendered**.
6. Phân biệt **số event, số booking và số user** khi tính KPI.
7. Đối chiếu sự kiện giữa các nguồn, tính chênh lệch và đưa ra giả thuyết nguyên nhân mà không khẳng định thiếu chứng cứ.
8. Áp dụng Python, SQL hoặc R để kiểm tra dữ liệu; viết kế hoạch instrumentation và checklist nghiệm thu.

## 3. Xác định sự thật nghiệp vụ trước khi chọn nơi phát event

Hãy bắt đầu bằng câu hỏi:

> “Ta muốn biết điều gì **đã thật sự xảy ra** hay người dùng đã **trải nghiệm điều gì**?”

Ví dụ với cùng một nút đặt thuê:

| Câu hỏi | Sự thật cần đo | Event phù hợp |
| --- | --- | --- |
| Bao nhiêu người nhìn thấy nút? | Thành phần UI được render và đủ điều kiện hiển thị | **booking_cta_viewed** |
| Bao nhiêu người nhấn nút? | Tương tác của người dùng với UI | **booking_cta_clicked** |
| Bao nhiêu yêu cầu tới backend? | Request tới API đã được nhận | **booking_request_received** |
| Bao nhiêu yêu cầu hợp lệ được chấp nhận? | Backend trả kết quả validation thành công | **booking_request_accepted** |
| Bao nhiêu booking được tạo? | Đã có bản ghi booking nghiệp vụ | **booking_created** |
| Bao nhiêu booking được xác nhận? | Trạng thái booking chuyển sang CONFIRMED theo policy | **booking_confirmed** |
| Bao nhiêu lần màn hình thành công xuất hiện? | UI đã render thông báo thành công | **booking_success_screen_viewed** |
| Bao nhiêu tiền được thu? | Capture/settlement được hệ thống thanh toán và ledger ghi nhận | **payment_captured / payment_settled** |

**Không dùng một tên “success” cho tất cả.** Một lần nhấn nút có thể thất bại validation; một booking được tạo có thể vẫn PENDING; màn hình thành công có thể được render lại khi mở ứng dụng; payment captured có thể xảy ra trước hoặc sau booking confirmed tùy policy.

Nguồn chuẩn được quyết định **sau khi** ý nghĩa event đã rõ.

## 4. Client-side, server-side và external authority khác nhau ở đâu?

| Khía cạnh | **Client-side (web/app)** | **Server-side (API/backend)** | **Hệ thống ngoài/ledger** |
| --- | --- | --- | --- |
| Biết tốt nhất | Render, tap/click, scroll, UI state, client error | Nhận request, xác thực, quyền, trạng thái nghiệp vụ | Payment settlement, chargeback, sổ tài chính hoặc dịch vụ chuyên trách |
| Bằng chứng về trải nghiệm thật | Tốt hơn log response server, nhưng vẫn là telemetry xấp xỉ | “Đã gửi dữ liệu” không chứng minh người dùng thấy | Thường không biết UI đã hiển thị gì |
| Bằng chứng booking confirmed | **Không có thẩm quyền cuối** | Có nếu backend domain là nơi quyết định trạng thái | Có thể hỗ trợ xác minh nếu workflow phụ thuộc bên thứ ba |
| Rủi ro mất dữ liệu | Ad blocker, mất mạng, app bị kill, consent, SDK lỗi | Job lỗi, event không vào outbox, queue/backfill lỗi | Webhook trễ, retry, timeout, reconciliation lag |
| Rủi ro trùng | Replay sau offline, double tap, render lại | Retry, consumer at-least-once, CDC replay | Webhook gửi lại, partial settlement |
| Thời gian | Clock thiết bị có thể sai | Server clock thường ổn định hơn | Timestamp theo hệ thống đối tác |
| Danh tính | Anonymous ID/device ID/session | Authenticated user/tenant/business ID | Payment ID/transaction ID/merchant ID |
| Quyền riêng tư | Cần cơ chế consent phù hợp với mục đích analytics | Quyền truy cập, retention theo mục đích nghiệp vụ | Hạn chế truy cập, đối soát dữ liệu nhạy cảm |

**Server-side không tự đồng nghĩa dữ liệu hoàn hảo**: có thể emit event trước khi transaction commit, gửi lặp do retries, mất log trong queue hoặc ghi sai version. **Client-side không tự đồng nghĩa dữ liệu vô giá trị**: nếu cần biết thành phần đã render/click, backend khó quan sát trực tiếp.

## 5. Ma trận quyết định chọn nguồn chuẩn theo event

| Event/fact | Producer hợp lý | Nguồn chuẩn phân tích | Event chẩn đoán bổ sung |
| --- | --- | --- | --- |
| **product_list_viewed** | Client sau render hợp lệ | Client instrumentation theo định nghĩa “rendered” | Server response_sent để kiểm tra chênh |
| **recommendation_exposed** | Client sau điều kiện hiển thị được chốt | Client/render tracking nếu câu hỏi là “đã hiển thị” | Feature-flag assigned từ server |
| **search_submitted** | Client (ý định nhấn tìm) | Client cho hành vi gửi; API cho request thực nhận | search_request_received |
| **booking_cta_clicked** | Client | Client click event | booking_request_received |
| **booking_request_accepted** | Server | API/backend validation result | Client request_attempted |
| **booking_created** | Booking service/server transaction | **Booking database / transactional outbox** | Client UI “đang tạo booking” |
| **booking_confirmed** | Booking domain service | **Authoritative state transition** theo policy | Client success_screen_viewed |
| **booking_cancelled** | Booking domain service | **State transition / booking ledger** | Client cancel_clicked |
| **payment_captured** | Payment service hoặc signed provider event | **Payment ledger đã xác minh/đối soát** | Client payment_success_screen |
| **refund_completed** | Financial/settlement service | **Ledger/refund state** | Client refund_requested |
| **client_js_error** | Client | Client monitoring/telemetry | Server 5xx riêng, không thay thế |
| **server_request_failed** | API/server | Server request log/metrics | Client generic error toast |
| **experiment_assigned** | Hệ thống bucketing xác định | Assignment service theo đúng randomization unit | Client experiment_exposed |
| **experiment_exposed** | Client khi variant thực render | Client exposure theo contract | Assignment để phát hiện mismatch |

**Cẩn trọng với chữ “viewed/exposed”:** event render chứng minh SDK **ghi nhận điều kiện render đã quy định**, không chứng minh con người thực sự chú ý hay nhìn thấy pixel. Một event “impression” có thể đòi visibility threshold/time-in-viewport theo contract; server gửi payload không thể thay điều kiện đó.

## 6. Phân biệt các mốc trong một hành trình đặt thuê

~~~mermaid
flowchart TD
    A["UI hiển thị sản phẩm - client"] --> B["Người dùng click CTA - client"]
    B --> C["Client gửi API booking"]
    C --> D{"Server kiểm tra hợp lệ?"}
    D -->|"Không"| E["Request rejected - server"]
    D -->|"Có"| F["Booking CREATED/PENDING - server"]
    F --> G{"Quy tắc nghiệp vụ xác nhận?"}
    G -->|"Không / chờ"| H["PENDING hoặc CANCELLED - server"]
    G -->|"Có"| I["Booking CONFIRMED - server authority"]
    I --> J["UI render success - client"]
    I --> K["Payment/capture nếu policy yêu cầu - payment ledger"]
    J --> L["Analytics UI experience"]
    I --> M["Analytics confirmed booking KPI"]
    K --> N["Analytics financial KPI"]
~~~

Đây là **sơ đồ khái niệm**, không áp đặt thứ tự thanh toán cho mọi sản phẩm. Có hệ thống bắt buộc capture trước khi booking CONFIRMED; có hệ thống xác nhận đặt chỗ rồi mới thu tiền. Khi đó **thứ tự nhánh thanh toán cần điều chỉnh** theo state machine thật. Không suy **payment_captured ⇒ booking_confirmed** hay chiều ngược lại nếu contract chưa quy định.

Các luồng phân tích nên giữ các câu hỏi riêng:

- **Giao diện có hiệu quả không?** Dựa trên exposure/click/interaction.
- **Đơn đặt có được chấp nhận không?** Dựa trên booking_request_accepted hoặc booking_created.
- **Đơn đã confirmed không?** Dựa trên trạng thái nghiệp vụ được xác nhận.
- **Tiền có được thu không?** Dựa trên payment capture/settlement đã đối soát.

## 7. Vì sao không cho cả client và server phát cùng một event canonical?

Giả sử khi người dùng nhấn “Đặt thuê”, client và server đều phát event tên **booking_created**, mỗi nơi một ID. Data warehouse gộp hai stream theo event_name rồi đếm:

- Một request thành công tạo **một booking thật**.
- Client phát một event “tạo thành công” ngay sau HTTP 200.
- Server phát một event khi transaction commit.
- Kho sự kiện có thể thấy **hai dòng booking_created** cho một booking.

Giải pháp: **chỉ một nguồn canonical** cho fact nghiệp vụ booking_created (ví dụ server outbox). Nếu cần kiểm thử user experience, phát **booking_request_accepted_ui** hoặc **booking_success_screen_viewed** từ client với **ý nghĩa khác**.

Khi thật sự cần hai đường telemetry để đối chiếu:

1. Tên event phải phân biệt semantic hoặc có **producer_role** rõ.
2. Có **business_id/correlation_id** chung để join.
3. Có bảng mapping event type → authoritative source.
4. Canonical KPI chỉ dùng **một nguồn chuẩn**; nguồn phụ dùng để chẩn đoán, không cộng.

**Không “deduplicate” bằng cách xóa ngẫu nhiên một nửa số dòng**. Một client event và server event có thể đại diện **hai sự thật khác nhau**, không phải duplicate có thể thay thế cho nhau.

## 8. Khi nào client là nguồn phù hợp nhất?

Ưu tiên client nếu muốn quan sát hành vi hoặc trạng thái giao diện mà server **không có bằng chứng trực tiếp**:

- Một card thực sự được render trong vùng nhìn theo điều kiện visibility đã định.
- Click/tap vào CTA, chọn filter, di chuyển carousel, scroll đến section.
- UI error state, loading spinner, thông báo retry, app crash.
- Thời gian từ tương tác của người dùng tới phản hồi trên màn hình.
- Trạng thái offline và thao tác tạo hàng đợi gửi sau.

Ví dụ **recommendation_exposed**:

- Server biết người dùng được **gán** variant B.
- API biết danh sách gợi ý **đã trả về**.
- Client biết danh sách đó có **được render đúng điều kiện** hay không.

Nếu metric là “tỷ lệ exposure của B”, việc dùng API response làm numerator có thể **đếm cả trường hợp user rời trang trước khi render**. Nhưng client log cũng có thể bị mất do ad blocker hoặc consent, vì vậy tỷ lệ exposure nên được xem như telemetry có **coverage caveat**, không phải sự thật tuyệt đối về chú ý của con người.

## 9. Khi nào server là nguồn phù hợp nhất?

Ưu tiên backend/domain service khi sự kiện mô tả **một hành động đã được chấp nhận, một trạng thái nghiệp vụ có hiệu lực hoặc quyền truy cập đã xác thực**:

- Booking tạo thành công **sau commit**, có booking_id ổn định.
- Booking chuyển PENDING → CONFIRMED sau validation/business checks.
- Booking chuyển CONFIRMED → CANCELLED theo policy.
- Inventory được giữ chỗ hoặc giải phóng trong transaction.
- Refund được phê duyệt và hoàn tất trên hệ thống tương ứng.
- Hệ thống tính giá/thuế/phí và xác minh giao dịch.

Một lần client nhận HTTP 200 **chưa luôn đồng nghĩa nghiệp vụ cuối cùng thành công**. Có API trả 202 Accepted cho xử lý bất đồng bộ; có trường hợp booking ban đầu PENDING rồi bị từ chối. Sự kiện canonical phải emit **khi điều kiện nghiệp vụ đã thỏa**, không chỉ vì endpoint được gọi.

### Không emit “confirmed” quá sớm

Một lỗi thường thấy là ghi event **booking_confirmed** ngay khi tạo record PENDING. Khi hệ thống xác minh thất bại, người dùng không có booking confirmed nhưng dashboard đã cộng một success.

Nguồn chuẩn nên lấy từ **state machine/transactional outbox** tại thời điểm transition CONFIRMED hợp lệ. Nếu cần đo tỷ lệ chấp nhận request, ghi riêng **booking_request_accepted** hoặc **booking_created**.

## 10. Trường hợp nguồn chuẩn nằm ngoài cả app và backend analytics

Một payment provider có thể là nguồn phát **webhook payment succeeded**, nhưng vẫn cần xác minh:

- Chữ ký, nguồn gửi và transaction ID.
- Webhook có được gửi lại nhiều lần không?
- “Authorized”, “captured”, “settled” và “refunded” có cùng nghĩa không?
- Số tiền, currency và partial capture có được đối soát không?
- Trạng thái kế toán cuối có đi vào ledger doanh nghiệp chưa?

Với KPI **tiền thực thu**, nguồn chuẩn thường là **payment/financial ledger có reconciliation**, không phải frontend “thanh toán thành công” hay một webhook chưa xác minh. Webhook là **tín hiệu đầu vào có thể trùng/trễ**, không tự là sổ cái cuối.

Tương tự, **delivery confirmed** có thể cần nguồn vận chuyển, **KYC verified** có thể cần quyết định từ dịch vụ xác minh, **subscription activated** có thể cần billing entitlement state. Đừng buộc mọi fact vào một kho client analytics.

## 11. Source of truth là hợp đồng theo fact, không phải một bảng duy nhất

Một **source-of-truth registry** có thể tổ chức:

| Fact/metric | Canonical producer | Canonical storage | Key/grain | Quy tắc phát |
| --- | --- | --- | --- | --- |
| UI impression | App/web SDK | Client analytics raw + dedup view | event_id / render action | Khi thỏa visibility contract |
| Click CTA | App/web SDK | Client analytics raw + dedup view | event_id / click action | Sau một tương tác thực |
| Booking created | Booking service | Booking DB/outbox | booking_id | Commit tạo booking thành công |
| Booking confirmed | Booking state machine | State transition history/outbox | booking_id + transition/version | Transition CONFIRMED có hiệu lực |
| Payment captured | Payment/ledger service | Payment ledger | capture_id | Capture xác minh |
| Refund settled | Financial/ledger service | Reconciled refund ledger | refund_transaction_id | Settlement thành công |
| Experiment assignment | Assignment service | Assignment log | experiment_id + randomization_unit | Gán một lần, sticky |
| UI exposure | App/web SDK | Client exposure log | event_id + user/session | Variant thực render đúng policy |

Cần thêm **owner**, schema version, SLA, timestamp, điều kiện late-arrival, retention và phương thức kiểm tra completeness.

**Không đồng nhất “source of truth” với “nơi đầu tiên có event”.** Có thể dùng client event làm tín hiệu thời gian thực cho hỗ trợ UI, nhưng báo cáo tài chính cuối kỳ phải dùng ledger authoritative.

## 12. Hợp đồng event tối thiểu: tên, ID, schema, thời gian

Một event contract có các thuộc tính:

| Trường | Ý nghĩa và lưu ý |
| --- | --- |
| **event_name** | Tên động từ ở quá khứ, không mơ hồ, ví dụ booking_confirmed |
| **event_id** | ID ổn định cho **một occurrence**, dùng dedup retries |
| **schema_version** | Phiên bản schema/semantic, ví dụ 1.0 |
| **producer** | app_web, app_ios, booking_service, payment_ledger |
| **occurred_at** | Thời điểm hành động/trạng thái có hiệu lực |
| **received_at** | Thời điểm ingestion nhận được event |
| **processed_at** | Thời điểm job xử lý/warehouse cập nhật, nếu cần |
| **user_id** | ID canonical khi đủ điều kiện, không dùng email thô |
| **anonymous_id/session_id** | Dùng cho client, theo chính sách privacy |
| **business_id** | booking_id, listing_id, payment_id tùy fact |
| **correlation_id** | Nối chuỗi request/trace, không thay idempotency |
| **idempotency_key** | Khóa ổn định cho business request/transition khi có retry |
| **source_status** | COMPLETE/INCOMPLETE hoặc watermark ở tầng dataset, không bịa ngay từ event |
| **experiment_context** | Assignment và exposure metadata theo đúng ngữ nghĩa |
| **consent_category** | Mục đích xử lý phù hợp chính sách, không nhúng dữ liệu nhạy cảm |

**Không phải tất cả event đều cần mọi trường.** Với UI click có thể không có booking_id; với payment capture phải có capture_id và currency/amount theo contract. Trường nào required, optional, nullable và cách phát hiện vi phạm phải được khai báo theo **từng event type**.

## 13. Ví dụ payload: client view và server booking confirmed phải khác tên

Dữ liệu JSON dưới đây là **minh họa**, không phải message phát ra từ hệ thống thật:

~~~json
{
  "event_name": "booking_success_screen_viewed",
  "schema_version": "1.0",
  "event_id": "evt-ui-0001",
  "producer": "app_android",
  "occurred_at": "2026-10-03T10:00:05Z",
  "user_id": "user-demo-12",
  "session_id": "session-demo-7",
  "booking_id": "booking-demo-88",
  "screen": "booking_success",
  "experiment_id": "recommendation-demo",
  "rendered_variant": "B"
}
~~~

~~~json
{
  "event_name": "booking_confirmed",
  "schema_version": "1.0",
  "event_id": "evt-domain-0088-v3",
  "producer": "booking_service",
  "occurred_at": "2026-10-03T10:00:03Z",
  "user_id": "user-demo-12",
  "booking_id": "booking-demo-88",
  "state_from": "PENDING",
  "state_to": "CONFIRMED",
  "transition_version": 3,
  "correlation_id": "request-demo-99"
}
~~~

Nhìn hai payload:

- Một cái xác nhận **màn hình được render**; một cái xác nhận **trạng thái booking thay đổi**.
- Thời điểm server xác nhận có thể **trước** lúc client render, nhưng mạng và clock có thể làm log đến sai thứ tự.
- Cùng booking_id giúp đối chiếu, nhưng **event_id phải khác** vì đó là **hai event khác nghĩa**.
- Cả hai không chứa số thẻ, địa chỉ, mật khẩu hoặc định danh cá nhân trực tiếp không cần thiết.

## 14. Event time, receive time và thời gian chốt báo cáo

Ba thời gian dễ bị trộn:

\[
t_{\mathrm{occurred}}=\text{thời điểm sự việc thật diễn ra},
\]

\[
t_{\mathrm{received}}=\text{thời điểm collector nhận được event},
\]

\[
t_{\mathrm{processed}}=\text{thời điểm warehouse/job xử lý}.
\]

Một click lúc **10:00** khi offline có thể tới collector lúc **11:30**. Gán click vào cohort lúc 11:30 thay vì thời điểm thao tác có thể làm lệch funnel và chiến dịch nếu user ở ranh giới ngày/tuần.

Tuy nhiên, **clock thiết bị có thể sai** hoặc bị chỉnh. Với client event, lưu cả timestamp thiết bị và receive time; kiểm tra skew, giới hạn thời gian bất hợp lý, server offset nếu có. Không coi client timestamp là nguồn đáng tin tuyệt đối cho giao dịch quan trọng.

Với business fact, ưu tiên timestamp được domain/ledger xác nhận. Khi phân tích **7 ngày từ assignment t0**, chỉ tính confirmed_at thuộc cửa sổ đã định, đồng thời chờ **watermark/source completeness** phù hợp. Sự kiện đến muộn không tự biến success thành zero.

### Quy tắc cửa sổ gợi ý

\[
\text{within7d}(i,b)=
\mathbb{1}\{t_{0,i}\le t_{\mathrm{confirmed},b}<t_{0,i}+7\ \text{ngày}\}.
\]

Khoảng **nửa mở** tránh đếm trùng khi ghép các cửa sổ liền nhau. Phải dùng cùng timezone và kiểu timestamp với định nghĩa nghiệp vụ đã chốt.

## 15. Retry, trùng event và idempotency không phải một vấn đề nhỏ

Ba hiện tượng khác nhau:

1. **Retry cùng occurrence:** app gửi một click, timeout rồi gửi lại **cùng event_id**. Đếm **một occurrence**.
2. **Hai hành động thật:** user click nút hai lần, event_id khác nhau. Đây có thể là **hai click** nhưng không nhất thiết là **hai booking**.
3. **Webhook/domain message được replay:** một transition CONFIRMED được chuyển qua queue hai lần. Canonical booking confirmed count phải **khử lặp theo event/business transition key**.

Đối với client analytics, dedup thường dựa vào **producer + event_id** ổn định. Không dedup chỉ bằng **user_id + event_name + ngày**, vì một người có thể click nhiều lần hợp lệ.

Đối với nghiệp vụ, phải có **idempotency key** của request và **unique business key** ở DB/state transition. Chống đúp ở collector không thay thế chống double-charge hay double-booking trong domain service.

Nếu event_id giống nhau nhưng payload lại **khác booking_id/user_id/ý nghĩa**, đó là **collision hoặc lỗi tracking**; không âm thầm giữ bản ghi đầu tiên. Cần đưa vào quarantine và điều tra.

## 16. Transactional outbox/CDC: giảm mất event khi dữ liệu nghiệp vụ commit

Một kiểu lỗi nguy hiểm:

1. Booking service commit trạng thái CONFIRMED thành công.
2. Ứng dụng server cố gửi event qua analytics broker.
3. Mạng hoặc broker lỗi; business state đã tồn tại nhưng analytics mất confirmed.

Gửi event trước commit cũng sai: event có thể tới kho rồi transaction rollback. **Transactional outbox** giúp ghi **business state và outbox message trong cùng transaction**, sau đó một publisher chuyển event sang broker.

~~~mermaid
flowchart TD
    A["Booking service xử lý transition"] --> B{"Business validation hợp lệ?"}
    B -->|"Không"| C["Không ghi booking_confirmed"]
    B -->|"Có"| D["Một transaction: state CONFIRMED + outbox row"]
    D --> E["Commit DB thành công"]
    E --> F["Outbox relay / CDC gửi broker"]
    F --> G["Consumer nhận; có thể retry"]
    G --> H["Dedup bằng event_id hoặc transition key"]
    H --> I["Canonical booking facts + quality checks"]
    I --> J["Analytics KPI và đối soát"]
~~~

Mô hình này **không tự bảo đảm exactly-once end-to-end**. Broker hoặc consumer vẫn có thể gửi/nhận lặp; phải thiết kế **idempotent consumer, immutable event ID, kiểm tra sequence/version, reconciliation và monitoring queue lag**. CDC có thể thay outbox trong một số kiến trúc nhưng cần hiểu sự khác biệt giữa **thay đổi bản ghi** và **business event** thực sự.

## 17. Identity: user, device, session và booking là bốn grain khác

Một người có thể:

- Tìm sản phẩm với **anonymous_id** trên web.
- Đăng nhập bằng **canonical_user_id**.
- Nhấn CTA bằng app trên thiết bị khác.
- Đặt nhiều booking trong một phiên.
- Xem lại màn hình thành công nhiều lần.

Để tính **conversion per assigned user**, cần một **canonical identity as-of** có quy tắc rõ, không đếm anonymous và logged-in user thành hai người. Nhưng cũng không được gộp hai cá nhân chỉ vì dùng chung thiết bị.

Các grain quan trọng:

| Grain | Khóa đúng | Câu hỏi |
| --- | --- | --- |
| Event occurrence | **producer + event_id** | Có bao nhiêu hành động/log hợp lệ? |
| Session | session_id theo contract | Có bao nhiêu phiên? |
| User | canonical_user_id as-of | Có bao nhiêu người duy nhất? |
| Booking | booking_id | Có bao nhiêu đơn? |
| State transition | booking_id + transition_version | Có bao nhiêu lần chuyển trạng thái hợp lệ? |
| Financial transaction | capture_id/refund_id | Có bao nhiêu khoản thanh toán/hoàn tiền? |

**Không ép mọi KPI về event count.** Nếu user B2 có hai booking CONFIRMED, **booking count tăng 2** nhưng binary user conversion vẫn **chỉ tăng 1** cho người đó.

## 18. Consent và giới hạn tính đầy đủ của client telemetry

Client analytics có thể không ghi một phần tương tác vì:

- Người dùng không chấp thuận mục đích analytics theo chính sách áp dụng.
- Browser extension hoặc môi trường mạng chặn analytics.
- App bị kết thúc trước khi queue gửi xong.
- SDK không hỗ trợ client version cũ.
- Một sự kiện chỉ được lấy mẫu (sampling) hoặc gửi trong chế độ debug.

Vì vậy, **client event vắng mặt không có nghĩa hành động không xảy ra**. Khi tính tỷ lệ exposure/click, cần định nghĩa population **có thể quan sát được**, trạng thái consent và giới hạn coverage.

Không giải quyết mất tracking bằng cách **vượt consent** hoặc đưa dữ liệu cá nhân nhạy cảm vào server event cho dễ truy vết. Event nghiệp vụ cần thiết cho cung cấp dịch vụ và event analytics phục vụ phân tích có **mục đích và căn cứ xử lý khác nhau**, phải tuân theo chính sách quyền riêng tư và pháp luật áp dụng.

Không nhúng email, số điện thoại, địa chỉ chính xác, token truy cập, chi tiết thẻ hay payload thanh toán nhạy cảm vào analytics chỉ để join. Dùng **ID nội bộ được bảo vệ, phân quyền, pseudonymization phù hợp và retention policy**.

## 19. Ví dụ xuyên suốt: 2.000 người được gán A/B

Thiết kế **hoàn toàn giả định**:

- **2.000 người** đủ điều kiện, randomize theo user: **1.000 A, 1.000 B**.
- t0 của cohort nằm trong **01–07/10/2026**.
- Outcome chính: **có ít nhất một booking confirmed hợp lệ trong 7 ngày từ t0**.
- Snapshot **22/10/2026**; giả định nguồn booking đã COMPLETE cho mọi user và đủ độ trễ xử lý.
- Client ghi cả **view/click** và sự kiện **booking_success_screen_viewed**.
- Booking service ghi **created/status transitions** bằng booking_id và transition key.

### Bảng nghiệp vụ từ server authoritative

| Nhánh | Assigned users | Booking CREATED | Booking CONFIRMED | CANCELLED | PENDING | Users ≥1 confirmed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | **1.000** | **230** | **190** | **30** | **10** | **180** |
| **B** | **1.000** | **270** | **230** | **30** | **10** | **210** |
| **Tổng** | **2.000** | **500** | **420** | **60** | **20** | **390** |

Trong bảng dựng này, CREATED được phân thành **một trạng thái cuối tại snapshot**: 420 confirmed, 60 cancelled, 20 pending; tổng **420+60+20=500**. Đây là một **snapshot trạng thái đơn giản**, không dùng nó để suy số transitions lịch sử nếu một booking đã từng confirmed rồi bị hủy. Trong hệ thống thật, **“ever confirmed within 7 days”** và **“currently confirmed at snapshot”** là hai metric khác nhau nếu status có thể đảo; cần chốt ngữ nghĩa và dùng history phù hợp.

**420 booking confirmed ≠ 390 người có confirmed**, vì có **30 booking confirmed lặp thêm trên những người đã có ít nhất một confirmed** (giả định A có 10 booking confirmed bổ sung, B có 20).

### Bảng UI telemetry của màn hình thành công

| Nhánh | Raw event records | Distinct event_id sau dedup | Distinct users xem màn hình |
| --- | ---: | ---: | ---: |
| **A** | **210** | **205** | **195** |
| **B** | **230** | **225** | **220** |
| **Tổng** | **440** | **430** | **415** |

Có **10 bản ghi gửi lại** cùng event_id (5 A, 5 B) nên raw 440 → 430 occurrences sau dedup. Có **15 lượt xem lại hợp lệ** trên những user đã có ít nhất một view nên 430 occurrences → 415 distinct users. Hai loại “trùng” này **không được xử lý như nhau**.

**Client view 415 users không phải backend confirmed 390 users.** Màn hình success có thể xuất hiện nhờ optimistic UI, trạng thái cache, hành trình khác hoặc bug; server confirmation có thể xảy ra mà user không thấy màn hình vì đóng app/mạng yếu.

## 20. KPI theo nguồn chuẩn: server confirmed user conversion

Primary estimand theo thiết kế là **ITT conversion trên mọi assigned users**, không phải phần trăm trên người nhìn thấy màn hình thành công:

\[
\widehat p_A=\frac{180}{1.000}=\mathbf{18,0\%},
\qquad
\widehat p_B=\frac{210}{1.000}=\mathbf{21,0\%}.
\]

\[
\boxed{
\widehat\Delta_{\mathrm{ITT}}
=21,0\%-18,0\%
=\mathbf{+3,0\ điểm\ phần\ trăm}.
}
\]

**Diễn giải thận trọng:** +3 đpt là chênh tỷ lệ theo assignment trong **bộ dữ liệu giả định**. Để gọi là tác động nhân quả của việc gán B, cần xác minh randomization, no interference phù hợp, completeness, identity và metric. Không kết luận chỉ từ một bảng số liệu.

Nếu tính theo **client success screen users**:

\[
\widehat p_{A,\mathrm{UI}}=\frac{195}{1.000}=19,5\%,
\]

\[
\widehat p_{B,\mathrm{UI}}=\frac{220}{1.000}=22,0\%,
\]

\[
\widehat\Delta_{\mathrm{UI}}=22,0\%-19,5\%
=\boxed{+2,5\ \mathrm{đpt}}.
\]

Hai uplift **không cùng metric**: +3,0 đpt đo user có booking confirmed chuẩn backend; +2,5 đpt đo user có UI success screen event. Nếu câu hỏi là **“bao nhiêu người có confirmed booking?”**, không lấy UI rate làm primary chỉ vì nó xuất hiện sớm hơn.

## 21. Đối chiếu user-level giữa client và server

Giả sử có thể join theo **canonical_user_id**, cùng cohort/time window và identity policy. Trong ví dụ:

| Nhánh | Confirmed users (server) | UI success users (client) | Có ở cả hai | Chỉ server | Chỉ client |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | **180** | **195** | **165** | **15** | **30** |
| **B** | **210** | **220** | **195** | **15** | **25** |
| **Tổng** | **390** | **415** | **360** | **30** | **55** |

Kiểm tra:

\[
\text{Server-only}=\text{Server users}-\text{Both}
=390-360=\boxed{30}.
\]

\[
\text{Client-only}=\text{Client users}-\text{Both}
=415-360=\boxed{55}.
\]

\[
\text{Union users}=360+30+55=\boxed{445}.
\]

**55 client-only không tự có nghĩa 55 booking giả.** Có thể do UI phản ánh một trạng thái chưa confirmed, event phát khác cửa sổ, sai identity, lỗi join hoặc sự cố backend. **30 server-only không tự có nghĩa 30 người không biết mình đã booking**; có thể do analytics consent, app crash, flow không mở màn hình ấy hoặc client log thiếu.

Đây là danh sách **đối tượng điều tra theo ID và thời gian**, không phải thống kê để lựa chọn “nguồn nào thắng”. Với KPI booking confirmed, backend state transition vẫn là canonical nếu đã được đối soát đúng.

## 22. Funnel event count và user funnel không thể trộn

Một bảng giám sát khác trong **cùng tình huống giả định**, nhưng với grain khác:

| Hành động | Count | Grain và lưu ý |
| --- | ---: | --- |
| User assigned | **2.000** | Distinct user |
| User có ít nhất một product_list_view | **1.820** | Distinct user theo client telemetry |
| product_list_view events | **1.900** | Event occurrences, có thể nhiều lần/user |
| User có ít nhất một booking_cta_click | **620** | Distinct user theo client |
| Raw click records | **700** | Gồm 20 replay records |
| Unique click event_id | **680** | Sau khử replay, có 60 click lặp **hợp lệ** trên cùng người |
| Booking CREATED | **500** | Distinct booking_id, server |
| Booking CONFIRMED | **420** | Distinct booking_id, server |
| User có ≥1 confirmed | **390** | Distinct user, server |

**Không được ghép các số thành funnel tuần tự tự động** nếu chưa chứng minh mỗi tập sau nằm trong tập trước. Một người có thể đặt từ deep link không có event product_list_view hoặc click được ghi nhận do consent/offline. Một user cũng có thể tạo nhiều booking.

Nếu xây **funnel user-level có thứ tự thời gian**, hãy:

1. Dùng một cohort/denominator và canonical identity chung.
2. Chốt event window và thứ tự bắt buộc.
3. Chỉ đếm **một lần mỗi người cho từng bước**.
4. Phân biệt không thấy event do **không xảy ra** với **không quan sát được**.
5. Không lấy conversion đã xác minh từ event mất một phần làm KPI chuẩn.

## 23. Python — kiểm tra số liệu tổng hợp và đối chiếu hai nguồn

Mã **tự chứa**, sử dụng pandas/NumPy, không cần file thật. Đây là code để học viên chạy trong môi trường của họ; **không thực thi trong giai đoạn biên soạn**.

~~~python
import numpy as np
import pandas as pd

summary = pd.DataFrame({
    "arm": ["A", "B"],
    "assigned_users": [1000, 1000],
    "booking_created": [230, 270],
    "booking_confirmed": [190, 230],
    "booking_cancelled": [30, 30],
    "booking_pending": [10, 10],
    "confirmed_users": [180, 210],
    "client_raw_events": [210, 230],
    "client_unique_events": [205, 225],
    "client_success_users": [195, 220],
    "both_users": [165, 195],
}).set_index("arm")

# Backend snapshot status phải đối soát đủ booking IDs.
assert (summary["booking_created"] == (
    summary["booking_confirmed"]
    + summary["booking_cancelled"]
    + summary["booking_pending"]
)).all()
assert (summary["confirmed_users"] <=
        summary["booking_confirmed"]).all()

summary["server_only_users"] = (
    summary["confirmed_users"] - summary["both_users"]
)
summary["client_only_users"] = (
    summary["client_success_users"] - summary["both_users"]
)
summary["client_replay_records"] = (
    summary["client_raw_events"]
    - summary["client_unique_events"]
)
summary["legitimate_repeat_views"] = (
    summary["client_unique_events"]
    - summary["client_success_users"]
)

assert summary["assigned_users"].sum() == 2000
assert summary["booking_created"].sum() == 500
assert summary["booking_confirmed"].sum() == 420
assert summary["confirmed_users"].sum() == 390
assert summary["client_raw_events"].sum() == 440
assert summary["client_unique_events"].sum() == 430
assert summary["client_success_users"].sum() == 415
assert summary["client_replay_records"].sum() == 10
assert summary["legitimate_repeat_views"].sum() == 15
assert summary["both_users"].sum() == 360
assert summary["server_only_users"].sum() == 30
assert summary["client_only_users"].sum() == 55

summary["server_conversion"] = (
    summary["confirmed_users"] / summary["assigned_users"]
)
summary["ui_success_rate"] = (
    summary["client_success_users"]
    / summary["assigned_users"]
)
server_diff = (
    summary.loc["B", "server_conversion"]
    - summary.loc["A", "server_conversion"]
)
client_diff = (
    summary.loc["B", "ui_success_rate"]
    - summary.loc["A", "ui_success_rate"]
)
assert np.isclose(server_diff, 0.03)
assert np.isclose(client_diff, 0.025)

print(summary.T)
print("Backend ITT difference (pp):", 100 * server_diff)
print("Client UI rate difference (pp):", 100 * client_diff)
~~~

**Cách đọc:** code kiểm tra phép số học **trên bảng tổng hợp**. Nó không chứng minh 390 user thật sự được gán một lần, mọi booking đúng cửa sổ hay không có missing source; các điều kiện đó phải được audit trên bảng gốc trước khi tin số đếm.

## 24. Python — minh họa retry, booking thật và hai nguồn không khớp

Ví dụ **micro riêng gồm sáu người**, hoàn toàn độc lập với dữ liệu 2.000 người. Nó có **năm raw UI records**, trong đó **hai bản ghi cùng event_id** do retry, và **năm booking** với các trạng thái khác nhau.

~~~python
import pandas as pd

assigned = pd.DataFrame({
    "user_id": ["A1", "A2", "B1", "B2", "B3", "B4"],
    "arm": ["A", "A", "B", "B", "B", "B"],
    "assigned_at": pd.to_datetime(
        ["2026-10-01T00:00:00Z"] * 6, utc=True
    ),
    "source_complete": [True] * 6,
})
assert assigned["user_id"].is_unique

client_raw = pd.DataFrame({
    "producer": ["app"] * 5,
    "event_id": ["EV1", "EV1", "EV2", "EV3", "EV4"],
    "user_id": ["A1", "A1", "A2", "B1", "B2"],
    "event_name": ["booking_success_screen_viewed"] * 5,
})

# Nếu một event_id có payload mâu thuẫn thì PHẢI điều tra.
by_key = client_raw.groupby(["producer", "event_id"])
assert by_key["user_id"].nunique().max() == 1
assert by_key["event_name"].nunique().max() == 1
client_dedup = client_raw.drop_duplicates(
    ["producer", "event_id"]
)
assert len(client_raw) == 5
assert len(client_dedup) == 4
assert client_dedup["user_id"].nunique() == 4

bookings = pd.DataFrame({
    "booking_id": ["BK1", "BK2", "BK3", "BK4", "BK5"],
    "user_id": ["A1", "B2", "B2", "B3", "B4"],
    "status_at_snapshot": [
        "CONFIRMED", "CONFIRMED", "CONFIRMED",
        "CANCELLED", "PENDING",
    ],
    "confirmed_at": pd.to_datetime(
        ["2026-10-03T10:00:00Z",
         "2026-10-03T11:00:00Z",
         "2026-10-04T11:00:00Z",
         None, None],
        utc=True
    ),
})
assert bookings["booking_id"].is_unique

# Source đã hoàn chỉnh; trong demo không có rollback
# CONFIRMED -> CANCELLED và không có confirmed ngoài cửa sổ.
joined = bookings.merge(
    assigned[["user_id", "assigned_at"]],
    on="user_id", how="inner", validate="many_to_one"
)
confirmed = joined.loc[
    joined["status_at_snapshot"].eq("CONFIRMED")
    & (joined["confirmed_at"] >= joined["assigned_at"])
    & (joined["confirmed_at"] <
       joined["assigned_at"] + pd.Timedelta(days=7))
].copy()
assert confirmed["booking_id"].nunique() == 3
assert confirmed["user_id"].nunique() == 2

confirmed_users = set(confirmed["user_id"])
client_users = set(client_dedup["user_id"])
assert confirmed_users == {"A1", "B2"}
assert client_users == {"A1", "A2", "B1", "B2"}
assert confirmed_users & client_users == {"A1", "B2"}
assert client_users - confirmed_users == {"A2", "B1"}
assert confirmed_users - client_users == set()

cohort = assigned.copy()
cohort["has_confirmed"] = cohort["user_id"].isin(
    confirmed_users
).astype(int)
rates = cohort.groupby("arm").agg(
    n_users=("user_id", "nunique"),
    confirmed_users=("has_confirmed", "sum"),
)
rates["rate"] = rates["confirmed_users"] / rates["n_users"]
assert rates.loc["A", "rate"] == 0.5
assert rates.loc["B", "rate"] == 0.25
print(rates)
print("Client-only users:", client_users - confirmed_users)
~~~

**Không cộng micro data A1–B4 vào bộ 2.000 user.** Trong micro demo, B2 có **hai booking** nhưng chỉ được tính **một confirmed user**. Client A2 và B1 có screen view nhưng không có confirmed booking chuẩn. Không thể tự kết luận UI của họ lỗi nếu chưa xem response, thời điểm và policy.

## 25. SQL — xây user-level confirmed từ nguồn booking chuẩn

Ví dụ dưới dùng cú pháp **PostgreSQL-style**, tên bảng là minh họa. Trước khi chạy ở warehouse thật, hãy xác minh schema, trạng thái nguồn, quyền truy cập và cơ chế booking status theo nghiệp vụ.

**Giả định của query:** bảng booking_confirmed_fact có một dòng cho **một booking_id được xác nhận hợp lệ**, với confirmed_at đáng tin cậy; đã xử lý replay, reversal/cancellation theo policy. Bảng experiment_assignments có **một dòng/user/experiment**; nếu không, phải sửa upstream thay vì dùng DISTINCT để che lỗi.

~~~sql
WITH cohort AS (
    SELECT
        user_id,
        arm,
        assigned_at,
        booking_source_complete
    FROM experiment_assignments
    WHERE experiment_id = 'recommendation-demo'
      AND eligible_at_assignment = TRUE
),
confirmed_in_window AS (
    SELECT DISTINCT
        a.user_id
    FROM cohort AS a
    JOIN booking_confirmed_fact AS b
      ON b.user_id = a.user_id
     AND b.confirmed_at >= a.assigned_at
     AND b.confirmed_at < a.assigned_at + INTERVAL '7 days'
    WHERE b.is_valid_confirmation = TRUE
),
one_user_one_outcome AS (
    SELECT
        a.user_id,
        a.arm,
        CASE
            WHEN a.booking_source_complete IS DISTINCT FROM TRUE THEN NULL
            WHEN c.user_id IS NOT NULL THEN 1
            ELSE 0
        END AS y
    FROM cohort AS a
    LEFT JOIN confirmed_in_window AS c
      ON c.user_id = a.user_id
)
SELECT
    arm,
    COUNT(*) AS n_assigned,
    COUNT(y) AS n_outcome_observed,
    COUNT(*) - COUNT(y) AS n_outcome_missing,
    SUM(y) AS n_confirmed_users_observed,
    AVG(CAST(y AS DOUBLE PRECISION)) AS observed_rate
FROM one_user_one_outcome
GROUP BY arm
ORDER BY arm;
~~~

**Gates trước khi gọi kết quả là ITT:** 

1. Chứng minh cohort có **unique user_id** và đúng experiment/randomization unit.
2. Đảm bảo **booking_source_complete** phản ánh đúng cửa sổ bảy ngày **cho từng user**; không tự coi NULL là COMPLETE.
3. Nếu **n_outcome_missing > 0**, observed_rate là complete-case rate, **chưa tự là ITT**.
4. Kiểm tra booking event có đủ nguồn, đúng window, đúng identity và không bị fanout qua join.
5. Xác định “confirmed” có là **ever confirmed trong cửa sổ** hay **trạng thái cuối tại snapshot**; truy vấn phải khớp metric contract.

Không dùng client success view làm bảng booking_confirmed_fact. Nó có vai trò **đối chiếu UI** riêng.

## 26. R base — kiểm tra cùng bảng 2.000 người

Khối R độc lập với Python, không cần file bên ngoài:

~~~r
tab <- data.frame(
  arm = c("A", "B"),
  assigned = c(1000L, 1000L),
  created = c(230L, 270L),
  confirmed_bookings = c(190L, 230L),
  cancelled = c(30L, 30L),
  pending = c(10L, 10L),
  confirmed_users = c(180L, 210L),
  client_raw = c(210L, 230L),
  client_unique_events = c(205L, 225L),
  client_users = c(195L, 220L),
  both_users = c(165L, 195L)
)

stopifnot(
  sum(tab$assigned) == 2000,
  sum(tab$created) == 500,
  all(tab$created ==
      tab$confirmed_bookings + tab$cancelled + tab$pending),
  sum(tab$confirmed_bookings) == 420,
  sum(tab$confirmed_users) == 390,
  sum(tab$client_raw) == 440,
  sum(tab$client_unique_events) == 430,
  sum(tab$client_users) == 415
)

tab$server_only <- tab$confirmed_users - tab$both_users
tab$client_only <- tab$client_users - tab$both_users
tab$retries <- tab$client_raw - tab$client_unique_events
tab$repeat_view_occurrences <- (
  tab$client_unique_events - tab$client_users
)

stopifnot(
  sum(tab$both_users) == 360,
  sum(tab$server_only) == 30,
  sum(tab$client_only) == 55,
  sum(tab$retries) == 10,
  sum(tab$repeat_view_occurrences) == 15
)

server_rate <- tab$confirmed_users / tab$assigned
client_rate <- tab$client_users / tab$assigned
itt_pp <- 100 * (server_rate[2] - server_rate[1])
ui_diff_pp <- 100 * (client_rate[2] - client_rate[1])
stopifnot(
  isTRUE(all.equal(server_rate, c(0.18, 0.21))),
  isTRUE(all.equal(client_rate, c(0.195, 0.22))),
  isTRUE(all.equal(itt_pp, 3.0)),
  isTRUE(all.equal(ui_diff_pp, 2.5))
)

print(tab)
print(c(backend_itt_pp = itt_pp,
        ui_screen_rate_diff_pp = ui_diff_pp))
~~~

**Cùng phép số học không tự chứng minh cùng nguồn đáng tin.** Python và R đối chiếu bảng dựng; ở thực tế phải kiểm tra lineage, source completeness, refund/status policy và consent/coverage trước khi diễn giải.

## 27. Chẩn đoán discrepancy: trước hết phải so đúng ngữ nghĩa

Khi client success count và server confirmed count lệch, hãy kiểm tra theo thứ tự:

1. **Có cùng metric không?** Screen render và business confirmation là hai fact khác nhau; chênh là bình thường.
2. **Có cùng grain không?** Raw event, distinct event_id, booking_id và distinct user khác nhau.
3. **Có cùng cửa sổ không?** UI ngày 08/10 có thể thuộc booking confirmed ngày 07/10; gắn đúng t0 và timezone.
4. **Có cùng identity policy không?** Anonymous→login, device reset, shared device, user merge as-of.
5. **Có cùng phạm vi không?** App/Web, region, feature flag, SDK version, consent category.
6. **Có duplicate không?** Retry cùng event_id, double tap thật, multiple booking thật.
7. **Có nguồn thiếu không?** Offline queue, ingestion delay, webhook lag, outbox relay backlog.
8. **Có thay đổi status không?** PENDING→CONFIRMED hoặc CONFIRMED→CANCELLED; dùng đúng policy snapshot/history.
9. **Có event đến ngoài cửa sổ không?** Timestamp occurred_at vs received_at, late attribution.
10. **Có lỗi triển khai không?** Optimistic success UI, success screen không render, double emission trên client và server.

Mỗi giả thuyết cần lấy **mẫu ID cụ thể và timeline** để xác minh, không chỉ so hai tổng số rồi tuyên bố một nguồn “sai”.

## 28. Kiểm thử instrumentation trước khi rollout

Một test matrix nên bao gồm:

| Test case | Client expected | Server expected | Điều cần xác minh |
| --- | --- | --- | --- |
| User thấy card và không click | Impression hợp lệ, không click | Có thể có response_sent | Không suy response_sent là impression |
| User click một lần, request success | Một click, request initiated | Request accepted, booking created theo policy | Khác semantic |
| User double tap | Hai click IDs nếu hai thao tác thật | **Một booking** nếu idempotency key cùng request | Không double-book |
| User offline rồi online | Một occurrence được retry cùng event_id | Business fact chỉ khi server thực nhận/xử lý | Không nhân event |
| App bị kill sau backend CONFIRMED | Có thể thiếu success screen | Booking confirmed vẫn tồn tại | UI count thấp hơn server |
| Optimistic UI hiện “thành công” rồi backend reject | Có thể có screen event | Không có booking confirmed | Client-only không phải confirmed |
| Booking PENDING quá lâu | UI có pending state | Chưa có booking_confirmed | Không emit confirmed từ created |
| Booking confirmed rồi hủy | UI nhiều trạng thái | Cần transition history | Định nghĩa ever-confirmed vs current |
| Payment webhook retry | UI có thể không đổi | Payment capture dedup theo transaction ID | Không double count tiền |
| Guest đăng nhập giữa hành trình | Anonymous→canonical mapping | Booking theo authenticated user | Không đếm hai người |
| Consent analytics từ chối | Không gửi analytics ngoài chính sách | Event nghiệp vụ cần thiết theo policy riêng | Tôn trọng privacy |
| App version cũ | Event schema/version phù hợp hoặc không hỗ trợ | Booking state vẫn authoritative | Data coverage warning |

**Nghiệm thu không chỉ là “event đã xuất hiện trong dashboard”**. Cần quan sát **payload, schema, ID, timestamp, số lần phát, mức độ đầy đủ và tác động lên KPI**, trong cả trường hợp thành công lẫn thất bại.

## 29. Data quality gates và quy tắc chấp nhận event

Một pipeline có thể áp các gate:

| Gate | Mục tiêu | Điều kiện FAIL ví dụ |
| --- | --- | --- |
| **Schema contract** | Event type có đúng required fields | booking_confirmed thiếu booking_id |
| **Producer allowlist** | Producer hợp lệ được phát event canonical | Client gửi booking_confirmed trong stream authoritative |
| **Event ID uniqueness** | Retry không làm nhân occurrence | Cùng event_id nhưng payload mâu thuẫn |
| **Business-key uniqueness** | Booking/capture không bị nhân | Cùng booking_id ghi hai created facts |
| **Timestamp order** | Event theo state transition hợp lệ | confirmed_at trước booking created không có giải thích |
| **State machine validation** | Chuyển trạng thái hợp lệ | PENDING→CONFIRMED lặp version |
| **Identity completeness** | Có mapping user phù hợp | Không ghép được user do key null |
| **Completeness/watermark** | Source đủ để báo KPI | Queue backlog lớn; cohort chưa mature |
| **Client coverage** | Phân tích exposure biết được mức quan sát | Một app version thiếu 40% impressions |
| **Reconciliation** | KPI thống nhất với nguồn nghiệp vụ | Booking count vượt authoritative DB |
| **Privacy** | Không ghi dữ liệu trái mục đích | Event chứa token hoặc card details |

Nên ghi số FAIL **theo event_name, producer, app_version, platform, thời gian và cohort**. Một tỉ lệ lỗi tổng nhỏ có thể che một bản phát hành ứng dụng bị mất tracking hoàn toàn.

## 30. Sampling, batching và chi phí telemetry

Một hệ thống lớn có thể cần sampling cho các event tần suất cao như scroll, hover hay performance trace. Nhưng sampling không được áp tùy tiện lên **booking_confirmed, payment_captured hoặc assignment** nếu chúng phục vụ KPI authoritative và kiểm toán.

Lựa chọn:

- **Client batching** giảm request và pin, nhưng tăng nguy cơ mất event khi app bị kill; cần queue, flush policy, retry và TTL.
- **Sampling** giảm chi phí event volume; cần ghi **sampling_probability và sampling_policy** nếu estimator sẽ hiệu chỉnh trọng số. Không dùng sample count thô như total thật.
- **Server tracing** có thể lấy mẫu request latency; business transaction ledger vẫn phải đầy đủ theo policy.
- **Aggregation at source** giảm số event, nhưng có thể mất khả năng dedup user-level và đối soát từng booking.
- **Event retention** nên đủ cho audit/backfill theo business requirement và privacy; không giữ vô hạn.

Nếu chỉ ghi 10% UI impressions nhưng ghi toàn bộ confirmed booking, không so raw 100 impressions với 500 bookings để tạo funnel. Phải nêu coverage và, nếu có phương pháp hiệu chỉnh, điều kiện sampling có được xác minh.

## 31. Experiment tracking: assignment và exposure phải là hai sự kiện

Trong A/B test, một người được gán B có thể **không nhìn thấy** feature B do rời trang sớm, version không hỗ trợ hoặc logging thiếu. Phân biệt:

- **experiment_assigned:** do hệ thống phân bổ phát, lưu experiment_id + canonical_unit + variant + assigned_at + allocation version.
- **experiment_exposed:** client ghi khi variant thực render theo điều kiện đã chốt; có event_id, exposed_at, rendered_variant.
- **primary outcome booking_confirmed:** backend authoritative với t0 và booking state history.

**ITT theo assignment** cần giữ người được randomize dù không có exposure. Không lọc chỉ những user đã có event exposed sau t0 rồi tuyên bố hiệu ứng ngẫu nhiên hóa nguyên trạng; exposure có thể do treatment hoặc hành vi quyết định (**post-treatment selection**).

Nếu screen event B bị mất nhiều hơn A, dashboard exposure có thể sai mà assignment service vẫn đúng. Ngược lại, không có SRM ở assignment cũng không loại trừ **cross-variant contamination** hoặc **spillover**.

## 32. Quy trình triển khai end-to-end cho một event mới

~~~mermaid
flowchart TD
    A["Business question và KPI cần trả lời"] --> B["Xác định fact: UI, request, domain, financial"]
    B --> C["Chọn canonical producer và owner"]
    C --> D["Thiết kế event contract, grain, ID và time"]
    D --> E["Kiểm tra privacy, consent, retention"]
    E --> F["Cài instrumentation client/server/outbox"]
    F --> G["Test happy path, failure, retry, offline và rollback"]
    G --> H["Đối soát với domain state và UI logs"]
    H --> I{"Quality gates đạt?"}
    I -->|"Không"| J["Sửa semantic, payload, state hoặc retry"]
    J --> G
    I -->|"Có"| K["Publish version, source-of-truth registry và dashboard"]
    K --> L["Monitor lag, duplicates, coverage, drift và reconciliation"]
    L --> M["Phân tích funnel/A-B/dự báo và khuyến nghị"]
~~~

Mục tiêu là có **dữ liệu đủ tin cậy để trả lời câu hỏi**, không phải càng nhiều event càng tốt. Một event không có owner, mục đích, consumer hoặc quy tắc đo lường rõ có thể tạo chi phí và nhầm lẫn cao hơn giá trị phân tích.

## 33. Mẫu tài liệu event contract bàn giao cho kỹ sư và analyst

| Thuộc tính | Định nghĩa mẫu |
| --- | --- |
| **Tên canonical** | booking_confirmed |
| **Mô tả** | Booking chuyển sang CONFIRMED theo domain policy và transition đã commit |
| **Không bao gồm** | Booking CREATED/PENDING, client success screen, payment authorization |
| **Canonical producer** | booking_service transactional outbox |
| **Owner** | Nhóm sở hữu booking domain |
| **Event ID** | UUID ổn định per transition; retry giữ nguyên |
| **Business key** | booking_id + transition_version |
| **Timestamp** | confirmed_at theo server/domain state |
| **User identity** | canonical_user_id theo mapping as-of |
| **Required fields** | event_id, schema_version, booking_id, user_id, confirmed_at, transition_version |
| **Optional fields** | market_id, listing_id, correlation_id, experiment context |
| **Dedup rule** | event_id/transition key; conflict đưa vào quarantine |
| **Ordering** | State machine xác nhận version hợp lệ |
| **Data contract** | Schema version, enum, nullable, compatibility và rollout |
| **Source completeness** | Outbox/CDC lag, reconciliation và watermark theo cohort |
| **Consumers** | Booking KPI, A/B analysis, guardrails, anomaly detection |
| **Privacy** | Không gửi payment secrets/PII thô, hạn chế quyền |
| **Acceptance** | Counts đối soát booking DB và test retry/offline/rollback |

Không nhúng một field “source_of_truth=true” vào bất kỳ event nào rồi coi vấn đề đã được giải quyết. Nguồn chuẩn phải có **quy trình vận hành, owner, lineage và reconciliation**, không chỉ là nhãn.

## 34. Mẫu báo cáo đối chiếu cho stakeholder

| Chỉ tiêu | A | B | Tổng / kết luận |
| --- | ---: | ---: | --- |
| Assigned users | **1.000** | **1.000** | **2.000** |
| Booking CREATED | 230 | 270 | 500 booking IDs |
| Booking CONFIRMED | 190 | 230 | **420 booking IDs** |
| Users có ≥1 confirmed | **180** | **210** | **390 users** |
| Canonical confirmed/user rate | **18%** | **21%** | **B−A = +3,0 đpt** |
| Users có success screen | **195** | **220** | **415 users**, UI metric khác |
| Success screen rate | 19,5% | 22,0% | B−A = +2,5 đpt |
| Client raw → unique events | 210→205 | 230→225 | **10 replay records** |
| Backend-only confirmed users | 15 | 15 | **30** cần điều tra coverage/flow |
| Client-only success screen users | 30 | 25 | **55** cần điều tra semantic/identity |
| Source canonical KPI | Booking domain state | Booking domain state | Không cộng UI vào server |
| Ràng buộc | Dữ liệu giả định, assumed COMPLETE | Dữ liệu giả định | Chưa đủ bằng chứng causal để rollout |

**Đoạn readout mẫu:**

> “Trong dữ liệu giả định, 2.000 user được phân nhóm A/B, hệ thống booking ghi 420 booking confirmed thuộc 390 user. Theo nguồn chuẩn domain, tỷ lệ user có confirmed là 18% ở A và 21% ở B, chênh +3,0 điểm phần trăm. Client báo 415 user có màn hình thành công, không đồng nghĩa có 415 user có booking confirmed. Đối chiếu user-level cho thấy 30 user chỉ có confirmed server và 55 user chỉ có success screen client; cần điều tra ID, thời gian, trạng thái và coverage trước khi kết luận nguyên nhân. Quyết định rollout còn cần xác minh thiết kế thử nghiệm, chất lượng đo lường và độ bất định.”

## 35. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mọi event server đều được xem là chính xác hơn client | Mất dữ liệu về UI render/click | Chọn nguồn theo fact, không theo nhãn server |
| Dùng client success view làm booking confirmed | Đếm optimistic UI, refresh, retry | Confirmed từ domain state/ledger |
| Client và server cùng phát booking_created | Đếm đôi hoặc semantic mismatch | Một canonical producer, nguồn phụ tên khác |
| Gọi HTTP 202 là booking confirmed | Đồng nhất request accepted với domain state | Phát theo confirmed transition thực |
| Gửi event trước transaction commit | Event tồn tại dù rollback | Transactional outbox/state transition |
| Tin outbox bảo đảm exactly-once end-to-end | Replay vẫn có thể trùng | Idempotent consumer và reconciliation |
| Drop duplicate theo user_id + event_name + ngày | Xóa thao tác hợp lệ lặp lại | Stable event_id + business key |
| Dedup hai payload mâu thuẫn cùng event_id | Che collision/logging bug | Quarantine và điều tra |
| Lấy COUNT event làm số unique users | Phóng đại conversion | COUNT DISTINCT đúng grain |
| Đổi timestamp nhận thành timestamp xảy ra | Sai attribution/cohort | Lưu occurred_at, received_at và skew |
| Không xử lý offline queue | Client events bị mất hoặc đến muộn | Flush, retry với stable ID, watermark |
| Đồng nhất không có client event với người không thực hiện | Coverage bias | Báo missing/consent, không tự gán zero |
| Dùng INNER JOIN booking làm denominator | Mất user không booking | LEFT JOIN từ assigned/eligible cohort |
| Lọc chỉ exposed để tính ITT | Post-treatment selection | ITT theo assignment |
| Dùng payment authorization làm settled revenue | Financial metric sai | Ledger/capture/settlement policy |
| Không phiên bản hóa event schema | Analytics gãy sau release | Schema contract + compatibility tests |
| Thiếu owner/source_ref | Không biết ai xác minh fact | Registry, lineage, SLA, QA |
| Gửi PII và payment secret để dễ join | Rủi ro privacy/security | ID nội bộ, hạn chế purpose/access |
| Gộp App/Web chưa kiểm tra mapping | User bị đếm hai lần | Canonical identity as-of |
| Chỉ đối chiếu tổng, không lấy mẫu ID khác biệt | Không truy được root cause | Anti-join theo user/booking/timestamp |

## 36. Bài tập thực hành độc lập

### Dữ liệu tình huống

Một thử nghiệm **giả định độc lập** dùng tính năng gợi ý khác, có **1.600 user đã được gán**: 800 A, 800 B. Tất cả user có outcome window bảy ngày trưởng thành và nguồn booking **giả định COMPLETE**. Client gửi một sự kiện booking_success_screen_viewed; backend booking state là canonical source của confirmed.

| Chỉ số | A | B |
| --- | ---: | ---: |
| Assigned users | **800** | **800** |
| Booking CREATED | **180** | **220** |
| Booking CONFIRMED | **150** | **180** |
| Booking CANCELLED | **20** | **30** |
| Booking PENDING | **10** | **10** |
| Users có ≥1 confirmed backend | **140** | **160** |
| UI success unique users | **148** | **178** |
| Users có ở cả server confirmed và UI success | **130** | **150** |
| Client raw success events | **160** | **190** |
| Distinct client event_id | **155** | **185** |

**Không trộn** số của bài tập 1.600 người với ví dụ 2.000 người ở trên.

### Câu hỏi

1. Tính tổng số booking CREATED, CONFIRMED, CANCELLED, PENDING; kiểm tra trạng thái có đối soát theo từng nhánh không.
2. Tính tỷ lệ confirmed users theo assigned A/B và **ITT difference B−A** bằng điểm phần trăm.
3. Tính tỷ lệ success screen users ở A/B và chênh UI rate. Vì sao khác KPI canonical?
4. Tính số **server-only**, **client-only**, **both** và **union unique users** theo từng nhánh và tổng.
5. Có bao nhiêu client event records là **retry duplicate**? Bao nhiêu occurrences là **view lặp hợp lệ trên cùng người** theo số gộp?
6. Nếu app hiển thị “Đặt thành công” trước khi backend xác nhận và request bị reject, sự kiện nào nên được ghi từ client, sự kiện nào **không** được phát từ backend?
7. Chọn nguồn canonical cho (a) card đã render; (b) booking created; (c) payment settled; (d) experiment assignment; (e) client JavaScript error.
8. Nếu 50 user B thiếu client telemetry vì consent hoặc app cũ, có nên loại họ khỏi mẫu số ITT không? Giải thích.
9. Đề xuất **năm kiểm tra quality gate** và các khóa/timestamp cần để điều tra những user chỉ xuất hiện ở một nguồn.
10. Nêu các giả định bổ sung cần xác minh trước khi coi **chênh ITT** là ước lượng nhân quả đáng tin.

## 37. Tự đối chiếu bài tập

### 1. Đối soát booking status

A: \(150+20+10=\mathbf{180}\). B: \(180+30+10=\mathbf{220}\).

Tổng CREATED \(180+220=\boxed{400}\), CONFIRMED \(150+180=\boxed{330}\), CANCELLED \(20+30=\boxed{50}\), PENDING \(10+10=\boxed{20}\); \(330+50+20=\mathbf{400}\). Đây là snapshot trạng thái theo policy **giả định**, không phải count transitions lịch sử.

### 2. ITT confirmed user conversion

\[
p_A=\frac{140}{800}=\mathbf{17,5\%},\qquad
p_B=\frac{160}{800}=\mathbf{20,0\%}.
\]

\[
\boxed{\Delta_{\mathrm{ITT}}=20,0\%-17,5\%
=\mathbf{+2,5\ điểm\ phần\ trăm}.}
\]

**330 booking confirmed không phải 330 confirmed users**; chỉ có **300 user** vì một số người có nhiều booking.

### 3. UI rate

\[
p_{A,\mathrm{UI}}=\frac{148}{800}=\mathbf{18,5\%},
\qquad
p_{B,\mathrm{UI}}=\frac{178}{800}=\mathbf{22,25\%}.
\]

\[
\boxed{\Delta_{\mathrm{UI}}=22,25\%-18,5\%
=\mathbf{+3,75\ \mathrm{đpt}}.}
\]

UI success screen và backend confirmed **khác semantic**, nên +3,75 đpt không thay thế primary confirmed ITT +2,5 đpt.

### 4. Đối chiếu user-level

| Nhánh | Both | Server-only | Client-only | Union |
| --- | ---: | ---: | ---: | ---: |
| A | **130** | \(140-130=\mathbf{10}\) | \(148-130=\mathbf{18}\) | **158** |
| B | **150** | \(160-150=\mathbf{10}\) | \(178-150=\mathbf{28}\) | **188** |
| **Tổng** | **280** | **20** | **46** | **346** |

Union A \(=140+148-130=158\); B \(=160+178-150=188\). Không được cộng server 300 và client 326 thành 626 người độc lập vì có 280 người giao nhau.

### 5. Retry và view lặp hợp lệ

Raw success screen event records \(=160+190=\mathbf{350}\).

Distinct event_ids \(=155+185=\mathbf{340}\). Có **10 retry records** trùng event_id.

Distinct users có UI success \(=148+178=\mathbf{326}\). Giả sử event_id hợp lệ đại diện một occurrence, có \(340-326=\boxed{14}\) **view occurrences bổ sung trên những user đã có ít nhất một view**, không được xóa như retry.

### 6. Client optimistic UI

Client có thể ghi **booking_success_screen_viewed** nếu màn hình thật sự render, nhưng nên audit vì sao UI gọi là “thành công” trước backend decision; có thể cần một event **booking_pending_screen_viewed** thay cho success screen. Backend **không phát booking_confirmed** nếu transition chưa được xác minh. Nếu request bị reject, server phát request_rejected theo contract.

### 7. Chọn nguồn canonical

- Card rendered → **client** theo visibility/render contract.
- Booking created → **booking domain service/database/outbox** sau commit.
- Payment settled → **financial/payment ledger đã đối soát**.
- Experiment assigned → **hệ thống randomization/assignment** theo đúng unit.
- Client JavaScript error → **client error telemetry**; server 5xx là metric khác.

### 8. Thiếu client telemetry

**Không.** Nếu ITT được định nghĩa trên **mọi user đã randomize** và backend outcome COMPLETE, những người thiếu UI telemetry vẫn giữ trong denominator. Lọc theo client exposure có thể chọn mẫu hậu treatment và làm mất tính ngẫu nhiên. Với phân tích exposure/click, phải báo **coverage/missingness** và không tự quy không có event thành không thấy.

### 9. Quality gates

Ít nhất: unique assignment per canonical user, stable event_id dedup, booking_id/transition version uniqueness, timestamp và cohort window, source completeness, identity mapping, app version/consent coverage, schema version, verified state machine và đối soát số booking với domain DB. Để điều tra client-only/server-only cần **user_id, event_id, booking_id, occurred_at, received_at, producer, status và correlation_id**, cùng lịch sử mapping ID.

### 10. Điều kiện cho diễn giải nhân quả

Cần randomization có hiệu lực, đúng eligibility trước treatment, assignment ổn định, không có interference đáng kể theo thiết kế, outcome booking confirmed được đo đầy đủ và nhất quán, không lọc hậu treatment, đúng cửa sổ và xử lý uncertainty phù hợp với đơn vị randomization. **Không suy ngay tác động thật chỉ từ bảng số liệu dựng**.

## 38. Checklist trước khi công bố nguồn chuẩn event tracking

- [ ] Business question và metric/estimand đã được chốt; không chọn source vì số đẹp hơn.
- [ ] Có định nghĩa rõ **fact**: UI render, click, request accepted, created, confirmed, payment captured.
- [ ] Mỗi event có **canonical producer** và owner; không phát hai event canonical cùng tên từ client/server.
- [ ] Client view/exposure có visibility/render criteria; không suy server served là human viewed.
- [ ] Domain event được ghi sau **state transition hợp lệ và commit**.
- [ ] Financial event được đối soát ledger và không nhầm authorization/capture/settlement.
- [ ] Event contract có schema_version, event_id, timestamp, producer và grain.
- [ ] Có unique business keys và idempotency policy cho request và transition.
- [ ] Retry giữ **cùng event_id** cho một occurrence; double click hợp lệ có ID riêng.
- [ ] Payload collision cùng event_id được quarantine, không bỏ qua.
- [ ] Có xử lý event-time, receive-time, clock skew, late arrivals và watermark.
- [ ] Đã thử app offline, retry, kill, deep link, cross-device, guest→login và app version cũ.
- [ ] Identity mapping canonical được version hóa theo thời gian và có tránh overmerge/fragmentation.
- [ ] Consent, privacy, PII, token, payment secret và retention được kiểm soát.
- [ ] Có outbox/CDC hoặc biện pháp phù hợp tránh “commit thành công nhưng event mất”.
- [ ] Consumer có idempotent processing; không tuyên bố exactly-once nếu chưa chứng minh.
- [ ] Source completeness được đo theo đúng cohort/window, không gán missing outcome=0.
- [ ] Đã phân biệt event count, booking count, distinct user count và transition count.
- [ ] Có LEFT JOIN từ assigned cohort nếu KPI là user-level ITT, không lọc theo click/exposure hậu treatment.
- [ ] Có ma trận client-only, server-only và both theo ID/timestamp với cảnh báo semantic.
- [ ] Có giám sát duplicate rate, lag, schema violation, client coverage và mismatch theo platform.
- [ ] Phân tích funnel có điều kiện thứ tự, cohort và coverage, không ghép những mẫu số khác nhau.
- [ ] Có bảng hợp đồng nguồn chuẩn, owner, SLA, lineage và phương thức reconciliation.
- [ ] Các quyết định A/B, forecast hoặc phân khúc dùng đúng nguồn KPI và báo uncertainty.
- [ ] Tài liệu, version, test cases, snapshot và người phê duyệt đã được lưu để tái lập.

**Ghi nhớ:** Câu hỏi đúng không phải **“nên track ở app hay server?”** theo thói quen công nghệ, mà là **“điều gì thật sự cần được chứng minh, hệ thống nào có thẩm quyền quan sát điều đó và dữ liệu nào có thể được kiểm chứng?”**. **Client** giúp hiểu UI thực tế và hành vi; **server/domain** xác nhận nghiệp vụ; **ledger** xác nhận tài chính. Giữ từng fact đúng tên và grain, xử lý retry, identity, timestamp, privacy và completeness, rồi mới kết hợp nguồn để khám phá funnel, đo A/B test và đưa ra khuyến nghị kinh doanh có căn cứ.
