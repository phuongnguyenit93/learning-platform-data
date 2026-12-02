# Bổ sung dữ liệu bằng lookup và bảng tham chiếu

Một log có thể chứa mã service hoặc mã tài nguyên nhưng chưa có nhóm phụ trách, mức quan trọng hay thông tin phân loại cần cho điều tra. Lookup dùng một khóa trong log để tra dữ liệu đã được quản lý ở nơi khác, rồi thêm thuộc tính tương ứng.

Trong Datadog, có thể sử dụng khả năng lookup hoặc bảng tham chiếu mà tài khoản và đường xử lý hỗ trợ. Một mapping nhỏ có thể nằm trong cấu hình processor; một danh mục lớn hoặc được cập nhật độc lập có thể phù hợp với cơ chế reference table tương ứng.

Giá trị của lookup nằm ở tính nhất quán: nhiều nguồn dùng chung một định nghĩa. Rủi ro cũng nằm ở đó: khóa sai hoặc bảng cũ có thể làm nhiều log cùng mang metadata sai. Bài học hướng dẫn thiết kế khóa, xử lý không khớp và quản lý vòng đời bảng để dữ liệu làm giàu có thể kiểm chứng.

## 1. Mô hình lookup

```text
Khóa từ log
  + bảng ánh xạ được quản lý
  → tìm một dòng phù hợp
  → thêm giá trị vào thuộc tính đích
```

Ví dụ log nguồn:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "app": {
    "service_code": "svc-checkout"
  },
  "event_name": "request_completed",
  "message": "Synthetic checkout completed"
}
```

Bảng tham chiếu khái niệm:

| Service code | Owner team | Tier | Runbook key |
| --- | --- | --- | --- |
| `svc-checkout` | `checkout` | `critical` | `checkout-api` |
| `svc-inventory` | `inventory` | `standard` | `inventory-api` |
| `svc-catalog` | `catalog` | `standard` | `catalog-api` |

Kết quả mong muốn có thể thêm:

```json
{
  "enrichment": {
    "owner_team": "checkout",
    "tier": "critical",
    "runbook_key": "checkout-api"
  }
}
```

Những trường nào có thể được lấy cùng một thao tác và cách chỉ định cột phụ thuộc công cụ hỗ trợ. Không mặc định một processor mapping đơn giản có thể tự đọc mọi cột của một bảng nhiều thuộc tính.

## 2. Lookup bổ sung ngữ cảnh, không thay việc đo sự kiện

Bảng có thể nói service thuộc nhóm nào, nhưng không chứng minh request đã thành công. Log nguồn vẫn phải cung cấp sự kiện, thời gian, trạng thái và dữ liệu thực thi phù hợp.

| Dữ liệu | Nguồn phù hợp về ý nghĩa |
| --- | --- |
| Request kết thúc lúc nào | Ứng dụng hoặc nguồn sự kiện |
| Status/error của thao tác | Dữ liệu thực thi |
| Service code | Danh tính nguồn hoặc cấu hình workload |
| Nhóm phụ trách | Danh mục sở hữu được quản lý |
| Tier hoặc runbook key | Danh mục vận hành theo quy ước |

Không lấy một bảng tĩnh “service thường khỏe” để gán kết quả khỏe cho mọi log. Lookup nên thể hiện thông tin tham chiếu, không bịa thêm bằng chứng runtime.

## 3. Chọn mapping inline hay bảng tham chiếu

### 3.1. Mapping nhỏ trong processor

Phù hợp với danh mục ít giá trị, ổn định và dễ xem xét cùng pipeline. Ví dụ ánh xạ ba mã service sang team.

Điểm thuận tiện là nhìn thấy quy tắc trong cùng cấu hình. Đổi mapping có thể cần quy trình thay đổi pipeline và dễ bị sao chép lệch nếu nhiều nơi cùng giữ một danh sách.

### 3.2. Bảng tham chiếu được quản lý riêng

Phù hợp khi danh mục lớn hơn, có nguồn chuẩn riêng hoặc cần cập nhật theo một vòng đời độc lập. Khả năng import, đồng bộ, refresh, chọn cột và quyền phụ thuộc tính năng đang dùng.

Cần xác nhận:

- Bảng được tạo từ nguồn nào.
- Ai được cập nhật.
- Khóa nào dùng để tra.
- Những cột nào được đưa vào log.
- Khi nào thay đổi có hiệu lực.
- Có thông tin phiên bản/lần cập nhật để đối chiếu không.
- Hành vi khi bảng chưa sẵn sàng hoặc dữ liệu không hợp lệ.

### 3.3. Dùng cùng hợp đồng dữ liệu

Dù ở dạng nào, mapping phải giữ một nghĩa cho key và target. Không để mapping inline nói `svc-checkout → checkout` còn bảng tập trung nói cùng khóa thuộc nhóm khác mà không có kế hoạch chuyển đổi.

## 4. Thiết kế khóa lookup

### 4.1. Khóa phải tồn tại trước bước lookup

Nếu service code nằm trong message, cần parse thành thuộc tính trước. Một pipeline filter cũng phải chọn được nguồn bằng dữ liệu có sẵn tại thời điểm đó.

```mermaid
flowchart LR
    L[Log nguồn] --> P[Parse trường khóa]
    P --> N[Chuẩn hóa khóa theo hợp đồng]
    N --> K[Lookup]
    K --> E[Thuộc tính được bổ sung]
    E --> Q[Truy vấn, nhóm và đối tượng vận hành]
```

Lookup không tự hiểu chuỗi `service_code=...` trong mọi định dạng message.

### 4.2. Chọn khóa ổn định

Mã service được quản lý thường phù hợp hơn message tự do hoặc tên container ngẫu nhiên. Một tên hiển thị có thể đổi trong khi danh tính logic vẫn giữ nguyên.

Nếu dùng service name làm khóa, ghi cách quản lý đổi tên. Nếu dùng mã riêng, bảo đảm nguồn và bảng cùng sử dụng một danh mục.

### 4.3. Chuẩn hóa có chủ đích

Các khác biệt thường gặp:

```text
svc-checkout
SVC-CHECKOUT
svc-checkout<khoảng trắng cuối>
```

Có thể cần trim hoặc chuẩn hóa case theo cơ chế được hỗ trợ, nhưng chỉ khi hợp đồng nói các giá trị đó cùng một danh tính.

Không chuyển mọi khóa về lowercase nếu case thực sự phân biệt các đối tượng. Chuẩn hóa sai có thể làm hai khóa khác nhau va vào cùng một giá trị.

### 4.4. Giữ đúng kiểu

Khóa `001` dưới dạng string khác một giá trị numeric 1 nếu số 0 đầu có nghĩa. CSV, parser hoặc công cụ import có thể tự đổi kiểu nếu không được kiểm soát.

Kiểm tra biểu diễn thực tế của field nguồn và cột khóa, không chỉ cách nó trông trong một bảng hiển thị.

## 5. Khóa ghép khi một chiều chưa đủ

Cùng service code có thể có chủ sở hữu hoặc phân loại khác theo môi trường/đơn vị. Khi đó khóa đơn không đủ.

Một bảng khái niệm:

| Environment | Service | Owner team |
| --- | --- | --- |
| `lab` | `checkout-api` | `learning` |
| `prod` | `checkout-api` | `checkout` |

Có thể cần cơ chế khóa ghép được hỗ trợ. Nếu phải tạo chuỗi như:

```text
prod|checkout-api
```

hãy định nghĩa thứ tự, dấu phân cách và quy tắc escape. Nếu thành phần có thể chứa dấu `|`, nối chuỗi tùy ý có thể tạo va chạm.

Không thêm môi trường vào khóa chỉ vì có sẵn nếu ownership thực sự không thay đổi theo môi trường. Mỗi chiều thêm vào đều tăng nhu cầu đồng bộ bảng và nguồn.

## 6. Ví dụ lookup processor nhỏ

Với mapping inline đơn giản, một processor minh họa theo schema tương ứng có dạng:

```json
{
  "type": "lookup-processor",
  "name": "Map service code to owner team",
  "is_enabled": true,
  "source": "app.service_code",
  "target": "enrichment.owner_team",
  "lookup_table": [
    "svc-checkout,checkout",
    "svc-inventory,inventory",
    "svc-catalog,catalog"
  ],
  "default_lookup": "unknown"
}
```

Đây là ví dụ một processor, không phải request đầy đủ tạo pipeline. Cần dùng schema và khả năng thực tế của công cụ đang triển khai.

Ý nghĩa:

| Mục | Vai trò |
| --- | --- |
| Source | Thuộc tính chứa khóa đã được parse |
| Target | Thuộc tính nhận giá trị tra được |
| Lookup table | Những cặp khóa–giá trị nhỏ của ví dụ |
| Default | Giá trị thay thế theo cấu hình khi không tìm được mapping phù hợp |

Các giá trị cặp trong ví dụ đơn giản, không có dấu phân cách bên trong. Không suy rằng mọi CSV phức tạp hoặc bảng nhiều cột dùng nguyên cùng cách biểu diễn.

### 6.1. Vì sao đặt vào enrichment.owner_team?

Tách trường làm giàu giúp phân biệt với giá trị do nguồn tự gửi. Nó cũng giúp kiểm chứng trước khi đưa dữ liệu đó vào một trường chuẩn hoặc quy tắc downstream.

Nếu sau đó muốn dùng tag `team` cho báo cáo hay định tuyến, cần bước chuẩn hóa và hợp đồng rõ. Không tự ghi đè mọi field team của nguồn mà chưa biết chúng có cùng nghĩa.

### 6.2. Source không dùng cú pháp truy vấn

`app.service_code` là tên attribute. Một truy vấn như `@app.service_code:svc-checkout` có vai trò khác; không dùng toàn truy vấn làm tên field source.

Nếu field chưa parse, sửa phụ thuộc parser trước khi thêm nhiều dòng mapping để chữa một vấn đề không phải thiếu khóa.

## 7. Chuẩn bị bảng tham chiếu có cấu trúc

Một bảng CSV khái niệm có thể là:

```csv
service_code,owner_team,tier,runbook_key
svc-checkout,checkout,critical,checkout-api
svc-inventory,inventory,standard,inventory-api
svc-catalog,catalog,standard,catalog-api
```

Trước khi đưa vào cơ chế reference table hỗ trợ, cần kiểm tra:

1. Header đúng schema, không có khóa gần giống do lỗi gõ.
2. Cột khóa có kiểu/biểu diễn thống nhất.
3. Không có dòng khóa rỗng ngoài chính sách.
4. Khóa đủ duy nhất cho quan hệ lookup mong muốn.
5. Giá trị có nghĩa và không chứa bí mật không cần thiết.
6. Encoding, dấu phân cách và quote đúng với công cụ nhập.
7. Nguồn chuẩn và người cập nhật đã được xác định.

Khả năng cập nhật từ nơi lưu trữ hoặc làm mới tự động phụ thuộc tính năng/tài khoản. Không giả định một file đổi ngoài hệ thống sẽ tự làm bảng đã nhập cập nhật tức thời.

## 8. Khóa trùng và quan hệ một–nhiều

### 8.1. Một khóa có hai giá trị mâu thuẫn

Ví dụ:

```text
svc-checkout → checkout
svc-checkout → platform
```

Nếu mục tiêu là một owner chính, đây là lỗi dữ liệu. Không dựa vào một giả định “dòng đầu thắng” hoặc “dòng cuối thắng” để giải quyết ngữ nghĩa.

Kiểm tra trùng trước khi cập nhật và dùng hành vi mà công cụ hỗ trợ một cách rõ ràng.

### 8.2. Nhiều vai trò sở hữu thật sự

Một service có thể có chủ phát triển, chủ hạ tầng và nhóm trực khác nhau. Khi đó, hai giá trị không nhất thiết là lỗi nhưng chúng cần các cột/khóa có nghĩa riêng.

```text
application_owner_team
infrastructure_owner_team
support_group
```

Chọn tên theo schema tổ chức. Không nhét mọi vai trò vào một field không rõ thứ tự rồi để báo cáo hoặc thông báo đoán ý nghĩa.

### 8.3. Không coi lookup là một database join tùy ý

Một processor có thể chỉ hỗ trợ ánh xạ một khóa sang một giá trị hoặc có giới hạn về cột/kích thước/cập nhật. Không mặc định có mọi khả năng one-to-many, temporal join hoặc truy vấn động của một cơ sở dữ liệu.

Nếu nhu cầu vượt khả năng, cần chọn nơi làm giàu hoặc kiến trúc dữ liệu phù hợp, thay vì tạo nhiều bước phụ khó duy trì trong log pipeline.

## 9. Không khớp, thiếu khóa và bảng không sẵn sàng

Ba tình huống khác nhau:

| Tình huống | Ý nghĩa |
| --- | --- |
| Thiếu khóa | Log không có thuộc tính để tra |
| Không tìm thấy | Có khóa nhưng không có dòng phù hợp |
| Lookup không thực hiện được | Bảng/cấu hình/thành phần chưa sẵn sàng hoặc lỗi theo cơ chế sử dụng |

Không phải công cụ nào cũng tự tạo ba trạng thái riêng. Cần thiết kế khả năng quan sát tương ứng và hiểu default value đang bao phủ những trường hợp nào.

### 9.1. Unknown giúp nhìn thấy khoảng trống

Một giá trị `unknown` có thể gom những log chưa xác định owner. Nó không sửa được khóa hoặc bảng.

Nên có người xử lý và cách phân biệt nguyên nhân: source mới, case sai, lỗi parser, bảng cũ hoặc thiếu cấu hình. Tránh gán mọi trường hợp không rõ thành một team thật chỉ để báo cáo hết trống.

### 9.2. Đừng để fallback vô tình đổi phạm vi quan trọng

Nếu dữ liệu làm giàu dùng để định tuyến hoặc tham gia chính sách truy cập được hỗ trợ, default phải được thiết kế cùng cơ chế đó. Một nhóm mặc định có quyền rộng không nên xuất hiện chỉ vì lookup không khớp.

Tag hoặc field có mặt không tự thực thi quyền. Cần kiểm chứng chính sách thật bằng danh tính và dữ liệu đại diện nếu phạm vi truy cập dựa vào kết quả này.

## 10. Thời gian hiệu lực của dữ liệu tham chiếu

### 10.1. Lookup tại ingest dùng bảng nào?

Trong mô hình làm giàu tại pipeline, log mới được bổ sung theo dữ liệu bảng mà bước lookup sử dụng tại thời điểm xử lý. Nếu bảng đổi owner, logs đến sau có thể mang owner mới.

Điều đó không tự có nghĩa owner tại thời điểm sự kiện cũ cũng là owner mới. Một log đến muộn cần được diễn giải cùng mô hình thời gian này.

### 10.2. Không mặc định có as-of join

Muốn biết “nhóm sở hữu tại thời điểm sự kiện”, cần một thiết kế có lịch sử/hiệu lực thời gian và khả năng tra phù hợp. Lookup hiện tại theo một khóa không tự giữ được điều đó.

Có thể cần giữ thông tin ownership/version từ nguồn, một bảng có phiên bản hoặc một bước làm giàu khác được thiết kế cho yêu cầu. Chọn theo khả năng thực tế, không giả định processor tự suy từ timestamp.

### 10.3. Đổi bảng không tự viết lại mọi log cũ

Kết quả được thêm tại ingest thường thuộc bản ghi sau xử lý. Cập nhật bảng không nên được hiểu là tự sửa mọi thuộc tính đã lưu.

Nếu một công cụ hỗ trợ lookup ở query time, semantics có thể khác với làm giàu tại ingest. Cần nói rõ đang dùng mô hình nào khi đọc lịch sử và báo cáo.

## 11. Quản lý cập nhật và tính mới

Một quy trình cập nhật có thể gồm:

1. Lấy dữ liệu từ nguồn sở hữu chuẩn.
2. Kiểm tra schema, kiểu, trùng và dòng thiếu.
3. Xem những khóa được thêm, đổi hoặc xóa.
4. Thử với tập log tổng hợp đại diện.
5. Áp dụng theo cơ chế bảng được hỗ trợ.
6. Xác nhận thời điểm/phiên bản hoặc thông tin cập nhật có thể quan sát.
7. Tạo log mới để kiểm tra giá trị sau thay đổi.
8. Ghi người chịu trách nhiệm cùng cách phục hồi.

Nếu có cache hoặc chu kỳ refresh, cần biết thời gian hiệu lực thực tế. Không đổi liên tục dữ liệu trong khi chưa biết kết quả đang đọc là bản nào.

### Xóa khóa cũng là một thay đổi

Khi một service ngừng, xóa dòng có thể làm logs đến muộn chuyển sang unknown. Quyết định giữ danh mục lịch sử hay xóa cần dựa trên vòng đời dữ liệu và ý nghĩa của bảng.

## 12. Kiểm chứng bằng ma trận fixture

| Fixture | Kỳ vọng cần xác nhận |
| --- | --- |
| Khóa hợp lệ có dòng | Nhận đúng thuộc tính đích |
| Khóa không có trong bảng | Hành vi default/không khớp đã được thiết kế |
| Không có field khóa | Không bịa một mapping hợp lệ |
| Khác hoa/thường | Theo quy tắc chuẩn hóa, không đoán |
| Có khoảng trắng thừa | Xử lý theo hợp đồng và thấy nguyên nhân |
| Mã có số 0 đầu | Giữ đúng danh tính string/numeric |
| Khóa ghép khác env | Không trả nhầm dòng của môi trường khác |
| Bảng có khóa trùng | Phát hiện trước hoặc xử lý rõ theo công cụ |
| Target đã tồn tại | Kiểm tra giữ/ghi đè theo processor thực tế |
| Bảng vừa đổi | Log mới có kết quả theo bản hiệu lực, lịch sử được hiểu đúng |

Dùng khả năng thử mẫu của pipeline/processor khi có, sau đó kiểm chứng đầu cuối bằng log mới. Một bảng nhập thành công chưa chứng minh source key đã có trong log ở đúng giai đoạn.

### Tìm kết quả trong Datadog

Với service và thuộc tính đã nhận diện phù hợp, ví dụ:

```text
service:checkout-api env:lab @enrichment.owner_team:checkout
```

Cú pháp giả định đây là thuộc tính tùy chỉnh được parse/làm giàu như thiết kế. Nếu metadata được đưa thành tag theo cơ chế khác, dùng cú pháp tương ứng.

Mở một log cụ thể để đối chiếu cả key nguồn và giá trị đích. Một nhóm kết quả có tên đúng chưa chứng minh mọi log trong nhóm đã map đúng.

## 13. Theo dõi chất lượng lookup

Có thể theo dõi:

- Khóa mới chưa có trong bảng.
- Log thiếu trường khóa.
- Giá trị default tăng sau một deployment.
- Bảng không được cập nhật theo vòng đời service.
- Dữ liệu có giá trị đích mâu thuẫn.
- Thay đổi số nhóm downstream sau cập nhật.

Mẫu số cần rõ. Tỷ lệ theo số log có thể bị một service nhiều traffic chi phối; tỷ lệ theo số service/khóa trả lời mức bao phủ danh mục theo cách khác.

Một tỷ lệ unknown nhỏ theo log không chứng minh mọi service quan trọng đều đã được bao phủ. Kiểm tra các khóa và nguồn ưu tiên theo nhu cầu vận hành.

## 14. Bảo vệ dữ liệu và quyền cập nhật bảng

Bảng tham chiếu có thể trở thành nguồn ngữ cảnh chung cho nhiều bản ghi. Chỉ đưa vào các cột phục vụ quan sát; không dùng nó làm nơi chứa mật khẩu, token hoặc thông tin cá nhân không cần thiết.

Quyền đọc/cập nhật bảng và quyền đọc logs có thể là các cơ chế riêng. Kết quả lookup được chép vào log có thể mở rộng nơi xuất hiện của dữ liệu tham chiếu. Cần xem phạm vi truy cập thực tế theo tính năng sử dụng.

Một thay đổi owner/tier có thể ảnh hưởng thông báo hoặc báo cáo mà không sửa ứng dụng. Vì vậy, cập nhật bảng cần có trách nhiệm và bằng chứng kiểm tra tương tự một thay đổi cấu hình.

## 15. Tác động lên cardinality và chi phí

Thêm thuộc tính vào log không tự tạo thêm bản ghi, nhưng những trường được dùng để group, tạo metrics hoặc đưa thành tags có thể làm tăng số tổ hợp dữ liệu downstream.

Một owner team có tập giá trị quản lý thường khác một cột định danh riêng cho từng đối tượng. Không chuyển mọi cột bảng thành tag metric chỉ vì lookup đã có thể lấy được.

Cách ghi nhận sử dụng của lookup/reference table và dữ liệu tạo thêm phụ thuộc sản phẩm cùng cấu hình tài khoản. Theo dõi kết quả thực tế sau thay đổi, đồng thời giữ những chiều cần cho điều tra.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Lookup trước parser | Source key chưa có | Sắp đúng phụ thuộc và kiểm tra trạng thái field |
| Dùng tên hiển thị dễ đổi làm khóa | Mapping mất hiệu lực sau đổi tên | Danh tính ổn định hoặc quy trình chuyển đổi |
| Chuẩn hóa case tùy ý | Hai danh tính bị gộp | Theo hợp đồng nguồn |
| CSV tự đổi `001` thành 1 | Không khớp hoặc khớp sai | Kiểu dữ liệu rõ và fixture đại diện |
| Khóa trùng được bỏ qua | Kết quả phụ thuộc hành vi không hiểu | Kiểm tra tính duy nhất theo quan hệ mong muốn |
| Một team default cho mọi lỗi lookup | Che khoảng trống và định tuyến sai | Unknown có giám sát và nguyên nhân rõ |
| Bảng hiện tại được coi là ownership lịch sử | Báo cáo thời gian sai nghĩa | Phân biệt ingest-time, query-time và as-of |
| Đổi bảng rồi kỳ vọng logs cũ tự đổi | Đọc lịch sử sai | Ghi mô hình cùng thời điểm hiệu lực |
| Sao chép mọi cột vào tags | Tăng dữ liệu/nhóm không cần thiết | Chọn cột theo câu hỏi và loại tín hiệu |

## 17. Bài thực hành lookup và bảng tham chiếu

Trong môi trường hoặc công cụ thử được phép:

1. Chọn một khóa tổng hợp như service code và định nghĩa nghĩa của nó.
2. Tạo bảng nhỏ có owner/tier hoặc thông tin vận hành không nhạy cảm.
3. Xác định mapping inline hay reference table phù hợp khả năng tài khoản.
4. Parse/chuẩn hóa khóa trước bước lookup nếu cần.
5. Chọn target tách rõ dữ liệu làm giàu với nguồn.
6. Thiết kế hành vi cho thiếu khóa và không khớp.
7. Thử các fixture đúng, sai case, thiếu và khóa trùng.
8. Tạo log mới, đối chiếu source key cùng kết quả trong Datadog.
9. Thay một dòng bảng trong lab, kiểm tra thời điểm hiệu lực và cách đọc log cũ.
10. Ghi nguồn chuẩn, chủ sở hữu, quy trình cập nhật và tín hiệu chất lượng.

Bài học hoàn tất khi người học truy được một thuộc tính làm giàu về khóa nguồn cùng bản mapping đã dùng. Lookup có chủ đích giúp logs trong Datadog mang thêm bối cảnh vận hành, trong khi hợp đồng khóa, fallback và thời gian hiệu lực giữ kết quả có thể giải thích và duy trì.