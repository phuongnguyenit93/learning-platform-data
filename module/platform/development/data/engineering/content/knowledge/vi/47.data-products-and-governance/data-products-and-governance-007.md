# Quản lý danh mục sản phẩm và các phụ thuộc dùng chung

## 1. Mục tiêu bài học

Một nền tảng dữ liệu không chỉ có các bảng và pipeline riêng lẻ. Nó có những sản phẩm được nhiều nhóm sử dụng, có cam kết chất lượng, người chịu trách nhiệm và những thành phần dùng chung. Một thay đổi nhỏ ở mô hình khách hàng, lịch tài chính hoặc macro dbt có thể lan tới nhiều báo cáo, mô hình dự báo và quy trình vận hành.

Trong phạm vi **DATA_ENGINEERING**, quản lý danh mục phải nối được thiết kế warehouse/lakehouse với thu thập dữ liệu theo lô hoặc thời gian thực, biến đổi bằng dbt và Spark, điều phối tác vụ, kiểm tra chất lượng, lineage và vận hành DataOps. Mục tiêu không phải lập thêm một bảng kiểm kê rồi bỏ quên, mà là biết sản phẩm nào đang phục vụ ai, dựa vào cái gì và ai cần hành động khi có thay đổi.

Sau bài học, bạn có thể:

- Phân biệt danh mục sản phẩm với catalog khám phá dữ liệu và đồ thị thực thi.
- Thiết kế hồ sơ tối thiểu cho sản phẩm, phiên bản và phụ thuộc dùng chung.
- Phân tích phạm vi ảnh hưởng trước khi thay đổi một thành phần.
- Phân công trách nhiệm, quản lý nâng cấp, loại bỏ sản phẩm trùng lặp và ngừng phiên bản cũ.
- Xây dựng các kiểm soát có thể tự động hóa mà không nhầm metadata với bằng chứng vận hành.

## 2. Đơn vị quản lý là sản phẩm, không phải mọi bảng dữ liệu

### 2.1. Sản phẩm dữ liệu là một cam kết sử dụng

Trong bài này, **sản phẩm dữ liệu** là một tập hợp dữ liệu hoặc năng lực dữ liệu có người dùng xác định, mục đích sử dụng rõ ràng, giao diện tiêu thụ được quản lý và một nhóm chịu trách nhiệm xuyên suốt vòng đời. Giao diện có thể là bảng lakehouse, view trong warehouse, tập tin xuất, topic sự kiện hoặc API.

Một sản phẩm có thể gồm nhiều mô hình dbt, job Spark và bài kiểm tra. Không cần biến mỗi bảng tạm, lớp staging hay checkpoint thành một sản phẩm độc lập. Ngược lại, một bảng quan trọng nhưng chưa có hợp đồng, chủ sở hữu và quy trình hỗ trợ cũng chưa tự nhiên trở thành sản phẩm được quản trị tốt.

Ví dụ, `fin.net_revenue` không chỉ là một bảng tổng hợp. Hồ sơ sản phẩm cần giải thích doanh thu ròng được tính thế nào, đối soát ra sao, đơn vị tiền tệ là gì, khi nào dữ liệu sẵn sàng, ai được truy cập và ai xử lý khi số liệu sai.

### 2.2. Danh mục sản phẩm phục vụ quyết định đầu tư và vận hành

Danh mục cần trả lời bốn nhóm câu hỏi:

| Nhóm câu hỏi | Ví dụ quyết định |
|---|---|
| Giá trị | Sản phẩm này phục vụ quyết định nào? Còn người dùng thực sự không? |
| Trách nhiệm | Nhóm nào chịu trách nhiệm về định nghĩa, độ tin cậy và hỗ trợ? |
| Liên kết | Sản phẩm nào phụ thuộc vào nó, ở phiên bản nào và bằng loại giao diện nào? |
| Vòng đời | Nên đầu tư thêm, hợp nhất, thay thế, hạn chế sử dụng hay ngừng cung cấp? |

Một sản phẩm ít người truy vấn chưa chắc ít giá trị: nó có thể phục vụ báo cáo cuối quý hoặc quy trình kiểm soát bắt buộc. Một sản phẩm được truy vấn nhiều cũng chưa chắc đáng nhân rộng nếu phần lớn truy vấn là tải lại dữ liệu do chất lượng kém.

## 3. Ba lớp thông tin cần nối với nhau

| Lớp | Trọng tâm | Không nên dùng thay cho |
|---|---|---|
| Danh mục sản phẩm | Giá trị, owner, cam kết, mức độ quan trọng, vòng đời và người tiêu thụ | Danh sách mọi cột hoặc mọi tác vụ |
| Catalog khám phá dữ liệu | Tìm kiếm tài sản, mô tả, schema, phân loại, quyền truy cập, lineage | Quyết định ngân sách và phê duyệt thay đổi sản phẩm |
| Metadata thực thi | Job, mô hình, lịch chạy, đầu vào thực tế, phiên bản mã, kết quả chạy | Hợp đồng nghiệp vụ và cam kết hỗ trợ |

Có thể dùng cùng một công cụ cho cả ba lớp, nhưng cần giữ rõ nguồn có thẩm quyền cho từng trường. Chẳng hạn:

- Mã sản phẩm, owner và trạng thái vòng đời do quy trình quản trị xác nhận.
- Schema vật lý và kết quả kiểm thử được lấy từ hệ thống dữ liệu hoặc pipeline.
- Quan hệ mô hình dbt được đồng bộ từ artifact đã biên dịch của đúng môi trường.
- Quan hệ giữa một bảng và báo cáo bên ngoài cần lấy từ công cụ BI hoặc được nhóm tiêu thụ đăng ký.

Dùng mã ổn định để liên kết các lớp. Đường dẫn như `warehouse.finance.net_revenue_v1` là vị trí triển khai, có thể thay đổi; `fin.net_revenue` là định danh logic cần được duy trì. Một sản phẩm có thể có nhiều bản triển khai theo môi trường hoặc khu vực, nên không được đồng nhất mã logic với một tên bảng duy nhất.

## 4. Hồ sơ tối thiểu của danh mục

### 4.1. Tách sản phẩm, phiên bản và triển khai

Thiết kế tối thiểu có thể gồm bốn loại bản ghi:

1. **Product**: định danh logic, mục đích, domain, owner, mức quan trọng, trạng thái vòng đời.
2. **ProductVersion**: giao diện, hợp đồng schema và ngữ nghĩa, phạm vi hỗ trợ, ngày công bố và chính sách ngừng hỗ trợ.
3. **Deployment**: môi trường, vị trí vật lý, phiên bản đang chạy, lịch hoặc cơ chế cập nhật, bằng chứng vận hành.
4. **Dependency**: bên tiêu thụ, bên cung cấp, ràng buộc phiên bản, loại quan hệ và điều kiện sẵn sàng.

Nhờ vậy, một bản thử nghiệm trong môi trường phát triển không bị hiểu nhầm là phụ thuộc sản xuất. Khi điều tra sự cố cũng có thể biết bản triển khai nào thực sự sử dụng một phiên bản, thay vì chỉ biết phiên bản mới nhất trong tài liệu.

### 4.2. Các trường cần thiết và ý nghĩa

| Nhóm trường | Nội dung nên có | Vì sao cần |
|---|---|---|
| Định danh | Mã sản phẩm ổn định, tên dễ đọc, domain, liên kết repository | Nối thông tin giữa hệ thống và tránh trùng tên |
| Giá trị | Trường hợp sử dụng, nhóm người dùng, quyết định được hỗ trợ | Phân biệt sản phẩm đang có giá trị với tài sản tồn đọng |
| Trách nhiệm | Nhóm owner, người liên hệ, kênh hỗ trợ, người thay thế | Tránh hồ sơ có một cá nhân đã chuyển nhóm |
| Hợp đồng | Schema, grain, khóa, đơn vị, múi giờ, định nghĩa chỉ số, chính sách dữ liệu đến muộn | Phát hiện thay đổi ngữ nghĩa dù schema không đổi |
| Độ tin cậy | SLI, SLO, thời điểm sẵn sàng, phạm vi đo và quy trình phục hồi | Định nghĩa thế nào là dùng được |
| Quản trị | Phân loại dữ liệu, mục đích dùng được phép, retention, quy trình cấp quyền | Ngăn việc tái sử dụng vượt quyền hoặc sai mục đích |
| Phụ thuộc | Đầu vào, thư viện/quy tắc dùng chung, phiên bản, độ quan trọng, fallback | Phân tích ảnh hưởng và lập kế hoạch nâng cấp |
| Vòng đời | Đề xuất, thử nghiệm, hoạt động, ngừng khuyến nghị, đã nghỉ hưu | Không để người mới chọn giao diện sắp bị loại bỏ |
| Bằng chứng | Nguồn metadata, thời điểm quan sát, lần xác minh owner, kết quả kiểm thử | Đánh giá hồ sơ còn đáng tin đến đâu |

**SLI** là phép đo, chẳng hạn tỷ lệ bản ghi hợp lệ hoặc độ trễ của watermark. **SLO** là mục tiêu đặt lên phép đo đó. Với dữ liệu theo lô, cần ghi rõ thời hạn sẵn sàng cho ngày nghiệp vụ nào; với dữ liệu streaming, cần ghi rõ cách đo độ trễ và xử lý khoảng thời gian không có sự kiện.

Không lưu bí mật kết nối hay dữ liệu cá nhân mẫu vào hồ sơ chỉ để minh họa. Một liên kết tới vị trí dữ liệu không tự cấp quyền đọc dữ liệu đó. Catalog cũng cần giới hạn người được xem metadata nhạy cảm.

### 4.3. Ví dụ hồ sơ khai báo

Ví dụ YAML dưới đây là **mô hình minh họa**, không phải định dạng bắt buộc của dbt, Spark hay một catalog cụ thể:

```yaml
product_id: fin.net_revenue
version: "1"
lifecycle: active
owner_team: finance-data
purpose: "Phân tích doanh thu ròng theo ngày nghiệp vụ"
interface:
  kind: warehouse_table
  grain: "Một dòng cho mỗi ngày nghiệp vụ và cửa hàng"
  timezone: Asia/Ho_Chi_Minh
  amount_unit: VND
  contract_ref: contracts/fin.net_revenue/v1
reliability:
  objective: "Sẵn sàng trước 07:00 cho ngày nghiệp vụ trước đó"
  measurement_ref: monitors/net-revenue-readiness
access:
  classification: internal
  approval_group: finance-data-access
  policy_ref: policies/finance-aggregate
dependencies:
  - provider: core.orders
    interface_version: "1"
    required: true
    readiness_rule: "Phân vùng ngày nghiệp vụ đã hoàn tất và qua kiểm thử"
  - provider: ref.calendar
    interface_version: "1"
    required: true
    readiness_rule: "Có ánh xạ kỳ tài chính cho ngày cần tính"
```

Một hồ sơ như vậy vẫn cần liên kết tới deployment để biết bảng vật lý ở đâu, và tới kết quả đo để chứng minh thời hạn 07:00 có được đáp ứng hay không. Việc ghi `active` không phải bằng chứng rằng pipeline đang khỏe.

## 5. Mô hình hóa phụ thuộc dùng chung

### 5.1. Không chỉ theo dõi phụ thuộc giữa các bảng

| Loại phụ thuộc | Ví dụ | Rủi ro nếu bỏ sót |
|---|---|---|
| Dữ liệu | Bảng đơn hàng, dimension khách hàng, topic thanh toán | Thiếu hoặc sai dữ liệu lan xuống nhiều sản phẩm |
| Ngữ nghĩa | Lịch tài chính, quy tắc tỷ giá, định nghĩa khách hàng hoạt động | Chỉ số lệch dù job vẫn chạy thành công |
| Mã dùng chung | Macro dbt, package kiểm thử, thư viện chuẩn hóa Spark | Một lần nâng cấp thay đổi hàng loạt mô hình |
| Thực thi | Runtime, catalog/metastore, cơ chế điều phối, dịch vụ schema | Sự cố có thể ảnh hưởng nhiều pipeline cùng lúc |
| Tài nguyên | Compute pool, quota, storage hoặc luồng đọc chung | Tranh chấp tài nguyên, tăng trễ và chi phí |
| Chính sách | Quy tắc truy cập, phân loại, retention, mục đích được phép | Sản phẩm dẫn xuất vi phạm yêu cầu quản trị |

Không phải loại nào cũng thuộc cùng một đồ thị. Có thể lưu các cạnh có kiểu và truy vấn từng lớp, hoặc dùng những đồ thị riêng được liên kết bằng định danh. Điều quan trọng là không trộn ý nghĩa của cạnh rồi suy ra ảnh hưởng sai.

### 5.2. Quy ước hướng cạnh

Bài này dùng quy ước:

> **Consumer → Provider** nghĩa là consumer phụ thuộc vào provider.

Nếu `fin.net_revenue → core.orders`, một thay đổi tại `core.orders` cần được lan theo **chiều ngược của cạnh** để tìm bên có thể bị ảnh hưởng. Ghi rõ quy ước này trên sơ đồ, trong API và trong mã; nhiều hệ thống lineage lại hiển thị mũi tên theo chiều dữ liệu chảy.

Mỗi cạnh nên có thêm:

- Phiên bản giao diện hoặc artifact được sử dụng, kèm phiên bản đã phân giải khi triển khai.
- Môi trường và phạm vi dữ liệu liên quan.
- Phụ thuộc bắt buộc hay tùy chọn; điều kiện fallback nếu có.
- Điều kiện sẵn sàng: phân vùng, watermark, chất lượng hoặc snapshot.
- Người xác nhận và thời điểm quan hệ được quan sát gần nhất.
- Nguồn bằng chứng: khai báo, phân tích mã, execution log hoặc đăng ký từ người tiêu thụ.

Một cạnh “tùy chọn” vẫn cần quy định hệ quả khi đầu vào mất. Ví dụ cho phép thiếu dữ liệu khuyến mại không đồng nghĩa được lặng lẽ thay doanh thu thiếu bằng số 0.

### 5.3. Vòng phụ thuộc và DAG

Đồ thị tác vụ trong một lần chạy thường cần tổ chức thành DAG để lập lịch được. Nếu `core.customer` chờ `fin.net_revenue`, trong khi doanh thu chờ đơn hàng và đơn hàng lại chờ khách hàng cùng kỳ, pipeline không có điểm bắt đầu hợp lệ.

Quan hệ nghiệp vụ có thể hai chiều mà không bắt buộc thực thi hai chiều trong cùng kỳ. Có thể tách dữ liệu nền khỏi sản phẩm phân tích, dùng snapshot kỳ trước với ngữ nghĩa rõ ràng hoặc xác định lại ranh giới sản phẩm. Không “sửa” vòng bằng cách bỏ cạnh khỏi catalog trong khi thực thi vẫn phụ thuộc vào nó.

## 6. Ví dụ danh mục có sáu sản phẩm

Giả sử một doanh nghiệp bán lẻ quản lý các sản phẩm sau. Để tập trung vào cấu trúc phụ thuộc, bảng này chỉ xét **một phiên bản đang hoạt động trong môi trường sản xuất** của mỗi sản phẩm.

| Mã sản phẩm | Chức năng | Owner | Phụ thuộc sản phẩm trực tiếp |
|---|---|---|---|
| `ref.calendar` | Ánh xạ ngày nghiệp vụ và kỳ tài chính | data-foundation | Không có trong ví dụ |
| `core.customer` | Định danh và thuộc tính khách hàng đã chuẩn hóa | customer-data | Không có trong ví dụ |
| `core.orders` | Đơn hàng đã chuẩn hóa | commerce-data | `ref.calendar`, `core.customer` |
| `fin.net_revenue` | Doanh thu ròng theo cửa hàng và ngày | finance-data | `core.orders`, `ref.calendar` |
| `supply.demand` | Dữ liệu phục vụ dự báo nhu cầu | supply-data | `core.orders`, `ref.calendar` |
| `bi.sales` | Bộ dữ liệu phục vụ bảng điều khiển bán hàng | analytics | `fin.net_revenue`, `core.customer` |

```mermaid
graph LR
    O[core.orders] --> C[core.customer]
    O --> K[ref.calendar]
    R[fin.net_revenue] --> O
    R --> K
    D[supply.demand] --> O
    D --> K
    B[bi.sales] --> R
    B --> C
```

*Mũi tên trong sơ đồ là consumer phụ thuộc provider, không phải hướng dữ liệu chảy.*

Quan sát quan trọng:

- `ref.calendar` không tạo doanh thu trực tiếp nhưng là phụ thuộc ngữ nghĩa dùng chung. Sai ánh xạ ngày có thể làm sai nhiều chỉ số.
- `core.customer` có hai bên tiêu thụ trực tiếp, nhưng phạm vi ảnh hưởng tiềm tàng còn bao gồm `fin.net_revenue` và `supply.demand` qua `core.orders`.
- `bi.sales` phụ thuộc `core.customer` qua cả đường trực tiếp và gián tiếp. Khi đếm sản phẩm bị ảnh hưởng, phải loại trùng.
- “Không có trong ví dụ” không có nghĩa là không có nguồn đầu vào thực tế. Hệ thống sản xuất còn cần mô tả CDC, nguồn giao dịch, tham chiếu gốc và các phụ thuộc nền tảng.

Số lượng cạnh chỉ là một tín hiệu. Một thành phần có một consumer duy nhất vẫn có thể cực kỳ quan trọng nếu consumer đó phục vụ quyết định không thể gián đoạn.

## 7. Quy trình quản lý danh mục từ lúc đề xuất đến vận hành

### 7.1. Đăng ký và kiểm tra trùng lặp

Trước khi tạo sản phẩm mới, nhóm đề xuất cần nêu người dùng, trường hợp sử dụng, grain, phạm vi lịch sử, độ trễ và lý do sản phẩm hiện có không đáp ứng. So sánh bằng ngữ nghĩa, không chỉ bằng tên bảng.

Hai sản phẩm cùng mang tên “doanh thu” có thể khác nhau hợp lệ vì một bên ghi nhận lúc đặt hàng, bên kia ghi nhận khi hoàn tất giao hàng. Ngược lại, hai tên hoàn toàn khác nhau có thể chứa cùng logic và tạo ra hai nguồn sự thật cạnh tranh.

Kết quả rà soát có thể là:

1. Dùng lại sản phẩm hiện có.
2. Bổ sung giao diện hoặc khả năng cho sản phẩm hiện có.
3. Tạo sản phẩm mới với ranh giới và lý do khác biệt rõ ràng.
4. Thử nghiệm có hạn, chưa cam kết cho consumer sản xuất.

### 7.2. Cổng sẵn sàng trước khi công bố

Một bộ tiêu chí tối thiểu cho sản phẩm hoạt động gồm:

- Owner chấp nhận trách nhiệm vận hành và có kênh hỗ trợ thực sự.
- Hợp đồng mô tả schema lẫn ngữ nghĩa, có kiểm thử tương ứng.
- Các phụ thuộc bắt buộc được đăng ký và có phiên bản hoặc cách phân giải rõ ràng.
- Quyền truy cập, phân loại và retention đã được xem xét.
- Có quan sát về độ mới, chất lượng, lỗi pipeline và chi phí phù hợp mức quan trọng.
- Có hướng dẫn khôi phục, backfill hoặc replay trong giới hạn dữ liệu còn giữ.
- Có consumer đầu tiên xác nhận cách sử dụng và giới hạn đã biết.

Cổng này nên tỷ lệ thuận với rủi ro. Một dữ liệu khám phá nội bộ có thể dùng quy trình nhẹ hơn sản phẩm phục vụ đối soát tài chính, nhưng không nên được gắn nhãn có cam kết giống nhau.

### 7.3. Rà soát định kỳ theo giá trị và rủi ro

Phân loại danh mục thành nhóm cần duy trì, đầu tư, hợp nhất hoặc nghỉ hưu. Xét đồng thời mức sử dụng, tác động khi sai, chi phí, độ tin cậy, mức độ trùng lặp và khả năng thay thế.

Chi phí nên gồm compute, lưu trữ, egress nếu có, vận hành, kiểm soát và công việc chuyển đổi của consumer. Hợp nhất giúp giảm logic trùng lặp nhưng cũng có thể tăng phụ thuộc tập trung và phạm vi sự cố. Không chọn hợp nhất chỉ vì hai sản phẩm có vài cột giống nhau.

## 8. Quản trị thành phần dùng chung và quyền quyết định

### 8.1. Dùng chung không có nghĩa là không ai sở hữu

Một lịch tài chính, macro hoặc thư viện chuẩn hóa phải có owner giống như một giao diện dữ liệu. Với các thành phần nền tảng, owner chịu trách nhiệm về năng lực dùng chung; owner của sản phẩm vẫn chịu trách nhiệm về kết quả cung cấp cho người dùng của mình.

| Hoạt động | Bên cung cấp | Bên tiêu thụ | Nhóm nền tảng/quản trị |
|---|---|---|---|
| Định nghĩa hợp đồng | Đề xuất và duy trì | Phản hồi yêu cầu, xác nhận cách dùng | Đưa ra chuẩn và hỗ trợ rà soát |
| Thay đổi không tương thích | Công bố kế hoạch và hỗ trợ chuyển đổi | Đánh giá ảnh hưởng, thử nghiệm, chuyển phiên bản | Theo dõi ngoại lệ và rủi ro liên nhóm |
| Sự cố dữ liệu | Điều tra và phục hồi đầu vào mình cung cấp | Chặn hoặc hạn chế đầu ra không đáng tin | Hỗ trợ nếu có lỗi dịch vụ dùng chung |
| Metadata và lineage | Duy trì khai báo phía cung cấp | Đăng ký điểm tiêu thụ và phụ thuộc ngoài pipeline | Đồng bộ, phát hiện thiếu và báo sai lệch |
| Nghỉ hưu phiên bản | Chuẩn bị phương án và bằng chứng sẵn sàng | Xác nhận đã chuyển hoặc không còn dùng | Kiểm tra điều kiện đóng và ngoại lệ |

Cần thống nhất ai có quyền chấp nhận rủi ro khi consumer chưa chuyển kịp. Không để một nhóm tự ngừng giao diện được nhiều domain dùng mà không có cơ chế xử lý bất đồng.

### 8.2. Hợp đồng phải bao gồm ngữ nghĩa

Ví dụ thay `customer_id` từ định danh khách mua sang định danh tài khoản thanh toán có thể giữ nguyên tên cột và kiểu chuỗi, nhưng phá vỡ join, tính duy nhất và ý nghĩa của phân khúc khách hàng.

Các thay đổi cần đánh giá gồm:

- Xóa, đổi tên, đổi kiểu hoặc đổi khả năng null của trường.
- Đổi grain, khóa, quy tắc khử trùng lặp, đơn vị hoặc múi giờ.
- Đổi quy tắc xử lý hủy đơn, hoàn tiền, dữ liệu đến muộn hoặc cập nhật lịch sử.
- Thay thời điểm sẵn sàng hoặc thời hạn giữ dữ liệu.
- Đổi quyền truy cập, phân loại hoặc giới hạn mục đích sử dụng.

Thêm một cột thường ít rủi ro hơn xóa cột nhưng không tự động tương thích: consumer có thể đọc theo vị trí, dùng `SELECT *`, kiểm tra schema tuyệt đối hoặc xuất định dạng cố định. Nhãn phiên bản và quy ước tăng phiên bản giúp truyền đạt ý định, nhưng không thay thế kiểm thử consumer.

### 8.3. Quy trình nâng cấp phụ thuộc dùng chung

Một quy trình an toàn thường đi qua các bước:

1. Chốt phạm vi thay đổi và hợp đồng cần duy trì.
2. Chụp trạng thái dependency đã phân giải của deployment hiện tại.
3. Tìm consumer trực tiếp, gián tiếp và điểm tiêu thụ chưa được máy phát hiện.
4. Chạy kiểm thử schema, ngữ nghĩa, chất lượng và hiệu năng trong môi trường phù hợp.
5. Công bố giao diện mới hoặc phát hành song song khi cần.
6. Cho consumer đại diện thử trước, rồi mở rộng có kiểm soát.
7. Theo dõi chênh lệch dữ liệu, độ trễ, lỗi và chi phí.
8. Đóng phiên bản cũ khi bằng chứng chuyển đổi đạt yêu cầu.

Với package hoặc macro dbt, cần biết phiên bản đã được dùng để biên dịch và xây dựng mô hình. Với Spark, thay thư viện chung có thể làm khác kết quả parse thời gian, khử trùng lặp hoặc xử lý null. Giữ bản khóa phụ thuộc và thông tin build giúp tái hiện kết quả; chỉ ghi một khoảng phiên bản được phép là chưa đủ.

Rollback mã không luôn khôi phục được dữ liệu đã bị viết sai. Kế hoạch phục hồi phải xét snapshot, dữ liệu nguồn còn giữ, ảnh hưởng ghi đè, phạm vi backfill và khả năng chạy lại có tính lặp an toàn.

## 9. Phân tích phạm vi ảnh hưởng bằng đồ thị

### 9.1. Tập ứng viên, không phải kết luận chắc chắn

Phạm vi ảnh hưởng tiềm tàng gồm consumer trực tiếp và consumer bắc cầu của thành phần thay đổi. Sau đó cần lọc theo phiên bản, môi trường, trường dữ liệu được dùng và tính chất thay đổi.

Ví dụ, một thay đổi chỉ tác động v2 không nhất thiết ảnh hưởng deployment đang khóa ở v1. Một bảng dùng cùng runtime có thể nằm ngoài lineage dữ liệu nhưng vẫn bị ảnh hưởng khi runtime đó lỗi. Vì vậy, phân tích cần chọn đúng lớp đồ thị.

### 9.2. Ví dụ Python tự chứa

Đoạn mã dưới đây minh họa cách tìm consumer bắc cầu trên danh mục sáu sản phẩm. Nó không kết nối nền tảng dữ liệu và không triển khai thay đổi. Trong ví dụ, mỗi node đại diện đúng một phiên bản sản xuất đang hoạt động.

```python
from collections import defaultdict, deque

# consumer -> các provider trực tiếp
requires = {
    "ref.calendar": set(),
    "core.customer": set(),
    "core.orders": {"ref.calendar", "core.customer"},
    "fin.net_revenue": {"core.orders", "ref.calendar"},
    "supply.demand": {"core.orders", "ref.calendar"},
    "bi.sales": {"fin.net_revenue", "core.customer"},
}

# Đảo cạnh để đi từ provider đến các consumer.
consumers = defaultdict(set)
for consumer, providers in requires.items():
    for provider in providers:
        consumers[provider].add(consumer)


def impacted_by(changed_product):
    if changed_product not in requires:
        raise ValueError("Sản phẩm chưa có trong danh mục")

    visited = {changed_product}
    queue = deque([changed_product])
    affected = set()

    while queue:
        provider = queue.popleft()
        for consumer in consumers[provider]:
            if consumer not in visited:
                visited.add(consumer)
                affected.add(consumer)
                queue.append(consumer)

    return sorted(affected)


print(impacted_by("core.customer"))
# ['bi.sales', 'core.orders', 'fin.net_revenue', 'supply.demand']
```

Tập `visited` ngăn đi lặp vô hạn nếu metadata có vòng và ngăn đếm trùng. Tuy vậy, việc thuật toán kết thúc không chứng minh đồ thị hợp lệ; kiểm tra vòng phụ thuộc vẫn là một bước riêng. Bản thân sản phẩm thay đổi cũng cần kiểm thử, dù hàm chỉ trả về consumer của nó.

Trong hệ thống thật, node hoặc cạnh phải mang phiên bản và môi trường. Không nên lấy toàn bộ các phiên bản lịch sử cùng lúc rồi kết luận mọi consumer đang hoạt động đều bị ảnh hưởng. Khi một node hoặc cạnh chưa có metadata, kết quả phải được ghi là chưa đầy đủ, không được hiểu là “không có phụ thuộc”.

### 9.3. Từ kết quả kỹ thuật thành kế hoạch hành động

Với thay đổi ở `core.customer`, bốn sản phẩm trả về là tập ứng viên cần đánh giá. Kế hoạch còn cần:

- Owner liên hệ và người chịu trách nhiệm xác minh từng sản phẩm.
- Hợp đồng hoặc cột được consumer sử dụng.
- Mức quan trọng và thời hạn nghiệp vụ sắp tới.
- Kiểm thử cần chạy và tiêu chí chấp nhận.
- Thứ tự triển khai, khoảng thời gian chạy song song và điều kiện dừng.
- Cách phục hồi dữ liệu đã bị tác động.

Không chỉ gửi cảnh báo cho tất cả owner rồi coi như quản trị xong. Kết quả cuối phải là các quyết định và bằng chứng có thể truy vết.

## 10. Nối danh mục với điều phối, chất lượng và quan sát

### 10.1. “Job thành công” chưa đủ để consumer được dùng dữ liệu

Một tác vụ có thể chạy thành công trên đầu vào cũ, một phân vùng chưa hoàn tất hoặc snapshot không cùng kỳ với các đầu vào khác. Điều kiện sẵn sàng nên kết hợp:

- Đầu vào đúng ngày nghiệp vụ, snapshot hoặc khoảng watermark cần thiết.
- Các bài kiểm tra bắt buộc đã đạt.
- Không có cảnh báo nghiêm trọng chưa được xử lý theo chính sách.
- Giao diện và quyền truy cập phù hợp với deployment của consumer.

Ví dụ, `fin.net_revenue` cần cả đơn hàng ngày D đã hoàn tất và ánh xạ lịch cho ngày D. Chỉ nhìn trạng thái xanh của job `core.orders` mà không kiểm tra ngày D có thể xuất báo cáo thiếu.

Với streaming, watermark và chính sách dữ liệu đến muộn cần thống nhất. Consumer không nên suy ra rằng mọi sự kiện trước thời điểm hiện tại đều đã đầy đủ chỉ vì luồng vẫn tiếp tục phát bản ghi.

### 10.2. Độ mới phải được đo xuyên chuỗi

Xét một chuỗi minh họa có cùng mốc sự kiện nguồn:

- Sự kiện nguồn phát sinh lúc 08:00.
- Bản ghi tương ứng xuất hiện trong `core.orders` lúc 08:12.
- Có trong `fin.net_revenue` lúc 08:24.
- Có thể truy vấn qua `bi.sales` lúc 08:28.

Độ trễ đầu cuối là **28 phút**, không phải 12 phút chỉ vì riêng công đoạn cuối của doanh thu mất 12 phút. Trong chuỗi này, các khoảng nối tiếp là 12 + 12 + 4 = 28 phút. Phép cộng có ý nghĩa vì cùng truy dấu một sự kiện và các mốc liên tiếp; không được tùy tiện cộng các chỉ số độ mới khác loại hoặc các nhánh chạy song song.

Nếu mục tiêu đầu cuối là 30 phút thì còn 2 phút dư địa trong lần quan sát này. Điều đó không đủ để kết luận hệ thống luôn đạt SLO; phải đo trên cửa sổ và tỷ lệ thành công đã quy định. Không tự nhân các tỷ lệ sẵn sàng của từng thành phần khi chưa xét tương quan sự cố và cách định nghĩa chỉ số.

### 10.3. Thu thập lineage từ nhiều nguồn

Có thể kết hợp:

- Artifact dbt để lấy quan hệ giữa mô hình và nguồn đã khai báo.
- Metadata job Spark và thông tin dataset đọc/ghi ở thời điểm chạy.
- Metadata điều phối để nối tác vụ, lịch chạy và kết quả.
- Công cụ BI để phát hiện bảng, view và báo cáo được sử dụng.
- Đăng ký thủ công có xác nhận cho tập tin xuất, truy vấn động hoặc consumer bên ngoài chưa tích hợp.

Lineage tĩnh có thể thiếu SQL động; log truy vấn có thể thiếu hoạt động ngoài cửa sổ giữ log; đăng ký thủ công có thể lỗi thời. Mỗi quan hệ nên giữ nguồn bằng chứng và thời điểm xác minh để người dùng hiểu độ tin cậy của đồ thị.

Không gộp phụ thuộc giữa dữ liệu, mã và hạ tầng thành một chỉ số không giải thích được. Khi sự cố xảy ra, cần biết phải sửa hợp đồng dữ liệu, rollback package hay giải phóng tài nguyên dùng chung.

## 11. Ngừng cung cấp và di chuyển consumer

Một sản phẩm hoặc phiên bản chỉ nên nghỉ hưu sau một quá trình có kiểm chứng:

1. Ghi lý do, giao diện thay thế và khác biệt ngữ nghĩa.
2. Chặn đăng ký consumer mới vào giao diện sắp ngừng, trừ ngoại lệ được duyệt.
3. Liệt kê consumer từ đăng ký, lineage, lịch tác vụ và lịch sử sử dụng phù hợp.
4. Thống nhất kế hoạch chuyển đổi, người chịu trách nhiệm và tiêu chí đối soát.
5. Chạy song song hoặc cung cấp adapter khi chi phí và rủi ro cho phép.
6. Xác nhận consumer đã chuyển, xử lý ngoại lệ còn lại và giữ phương án phục hồi phù hợp.
7. Ngừng giao diện theo chính sách; lưu hồ sơ và lineage cần thiết cho truy vết.

Không dùng quy tắc “30 ngày không thấy truy vấn thì xóa” như bằng chứng duy nhất. Một consumer chạy cuối quý có thể không xuất hiện trong cửa sổ đó. Thời gian thông báo và thời gian quan sát phải bao phủ nhịp sử dụng, thời gian cần để thử nghiệm và các kỳ nghiệp vụ quan trọng.

Nghỉ hưu sản phẩm không đồng nghĩa xóa ngay dữ liệu vật lý. Retention, yêu cầu kiểm toán, quyền truy cập và chi phí lưu trữ phải được xử lý riêng. Ngược lại, giữ dữ liệu để lưu trữ không có nghĩa giao diện đó tiếp tục được hỗ trợ cho người dùng mới.

## 12. Đo sức khỏe danh mục và tránh quản trị hình thức

| Chỉ số hoặc câu hỏi | Cách dùng hữu ích | Cạm bẫy |
|---|---|---|
| Tỷ lệ sản phẩm hoạt động có owner đã xác nhận | Phát hiện trách nhiệm bị bỏ trống | Có tên owner nhưng không ai nhận xử lý |
| Tỷ lệ hợp đồng có kiểm thử và bằng chứng gần đây | Ưu tiên bổ sung kiểm soát | Có đường dẫn hợp đồng nhưng kiểm thử không chạy |
| Phụ thuộc chưa xác minh hoặc quá hạn rà soát | Cải thiện độ tin cậy của đồ thị | Báo 100% coverage từ một tập cạnh vốn đã thiếu |
| Consumer còn dùng phiên bản sắp ngừng | Theo dõi chuyển đổi và ngoại lệ | Chỉ đếm số consumer, bỏ qua consumer quan trọng |
| Sự cố ở thành phần dùng chung và phạm vi lan truyền | Chọn điểm cần tăng khả năng phục hồi | Chỉ đếm incident mà bỏ tác động nghiệp vụ |
| Chi phí trên trường hợp sử dụng có giá trị | Đánh giá đầu tư và hợp nhất | Chỉ nhìn chi phí compute hoặc số truy vấn |
| Độ cũ của metadata | Chọn nơi cần xác minh lại | Đồng bộ timestamp nhưng nội dung chưa được kiểm tra |

Nếu tính độ bao phủ lineage, phải nói rõ mẫu số: trên tập sản phẩm nào, loại quan hệ nào, môi trường nào và bằng phương pháp phát hiện nào. “Đã thu được 90 trong 100 cạnh đã biết” không chứng minh đã phát hiện 90% tổng số phụ thuộc thực tế.

Các lỗi thiết kế thường gặp:

- **Chỉ có danh sách bảng:** bổ sung người dùng, hợp đồng, owner và vòng đời thay vì tăng số cột mô tả vô hạn.
- **Mọi sản phẩm đều ưu tiên cao nhất:** xây tiêu chí dựa trên hậu quả gián đoạn và thời hạn khôi phục, có owner chấp nhận.
- **Phụ thuộc dùng chung nhưng nâng cấp tự do:** quản lý bản phát hành, phiên bản đã phân giải và thử nghiệm consumer.
- **Chặn mọi thay đổi bằng phê duyệt trung tâm:** tự động hóa kiểm tra tương thích và dành rà soát sâu cho thay đổi rủi ro.
- **Catalog đúng lúc ra mắt rồi lỗi thời:** cập nhật trong quy trình build/deploy, đối chiếu với thực thi và xác minh định kỳ.
- **Chỉ xem fan-out kỹ thuật:** kết hợp mức quan trọng, quyền sử dụng, chất lượng và khả năng phục hồi của consumer.

## 13. Bài tập thực hành

### 13.1. Đề bài

Dùng đúng danh mục sáu sản phẩm ở mục 6 và quy ước consumer → provider. Giả sử tất cả đang dùng phiên bản 1 trong sản xuất. Không có phụ thuộc sản phẩm nào khác trong phạm vi bài tập.

Nhóm `customer-data` đề xuất thay ngữ nghĩa `customer_id` trong `core.customer` từ khách mua sang tài khoản thanh toán. Tên cột và kiểu chuỗi giữ nguyên. Đồng thời, một đề xuất khác muốn thêm phụ thuộc cùng kỳ `core.customer → fin.net_revenue` để gắn nhãn khách hàng theo doanh thu.

Hãy thực hiện:

1. Liệt kê consumer trực tiếp và consumer bắc cầu có thể bị ảnh hưởng bởi thay đổi `core.customer`; đếm mỗi sản phẩm một lần.
2. Giải thích tại sao kiểm tra schema đơn thuần không đủ.
3. Chỉ ra vòng phụ thuộc được tạo bởi đề xuất thứ hai.
4. Đề xuất một cách tách mô hình để không tạo vòng thực thi cùng kỳ.
5. Lập ít nhất năm điều kiện cần đạt trước khi ngừng giao diện khách hàng cũ.
6. Chọn ba trường metadata cần bổ sung nếu danh mục hiện tại mới chỉ có mã sản phẩm và tên owner.

### 13.2. Tự đối chiếu

**Câu 1:** Consumer trực tiếp là `core.orders` và `bi.sales`. Tập consumer bị ảnh hưởng tiềm tàng gồm **bốn** sản phẩm: `core.orders`, `fin.net_revenue`, `supply.demand`, `bi.sales`. Không đếm `bi.sales` hai lần. `ref.calendar` là provider khác, không trở thành consumer của `core.customer` trong đồ thị này.

**Câu 2:** Kiểu chuỗi vẫn hợp lệ nhưng grain và ý nghĩa định danh đã đổi. Cần kiểm tra tính duy nhất, quan hệ join, quy tắc gộp tài khoản, phân khúc và kết quả nghiệp vụ tại consumer. Các kiểm tra null và kiểu dữ liệu không chứng minh được tương thích ngữ nghĩa.

**Câu 3:** Một vòng là `core.customer → fin.net_revenue → core.orders → core.customer`. Nếu cả ba đều chờ đầu ra cùng kỳ, không có thứ tự chạy hợp lệ.

**Câu 4:** Có thể giữ `core.customer` là dữ liệu định danh nền, rồi tạo một sản phẩm phân khúc riêng phụ thuộc vào cả khách hàng và doanh thu. Không cho dữ liệu định danh nền phụ thuộc ngược vào sản phẩm phân khúc. Nếu cần dùng snapshot kỳ trước, phải định nghĩa rõ độ trễ và chấp nhận nghiệp vụ, không chỉ thêm độ trễ để che vòng.

**Câu 5:** Các điều kiện hợp lý gồm hợp đồng mới được công bố; consumer được xác định đủ trong phạm vi; owner xác nhận kế hoạch; kiểm thử consumer và đối soát dữ liệu đạt; quyền truy cập đã chuyển; lịch chạy định kỳ được kiểm chứng; ngoại lệ được phê duyệt; có phương án phục hồi và không còn consumer sản xuất chưa xử lý. Danh sách phải phù hợp nhịp sử dụng, không chỉ dựa trên một cửa sổ truy vấn ngắn.

**Câu 6:** Ba lựa chọn tốt là hợp đồng/giao diện có phiên bản, dependency có môi trường và phiên bản đã phân giải, cùng cam kết sẵn sàng có cách đo. Có thể chọn mục đích sử dụng hoặc phân loại dữ liệu nếu rủi ro cụ thể đòi hỏi. Điều quan trọng là giải thích trường đó hỗ trợ quyết định nào, không chỉ tăng độ đầy đủ hình thức.

## 14. Tóm tắt

Quản lý danh mục sản phẩm dữ liệu là quản lý giá trị, trách nhiệm, hợp đồng và vòng đời trong một mạng phụ thuộc. Catalog giúp tìm dữ liệu, lineage giúp nhìn quan hệ, còn bằng chứng vận hành giúp xác nhận các cam kết có thực sự được giữ hay không.

Một danh mục có ích phải trả lời được: **sản phẩm phục vụ ai, ai chịu trách nhiệm, giao diện nào đang được dùng, thay đổi sẽ ảnh hưởng đến đâu và điều kiện nào cho phép chuyển đổi hoặc nghỉ hưu an toàn**. Khi các câu trả lời này được gắn vào quy trình dbt, Spark, điều phối và DataOps, danh mục mới trở thành công cụ vận hành thay vì một kho mô tả tĩnh.

