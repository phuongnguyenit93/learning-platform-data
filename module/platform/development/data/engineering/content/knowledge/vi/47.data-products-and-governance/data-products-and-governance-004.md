# Phối hợp quản trị tập trung với trách nhiệm phân tán theo miền

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt quyền quyết định của quản trị trung tâm, trách nhiệm của miền nghiệp vụ và trách nhiệm của nền tảng dữ liệu.
- Thiết kế mô hình quản trị liên kết, trong đó các miền tự xây dựng sản phẩm dữ liệu nhưng vẫn tuân thủ những quy tắc chung có thể kiểm chứng.
- Gắn hợp đồng dữ liệu, phân quyền, chất lượng, nguồn gốc dữ liệu và quy trình thay đổi vào pipeline batch hoặc streaming.
- Xử lý ngoại lệ và sự cố mà không biến nhóm trung tâm thành nơi duyệt thủ công mọi thay đổi.

Trong kỹ thuật dữ liệu, mô hình này phải hoạt động trên kho dữ liệu, lakehouse, dbt, Spark và hệ thống điều phối thực tế. Một sơ đồ tổ chức đẹp chưa đủ: phải biết ai có quyền quyết định, ai triển khai kiểm soát và bằng chứng nào chứng minh kiểm soát đã chạy.

## 1. Vì sao không thể chỉ tập trung hoặc chỉ phân tán?

### 1.1. Quản trị tập trung hoàn toàn

Một nhóm trung tâm định nghĩa schema, duyệt mọi yêu cầu truy cập, kiểm tra mọi pipeline và quyết định cách tính mọi chỉ số. Mô hình này tạo sự nhất quán ban đầu, nhưng thường gặp ba giới hạn:

1. Nhóm trung tâm không hiểu đầy đủ ngữ nghĩa của từng miền như đơn hàng, khách hàng hoặc thanh toán.
2. Hàng đợi phê duyệt tăng theo số nhóm và số sản phẩm dữ liệu.
3. Miền tạo dữ liệu có thể coi chất lượng là việc của đội dữ liệu trung tâm, dù lỗi phát sinh từ hệ thống nguồn của mình.

Ví dụ, đội trung tâm thấy trường `cancelled_at` bị thiếu nhưng không thể tự quyết định một đơn hàng hoàn tiền có đồng nghĩa với hủy đơn hay không. Đây là câu hỏi nghiệp vụ cần chủ sở hữu miền trả lời.

### 1.2. Phân tán hoàn toàn

Mỗi miền tự đặt tiêu chuẩn, cách cấp quyền và cách công bố dữ liệu. Tốc độ cục bộ có thể cao nhưng toàn hệ thống trở nên khó kết nối:

- Cùng một khái niệm có nhiều định nghĩa mà không ghi rõ khác biệt.
- Không xác định được chủ sở hữu khi dữ liệu đi qua nhiều pipeline.
- Một bảng trong catalog được ghi là đã hạn chế truy cập, nhưng bản sao trong vùng xuất file lại mở rộng quyền.
- Nhóm tiêu thụ không biết dữ liệu nào là giao diện được hỗ trợ và dữ liệu nào chỉ là bảng trung gian.

### 1.3. Mô hình quản trị liên kết

**Quản trị liên kết** kết hợp quy tắc chung với quyền tự chủ theo miền:

> Trung tâm quy định các điều kiện bắt buộc và cách chứng minh tuân thủ; miền chịu trách nhiệm về ý nghĩa, chất lượng và vòng đời sản phẩm; nền tảng cung cấp cơ chế thực thi dùng chung.

Không phải mọi quyết định đều cần họp liên miền. Những quyết định có tác động rộng, như tiêu chuẩn phân loại dữ liệu hoặc định danh khách hàng dùng chung, cần phối hợp. Những quyết định cục bộ nằm trong ranh giới đã thống nhất nên được miền tự thực hiện.

| Khía cạnh | Cần nhất quán toàn tổ chức | Có thể giao cho miền |
|---|---|---|
| Định danh | Quy tắc mã sản phẩm, cách tham chiếu chủ sở hữu | Tên mô hình nội bộ phù hợp quy ước |
| Bảo mật | Mức phân loại, cấm chia sẻ trái phép, yêu cầu nhật ký | Nhóm người dùng nghiệp vụ được đề nghị truy cập |
| Hợp đồng | Các trường metadata bắt buộc, quy tắc phiên bản | Schema và ngữ nghĩa của sản phẩm thuộc miền |
| Chất lượng | Cách biểu diễn SLO và bằng chứng kiểm tra | Ngưỡng chất lượng phù hợp mục đích sử dụng |
| Nền tảng | Danh tính dịch vụ, cơ chế cấp quyền, quan sát vận hành | SQL, mô hình dbt hoặc tác vụ Spark trong phạm vi hỗ trợ |
| Liên thông | Chuẩn thời gian, đơn vị, tham chiếu dữ liệu dùng chung | Đặc trưng riêng không làm sai các chuẩn liên thông |

Sự tự chủ không bao gồm quyền bỏ qua chính sách chung. Ngược lại, tiêu chuẩn chung không nên bắt mọi miền có cùng một mô hình dữ liệu hoặc cùng một SLO.

## 2. Bốn vai trò và ranh giới quyết định

### 2.1. Nhóm quản trị, bảo mật và các chức năng kiểm soát

Nhóm trung tâm duy trì các chính sách có hiệu lực toàn tổ chức, chẳng hạn:

- Hệ thống phân loại dữ liệu và cách xử lý từng mức.
- Điều kiện cấp quyền, thu hồi quyền và rà soát quyền định kỳ.
- Yêu cầu về lưu giữ, xóa, nhật ký truy cập và bằng chứng tuân thủ.
- Quy tắc công bố sản phẩm, quản lý phiên bản và xử lý ngoại lệ.
- Diễn giải yêu cầu pháp lý hoặc ràng buộc hợp đồng với bộ phận có thẩm quyền.

Nhóm này không tự phát minh ý nghĩa của trường nghiệp vụ. Thời hạn lưu giữ cũng không nên được sao chép tùy tiện từ một ví dụ kỹ thuật: phải dựa trên nghĩa vụ áp dụng, mục đích sử dụng và chính sách đã được phê duyệt.

### 2.2. Miền nghiệp vụ sở hữu sản phẩm dữ liệu

Miền cần chỉ định một chủ sở hữu có khả năng quyết định và một nhóm vận hành cụ thể. Chủ sở hữu chịu trách nhiệm cuối cùng về:

- Dữ liệu biểu diễn điều gì, hạt dữ liệu là gì và trường hợp nào bị loại trừ.
- Nguồn nào là nguồn có thẩm quyền.
- Hợp đồng, mức chất lượng đã cam kết và cách liên hệ khi có sự cố.
- Đề nghị cấp quyền theo mục đích sử dụng, trong giới hạn chính sách chung.
- Thay đổi, thông báo ngừng hỗ trợ và xử lý vấn đề từ người tiêu thụ.

Một tên nhóm trong catalog không đủ nếu không có người trực hoặc cơ chế chuyển giao trách nhiệm khi nhân sự thay đổi.

### 2.3. Nhóm nền tảng dữ liệu

Nền tảng cung cấp đường đi chuẩn để các miền không phải tự xây lại mọi kiểm soát:

- Mẫu pipeline và kiểm tra CI/CD.
- Cấp danh tính dịch vụ với quyền tối thiểu.
- Catalog, thu thập lineage, nhật ký và dashboard vận hành.
- Cơ chế thực thi quyền ở catalog, cơ sở dữ liệu, engine truy vấn và nơi lưu trữ.
- Công cụ chất lượng, điều phối, quản lý secret và triển khai chính sách.

Nền tảng chịu trách nhiệm về độ tin cậy của các cơ chế này, không mặc nhiên chịu trách nhiệm về định nghĩa nghiệp vụ trong mọi bảng.

### 2.4. Nhóm tiêu thụ dữ liệu

Nhóm tiêu thụ cần sử dụng đúng giao diện công bố, khai báo nhu cầu quan trọng và không tự mở rộng phạm vi chia sẻ. Một bản sao sang hệ thống khác vẫn là dữ liệu cần được quản trị, không phải dữ liệu đã thoát khỏi chính sách.

Người tiêu thụ cũng có trách nhiệm kiểm tra tính phù hợp với bài toán của mình. Sản phẩm đạt SLO kỹ thuật không có nghĩa là phù hợp để quyết định tài chính, huấn luyện mô hình hay báo cáo một chỉ số chưa được định nghĩa trong hợp đồng.

## 3. Dùng quyền quyết định trước, dùng RACI sau

RACI là bảng phân công gồm **R** thực hiện, **A** chịu trách nhiệm cuối cùng, **C** được tham vấn và **I** được thông báo. Mỗi hoạt động dưới đây có một A để tránh tình trạng “mọi người cùng chịu trách nhiệm” nhưng không ai ra quyết định.

| Hoạt động | Quản trị trung tâm | Chủ sở hữu/đội miền | Nền tảng | Nhóm tiêu thụ |
|---|---|---|---|---|
| Ban hành chuẩn phân loại dữ liệu | A/R | C | C | I |
| Xác định ngữ nghĩa và hạt của sản phẩm | C | A/R | I | C |
| Phân loại trường theo chuẩn chung | C | A/R | C | I |
| Xây cơ chế chặn quyền không hợp lệ | C | C | A/R | I |
| Xây pipeline và kiểm tra nghiệp vụ | I | A/R | C | C |
| Phê duyệt mục đích truy cập thông thường theo chính sách | C | A/R | I | R |
| Triển khai quyền đã được phê duyệt | I | C | A/R | I |
| Chấp thuận ngoại lệ chính sách | A/R | R | C | I |
| Phục hồi lỗi dữ liệu của sản phẩm | C | A/R | C | I |
| Phục hồi lỗi dịch vụ nền tảng | I | C | A/R | I |

Trong bảng này, nhóm tiêu thụ là R ở bước nộp nhu cầu và mục đích sử dụng, không phải tự phê duyệt cho mình. Với dữ liệu nhạy cảm hoặc trường hợp đặc biệt, chính sách có thể yêu cầu thêm phê duyệt của bảo mật hoặc pháp chế. Khi đó cần tách thành một hoạt động phê duyệt riêng, không âm thầm bỏ qua điều kiện vì chủ sở hữu miền đã đồng ý.

Một hội đồng quản trị liên miền nên giải quyết xung đột chính sách, chuẩn liên thông và ưu tiên chung. Hội đồng không nên trở thành nơi duyệt từng cột mới trong bảng nội bộ.

## 4. Ví dụ xuyên suốt: sản phẩm trạng thái đơn hàng theo giờ

Giả sử một doanh nghiệp thương mại điện tử có ba miền: Đơn hàng, Khách hàng và Tài chính. Miền Đơn hàng công bố `order_status_hourly_v1` để bộ phận vận hành và logistics theo dõi tiến trình xử lý đơn.

### 4.1. Phạm vi và hợp đồng tối thiểu

- **Hạt dữ liệu:** một dòng cho mỗi `order_id`, biểu diễn trạng thái mới nhất đã được pipeline chấp nhận.
- **Nguồn có thẩm quyền:** sự kiện trạng thái từ hệ thống Đơn hàng.
- **Khóa sự kiện nguồn:** `event_id`, dùng phát hiện việc nhận lặp cùng sự kiện.
- **Thứ tự thay đổi:** `status_version` tăng trong phạm vi một đơn hàng; không dùng thời điểm nhận sự kiện làm thứ tự nghiệp vụ.
- **Mục đích:** theo dõi vận hành đơn hàng; không phải nguồn tự động xác định doanh thu đã ghi nhận.
- **Danh tính khách hàng:** chỉ công bố `customer_ref` theo phạm vi được duyệt, không kèm tên, số điện thoại hoặc địa chỉ.

| Trường công bố | Ý nghĩa | Kiểm soát chính |
|---|---|---|
| `order_id` | Khóa đơn hàng trong miền Đơn hàng | Không rỗng, duy nhất ở đầu ra |
| `customer_ref` | Tham chiếu khách hàng đã được kiểm soát | Hạn chế truy cập theo phân loại |
| `order_status` | Trạng thái được miền Đơn hàng định nghĩa | Thuộc tập giá trị được hợp đồng cho phép |
| `status_version` | Phiên bản trạng thái trong từng đơn | Không giảm khi cập nhật trạng thái |
| `status_changed_at` | Thời gian thay đổi ở nguồn, UTC | Giữ nguyên ngữ nghĩa nguồn |
| `ingested_at` | Thời gian nền tảng nhận sự kiện, UTC | Phục vụ quan sát pipeline |

`customer_ref` đã thay thế định danh trực tiếp vẫn có thể liên kết ngược với một cá nhân. Không được coi token hoặc mã tham chiếu là dữ liệu vô danh chỉ vì không nhìn thấy tên khách hàng.

Nếu một sự kiện có cùng `order_id` và `status_version` nhưng nội dung khác nhau, pipeline phải đưa vào luồng xử lý xung đột theo hợp đồng. Chọn ngẫu nhiên một bản ghi hoặc chọn bản đến sau sẽ che giấu vấn đề ở nguồn. Miền phải định nghĩa thêm cách xử lý xóa, dữ liệu đến muộn và sửa sai nếu hệ thống nguồn hỗ trợ các hành vi đó.

### 4.2. Ai quyết định điều gì trong ví dụ?

- Miền Đơn hàng định nghĩa trạng thái, quy tắc xử lý sự kiện và chất lượng đầu ra.
- Miền Khách hàng chịu trách nhiệm về ý nghĩa và khả năng sử dụng của `customer_ref` do mình cung cấp.
- Nhóm trung tâm quy định `customer_ref` thuộc mức phân loại nào và điều kiện chia sẻ.
- Nhóm nền tảng thực thi quyền, thu thập log và cung cấp cảnh báo.
- Miền Tài chính tự chịu trách nhiệm cho sản phẩm doanh thu của mình. Việc đọc trạng thái đơn hàng không chuyển quyền sở hữu định nghĩa doanh thu sang miền Đơn hàng.

Một sản phẩm có thể phụ thuộc nhiều miền nhưng vẫn cần một chủ sở hữu đầu ra rõ ràng. Chủ sở hữu đầu ra quản lý cam kết với người tiêu thụ; đồng thời phải quản lý hợp đồng phụ thuộc với các nguồn đầu vào.

## 5. Biến quy tắc thành cơ chế kiểm chứng

### 5.1. Ba lớp kiểm soát

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Phòng ngừa | Làm sao ngăn vi phạm trước khi công bố? | CI từ chối hợp đồng thiếu owner hoặc phân loại |
| Phát hiện | Làm sao biết vi phạm đã xảy ra? | Kiểm tra quyền thực tế khác với quyền đã phê duyệt |
| Khắc phục | Làm sao giảm tác động và phục hồi? | Thu hồi quyền sai, dừng xuất dữ liệu, tái xử lý có kiểm soát |

Các lớp này bổ sung nhau. Một kiểm tra CI thành công không chứng minh rằng quyền trên hệ thống chạy thực tế không bị thay đổi ngoài quy trình.

### 5.2. Hợp đồng có cấu trúc

Ví dụ dưới đây là **định dạng minh họa**, không phải cú pháp chuẩn của dbt, Spark hay một sản phẩm catalog cụ thể:

```yaml
product_id: orders.order_status_hourly
contract_version: 1.0.0
owner_team: orders-data
support_route: orders-data-oncall
grain: one row per order_id
classification: restricted
allowed_purposes:
  - order_operations
interface:
  name: order_status_hourly_v1
  primary_key: [order_id]
required_controls:
  - approved_access
  - runtime_access_audit
  - lineage_capture
  - quality_gate
freshness:
  indicator: source_checkpoint_processing_lag
  threshold_minutes: 30
  target_percent: 99
  window: rolling_24_hours
change_policy:
  breaking_change: new_major_interface
```

Metadata như `allowed_purposes` mô tả yêu cầu chứ không tự thực thi yêu cầu. Nó cần được ánh xạ sang cơ chế phê duyệt, cấp quyền, ràng buộc truy cập và kiểm tra sử dụng phù hợp. Chỉ ghi nhãn `restricted` trong catalog không khóa được file ở kho đối tượng.

### 5.3. Chính sách dưới dạng mã

Chính sách dưới dạng mã giúp tổ chức kiểm tra nhất quán và lưu lịch sử thay đổi. Có thể hình dung một cổng công bố như sau:

```text
khi nhận yêu cầu công bố sản phẩm:
    kiểm tra chủ sở hữu còn hiệu lực
    kiểm tra hợp đồng đủ trường bắt buộc
    kiểm tra phân loại dữ liệu và đường dẫn đầu ra
    kiểm tra chất lượng và hợp đồng đã chạy thành công
    kiểm tra quyền thực tế không rộng hơn quyền cho phép
    kiểm tra không có thay đổi phá vỡ giao diện đang hỗ trợ
    nếu tất cả đạt:
        cho phép công bố và ghi bằng chứng phiên bản
    nếu không:
        chặn công bố và trả về điều kiện cụ thể bị vi phạm
```

Đây là mã giả. Khi triển khai, mỗi điều kiện phải có nguồn dữ liệu tin cậy, người sở hữu và hành vi khi không thể kiểm tra. Đối với điều kiện bảo mật bắt buộc, không có bằng chứng hợp lệ không nên được tự diễn giải thành “đạt”.

Thay đổi bộ chính sách cũng là thay đổi phần mềm: cần kiểm thử trên trường hợp cho phép, trường hợp từ chối, rà soát, triển khai có kiểm soát và đường phục hồi. Một chính sách sai có thể chặn mọi miền hoặc mở quyền quá rộng trên toàn hệ thống.

## 6. Gắn trách nhiệm vào kiến trúc dữ liệu

```mermaid
flowchart LR
    S[Nguồn miền Đơn hàng] --> I[Thu thập batch hoặc streaming]
    I --> R[Vùng dữ liệu hạn chế]
    R --> T[Biến đổi Spark hoặc SQL/dbt]
    T --> Q[Kiểm tra hợp đồng và chất lượng]
    Q --> P[Giao diện sản phẩm được công bố]
    P --> C[Nhóm tiêu thụ được cấp quyền]
    G[Chính sách chung] -. ràng buộc .-> I
    G -. ràng buộc .-> Q
    G -. ràng buộc .-> P
    F[Nền tảng: danh tính, quyền, log, catalog] -. thực thi .-> R
    F -. thực thi .-> P
    D[Miền: ngữ nghĩa, SLO, trực vận hành] -. sở hữu .-> T
    D -. sở hữu .-> P
```

### 6.1. Thu thập và vùng hạn chế

Nhóm miền phải biết nguồn gửi gì, khi nào có thể thay đổi schema và cách đối soát dữ liệu. Nhóm nền tảng cung cấp connector, quản lý secret và quan sát hạ tầng. Với CDC hoặc streaming, cần theo dõi tiến độ nguồn, checkpoint và khả năng phát lại; với batch, cần xác định lô nào hoàn tất và dữ liệu nào thuộc lô đó.

Vùng thô không được mặc định cho mọi người truy cập chỉ vì chưa xử lý. Nó thường chứa nhiều dữ liệu nhạy cảm hơn đầu ra công bố. Không công bố sản phẩm nếu người tiêu thụ có thể bỏ qua giao diện hạn chế bằng cách đọc trực tiếp dữ liệu nguồn hoặc file vật lý.

### 6.2. Biến đổi và kiểm tra

Trong dbt, các kiểm tra như không rỗng, duy nhất và quan hệ tham chiếu có thể là một phần bằng chứng chất lượng. Tuy nhiên, một kiểm tra có cấu hình chỉ cảnh báo hoặc chạy sau khi bảng đã được đưa vào sử dụng không tự trở thành cổng chặn công bố. Quy trình điều phối phải quy định rõ kiểm tra nào chặn và khi nào giao diện được cập nhật.

Với Spark, đội miền có thể kiểm tra schema, trùng khóa, xung đột phiên bản và dữ liệu đến muộn trước khi chuyển đầu ra sang trạng thái công bố. Một tác vụ chạy thành công chỉ cho thấy chương trình kết thúc theo điều kiện của nó, không tự chứng minh ngữ nghĩa nghiệp vụ đúng.

Không cần ép mọi miền dùng cùng một engine. Cần yêu cầu các engine đều tạo được bằng chứng tương đương: phiên bản mã, dữ liệu đầu vào, kết quả kiểm tra và đầu ra được công bố.

### 6.3. Lakehouse và kho dữ liệu

Trong lakehouse, kiểm soát phải xét cả catalog, engine truy vấn và quyền truy cập trực tiếp vào nơi lưu trữ. Trong kho dữ liệu, cần xét role, view, chính sách hàng/cột và đường xuất dữ liệu. Cơ chế cụ thể khác nhau, nhưng nguyên tắc chung là mọi đường đọc hợp lệ đều phải tuân thủ chính sách.

Lineage cần nối được nguồn, tác vụ biến đổi và giao diện đầu ra. Lineage cấp bảng có thể chưa đủ để xác định cột nhạy cảm đã đi đâu. SQL động, notebook hoặc các bước xuất file ngoài luồng có thể tạo khoảng trống; hệ thống phải hiển thị phần chưa quan sát được thay vì ngầm coi lineage là đầy đủ.

## 7. Định nghĩa SLO để cả trung tâm và miền cùng hiểu

SLO là mục tiêu mức dịch vụ cho một chỉ số đã định nghĩa. Một con số như “độ mới 30 phút” còn thiếu nhiều thông tin: đo từ đâu, lúc nào, trong khoảng nào và khi không có dữ liệu mới thì tính ra sao?

Với sản phẩm ví dụ, giả sử nguồn cung cấp checkpoint có dấu thời gian và heartbeat. Định nghĩa đề xuất:

- Cứ 5 phút lấy một mẫu vận hành.
- Độ trễ là thời gian hiện tại trừ thời gian nguồn của checkpoint mới nhất đã được xử lý đầy đủ và đưa vào đầu ra công bố.
- Mẫu đạt khi độ trễ không quá 30 phút.
- Mục tiêu là ít nhất 99% mẫu đạt trong cửa sổ 24 giờ trượt.
- Không lấy được mẫu hoặc không chứng minh được checkpoint đã xử lý được tính là không đạt; không âm thầm bỏ mẫu lỗi.
- Heartbeat phải tiến triển ngay cả khi không có đơn hàng mới. Vì vậy một giai đoạn yên lặng không bị nhầm với pipeline bị dừng.

Với đủ 288 mẫu trong 24 giờ, 286 mẫu đạt tương đương khoảng 99,31% và đạt mục tiêu; 285 mẫu đạt tương đương khoảng 98,96% và không đạt. Đây là số liệu minh họa để hiểu cách tính, không phải kết quả vận hành thực tế.

Cần tách các chỉ số:

| Chỉ số | Có thể chứng minh | Không tự chứng minh |
|---|---|---|
| Độ mới theo checkpoint | Đầu ra theo kịp tiến độ nguồn đã quan sát | Mọi sự kiện nghiệp vụ đều đúng |
| Không trùng `order_id` ở đầu ra | Hạt một dòng mỗi đơn được giữ | Không bỏ sót đơn |
| Đối soát nguồn và đích | Mức khớp theo phương pháp đối soát đã chọn | Định nghĩa trạng thái đúng nghiệp vụ |
| Tính sẵn sàng truy vấn | Người dùng truy vấn được giao diện | Dữ liệu mới và chính xác |

Với batch theo ngày, nên dùng thời điểm lô phải hoàn tất, phạm vi dữ liệu của lô và bằng chứng hoàn tất, thay vì sao chép máy móc cách đo streaming. SLO đầu ra cũng phải tính các phụ thuộc nguồn và nền tảng; không cam kết mức mà các phụ thuộc không thể hỗ trợ.

## 8. Vòng đời công bố và thay đổi sản phẩm

### Bước 1: Đăng ký trách nhiệm và hợp đồng

Miền xác định owner, nguồn có thẩm quyền, người tiêu thụ, phân loại, hạt, schema và SLO. Catalog là nơi tra cứu nhưng thông tin phải có nguồn cập nhật rõ ràng, chẳng hạn hợp đồng được quản lý phiên bản trong quy trình DataOps.

### Bước 2: Kiểm tra tự động trước công bố

Pipeline CI/CD chạy các kiểm tra cấu trúc, hợp đồng, chất lượng và chính sách. Thay đổi đạt trong phạm vi được ủy quyền có thể đi tiếp mà không cần nhóm trung tâm duyệt tay. Hồ sơ thiếu phân loại hoặc có quyền truy cập không phù hợp phải bị chặn với lý do cụ thể.

### Bước 3: Công bố giao diện được hỗ trợ

Ghi rõ tên giao diện, phiên bản, mục đích và cách hỗ trợ. Tách giao diện này khỏi bảng trung gian. Thao tác công bố phải tránh để người tiêu thụ thấy dữ liệu chưa hoàn tất, chẳng hạn dùng cơ chế chuyển đổi đầu ra phù hợp với hệ thống đang dùng sau khi kiểm tra thành công.

### Bước 4: Theo dõi trong thời gian chạy

Theo dõi SLO, kết quả kiểm tra, quyền thực tế, sự thay đổi schema và đường xuất dữ liệu. Bằng chứng cần gắn với phiên bản hợp đồng, mã triển khai và thời gian chạy; không dùng ảnh chụp dashboard đơn lẻ làm bằng chứng cho mọi lô sau đó.

### Bước 5: Thay đổi và ngừng hỗ trợ

Thêm một cột có thể tương thích nhưng vẫn cần xem xét nếu nó chứa dữ liệu nhạy cảm mới. Xóa cột, đổi đơn vị, đổi hạt hoặc đổi ý nghĩa trạng thái có thể phá vỡ giao diện dù tên cột và kiểu dữ liệu không đổi.

Với thay đổi phá vỡ hợp đồng:

1. Đánh giá tác động bằng lineage và danh sách người tiêu thụ đã đăng ký.
2. Tạo phiên bản giao diện mới; không sửa ngầm phiên bản đang được hỗ trợ.
3. Cho phép kiểm thử và chuyển đổi trong khoảng thời gian đã thống nhất.
4. Xác nhận người tiêu thụ quan trọng đã chuyển đổi hoặc có quyết định chấp nhận rủi ro hợp lệ.
5. Thu hồi giao diện cũ, quyền và các tài nguyên không còn dùng theo quy trình.

Lineage có thể bỏ sót người tải file thủ công. Vì thế nó cần được kết hợp với nhật ký truy cập và đăng ký người tiêu thụ, không nên là bằng chứng duy nhất để kết luận “không còn ai dùng”.

## 9. Quy trình cấp quyền và ngoại lệ

### 9.1. Cấp quyền thông thường

Một luồng điển hình gồm:

1. Người tiêu thụ khai báo sản phẩm, danh tính, mục đích và phạm vi cần đọc.
2. Hệ thống đối chiếu chính sách chung và các điều kiện của sản phẩm.
3. Chủ sở hữu miền xác nhận tính phù hợp nghiệp vụ trong phạm vi được ủy quyền.
4. Các phê duyệt bổ sung được thực hiện nếu chính sách yêu cầu.
5. Nền tảng cấp đúng quyền, ghi nhật ký và đặt thời điểm rà soát hoặc hết hạn theo quy định.

Chủ sở hữu đồng ý không đủ để vượt qua một điều kiện cấm ở cấp tổ chức. Ngược lại, nhóm trung tâm không nên phải duyệt từng yêu cầu đã đáp ứng một bộ điều kiện chuẩn được ủy quyền rõ ràng.

### 9.2. Ngoại lệ có thời hạn

Giả sử một nhóm cần tạm dùng một giao diện cũ chưa đáp ứng yêu cầu lineage. Hồ sơ ngoại lệ cần nêu:

- Điều kiện chưa đáp ứng và lý do kinh doanh.
- Sản phẩm, người dùng, dữ liệu và thời gian bị ảnh hưởng.
- Rủi ro, biện pháp bù đắp và người có thẩm quyền chấp nhận.
- Chủ sở hữu kế hoạch khắc phục và mốc hoàn thành.
- Thời điểm hết hạn, hành vi khi hết hạn và bằng chứng đóng ngoại lệ.

Không phải quy tắc nào cũng được phép ngoại lệ. Không có thẩm quyền chấp nhận rủi ro thì không tự tạo quyền bỏ qua. Đến ngày hết hạn, cần thực thi hành vi đã quy định, chẳng hạn chặn yêu cầu mới hoặc thu hồi quyền tạm; không tự gia hạn chỉ vì chưa có ai phản đối.

## 10. Phối hợp khi có sự cố xuyên miền

Giả sử logistics báo trạng thái đơn hàng chậm cập nhật. Cần phân biệt nguyên nhân mà không đẩy người dùng đi tìm từng đội:

1. **Chủ sở hữu sản phẩm nhận đầu mối sự cố:** xác định phạm vi, giao diện và người tiêu thụ bị ảnh hưởng.
2. **Đối chiếu tiến độ:** nguồn có phát heartbeat không, connector đã đọc đến đâu, biến đổi đã xử lý đến đâu và đầu ra đã công bố phiên bản nào?
3. **Phân công phục hồi:** miền xử lý quy tắc nghiệp vụ hoặc lỗi dữ liệu; nền tảng xử lý hỏng connector, engine hoặc cơ chế quyền; sự cố bảo mật đi theo quy trình chuyên biệt.
4. **Giảm tác động:** đánh dấu sản phẩm suy giảm, ngừng công bố dữ liệu sai khi cần, thông báo cách sử dụng an toàn và thời điểm cập nhật tiếp theo.
5. **Khôi phục có kiểm soát:** phát lại dữ liệu theo cơ chế đã thiết kế, tránh cộng lặp hoặc ghi đè phiên bản mới bằng sự kiện cũ; đối soát trước khi khôi phục trạng thái bình thường.
6. **Ghi nhận sau sự cố:** nguyên nhân, tác động, khoảng dữ liệu cần sửa và hành động ngăn tái diễn có owner.

Đội miền vẫn là đầu mối chịu trách nhiệm về sản phẩm ngay cả khi nguyên nhân nằm ở nền tảng. Điều này không có nghĩa miền phải tự sửa hạ tầng mà mình không có quyền kiểm soát. Cần tách trách nhiệm trao đổi với người tiêu thụ khỏi trách nhiệm kỹ thuật phục hồi từng thành phần.

## 11. Đo hiệu quả mô hình quản trị

Không nên chỉ đếm số chính sách hoặc số cuộc họp. Có thể dùng một bộ chỉ số cân bằng:

- **Mức bao phủ:** tỷ lệ sản phẩm công bố có owner đang hoạt động, hợp đồng và phân loại hợp lệ.
- **Tính thực thi:** tỷ lệ đường truy cập được kiểm soát và có nhật ký; số sai lệch quyền phát hiện trong thời gian chạy.
- **Độ tin cậy:** tỷ lệ đáp ứng SLO theo từng sản phẩm, số sự cố và thời gian phục hồi.
- **Tốc độ tự phục vụ:** thời gian từ yêu cầu hợp lệ đến công bố hoặc cấp quyền; phần trăm yêu cầu chuẩn không cần duyệt tay.
- **Rủi ro tồn đọng:** ngoại lệ quá hạn, sản phẩm không có người trực, phụ thuộc chưa có hợp đồng.
- **Khả năng dùng lại:** số người tiêu thụ dùng giao diện được hỗ trợ thay vì bảng trung gian hoặc bản sao ngoài kiểm soát.

Mẫu số rất quan trọng. “100% sản phẩm có owner” không có ý nghĩa nếu chỉ đếm các sản phẩm đã đăng ký và bỏ qua hàng trăm bảng đang được chia sẻ ngoài catalog. Cần định kỳ đối chiếu inventory kỹ thuật với danh mục sản phẩm để tìm khoảng trống.

## 12. Các phản mẫu thường gặp

| Phản mẫu | Hệ quả | Hướng sửa |
|---|---|---|
| Ghi tên owner nhưng không giao quyền quyết định | Không ai giải quyết được thay đổi | Giao quyền rõ và có tuyến xử lý tranh chấp |
| Trung tâm duyệt mọi thay đổi nhỏ | Hàng đợi và các đường đi tắt | Chuẩn hóa điều kiện, tự động kiểm tra, ủy quyền có giới hạn |
| Mỗi miền tự định nghĩa cả chính sách bảo mật | Quyền và dữ liệu nhạy cảm không nhất quán | Giữ chuẩn bắt buộc chung, cho miền chọn cách đáp ứng phù hợp |
| Chỉ kiểm tra trước triển khai | Quyền hoặc dữ liệu sai sau triển khai không bị phát hiện | Giám sát và đối chiếu trong thời gian chạy |
| Chất lượng bằng việc tác vụ hoàn tất | Pipeline xanh nhưng dữ liệu sai | Tách thành công kỹ thuật khỏi kiểm tra ngữ nghĩa và SLO |
| Catalog được coi là nơi thực thi bảo mật | Nhãn đúng nhưng vẫn đọc được file trực tiếp | Gắn nhãn với kiểm soát ở mọi đường truy cập |
| Ngoại lệ không có ngày kết thúc | Rủi ro tạm thời thành trạng thái lâu dài | Có hết hạn, owner và hành vi bắt buộc khi hết hạn |
| Dùng lineage như chứng minh tuân thủ tuyệt đối | Bỏ sót notebook, xuất file hoặc SQL động | Công bố độ bao phủ và bổ sung log, inventory, kiểm tra đường đi |

## 13. Bài tập tình huống

### Đề bài

Vẫn sử dụng `order_status_hourly_v1` với các dữ kiện sau:

- Miền Đơn hàng sở hữu ngữ nghĩa trạng thái và pipeline đầu ra.
- Chính sách chung xếp `customer_ref` vào dữ liệu hạn chế; truy cập phải có mục đích được duyệt và nhật ký.
- Nhóm nền tảng vận hành engine và cơ chế quyền.
- Nhóm Phân tích tăng trưởng muốn nối sản phẩm này với thông tin liên hệ để tạo tập người dùng cho chiến dịch. Mục đích hiện được duyệt của sản phẩm chỉ là vận hành đơn hàng.
- Một thay đổi mới giữ nguyên kiểu chuỗi của `order_status` nhưng đổi ý nghĩa của giá trị `cancelled`.
- Trong cửa sổ 24 giờ có đủ 288 mẫu độ mới, 285 mẫu đạt ngưỡng 30 phút; mục tiêu là 99%.

Hãy trả lời:

1. Chủ sở hữu miền có thể tự cấp ngay quyền cho nhóm Phân tích tăng trưởng không? Cần kiểm tra những gì?
2. Thay đổi ý nghĩa `cancelled` có phải thay đổi phá vỡ hợp đồng không? Ai quyết định ngữ nghĩa và ai cần được tham vấn?
3. SLO độ mới có đạt không? Sự cố nên được giao đầu mối cho ai nếu chưa biết nguyên nhân?
4. Nêu ba bằng chứng cần có để chứng minh mô hình đang được thực thi, thay vì chỉ tồn tại trên giấy.

### Gợi ý tự đối chiếu

1. **Không cấp ngay theo luồng vận hành hiện có.** Mục đích mới chưa nằm trong phạm vi được duyệt và việc nối với thông tin liên hệ làm thay đổi rủi ro. Cần kiểm tra chính sách sử dụng, phân loại, dữ liệu tối thiểu, nghĩa vụ liên quan và thẩm quyền phê duyệt. Nếu không được phép thì từ chối; nếu được xem xét thì đi đúng quy trình, không mặc định có thể dùng ngoại lệ.
2. **Có thể phá vỡ hợp đồng dù schema không đổi.** Miền Đơn hàng quyết định định nghĩa nghiệp vụ của sản phẩm, nhưng phải đánh giá tác động với người tiêu thụ và các miền phụ thuộc. Nên quản lý như thay đổi không tương thích nếu cách diễn giải hiện tại của người dùng sẽ sai; công bố phiên bản mới và kế hoạch chuyển đổi thay vì đổi ngầm.
3. **Không đạt:** `285 / 288 × 100 ≈ 98,96%`, thấp hơn 99%. Chủ sở hữu sản phẩm là đầu mối điều phối; sau chẩn đoán mới giao hành động phục hồi cụ thể cho miền, nguồn hoặc nền tảng.
4. Ví dụ bằng chứng gồm: kết quả CI gắn với phiên bản hợp đồng; đối chiếu quyền thực tế và hồ sơ phê duyệt; log truy cập; kết quả kiểm tra chất lượng theo lần chạy; lineage có phiên bản; chuỗi mẫu SLO và nhật ký xử lý sự cố. Ba tài liệu chính sách không thay thế được ba loại bằng chứng thực thi.

## 14. Checklist thiết kế

Trước khi đưa một sản phẩm dữ liệu vào mô hình quản trị liên kết, hãy kiểm tra:

- [ ] Có một chủ sở hữu cuối cùng, đội thực hiện và tuyến hỗ trợ đang hoạt động.
- [ ] Ngữ nghĩa, hạt, nguồn có thẩm quyền và giới hạn sử dụng được viết rõ.
- [ ] Quyết định nào thuộc trung tâm, miền và nền tảng đã được tách bạch.
- [ ] Hợp đồng và chính sách bắt buộc có kiểm tra tự động cùng bằng chứng phiên bản.
- [ ] Quyền thực tế được thực thi tại các đường truy cập, không chỉ ghi nhãn trong catalog.
- [ ] Có kiểm tra chất lượng và SLO với cách tính, cửa sổ và hành vi khi thiếu dữ liệu đo.
- [ ] Lineage và inventory thể hiện rõ phần đã quan sát cùng khoảng trống còn lại.
- [ ] Thay đổi không tương thích có đánh giá tác động, phiên bản và kế hoạch chuyển đổi.
- [ ] Ngoại lệ có thẩm quyền, phạm vi, hết hạn và kế hoạch khắc phục.
- [ ] Sự cố có đầu mối, quy trình phục hồi và thông tin cho người tiêu thụ.

## Kết luận

Quản trị tập trung và trách nhiệm phân tán không phải hai lựa chọn loại trừ nhau. Tổ chức cần tập trung những quy tắc bảo vệ lợi ích chung, giao ngữ nghĩa và chất lượng cho miền hiểu dữ liệu, đồng thời dùng nền tảng để biến quy tắc thành kiểm soát có thể kiểm tra.

Mục tiêu không phải đưa mọi quyết định về một nơi, cũng không phải để mỗi miền tự làm mọi thứ. Mục tiêu là mỗi sản phẩm dữ liệu có người chịu trách nhiệm, có quyền tự chủ phù hợp và có bằng chứng rằng các cam kết được thực hiện từ lúc thu thập đến lúc người dùng truy cập.
