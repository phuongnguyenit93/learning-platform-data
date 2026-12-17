# Quản lý thông báo, phê duyệt và kế hoạch di chuyển consumer

## Mục tiêu học tập

Trong một hệ thống dữ liệu, thay đổi schema hay ý nghĩa của trường dữ liệu có thể làm hỏng dashboard, mô hình dbt, ứng dụng phân tích hoặc job Spark dù pipeline của bên cung cấp (*producer*) vẫn chạy thành công. **Data contract (hợp đồng dữ liệu)** giúp producer và các bên sử dụng (*consumer*) thống nhất giao diện dữ liệu, kỳ vọng chất lượng, cách thay đổi và trách nhiệm khi xảy ra sự cố.

Bài này thuộc chương **Hợp đồng dữ liệu** của module **DATA_ENGINEERING**, nơi người học thiết kế kho dữ liệu/lakehouse, xây dựng pipeline theo lô và thời gian thực, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và vận hành với dbt, Spark cùng công cụ DataOps. Trọng tâm ở đây là **quản lý thay đổi giữa các nhóm**: ai cần biết, ai có quyền phê duyệt, bằng chứng nào cho phép phát hành và khi nào có thể ngừng hỗ trợ phiên bản cũ.

Sau bài học, người học có thể:

1. Lập danh sách consumer bị ảnh hưởng và phân biệt **đã gửi thông báo**, **đã xác nhận nhận thông tin**, **đã phê duyệt** và **đã chuyển đổi xong**.
2. Thiết kế quy trình yêu cầu thay đổi, đánh giá tác động, phê duyệt, phát hành, theo dõi di chuyển và ngừng hỗ trợ.
3. Soạn thông báo thay đổi có đủ nội dung kỹ thuật, thời hạn, phương án hỗ trợ và kênh phản hồi.
4. Lập kế hoạch **expand → migrate → contract** cho dữ liệu trong warehouse/lakehouse cũng như các luồng thời gian thực.
5. Xác định bằng chứng nghiệm thu, điều kiện chặn phát hành, điều kiện rollback và chỉ số giám sát sau thay đổi.

## 1. Vì sao hợp đồng dữ liệu cần một quy trình thay đổi?

Giả sử producer xuất bảng `prod.analytics.orders_v1` với các cột:

| Cột | Kiểu minh họa | Ý nghĩa |
| --- | --- | --- |
| `order_id` | STRING, không NULL | Định danh đơn hàng duy nhất |
| `customer_id` | STRING, không NULL | Định danh người mua |
| `order_total` | DECIMAL(18,2), không NULL | Tổng tiền theo đơn vị tiền tệ đã công bố |
| `updated_at` | TIMESTAMP, không NULL | Thời điểm bản ghi được cập nhật |

Đội producer muốn đổi tên `customer_id` thành `buyer_id` và công bố bảng mới `prod.analytics.orders_v2`. Dù hai cột có cùng ý nghĩa nghiệp vụ, truy vấn `SELECT customer_id FROM prod.analytics.orders_v2` sẽ lỗi nếu cột cũ không còn. Trong hệ thống thật, một consumer có thể nằm trong mô hình dbt downstream, dashboard BI, chương trình Spark chạy hằng đêm hoặc luồng Structured Streaming đang đọc thay đổi liên tục.

**Vấn đề không dừng ở việc version schema.** Producer cần biết ai dùng dữ liệu, báo trước đủ sớm, thống nhất thời hạn với các bên, ghi nhận chấp thuận, giữ đường chuyển đổi an toàn và chỉ ngừng phiên bản cũ khi có bằng chứng consumer đã sẵn sàng.

Một data contract thường bao gồm định danh dataset, schema và ý nghĩa trường, khóa, quy tắc chất lượng, độ tươi (*freshness*), trách nhiệm sở hữu, yêu cầu truy cập, phiên bản và chính sách thay đổi. Một kiểm tra schema tự động chỉ kiểm chứng được một phần hợp đồng: thay đổi ý nghĩa `order_total` từ “đã gồm thuế” sang “chưa gồm thuế” có thể làm sai báo cáo mà không đổi kiểu dữ liệu.

### 1.1. Phân biệt bốn trạng thái dễ bị nhầm

| Trạng thái | Bằng chứng tối thiểu | Không có nghĩa là |
| --- | --- | --- |
| **Notified – Đã thông báo** | Gửi thành công tới đầu mối/kênh đã đăng ký; lưu thông báo và thời điểm | Người nhận đã đọc |
| **Acknowledged – Đã xác nhận** | Consumer xác nhận đã nhận, đã hiểu và có/không bị tác động | Consumer đồng ý phát hành hoặc đã di chuyển |
| **Approved – Đã phê duyệt** | Người có thẩm quyền quyết định cho phép thực hiện một bước cụ thể, với các điều kiện kèm theo | Mọi consumer đã hoàn tất triển khai |
| **Migrated/Verified – Đã di chuyển/kiểm chứng** | Đã chuyển sang giao diện mới; có log, test, đối soát hoặc chứng cứ vận hành | Producer được xóa phiên bản cũ ngay lập tức |

Không suy luận **im lặng = đồng ý**. Một quy trình có thể cho phép miễn trừ hoặc chấp nhận rủi ro có thời hạn, nhưng quyết định đó phải do chủ thể được ủy quyền đưa ra và được lưu vết.

## 2. Xác định phạm vi ảnh hưởng và danh sách consumer

Trước khi gửi thông báo, cần xây **consumer registry**: danh bạ các consumer đang hoặc dự định đọc dataset, đầu mối liên hệ, mức độ quan trọng và cách kiểm chứng khi chuyển đổi. Registry nên nối với lineage và quan sát runtime:

- **dbt:** `ref()`, `source()`, `exposures`, `manifest.json` cho biết mô hình/báo cáo nào phụ thuộc dữ liệu.
- **Warehouse query history:** cho biết tài khoản và truy vấn thực tế đã đọc bảng trong khoảng thời gian quan sát.
- **Spark/OpenLineage và log điều phối:** cho thấy job, run và input dataset, kể cả pipeline batch/streaming.
- **Catalog, BI, chủ sở hữu sản phẩm, đội ứng dụng:** bổ sung dashboard, API, consumer thủ công hoặc job không để lại metadata đủ tốt.

Lineage hữu ích để **tìm ứng viên consumer**; chưa đủ để xác nhận danh sách hoàn chỉnh. Một service account có thể đại diện nhiều ứng dụng. Có consumer chỉ chạy theo quý nên không có truy vấn trong vài tuần gần đây. Một dashboard có thể phụ thuộc gián tiếp qua mô hình trung gian. Vì vậy registry cần có cả chủ sở hữu chịu trách nhiệm xác nhận.

Ví dụ danh sách **giả định** cho `orders_v1`:

| Consumer | Kiểu đọc | Mức tác động | Owner | Bằng chứng xác nhận chuyển đổi |
| --- | --- | --- | --- | --- |
| `dbt.fct_customer_sales` | Batch mỗi ngày | Cao | Nhóm Analytics | dbt CI/build thành công, kết quả đối soát đạt |
| `bi.sales_dashboard` | Đọc mô hình dbt downstream | Trung bình | Nhóm BI | Dashboard dùng kết quả mới, số liệu và lịch refresh đạt |
| `spark.risk_scoring` | Streaming từ luồng thay đổi dữ liệu được hỗ trợ | Rất cao | Nhóm Risk | Chạy song song, theo dõi lag, kiểm tra checkpoint/state, đối soát output |

Mỗi dòng cần thêm liên kết ticket, môi trường, phiên bản hiện tại, deadline, tình trạng acknowledgment, người duyệt, trạng thái migration và bằng chứng. **Owner của consumer khác owner của dataset.** Nếu một consumer chưa có chủ sở hữu rõ ràng, phải mở việc xác minh; không được tự đánh dấu “không bị ảnh hưởng”.

### 2.1. Xây đồ thị tác động đúng mức chi tiết

```mermaid
flowchart LR
    P["Producer: orders_v1"] --> M["dbt: fct_customer_sales"]
    M --> B["BI: sales_dashboard"]
    P --> S["Spark: risk_scoring"]
    N["Đề xuất orders_v2"] --> I["Impact assessment"]
    I -. đối chiếu .-> M
    I -. đối chiếu .-> B
    I -. đối chiếu .-> S
```

Nếu chỉ thông báo cho consumer trực tiếp của bảng, nhóm BI có thể bị bỏ sót, dù dashboard không đọc `orders_v1` trực tiếp. Hãy đi qua downstream lineage tới **consumer cuối** rồi kiểm tra với owner. Đồng thời phân biệt *phụ thuộc đã khai báo* và *truy cập thực tế*: mức độ bao phủ của log/metadata phải được ghi nhận trong quyết định.

## 3. Phân loại thay đổi trước khi gửi phê duyệt

Đánh giá tác động ít nhất ở sáu chiều: **cấu trúc**, **ý nghĩa nghiệp vụ**, **chất lượng**, **thời gian/cadence**, **bảo mật/quyền truy cập** và **giao thức/địa chỉ truy cập**.

| Thay đổi | Rủi ro thường gặp | Việc cần kiểm tra |
| --- | --- | --- |
| Thêm cột tùy chọn | Reader dùng `SELECT *`, schema đóng hoặc serialization không cho field lạ vẫn có thể lỗi | Quy tắc tương thích cụ thể của định dạng/engine |
| Xóa hoặc đổi tên cột | Truy vấn cũ lỗi, mapping downstream thay đổi | Liệt kê consumer dùng cột đó, chuẩn bị alias/adapter hoặc phiên bản mới |
| Đổi kiểu, precision, timezone | Cast sai, tràn số, lệch thời điểm | So sánh dữ liệu và khả năng đọc của consumer |
| Đổi nullability hoặc khóa | Logic join, dedup và kiểm tra chất lượng sai | Kiểm thử dữ liệu lịch sử, trường hợp rỗng và trùng khóa |
| Đổi định nghĩa chỉ số | Số liệu lệch âm thầm dù schema không đổi | Phê duyệt của owner nghiệp vụ, đối soát theo định nghĩa mới |
| Đổi freshness, SLA, partition, lịch batch | Job downstream bị trễ hoặc bỏ dữ liệu | Lịch điều phối, watermark, retry, kỳ vọng SLA |
| Đổi topic/path/bảng, quyền truy cập | Consumer không tìm được nguồn hoặc bị từ chối đọc | Namespace, credential, phân quyền, phương thức cutover |
| Thêm PII, thay phân loại dữ liệu | Vi phạm quyền sử dụng hoặc lưu giữ | Rà soát security/privacy và chính sách retention |

Một thay đổi *non-breaking* chỉ đúng **theo hợp đồng và giao thức đang dùng**. Chẳng hạn, “thêm field tùy chọn” thường dễ thích nghi với consumer schema mở, nhưng có thể breaking với reader yêu cầu đúng tập cột. Tương thích ngược/tiến trong Avro, Protobuf, JSON, bảng SQL hay schema registry có quy tắc khác nhau; phải chạy kiểm thử theo hệ thống thực tế. Semantic versioning (nếu nhóm chọn sử dụng) giúp truyền thông phạm vi thay đổi, **không thay thế kiểm tra compatibility**.

Phân loại vận hành có thể dùng:

- **Mức thấp:** không đổi giao diện hoặc có bằng chứng tất cả consumer hỗ trợ thay đổi.
- **Mức trung bình:** có điều chỉnh consumer nhưng có adapter, thời gian hỗ trợ song song và khả năng rollback.
- **Mức cao/nghiêm trọng:** xóa field, thay nghĩa chỉ số, giảm SLA, đổi quyền dữ liệu, hoặc ảnh hưởng consumer trọng yếu/chạy liên tục.

Quy tắc phải gắn với *tác động thực tế*, không chỉ loại diff. Một field thêm mới chứa dữ liệu nhạy cảm có thể phải qua phê duyệt bảo mật dù schema parser xem đây là thay đổi tương thích.

## 4. Quy trình thay đổi từ đề xuất đến ngừng phiên bản cũ

Một quy trình dễ kiểm soát gồm các cổng (*gates*) có đầu ra rõ ràng:

```mermaid
flowchart TD
    A["Draft: đề xuất thay đổi"] --> B["Impact assessed: xác định consumer"]
    B --> C["Notified: gửi thông báo & ghi ACK"]
    C --> D{"Approval gate"}
    D -- Bị từ chối / thiếu bằng chứng --> R["Sửa đề xuất, hoãn hoặc xin quyết định ngoại lệ"]
    R --> B
    D -- Được phê duyệt có điều kiện --> E["Publish new version: triển khai song song"]
    E --> F["Migrating: consumer chuyển đổi"]
    F --> G{"Verification gate"}
    G -- Chưa đạt --> F
    G -- Đạt --> H["Deprecation: thông báo ngừng hỗ trợ"]
    H --> J{"Retirement gate"}
    J -- Còn consumer chặn --> F
    J -- Đủ điều kiện --> K["Retired: ngừng phiên bản cũ"]
```

Đây là quy trình tham khảo; đội DataOps có thể đặt tên trạng thái khác, nhưng cần tách ít nhất **phê duyệt bản phát hành mới** và **phê duyệt gỡ bản cũ**. Có thể phát hành phiên bản mới an toàn khi vẫn giữ phiên bản cũ; không vì thế mà được phép xóa bản cũ khi consumer chưa di chuyển.

### 4.1. Mẫu change request

Một yêu cầu thay đổi nên có:

| Nhóm thông tin | Nội dung bắt buộc |
| --- | --- |
| Định danh | Change ID, dataset/contract ID, phiên bản trước–sau, môi trường |
| Người phụ trách | Producer owner, reviewer kỹ thuật, owner nghiệp vụ, người quyết định cuối |
| Lý do | Mục tiêu thay đổi, lợi ích và phạm vi loại trừ |
| Mô tả | Schema/semantic/SLA/privacy diff, ví dụ dữ liệu trước–sau |
| Tác động | Consumer trực tiếp/gián tiếp, mức độ rủi ro, các đầu mối chưa xác minh |
| Kế hoạch | Thời điểm thông báo, publish, hỗ trợ song song, hạn migrate, deprecate, retire |
| Kiểm thử | Compatibility test, data quality, đối soát, hiệu năng, quyền truy cập |
| Rủi ro | Giới hạn coverage, khả năng mất dữ liệu, ảnh hưởng chi phí/độ trễ |
| An toàn | Kế hoạch rollback, owner trực vận hành, tiêu chí dừng |
| Quyết định | Reviewer, thời điểm, quyết định, điều kiện, bằng chứng và ngoại lệ |

Ghi trạng thái vào ticket/contract registry có liên kết đến bản sửa contract trong Git. Không chỉ trao đổi qua chat rồi mất dấu quyết định; audit cần biết **ai duyệt phiên bản nào với bằng chứng nào**.

## 5. Quản lý thông báo cho consumer

### 5.1. Thông báo có thể hành động được

Một thông báo tốt trả lời rõ:

1. **Điều gì thay đổi?** Địa chỉ dataset/contract, field, semantics hoặc SLA trước và sau; thay đổi có breaking hay không.
2. **Ai bị ảnh hưởng?** Danh sách consumer dự kiến và cách tự xác định mức độ sử dụng.
3. **Mốc nào cần nhớ?** Ngày publish bản mới, thời hạn phản hồi/ACK, deadline migration, thời điểm retire sớm nhất. Nêu múi giờ.
4. **Consumer phải làm gì?** Sửa SQL/dbt/Spark config ở đâu; điều kiện hoàn tất và kênh gửi evidence.
5. **Ai hỗ trợ và xử lý sự cố?** Owner, ticket, runbook, lịch hỗ trợ, đường escalation.
6. **Rollback ra sao?** Phiên bản cũ duy trì đến khi nào, giới hạn đồng bộ và tác động nếu chuyển lại.

Ví dụ thông báo **giả định**, dùng mốc tương đối để áp dụng cho nhiều dự án:

> **[Action required] Contract orders chuyển từ v1 sang v2 — CHANGE-042**
>
> Producer: Orders Data Team. Dataset cũ: `prod.analytics.orders_v1`. Dataset mới: `prod.analytics.orders_v2`.
>
> Thay đổi breaking: cột `customer_id` được đổi tên thành `buyer_id` (ý nghĩa dữ liệu giữ nguyên).
>
> Tại **T0**, producer dự kiến xuất bản v2 và duy trì v1 song song. V1 chỉ được retire sau **T+30 ngày**, và sau khi qua cổng nghiệm thu; đây là kế hoạch đề xuất, chưa phải cam kết tự động xóa.
>
> Trước **T-14 ngày**, vui lòng xác nhận đã nhận thông báo và cho biết owner, mức tác động, kế hoạch di chuyển. Trước **T+21 ngày**, gửi bằng chứng build/test và kết quả đối soát.
>
> Tài liệu: liên kết change request, bản contract diff, truy vấn mẫu, bảng trạng thái consumer. Kênh hỗ trợ: ticket CHANGE-042 và đầu mối producer đã ghi trong registry.

Trong hệ thống thật, thay `T0` bằng **ngày/giờ có múi giờ rõ ràng**, xác định số ngày làm việc hay ngày lịch, rồi gắn liên kết thật. Không trộn các mốc tương đối với một lịch phát hành chưa được phê duyệt.

### 5.2. Lịch truyền thông mẫu

| Mốc minh họa | Hành động | Bằng chứng |
| --- | --- | --- |
| T−28 ngày | Mở change request, công bố diff và danh sách consumer sơ bộ | Change ID, contract diff, báo cáo impact |
| T−21 ngày | Thảo luận tác động với owner; hoàn thiện cách migrate | Comment/biên bản và phương án sửa |
| T−14 ngày | Hạn ACK và phản hồi mức ảnh hưởng; escalation người chưa trả lời | Registry có owner, ACK, ticket |
| T−7 ngày | Chốt approval cho publish và kiểm tra readiness | Quyết định có tên người duyệt |
| T0 | Publish v2, duy trì v1; gửi thông báo chính thức | Version, deploy record, kết quả smoke test |
| T+7 và T+14 | Theo dõi tiến độ, hỗ trợ consumer, kiểm tra đối soát | Dashboard adoption, issue log |
| T+21 | Mốc mục tiêu hoàn tất migration của consumer | Evidence của từng consumer |
| Không trước T+30 | Xét cổng retire v1 sau thông báo cuối và kiểm chứng | Phê duyệt retirement, giám sát không còn consumer v1 |

**Đây là ví dụ lịch 30 ngày, không phải chuẩn SLA áp dụng cho mọi tổ chức.** Với consumer trọng yếu, dữ liệu y tế/tài chính, pipeline theo tháng hoặc giao thức streaming có state phức tạp, thời gian hỗ trợ có thể cần dài hơn. Chính sách thực tế phải được thỏa thuận trong contract và change request.

### 5.3. Ghi ACK và xử lý không phản hồi

ACK nên là bản ghi có cấu trúc, chẳng hạn:

```yaml
change_id: CHANGE-042
consumer_id: spark.risk_scoring
owner: risk-data-team
notification:
  sent_at: "<thoi_diem_gui>"
  channel: "ticket + nhom_thong_bao"
acknowledgment:
  state: ACKNOWLEDGED
  at: "<thoi_diem_phan_hoi>"
  impact: BREAKING
  migration_ticket: RISK-123
  target_completion: "<thoi_diem_du_kien>"
approval: PENDING
migration: NOT_STARTED
```

Mẫu YAML trên là **cấu trúc theo dõi tự thiết kế để học**, không phải cú pháp bắt buộc của một tiêu chuẩn data contract. Trường thời điểm là placeholder cần điền từ hệ thống triển khai.

Nếu consumer không phản hồi, thực hiện lại thông báo tới owner và backup owner, tạo ticket có hạn xử lý, báo người quản lý chịu trách nhiệm và đánh dấu `UNCONFIRMED`. Nếu cần vượt deadline, người có thẩm quyền phải ghi **risk acceptance/exception**, phạm vi, thời hạn hết hiệu lực và biện pháp giảm thiểu. Không tự chuyển `UNCONFIRMED` thành `APPROVED`.

## 6. Quản lý phê duyệt và quyền quyết định

Không phải mọi người được nhận thông báo đều có quyền duyệt phát hành. Các vai trò tham khảo:

| Vai trò | Trách nhiệm |
| --- | --- |
| Producer owner | Soạn thay đổi, đảm bảo vận hành hai phiên bản, triển khai và giám sát |
| Contract/data steward | Kiểm tra mô tả contract, phiên bản, định danh và chính sách thay đổi |
| Consumer owner | Phân tích tác động, cung cấp ACK, kế hoạch và chứng cứ migration |
| Domain/business owner | Phê duyệt thay đổi ý nghĩa nghiệp vụ, chỉ số hoặc độ chính xác |
| Security/privacy reviewer | Phê duyệt khi đổi phân loại dữ liệu, quyền truy cập, mục đích sử dụng hoặc lưu giữ |
| DataOps/SRE/on-call | Đánh giá deploy, giám sát, rollback và lịch vận hành khi có rủi ro |
| Change approver (được chỉ định) | Quyết định cho phép publish/retire dựa trên bằng chứng, chấp thuận hoặc từ chối ngoại lệ |

Tổ chức có thể gộp hoặc tách vai trò. Điều cần giữ là **quyền phê duyệt được khai báo**, tránh để người đề xuất tự phê duyệt thay đổi rủi ro cao khi chính sách yêu cầu rà soát độc lập.

### 6.1. Ba cổng quyết định

**Gate A — Chấp thuận kế hoạch:** Có contract diff, danh sách consumer, phân loại rủi ro, kế hoạch thông báo và migration, phương án rollback. Đây là sự chấp thuận *định hướng và nguồn lực*, chưa khẳng định hệ thống đã sẵn sàng triển khai.

**Gate B — Chấp thuận publish v2:** Producer đã chạy kiểm tra schema, data quality và đường ghi dữ liệu; các thay đổi security/semantic đã có reviewer phù hợp; có giám sát, on-call và phương án rollback; v1 vẫn được phục vụ nếu còn consumer. Có thể có điều kiện kèm theo như “chỉ triển khai canary trước”.

**Gate C — Chấp thuận retire v1:** Consumer đã được kiểm tra chuyển đổi hoặc có ngoại lệ hợp lệ; không còn lượt đọc hợp lệ của v1 trong khoảng quan sát đã thỏa thuận; cảnh báo và lịch vận hành rõ; thông báo cuối đã gửi; kế hoạch phục hồi được phê duyệt. **Gate B đạt không suy ra Gate C đạt.**

Quyết định có thể là `APPROVED`, `APPROVED_WITH_CONDITIONS`, `REJECTED` hoặc `DEFERRED`. Mỗi quyết định cần ghi người duyệt, timestamp, phiên bản contract/change request và điều kiện; khi bản đề xuất thay đổi đáng kể sau phê duyệt, phải đánh giá lại phạm vi approval.

### 6.2. Tự động hóa approval mà vẫn có kiểm soát

Trong pipeline Git/CI/CD, có thể áp dụng luồng:

```mermaid
flowchart LR
    PR["PR sửa data contract"] --> DIFF["Schema/semantic diff"]
    DIFF --> TEST["Contract & compatibility tests"]
    TEST --> IMP["Impact report + consumer registry"]
    IMP --> RV["Required reviewers"]
    RV --> GATE{"Publish gate"}
    GATE -- Pass --> DEP["Deploy v2 + smoke test"]
    GATE -- Fail --> PR
    DEP --> MON["Monitor adoption & migration"]
    MON --> RET{"Retirement gate riêng"}
```

CI có thể chặn các trường hợp diff breaking nhưng thiếu migration plan, thiếu owner, thiếu reviewer bắt buộc, thiếu kiểm thử hoặc không có ticket tham chiếu. Webhook có thể tự tạo thông báo/ticket từ PR, nhưng **gửi thông báo thành công không tự tạo chấp thuận**. Việc đánh giá ảnh hưởng nghiệp vụ và các ngoại lệ rủi ro vẫn cần người có thẩm quyền.

## 7. Lập kế hoạch di chuyển consumer theo expand → migrate → contract

Mục tiêu là giữ khả năng phục vụ trong khi consumer chuyển dần sang giao diện mới.

```mermaid
flowchart LR
    A["Expand: công bố v2, vẫn giữ v1"] --> B["Migrate: chuyển từng consumer"]
    B --> C["Verify: đối soát và giám sát"]
    C --> D["Contract: retire v1 khi đủ điều kiện"]
    C -- Lỗi / không đạt --> B
```

### 7.1. Expand: tạo đường tương thích có giới hạn thời gian

Có một số cách triển khai, tùy kỹ thuật:

- **Song song hai bảng/topic/API phiên bản:** publish cả `orders_v1` và `orders_v2`; bảo đảm chúng cùng phản ánh dữ liệu theo quy tắc đã công bố.
- **Compatibility view hoặc adapter:** giữ giao diện đọc cũ, ví dụ view đặt alias `buyer_id AS customer_id` nếu semantics và quyền truy cập phù hợp.
- **Thêm field mới rồi deprecate field cũ:** có thể phù hợp khi consumer chịu được schema mở và không đòi hỏi đổi địa chỉ dataset.
- **Schema registry với chiến lược tương thích:** dùng khi serialization/protocol hỗ trợ; phải xét chiều đọc của cả producer lẫn consumer.

Với ví dụ `orders_v1` → `orders_v2`, chọn **hai bảng vật lý** để minh họa. Trong thời gian overlap, cần xác định nguồn chân lý, cơ chế cập nhật hai bảng, thứ tự ghi và chính sách khi một phía lỗi. **Dual-write không tự bảo đảm giao dịch nguyên tử giữa hai sink.** Nếu công nghệ không hỗ trợ atomic commit chung, cần đối soát, retry idempotent và cảnh báo lệch dữ liệu.

### 7.2. Migrate: mỗi consumer có một kế hoạch riêng

Mẫu backlog theo consumer:

| Trường | Nội dung |
| --- | --- |
| Consumer ID và owner | Định danh ổn định, người chịu trách nhiệm |
| Phiên bản hiện tại → mục tiêu | Ví dụ `orders_v1 → orders_v2` |
| Phạm vi sửa | SQL, dbt `source()`, schema, Spark source, schema registry, quyền |
| Môi trường và cửa sổ triển khai | Dev/test/staging/prod; hạn và phụ thuộc |
| Kiểm thử chấp nhận | Build, data parity, DQ, latency, error budget, security |
| Cách rollout | Canary, shadow read, chạy song song, chuyển routing |
| Rollback | Địa chỉ phiên bản cũ, checkpoint/state, tương thích dữ liệu |
| Bằng chứng nghiệm thu | Build/run ID, dashboard metric, output diff, owner sign-off |
| Trạng thái | Not started, In progress, Ready, Migrated, Verified, Blocked |

Các cách triển khai cần được cân nhắc theo consumer:

**dbt/batch.** Đổi khai báo `source()`/`ref()` hoặc mapping tới phiên bản mới; chạy `dbt compile`, tests, build ở môi trường kiểm thử, rồi đối soát hàng/cột và SLA của mô hình downstream. Với incremental model, cân nhắc full refresh hay backfill nếu cấu trúc hoặc khóa thay đổi; không mặc định một lần chạy incremental sẽ sửa được lịch sử.

**BI/dashboard.** Kiểm tra cả nguồn đọc gián tiếp qua mart, metric semantic layer, field mapping, refresh lịch sử và quyền truy cập. Số liệu đúng ở bảng fact chưa chắc đảm bảo mọi filter/visualization cũ còn dùng được.

**Spark batch.** Thử schema đầu vào mới, cách parse/cast, partition pruning, quyền, retry và chất lượng đầu ra. Với dữ liệu lịch sử, xác định có backfill hay không và cách tránh đếm trùng.

**Spark Structured Streaming.** Đọc kỹ khả năng đổi source/schema của đúng engine và phiên bản đang dùng; có trường hợp phải restart từ checkpoint hoặc xây pipeline mới. Không tùy tiện dùng lại checkpoint/state khi thay source, khóa, watermark hoặc state schema nếu chưa chứng minh tương thích. Cần kế hoạch chuyển nguồn, ngăn đọc trùng/bỏ sót, theo dõi watermark/lag, idempotent sink và phương án phục hồi.

### 7.3. Verify: chấp nhận dựa trên dữ liệu và vận hành

Đối với cùng một tập đơn hàng minh họa, consumer cần tối thiểu chứng minh:

1. Schema mới được đọc thành công và ánh xạ `customer_id → buyer_id` đúng nghĩa.
2. Cùng một phạm vi thời gian/snapshot, khóa `order_id` không bị mất hoặc nhân đôi ngoài chính sách.
3. Số bản ghi, tổng `order_total` và tỷ lệ null giữa hai đường đọc nằm trong sai số đã thống nhất.
4. Chỉ số vận hành đạt ngưỡng: runtime/freshness/lag, tỷ lệ lỗi, retry, số bản ghi trễ.
5. Không mở thêm quyền truy cập vượt phạm vi contract.
6. Consumer owner xác nhận đã đổi routing/khai báo và cung cấp bằng chứng.

Ví dụ SQL kiểm tra sơ bộ hai giao diện có cùng tập giá trị:

```sql
-- Ví dụ dùng EXCEPT; cú pháp và ngữ nghĩa tập hợp
-- phụ thuộc SQL dialect. Chạy hai chiều.
SELECT order_id, customer_id, order_total
FROM prod.analytics.orders_v1
EXCEPT
SELECT order_id, buyer_id AS customer_id, order_total
FROM prod.analytics.orders_v2;
```

Và chiều ngược:

```sql
SELECT order_id, buyer_id AS customer_id, order_total
FROM prod.analytics.orders_v2
EXCEPT
SELECT order_id, customer_id, order_total
FROM prod.analytics.orders_v1;
```

Hai truy vấn chỉ hỗ trợ phát hiện khác biệt theo **tập giá trị**, có thể không phát hiện số bản ghi trùng vì `EXCEPT` thường loại trùng. Phải bổ sung kiểm thử uniqueness, row count, null, khoảng thời gian đối soát, transaction snapshot và kiểm tra cột khác nếu có. Với dual-write bất đồng bộ, kết quả so sánh tức thời có thể lệch do lag; cần đo theo watermark và giới hạn trễ đã thỏa thuận.

### 7.4. Contract: ngừng giao diện cũ khi đủ điều kiện

Trước khi retire cần:

- Registry xác nhận tất cả consumer bắt buộc đã chuyển đổi, hoặc có ngoại lệ được phê duyệt và phương án xử lý rõ.
- Query/log/lineage runtime không còn ghi nhận phụ thuộc vào v1 trong **khoảng quan sát phù hợp chu kỳ chạy**; ví dụ consumer chạy mỗi tháng phải được quan sát qua ít nhất chu kỳ có ý nghĩa.
- Có kiểm tra bổ sung đối với consumer thủ công, đọc ngoài hệ thống quan sát hoặc không xuất hiện trên log.
- Gửi thông báo cuối, chốt thời điểm retire, người trực và rollback; bảo đảm không vi phạm retention, audit hoặc yêu cầu pháp lý.
- Đánh dấu `DEPRECATED` trước, rồi `RETIRED` sau khi cổng duyệt hoàn tất. **Deprecation là thông báo vòng đời; retirement là hành động ngừng phục vụ.**

Rollback sau retirement có thể không còn đơn giản nếu dữ liệu/mô hình đã tiến hóa; cần nêu cụ thể năng lực phục hồi và thời hạn giữ dữ liệu. Không hứa “chỉ đổi lại tên bảng” khi hệ thống đã ghi dữ liệu theo schema mới.

## 8. Ví dụ xuyên suốt: di chuyển ba consumer của orders

Tình huống giả định: Producer quản lý bảng `prod.analytics.orders_v1`, muốn phát hành `prod.analytics.orders_v2` với cột `buyer_id` thay `customer_id`. Giá trị nghiệp vụ, kiểu và độ chính xác được công bố là không đổi. Thời điểm T0 là mốc publish v2 sau khi Gate B đạt; v1 vẫn được duy trì trong giai đoạn chuyển đổi.

### 8.1. Trích đoạn contract và change record

```yaml
# Ví dụ cấu trúc nội bộ, không phải schema chuẩn bắt buộc.
contract_id: analytics.orders
contract_version: "2.0.0"
dataset: prod.analytics.orders_v2
owner: orders-data-team
schema:
  - name: order_id
    type: string
    required: true
    meaning: "Mã đơn hàng duy nhất"
  - name: buyer_id
    type: string
    required: true
    meaning: "Mã người mua; cùng ngữ nghĩa với customer_id của v1"
  - name: order_total
    type: decimal(18,2)
    required: true
    meaning: "Tổng tiền theo đơn vị đã công bố"
  - name: updated_at
    type: timestamp
    required: true
    meaning: "Thời điểm cập nhật bản ghi"
change:
  id: CHANGE-042
  from_dataset: prod.analytics.orders_v1
  breaking: true
  publish_target: "T0"
  migration_target: "T+21d"
  retire_not_before: "T+30d"
  rollback_owner: orders-data-team
```

Version `2.0.0` và các mốc thời gian trên là **quy ước minh họa**. Khi thiết kế contract thật, cần quy định schema của chính định dạng contract, version policy, múi giờ và timestamp cụ thể. Nếu có thay đổi ngữ nghĩa hoặc phạm vi bản ghi, phải mô tả và nghiệm thu riêng, không chỉ dựa vào việc đổi tên cột.

### 8.2. Bảng điều phối migration

| Consumer | Owner | Kế hoạch | Điều kiện hoàn tất | Trạng thái tại T+14 (giả định) |
| --- | --- | --- | --- | --- |
| `dbt.fct_customer_sales` | Analytics | Đổi source sang v2, mapping cột, build và đối soát | CI/build, kiểm thử khóa/tổng tiền, sign-off | **Verified** |
| `bi.sales_dashboard` | BI | Kiểm tra semantic model và refresh sau thay đổi dbt | Ảnh/chỉ số đối soát, refresh thành công | **Verified** |
| `spark.risk_scoring` | Risk | Shadow stream từ v2, kiểm thử lag/state, cutover có giám sát | Chứng cứ không bỏ sót/trùng, SLA stream, owner sign-off | **Blocked**: checkpoint mới chưa được xác thực |

Ở T+14, dù hai consumer đầu đã hoàn tất, producer **chưa được retire v1**. Đối với `spark.risk_scoring`, cần giữ đường cũ hoạt động, ghi rõ blocker và kế hoạch canary/cutover có bằng chứng. Gate B để publish v2 có thể đã được duyệt vì v1 còn phục vụ; Gate C vẫn chưa thể thông qua nếu Risk là consumer bắt buộc.

### 8.3. Quyết định tại các mốc

- **T−7:** Nếu impact report hoàn chỉnh, thay đổi đã được duyệt, test producer đạt và kế hoạch vận hành song song có kiểm soát, người được ủy quyền có thể phê duyệt publish tại T0.
- **T0:** Bật v2, chạy smoke test và quan sát chênh lệch giữa v1/v2. Gửi thông báo v2 sẵn sàng, kèm hướng dẫn đổi mapping.
- **T+14:** Hai consumer Verified, một consumer Blocked. Mở issue, điều chỉnh target date hoặc đánh giá ngoại lệ theo đúng thẩm quyền.
- **T+30:** Chỉ retire v1 nếu Gate C đạt với **bằng chứng cập nhật**; mốc thời gian đến hạn không tự kích hoạt xóa bảng.

## 9. Thiết kế bộ chỉ số và cảnh báo DataOps

Việc thông báo/approval/migration nên hiển thị qua một bảng điều khiển vận hành:

| Nhóm chỉ số | Cách hiểu | Cách dùng |
| --- | --- | --- |
| ACK coverage | Consumer đã ACK / consumer cần ACK | Phát hiện đầu mối chưa phản hồi |
| Impact coverage | Consumer đã đánh giá tác động / consumer đã biết | Đo mức sẵn sàng của danh sách; không khẳng định đã tìm được mọi consumer |
| Approval readiness | Các gate/reviewer bắt buộc đã duyệt và không có blocker chưa xử lý | Chặn publish/retire sai thẩm quyền |
| Migration completion | Consumer Verified / consumer bắt buộc phải migrate | Theo dõi tiến độ di chuyển |
| v1 usage | Lượt đọc hoặc job sử dụng v1 trong khoảng quan sát | Xác định hoạt động còn phụ thuộc bản cũ |
| Data parity | Sai khác số lượng, khóa, tổng tiền, trường quan trọng | Phát hiện sai lệch dual-publish |
| Runtime health | Error, freshness, throughput, streaming lag, retry | Quyết định canary, cutover hoặc rollback |
| Waiver inventory | Ngoại lệ đang có, người duyệt, hạn hết hiệu lực | Tránh biến ngoại lệ tạm thời thành mặc định |

Các mẫu số cần rõ: số consumer *đã biết* hay số consumer *đã xác minh*; có loại consumer bị loại khỏi phạm vi hay không. Ví dụ ACK coverage 100% của một registry thiếu consumer không chứng minh thay đổi an toàn. Một ngưỡng rollback nên dựa trên chỉ tiêu vận hành thật được thỏa thuận, không chọn con số tùy ý chỉ để dashboard xanh.

### 9.1. Runbook khi phát hành hoặc cutover gặp lỗi

1. **Phát hiện:** Cảnh báo DQ/parity/lag, CI thất bại hoặc phản hồi từ consumer.
2. **Khoanh vùng:** Xác định change ID, phiên bản contract, affected consumer, run ID và thời điểm bắt đầu lỗi.
3. **Dừng mở rộng:** Dừng mở thêm consumer/canary; nếu cần, ngừng ghi phiên bản mới theo cơ chế được hỗ trợ.
4. **Khôi phục:** Đưa consumer đã đổi routing về đường cũ **chỉ khi** tương thích dữ liệu và checkpoint/state được xác nhận; hoặc dùng recovery/backfill đã lên kế hoạch.
5. **Đối soát:** Kiểm tra số bản ghi, khóa, watermark, dữ liệu đã phát ra và hệ quả của retry.
6. **Truyền thông:** Thông báo cho các owner bị ảnh hưởng, cập nhật ETA/biện pháp tạm theo quy trình tổ chức, lưu quyết định.
7. **Rà soát:** Gắn nguyên nhân, bằng chứng và hành động phòng ngừa vào change request; đánh giá lại approval trước khi retry.

Không mặc định rollback chỉ là revert PR: dữ liệu đã ghi, schema đã thay đổi hoặc trạng thái streaming đã được checkpoint có thể không tự quay về trạng thái cũ.

## 10. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ thông báo vào một nhóm chat chung | Owner thật không nhận được hoặc không phản hồi | Registry có owner/backup và ACK có dấu vết |
| Xem ACK như approval | Thay đổi vượt thẩm quyền hoặc thiếu kiểm soát rủi ro | Phân biệt trạng thái và reviewer cho từng gate |
| Chỉ dùng schema diff | Bỏ sót thay đổi ngữ nghĩa, quyền, SLA | Review nhiều chiều với owner nghiệp vụ và bảo mật |
| Tin lineage là danh sách consumer đầy đủ | Bỏ sót consumer ít chạy hoặc đọc gián tiếp | Đối chiếu với catalog, query logs, owners |
| Đặt ngày retire cố định bất kể tiến độ | Làm hỏng consumer chưa migrate | Gate C dựa trên evidence, có cơ chế hoãn |
| Dual-write nhưng không đối soát | Hai bảng lệch mà không được phát hiện | Parity checks, watermark, retry idempotent |
| Chuyển stream mà không xét state/checkpoint | Trùng/mất dữ liệu hoặc job không khởi động | Thiết kế cutover theo engine, chạy thử và theo dõi |
| Không ghi nhận ngoại lệ | Rủi ro bị giữ vô thời hạn | Waiver có owner, hạn, scope, biện pháp giảm thiểu |
| Xóa v1 ngay khi v2 publish | Không có đường fallback cho consumer cũ | Phát hành mới và retirement là hai gate riêng |

## 11. Bài tập thực hành

### Đề bài

Sử dụng tình huống `CHANGE-042` ở mục 8, giả định đến **T+21**:

- `dbt.fct_customer_sales` và `bi.sales_dashboard` đã có evidence Verified.
- `spark.risk_scoring` đã ACK và được phê duyệt kế hoạch migration, nhưng thử nghiệm cutover streaming chưa đạt vì có nguy cơ đọc trùng sau restart.
- Query history xác nhận vẫn có lượt đọc `orders_v1` từ service account của Risk; chưa có risk acceptance cho việc ngừng bản cũ.
- Producer có đủ dữ liệu v1/v2 để tiếp tục hỗ trợ song song trong giới hạn đã công bố.

Hãy:

1. Chỉ ra khác biệt giữa ACK, approval và Verified của consumer Risk.
2. Quyết định có thể đóng Gate C và retire `orders_v1` tại T+30 hay không, và nêu căn cứ.
3. Lập ba việc ưu tiên cho Risk/producer để gỡ blocker.
4. Viết tối thiểu năm trường phải có trong thông báo điều chỉnh lịch.
5. Đề xuất ba loại bằng chứng cần thu trước khi xét lại Gate C.

### Gợi ý tự đối chiếu

1. Risk **đã ACK**, kế hoạch có thể **đã được duyệt**, nhưng chưa **Verified** vì còn lỗi/khả năng trùng khi cutover. Các trạng thái là những quyết định khác nhau.
2. **Không được tự động retire v1** tại T+30: consumer bắt buộc còn đọc v1 và chưa có bằng chứng chuyển đổi an toàn hay ngoại lệ được chấp thuận. Người có thẩm quyền cần hoãn Gate C hoặc duyệt phương án ngoại lệ phù hợp.
3. Ưu tiên gồm: kiểm thử lại restart/checkpoint và idempotence theo đúng cơ chế Spark/sink; chạy shadow/canary và đối soát dữ liệu; cập nhật ticket, timeline, người trực và phương án rollback trong change request.
4. Thông báo cần ít nhất change ID, dataset/contract và phiên bản, nguyên nhân hoãn, lịch mục tiêu mới kèm múi giờ, hành động từng consumer, owner/kênh hỗ trợ và điều kiện retire. Không phát biểu ngày mới là chắc chắn khi chưa được duyệt.
5. Thu dấu vết run/cutover và restart của Spark; số liệu lag, duplicate/missing records và parity ở sink; log truy cập v1 trong cửa sổ quan sát hợp lý cùng sign-off của owner Risk.

## 12. Checklist áp dụng cho thay đổi tiếp theo

- [ ] Contract diff ghi cả schema, semantics, DQ/freshness và thay đổi quyền truy cập.
- [ ] Consumer registry có owner, consumer trực tiếp/gián tiếp, mức ảnh hưởng và khoảng quan sát.
- [ ] Mọi consumer bắt buộc được thông báo theo kênh có dấu vết; ACK/không phản hồi được quản lý rõ.
- [ ] Change request có lịch publish, migration, retire, hỗ trợ song song, rollback và người trực.
- [ ] Gate phê duyệt có reviewer, bằng chứng, phiên bản được duyệt và điều kiện rõ ràng.
- [ ] Các consumer có migration plan, kiểm thử, evidence và trạng thái riêng.
- [ ] Vận hành v2 đạt kiểm tra schema, DQ, parity, hiệu năng và quan sát runtime.
- [ ] Việc retire v1 có gate độc lập, xác nhận consumer xong và ngoại lệ còn hiệu lực được xử lý.
- [ ] Mọi quyết định, sự cố, lịch thay đổi được cập nhật vào nguồn theo dõi chung.

## Kết luận

Thay đổi data contract là một **quy trình phối hợp có chứng cứ** giữa producer, consumer, owner nghiệp vụ và DataOps. Thông báo giúp đúng người biết việc cần làm; acknowledgment xác nhận họ đã tiếp nhận; approval kiểm soát quyền ra quyết định và mức rủi ro; migration cùng kiểm thử chứng minh consumer thực sự đã chuyển đổi an toàn. Bằng cách tách cổng phát hành phiên bản mới khỏi cổng ngừng phiên bản cũ, đội dữ liệu có thể tiến hóa schema và dịch vụ trong warehouse/lakehouse mà vẫn kiểm soát chất lượng, thời gian thực thi và khả năng phục hồi.
