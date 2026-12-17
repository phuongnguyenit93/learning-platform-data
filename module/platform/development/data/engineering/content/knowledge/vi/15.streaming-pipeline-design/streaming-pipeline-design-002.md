# Lọc, chuẩn hóa, làm giàu và định tuyến sự kiện

Một pipeline streaming thường bắt đầu bằng những thao tác trông đơn giản: bỏ bản ghi không cần, đổi kiểu dữ liệu, ghép thêm thuộc tính và đưa sự kiện tới đầu ra phù hợp. Nhưng một bộ lọc sai có thể xóa mất cancellation, một phép join không đúng thời điểm có thể gán vùng hiện tại cho giao dịch quá khứ, còn retry có thể tạo thêm một bản ghi ở mỗi tuyến đầu ra.

Thiết kế cần nối các thao tác đó bằng một hợp đồng rõ: dữ liệu nào thuộc phạm vi, đâu là lỗi, dữ kiện nào chưa sẵn sàng, đầu ra có nghĩa gì và khi nào được coi là đầy đủ. Bài này xây dựng cách xử lý từ raw tới warehouse/lakehouse, với streaming bằng Spark hoặc engine tương thích, mô hình dbt và vận hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt lọc theo phạm vi với bỏ dữ liệu lỗi hoặc pending.
- Chuẩn hóa kiểu, đơn vị, key và timestamp mà vẫn giữ nghĩa nguồn.
- Thiết kế làm giàu theo thời điểm và xử lý tham chiếu thiếu/chồng lấn.
- Chọn tuyến đầu ra có điều kiện rõ, bao gồm trường hợp chưa đủ dữ kiện.
- Giữ identity, lineage và khả năng replay/redrive qua các bước.
- Kiểm chứng tính đầy đủ bằng số lượng, trạng thái và giá trị theo phạm vi, thay vì chỉ nhìn task thành công.

Các tên trường, con số, schema và mã giả trong bài là minh họa thiết kế. Không có khẳng định API hoặc cấu hình mặc định của một sản phẩm cụ thể.

## 2. Thiết kế chuỗi xử lý cùng các trạng thái dữ liệu

### 2.1. Một tuyến logic

```text
Tiếp nhận và giữ raw theo hợp đồng
  → đọc envelope, xác minh danh tính/phạm vi tối thiểu
  → nhận diện delivery lặp và xung đột event
  → phân loại trong/ngoài phạm vi sản phẩm
  → chuẩn hóa và kiểm tra payload bắt buộc
  → làm giàu theo hợp đồng tham chiếu
  → quyết định route
  → ghi đầu ra và bằng chứng tiến độ
  → kiểm tra/công bố sản phẩm
```

Đây là thứ tự logic để giải thích quyết định, không bắt buộc engine chạy từng bước như một job tách biệt. Có thể kết hợp hoặc tối ưu khi vẫn giữ được semantics và evidence.

Raw cần có đường giữ/retention và quyền phù hợp. Không giả record đã vào RAM hoặc đã được broker giao là đủ để replay sau khi tiến trình chết.

### 2.2. Không phải mọi record không ra business output đều là lỗi

Một record có thể ở các trạng thái khác nhau:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Ngoài phạm vi đã xác nhận | Hợp lệ nhưng sản phẩm không sử dụng theo hợp đồng | Giao dịch test được đánh dấu rõ |
| Duplicate delivery | Cùng event logic đã biết, nội dung tương ứng | Retry E2 |
| Lỗi cấu trúc/miền giá trị | Chưa đọc/diễn giải hợp lệ được dữ kiện bắt buộc | Amount không đúng dạng hợp đồng |
| Pending tham chiếu | Payload hợp lệ nhưng thiếu dữ kiện cần để hoàn tất | Customer chưa có lịch sử vùng |
| Xung đột | Identity hoặc tham chiếu cho kết quả mâu thuẫn | Cùng event ID nhưng amount khác |
| Đủ điều kiện đầu ra | Đã đạt các bước cần cho route đã chọn | Event hợp lệ và có vùng đúng thời điểm |

Nếu tất cả bị gom thành “dropped”, không thể biết sản phẩm thiếu bao nhiêu hoặc cần xử lý gì tiếp theo.

### 2.3. Tiếp nhận thành công khác hoàn tất nghiệp vụ

Có thể lưu raw rồi cho capture tiếp tục trong khi một phần business pending, nếu kiến trúc và giao thức cho phép. Khi đó checkpoint tiếp nhận không được dùng như bằng chứng mọi event đã vào bảng nghiệp vụ.

State sản phẩm phải biết các phần chờ/lỗi và điều kiện READY. Một pipeline xử lý được nhiều bản ghi đúng không tự làm phần bị loại hoặc cách ly biến mất khỏi trách nhiệm dữ liệu.

## 3. Lọc: xác định phạm vi, không che phần chưa xử lý

### 3.1. Viết điều kiện lọc bằng nghĩa nghiệp vụ

Ví dụ một sản phẩm chỉ dùng `purchase.accepted` của nguồn được phép, tenant phù hợp và `is_test = false`. Cần định nghĩa các field đó, kiểu dữ liệu và nguồn thẩm quyền.

Nếu `is_test` bị thiếu hoặc có giá trị không đọc được, không tự coi là false. Nếu event type chưa được công bố trong hợp đồng, cần phân biệt không thuộc phạm vi đã biết với schema/type mới mà reader chưa hiểu.

Bộ lọc tốt có lý do, version và count theo phạm vi. Không chỉ ghi một biểu thức WHERE mà không biết vì sao từng loại record bị loại.

### 3.2. Kiểm tra tối thiểu trước khi lọc

Muốn loại một event test, trước hết phải đọc được envelope và biết chắc cờ test có nghĩa hợp lệ. Không dùng lỗi parse như bằng chứng record ngoài phạm vi.

Sau khi đã xác định một loại record ngoài phạm vi bằng metadata đáng tin cậy, có thể không cần diễn giải mọi trường payload nghiệp vụ của nó. Nhưng raw/lý do loại và yêu cầu giữ tương ứng vẫn phải theo hợp đồng.

### 3.3. Lọc chất lượng cần giữ trạng thái thiếu

Điều kiện `amount IS NOT NULL` có thể giúp query trả kết quả, nhưng nếu amount bắt buộc mà bị thiếu, loại dòng đó làm sản phẩm trở thành một phần dữ liệu.

Cần cách ly/pending với reason và phạm vi ảnh hưởng. Không đổi amount lỗi thành 0 để vượt bước kiểm tra rồi công bố tổng như đã đủ nguồn.

### 3.4. Không bỏ operation làm thay đổi trạng thái

Ở một bài toán current state độc lập, giả sử đơn O1 có v1 ACTIVE rồi v2 CANCELLED. Nếu lọc bỏ mọi event không ACTIVE trước khi áp state, O1 v1 có thể sống mãi trong bảng đích.

Delete/cancellation có thể không đóng góp amount dương vào một metric nhưng vẫn cần thiết để cập nhật trạng thái hoặc thu hồi kết quả cũ. Quy tắc lọc phải xem loại dữ liệu là fact bất biến, delta hay ảnh trạng thái.

Ví dụ này không phải dữ kiện bổ sung vào bộ giao dịch ở phần sau; nó minh họa vì sao không áp một filter cho mọi mô hình dữ liệu.

## 4. Chuẩn hóa mà không đổi nghĩa âm thầm

### 4.1. Một schema chuẩn cần có đơn vị và kiểu

Các quyết định thường gồm:

- Tên và kiểu của event ID, source, tenant, entity key.
- Event type/schema version được hỗ trợ.
- Kiểu timestamp, offset/múi giờ và trục thời gian được dùng.
- Currency, đơn vị amount và quy tắc số nguyên/số thập phân.
- Enum, null/missing và các miền giá trị.
- Metadata nguồn, raw reference và phiên bản quy tắc chuẩn hóa.

Đổi tên trường chỉ là một phần. Nếu nguồn A dùng đơn vị nhỏ nhất của tiền tệ còn nguồn B dùng giá trị chính, một cột amount chung không tự làm chúng tương đương.

### 4.2. Chuyển kiểu phải theo hợp đồng parser

Nếu amount được quy định là chuỗi chữ số VND nguyên dương, parser cần kiểm tra đúng định nghĩa đó và khả năng biểu diễn. Không tự đoán dấu phẩy là phân cách hàng nghìn hay thập phân khi nguồn chưa xác nhận.

Không chuyển ID có số 0 đầu thành số; không đổi số nguyên lớn qua một kiểu làm mất độ chính xác. Chuẩn hóa business key phải giữ identity mà nguồn định nghĩa.

Trường gốc nên còn truy vết được ở raw. Khi đổi parser/version, có thể giải thích vì sao cùng raw tạo output khác theo quy tắc được công bố.

### 4.3. Timestamp cần giữ các vai trò khác nhau

`event_at` hoặc occurred time trả lời thời điểm nghiệp vụ theo hợp đồng. `ingested_at` trả lời một mốc tiếp nhận; thời điểm redrive/processed lại là mốc khác.

Không thay event time bằng now khi parse lỗi hoặc replay. Nếu có fallback được phép, phải ghi trường đã chọn, lý do và cờ chất lượng để downstream biết giới hạn.

Chuyển biểu diễn sang UTC không được làm mất quy tắc ngày nghiệp vụ. Ví dụ ngày theo offset +07:00 không mặc định bằng phần ngày của timestamp UTC gần nửa đêm.

### 4.4. Chuẩn hóa không tự quy đổi mọi currency

Một schema có currency và amount chuẩn hóa vẫn không cho phép SUM trực tiếp các currency khác nhau. Quy đổi cần nguồn tỷ giá, thời điểm áp dụng, precision và version quy tắc riêng.

Bộ dữ liệu trong bài chỉ dùng VND nguyên, không làm FX. Điều đó giúp phép tổng có nghĩa trong một đơn vị đã nêu, không phải khẳng định bài toán tiền tệ thực tế luôn đơn giản như vậy.

### 4.5. Giữ semantics null, missing và patch

Vắng một trường trong patch có thể nghĩa không thay đổi; null có thể nghĩa chưa biết, không áp dụng hoặc xóa theo hợp đồng. Không ép mọi vắng/null thành một giá trị mặc định chung.

Nếu chuẩn hóa các nguồn có nghĩa khác nhau vào một field, phải có quy tắc ánh xạ đã quản trị và evidence. Không để các consumer tự đoán lại từ cùng tên cột.

## 5. Làm giàu: thêm dữ kiện có nguồn gốc và thời điểm

### 5.1. Chọn dữ liệu tham chiếu từ câu hỏi sản phẩm

Làm giàu có thể gắn vùng khách hàng, nhóm sản phẩm, chính sách hoặc thuộc tính tham chiếu. Phải biết ai sở hữu dữ kiện, key join, phạm vi duy nhất và thời điểm có hiệu lực.

Ghép theo customer_id đơn lẻ có thể sai nếu mã chỉ duy nhất trong tenant. Hai bảng có cột cùng tên không tự có cùng namespace.

### 5.2. Current lookup và temporal lookup trả lời hai câu hỏi

Current lookup hỏi thuộc tính hiện tại là gì. Temporal/as-of lookup hỏi thuộc tính có hiệu lực ở thời điểm được chọn của event là gì.

Một giao dịch 10:03 tới lúc 10:09 có thể cần vùng có hiệu lực lúc 10:03, không phải vùng hiện tại lúc 10:09. Nếu sản phẩm thực sự muốn current region, phải ghi rõ và chấp nhận cách diễn giải đó khi replay.

Không gọi mọi join có timestamp là temporal đúng. Cần quy tắc interval, quyền quyết định của nguồn và cách xử lý gap/overlap.

### 5.3. Tham chiếu thiếu là một trạng thái thiết kế

Có thể chọn giữ pending, retry khi tham chiếu đến, phát output có trạng thái chưa enrich hoặc dùng fallback đã được nghiệp vụ cho phép. Mỗi hướng tạo hợp đồng đầu ra khác nhau.

Không tự gán một region hợp lệ giả hoặc lấy bản đầu tiên bất kỳ để hết null. Nếu fallback `UNKNOWN` được phép, phải phân biệt unknown thật với một vùng nghiệp vụ và biết khi nào có correction.

### 5.4. Join một-nhiều có thể nhân sự kiện

Nếu một event đáng lẽ match đúng một dòng tham chiếu nhưng có hai interval chồng, join có thể tạo hai output và nhân amount. Cần kiểm tra cardinality, uniqueness và điều kiện hiệu lực.

Không dùng DISTINCT sau join như một cách chữa mọi lỗi: hai dòng có thuộc tính khác nhau có thể vẫn tồn tại, hoặc việc gộp có thể che xung đột. Xử lý nguyên nhân/hợp đồng tham chiếu trước.

### 5.5. Metadata làm giàu giúp replay có thể giải thích

Có thể cần reference key/version, valid interval được chọn, thời điểm snapshot/lookup, rule version và trạng thái enrich. Những dữ kiện này giúp phân biệt nguồn đổi, lookup đổi và code đổi.

Nếu gọi một API tham chiếu ngoài, còn cần timeout, rate/concurrency budget, cache policy và cách giữ dữ kiện dùng cho retry. Transaction/checkpoint của stream không tự làm API đó ổn định hoặc tái lập được lịch sử.

## 6. Định tuyến: định nghĩa tập đầu ra và tính đầy đủ

### 6.1. Tuyến loại trừ nhau khác fan-out

Một sản phẩm có thể yêu cầu mỗi event hợp lệ thuộc đúng một business route: high_value hoặc standard. Một thiết kế khác có thể chủ ý gửi cùng event tới nhiều đích cho mục đích khác nhau.

Cần nêu điều kiện, ưu tiên khi nhiều điều kiện đúng, tuyến mặc định và trường hợp không đủ dữ kiện. Không để câu lệnh if độc lập vô tình tạo fan-out khi hợp đồng muốn một tuyến duy nhất.

### 6.2. Route lỗi/pending không là một business category

Quarantine giữ lỗi để điều tra; pending giữ sự kiện chưa có dữ kiện cần. Chúng không tự là một region hay một phân khúc hợp lệ để cộng chung vào chỉ tiêu đã enrich.

Có thể có dashboard vận hành đếm chúng, nhưng phải dùng tên metric và mẫu số rõ. Một tổng business đã loại pending cần được ghi là phần đã xử lý, không đại diện toàn nguồn nếu hợp đồng còn yêu cầu phần đó.

### 6.3. Routing key cần khớp yêu cầu thứ tự

Topic/đích được chọn khác routing key bên trong đích. Nếu cần cùng thực thể ở một miền thứ tự, key và serialization phải được định nghĩa phù hợp.

Một customer xuất hiện ở high_value và standard không tự có thứ tự chung giữa hai topic. Nếu downstream cần hợp nhất, phải có identity/version và semantics phù hợp, không dựa vào thứ tự nhận giữa các tuyến.

### 6.4. Ghi nhiều đầu ra cần xử lý khoảng lỗi

Nếu business output đã ghi nhưng audit/progress chưa xong, retry có thể phát lại. Cần idempotent output, transaction trong phạm vi được hỗ trợ hoặc một cơ chế phối hợp/công bố đủ tập.

Một broker transaction không tự bao phủ mọi bảng warehouse/lakehouse hoặc side effect ngoài. Thiết kế phải nêu ranh giới thực tế, không coi nhiều lệnh write đặt cạnh nhau là atomic.
## 7. Bộ dữ liệu tự chứa

### 7.1. Phạm vi và schema nguồn

Đây là dữ liệu giả định học tập. Có nguồn SHOP_A, tenant T01; event type của bộ là `purchase.accepted`. Mỗi event không test là một giao dịch độc lập được nguồn xác nhận; amount có tính cộng trong chỉ tiêu “giá trị giao dịch được chấp nhận”. Không có refund, update/delete, nhiều currency hoặc ảnh trạng thái trong bộ chuẩn.

Mọi thời điểm là ngày 15/06/2026 theo offset +07:00. Envelope có event_id, customer_id, event_at, is_test và currency = VND. Trong hợp đồng nguồn của bài, amount_raw là chuỗi chữ số biểu diễn VND nguyên dương; `abc` không hợp lệ.

Event key là `(source_system, event_id)` trong namespace của bộ. Customer key của tham chiếu là `(tenant_id, customer_id)`; nguồn đã xác nhận các mã này tương ứng trong phạm vi T01.

Sản phẩm loại event có is_test = true theo phạm vi đã công bố. Event production chỉ được đưa vào business route khi payload hợp lệ và tìm được đúng một dòng region có hiệu lực ở event_at.

### 7.2. Bảy lần giao nhận

| Delivery | Event ID | Customer | Event at | Ingested at | Amount raw | Is test |
|---|---|---|---|---|---|---|
| D1 | E1 | C1 | 10:02:00 | 10:02:03 | "100000" | false |
| D2 | E2 | C1 | 10:06:00 | 10:06:02 | "200000" | false |
| D3 | E3 | C3 | 10:04:00 | 10:06:05 | "50000" | false |
| D4 | E4 | C1 | 10:07:00 | 10:07:02 | "abc" | false |
| D5 | E5 | C1 | 10:07:00 | 10:07:03 | "999000" | true |
| D6 | E2 | C1 | 10:06:00 | 10:08:00 | "200000" | false |
| D7 | E6 | C1 | 10:03:00 | 10:09:00 | "180000" | false |

D6 là retry cùng E2, cùng nội dung nguồn; chỉ delivery metadata đổi. D7 là event nghiệp vụ riêng đến muộn so với event time. E3 và E6 không phải duplicate chỉ vì đến lệch thứ tự.

Có bảy delivery nhưng sáu event logic. Trong sáu event, năm thuộc production, một event test ngoài phạm vi business product.

### 7.3. Lịch sử region tham chiếu

Interval dùng biên `[valid_from, valid_to)`. Hai dòng C1 đã có sẵn đầy đủ trước khi xử lý các delivery của bộ. Dòng C3 chỉ có thể đọc được từ 10:10, dù hiệu lực được nguồn tham chiếu xác nhận từ 09:00.

| Tenant | Customer | Reference version | Valid from | Valid to | Region | Khả dụng cho pipeline |
|---|---|---|---|---|---|---|
| T01 | C1 | C1-v1 | 09:00 | 10:05 | NORTH | Có từ đầu tình huống |
| T01 | C1 | C1-v2 | 10:05 | Không có end trong bộ | SOUTH | Có từ đầu tình huống |
| T01 | C3 | C3-v1 | 09:00 | Không có end trong bộ | CENTRAL | Từ 10:10 |

“Không có end trong bộ” nghĩa interval mở theo hợp đồng tham chiếu của ví dụ. Nó không tự là khẳng định mọi vùng khách hàng không bao giờ đổi.

### 7.4. Quy tắc route

Sau khi qua scope, chuẩn hóa và enrich:

```text
HIGH_VALUE: amount_vnd >= 150000
STANDARD:  0 < amount_vnd < 150000
```

Hai route business loại trừ nhau. Pending/quarantine không được gán tạm vào một route business. Test event không tham gia các tổng production.

## 8. Kết quả kỳ vọng theo từng trạng thái

### 8.1. Sau D1–D7 nhưng trước 10:10

| Event | Trạng thái | Region/route nếu đủ | Amount business đã xuất |
|---|---|---|---:|
| E1 | Đã đủ | NORTH / STANDARD | 100000 |
| E2 | Đã đủ, D6 chỉ là delivery lặp | SOUTH / HIGH_VALUE | 200000 |
| E3 | Pending tham chiếu | Chưa có region khả dụng | Chưa xuất |
| E4 | Quarantine amount lỗi | Không gán route business | Chưa biết amount hợp lệ |
| E5 | Ngoài phạm vi test | Không vào product production | Không tính |
| E6 | Đã đủ | NORTH / HIGH_VALUE | 180000 |

Có ba event production đã xuất, tổng 480000 VND. E3 có amount đọc hợp lệ là 50000 nhưng chưa đủ điều kiện enrich để xuất. E4 không có amount hợp lệ, nên tổng bắt buộc của toàn production scope chưa thể xác định từ dữ kiện đã cho.

Không cộng E4 bằng 0 rồi gọi 480000 là tổng đầy đủ. Cũng không gọi 50000 pending của E3 là số tiền đã công bố.

### 8.2. Sau khi tham chiếu C3 có lúc 10:10

Giả sử pipeline redrive E3 đúng identity, tìm được C3-v1 và ghi đầu ra thành công. E3 được đưa vào CENTRAL / STANDARD, amount 50000.

| Business route | Event logic đã xuất | Count | Amount, VND |
|---|---|---:|---:|
| HIGH_VALUE | E2, E6 | 2 | 380000 |
| STANDARD | E1, E3 | 2 | 150000 |
| Tổng phần đã xử lý đủ | E1, E2, E3, E6 | 4 | 530000 |

Theo region:

```text
NORTH: E1 100000 + E6 180000 = 280000
SOUTH: E2 200000
CENTRAL: E3 50000
Tổng phần đã enrich = 530000 VND
```

E4 vẫn quarantine, chưa có dữ kiện sửa hợp lệ; E5 vẫn ngoài phạm vi. Kết quả 530000 chỉ là phần production đã xử lý đủ, không tự là toàn bộ năm event production hoặc điều kiện READY cuối cho một sản phẩm yêu cầu đủ mọi event production.

### 8.3. Các phép đếm đối chiếu

Sau redrive E3:

```text
Raw deliveries: 7
Event logic duy nhất: 6
Production trong phạm vi: 5
Test ngoài phạm vi: 1
Production đã xuất đủ: 4
Production còn quarantine: 1
```

Trước khi C3 có, bốn payload production hợp lệ tách thành ba đã xuất và một pending tham chiếu. Sau redrive, cả bốn được xuất; quarantine E4 không biến mất khỏi mẫu số production.

Các phép cân bằng này có cùng scope và thời điểm. Nếu metric cộng cả lần thử redrive như event mới, count sẽ không còn khớp.

### 8.4. Một output minh họa cho E6

```json
{
  "output_key": ["SHOP_A", "E6", "purchase_enriched", "rules-v1"],
  "output_revision": 1,
  "source_system": "SHOP_A",
  "tenant_id": "T01",
  "event_id": "E6",
  "event_type": "purchase.accepted",
  "customer_id": "C1",
  "event_at": "2026-06-15T10:03:00+07:00",
  "first_ingested_at": "2026-06-15T10:09:00+07:00",
  "amount_vnd": 180000,
  "currency": "VND",
  "region": "NORTH",
  "reference_version": "C1-v1",
  "reference_valid_from": "2026-06-15T09:00:00+07:00",
  "reference_valid_to": "2026-06-15T10:05:00+07:00",
  "route": "HIGH_VALUE",
  "transform_version": "rules-v1",
  "enrichment_status": "COMPLETE"
}
```

Các field là quy ước minh họa. `first_ingested_at` không thay event time; reference version cho biết vì sao E6 là NORTH dù tới lúc region hiện tại của C1 đã là SOUTH.

## 9. Mã giả cho pipeline có thể phục hồi

### 9.1. Quy trình theo một event logic

```text
Giữ delivery/raw và metadata cần thiết theo hợp đồng
Đọc envelope tối thiểu và xác minh source/event key
Đối chiếu event key với nội dung logic đã biết
  nếu nội dung mâu thuẫn: giữ conflict, không xử lý như retry
  nếu là delivery lặp của output đã hoàn tất: không tạo event mới
  nếu event đang pending/quarantine: dùng trạng thái stage để tiếp tục đúng quy trình

Phân loại scope bằng metadata có nghĩa
  test hợp lệ: ghi lý do ngoài phạm vi, không vào business output

Chuẩn hóa payload theo schema/parser version
  không hợp lệ: quarantine với reason và raw reference

Lookup region theo tenant/customer và event_at
  không có match: pending tham chiếu
  nhiều match không được hợp đồng cho phép: reference conflict
  đúng một match: tạo dữ liệu enrich cùng reference lineage

Chọn đúng một business route theo quy tắc đã công bố
Ghi output bằng identity/revision và giao thức chịu retry
Cập nhật trạng thái hoàn tất/progress theo ranh giới thực
```

Đây là logic thiết kế, không phải code đã chạy hoặc một API engine cụ thể. Việc cập nhật ledger và output cần được phối hợp đúng khả năng sink, không tự atomic chỉ vì nằm trong cùng hàm.

### 9.2. “Đã thấy event” không bằng “đã xử lý xong”

Nếu dedup ledger đánh dấu E3 là DONE ngay khi raw nhận, redrive lúc C3 có thể bị chặn như duplicate dù E3 chưa từng xuất business output.

Cần trạng thái theo ranh giới/stage, chẳng hạn đã giữ raw, đã chuẩn hóa, pending reference, đã ghi output. Việc record có event key trong một bảng không tự chứng minh mọi tác động của nó đã hoàn tất.

Tương tự, E4 đã biết ID nhưng payload lỗi không được coi là xử lý xong theo hợp đồng production chỉ vì nó đã vào quarantine.

### 9.3. Record lỗi cần identity vận hành kể cả khi không đọc được event ID

Nếu envelope hỏng đến mức chưa lấy được event ID, vẫn có thể giữ delivery/raw reference, vị trí transport và reason để điều tra. Mã record nội bộ không được giả làm event ID nguồn.

Không tạo business key ngẫu nhiên để vượt kiểm tra rồi đưa vào route bình thường. Cần một đường xử lý lỗi có owner và khả năng sửa/redrive theo phạm vi.

## 10. Join thời gian và tính tái lập của enrichment

### 10.1. Điều kiện as-of của bộ dữ liệu

Một dòng tham chiếu phù hợp khi:

```text
tenant khớp
customer khớp
valid_from <= event_at
và (valid_to mở theo hợp đồng hoặc event_at < valid_to)
```

Do biên nửa mở, event C1 đúng 10:05 thuộc C1-v2, không thuộc C1-v1. E6 lúc 10:03 thuộc C1-v1 dù ingest sau 10:05.

Các kiểu timestamp phải so được theo cùng thời điểm chuẩn, không so chuỗi tùy ý hoặc bỏ offset trong lúc join.

### 10.2. Current lookup làm đổi kết quả thế nào

Nếu luôn lấy region hiện tại SOUTH của C1 tại lúc E6 tới, E6 sẽ bị gán SOUTH thay vì NORTH theo yêu cầu as-of. Tổng toàn bộ amount có thể vẫn 530000 nhưng tổng theo vùng sai.

Đây là ví dụ tổng khớp chưa đủ chứng minh join đúng. Cần kiểm tra event–reference version, cardinality và các lát cắt quan trọng.

Nếu sản phẩm muốn vùng hiện tại cho mọi giao dịch, cách lookup khác có thể là chủ đích. Khi đó cần tên và hợp đồng khác để người dùng không nhầm với vùng tại thời điểm giao dịch.

### 10.3. Tham chiếu hồi tố có thể cần correction

Bộ chuẩn không thay lịch sử C1 sau khi output đã xuất. Trong một hệ thống khác, nguồn tham chiếu có thể sửa interval hoặc thuộc tính quá khứ.

Cần xác định dùng snapshot/reference version cố định hay cập nhật lại sự kiện đã enrich. Nếu cập nhật, có thể cần output revision, phạm vi affected events và cơ chế thu hồi/thay thế kết quả cũ.

Không đổi event ID gốc để biến một lần re-enrich thành một giao dịch nghiệp vụ mới. Version biến đổi/reference và version output cần được quản lý riêng.

### 10.4. Cache có semantics, không chỉ có TTL

Cache current region có thể nhanh nhưng không đủ cho as-of nếu không giữ lịch sử. Cache kết quả không tìm thấy cũng có thể giữ E3 pending lâu sau khi C3 đã được bổ sung nếu không có cơ chế invalidation/retry phù hợp.

Cần quy tắc key, version/snapshot, freshness và hành động khi tham chiếu đổi. TTL dài/ngắn là tham số vận hành, không tự giải quyết tính đúng thời điểm.

Nếu dùng lookup API, rate limit hoặc lỗi tạm thời cần khác “không tồn tại customer”. Một timeout không chứng minh tham chiếu không có.

## 11. Chất lượng, quarantine và phạm vi đủ dữ liệu

### 11.1. Reason code cần dẫn đến hành động

Có thể tách những lý do như envelope không đọc được, event identity conflict, amount sai định dạng, currency không hỗ trợ, timestamp lỗi, reference missing hoặc reference overlap.

Mỗi loại có owner và đường xử lý khác nhau. Gộp hết thành `INVALID` làm khó phân công và dự báo thời gian hoàn tất.

Quarantine nên giữ đủ evidence/raw reference để sửa; không cần lặp toàn payload nhạy cảm vào mọi log/cảnh báo. Quyền và retention phải phù hợp với dữ liệu cần điều tra.

### 11.2. Không suy completeness từ output count riêng lẻ

Sau redrive, business output của bộ có bốn event. Con số đó cần được đặt cạnh năm production event và một quarantine E4.

Một sản phẩm cho phép đầu ra phần đã xác nhận có thể công bố trạng thái tương ứng, nhưng phải nói rõ phạm vi/thiếu. Một sản phẩm yêu cầu đủ mọi production event chưa được READY cuối khi E4 chưa giải quyết.

Không dùng test event E5 để bù count hoặc đưa amount 999000 vào tổng chỉ để khớp số raw rows.

### 11.3. Phân biệt số tiền đã biết và số tiền chưa xác định

Trước C3 có, payload hợp lệ đã biết 530000, gồm 480000 đã xuất và 50000 pending. E4 không có giá trị tiền hợp lệ nên ảnh hưởng tiền của nó chưa tính được.

Có thể báo số event lỗi và số tiền pending đã biết, nhưng không gộp “chưa biết” thành 0. Các mẫu số và đơn vị phải rõ ở dashboard sản phẩm/vận hành.

## 12. Replay và redrive không tạo phát sinh mới

### 12.1. Giữ identity gốc cùng lần thử mới

Khi redrive E3, giữ event ID, event_at, amount nguồn và raw lineage. Thêm run/attempt/processed metadata cho lần thử mới khi cần.

Nếu E3 sau đó được giao lại lần nữa, output không được tăng thêm một giao dịch CENTRAL 50000 ngoài hợp đồng. Output identity/revision và sink commit phải chịu được retry.

Đừng chỉ chọn record có ingested_at lớn hơn lần chạy trước: E3 đã ingest từ 10:06:05 nhưng vừa đủ tham chiếu lúc 10:10. Cần một cơ chế chọn pending/affected scope.

### 12.2. Rule mới và dữ kiện sửa là hai trường hợp khác nhau

Một parser/rule version mới có thể đọc lại cùng raw theo hợp đồng mới đã xác nhận. Điều đó không tự sửa nội dung nguồn hoặc cho phép thay E4 `abc` bằng một amount tự đoán.

Nếu nguồn phát correction, cần identity/quan hệ và semantics correction rõ. Cùng event ID nhưng payload khác không tự được coi là bản sửa hợp lệ nếu hợp đồng yêu cầu bất biến.

### 12.3. Phục hồi cần phối hợp ledger, output và checkpoint

Nếu output đã ghi nhưng trạng thái còn pending do crash, redrive có thể gặp lại event đó. Cần xác minh/ghi lại an toàn; không chỉ append rồi đánh dấu DONE.

Nếu ledger được restore khác mốc với output, có thể có dấu hoàn tất nhưng thiếu dữ liệu, hoặc dữ liệu có mà ledger chưa biết. Kế hoạch recovery phải phối hợp state, raw, output và phạm vi replay.

Giữ retention đủ cho các mục đích đã xác định, không dọn raw/dedup state chỉ vì reader đã đi qua event.
## 13. Cập nhật kết quả và thay route

### 13.1. Fact bất biến khác current projection

Bộ giao dịch chính là các fact độc lập. HIGH_VALUE/STANDARD phân loại từng event đã enrich, không phải trạng thái hiện hành của một đơn hàng qua nhiều version.

Trong một bài toán current khác, giả sử O1 v1 có amount 100000 vào STANDARD, sau đó O1 v2 có amount 200000 vào HIGH_VALUE. Nếu hai đích cùng giữ current row và ứng dụng chỉ thêm O1 vào HIGH_VALUE, bản STANDARD cũ có thể còn tồn tại và bị cộng thêm.

Cần semantics thu hồi/thay thế hoặc một projection xác định đúng trạng thái hiện hành. Một route mới không tự xóa route cũ.

### 13.2. Re-enrich có thể sửa thuộc tính của cùng event

Nếu một reference correction làm region của một event đổi, đó có thể là revision enrichment chứ không phải giao dịch mới. Consumer aggregate theo vùng cần trừ/thu hồi đóng góp cũ và thêm đóng góp mới hoặc dựng lại phạm vi tương ứng.

Giữ output identity và revision theo hợp đồng. Nếu tạo một output ID ngẫu nhiên mới rồi append, số tiền có thể tăng dù chỉ là sửa vùng.

Rule version mới cũng có thể đổi ngưỡng route. Cần chọn công bố song song như hai sản phẩm khác nghĩa hay thay phiên bản cũ; không để consumer cộng mọi phiên bản cùng lúc.

### 13.3. Chọn kiểu output rõ ràng

Một output có thể là event fact duy nhất, ảnh current/revision hoặc changelog có insert/update/delete/retraction. Chọn kiểu phù hợp với input và nhu cầu consumer.

Nếu xuất ảnh tổng mới 530000 thay ảnh trước 480000, downstream không được SUM cả hai thành 1010000. Nếu xuất delta 50000, retry delta cũng cần identity để không cộng hai lần.

Semantics ghi đích và tài liệu consumer phải đi cùng thiết kế route, không chỉ mô tả tên topic/bảng.

### 13.4. Nhiều đầu ra chưa cùng sẵn sàng

Một route/audit được ghi nhanh hơn route khác không tự cho một báo cáo liên tuyến snapshot nhất quán. Cần cutoff/manifest hoặc cơ chế công bố phù hợp nếu sản phẩm yêu cầu đủ tập.

Nếu có lỗi giữa ghi output và commit tiến độ, retry cần chịu được. Không đánh dấu toàn event DONE khi còn một output bắt buộc chưa được bảo vệ, trừ khi một đường phục hồi được thiết kế rõ để hoàn tất phần đó.

## 14. Hiệu năng mà vẫn bảo toàn quyết định dữ liệu

### 14.1. Lọc sớm khi đã đủ căn cứ

Sau khi raw/envelope và metadata cần thiết được bảo vệ/xác minh, loại test event đã biết trước một lookup đắt có thể giảm chi phí. Nhưng không đưa filter vượt qua bước cần thiết để biết field có nghĩa gì.

Một tối ưu thay đổi semantics, chẳng hạn bỏ mọi event thiếu reference thay vì pending, không chỉ là tối ưu hiệu năng. Cần đánh giá lại hợp đồng sản phẩm.

### 14.2. Lookup tham chiếu có nhiều cách hiện thực

Có thể dùng state/table join, broadcast/snapshot, cache, batch lookup hoặc API tùy kích thước, tốc độ thay đổi và yêu cầu lịch sử. Mỗi cách có cách cập nhật, liveness và replay khác nhau.

Một snapshot nhỏ dễ phát cho worker không tự đủ nếu sản phẩm cần mọi interval lịch sử. Một API current nhanh cũng không tự cung cấp dữ kiện as-of.

Đo latency/throughput lookup, hit/miss, lỗi, pending age và độ mới tham chiếu. Phân biệt timeout/quota với kết quả “không tìm thấy” có thẩm quyền.

### 14.3. Backpressure và giới hạn in-flight

Làm giàu qua dịch vụ ngoài hoặc ghi nhiều tuyến có thể tạo nút thắt. Giới hạn concurrency, queue byte/record, retry budget và tốc độ cấp công việc theo khả năng downstream.

Phần bị hoãn phải có đường giữ bền vững và retention đủ. Queue trong RAM không phải một kho pending có thể phục hồi nếu tiến trình mất.

Không tăng số worker vô hạn khi reference API hoặc sink đã bị giới hạn. Điều đó có thể tăng retry và tail latency thay vì tăng số event hoàn tất.

### 14.4. Key skew và join skew

Một customer/key quá lớn có thể tập trung state hoặc công việc. Chọn key từ yêu cầu semantics rồi tối ưu phân phối bằng cơ chế phù hợp, không gắn suffix ngẫu nhiên để tách những cập nhật cần phối hợp.

Join một-nhiều ngoài dự kiến có thể làm output rate tăng mạnh và giống throughput tốt trong khi thực ra nhân bản sự kiện. Quan sát cardinality cùng payload/time cost giúp phát hiện.

### 14.5. Chi phí replay là một phần của vận hành

Nếu lookup tham chiếu đắt và thay đổi theo thời gian, replay toàn raw có thể vừa tạo tải lớn vừa cho kết quả khác. Cần snapshot/version reference hoặc một chính sách re-enrich rõ.

Lưu metadata đủ để chọn affected scope khi tham chiếu đổi, thay vì luôn chạy lại mọi event. Phạm vi đó phải có căn cứ từ key/interval/version, không chỉ từ ingested_at mới.

## 15. Hợp đồng và các bất biến cần quan sát

### 15.1. Bốn hợp đồng thành phần

| Thành phần | Nội dung tối thiểu cần xác định |
|---|---|
| Filter | Phạm vi, field thẩm quyền, missing/unknown, reason và version |
| Normalize | Kiểu, đơn vị, timezone, enum, null/missing, parser/schema version |
| Enrich | Key/namespace, trục thời gian, cardinality, reference version, thiếu/chồng interval |
| Route | Điều kiện, độ ưu tiên, loại trừ/fan-out, identity/revision, output chưa đủ |

Cùng với chúng là hợp đồng raw, retry/checkpoint, quyền/retention và điều kiện công bố. Không để từng stage tự định nghĩa một ý nghĩa khác của DONE.

### 15.2. Các bất biến của bộ dữ liệu

Sau redrive E3, có thể tự đối chiếu:

```text
7 delivery = 6 event logic + 1 delivery lặp bổ sung trong bộ
6 event logic = 5 production + 1 test ngoài phạm vi
5 production = 4 đã xuất + 1 quarantine
4 đã xuất = 2 HIGH_VALUE + 2 STANDARD
530000 VND đã xuất = 380000 HIGH_VALUE + 150000 STANDARD
530000 VND đã enrich = 280000 NORTH + 200000 SOUTH + 50000 CENTRAL
```

Trước C3 có, năm production tách thành ba đã xuất, một pending reference và một quarantine. Amount payload hợp lệ đã biết 530000 tách thành 480000 đã xuất và 50000 pending.

Những phép cân bằng không gán tiền cho E4 và không chứng minh toàn production scope đã đầy đủ. Chúng kiểm tra phần được xác định cùng trạng thái thiếu đã biết.

### 15.3. Tổng khớp vẫn cần kiểm tra key và lineage

Một event bị gán sai region có thể làm tổng toàn cục không đổi. Hai lỗi thiếu/thừa cũng có thể bù nhau. Cần đối chiếu event/output key, customer/reference version, route và các lát cắt quan trọng.

Nếu cardinality enrich phải là đúng một, kiểm tra điều đó cho từng event đủ điều kiện. Không chỉ kiểm tra count tổng cuối rồi kết luận join đúng.

### 15.4. Metric và cảnh báo có khả năng hành động

Theo dõi delivery/event unique counts, excluded reasons, parse/domain errors, conflict, pending reference count/age, join cardinality, route distribution, output completion và sample age.

Giữ metric theo scope/rule/stage/reason phù hợp; event ID chi tiết ở log/trace/raw thay vì label không giới hạn. Nếu một stage mất metric, thể hiện không biết trạng thái thay vì thay số thiếu bằng 0.

Cảnh báo cần nêu phần sản phẩm bị ảnh hưởng, owner và đường xử lý. Pending reference tăng cần hành động khác amount invalid hoặc output sink timeout.

## 16. Phối hợp Spark, dbt, lakehouse và DataOps

### 16.1. Spark và state/join thực tế

Khi triển khai bằng Spark hoặc engine khác, kiểm chứng semantics của join, event time, dữ liệu muộn, state, checkpoint và sink ở đúng connector/chế độ dùng.

Một watermark không tự giải quyết mọi tham chiếu đến muộn hoặc hồi tố. Một stream–reference join cần biết phía tham chiếu cập nhật theo cách nào và affected event được xử lý lại ra sao.

Không giả mọi lời gọi API trong task đều chịu được retry chỉ vì engine có checkpoint. Identity và commit của side effect ngoài vẫn cần thiết kế riêng.

### 16.2. Lakehouse giữ raw, history và current đúng nghĩa

Raw giữ bằng chứng delivery; lớp chuẩn hóa có thể giữ event logic duy nhất và trạng thái stage; output enriched có thể là fact/revision theo hợp đồng. Không gọi mọi dòng append là giao dịch mới.

Ghi qua engine/giao thức bảng/catalog tương thích. Nếu output đã commit mà progress chưa cập nhật, replay cần xác minh/áp lại an toàn bằng identity/revision/version phù hợp.

Đối với nhiều bảng/route, cần phối hợp phạm vi công bố nếu consumer cần cùng cutoff. Commit một bảng không tự làm mọi bảng liên quan nhất quán.

### 16.3. dbt và cập nhật ở phạm vi đã ingest

Các mô hình dbt cần biết input là phần đã enrich đủ hay còn pending, và mức completeness nào đã được xác nhận. Không dùng tổng raw rows hoặc capture offset thay cờ đủ dữ liệu nghiệp vụ.

E3 là ví dụ event ingest cũ nhưng vừa đủ tham chiếu. Mô hình incremental chỉ lọc ingested_at lớn hơn lần chạy trước có thể bỏ E3 nếu không có phạm vi thay đổi/redrive tương ứng.

Nếu đọc revision/changelog, model phải chọn ảnh hiện hành hoặc áp delta đúng semantics. Không SUM mọi ảnh cập nhật hoặc mọi lần re-enrich như fact mới.

### 16.4. DataOps quản lý cả nguồn và tham chiếu

Lưu owner event schema, filter scope, customer/reference master, routing rule và đầu ra. Một lỗi join lịch sử có thể cần nhóm tham chiếu xử lý, không chỉ nhóm stream.

Quản lý rule/reference/schema version, input scope, run/redrive ID và lineage tới raw/output commit. Khi đổi quy tắc, có thể chỉ ra event nào bị ảnh hưởng và version nào đang được công bố.

Điều phối live/backfill/redrive để tránh ghi xung đột hoặc dùng hết ngân sách reference/sink. Tự động hóa trong phạm vi được phép nhưng không tự bỏ event bắt buộc để tiến trạng thái READY.

## 17. Tình huống nghiệm thu

Các ca dưới là kế hoạch kiểm tra trên môi trường phù hợp, không phải kết quả đã chạy. Mỗi ca cần input, trạng thái tham chiếu, lịch delivery, kỳ vọng và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Test flag true hợp lệ | Ngoài phạm vi có reason, không lẫn vào production total |
| Test flag thiếu/không đọc được | Không tự mặc định false rồi coi production hợp lệ |
| Amount chữ số/amount lỗi/0 theo hợp đồng | Parser và miền giá trị đúng, không đổi lỗi thành 0 |
| Amount đúng 150000 | Vào HIGH_VALUE; biên route không chồng hoặc bỏ lọt |
| Hai ID khác có cùng payload | Không gộp chỉ vì giá trị giống |
| Retry cùng ID và nội dung nguồn | Không tạo business output mới do delivery lặp |
| Cùng ID nhưng payload mâu thuẫn | Conflict được giữ và không chọn bản sau tùy ý |
| E6 đến muộn | As-of chọn C1-v1 NORTH, không lấy current SOUTH |
| Event đúng biên 10:05 của C1 | Match C1-v2 theo interval nửa mở |
| Tham chiếu C3 đến sau | E3 pending rồi redrive đúng một output logic |
| Hai interval tham chiếu chồng | Không nhân event hoặc chọn dòng bất kỳ |
| Lookup timeout/quota | Không bị diễn giải thành customer không tồn tại |
| Re-enrich hoặc đổi route | Revision/thu hồi giữ đúng đóng góp hiện hành |
| Sink commit rồi crash trước progress | Retry không append thêm fact ngoài hợp đồng |
| Rule mới/backfill và live cùng chạy | Identity, version, quyền ghi và công bố được phối hợp |

Bộ chuẩn sau C3 có cần bốn business output logic tổng 530000 VND, HIGH_VALUE 380000, STANDARD 150000, cùng reference/region đã nêu. E4 vẫn được theo dõi là quarantine và production scope chưa đủ nếu hợp đồng yêu cầu mọi event.

Raw delivery count có thể tăng khi thử retry/redrive; count event logic và các đóng góp đúng không được tăng vì cùng một lần phát sinh được xử lý lại. Kiểm thử hữu hạn không thay bảo đảm của engine/sink hoặc chứng minh mọi lịch đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Phân loại trạng thái

Trong bộ dữ liệu, E3, E4, E5 và D6 khác nhau thế nào? Vì sao không gom tất cả thành dropped?

Sau bảy delivery nhưng trước C3 có, có bao nhiêu event production đã xuất, pending reference và quarantine? Test event có thuộc mẫu số production không?

### Bài 2: Chuẩn hóa amount

Theo hợp đồng chuỗi chữ số VND nguyên dương, E4 `abc` có được đổi thành 0 không? Nếu thiếu is_test, có được mặc định false để tiếp tục không?

Vì sao các quyết định parser, currency/unit, null/missing và timestamp phải có version/nghĩa rõ thay vì chỉ cast kiểu?

### Bài 3: Join theo thời gian

Vì sao E1 thuộc NORTH, E2 thuộc SOUTH và E6 vẫn thuộc NORTH dù ingest lúc 10:09? Event C1 đúng 10:05 thuộc interval nào?

Nếu luôn dùng current region, tổng toàn cục có thể vẫn khớp nhưng lát cắt nào sai? Hai interval cùng match một event sẽ tạo rủi ro gì?

### Bài 4: Tính route và tổng

Sau C3 có và E3 redrive thành công, HIGH_VALUE và STANDARD gồm event nào, tổng bao nhiêu? Tính tổng theo NORTH, SOUTH, CENTRAL.

Có được gọi 530000 là tổng đầy đủ của mọi event production trong bộ không? Vì sao?

### Bài 5: Retry và redrive

D6 là retry E2. Nếu không dedup và phát thêm một business output E2, tổng phần đã xử lý sau C3 có sẽ bị tăng sai bao nhiêu?

Nếu ledger đã đánh dấu E3 DONE từ lúc raw nhận, redrive có thể bị chặn thế nào? Cần phân biệt những mốc hoàn tất nào?

### Bài 6: Current state và route thay đổi

Ở một bài toán current độc lập, đơn O1 có v1 ACTIVE rồi v2 CANCELLED. Filter chỉ giữ ACTIVE trước apply có thể gây lỗi gì?

Nếu một entity chuyển từ STANDARD sang HIGH_VALUE mà chỉ thêm dòng ở tuyến mới, cần xử lý gì với bản current ở tuyến cũ? Vì sao không áp trực tiếp mô hình này vào mọi fact bất biến?

### Bài 7: Replay và downstream

E3 ingested_at là 10:06:05 nhưng chỉ đủ tham chiếu lúc 10:10. Một incremental model chỉ chọn ingested_at mới hơn lần chạy trước có thể bỏ gì?

Nếu tham chiếu quá khứ được sửa và cùng event được re-enrich, cần giữ identity/version nào và xử lý đóng góp cũ thế nào? Broker transaction có tự làm mọi bảng downstream công bố cùng cutoff không?

## 19. Gợi ý tự đối chiếu

**Bài 1:** E3 hợp lệ nhưng thiếu tham chiếu nên pending; E4 lỗi amount nên quarantine; E5 test hợp lệ ngoài phạm vi; D6 là lần giao nhận lặp của E2, không là event nghiệp vụ mới. Trước C3 có: ba production đã xuất, một pending, một quarantine. E5 không thuộc năm production event. Gộp dropped sẽ che owner, phần thiếu và khả năng hoàn tất.

**Bài 2:** Không đổi `abc` thành 0; amount thật chưa được xác định. Missing is_test cũng không tự là false nếu hợp đồng yêu cầu cờ có nghĩa. Cast thành công/chạy được chưa chứng minh đơn vị, danh tính, thời gian và miền giá trị đúng. Rule/schema version cùng raw lineage giúp giải thích/replay mà không đổi nghĩa âm thầm.

**Bài 3:** E1 10:02 và E6 10:03 nằm trong C1-v1 `[09:00, 10:05)`; E2 10:06 nằm trong C1-v2. Đúng 10:05 thuộc v2. Current lookup có thể gán E6 sai SOUTH và làm phân bổ NORTH/SOUTH sai trong khi tổng vẫn không đổi. Hai interval match có thể tạo hai output cho một event, nhân count/amount hoặc gây xung đột tham chiếu cần giải quyết.

**Bài 4:** HIGH_VALUE là E2 200000 + E6 180000 = 380000; STANDARD là E1 100000 + E3 50000 = 150000; tổng 530000 VND. NORTH 280000, SOUTH 200000, CENTRAL 50000. E4 còn quarantine và không có amount hợp lệ, nên không kết luận đó là tổng đầy đủ của cả năm production event hoặc READY cuối nếu yêu cầu đủ mọi event.

**Bài 5:** Thêm sai E2 sẽ tăng 200000, làm tổng phần đã xử lý từ 530000 thành 730000 VND. E3 đã có ID/raw nhưng chưa enrich/output xong; một ledger chỉ biết seen/DONE có thể coi redrive là duplicate rồi bỏ E3. Cần tách raw durable, payload normalized, pending reference, output committed và công bố theo ranh giới thực.

**Bài 6:** O1 v1 có thể còn ACTIVE mãi vì cancellation đã bị filter mất. Khi current entity chuyển route, cần thu hồi/thay thế bản cũ hoặc một projection chọn đúng tập hiện hành, không giữ cả hai như hai thực thể độc lập. Fact bất biến là từng phát sinh riêng; current projection là trạng thái thay đổi theo version, nên có semantics đóng góp khác nhau.

**Bài 7:** Model có thể bỏ E3 vì ingest cũ nhưng output vừa đủ ở lần redrive mới. Cần pending/affected scope hoặc metadata commit/revision phù hợp. Re-enrich giữ event identity gốc, reference/rule/output version và lineage; đóng góp cũ phải được thay/thu hồi hoặc dựng lại đúng phạm vi. Broker transaction không tự tạo snapshot nhiều bảng downstream; cần điều kiện/cơ chế công bố tương ứng.

## 20. Ghi nhớ

Lọc xác định phạm vi, chuẩn hóa giữ dữ liệu theo một hợp đồng chung, làm giàu bổ sung dữ kiện có nguồn gốc/thời điểm và định tuyến chọn đầu ra theo điều kiện rõ. Bốn bước phải nối bằng identity, trạng thái pending/lỗi và evidence tiến độ.

Một event không ra output có thể là ngoài phạm vi, duplicate, thiếu tham chiếu hoặc lỗi; chúng cần cách xử lý khác nhau. Giữ raw, lineage, reference/rule version và output semantics để replay/redrive hoàn tất dữ liệu mà không biến lần xử lý lại thành phát sinh mới.