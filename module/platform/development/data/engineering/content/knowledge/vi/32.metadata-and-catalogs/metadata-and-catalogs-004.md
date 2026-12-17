# Gắn chủ sở hữu, người quản trị và đầu mối hỗ trợ cho tài sản dữ liệu

Trong một nền tảng dữ liệu, biết một bảng nằm ở đâu mới giải quyết được câu hỏi **“Tìm dữ liệu ở đâu?”**. Khi số liệu không khớp, định nghĩa nghiệp vụ thay đổi, luồng nạp dữ liệu trễ hoặc có yêu cầu sử dụng dữ liệu nhạy cảm, nhóm vận hành còn phải trả lời: **“Ai có thẩm quyền quyết định, ai duy trì tính đúng đắn của metadata và liên hệ ai để được hỗ trợ?”**

Đó là mục đích của việc gắn **chủ sở hữu dữ liệu (Data Owner)**, **người quản trị dữ liệu (Data Steward)** và **đầu mối hỗ trợ (Support Contact)** vào metadata/catalog. Với phạm vi Data Engineering, cơ chế này cần bao phủ kho dữ liệu, lakehouse, bảng và view, mô hình dbt, luồng Spark, tài sản dữ liệu theo lô hoặc thời gian thực; đồng thời liên kết được với kiểm tra chất lượng, lineage và hoạt động DataOps.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của Data Owner, Data Steward, Technical Owner, đội quản trị nền tảng catalog và Support Contact.
2. Quyết định nên gắn trách nhiệm ở cấp miền dữ liệu, bộ dữ liệu, bảng, mô hình chuyển đổi hay sản phẩm dữ liệu; xử lý được trường hợp một tài sản có nhiều nhóm tham gia.
3. Thiết kế bộ metadata tối thiểu để người dùng tìm đúng người, gửi yêu cầu hỗ trợ, xử lý sự cố và biết khi nào cần chuyển cấp.
4. Áp dụng quy trình đăng ký, xác minh, rà soát và chuyển giao trách nhiệm trong catalog, kết hợp kiểm soát tự động tại các luồng CI/CD và DataOps.

## 2. Vì sao thông tin liên hệ trong catalog là một phần của vận hành dữ liệu?

Giả sử báo cáo doanh thu sáng nay thấp hơn hệ thống giao dịch. Nhóm phân tích biết báo cáo đọc từ bảng **gold.revenue_daily**, được dbt tạo từ các bảng silver, còn tầng silver nhận dữ liệu từ những tác vụ Spark. Sơ đồ lineage trả lời dữ liệu đã đi qua những đâu, nhưng bản thân lineage chưa trả lời:

- Ai phê duyệt quy tắc tính “doanh thu ròng”, đặc biệt khi phát sinh hoàn tiền?
- Ai mô tả và xác nhận định nghĩa trường **net_revenue** trong catalog?
- Ai có khả năng kiểm tra tác vụ nạp, chạy lại phần dữ liệu lỗi hoặc sửa mô hình dbt?
- Người sử dụng báo cáo phải mở yêu cầu ở đâu và ai có trách nhiệm chuyển sự cố cho đúng nhóm?

Nếu không có các thông tin này, người dùng dễ hỏi nhầm người tạo bảng, nhắn riêng cho một kỹ sư đã chuyển nhóm hoặc tự áp dụng một định nghĩa kinh doanh chưa được phê duyệt. Một tài sản dữ liệu được xem là **có thể vận hành và được quản trị** khi đi kèm cả metadata kỹ thuật, metadata nghiệp vụ và đường đi rõ ràng để ra quyết định, nhận hỗ trợ.

## 3. Phân biệt các vai trò

| Vai trò | Trách nhiệm chính | Quyết định hoặc hành động điển hình | Không nên mặc định |
|---|---|---|---|
| **Data Owner – Chủ sở hữu dữ liệu** | Chịu trách nhiệm giải trình về mục đích sử dụng, định nghĩa và rủi ro nghiệp vụ của tài sản | Phê duyệt định nghĩa chỉ số, mức phân loại, nguyên tắc chia sẻ và ưu tiên khắc phục vấn đề kinh doanh | Là người viết SQL, trực hệ thống hay người tạo bảng gần nhất |
| **Data Steward – Người quản trị dữ liệu** | Chăm sóc metadata và điều phối chất lượng dữ liệu theo quy tắc đã được phê duyệt | Duy trì mô tả, thuật ngữ, tiêu chí chất lượng, trạng thái rà soát; điều tra sai lệch về ý nghĩa dữ liệu | Có quyền tự thay đổi định nghĩa nghiệp vụ quan trọng khi Owner chưa đồng ý |
| **Technical Owner/Custodian – Đầu mối kỹ thuật** | Chịu trách nhiệm về triển khai và vận hành kỹ thuật của bảng, pipeline hoặc nền tảng liên quan | Sửa mô hình dbt, xử lý tác vụ Spark thất bại, backfill, phân tích log, phục hồi SLA về độ mới | Có quyền tự quyết cách sử dụng dữ liệu nhạy cảm |
| **Support Contact – Đầu mối hỗ trợ** | Tiếp nhận, phân loại, ghi nhận và điều phối yêu cầu, sự cố | Nhận ticket, cung cấp mã sự cố, chọn mức ưu tiên và chuyển đúng nhóm xử lý | Là người có thể giải quyết một mình mọi lỗi dữ liệu |
| **Catalog Administrator – Quản trị hệ thống catalog** | Vận hành công cụ catalog và cấu hình quyền cập nhật metadata | Cấu hình tích hợp, phân quyền chỉnh sửa metadata, xử lý lỗi đồng bộ catalog | Là Data Owner của tất cả tài sản có trong công cụ |

Ở đây, **“người quản trị dữ liệu”** mang nghĩa **Data Steward**. Cần phân biệt vai trò này với **quản trị viên phần mềm catalog** và với **quản trị cơ sở dữ liệu (DBA)**. Một người hoặc một nhóm có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng catalog vẫn phải ghi rõ họ đang chịu trách nhiệm ở tư cách nào.

### 3.1. “Chịu trách nhiệm giải trình” khác với “thực hiện”

Một Data Owner có thể giao cho Steward thực hiện việc cập nhật mô tả và giao cho Data Engineering sửa pipeline. Tuy nhiên, thẩm quyền phê duyệt định nghĩa “doanh thu ròng” vẫn nằm ở Owner. Ngược lại, khi một job Spark không chạy vì thiếu tài nguyên, Technical Owner chịu trách nhiệm khôi phục hoạt động theo quy trình kỹ thuật; không phải chờ người chủ sở hữu nghiệp vụ tự sửa job.

### 3.2. Gắn với nhóm hay cá nhân?

Trong vận hành thực tế, nên lưu **một nhóm/chức năng chịu trách nhiệm chính** cho mỗi vai trò, có thể kèm **người đại diện hiện tại** và **người thay thế**. Ví dụ: nhóm **finance-data-owners** có thể là Owner, còn một trưởng nhóm tài chính là người đại diện. Địa chỉ nhóm, hàng đợi ticket hoặc lịch trực có độ bền cao hơn đường liên hệ cá nhân.

Quy tắc hữu ích là **mỗi tài sản phải có một đầu mối giải trình chính được xác định rõ**. Nhiều nhóm có thể được tham vấn và nhiều người cùng sửa lỗi, nhưng không được để hai nhóm cùng nghĩ rằng nhóm còn lại sẽ đưa ra quyết định cuối cùng. Nếu một bảng kết hợp dữ liệu nhiều miền, cần chỉ rõ Owner của **sản phẩm dữ liệu đầu ra** và ghi thêm các bên sở hữu nguồn đầu vào.

## 4. Gắn trách nhiệm ở cấp độ nào?

Một catalog có thể quản lý nhiều loại tài sản: miền dữ liệu, dataset, bảng, view, cột quan trọng, mô hình dbt, dashboard, stream, topic hoặc pipeline. Không phải mọi cấp đều cần một bộ liên hệ khác nhau, nhưng cấp nào có người sử dụng, thay đổi và sự cố riêng thì cần quy tắc xác định trách nhiệm.

| Cấp tài sản | Cách gắn vai trò phù hợp | Lưu ý |
|---|---|---|
| **Miền dữ liệu** như Finance, Sales | Gán Owner/Steward mặc định của miền | Chỉ dùng làm giá trị kế thừa có kiểm soát, không mặc định mọi bảng trong miền có cùng mục đích sử dụng |
| **Bảng hoặc data product dùng chung** | Gán rõ Owner, Steward, Technical Owner và Support Contact | Ưu tiên xác định tường minh cho bảng phục vụ báo cáo, ML hoặc nhiều nhóm |
| **Bảng raw/bronze và stream nguồn** | Ghi bên sở hữu ý nghĩa nguồn, đầu mối tích hợp và đội vận hành ingestion | Người sở hữu pipeline không tự động là người sở hữu dữ liệu nguồn |
| **Mô hình silver/gold, view, mô hình dbt** | Ghi Owner của định nghĩa đầu ra, Steward và nhóm duy trì phép biến đổi | Đầu ra kết hợp nhiều nguồn cần quyết định ownership riêng |
| **Cột có ý nghĩa hoặc rủi ro đặc biệt** | Liên kết định nghĩa nghiệp vụ, phân loại nhạy cảm và đầu mối giải thích | Có thể kế thừa Owner của bảng; ngoại lệ phải được ghi rõ |
| **Pipeline, job Spark, workflow điều phối** | Gắn Technical Owner và hỗ trợ vận hành; tham chiếu Owner dữ liệu đích | Ownership kỹ thuật của tác vụ và ownership nghiệp vụ của sản phẩm là hai quan hệ khác nhau |

Ví dụ, **raw.orders** nhận sự kiện từ hệ thống đặt hàng; nhóm nghiệp vụ bán hàng sở hữu ý nghĩa của đơn hàng. Nhóm Data Engineering vận hành luồng ingestion. Sau đó **gold.revenue_daily** kết hợp đơn hàng và hoàn tiền để tạo chỉ số tài chính: Owner của bảng gold có thể là nhóm Tài chính, còn nhóm Bán hàng và nhóm Thanh toán là các bên cần tham vấn. **Lineage không tự động chuyển quyền sở hữu của nguồn sang đích**.

Khi kế thừa metadata từ miền hoặc thư mục, hệ thống nên hiển thị **giá trị đang có hiệu lực** và **nguồn gốc của giá trị**: gắn trực tiếp tại tài sản hay kế thừa từ cha. Nếu chuyển tài sản sang miền khác, phải xác nhận lại owner và chính sách thay vì ngầm nhận kế thừa mới.

## 5. Ma trận trách nhiệm RACI

RACI giúp làm rõ ai **Responsible (R)** – trực tiếp thực hiện, **Accountable (A)** – chịu trách nhiệm giải trình/phê duyệt cuối cùng, **Consulted (C)** – được tham vấn và **Informed (I)** – được cập nhật. Mỗi hoạt động nên có **một A**; một hoạt động có thể có nhiều R.

| Hoạt động | Data Owner | Data Steward | Technical Owner | Support Contact |
|---|:---:|:---:|:---:|:---:|
| Phê duyệt định nghĩa chỉ số và quy tắc sử dụng | A | R | C | I |
| Duy trì mô tả, glossary, phân loại trong catalog | A | R | C | I |
| Thay đổi logic xử lý có ảnh hưởng đến ý nghĩa nghiệp vụ | A | R | R | I |
| Khôi phục tác vụ lỗi hoặc xử lý độ trễ kỹ thuật | I | C | A/R | C |
| Tiếp nhận và điều phối yêu cầu hỗ trợ tuyến đầu | I | C | C | A/R |
| Xác minh sai lệch số liệu, thống nhất hướng xử lý nghiệp vụ | A | R | R | C |
| Đánh giá một yêu cầu cấp quyền truy cập dữ liệu | A | R | C | I |

Ma trận là **ví dụ tham khảo**, phải điều chỉnh theo quy trình và quyền hạn thực tế. Việc Data Owner phê duyệt yêu cầu truy cập không đồng nghĩa cá nhân đó được tự cấp quyền trên warehouse; thao tác cấp quyền vẫn do hệ thống quản lý truy cập và người có thẩm quyền kỹ thuật thực hiện. RACI được dùng để điều phối trách nhiệm, **không phải cơ chế cấp quyền**.

## 6. Bộ metadata tối thiểu cần lưu

Một bản ghi tốt phải trả lời được **đây là tài sản nào, ai chịu trách nhiệm, khi có việc phải tìm ai, và thông tin được xác nhận lần cuối lúc nào**.

| Trường gợi ý | Ý nghĩa | Quy tắc kiểm tra |
|---|---|---|
| **asset_id**, **asset_type**, **environment**, **domain** | Định danh duy nhất, loại và phạm vi tài sản | Trùng với định danh thực tế; tránh dùng tên dễ đổi làm khóa chính duy nhất |
| **owner_group** | Nhóm chịu trách nhiệm giải trình nghiệp vụ | Bắt buộc với tài sản production đang hoạt động; trỏ đến nhóm tồn tại |
| **steward_group** | Nhóm chăm sóc định nghĩa và metadata | Bắt buộc đối với tài sản công bố/sử dụng chung |
| **technical_owner_group** | Nhóm duy trì kỹ thuật của bảng hoặc pipeline | Xác định được đội xử lý lỗi vận hành |
| **support_queue/channel** | Nơi tạo yêu cầu và nhận hỗ trợ | Còn hoạt động; có quy trình phân loại và chuyển cấp |
| **escalation_group** | Nhóm/lịch trực nhận sự cố nghiêm trọng hoặc quá hạn | Phù hợp giờ hỗ trợ và mức độ nghiêm trọng |
| **description**, **business_definition**, **glossary_links** | Ngữ nghĩa và giới hạn sử dụng | Diễn đạt được cách tính, đơn vị, trường hợp loại trừ |
| **classification**, **access_policy_ref** | Mức nhạy cảm và tham chiếu chính sách truy cập | Không ghi bí mật, khóa truy cập hoặc dữ liệu cá nhân trong metadata |
| **freshness_slo**, **quality_rules** | Độ mới kỳ vọng và tiêu chí chất lượng | Có đơn vị, múi giờ, nguồn kiểm tra rõ ràng |
| **lifecycle**, **last_reviewed_at** | Trạng thái tài sản và thời điểm xác nhận thông tin | Có lịch rà soát và điểm kích hoạt rà soát đột xuất |

Với dữ liệu nội bộ, nên sử dụng **mã nhóm trong danh bạ định danh** hoặc **hàng đợi hỗ trợ có quản lý** thay vì chỉ ghi tên hiển thị như “Anh A – Data Team”. Có thể thêm đại diện chính, đại diện dự phòng, đường dẫn tài liệu vận hành, giờ hỗ trợ, mức ưu tiên và quan hệ lineage khi cần.

### 6.1. Ví dụ bản ghi catalog trung lập công cụ

Đây là **ví dụ minh họa**, không phải schema bắt buộc của một sản phẩm catalog cụ thể. Tên nhóm, kênh và hàng đợi là tên giả định; khi triển khai phải thay bằng định danh thật của tổ chức.

~~~yaml
asset_id: lakehouse.gold.revenue_daily
asset_type: table
environment: production
domain: finance
description: "Doanh thu ròng theo ngày phục vụ báo cáo tài chính."
business_definition: >-
  Tổng doanh thu đơn hàng hợp lệ trừ các khoản hoàn tiền được
  ghi nhận trong ngày, theo quy tắc đã được Finance phê duyệt.
owner_group: finance-data-owners
steward_group: finance-data-stewards
technical_owner_group: data-engineering
support:
  queue: DATA-HELP
  channel: "#data-help"
  escalation_group: data-platform-oncall
freshness_slo:
  completed_by: "08:30"
  timezone: Asia/Ho_Chi_Minh
  cadence: daily
classification: internal
lineage_inputs:
  - lakehouse.silver.orders_clean
  - lakehouse.silver.refunds_clean
lifecycle: active
last_reviewed_at: "2026-12-01"
~~~

Từ bản ghi này, người dùng biết hỏi nhóm Finance khi cần thống nhất định nghĩa doanh thu; liên hệ Steward khi mô tả hoặc chất lượng dữ liệu chưa rõ; mở ticket **DATA-HELP** khi cần hỗ trợ; và nhóm Data Engineering là nơi khôi phục mô hình/pipeline. Mốc **08:30 Asia/Ho_Chi_Minh** là SLO minh họa cho thời điểm dữ liệu ngày trước phải sẵn sàng, không phải cam kết mặc định cho mọi hệ thống.

### 6.2. Lưu trong mã nguồn dbt và đồng bộ sang catalog

Với mô hình dbt, có thể giữ một phần thông tin trách nhiệm trong thuộc tính **meta** của model, rồi đưa vào catalog qua quy trình đồng bộ metadata:

~~~yaml
version: 2

models:
  - name: fct_revenue_daily
    description: "Doanh thu ròng theo ngày đã được Finance xác nhận."
    config:
      meta:
        domain: finance
        owner_group: finance-data-owners
        steward_group: finance-data-stewards
        technical_owner_group: data-engineering
        support_queue: DATA-HELP
    columns:
      - name: revenue_date
        description: "Ngày ghi nhận doanh thu theo múi giờ nghiệp vụ."
      - name: net_revenue
        description: "Doanh thu ròng theo định nghĩa được phê duyệt."
~~~

**Lưu ý:** các khóa như **owner_group**, **steward_group** và **support_queue** trong **meta** là quy ước do đội dữ liệu đặt ra; dbt không mặc nhiên hiểu những khóa này là vai trò có quyền hạn hay tự tạo ticket. Một bước tích hợp cần chuyển các trường đó sang định dạng của catalog, kiểm tra nhóm có tồn tại, xác định phiên bản nào là nguồn sự thật và báo lỗi khi metadata bắt buộc bị thiếu. **dbt parse** có thể phát hiện nhiều lỗi cú pháp/cấu hình dự án, nhưng không thay thế kiểm tra nghiệp vụ đối với các khóa **meta** tự định nghĩa.

Đối với bảng do Spark hoặc các tác vụ streaming tạo ra, có thể áp dụng cùng quy ước metadata ở cấu hình pipeline, manifest hoặc lớp catalog tập trung. Catalog cũng cần lưu liên kết từ tài sản đích đến job, lịch điều phối và dashboard giám sát liên quan để đầu mối hỗ trợ tìm được luồng xử lý.

## 7. Quy trình gán và xác thực trách nhiệm

### Bước 1: Xác định phạm vi tài sản

Lập danh sách tài sản production đang hoạt động và các tài sản công bố cho người dùng, gồm bảng lakehouse/warehouse, data product, stream, mô hình biến đổi, dashboard và pipeline trọng yếu. Dùng định danh ổn định để tránh một bảng được tính là hai tài sản vì có tên viết tắt hoặc alias khác nhau.

### Bước 2: Xác định miền nghiệp vụ và Owner có thẩm quyền

Hỏi: **“Nếu định nghĩa, mục đích sử dụng hoặc ưu tiên khắc phục tài sản này gây tranh luận, bộ phận nào có quyền quyết định?”** Chọn nhóm Owner chính; với dữ liệu ghép miền, ghi thêm nhóm cần tham vấn. Không tự suy Owner từ người commit mã gần nhất hay người tạo bảng.

### Bước 3: Chỉ định Steward, Technical Owner và Support Contact

Steward cần hiểu ngữ nghĩa và quy tắc chất lượng; Technical Owner cần truy cập được hệ thống giám sát và có quyền thực hiện quy trình vận hành đã phê duyệt; Support Contact cần kênh nhận yêu cầu, giờ hỗ trợ, cách định tuyến và chuyển cấp. Kiểm tra các nhóm/queue có thật, đang hoạt động và có người thay thế.

### Bước 4: Gắn ngữ cảnh để xử lý được yêu cầu

Bổ sung mô tả, glossary, lineage, dữ liệu nguồn, lịch cập nhật, SLO, quality checks, mức nhạy cảm và runbook. Một mục **owner: Finance** không đủ nếu thiếu định nghĩa số liệu hoặc không biết báo lỗi ở đâu.

### Bước 5: Xác nhận và công bố

Data Owner xác nhận thẩm quyền và ý nghĩa nghiệp vụ; Steward kiểm tra metadata; Technical Owner xác nhận nguồn/đích và liên kết pipeline; Support Contact thử quy trình tiếp nhận. Chỉ sau đó mới đánh dấu metadata là **đã được xác nhận**. Có thể lưu người xác nhận, ngày xác nhận và phiên bản tài liệu.

### Bước 6: Đưa kiểm soát vào quy trình triển khai

Khi thêm model dbt, bảng Spark hoặc data product, CI/CD hoặc quy trình đăng ký catalog nên kiểm tra: có owner/steward/support hợp lệ, đường liên hệ còn hoạt động, trường phân loại và độ mới đã được khai báo, các thay đổi nhạy cảm đã được phê duyệt. Với tài sản mới chưa rõ Owner, có thể đặt trạng thái **pending ownership** và chặn bước công bố rộng rãi theo chính sách tổ chức; không âm thầm gán Owner giả để đủ tỷ lệ.

### Bước 7: Rà soát và chuyển giao

Rà soát định kỳ, ví dụ mỗi 90 ngày với dữ liệu quan trọng, và rà soát ngay khi đổi nhóm phụ trách, đổi domain, sửa định nghĩa, ngừng pipeline hoặc thay đổi phân loại. Khi chuyển giao, Owner cũ và Owner mới xác nhận phạm vi, các yêu cầu mở, SLO, quyền truy cập liên quan, runbook và kênh hỗ trợ. Đồng bộ thay đổi vào catalog và nguồn metadata gốc để lần chạy đồng bộ sau không ghi đè thông tin mới.

## 8. Dòng xử lý sự cố dựa trên các vai trò đã gắn

Xét trường hợp lúc **09:00**, người dùng phát hiện bảng **gold.revenue_daily** chưa có dữ liệu mới mặc dù SLO quy định hoàn tất trước **08:30**.

1. **Người dùng** mở ticket ở **DATA-HELP**, gửi asset ID, thời điểm quan sát, kỳ dữ liệu thiếu và ảnh hưởng đến báo cáo. Không cần biết tên riêng của kỹ sư đang trực.
2. **Support Contact** xác nhận ticket, tra catalog để xác định độ mới, lineage, nhóm kỹ thuật, mức ưu tiên và đường chuyển cấp. Nếu có nhiều người báo cùng một lỗi, gom vào cùng mã sự cố.
3. **Technical Owner** kiểm tra lịch điều phối, job Spark/dbt, trạng thái ingestion và kết quả quality checks; xác định lỗi tại nguồn, quá trình biến đổi hay nơi công bố. Nhóm kỹ thuật khôi phục hoặc backfill theo runbook.
4. **Data Steward** xác minh phạm vi dữ liệu sai/thiếu, tính đúng đắn của số liệu sau khôi phục và việc các chỉ số có cần chú thích hay không.
5. **Data Owner** quyết định mức ưu tiên nghiệp vụ, việc tạm ngừng sử dụng chỉ số hoặc công bố thông tin điều chỉnh khi chất lượng dữ liệu có ảnh hưởng đáng kể.
6. **Support Contact** cập nhật ticket, thời gian khắc phục, người nhận thông báo và điểm cần chuyển cấp. Sau khi khôi phục, chủ sở hữu các phần việc cập nhật nguyên nhân gốc, runbook, kiểm tra cảnh báo và metadata có liên quan.

Nếu dashboard trả về **số liệu khác định nghĩa** thay vì thiếu dữ liệu, Steward và Owner phải tham gia ngay để xác nhận tiêu chí kinh doanh. Nếu lỗi thuần túy là job hết bộ nhớ, đội kỹ thuật có thể chủ động xử lý theo runbook rồi thông báo kết quả. Cách điều phối phụ thuộc **loại vấn đề**, không dựa vào một danh sách liên hệ dùng chung cho mọi tình huống.

### 8.1. Mẫu thông tin để mở ticket

| Trường | Ví dụ |
|---|---|
| Tài sản | lakehouse.gold.revenue_daily |
| Vấn đề | Chưa thấy phân vùng của ngày dữ liệu cần báo cáo |
| Thời điểm phát hiện | 09:00, Asia/Ho_Chi_Minh |
| Mức ảnh hưởng | Báo cáo doanh thu buổi sáng chưa thể phát hành |
| Giá trị kỳ vọng | Dữ liệu hoàn tất trước 08:30 theo SLO của tài sản |
| Bằng chứng | Thời điểm cập nhật cuối, đường dẫn kiểm tra chất lượng, mã job thất bại nếu có |
| Điểm tiếp nhận | DATA-HELP; chuyển cho data-platform-oncall theo quy tắc sự cố |

Thông tin kỹ thuật đính kèm nên giới hạn theo quyền truy cập. Không chép dữ liệu khách hàng, thông tin định danh cá nhân, token hoặc mật khẩu vào ticket công khai.

## 9. Theo dõi độ phủ và độ tin cậy của thông tin trách nhiệm

Chỉ điền một tên vào catalog chưa bảo đảm nhóm đó thực sự nhận yêu cầu. Cần đo cả **độ đầy đủ** lẫn **khả năng sử dụng**:

- **Ownership coverage:** tỷ lệ tài sản production đang hoạt động có đủ Owner, Steward và Support Contact hợp lệ.
- **Orphaned assets:** số tài sản không có Owner hoặc nhóm đã bị xóa/không còn chịu trách nhiệm.
- **Metadata review overdue:** số tài sản quá hạn xác nhận lại ownership và liên hệ.
- **Support routing success:** tỷ lệ ticket được chuyển đúng nhóm ngay lần đầu; số lượt chuyển vòng giữa các nhóm.
- **Time to acknowledge/resolve:** thời gian xác nhận và xử lý yêu cầu theo mức ưu tiên được công bố.
- **Unowned critical lineage:** số tài sản trọng yếu có mắt xích nguồn/đích cần xử lý nhưng chưa có đầu mối kỹ thuật hoặc nghiệp vụ.

Công thức minh họa cho độ phủ:

\[
\text{Ownership coverage} =
\frac{\text{Số tài sản active có đủ các vai trò bắt buộc hợp lệ}}
{\text{Tổng số tài sản active thuộc phạm vi đo}}
\times 100\%
\]

Mẫu SQL sau dùng **bảng catalog_assets giả định**, nhằm minh họa cách kiểm tra độ đầy đủ. Nó chưa kiểm tra sự tồn tại thực của nhóm trong danh bạ và chưa xử lý từng ngoại lệ nghiệp vụ:

~~~sql
WITH active_assets AS (
    SELECT asset_id, owner_group, steward_group, support_queue
    FROM catalog_assets
    WHERE environment = 'production'
      AND lifecycle = 'active'
)
SELECT
    COUNT(*) AS total_assets,
    SUM(
        CASE
            WHEN NULLIF(TRIM(owner_group), '') IS NOT NULL
             AND NULLIF(TRIM(steward_group), '') IS NOT NULL
             AND NULLIF(TRIM(support_queue), '') IS NOT NULL
            THEN 1 ELSE 0
        END
    ) AS covered_assets
FROM active_assets;
~~~

Ví dụ có **80 tài sản** trong phạm vi, trong đó **68 tài sản** có đủ ba liên hệ hợp lệ thì độ phủ bằng **68/80 × 100% = 85%**. Những tài sản còn lại cần được phân công thực, không nên điền tên một nhóm chung chỉ để tăng chỉ số. Khi thiết kế dashboard đo lường, phải công bố rõ mẫu số có bao gồm tài sản thử nghiệm, đã ngừng sử dụng hoặc chỉ dùng nội bộ nhóm kỹ thuật hay không.

## 10. Các lỗi thường gặp và cách phòng tránh

| Dấu hiệu | Hệ quả | Cách xử lý |
|---|---|---|
| Mọi bảng đều ghi nhóm Data Engineering là Owner | Nhóm kỹ thuật bị buộc quyết định ý nghĩa dữ liệu nghiệp vụ | Xác định Owner theo quyền ra quyết định; giữ Data Engineering ở vai trò Technical Owner khi phù hợp |
| Chỉ ghi tên một nhân viên | Liên hệ hết hiệu lực khi người đó nghỉ hoặc chuyển đội | Dùng nhóm có quản lý, kênh hỗ trợ và cơ chế chuyển giao |
| Nhãn “admin” không nói rõ là ai | Lẫn người duyệt định nghĩa với quản trị viên hệ thống | Dùng trường vai trò tường minh: owner, steward, technical owner, catalog admin |
| Kế thừa Owner xuyên toàn bộ lineage | Bảng tổng hợp có Owner không phù hợp với nghiệp vụ đầu ra | Xác nhận quyền sở hữu của mỗi sản phẩm dữ liệu; ghi bên nguồn là bên liên quan |
| Catalog có metadata nhưng không có ticket/runbook | Người dùng biết tên nhóm nhưng không có cách nhận hỗ trợ đáng tin cậy | Gắn hàng đợi, escalation, giờ hỗ trợ và tài liệu vận hành |
| Sửa contact trực tiếp trên catalog nhưng mã nguồn ghi giá trị cũ | Lần đồng bộ sau hoàn tác thay đổi | Quy định nguồn sự thật, quy trình sửa và cơ chế phát hiện chênh lệch |
| Có Owner nhưng không rà soát | Tài sản trở thành “mồ côi” khi tổ chức thay đổi | Kiểm tra nhóm hợp lệ và hạn rà soát; cảnh báo/chuyển giao |
| Nhầm metadata ownership với quyền truy cập | Rủi ro cấp quyền sai | Phân biệt người phê duyệt với hệ thống thực thi chính sách truy cập |

## 11. Bài thực hành: Gắn ownership cho một chuỗi xử lý lakehouse

Một tổ chức có chuỗi dữ liệu gồm:

- **raw.orders_events:** sự kiện đơn hàng lấy từ ứng dụng thương mại; do nhóm Bán hàng xác định ý nghĩa trường; ingestion streaming do Data Engineering vận hành.
- **silver.orders_clean:** bản ghi đơn hàng đã chuẩn hóa bằng Spark; dùng lại cho nhiều nhóm; chịu trách nhiệm kỹ thuật bởi Data Engineering, thuật ngữ nghiệp vụ do nhóm Bán hàng quản lý.
- **gold.revenue_daily:** bảng doanh thu ròng theo ngày do dbt tạo từ đơn hàng và hoàn tiền; nhóm Tài chính phê duyệt công thức; dữ liệu phải sẵn sàng trước 08:30 theo giờ Việt Nam.
- **Revenue Overview:** dashboard tài chính sử dụng bảng gold; do nhóm BI bảo trì phần hiển thị.

Tổ chức có các nhóm giả định: **sales-data-owners**, **sales-data-stewards**, **finance-data-owners**, **finance-data-stewards**, **data-engineering**, **bi-team**, **DATA-HELP** và **data-platform-oncall**.

**Yêu cầu thực hiện:**

1. Gán Owner, Steward, Technical Owner và Support Contact cho ba bảng; nêu lý do Owner của bảng gold có thể khác Owner dữ liệu nguồn.
2. Khi bảng gold trễ so với 08:30, xác định đầu mối nhận yêu cầu, nhóm sửa lỗi và người quyết định có thể phát hành báo cáo tạm thời hay không.
3. Đề xuất ít nhất hai kiểm tra tự động trước khi công bố bảng gold mới vào catalog.
4. Nếu Steward của bảng silver chuyển bộ phận, mô tả các bước tối thiểu để liên hệ trong catalog không bị lỗi thời.

### Gợi ý đối chiếu sau khi tự làm

| Tài sản | Owner | Steward | Technical Owner | Support Contact |
|---|---|---|---|---|
| raw.orders_events | sales-data-owners | sales-data-stewards | data-engineering | DATA-HELP |
| silver.orders_clean | sales-data-owners | sales-data-stewards | data-engineering | DATA-HELP |
| gold.revenue_daily | finance-data-owners | finance-data-stewards | data-engineering | DATA-HELP |

Đây là **một phương án hợp lý theo dữ kiện bài tập**, không phải quy tắc rằng mọi bảng silver luôn thuộc miền của nguồn. Với bảng gold, Finance chịu trách nhiệm về **định nghĩa doanh thu**, còn Sales là bên liên quan đối với dữ liệu đơn hàng; một nguồn hoàn tiền có thể có Owner riêng. **data-engineering** xử lý pipeline và backfill, **DATA-HELP** nhận/điều phối ticket, **finance-data-owners** quyết định ảnh hưởng nghiệp vụ và việc công bố báo cáo khi số liệu chưa hoàn chỉnh. **bi-team** duy trì dashboard, nhưng không mặc nhiên sở hữu định nghĩa doanh thu trong bảng gold.

Hai kiểm tra tối thiểu trước khi công bố có thể là: **(1)** xác minh các nhóm Owner/Steward/Technical Owner và queue hỗ trợ tồn tại, **(2)** xác minh mô tả, phân loại, SLO kèm múi giờ đã được điền và Owner phê duyệt. Có thể bổ sung kiểm tra lineage đến bảng nguồn, kiểm thử dữ liệu, định nghĩa chỉ số và runbook. Khi Steward chuyển bộ phận, nên cập nhật người đại diện/nhóm phụ trách trong nguồn metadata chính, xác nhận người thay thế, kiểm thử đường liên hệ, đồng bộ catalog và ghi ngày rà soát; không cần đổi Owner nếu thẩm quyền nghiệp vụ không thay đổi.

## 12. Checklist áp dụng trong dự án Data Engineering

Trước khi coi một tài sản dữ liệu là sẵn sàng cho người sử dụng, hãy tự kiểm tra:

- [ ] Tài sản có **định danh ổn định**, môi trường và miền dữ liệu rõ ràng.
- [ ] Có **một Owner chịu trách nhiệm giải trình chính** và các bên liên quan được ghi nhận.
- [ ] Có **Steward** duy trì định nghĩa, mô tả, glossary và tiêu chí chất lượng.
- [ ] Có **Technical Owner** phụ trách bảng, mô hình hoặc pipeline liên quan.
- [ ] Có **Support Contact** tiếp nhận yêu cầu, kênh/hàng đợi hoạt động và quy trình chuyển cấp.
- [ ] Catalog liên kết được tới **lineage, SLO, quality checks và runbook** cần thiết.
- [ ] Các nhóm liên hệ đã được **xác minh**; có cơ chế dự phòng và chuyển giao.
- [ ] Có quy trình kiểm tra metadata khi **tạo/sửa data product** và lịch rà soát định kỳ.
- [ ] Quyền phê duyệt nghiệp vụ, quyền sửa metadata và quyền truy cập dữ liệu được **quản lý riêng**.

Gắn owner, steward và đầu mối hỗ trợ có ý nghĩa khi người sử dụng thực sự tìm đúng nơi để hỏi, người vận hành tìm đúng nơi để sửa, và tổ chức biết ai có quyền xác nhận quyết định nghiệp vụ. Khi những quan hệ đó trở thành metadata được kiểm tra và duy trì, catalog chuyển từ danh sách tài sản sang một phần thiết thực của quản trị và vận hành dữ liệu.
