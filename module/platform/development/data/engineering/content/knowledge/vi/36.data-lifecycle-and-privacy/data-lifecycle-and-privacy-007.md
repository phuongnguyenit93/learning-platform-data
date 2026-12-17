# Kiểm soát chia sẻ dữ liệu giữa nhóm, đối tác và khu vực

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chia sẻ dữ liệu nội bộ**, **chia sẻ với đối tác bên ngoài** và **truy cập/xử lý dữ liệu qua khu vực địa lý**; nhận biết ba phạm vi này có ràng buộc khác nhau.
2. Thiết kế chính sách cho phép hoặc từ chối dựa trên **chủ thể, tập dữ liệu, mục đích, phạm vi hàng/cột, khu vực, thời hạn và điều kiện sử dụng tiếp**.
3. Chọn phương thức chia sẻ phù hợp như view có kiểm soát, API, dữ liệu tổng hợp, snapshot được cấp quyền, data clean room hoặc bản sao đã giảm thiểu dữ liệu.
4. Xác định **điểm thực thi chính sách** trên kho dữ liệu, lakehouse, Spark, dbt, bộ điều phối, object storage và công cụ BI; phát hiện đường truy cập có thể đi vòng.
5. Thiết kế theo dõi lineage, hợp đồng dữ liệu, thời hạn lưu, thu hồi quyền, kiểm toán và kiểm thử tự động trong vận hành DataOps.

## 1. Bối cảnh: một tập dữ liệu, nhiều người nhận và nhiều nơi sử dụng

Trong kiến trúc kho dữ liệu hoặc lakehouse, một bảng có thể bắt đầu từ hệ thống giao dịch, được nạp qua CDC hoặc batch, xử lý bởi Spark/dbt, rồi phục vụ nhóm nội bộ, báo cáo BI và đối tác. Chia sẻ dữ liệu không chỉ là thao tác `GRANT SELECT` hoặc gửi một tệp CSV. Mỗi hành động có thể làm dữ liệu vượt qua **ranh giới nhóm**, **ranh giới tổ chức** hoặc **ranh giới địa lý**.

Ví dụ một nền tảng thương mại quản lý bảng `orders` có mã đơn, mã khách, khu vực, đối tác bán hàng, thời điểm và số tiền:

- Nhóm vận hành tại một khu vực cần theo dõi đơn hàng ở khu vực đó.
- Nhóm phân tích công ty cần báo cáo xu hướng tổng hợp từ nhiều khu vực.
- Đối tác A cần số liệu về đơn hàng liên quan đến A, không được xem đơn của đối tác B.
- Nhà cung cấp dịch vụ bên ngoài chỉ cần dữ liệu tối thiểu để thực hiện một dịch vụ có mục đích xác định.
- Dữ liệu thô của một khu vực có thể chịu yêu cầu về vị trí lưu trữ, nơi xử lý, luồng chuyển dữ liệu hoặc điều kiện hợp đồng riêng.

Câu hỏi quan trọng không phải “ai có được link đến bảng?” mà là:

> Chủ thể nào được nhận loại dữ liệu nào, để làm việc gì, qua đường nào, tại đâu, trong bao lâu, và hệ thống có chứng cứ gì rằng giới hạn đó thực sự được thực thi?

### 1.1. Ba chiều chia sẻ cần phân biệt

| Chiều chia sẻ | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| **Giữa các nhóm nội bộ** | Data Engineering chia sẻ mart doanh thu với Sales và Finance | Quyền thừa hưởng quá rộng, dùng ngoài mục đích, lộ cột/hàng không cần thiết |
| **Giữa tổ chức và đối tác** | Công ty cấp API báo cáo cho đối tác A | Lẫn dữ liệu nhiều đối tác, đối tác chuyển tiếp dữ liệu, lưu ngoài thời hạn hợp đồng |
| **Giữa khu vực địa lý/pháp lý** | Nhóm tổng hợp tại vùng X sử dụng dữ liệu phát sinh tại vùng Y | Dữ liệu vượt ranh giới xử lý/lưu trữ không được phê duyệt; backup, log và bản sao bị bỏ sót |

Ba chiều có thể xảy ra cùng lúc. Một nhân viên Finance ở vùng X truy vấn dữ liệu khách hàng vùng Y qua dashboard do đối tác vận hành là trường hợp **nội bộ + khu vực + bên thứ ba**; cần đánh giá cả ba ranh giới, không chỉ quyền `SELECT`.

### 1.2. Các khái niệm dễ nhầm

- **Data sharing:** cho bên nhận khả năng truy cập, nhận bản sao hoặc sử dụng một tập dữ liệu với điều kiện xác định.
- **Data ownership/stewardship:** trách nhiệm quản trị, định nghĩa và phê duyệt việc sử dụng; không đồng nghĩa với quyền truy cập kỹ thuật vô hạn.
- **Data residency:** yêu cầu dữ liệu hoặc một số bản sao phải được lưu tại vị trí xác định theo chính sách áp dụng.
- **Data location:** nơi dữ liệu đang nằm ở thời điểm xét; một bảng có thể có nhiều bản sao, backup và cache.
- **Data processing location:** nơi quá trình đọc, biến đổi, tính toán hoặc phục vụ thực sự diễn ra; có thể khác nơi lưu.
- **Cross-border transfer:** việc cung cấp hoặc chuyển dữ liệu qua ranh giới khu vực/quốc gia theo phạm vi pháp lý/hợp đồng liên quan; cần xem cả truy cập từ xa, không chỉ sao chép tệp.
- **Pseudonymization:** thay định danh trực tiếp bằng mã giả; khi còn khả năng liên kết/khôi phục, dữ liệu vẫn có thể là dữ liệu cá nhân.
- **Anonymization/aggregation:** giảm khả năng xác định cá nhân nhưng phải đánh giá nguy cơ tái nhận diện, nhóm quá nhỏ và phép truy vấn chồng lấn; không tự động an toàn chỉ vì không còn tên/email.

**Lưu ý:** yêu cầu pháp lý cụ thể phụ thuộc quốc gia, loại dữ liệu, bên tham gia, mục đích và thời điểm. Bài này trình bày thiết kế kỹ thuật chung; khi có nghĩa vụ chuyển dữ liệu xuyên biên giới, đội quản trị/pháp chế phải xác định điều kiện áp dụng trước khi kỹ sư bật luồng truyền.

## 2. Bắt đầu bằng việc hiểu tài sản, mục đích và đối tượng nhận

Một nhóm Data Engineering không thể bảo vệ dữ liệu nếu chỉ biết tên bảng. Cần mô tả tối thiểu:

1. **Định danh tài sản:** source, environment, catalog/schema/table, phân vùng, định dạng và phiên bản.
2. **Phân loại:** dữ liệu công khai, nội bộ, mật, thông tin cá nhân hoặc phân loại nhạy cảm theo quy định nội bộ.
3. **Chủ thể dữ liệu/phạm vi:** khách hàng, nhân viên, nhà cung cấp; trường xác định vùng/tenant có nguồn gốc đáng tin.
4. **Mục đích sử dụng:** vận hành đơn hàng, thanh toán, phân tích tổng hợp, điều tra sự cố hay một mục đích được phê duyệt khác.
5. **Người nhận:** nhóm nội bộ, ứng dụng, service account, pháp nhân đối tác, nhà thầu hoặc cơ quan nhận theo quy trình hợp lệ.
6. **Kênh truy cập:** SQL engine, API, dashboard, event stream, export file, notebook hoặc chia sẻ bản sao.
7. **Vị trí dữ liệu và nơi xử lý:** primary, replica, backup, log, cache, tài nguyên compute.
8. **Thời hạn:** thời hạn cấp quyền, thời hạn giữ bản sao và căn cứ xóa/thu hồi.
9. **Bằng chứng:** owner phê duyệt, data contract, phiếu yêu cầu, phiên bản policy, lịch sử truy cập.

Ví dụ schema nguồn:

| Cột | Ý nghĩa | Mức nhạy cảm minh họa | Nguyên tắc chia sẻ |
| --- | --- | --- | --- |
| `order_id` | Định danh đơn hàng | Nội bộ, có thể liên kết đến cá nhân | Không tự coi là vô danh |
| `customer_key` | Mã khách đã giả danh | Có khả năng liên kết | Chỉ truyền khi thật sự cần; quản lý khóa ánh xạ riêng |
| `email` | Định danh liên lạc trực tiếp | Thông tin cá nhân | Hạn chế; loại bỏ khỏi sản phẩm phân tích nếu không cần |
| `partner_id` | Đối tác sở hữu giao dịch | Thông tin thương mại | Bên A không được nhìn dữ liệu của B |
| `subject_region` | Khu vực quản trị gắn với dữ liệu | Thuộc tính phục vụ chính sách | Nguồn phải đáng tin; không lấy tùy tiện từ request |
| `amount_usd` | Giá trị giao dịch đã quy về USD trong ví dụ | Có thể nhạy cảm theo đối tác | Ưu tiên tổng hợp đủ điều kiện |
| `order_ts` | Thời điểm phát sinh | Có thể hỗ trợ tái nhận diện khi kết hợp | Giảm độ chi tiết khi chia sẻ |

Phân loại cần được **duy trì qua biến đổi**. Việc Spark bỏ cột `email` nhưng giữ `customer_key`, `order_ts` và địa điểm chi tiết chưa chắc đã loại được rủi ro cá nhân. Lineage giúp xác định output nào kế thừa thuộc tính nhạy cảm hoặc được tạo từ các nguồn có ràng buộc.

## 3. Chính sách chia sẻ là một quyết định có nhiều điều kiện

Một yêu cầu truy cập có thể mô tả bằng:

`Request = (principal, resource, action, purpose, context, destination, time)`

Trong đó:

- **principal** là người dùng, nhóm, service account hoặc pháp nhân đối tác đã xác thực;
- **resource** là bảng, view, API, topic, file collection, cột hoặc tập hàng;
- **action** là đọc, xuất, sao chép, chia sẻ tiếp, cập nhật hay xóa;
- **purpose** là mục đích được phê duyệt và được ràng buộc ở quy trình thực thi nếu khả thi;
- **context** gồm dự án, tenant, phân loại, môi trường, thiết bị/kênh, yêu cầu đã phê duyệt;
- **destination** là tổ chức và vùng lưu/xử lý dự kiến;
- **time** là thời điểm và thời hạn quyền còn hiệu lực.

Một chính sách khái niệm:

~~~text
ALLOW nếu và chỉ nếu
  principal đã xác thực
  AND principal thuộc bên nhận được duyệt
  AND action nằm trong phạm vi được cấp
  AND data classification phù hợp mức clearance
  AND purpose được phép theo hợp đồng/chính sách
  AND row/column scope phù hợp tenant, vùng và nhu cầu
  AND destination/storage/processing location được phép
  AND approval và thời hạn còn hiệu lực
  AND truy cập đi qua điểm thực thi đáng tin
ELSE DENY
~~~

Đây là mô hình ra quyết định, **không** phải biểu thức chung tự động chạy được trên mọi nền tảng. Một số điều kiện như “mục đích sử dụng” khó chứng minh chỉ bằng SQL: cần kết hợp quy trình phê duyệt, danh tính ứng dụng, giới hạn endpoint, logging và rà soát.

### 3.1. RBAC, ABAC và nguyên tắc quyền tối thiểu

**RBAC** cấp quyền cho vai trò: `finance_analyst`, `partner_a_reader`, `regional_ops_eu`. **ABAC** bổ sung thuộc tính đáng tin: người dùng thuộc đối tác A, dữ liệu có `partner_id=A`, vùng được phê duyệt là EU, thời hạn cấp quyền chưa hết.

Trong hệ thống thực tế, kết hợp hai cách thường phù hợp:

- Role xác định **hành động và tài nguyên** có thể truy cập.
- Row policy dùng **đối tác/khu vực đã xác minh** để giới hạn bản ghi.
- Column grant/masking chỉ để lộ trường phục vụ mục đích.
- Policy ở API/gateway kiểm soát quyền export, rate limit và mục đích.
- IAM, KMS và storage policy kiểm soát truy cập file/bản sao bên dưới.

Quyền hiệu lực là tổng hợp quyền trực tiếp, quyền thừa hưởng qua role/group, quyền của service account và các ngoại lệ owner/admin. Chỉ nhìn vào một chính sách hạn chế không đủ nếu principal còn một đường truy cập rộng hơn.

### 3.2. Không tin tenant hoặc khu vực do bên gọi tự khai báo

Ví dụ API nhận `?partner_id=A` từ đối tác A. Nếu backend chỉ dùng tham số này để lọc dữ liệu, A có thể đổi thành B. Thiết kế đúng là ánh xạ danh tính đã xác thực sang tập đối tác được quyền truy cập rồi áp lọc **ở server/engine**; tham số chỉ được dùng để thu hẹp tập đã cho phép.

Tương tự, `subject_region` phải đến từ nguồn phân loại được quản trị. Địa chỉ IP hiện tại hoặc một session variable mà người dùng tự đặt không đủ để xác định quyền đọc dữ liệu vùng đó. Nếu không xác minh được region, xử lý theo **fail-closed/quarantine** thay vì đẩy vào vùng mặc định có quyền rộng.

### 3.3. Ma trận ví dụ

| Bên nhận | Được sử dụng | Không được sử dụng | Điều kiện bổ sung |
| --- | --- | --- | --- |
| Vận hành EU nội bộ | Đơn EU trong phạm vi công việc, cột cần thiết | Đơn VN, email không phục vụ nhiệm vụ | Role EU; audit; truy vấn trong môi trường đã duyệt |
| Finance trung tâm | Doanh thu theo tháng và khu vực | Bản ghi khách hàng thô, email, customer key | Chỉ dataset tổng hợp đã đánh giá |
| Đối tác A | Đơn/metric thuộc A theo hợp đồng | Dữ liệu đối tác B, định danh khách nếu không cần | Service identity của A; giới hạn endpoint, thời hạn |
| Đối tác B | Đơn/metric thuộc B theo hợp đồng | Dữ liệu A và raw toàn hệ thống | Danh tính, API/data share riêng, audit |
| Nhóm Data Engineering | Dữ liệu cần cho job nạp/biến đổi | Truy cập ad hoc rộng bằng principal sản xuất | Job/service account riêng, scope rõ, tách người dùng |
| Bên cung cấp công cụ bên ngoài | Thông tin được hợp đồng cho phép | Dữ liệu thô ngoài mục đích, chuyển tiếp ngoài phạm vi | Phê duyệt bên thứ ba, ràng buộc vị trí, retention và xóa |

**Đây là yêu cầu chính sách minh họa**, không phải chứng cứ mọi engine tự thực thi đầy đủ các điều kiện trên.

## 4. Data sharing contract: ranh giới tổ chức cần hợp đồng kỹ thuật và quản trị

Khi một nhóm cung cấp data product cho nhóm khác, nên có **data contract** làm rõ cách sử dụng và kỳ vọng. Với đối tác ngoài tổ chức, cần thêm hợp đồng và quy trình phê duyệt thích hợp.

Một bản mô tả chia sẻ tối thiểu gồm:

| Trường | Nội dung cần xác định | Ví dụ minh họa |
| --- | --- | --- |
| Data owner/steward | Ai phê duyệt phạm vi và chịu trách nhiệm nội dung | `commerce-data-owner` |
| Consumer | Nhóm/ứng dụng/pháp nhân nhận cụ thể | `partner-a-reporting` |
| Dataset và version | Đầu ra nào, schema và contract version | `serving.partner_monthly_sales/v2` |
| Purpose | Vì sao cần dữ liệu và giới hạn tái sử dụng | Đối soát doanh thu tháng |
| Fields và granularity | Cột, bộ lọc hàng, mức tổng hợp | `month, region, total_amount, order_count` |
| Data classification | Nhãn nhạy cảm và biện pháp giảm thiểu | Tổng hợp đã qua kiểm tra disclosure |
| Region/source constraints | Vùng được phép lưu, xử lý, nhận | EU và VN được kiểm tra độc lập |
| Delivery | View, API, share, file export, lịch nhận | API có xác thực và giới hạn tải |
| Security | IAM, mã hóa, audit, điều kiện cấp quyền | Credential riêng, TTL, log access |
| Retention/revocation | Giữ bao lâu, yêu cầu xóa/cập nhật, bằng chứng | Quyền hết hạn; xác minh hủy bản sao |
| Onward transfer | Có được chia sẻ tiếp hay không | Không, trừ khi phê duyệt mới |
| Quality/SLA | Độ mới, cảnh báo, version schema | Cập nhật sau chốt sổ tháng |
| Incident process | Liên hệ, phân loại sự cố, cách cô lập | Owner + security + privacy team |

**Contract và catalog là lớp mô tả/quản trị.** Chúng không tự thực thi quyền nếu không được ánh xạ sang IAM, policy engine, API, storage và các workflow được kiểm thử.

### 4.1. Quy trình phê duyệt chia sẻ

Một yêu cầu nên được đánh giá theo trình tự:

1. Người nhận nêu **mục đích**, loại dữ liệu, phạm vi đối tượng, thời hạn, phương thức dùng.
2. Owner kiểm tra dữ liệu có cần thiết ở mức hàng/cột hay có thể thay bằng tổng hợp.
3. Nhóm an toàn thông tin/riêng tư và pháp chế đánh giá dữ liệu nhạy cảm, đối tác, nơi truy cập/xử lý và nghĩa vụ áp dụng.
4. Kỹ sư chọn điểm thực thi và viết chính sách cụ thể, kèm kiểm thử phủ định.
5. Chủ thể nhận được cấp quyền có thời hạn và cách truy cập được giám sát.
6. Đến kỳ rà soát hoặc kết thúc mục đích, thu hồi quyền, xử lý dữ liệu đã xuất và ghi nhận chứng cứ.

Trong trường hợp chia sẻ nội bộ ít rủi ro, quy trình có thể tự động hóa theo policy đã phê duyệt; không nhất thiết phải yêu cầu thủ công mọi lần query. Với đối tác, đây thường là **ranh giới tin cậy mới** nên cần đánh giá kỹ hơn.

## 5. Phương thức chia sẻ: ưu tiên cách giảm phạm vi dữ liệu

Không phải phương thức nào cũng tạo cùng một loại bản sao hay cho phép thu hồi hiệu quả như nhau.

| Phương thức | Dữ liệu được cung cấp | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- | --- |
| **Query/view có phân quyền** | Tài sản logic được lọc hoặc che ở engine | Ít bản sao; cập nhật policy tại nguồn thuận lợi | Người xem có thể export; engine khác hoặc quyền đọc file có thể bypass |
| **API theo principal** | Endpoint trả các trường và hàng được phép | Kiểm soát danh tính, purpose, rate limit, pagination | Lỗi tenant isolation, cache và log có thể làm lộ; bên nhận vẫn có thể lưu kết quả |
| **Data share do nền tảng quản trị** | Tài sản được chia sẻ theo cơ chế catalog/warehouse | Tránh gửi tệp thủ công, quản lý entitlement | Phải kiểm tra đối tượng, bản sao/caching, region và khả năng revoke theo sản phẩm |
| **Bảng/mart đã tối thiểu hóa** | Cột/hàng đã lọc hoặc tổng hợp | Tách quyền rõ; giảm lộ dữ liệu thô | Tạo bản sao, cần refresh, lineage, TTL và xóa |
| **File export có kiểm soát** | Snapshot theo lô, CSV/Parquet/JSON | Phù hợp đối soát hoặc hệ thống ngoài | Khó thu hồi bản sao đã tải; link/token có thể bị chuyển tiếp |
| **Event/topic riêng cho consumer** | Chỉ event được phép truyền | Tích hợp near-real-time, contract rõ | Consumer tự giữ lịch sử; phải xử lý CDC delete, replay và DLQ |
| **Clean room hoặc tính toán chung hạn chế** | Kết quả truy vấn được kiểm soát, ít dữ liệu thô rời môi trường | Hợp tác phân tích giữa tổ chức | Cần kiểm tra cách chống truy vấn suy diễn, độ an toàn cấu hình và ngưỡng kết quả |

**Quy tắc chọn:** bắt đầu từ câu hỏi đối tác/người dùng cuối cần quyết định gì; sau đó chọn **mức chi tiết thấp nhất** đủ trả lời. Nếu chỉ cần doanh thu tháng, chia sẻ đơn hàng kèm email là vượt mục đích. Chia sẻ dữ liệu tổng hợp vẫn phải xét kích thước nhóm và khả năng suy luận.

### 5.1. Truy cập trực tiếp hay tạo bản sao?

**Truy cập tại nguồn** qua endpoint kiểm soát giúp sửa chính sách hoặc thu hồi quyền nhanh ở lần truy vấn sau. Tuy nhiên dữ liệu có thể được lưu trong BI extract, cache hoặc export ở phía nhận. Tính năng “revoke share” không tự xóa kết quả đã tải.

**Sao chép/snapshot** giúp tách tải, hỗ trợ xử lý độc lập hoặc làm việc không đồng bộ. Đổi lại, mỗi bản sao cần owner, nơi lưu, quyền, phiên bản, retention, chính sách cập nhật/xóa và lineage. Với dữ liệu nhạy cảm, không nên tạo “temporary copy” mà thiếu TTL chỉ vì thuận tiện cho ETL.

### 5.2. Không đồng nhất “chỉ đọc” với “không thể phát tán”

Quyền `SELECT` hạn chế thao tác ghi vào nguồn nhưng không ngăn người nhận lưu kết quả vào máy, tải file, chụp màn hình hoặc chuyển tiếp qua hệ thống khác. Do đó phải kết hợp:

- Hợp đồng và chính sách hạn chế dùng tiếp/chia sẻ tiếp.
- Giới hạn export, số lượng kết quả hoặc cơ chế duyệt khi nền tảng hỗ trợ.
- Audit có đủ thông tin điều tra: ai, tài sản gì, truy cập qua kênh nào, khi nào.
- Truy vết downstream, đánh giá định kỳ và cơ chế xác minh xóa bản sao thuộc phạm vi kiểm soát.

Không quảng bá bất kỳ lựa chọn đơn lẻ nào là bảo đảm tuyệt đối chống sao chép sau khi người nhận đã thấy dữ liệu.

## 6. Kiểm soát theo khu vực: nơi phát sinh, lưu trữ, xử lý và xuất dữ liệu

Một trường `subject_region = 'EU'` trong bảng không đồng nghĩa file vật lý đang lưu tại EU; một bucket ở EU cũng không tự chứng minh mọi truy vấn được xử lý ở EU.

Phải theo dõi ít nhất bốn chiều:

1. **Vùng liên quan đến chủ thể/dữ liệu:** được gán theo chính sách phân loại đáng tin, không tự lấy từ vị trí IP hiện tại.
2. **Vùng lưu trữ:** primary, replica, staging, snapshot, backup, cache, object store, notebook export.
3. **Vùng tính toán/xử lý:** warehouse compute, Spark driver/executors, serverless jobs, BI extract/refresh, xử lý bởi bên thứ ba.
4. **Vùng truy cập/nhận:** danh tính và địa điểm của bên nhận hoặc dịch vụ nhận; có thể hình thành luồng chuyển dữ liệu ngay cả khi file nguồn không đổi vị trí.

Cần lập **data flow map** thực tế, không chỉ đọc trường region trong metadata.

### 6.1. Mẫu kiến trúc kiểm soát theo vùng

Ví dụ công ty quản lý dữ liệu tại hai vùng quản trị `EU` và `VN`. Chính sách giả định của tổ chức cho phép giữ dữ liệu giao dịch thô trong vùng tương ứng, còn một số **chỉ số tổng hợp đã được duyệt** có thể chuyển đến kho báo cáo tập trung. Đây là **giả định bài tập**, không phải khẳng định luật tại EU hoặc Việt Nam luôn yêu cầu cách này.

~~~mermaid
flowchart TB
    subgraph EU["Vùng EU"]
      E1["Nguồn và raw EU"] --> E2["Spark/dbt trong vùng EU"]
      E2 --> E3["Mart EU + policy"]
      E3 --> E4["Aggregate EU đã duyệt"]
    end
    subgraph VN["Vùng VN"]
      V1["Nguồn và raw VN"] --> V2["Spark/dbt trong vùng VN"]
      V2 --> V3["Mart VN + policy"]
      V3 --> V4["Aggregate VN đã duyệt"]
    end
    E4 --> G["Cổng xuất dữ liệu kiểm tra policy"]
    V4 --> G
    G --> C["Kho báo cáo tổng hợp được phê duyệt"]
    C --> B["BI / Partner API theo entitlement"]
~~~

Điều kiện then chốt:

- **Raw và PII** không tự được đưa vào kho trung tâm.
- Việc chuyển aggregate ra khỏi vùng phải được **phê duyệt** dựa trên nội dung thực tế; aggregate có nhóm quá nhỏ có thể vẫn nhạy cảm.
- Cổng xuất kiểm tra classification, approved destination, schema, ngưỡng công bố, thời hạn và danh tính tiến trình.
- Cả log, checkpoint, tệp tạm, backup, replication và dữ liệu được tool quan sát cũng phải được xét trong sơ đồ luồng.
- Khi chính sách yêu cầu compute trong vùng, không chạy Spark cross-region đọc raw chỉ vì storage primary đặt đúng vùng.

### 6.2. Các điểm thường gây chuyển dữ liệu ngoài ý muốn

| Đường dữ liệu | Sai sót thường gặp | Kiểm soát cần xem xét |
| --- | --- | --- |
| Spark shuffle hoặc remote execution | Job chạy ở vùng khác với data source | Ràng buộc compute location, account, network và chính sách scheduler |
| Cross-region replication/backup | Replica hoặc backup tự động sang vùng không được duyệt | Kiểm tra cấu hình replication, DR, lifecycle và bucket đích |
| BI extract/cache | Dashboard tải dữ liệu chi tiết về dịch vụ bên ngoài vùng | Kiểm tra storage region, extract mode, credential và kết quả được lưu |
| Notebook và export | Người dùng tải CSV về máy hoặc lưu workspace khác vùng | Giới hạn chức năng xuất, kiểm soát endpoint, audit và mục đích |
| Observability/logging | Log chứa payload, SQL literal, customer key gửi đến dịch vụ log toàn cầu | Redact, hạn chế chi tiết, kiểm tra nơi lưu log và retention |
| Queue/DLQ/checkpoint | Dữ liệu sự kiện còn tồn tại ngoài bảng chính | Phân loại cả topic, DLQ, checkpoint và data retention |
| Metadata/catalog | Lineage, schema, tên cột hoặc sample tiết lộ thông tin nhạy cảm | Giới hạn metadata field, region lưu, quyền catalog và masking |
| Hỗ trợ vận hành từ xa | Nhân viên/nhà cung cấp ngoài vùng có quyền query raw | Đánh giá hành vi remote access theo nghĩa vụ và chính sách |

**Lưu ý chuyên môn:** “đã mã hóa” không đồng nghĩa “được phép chuyển”. Encryption at rest/in transit giảm nguy cơ lộ trong các trường hợp nhất định; quyền xử lý, khu vực và mục đích vẫn cần được đánh giá riêng.

## 7. Điểm thực thi trong warehouse, lakehouse và pipeline

Một policy chỉ có giá trị khi mọi đường truy cập liên quan đều bị kiểm soát. Hãy phân biệt:

- **Control plane:** nơi định nghĩa owner, policy, entitlement, approval, catalog tag và data contract.
- **Data plane:** engine, API, broker hoặc storage thực sự trả/ghi dữ liệu và thực thi giới hạn.
- **Audit/evidence plane:** nơi ghi log truy cập, policy version, lineage, quyết định cho phép/từ chối và chứng cứ xử lý yêu cầu.

~~~mermaid
flowchart LR
    I["IAM + owner approval + contract"] --> P["Policy registry / enforcement config"]
    P --> W["Warehouse/catalog row & column policies"]
    P --> A["API gateway + tenant checks"]
    P --> S["Object storage / network / keys"]
    U["Người dùng / service identity"] --> W
    U --> A
    W --> D["Data products có kiểm soát"]
    A --> D
    S --> R["Raw files được giới hạn"]
    W --> L["Audit + usage"]
    A --> L
    S --> L
    D --> C["Catalog + lineage + retention"]
~~~

### 7.1. Warehouse và bảng phục vụ

Nếu engine hỗ trợ, có thể áp:

- Table grants cho tập bảng/view được duyệt.
- Column permission hoặc masking để loại/che thông tin không cần.
- Row filter/RLS dựa trên `partner_id`, `subject_region` hoặc entitlement được xác thực.
- Role riêng theo nhóm/đối tác và thời hạn cấp quyền.
- View hoặc mart chỉ chứa aggregate được duyệt.

Không nên dựa vào một `WHERE partner_id = 'A'` do client tự gửi làm ranh giới bảo mật. Cũng không được giả định user/role của dashboard tự truyền xuống warehouse khi connection chạy bằng service account dùng chung; cần thử cơ chế truyền danh tính hoặc đặt enforcement ở API/BI layer đáng tin.

### 7.2. Spark và dbt

Spark và dbt vận hành bằng danh tính dịch vụ cụ thể. Một job dùng credential đặc quyền để đọc bảng thô có thể tạo ra **output mới với quyền khác**, do đó:

- Gắn classification và nguồn gốc của output từ input và logic transform.
- Dùng job-specific service account; không chia sẻ một tài khoản quản trị cho mọi DAG/job.
- Kiểm tra nơi Spark driver/executor chạy và nơi ghi shuffle/checkpoint.
- Khi dbt tạo hoặc thay thế table/view, kiểm tra grants/policy của **đối tượng mới** trước khi cấp cho consumer.
- Bảo đảm pipeline không ghi dữ liệu EU vào location VN khi policy không cho phép; phân vùng theo trường `subject_region` chưa đủ nếu path hoặc compute nằm sai vùng.
- Data quality task phải có quyền phù hợp; hạn chế in sample PII vào logs, notifications hoặc failure artifacts.

**dbt không phải bộ thực thi quyền chung** cho mọi engine; hiệu lực grants, masking và row policy phụ thuộc adapter/warehouse. **Định dạng Iceberg/Delta** cũng không tự cấp RLS cho mọi công cụ có thể đọc trực tiếp file.

### 7.3. Object storage và quyền bypass

Giả sử người xem chỉ được truy cập view `serving.partner_a_sales` trên warehouse nhưng cùng credential lại có quyền `GetObject` với prefix Parquet gốc chứa cả A và B. Họ có thể dùng notebook đọc thẳng dữ liệu, bỏ qua row policy của warehouse.

Vì vậy cần đồng bộ IAM/object-storage grants, network controls, catalog authorizer, endpoint, key management và cách cấp thông tin xác thực. **Giới hạn trong SQL không đủ** nếu file gốc có đường đọc trực tiếp rộng hơn. Tương tự, API “chỉ trả dữ liệu A” không an toàn nếu đối tác còn được truy vấn trực tiếp bảng nguồn toàn đối tác.

## 8. Data minimization, tổng hợp và bảo vệ kết quả chia sẻ

### 8.1. Thứ tự giảm thiểu dữ liệu

Khi thiết kế một data product cho đối tác, nên lần lượt hỏi:

1. Có cần chia sẻ dữ liệu này không, hay chỉ cần trả lời một câu hỏi/metric?
2. Có thể chia sẻ **kết quả tổng hợp** thay vì hàng giao dịch?
3. Có thể loại cột `email`, `customer_key` và định danh trực tiếp?
4. Có thể giảm độ chính xác thời gian/địa lý hoặc giới hạn số cột?
5. Có thể tránh tạo bản sao vĩnh viễn và dùng truy vấn tại nguồn được kiểm soát?
6. Có cần giới hạn lượng truy vấn, nhóm quá nhỏ và khác biệt giữa các kết quả liên tiếp?

**Pseudonymization** làm giảm phơi lộ định danh trực tiếp nhưng không đồng nghĩa vô danh. Một `customer_key` ổn định có thể cho phép liên kết giao dịch qua nhiều bảng, và khóa ánh xạ có thể tồn tại ở hệ thống khác. Chỉ cung cấp nếu bên nhận thật sự có nhu cầu và được phê duyệt.

### 8.2. Ví dụ SQL tổng hợp trong từng vùng

Giả sử mỗi vùng chạy một job riêng trên bảng `regional.orders_clean` của chính vùng đó. Các cột gồm `partner_id`, `customer_key`, `subject_region`, `order_ts`, `amount_usd`. Bảng đã được phân loại và có quyền truy cập phù hợp. Ví dụ SQL bên dưới dùng cú pháp gần với PostgreSQL và là **mẫu tính toán**, không tự thay thế policy engine hoặc quy trình phê duyệt xuất dữ liệu:

~~~sql
-- Chạy riêng trong workspace của TỪNG vùng; không đọc raw vùng khác.
-- Đầu ra không chứa mã khách, email, order ID.
SELECT
    date_trunc('month', order_ts)::date AS sales_month,
    subject_region,
    partner_id,
    COUNT(*) AS order_count,
    COUNT(DISTINCT customer_key) AS distinct_customer_count,
    SUM(amount_usd) AS total_amount_usd
FROM regional.orders_clean
GROUP BY
    date_trunc('month', order_ts)::date,
    subject_region,
    partner_id
HAVING COUNT(DISTINCT customer_key) >= 3;
~~~

Ở đây `3` chỉ là **ngưỡng ví dụ phục vụ học tập**, không phải chuẩn bảo đảm ẩn danh hay ngưỡng pháp lý phổ quát. Nếu bên nhận không cần `distinct_customer_count`, loại cột đó khỏi sản phẩm chia sẻ; nó được đưa vào ví dụ để giải thích điều kiện công bố.

Dù một nhóm đạt ngưỡng, nhiều truy vấn có bộ lọc chồng lấn có thể khiến người dùng suy luận ra một cá nhân bằng phép trừ kết quả. Khi rủi ro đáng kể, cần xét các biện pháp bổ sung như giới hạn chiều phân nhóm, làm tròn, suppress nhóm nhỏ, giới hạn số truy vấn, chống differencing hoặc kỹ thuật riêng tư phù hợp với yêu cầu.

**Quan trọng:** query trên chỉ tạo tập ứng viên. Việc **cho phép xuất aggregate** qua ranh giới vùng vẫn phải dựa trên policy, data contract và nghĩa vụ liên quan; không được tự động xuất chỉ vì `HAVING` đạt.

### 8.3. Lựa chọn clean room

Khi hai tổ chức muốn tính tỷ lệ giao nhau của tệp khách hàng mà không chia sẻ trực tiếp toàn bộ danh sách, có thể cân nhắc một môi trường tính toán chung với policy giới hạn output. Tuy nhiên:

- Kiểm tra danh tính, loại truy vấn, ngưỡng công bố, logging và khả năng xuất kết quả.
- Dữ liệu input/khóa băm có thể vẫn liên kết hoặc bị tấn công suy đoán; băm email thông thường không tự đảm bảo bí mật.
- Clean room không thay thế việc đánh giá hợp đồng, vị trí xử lý, quyền dùng tiếp và tính cần thiết của phép phân tích.

## 9. Vòng đời chia sẻ: từ chuẩn bị đến thu hồi và xóa

Chia sẻ dữ liệu tạo ra một vòng đời riêng ngoài vòng đời bảng nguồn.

~~~mermaid
flowchart LR
    A["Yêu cầu / mục đích"] --> B["Phân loại + phê duyệt"]
    B --> C["Tối thiểu hóa + data contract"]
    C --> D["Cấp quyền có thời hạn"]
    D --> E["Truy cập / trao đổi có audit"]
    E --> F["Rà soát + đối soát lineage"]
    F --> G{"Còn mục đích và quyền hợp lệ?"}
    G -->|Có| E
    G -->|Không| H["Thu hồi quyền + xử lý bản sao"]
    H --> I["Xác minh xóa/giữ theo nghĩa vụ + chứng cứ"]
~~~

### 9.1. Trước khi cấp quyền

- Kiểm tra bên nhận, mục đích, phân loại, nguồn, khả năng cung cấp bản aggregate.
- Ghi approval/version policy, expiration, recipient identity và approved destination.
- Thiết kế contract schema, giới hạn hàng/cột, kích thước/cadence và quyền lưu bản sao.
- Chạy kiểm thử tích hợp bằng danh tính nhận thật hoặc principal thử nghiệm đại diện.

### 9.2. Trong khi chia sẻ

- Theo dõi ai đã đọc, đọc từ đâu, số lượng/loại dữ liệu, lượng export, lỗi từ chối và thay đổi quyền.
- Giới hạn TTL của token/link; tránh credential dùng chung giữa các đối tác.
- Đối soát thay đổi schema: một cột mới không tự động được thêm vào API/view/export công khai.
- Theo dõi lineage đến các mart, dashboard, share, file export và topic; gắn tag dữ liệu nhạy cảm ở output.
- Thực thi data retention trên queue, DLQ, backup, cache và snapshot theo chính sách.

### 9.3. Khi thu hồi hoặc hết hạn

**Thu hồi quyền tương lai** và **xử lý bản sao đã nhận** là hai việc khác nhau. Một quy trình có thể gồm:

1. Vô hiệu hóa entitlement/role/API key/share; thu hồi các token hoặc liên kết cấp trước.
2. Dừng job CDC/ETL/export đang gửi tiếp; kiểm tra queue và lịch retry.
3. Xác định các bản sao trong phạm vi tổ chức: bảng phục vụ, extract, notebook, file export, staging, cache, snapshot và backup.
4. Xóa, ẩn, giữ có kiểm soát hoặc xử lý theo lịch áp dụng và nghĩa vụ giữ dữ liệu; không xóa trái nghĩa vụ hợp lệ.
5. Yêu cầu đối tác xử lý bản sao và cung cấp bằng chứng nếu contract quy định; audit những bước nằm trong phạm vi có thể kiểm chứng.
6. Kiểm tra lại dưới danh tính cũ để bảo đảm truy cập mới bị từ chối; ghi thời điểm và kết quả.

Không nên hứa “revoke là xóa mọi bản sao ngay lập tức”. Với một file đã tải sang hệ thống đối tác, phía cung cấp có thể chỉ kiểm soát được quyền nhận tiếp và dựa trên nghĩa vụ hợp đồng/cơ chế kiểm toán để xử lý bản đã nhận.

### 9.4. Xóa dữ liệu cá nhân và dữ liệu phát sinh

Khi một yêu cầu xóa/sửa dữ liệu được xác minh hợp lệ theo chính sách áp dụng, cần đánh giá **toàn bộ đồ thị phát sinh**:

- Hệ thống nguồn và bản ghi CDC;
- Bronze/silver/gold, mart, extract và export;
- Bảng/tập dữ liệu đã chia sẻ cho đối tác;
- Cache, search index, feature store, log/debug sample;
- Snapshot/time travel/backup theo khả năng và thời hạn được phép xử lý.

Không phải dữ liệu tổng hợp nào cũng cần xóa theo cùng cách như bản ghi định danh; quyết định dựa vào khả năng nhận diện, nghĩa vụ giữ, chất lượng thống kê và quy tắc thực tế. Việc xóa vật lý ngay ở mọi backup có thể không khả thi; cần cơ chế retention, hạn chế truy cập, kiểm soát restore và xử lý khi bản sao được khôi phục.

**Lineage là công cụ tìm phạm vi tác động**, không tự động chứng minh đã xóa dữ liệu ở mọi nơi. Cần chứng cứ thực thi và kiểm tra kết quả.

## 10. Tự động hóa kiểm soát chia sẻ trong DataOps

Khi số lượng pipeline, đối tác và vùng tăng, quản lý thủ công từng quyền khó bảo đảm nhất quán. Một số bước nên được tự động hóa với kiểm soát phù hợp:

### 10.1. Policy-as-code và kiểm soát hợp đồng

Định nghĩa policy có version trong cấu hình được review; ánh xạ sang quyền thực tế của warehouse, catalog, API và storage. Ví dụ **YAML khái niệm**, không phải cú pháp của một sản phẩm IAM cụ thể:

~~~yaml
share_policy:
  id: partner-a-monthly-v1
  consumer: partner-a-reporting
  purpose: monthly-sales-reconciliation
  asset: serving.partner_monthly_sales
  allowed_actions: [read]
  allowed_partners: [A]
  allowed_fields: [sales_month, subject_region, order_count, total_amount_usd]
  granularity: month
  allowed_destinations: [approved-partner-a-endpoint]
  approval_reference: SHARE-2026-017
  expires_at: "2027-03-31T23:59:59Z"
  onward_transfer: prohibited
  deny_by_default: true
~~~

Một pipeline triển khai policy phải kiểm tra schema, approval còn hiệu lực và điều kiện vùng; triển khai từ cấu hình này chỉ hợp lệ nếu đã có **bộ chuyển đổi sang enforcement thực sự**. Các chuỗi `approval_reference` và `allowed_destinations` trong ví dụ là giá trị giả định, không phải chứng cứ đã phê duyệt.

### 10.2. Những test tự động cần có

| Test | Cách thực hiện | Kỳ vọng |
| --- | --- | --- |
| Tenant isolation | Đăng nhập bằng credential đối tác A, thử truy vấn `partner_id=B` | Không có dữ liệu B |
| Column minimization | Truy vấn các trường `email`, `customer_key` qua API/share A | Bị từ chối hoặc không nằm trong schema kết quả |
| Region guard | Cố tạo job/replica/raw export sang vùng chưa duyệt | Policy chặn; ghi sự kiện từ chối |
| Direct storage bypass | Dùng principal của người xem để đọc file Parquet gốc | Bị từ chối |
| Default deny | Bỏ entitlement hoặc để `subject_region` không xác định | Không cấp quyền/không xuất |
| Expiry/revocation | Hết hạn role/token, thử lại API và đường SQL | Không còn được truy cập mới |
| Schema drift | Thêm cột nhạy cảm vào source rồi chạy transform | Cột không tự xuất sang dataset chia sẻ |
| Retry/duplicate | Gửi lặp request xuất/CDC event | Không tạo bản sao sai hoặc mất ranh giới quyền |
| Backup/restore | Kiểm tra quyền và vùng khi restore snapshot | Không khôi phục vào vùng hoặc role không được duyệt |
| Output disclosure | Tạo nhóm quá nhỏ hoặc nhiều truy vấn chồng lấn | Từ chối/suppress/giới hạn theo cơ chế đã chọn |

Test phải chạy qua **các đường thực tế**: SQL, notebook, BI, API, file storage, connector, service account và khu vực truy cập. Test bằng tài khoản quản trị hoặc chỉ kiểm tra file cấu hình policy không chứng minh quyền của consumer.

### 10.3. Theo dõi chỉ số vận hành

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Approved share coverage | Share đang hoạt động có approval + contract hợp lệ / tổng share đang hoạt động | Phát hiện luồng chia sẻ chưa đăng ký |
| Expired entitlement count | Số quyền hết hạn nhưng vẫn được hệ thống thực thi cho truy cập mới | Phát hiện thu hồi chậm |
| Destination policy violation | Số cố gắng export/replicate sang destination không được duyệt | Tìm sai cấu hình hoặc lạm dụng |
| Sensitive output coverage | Output có nhãn nhạy cảm và enforcement xác minh / tổng output nhạy cảm đã kiểm kê | Phát hiện mart mới chưa được bảo vệ |
| Orphaned copy count | Số bản sao không có owner/TTL/lineage rõ | Giảm nguy cơ dữ liệu tồn tại ngoài kiểm soát |
| Revocation propagation time | Thời gian từ lúc thu hồi được phê duyệt đến khi mọi điểm thực thi trong phạm vi từ chối truy cập | Đo khả năng thu hồi quyền thực tế |
| Audit completeness | Sự kiện chia sẻ đối chiếu được / sự kiện kỳ vọng từ gateway, engine, storage | Phát hiện khoảng trống log |
| Cross-region flow inventory | Số luồng liên vùng đã đăng ký/được duyệt so với luồng quan sát | Phát hiện đường truyền ngoài sơ đồ |

Không nên lấy **0 sự kiện vi phạm** làm bằng chứng hoàn toàn an toàn nếu logging hoặc inventory không bao phủ các đường đọc. Cần theo dõi health của chính audit pipeline và độ đầy đủ của nguồn log.

## 11. Thực hành: chia sẻ doanh thu giữa hai vùng và hai đối tác

### 11.1. Bối cảnh và dữ kiện

Một hệ thống phân tích đơn hàng có hai vùng quản trị `EU` và `VN`, hai đối tác `A` và `B`. Mỗi vùng có kho raw/curated và Spark/dbt riêng. Nhóm Finance trung tâm chỉ cần tổng doanh thu theo tháng/vùng; mỗi đối tác muốn xem tổng doanh thu của chính mình. Chính sách tổ chức **giả định cho bài tập**:

- Raw records, `customer_key` và email của vùng nào chỉ được lưu và xử lý trong vùng đó.
- Chỉ được chuyển **tổng hợp tháng** đã được owner duyệt ra kho chung; không chuyển giao dữ liệu ở mức từng khách hàng.
- Đối tác chỉ có quyền đọc kết quả đã duyệt của chính đối tác đó; không có quyền tải raw file hoặc đọc bảng của bên kia.
- Một nhóm kết quả phải có ít nhất **3 khách hàng riêng biệt** để được xem xét công bố. Đây chỉ là điều kiện nội bộ minh họa, chưa đủ để khẳng định an toàn trước mọi phép suy luận.
- Mọi `amount_usd` dưới đây đã cùng đơn vị **USD**; không cần chuyển đổi tỷ giá.
- 12 giao dịch đều thuộc tháng 12/2026 và **mỗi giao dịch thuộc một khách hàng khác nhau**. Dữ liệu hoàn toàn giả lập.

| ID | Ngày (UTC) | Vùng | Đối tác | amount_usd |
| --- | --- | --- | --- | ---: |
| 1 | 2026-12-01 | EU | A | 100 |
| 2 | 2026-12-02 | EU | A | 200 |
| 3 | 2026-12-03 | EU | A | 300 |
| 4 | 2026-12-01 | EU | B | 150 |
| 5 | 2026-12-02 | EU | B | 250 |
| 6 | 2026-12-03 | EU | B | 350 |
| 7 | 2026-12-01 | VN | A | 120 |
| 8 | 2026-12-02 | VN | A | 180 |
| 9 | 2026-12-03 | VN | A | 240 |
| 10 | 2026-12-01 | VN | B | 80 |
| 11 | 2026-12-02 | VN | B | 160 |
| 12 | 2026-12-03 | VN | B | 200 |

Giả sử nhóm Analytics đề nghị tạo chung một bảng chứa toàn bộ 12 raw records ở kho trung tâm để làm dashboard. Đối tác A đề nghị được tải CSV từng đơn và yêu cầu một API lọc tùy ý theo ngày. Ngoài ra, Spark EU đang xuất log kèm `customer_key` đến một dịch vụ log chưa xác định vùng lưu.

### 11.2. Yêu cầu thực hành

1. Lập **ma trận quyền** cho Finance, đối tác A, đối tác B và Data Engineering của từng vùng: tập dữ liệu, hàng/cột, kênh truy cập, vùng được phép và thời hạn.
2. Chỉ ra ba điểm trong đề xuất hiện tại có thể vi phạm yêu cầu nội bộ và đề xuất phương thức chia sẻ thay thế.
3. Tính `order_count` và `total_amount_usd` theo từng cặp vùng–đối tác trong tháng 12/2026. Cho biết vì sao tổng hợp theo **ngày–vùng–đối tác** không đạt ngưỡng nội bộ 3 khách riêng biệt.
4. Đề xuất cách chạy pipeline Spark/dbt và xuất aggregate để không di chuyển raw/PII giữa vùng. Chỉ ra nơi cần enforcement ở storage, engine, API và khi tạo mart mới.
5. Xác định ít nhất năm kiểm thử tích hợp, gồm kiểm thử đối tác xem chéo, thử direct file access, thử schema drift, thử export sai vùng và thử hết hạn.
6. Đối tác A kết thúc hợp đồng ngày 31/03/2027. Hãy nêu các bước thu hồi, kiểm kê bản sao và bằng chứng xóa/giữ dữ liệu phù hợp, phân biệt bản sao trong công ty với bản sao A đã tải trước đó.

### 11.3. Tự đối chiếu

**Tổng hợp tháng:**

| Vùng | Đối tác | Số đơn | Số khách riêng biệt | Tổng (USD) |
| --- | --- | ---: | ---: | ---: |
| EU | A | 3 | 3 | 600 |
| EU | B | 3 | 3 | 750 |
| VN | A | 3 | 3 | 540 |
| VN | B | 3 | 3 | 440 |

Tổng vùng EU: **6 đơn, 1.350 USD**; tổng vùng VN: **6 đơn, 980 USD**. Tổng của đối tác A: **6 đơn, 1.140 USD**; của B: **6 đơn, 1.190 USD**. Tổng cộng: **12 đơn, 2.330 USD**.

Mỗi cặp **ngày–vùng–đối tác** chỉ có **một khách** nên không đạt ngưỡng nội bộ 3 khách; không thể cấp quyền filter ngày tùy ý rồi coi tổng tháng đã duyệt vẫn là bảo đảm chống suy luận. Tập truy vấn và cơ chế hạn chế kết quả phải được thiết kế đồng bộ, không chỉ chạy một câu `HAVING` lúc tạo báo cáo.

**Thiết kế đáp ứng giả định:**

- Các job Spark/dbt vùng EU xử lý raw EU trong workspace EU; các job vùng VN xử lý raw VN trong workspace VN. Storage, checkpoint, logs, backup và service account được giới hạn đúng vùng; chặn log `customer_key` sang dịch vụ chưa được duyệt.
- Mỗi vùng tính aggregate và đưa qua cổng xuất có đánh giá classification, approved destination, schema và ngưỡng công bố. Finance đọc chỉ số đã duyệt từ kho trung tâm.
- Đối tác A chỉ truy cập endpoint/dataset `partner_id=A` được áp ở server theo danh tính A; đối tác B tương tự. Không trao quyền truy vấn raw, CSV từng đơn hay object storage gốc khi đề bài chỉ cho phép tổng hợp.
- Catalog/data contract ghi mục đích, owner, recipient, lineage, lịch cập nhật, hạn dùng, vùng, kênh và chính sách downstream. Các grants và API filters phải được kiểm thử **ở data plane**.
- Cấp quyền có thời hạn; khi hết hợp đồng, ngừng chia sẻ, vô hiệu hóa token/share, kiểm kê file/export/cache, xác minh xử lý bản sao theo nghĩa vụ và lưu bằng chứng kiểm thử sau thu hồi.

**Năm kiểm thử tiêu biểu:**

1. Credential A gọi API cho B → **bị từ chối**, không rò dữ liệu B qua lỗi/metadata.
2. Principal đối tác đọc raw Parquet trong bucket → **bị từ chối**.
3. Job vùng EU cố ghi raw sang bucket vùng VN → **bị chặn** theo chính sách giả định.
4. Thêm `customer_email` vào schema nguồn → field không xuất hiện trong API/aggregate mới, cảnh báo schema drift.
5. Sau khi thu hồi A, mọi endpoint/share do công ty quản lý phải từ chối quyền mới của A; ghi nhận propagation time và danh sách bản sao đã từng được chuyển.

**Điều còn phải đánh giá:** đáp ứng ngưỡng 3 khách chưa chứng minh tổng hợp không thể tái nhận diện khi có nhiều truy vấn chồng lấn, dữ liệu phụ trợ hoặc nhóm nhỏ. Phê duyệt chuyển aggregate qua vùng cũng là điều kiện độc lập với việc đã giảm chi tiết dữ liệu.

## 12. Sai lầm phổ biến khi kiểm soát chia sẻ

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ dựa vào bộ lọc `partner_id` từ request | Đối tác sửa tham số và xem dữ liệu bên khác | Bind principal được xác thực với entitlement tại server/engine |
| Chia sẻ cả bảng để người nhận tự chọn cột | Lộ PII và dữ liệu ngoài mục đích | Tối thiểu hóa cột, hàng, độ chi tiết trước khi công bố |
| Gắn nhãn catalog rồi cho rằng mọi đường đã được bảo vệ | File access/engine khác bypass policy | Kiểm tra enforcement SQL, API, broker và object storage |
| Xem dữ liệu aggregate là đương nhiên vô danh | Nhóm nhỏ hoặc nhiều truy vấn cho phép suy luận | Đánh giá rủi ro disclosure và kiểm soát tập truy vấn |
| Xem vùng lưu chính là vùng xử lý | Compute, cache, log hoặc backup đi qua vùng khác | Inventory cả storage, compute, replication, logging, DR |
| Coi mã giả `customer_key` là dữ liệu không còn nhạy cảm | Ghép bảng hoặc ánh xạ lại định danh được | Quản lý như dữ liệu có khả năng liên kết theo chính sách |
| Cấp quyền một lần rồi không thu hồi | Đối tác hết hợp đồng vẫn truy cập được | TTL, định kỳ rà soát và test tự động sau expiry |
| Chỉ thu hồi `GRANT` ở warehouse | API token, export file và bản sao vẫn tồn tại | Xử lý mọi kênh, inventory bản sao, chứng cứ xóa/giữ |
| Quên data lineage downstream | Dữ liệu nguồn nhạy cảm xuất hiện trong mart mới | Theo dõi lineage, phân loại và kiểm tra policy của output |
| Không audit hoặc chỉ audit query thành công | Không biết nỗ lực truy cập trái phép và đường phụ | Log cho phép/từ chối, định danh, kênh, vùng; bảo vệ chính log |
| Xem bảo mật mạng hoặc mã hóa là thay thế quyền sử dụng | Người nhận được xác thực vẫn xem quá nhiều dữ liệu | Kết hợp IAM, ABAC/RLS, minimization, contract và audit |
| Đặt luật vùng theo tên quốc gia mà chưa rà soát nghĩa vụ cụ thể | Quyết định kỹ thuật không phù hợp hoàn cảnh | Làm rõ chính sách và yêu cầu pháp lý/hợp đồng áp dụng cho từng luồng |

## 13. Câu hỏi ôn tập

1. Chia sẻ trong cùng công ty, chia sẻ với đối tác và truy cập liên vùng khác nhau ở những ranh giới nào?
2. Vì sao việc có quyền `SELECT` vào một view không ngăn được dữ liệu đã xuất sang CSV?
3. Một data sharing contract cần ghi những gì để nhóm kỹ thuật có thể cấu hình và kiểm thử quyền?
4. Tại sao `partner_id` từ query parameter không phải là bằng chứng đủ để lọc dữ liệu cho đối tác?
5. Phân biệt **data residency**, **processing location** và **location của người nhận** trong bài toán Spark chạy cross-region.
6. Vì sao aggregate đạt ngưỡng số khách tối thiểu vẫn có thể cần biện pháp chống suy luận?
7. Có những đường nào trong lakehouse cho phép bỏ qua row/column policy của SQL engine?
8. Khi dbt tạo một mart mới từ bảng có PII, ai phải phân loại đầu ra và policy phải được áp ở đâu?
9. Vì sao cần phân biệt **thu hồi quyền truy cập mới** và **xóa bản sao đã chia sẻ**?
10. Nêu cách dùng lineage, audit và retention để xử lý yêu cầu xóa dữ liệu hoặc kết thúc hợp đồng đối tác.

**Ghi nhớ:** Kiểm soát chia sẻ dữ liệu hiệu quả phải nối **mục đích và sự phê duyệt** với **danh tính, phạm vi cột/hàng, nơi lưu/xử lý, thời hạn và điểm thực thi thực tế**. Trong kho dữ liệu và lakehouse có Spark, dbt, batch/streaming và DataOps, mỗi đường đọc/ghi, bản sao và luồng xuyên vùng đều cần được kiểm kê, áp chính sách, kiểm thử và theo dõi suốt vòng đời.
