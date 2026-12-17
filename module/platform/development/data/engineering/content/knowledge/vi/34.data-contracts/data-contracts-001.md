# Xác định trách nhiệm giữa bên phát sinh và bên tiêu thụ dữ liệu

Trong một nền tảng Data Engineering, dữ liệu thường đi qua nhiều nhóm trước khi xuất hiện trong dashboard, báo cáo tài chính, mô hình máy học hoặc API. Khi một trường dữ liệu đổi nghĩa, bản ghi đến muộn hoặc bảng bị gián đoạn, câu hỏi đầu tiên không chỉ là “pipeline nào lỗi?” mà còn là **“ai chịu trách nhiệm bảo đảm dữ liệu đúng như đã cam kết, ai xác định yêu cầu cần đáp ứng và ai sửa tác động ở phía sử dụng?”**

**Hợp đồng dữ liệu (data contract)** là thỏa thuận có thể kiểm chứng giữa **bên phát sinh/cung cấp dữ liệu (producer)** và **bên tiêu thụ dữ liệu (consumer)** về cấu trúc, ý nghĩa, chất lượng, cách cung cấp, thay đổi và trách nhiệm khi có sự cố. Hợp đồng giúp đưa kỳ vọng ngầm thành cam kết rõ ràng, có chủ sở hữu và có cơ chế thực thi.

Đây là chủ đề trong chương **Hợp đồng dữ liệu** của module **DATA_ENGINEERING**. Nội dung tập trung vào cách phân định trách nhiệm trên những luồng dữ liệu theo lô hoặc thời gian thực, qua data warehouse/lakehouse, dbt, Spark và các quy trình DataOps.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Nhận diện producer, consumer và các vai trò hỗ trợ tại **ranh giới chia sẻ dữ liệu**.
2. Gán chủ sở hữu cho schema, ngữ nghĩa, chất lượng, độ mới, truy cập và thay đổi hợp đồng.
3. Phân biệt trách nhiệm của bên cung cấp với trách nhiệm xử lý và kiểm thử ở phía tiêu thụ.
4. Viết một bản hợp đồng mẫu có tiêu chí đo được và người chịu trách nhiệm rõ ràng.
5. Thiết kế cơ chế kiểm tra, thông báo thay đổi, xử lý sự cố và giải quyết bất đồng.

## 2. Xác định đúng ranh giới producer – consumer

Giả sử hệ thống thương mại điện tử có ba nhóm:

- **Nhóm Giao dịch** vận hành hệ thống đơn hàng và xuất dữ liệu đã chuẩn hóa sang lakehouse.
- **Nhóm Phân tích doanh thu** dùng dữ liệu đó để xây mô hình dbt, mart và dashboard doanh thu.
- **Nhóm Nền tảng dữ liệu** cung cấp hạ tầng lưu trữ, điều phối, catalog, quyền truy cập và hệ thống quan sát.

Trong quan hệ chia sẻ bảng **shared.orders_daily**, nhóm Giao dịch là **producer** và nhóm Phân tích doanh thu là **consumer**. Nhóm Nền tảng vận hành các dịch vụ chung nhưng không tự động trở thành chủ sở hữu **ý nghĩa nghiệp vụ của đơn hàng**.

~~~mermaid
flowchart LR
    A["Ứng dụng giao dịch"] --> B(["Producer: chuẩn hóa và kiểm tra"])
    B --> C["shared.orders_daily"]
    C --> D(["Consumer: mô hình dbt / Spark"])
    D --> E["mart.revenue_daily"]
    E --> F["Dashboard doanh thu"]
    P["Data platform: lưu trữ, CI, điều phối, quan sát, IAM"] -. "Hỗ trợ vận hành" .-> C
    P -. "Hỗ trợ vận hành" .-> D
    G["Data contract: schema, ngữ nghĩa, SLO, chính sách, thay đổi"] -. "Cam kết tại ranh giới" .-> C
~~~

**Producer** là bên sở hữu việc tạo và công bố một sản phẩm/tài sản dữ liệu cho bên khác dùng. Họ có trách nhiệm hiểu ý nghĩa dữ liệu, duy trì cam kết ở điểm xuất bản và thông báo những thay đổi có ảnh hưởng.

**Consumer** là bên dựa vào dữ liệu được công bố để giải quyết một nhu cầu cụ thể. Họ chịu trách nhiệm mô tả yêu cầu sử dụng, xây kiểm thử cho logic downstream và tiếp nhận thay đổi trong phạm vi đã thống nhất.

**Platform team** cung cấp cơ chế thực thi, phân quyền, hệ thống quan sát và hỗ trợ sự cố hạ tầng theo phạm vi dịch vụ. **Data steward**, bộ phận bảo mật hoặc quản trị dữ liệu có thể quy định phân loại dữ liệu, thời hạn lưu trữ và chính sách truy cập.

Một nhóm có thể đồng thời là consumer của dữ liệu nguồn và producer của bảng biến đổi. Ví dụ, nhóm Phân tích là consumer đối với **shared.orders_daily**, nhưng trở thành producer nếu **mart.revenue_daily** được một nhóm khác dùng làm đầu vào. **Trách nhiệm được xác định theo từng tài sản và từng ranh giới chia sẻ**, không gắn cố định cho một phòng ban trong mọi pipeline.

### 2.1. Hợp đồng dữ liệu khác những tài liệu liên quan như thế nào?

| Thành phần | Trả lời câu hỏi gì? | Giới hạn |
| --- | --- | --- |
| **Data contract** | Ai cung cấp dữ liệu gì, với tiêu chí nào, cho ai, và xử lý thay đổi/sự cố ra sao? | Cần quy trình, công cụ và người thực hiện để có hiệu lực. |
| **Schema** | Có những trường nào, kiểu dữ liệu, nullability hoặc khóa ra sao? | Không đủ để diễn tả đầy đủ ngữ nghĩa, độ mới hay quyền sử dụng. |
| **Data catalog / lineage** | Tài sản ở đâu, ai sở hữu, dữ liệu đi qua nguồn và phép biến đổi nào? | Ghi nhận mô tả/quan hệ không tự tạo ra cam kết chất lượng. |
| **SLA/SLO** | Mức cung cấp, độ tin cậy hoặc thời hạn nào được kỳ vọng? | Chỉ là một phần của toàn bộ hợp đồng; cần định nghĩa cách đo. |
| **API contract** | Giao diện gọi và nhận dữ liệu tuân theo cấu trúc nào? | Có thể là một dạng giao diện hợp đồng, nhưng data contract còn áp dụng cho bảng, file, topic và các hành vi dữ liệu khác. |

Ví dụ, hai bên đều biết **amount_vnd** là số thập phân nhưng vẫn có thể hiểu khác nhau: số tiền trước khuyến mãi hay sau khuyến mãi; có gồm hoàn tiền không; làm tròn ở đâu. **Đúng schema chưa đồng nghĩa đúng hợp đồng.**

## 3. Chia trách nhiệm tại ranh giới bàn giao

### 3.1. Bên phát sinh/cung cấp dữ liệu chịu trách nhiệm

Producer cần cam kết những điều nằm trong quyền kiểm soát của mình:

1. **Định nghĩa nghiệp vụ:** mỗi trường, khóa, trạng thái, thời điểm phát sinh, đơn vị đo, cách tính và trường hợp ngoại lệ.
2. **Cấu trúc được công bố:** tên cột, kiểu dữ liệu, trường bắt buộc, bảng/partition/topic, cách diễn giải bản ghi xóa hoặc sửa.
3. **Chất lượng tại điểm xuất bản:** chạy và giám sát các quy tắc như uniqueness, not-null, tính hợp lệ, tính nhất quán và đối soát nguồn.
4. **Thời điểm và tính đầy đủ:** duy trì độ mới (freshness), thời hạn bàn giao, quy tắc dữ liệu đến muộn và cập nhật/bù dữ liệu.
5. **Quản lý thay đổi:** đánh giá ảnh hưởng, công bố phiên bản, trao đổi thời gian chuyển đổi và cung cấp phương án di trú khi thay đổi phá vỡ tương thích.
6. **Sự cố phía nguồn:** nhận cảnh báo, phân loại mức độ, khắc phục sai lệch thuộc nguồn hoặc quy trình xuất bản, thông báo trạng thái và dữ liệu cần tái xử lý.
7. **Thông tin vận hành:** người sở hữu, kênh liên hệ, tài liệu, lịch sử phiên bản và bằng chứng các lần kiểm tra.

Producer **không nên cam kết vô điều kiện** về một chỉ số vượt ngoài dữ liệu mình xuất bản. Ví dụ, nếu hợp đồng chỉ cấp bảng đơn hàng, producer không mặc nhiên chịu trách nhiệm về công thức lợi nhuận trong dashboard downstream.

### 3.2. Bên tiêu thụ dữ liệu chịu trách nhiệm

Consumer cũng có nghĩa vụ cụ thể:

1. **Công bố nhu cầu:** trường thiết yếu, độ chi tiết, độ mới tối thiểu, ngữ nghĩa cần dùng, thời hạn dashboard và độ chính xác chấp nhận được.
2. **Thống nhất tiêu chí chấp nhận:** thử dữ liệu mẫu, xác nhận khả năng đọc schema và cách diễn giải các giá trị đặc biệt; phản hồi khi hợp đồng thiếu hoặc mâu thuẫn.
3. **Sử dụng đúng cam kết:** không dựa vào trường thử nghiệm, thứ tự cột ngầm định hay thuộc tính không có trong hợp đồng như một cam kết bền vững.
4. **Kiểm tra downstream:** kiểm tra join, logic lọc, mô hình dbt, dashboard, phép tổng hợp và các quy tắc nghiệp vụ do mình tự xây.
5. **Theo dõi kết quả sử dụng:** phát hiện dữ liệu sai lệch ở phía tiêu thụ, báo sự cố kèm bằng chứng và phân loại xem lỗi thuộc nguồn hay cách sử dụng.
6. **Tiếp nhận thay đổi hợp lệ:** đánh giá ảnh hưởng, cập nhật code và kiểm thử trong giai đoạn tương thích đã thỏa thuận.
7. **Dùng dữ liệu an toàn:** tuân thủ mục đích sử dụng, phạm vi quyền truy cập, thời hạn lưu trữ và các ràng buộc phân phối lại.

Consumer có thể yêu cầu cam kết mạnh hơn, nhưng không thể đơn phương coi yêu cầu đó là nghĩa vụ của producer khi hai bên chưa thống nhất khả năng cung cấp.

### 3.3. Nhóm nền tảng và quản trị dữ liệu chịu trách nhiệm gì?

Nhóm nền tảng thường chịu trách nhiệm cho **tính sẵn sàng của dịch vụ chia sẻ**, vận hành job theo phạm vi được giao, công cụ kiểm thử, metadata, kiểm soát truy cập kỹ thuật và khả năng quan sát. Nếu kho dữ liệu không truy cập được do sự cố nền tảng, đội nền tảng xử lý hạ tầng; producer vẫn phối hợp đánh giá độ trễ bàn giao và thông báo cho consumer.

Bộ phận bảo mật/quản trị dữ liệu quản lý chính sách chung như phân loại dữ liệu cá nhân, yêu cầu ẩn/mã hóa, thời hạn lưu trữ và quy trình xét duyệt quyền. Nhóm nào đưa dữ liệu nhạy cảm vào tài sản vẫn phải khai báo và tuân thủ chính sách đó; việc có đội bảo mật không chuyển hết trách nhiệm từ producer hoặc consumer sang họ.

## 4. Lập ma trận trách nhiệm có thể vận hành

**RACI** là phương pháp phân vai: **R – Responsible** (trực tiếp thực hiện), **A – Accountable** (chịu trách nhiệm cuối cùng), **C – Consulted** (được tham vấn), **I – Informed** (được thông báo). Mỗi công việc cần xác định rõ người/nhóm giữ vai trò A; trong thực tế, một vai trò có thể đồng thời là A và R.

Ví dụ ma trận dưới đây dành riêng cho việc công bố và sử dụng **shared.orders_daily**; tổ chức có thể điều chỉnh theo quyền sở hữu và cấu trúc vận hành thực tế:

| Hoạt động | A (chịu trách nhiệm cuối) | R (thực hiện) | C / I |
| --- | --- | --- | --- |
| Định nghĩa khóa, đơn vị tiền, trạng thái đơn hàng | Chủ sở hữu dữ liệu Giao dịch | Kỹ sư và chuyên gia nghiệp vụ Giao dịch | C: nhóm Phân tích; I: nền tảng |
| Đề xuất độ mới và trường cần có cho dashboard | Chủ sản phẩm Phân tích | Nhà phân tích/kỹ sư Phân tích | C: Giao dịch, nền tảng |
| Chốt cam kết xuất bản và quy tắc chất lượng tại nguồn | Chủ sở hữu dữ liệu Giao dịch | Nhóm Giao dịch | C: Phân tích, nền tảng |
| Vận hành dịch vụ lưu trữ và cấp tài nguyên | Chủ dịch vụ Nền tảng | SRE/kỹ sư Nền tảng | C: Giao dịch; I: Phân tích |
| Xây mô hình doanh thu và kiểm thử nghiệp vụ downstream | Chủ sản phẩm Phân tích | Analytics engineers | C: Giao dịch |
| Phân loại dữ liệu và phê duyệt chính sách truy cập | Chủ quản trị/bảo mật dữ liệu | Bộ phận quản trị và IAM | C: Giao dịch, Phân tích |
| Phát hành schema/phiên bản dữ liệu mới | Chủ sở hữu dữ liệu Giao dịch | Kỹ sư Giao dịch | C: tất cả consumer có ảnh hưởng; I: nền tảng |
| Chuyển đổi mô hình tiêu thụ sang phiên bản mới | Chủ sản phẩm của từng consumer | Nhóm triển khai của consumer đó | C: producer; I: nền tảng |

Ma trận không thay thế điều kiện **chấp thuận thay đổi phá vỡ tương thích**: producer quyết định khả năng phát hành, còn mỗi consumer liên quan phải xác nhận phương án và thời hạn di trú hoặc ghi nhận rủi ro còn mở theo quy trình đã thỏa thuận.

Hợp đồng nên có **đầu mối thực tế** chứ không chỉ ghi “Data Team”. Ví dụ, dùng ID đội/nhóm, kênh hỗ trợ, người đại diện, người thay thế khi nghỉ và nơi lưu quyết định. Khi một người chuyển nhóm, quyền sở hữu dữ liệu vẫn gắn với vai trò tổ chức được chuyển giao rõ ràng.

## 5. Một hợp đồng phải nêu rõ những cam kết nào?

Hãy tách nội dung hợp đồng thành các nhóm để mỗi cam kết đều có **chủ thể chịu trách nhiệm, cách đo và cơ chế phản ứng**.

| Nhóm cam kết | Cần viết rõ | Ví dụ có thể kiểm chứng |
| --- | --- | --- |
| Danh tính | Tên tài sản, môi trường, phiên bản, owner và danh sách consumer. | **prod.shared.orders_daily**, hợp đồng **1.0.0**. |
| Schema | Cột, kiểu, nullable, khóa logic, format/partition. | **order_id** không null và duy nhất trong mỗi **business_date**. |
| Ngữ nghĩa | Đơn vị, điều kiện phân loại, công thức, timezone, quy tắc xóa/sửa. | **amount_vnd** là VND sau giảm giá, trước hoàn tiền; **business_date** theo giờ Việt Nam. |
| Chất lượng | Tiêu chí, ngưỡng, độ bao phủ, thời điểm kiểm tra. | Không có duplicate trong khóa **(business_date, order_id)**. |
| Độ mới và độ đầy đủ | Mốc nhận đủ dữ liệu, cách đo, vùng trễ và cập nhật muộn. | Dữ liệu ngày D sẵn sàng trước **07:00 D+1** giờ Việt Nam. |
| Bảo mật | Phân loại, nhóm được truy cập, mục đích và yêu cầu che giấu. | Dataset không xuất email/số điện thoại; quyền theo nhóm được phê duyệt. |
| Tiến hóa | Phân loại compatible/breaking, thông báo, thời gian hỗ trợ song song. | Đổi tên cột phải tạo phiên bản mới hoặc áp dụng lộ trình chuyển đổi. |
| Sự cố | Kênh cảnh báo, mức độ ưu tiên, thời hạn phản hồi, bên phối hợp, backfill. | Có ticket cho lần giao trễ, xác định partition bị ảnh hưởng. |

### 5.1. Ví dụ hợp đồng minh họa

Ví dụ giả định: nhóm Giao dịch xuất **snapshot đơn hàng theo ngày kinh doanh** sang bảng **shared.orders_daily**. Consumer là nhóm Phân tích doanh thu; dashboard cần dữ liệu lúc 08:00. Mọi thời gian dưới đây tính theo **Asia/Ho_Chi_Minh**. Đây là **YAML dùng để học và thảo luận**, không phải schema chính thức của Open Data Contract Standard hay bất cứ công cụ cụ thể nào.

~~~yaml
contract_id: orders-daily-for-revenue
contract_version: 1.0.0
asset: prod.shared.orders_daily
delivery_type: daily_snapshot
producer:
  team: transactions-data
  contact: transactions-data-support
consumers:
  - team: revenue-analytics
    purpose: daily_revenue_reporting
platform_operator: data-platform

grain: one_row_per_order_id_per_business_date
partition_key: business_date
business_timezone: Asia/Ho_Chi_Minh
schema:
  - {name: business_date, type: date, nullable: false}
  - {name: order_id, type: string, nullable: false}
  - {name: customer_id, type: string, nullable: false}
  - {name: amount_vnd, type: "decimal(18,2)", nullable: false}
  - {name: status, type: string, nullable: false}
  - {name: published_at, type: timestamp, nullable: false}
logical_key: [business_date, order_id]
semantics:
  amount_vnd: "Số tiền sau giảm giá, trước hoàn tiền, đơn vị VND"
  status_values: [PAID, CANCELLED, REFUNDED]
  business_date: "Ngày kinh doanh của đơn theo Asia/Ho_Chi_Minh"
  revisions: "Mỗi lần công bố lại partition phải có publication_id mới"

quality:
  required_fields_not_null: [business_date, order_id, customer_id, amount_vnd, status]
  unique_by: [business_date, order_id]
  status_allowed: [PAID, CANCELLED, REFUNDED]
  paid_amount_nonnegative: true
delivery:
  initial_deadline: "07:00 D+1 Asia/Ho_Chi_Minh"
  measurement: "Tỷ lệ partition ngày D được công bố và PASS kiểm tra trước hạn"
  target: ">= 99% trên cửa sổ 90 ngày kinh doanh"
  late_data_policy: "Được công bố lại partition; lưu phiên bản và gửi thông báo"
  incident_channel: transactions-data-support

governance:
  classification: internal
  access_policy: approved_group_only
change_policy:
  breaking_change: "Đề xuất phiên bản mới; đánh giá ảnh hưởng và thống nhất chuyển đổi"
  compatibility_checks: required_before_publish
~~~

Trong ví dụ này, **D+1** là ngày tiếp theo sau ngày kinh doanh D. Nếu D = **15/12/2026**, mốc giao ban đầu là **07:00 ngày 16/12/2026** theo giờ Việt Nam. Phải định nghĩa rõ khi nào partition được coi là “giao thành công”: ở đây **đã được xuất bản, có thể đọc và vượt qua kiểm tra ở ranh giới**. Chỉ hoàn thành task Spark chưa đủ để đánh dấu giao hàng thành công.

Một số điều cần thương lượng thêm trước khi dùng ví dụ trên trong sản xuất: ngày lễ có tính là ngày kinh doanh không; “sau giảm giá” có gồm phí vận chuyển và thuế không; trạng thái **REFUNDED** là toàn phần hay một phần; bản công bố lại có được phép thay đổi số liệu đã chốt không; giới hạn thông báo dữ liệu muộn là bao lâu. **Thiếu các định nghĩa này thì consumer vẫn có thể diễn giải sai dù mọi kiểm tra kỹ thuật đều xanh.**

### 5.2. Tiêu chí đo được phải có chủ sở hữu

Một cam kết như “dữ liệu luôn mới và chính xác” không thể dùng để điều tra sự cố. Hãy định nghĩa:

- **Đối tượng đo:** partition theo **business_date** trong môi trường production; không trộn với thử nghiệm ở dev.
- **Nguồn đo:** metadata của lần công bố, thời điểm có thể truy vấn, kết quả kiểm tra chất lượng.
- **Mốc và múi giờ:** trước 07:00 theo Asia/Ho_Chi_Minh cho ngày D+1.
- **Cách tính:** số partition đạt hạn chia tổng partition phải giao trong cửa sổ đánh giá; quy định rõ ngoại lệ được phê duyệt.
- **Chủ thể giám sát:** producer chịu trách nhiệm nội dung và thời điểm xuất bản; platform chịu trách nhiệm sự cố hạ tầng thuộc dịch vụ nền tảng; consumer theo dõi mốc phục vụ dashboard và cảnh báo tác động.

Ngưỡng chất lượng tuyệt đối như **0 khóa trùng** hoặc **0 giá trị null ở trường bắt buộc** nên được xem là **cổng kiểm tra bắt buộc**. Với các chỉ số thống kê như completeness đối chiếu nguồn, phải định nghĩa rõ mẫu số và mức chấp nhận; không tự chọn ngưỡng 99% cho mọi loại dữ liệu.

## 6. Từ thỏa thuận trên giấy tới kiểm tra tự động

Trong DataOps, hợp đồng nên được **phiên bản hóa và kiểm tra trong CI/CD lẫn lúc xuất bản**. Producer có thể dùng Spark/SQL để thực thi các quy tắc ranh giới; consumer có thể dùng dbt để kiểm tra giả định của mô hình downstream.

### 6.1. Ví dụ kiểm tra chất lượng tại điểm producer công bố

Các truy vấn dưới đây giả sử kiểm tra partition ngày **2026-12-15** của bảng **shared.orders_daily**. Truy vấn trả về hàng là **tín hiệu vi phạm**. Cú pháp SQL có thể cần điều chỉnh theo engine của lakehouse:

~~~sql
-- 1) Khóa logic không được trùng
SELECT business_date, order_id, COUNT(*) AS duplicate_count
FROM shared.orders_daily
WHERE business_date = DATE '2026-12-15'
GROUP BY business_date, order_id
HAVING COUNT(*) > 1;

-- 2) Các trường bắt buộc phải đầy đủ
SELECT *
FROM shared.orders_daily
WHERE business_date = DATE '2026-12-15'
  AND (
      order_id IS NULL
      OR customer_id IS NULL
      OR amount_vnd IS NULL
      OR status IS NULL
      OR published_at IS NULL
  );

-- 3) Giá trị trạng thái ngoài phạm vi hợp đồng
SELECT *
FROM shared.orders_daily
WHERE business_date = DATE '2026-12-15'
  AND (status IS NULL OR status NOT IN ('PAID', 'CANCELLED', 'REFUNDED'));

-- 4) Quy tắc nghiệp vụ đã cam kết
SELECT *
FROM shared.orders_daily
WHERE business_date = DATE '2026-12-15'
  AND status = 'PAID'
  AND amount_vnd < 0;
~~~

Kiểm tra **not-null của business_date** cần thực hiện trên toàn bộ dữ liệu công bố hoặc trên batch trước khi ghi: câu lệnh lọc **WHERE business_date = ...** không thể phát hiện bản ghi có **business_date IS NULL**. Tương tự, kiểm tra uniqueness không thay cho kiểm tra **tính đầy đủ so với nguồn**, vì bảng rỗng vẫn có thể vượt qua kiểm tra “không trùng”.

Tính đúng hạn cần đọc thời điểm công bố được ghi bằng hệ thống đáng tin cậy, không chỉ lấy **MAX(published_at)** của một bảng có thể rỗng. Nên ghi riêng bản ghi metadata cho **publication_id**, **business_date**, **published_at**, **row_count**, **quality_status** và phiên bản đầu vào.

### 6.2. Kiểm thử trước phát hành và sau triển khai

~~~mermaid
flowchart TD
    A["Producer đề xuất sửa schema hoặc logic"] --> B["Diff hợp đồng và xác định consumer"]
    B --> C["CI: schema, quy tắc chất lượng, tương thích"]
    C --> D{"Kiểm tra và chấp thuận đạt?"}
    D -- Không --> E["Chặn publish, ghi nguyên nhân và yêu cầu xử lý"]
    D -- Có --> F["Xuất bản có version, lưu metadata và thông báo"]
    F --> G["Consumer chạy kiểm thử dbt / đối soát kết quả"]
    G --> H["Theo dõi SLO, cảnh báo và xử lý lỗi khi vận hành"]
~~~

**Ở producer**, nên chạy kiểm tra schema, uniqueness, not-null, giá trị hợp lệ, ngữ nghĩa dễ kiểm chứng, completeness và thời điểm giao. **Ở consumer**, nên kiểm tra các giả định dùng để join, tính tổng, đối chiếu số liệu nghiệp vụ và phát hiện thay đổi bất thường của dashboard.

Các quy tắc có thể được mã hóa bằng kiểm thử SQL, **dbt tests**, Spark validation hoặc một công cụ data quality phù hợp. Hợp đồng và cấu hình công cụ cần được liên kết qua ID/phiên bản; một file YAML được viết ra mà không có nơi thực thi và theo dõi thì chưa tạo được bảo đảm vận hành.

## 7. Phân chia trách nhiệm khi dữ liệu thay đổi

Không phải thay đổi schema nào cũng có cùng mức độ ảnh hưởng. Trong vận hành thật, cần xem **khả năng tương thích đối với consumer cụ thể**:

| Thay đổi từ producer | Rủi ro | Trách nhiệm phối hợp |
| --- | --- | --- |
| Thêm cột nullable mới | Thường ít rủi ro, nhưng consumer dùng **SELECT \***, schema nghiêm ngặt hoặc serialization có thể bị ảnh hưởng. | Producer kiểm tra hợp đồng và consumer; consumer kiểm tra downstream. |
| Đổi tên/xóa cột | Model downstream có thể lỗi ngay. | Producer thông báo, phát hành phiên bản mới hoặc alias giai đoạn chuyển đổi; consumer cập nhật phụ thuộc. |
| Đổi kiểu **decimal** sang **string** | Mất tính tương thích với phép tính hoặc contract validator. | Producer đề xuất lộ trình, test migration; consumer xác nhận. |
| Giữ schema nhưng đổi nghĩa **amount_vnd** | Dễ làm sai báo cáo dù pipeline vẫn chạy. | Producer phải coi là thay đổi nghiệp vụ có ảnh hưởng; consumer đối soát và cập nhật logic. |
| Đổi lịch giao từ 07:00 sang 09:00 | Dashboard 08:00 có nguy cơ trễ. | Hai bên thương lượng lại SLO và lịch sử dụng trước khi áp dụng. |
| Bổ sung bản ghi đến muộn hoặc xóa/đính chính | Số liệu ngày cũ có thể thay đổi. | Producer công bố quy tắc correction; consumer xác định phạm vi backfill/refresh. |

### 7.1. Quy trình thay đổi khuyến nghị

1. **Tạo đề xuất:** ghi lý do, bản hợp đồng hiện tại, thay đổi về schema/ngữ nghĩa/SLO, tài sản và ngày dự kiến áp dụng.
2. **Phân tích tác động:** tra catalog và lineage để tìm consumer trực tiếp và downstream; chủ động hỏi các consumer quan trọng khi metadata chưa đầy đủ.
3. **Phân loại tương thích:** kiểm thử dữ liệu mẫu và các phụ thuộc quan trọng; không suy đoán rằng “thêm cột là luôn an toàn”.
4. **Thống nhất phương án:** chọn phát hành tương thích, chạy song song v1/v2, alias có thời hạn, hoặc lịch chuyển đổi kèm tiêu chí chấp thuận.
5. **Thực thi và theo dõi:** producer triển khai, công bố phiên bản và cảnh báo; consumer triển khai cập nhật, kiểm thử và xác nhận.
6. **Đóng thay đổi:** ghi bằng chứng thông báo, kết quả kiểm tra, các consumer còn phụ thuộc phiên bản cũ và ngày ngừng hỗ trợ đã thống nhất.

**Ví dụ:** producer dự kiến đổi **amount_vnd** từ “sau giảm giá, trước hoàn tiền” thành “sau hoàn tiền”. Schema vẫn là **decimal(18,2)** nhưng số liệu doanh thu sẽ khác. Đây là thay đổi ngữ nghĩa có thể phá vỡ hợp đồng; không được âm thầm triển khai chỉ vì kiểm tra kiểu dữ liệu vẫn đạt.

### 7.2. Khi một bên muốn thay đổi nhưng bên kia chưa sẵn sàng

Hợp đồng cần quy định đường xử lý: người quyết định, thời hạn phản hồi, trường hợp ngoại lệ, cách ghi nhận rủi ro và hướng leo thang (escalation). Các lựa chọn thường có:

- Producer duy trì hai phiên bản trong một khoảng chuyển đổi có hạn.
- Cung cấp view/adapter để consumer cũ có thêm thời gian di trú.
- Điều chỉnh lịch triển khai sau khi đối chiếu chi phí với rủi ro vận hành.
- Với sự cố bảo mật hoặc bắt buộc tuân thủ, ưu tiên kiểm soát rủi ro theo chính sách tổ chức và thông báo tác động ngay, dù thời gian chuyển đổi thông thường không khả thi.

Đàm phán không có nghĩa là consumer có quyền ngăn mọi cải tiến vô thời hạn; cũng không có nghĩa producer được thay đổi tức thời khi còn phụ thuộc đã cam kết.

## 8. Phân công xử lý sự cố và khắc phục hậu quả

Giả sử dữ liệu ngày **15/12/2026** chỉ sẵn sàng lúc **07:40 ngày 16/12/2026**, trong khi hợp đồng yêu cầu trước **07:00** và dashboard chạy lúc **08:00**. Sự cố trễ bàn giao đã xảy ra, ngay cả khi dashboard cuối cùng có thể vẫn refresh đúng giờ.

Một quy trình xử lý mẫu:

1. **Phát hiện:** monitoring nhận thấy partition chưa được công bố và đạt quality gate lúc 07:00; tạo cảnh báo có asset ID, business_date, SLO và run ID.
2. **Phân loại trách nhiệm:** producer kiểm tra CDC/ingest, biến đổi và kiểm tra nguồn; platform kiểm tra compute/storage/IAM; consumer kiểm tra lịch mô hình và tác động lên báo cáo.
3. **Thông báo:** producer hoặc đầu mối trực ca đưa ra trạng thái, phạm vi ảnh hưởng và cách xử lý; consumer biết có thể dừng refresh, đánh dấu dữ liệu cũ hoặc dùng phương án dự phòng đã được phê duyệt.
4. **Khắc phục:** nhóm sở hữu nguyên nhân sửa lỗi và công bố lại partition, bảo toàn version/snapshot; consumer rerun mô hình và đối chiếu dashboard khi dữ liệu đạt điều kiện.
5. **Hậu kiểm:** đối chiếu mốc cam kết, thời điểm thực, tác động tới consumer, nguyên nhân gốc và hành động phòng ngừa. Cập nhật tài liệu hoặc SLO chỉ khi các bên có thẩm quyền đã đồng ý.

| Tình huống | Đầu mối xử lý chính | Trách nhiệm phối hợp |
| --- | --- | --- |
| Producer xuất sai trạng thái đơn hàng | Producer | Consumer tạm ngừng/đánh dấu kết quả có ảnh hưởng, cung cấp bằng chứng. |
| Hạ tầng lakehouse không phục vụ truy vấn | Platform | Producer và consumer kiểm tra phạm vi, cập nhật trạng thái và triển khai lại khi phục hồi. |
| Consumer join sai, nhân đôi doanh thu | Consumer | Producer xác nhận khóa và ngữ nghĩa đã cam kết, hỗ trợ chẩn đoán. |
| Producer phát hành cột mới gây vỡ parser downstream | Producer khởi tạo quản lý thay đổi; consumer sửa parser của mình | Hai bên xác minh thay đổi có vi phạm hợp đồng/tương thích đã thỏa thuận không. |
| Consumer đọc trường nội bộ chưa được cam kết | Consumer | Producer chỉ chịu trách nhiệm nếu có cam kết hoặc chỉ dẫn sai từ phía mình. |
| Quyền truy cập dữ liệu nhạy cảm bị cấu hình sai | Chủ dịch vụ/quy trình sở hữu cấu hình và đầu mối bảo mật | Producer/consumer thực hiện cô lập, đánh giá và khắc phục theo quy trình. |

Không nên gán trách nhiệm chỉ dựa vào nơi lỗi xuất hiện. Ví dụ dashboard bị lỗi là **điểm phát hiện**, không chứng minh nhóm dashboard đã gây ra lỗi. Lineage, run metadata, hợp đồng và audit log phải được dùng cùng nhau để xác định nguyên nhân.

## 9. Bài thực hành: thống nhất trách nhiệm cho một luồng báo cáo

**Bối cảnh giả định:** một công ty bán hàng có bảng **shared.orders_daily** do nhóm Giao dịch xuất bản mỗi ngày. Nhóm Phân tích dùng bảng này để tạo **mart.revenue_daily** và cập nhật dashboard lúc **08:00** theo giờ Việt Nam. Hợp đồng quy định dữ liệu ngày D phải có thể đọc và đạt kiểm tra chất lượng trước **07:00 D+1**, trường **amount_vnd** là tiền sau giảm giá và trước hoàn tiền, **order_id** không trùng trong cùng **business_date**. Nhóm Nền tảng duy trì dịch vụ lưu trữ và công cụ chạy pipeline.

Trong tuần triển khai, xảy ra ba tình huống độc lập:

- **Tình huống A:** producer đề xuất đổi nghĩa **amount_vnd** thành giá trị sau hoàn tiền mà vẫn giữ tên và kiểu dữ liệu.
- **Tình huống B:** bảng nguồn tuân thủ hợp đồng nhưng model dbt của consumer join với bảng khách hàng có hai dòng cho cùng **customer_id**, làm doanh thu bị nhân đôi.
- **Tình huống C:** dữ liệu ngày D bị giao lúc **07:35 D+1** vì job ingest thất bại, trong khi dịch vụ lưu trữ vẫn hoạt động bình thường.

**Yêu cầu:**

1. Với mỗi tình huống, xác định ai là **đầu mối chịu trách nhiệm chính**, ai cần phối hợp và phải kiểm tra bằng chứng nào trước khi kết luận.
2. Đề xuất cách xử lý tình huống A để không làm sai báo cáo đang dùng định nghĩa cũ.
3. Viết ba điều khoản bổ sung cần có trong hợp đồng để tránh tranh chấp về trách nhiệm.
4. Giải thích vì sao kiểm tra schema đơn thuần không phát hiện được cả ba tình huống.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1:** A: producer sở hữu định nghĩa và đề xuất thay đổi; consumer đánh giá tác động tính doanh thu và phải xác nhận phương án chuyển đổi. B: consumer chịu trách nhiệm chính với logic join downstream; producer được hỏi để xác nhận khóa/độ chi tiết của dữ liệu đã công bố. C: producer chịu trách nhiệm xuất bản đúng hạn và điều tra ingest do mình vận hành; platform phối hợp nếu hệ thống điều phối hoặc dịch vụ thuộc phạm vi platform gây ra lỗi; consumer xử lý dashboard/đánh dấu dữ liệu trễ. Với A xem hợp đồng và lịch sử phiên bản; B xem kết quả test khóa, số dòng trước/sau join và logic SQL; C xem run log, thời điểm publish, quality gate, sự kiện hạ tầng và SLO.

**Câu 2:** Coi A là thay đổi ngữ nghĩa có thể phá vỡ tương thích. Producer tạo đề xuất, thông báo các consumer, công bố định nghĩa mới qua trường hoặc phiên bản riêng, chạy song song trong thời gian chuyển đổi, cung cấp dữ liệu đối chiếu. Consumer chạy regression và chuyển dashboard sau khi chốt công thức.

**Câu 3:** Có thể bổ sung: (i) phạm vi và công thức **amount_vnd** kể cả thuế, phí và hoàn tiền; (ii) lộ trình/thời hạn thông báo và cơ chế xác nhận breaking change; (iii) quy tắc owner, cảnh báo, thời hạn xử lý giao trễ và trách nhiệm backfill/refresh ở mỗi phía. Những điều khoản này cần có người chịu trách nhiệm, cách đo và bằng chứng.

**Câu 4:** A giữ nguyên kiểu nên schema không thấy thay đổi ngữ nghĩa; B xảy ra trong logic downstream chứ không làm sai schema nguồn; C là vi phạm thời điểm xuất bản chứ không phải cấu trúc cột.

</details>

## 10. Checklist áp dụng vào dự án

Trước khi một bảng, file hoặc topic được dùng như sản phẩm dữ liệu chia sẻ, hãy tự kiểm tra:

- [ ] Đã định danh đúng tài sản, phiên bản, producer, consumer và đơn vị vận hành hạ tầng.
- [ ] Đã thống nhất ý nghĩa, kiểu, độ chi tiết, khóa, múi giờ, đơn vị và trường hợp ngoại lệ.
- [ ] Đã chỉ rõ producer chịu trách nhiệm kiểm tra gì tại điểm xuất bản và consumer kiểm thử gì ở downstream.
- [ ] SLO có thời điểm, múi giờ, cách đo, ngưỡng và kênh cảnh báo cụ thể.
- [ ] Đã mô tả dữ liệu muộn, đính chính, xóa và phạm vi backfill.
- [ ] Đã phân quyền truy cập theo chính sách và xác định bên chịu trách nhiệm xét duyệt.
- [ ] Đã có quy trình thay đổi, kiểm thử tương thích, thông báo và chuyển phiên bản.
- [ ] Đã có run metadata, lineage, lịch sử kiểm tra và kênh xử lý sự cố.
- [ ] Các bên liên quan đã xem dữ liệu mẫu, xác nhận nghĩa và chấp thuận phạm vi cam kết.

Một hợp đồng tốt giúp đội cung cấp biết **mình phải bảo đảm điều gì ở ranh giới xuất bản**, đội tiêu thụ biết **mình được phép kỳ vọng điều gì và phải chịu trách nhiệm về phần biến đổi nào**, còn đội nền tảng biết **dịch vụ kỹ thuật nào phải vận hành và quan sát**. Cách phân chia đó giúp pipeline batch, streaming và lakehouse phát triển mà vẫn kiểm soát được thay đổi, chất lượng và trách nhiệm khi xảy ra sự cố.
